"""Webhook delivery system with HMAC signatures"""

import asyncio
import hashlib
import hmac
import ipaddress
import json
import socket
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.config import get_settings
from app.core.datetimes import utc_now
from app.core.logging import get_logger
from app.db.models.webhook import Webhook, WebhookDelivery

logger = get_logger(__name__)


def generate_signature(payload: dict, secret: str) -> str:
    """
    Generate HMAC SHA256 signature for webhook payload

    Args:
        payload: Webhook payload
        secret: Webhook secret

    Returns:
        Hex digest of signature
    """
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256)
    return signature.hexdigest()


def verify_signature(payload: dict, signature: str, secret: str) -> bool:
    """
    Verify HMAC SHA256 signature

    Args:
        payload: Webhook payload
        signature: Signature to verify
        secret: Webhook secret

    Returns:
        True if signature is valid
    """
    expected_signature = generate_signature(payload, secret)
    return hmac.compare_digest(signature, expected_signature)


class UnsafeWebhookURL(ValueError):
    """The webhook URL points at a private or otherwise non-public address"""


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


async def ensure_public_url(url: str) -> None:
    """Refuse webhook URLs that resolve to internal addresses (SSRF).

    Allowed in development unless WEBHOOKS_ALLOW_PRIVATE_NETWORKS=false, so
    local receivers can be tested; elsewhere only when it is set to true.
    """
    settings = get_settings()
    allow_private = settings.webhooks_allow_private_networks
    if allow_private is None:
        allow_private = settings.is_development
    if allow_private:
        return

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise UnsafeWebhookURL("Webhook URL must be http(s) with a host")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise UnsafeWebhookURL(f"Cannot resolve {parts.hostname}: {e}") from None
    for info in infos:
        if not _is_public(ipaddress.ip_address(info[4][0])):
            raise UnsafeWebhookURL(f"{parts.hostname} resolves to a non-public address")


async def send_webhook(
    webhook: Webhook,
    delivery: WebhookDelivery,
    timeout: int = 10,
) -> tuple[bool, int | None, str | None]:
    """
    Send webhook with HMAC signature

    Args:
        webhook: Webhook subscription
        delivery: Delivery attempt record
        timeout: Request timeout in seconds

    Returns:
        Tuple of (success, status_code, error_message)
    """
    try:
        await ensure_public_url(webhook.url)

        # Generate signature
        signature = generate_signature(delivery.payload, webhook.secret)

        # Prepare headers
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "MDHAPS-Webhooks/1.0",
            "X-Webhook-Signature": signature,
            "X-Webhook-Signature-256": f"sha256={signature}",
            "X-Webhook-Event": delivery.event_type,
            "X-Webhook-Delivery": delivery.id,
            "X-Webhook-Event-ID": delivery.event_id,  # Idempotency key
            "X-Webhook-Timestamp": str(int(utc_now().timestamp())),
        }

        # Send request
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                webhook.url,
                json=delivery.payload,
                headers=headers,
            )

            # Check if successful (2xx)
            success = 200 <= response.status_code < 300

            if success:
                logger.info(
                    "Webhook delivered successfully",
                    webhook_id=webhook.id,
                    delivery_id=delivery.id,
                    status_code=response.status_code,
                )
            else:
                logger.warning(
                    "Webhook delivery failed",
                    webhook_id=webhook.id,
                    delivery_id=delivery.id,
                    status_code=response.status_code,
                )

            return success, response.status_code, response.text[:1000] if not success else None

    except UnsafeWebhookURL as e:
        logger.warning("Webhook URL refused", webhook_id=webhook.id, error=str(e))
        return False, None, str(e)

    except httpx.TimeoutException as e:
        logger.error(
            "Webhook delivery timeout",
            webhook_id=webhook.id,
            delivery_id=delivery.id,
            error=str(e),
        )
        return False, None, f"Timeout after {timeout}s"

    except httpx.RequestError as e:
        logger.error(
            "Webhook delivery request error",
            webhook_id=webhook.id,
            delivery_id=delivery.id,
            error=str(e),
        )
        return False, None, str(e)

    except Exception as e:
        logger.error(
            "Webhook delivery unexpected error",
            webhook_id=webhook.id,
            delivery_id=delivery.id,
            error=str(e),
        )
        return False, None, f"Unexpected error: {str(e)}"


def calculate_retry_delay(attempt: int) -> int:
    """
    Calculate exponential backoff delay

    Args:
        attempt: Attempt number (0-indexed)

    Returns:
        Delay in seconds

    Examples:
        attempt=0: 60s (1 minute)
        attempt=1: 120s (2 minutes)
        attempt=2: 240s (4 minutes)
    """
    base_delay = 60  # 1 minute
    return base_delay * (2 ** attempt)


def should_retry(delivery: WebhookDelivery) -> bool:
    """
    Check if delivery should be retried

    Args:
        delivery: Delivery attempt

    Returns:
        True if should retry
    """
    return (
        delivery.status in ("failed", "retrying")
        and delivery.attempt_count < delivery.max_attempts
    )


def calculate_next_retry_time(delivery: WebhookDelivery) -> datetime:
    """
    Calculate next retry time with exponential backoff

    Args:
        delivery: Delivery attempt

    Returns:
        Next retry time
    """
    delay = calculate_retry_delay(delivery.attempt_count)
    return utc_now() + timedelta(seconds=delay)


class WebhookEvent:
    """Webhook event types"""

    # Content events
    CONTENT_CREATED = "content.created"
    CONTENT_UPDATED = "content.updated"
    CONTENT_DELETED = "content.deleted"
    CONTENT_PUBLISHED = "content.published"
    CONTENT_UNPUBLISHED = "content.unpublished"

    # Media events
    MEDIA_UPLOADED = "media.uploaded"
    MEDIA_UPDATED = "media.updated"
    MEDIA_DELETED = "media.deleted"

    # User events
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"

    TRANSLATION_CREATED = "translation.created"
    TRANSLATION_UPDATED = "translation.updated"
    TRANSLATION_PUBLISHED = "translation.published"
    TRANSLATION_UNPUBLISHED = "translation.unpublished"
    TRANSLATION_DELETED = "translation.deleted"

    COMMENT_CREATED = "comment.created"
    COMMENT_APPROVED = "comment.approved"
    COMMENT_REJECTED = "comment.rejected"
    COMMENT_DELETED = "comment.deleted"


def create_webhook_payload(
    event_type: str,
    resource_type: str,
    resource_id: str,
    data: dict[str, Any],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Create standardized webhook payload

    Args:
        event_type: Event type (e.g., "content.created")
        resource_type: Resource type (e.g., "content")
        resource_id: Resource ID
        data: Event data
        metadata: Optional metadata

    Returns:
        Webhook payload
    """
    return {
        "event": event_type,
        "resource": {
            "type": resource_type,
            "id": resource_id,
        },
        "data": data,
        "metadata": metadata or {},
        "timestamp": utc_now().isoformat().replace("+00:00", "Z"),
    }
