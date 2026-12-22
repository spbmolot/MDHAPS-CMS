"""Webhooks API endpoints"""

import secrets
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.webhooks import UnsafeWebhookURL, WebhookEvent, ensure_public_url
from app.db.session import get_session
from app.db.models.webhook import Webhook, WebhookDelivery
from app.security.auth import TokenData, get_current_user, require_permission

router = APIRouter()


class WebhookCreate(BaseModel):
    """Schema for creating a webhook"""
    url: HttpUrl
    events: list[str] = Field(..., min_length=1)
    filters: Optional[dict] = None
    description: Optional[str] = None


class WebhookUpdate(BaseModel):
    """Schema for updating a webhook"""
    url: Optional[HttpUrl] = None
    events: Optional[list[str]] = None
    filters: Optional[dict] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class WebhookResponse(BaseModel):
    """Schema for webhook response"""
    id: str
    url: str
    events: list[str]
    filters: Optional[dict]
    description: Optional[str]
    is_active: bool
    failure_count: int
    last_failure_at: Optional[datetime]
    last_success_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class WebhookListResponse(BaseModel):
    """Schema for paginated webhook list"""
    items: list[WebhookResponse]
    total: int
    page: int
    limit: int


class DeliveryResponse(BaseModel):
    """Schema for delivery response"""
    id: str
    webhook_id: str
    event_type: str
    event_id: str
    status: str
    attempt_count: int
    status_code: Optional[int]
    error_message: Optional[str]
    created_at: datetime
    last_attempted_at: Optional[datetime]
    completed_at: Optional[datetime]


class DeliveryListResponse(BaseModel):
    """Schema for paginated delivery list"""
    items: list[DeliveryResponse]
    total: int
    page: int
    limit: int


# Available webhook events
AVAILABLE_EVENTS = [
    value for key, value in vars(WebhookEvent).items() if key.isupper() and isinstance(value, str)
]


async def validate_webhook_url(url: str) -> None:
    try:
        await ensure_public_url(url)
    except UnsafeWebhookURL as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from None


def webhook_to_response(webhook: Webhook) -> WebhookResponse:
    """Convert Webhook model to response"""
    return WebhookResponse(
        id=webhook.id,
        url=webhook.url,
        events=webhook.events,
        filters=webhook.filters,
        description=webhook.description,
        is_active=webhook.is_active,
        failure_count=webhook.failure_count,
        last_failure_at=webhook.last_failure_at,
        last_success_at=webhook.last_success_at,
        created_at=webhook.created_at,
        updated_at=webhook.updated_at,
    )


def delivery_to_response(delivery: WebhookDelivery) -> DeliveryResponse:
    """Convert WebhookDelivery model to response"""
    return DeliveryResponse(
        id=delivery.id,
        webhook_id=delivery.webhook_id,
        event_type=delivery.event_type,
        event_id=delivery.event_id,
        status=delivery.status,
        attempt_count=delivery.attempt_count,
        status_code=delivery.status_code,
        error_message=delivery.error_message,
        created_at=delivery.created_at,
        last_attempted_at=delivery.last_attempted_at,
        completed_at=delivery.completed_at,
    )


@router.get("/events")
async def list_available_events(
    current_user: TokenData = Depends(get_current_user),
) -> list[str]:
    """Get list of available webhook events"""
    return AVAILABLE_EVENTS


@router.get("", response_model=WebhookListResponse)
async def list_webhooks(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> WebhookListResponse:
    """Get paginated list of webhooks (admin only)"""
    skip = (page - 1) * limit

    # Get webhooks
    query = (
        select(Webhook)
        .order_by(Webhook.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await session.execute(query)
    webhooks = list(result.scalars().all())

    # Get total count
    count_result = await session.execute(select(func.count(Webhook.id)))
    total = count_result.scalar() or 0

    return WebhookListResponse(
        items=[webhook_to_response(w) for w in webhooks],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{webhook_id}", response_model=WebhookResponse)
async def get_webhook(
    webhook_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> WebhookResponse:
    """Get webhook by ID"""
    result = await session.execute(
        select(Webhook).where(Webhook.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()

    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    return webhook_to_response(webhook)


@router.post("", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    data: WebhookCreate,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> WebhookResponse:
    """Create a new webhook"""
    # Validate events
    invalid_events = set(data.events) - set(AVAILABLE_EVENTS)
    if invalid_events:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid events: {', '.join(invalid_events)}",
        )

    await validate_webhook_url(str(data.url))

    # Generate secret
    secret = secrets.token_hex(32)

    webhook = Webhook(
        url=str(data.url),
        secret=secret,
        events=data.events,
        filters=data.filters,
        description=data.description,
        created_by=current_user.user_id,
    )

    session.add(webhook)
    await session.flush()
    await session.refresh(webhook)

    return webhook_to_response(webhook)


@router.put("/{webhook_id}", response_model=WebhookResponse)
async def update_webhook(
    webhook_id: str,
    data: WebhookUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> WebhookResponse:
    """Update a webhook"""
    result = await session.execute(
        select(Webhook).where(Webhook.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()

    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    if data.url is not None:
        await validate_webhook_url(str(data.url))
        webhook.url = str(data.url)

    if data.events is not None:
        invalid_events = set(data.events) - set(AVAILABLE_EVENTS)
        if invalid_events:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid events: {', '.join(invalid_events)}",
            )
        webhook.events = data.events

    if data.filters is not None:
        webhook.filters = data.filters

    if data.description is not None:
        webhook.description = data.description

    if data.is_active is not None:
        webhook.is_active = data.is_active
        if data.is_active:
            webhook.failure_count = 0

    await session.flush()
    await session.refresh(webhook)

    return webhook_to_response(webhook)


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> None:
    """Delete a webhook"""
    result = await session.execute(
        select(Webhook).where(Webhook.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()

    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    await session.delete(webhook)


@router.post("/{webhook_id}/regenerate-secret", response_model=dict)
async def regenerate_webhook_secret(
    webhook_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> dict:
    """Regenerate webhook secret"""
    result = await session.execute(
        select(Webhook).where(Webhook.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()

    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    new_secret = secrets.token_hex(32)
    webhook.secret = new_secret

    await session.flush()

    return {"secret": new_secret}


@router.get("/{webhook_id}/deliveries", response_model=DeliveryListResponse)
async def list_webhook_deliveries(
    webhook_id: str,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None, alias="status"),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> DeliveryListResponse:
    """Get delivery history for a webhook"""
    # Verify webhook exists
    result = await session.execute(
        select(Webhook.id).where(Webhook.id == webhook_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    skip = (page - 1) * limit

    # Build query
    query = select(WebhookDelivery).where(WebhookDelivery.webhook_id == webhook_id)
    count_query = select(func.count(WebhookDelivery.id)).where(
        WebhookDelivery.webhook_id == webhook_id
    )

    if status_filter:
        query = query.where(WebhookDelivery.status == status_filter)
        count_query = count_query.where(WebhookDelivery.status == status_filter)

    query = query.order_by(WebhookDelivery.created_at.desc()).offset(skip).limit(limit)

    result = await session.execute(query)
    deliveries = list(result.scalars().all())

    count_result = await session.execute(count_query)
    total = count_result.scalar() or 0

    return DeliveryListResponse(
        items=[delivery_to_response(d) for d in deliveries],
        total=total,
        page=page,
        limit=limit,
    )


@router.post("/{webhook_id}/test", response_model=dict)
async def test_webhook(
    webhook_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("webhooks:manage")),
) -> dict:
    """Send a test event to webhook"""
    from app.core.webhooks import create_webhook_payload, send_webhook

    result = await session.execute(
        select(Webhook).where(Webhook.id == webhook_id)
    )
    webhook = result.scalar_one_or_none()

    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )

    # Create test payload
    payload = create_webhook_payload(
        event_type="test",
        resource_type="webhook",
        resource_id=webhook_id,
        data={"message": "This is a test webhook delivery"},
    )

    # Create delivery record
    delivery = WebhookDelivery(
        webhook_id=webhook_id,
        event_type="test",
        event_id=f"test_{secrets.token_hex(8)}",
        payload=payload,
        status="pending",
    )
    session.add(delivery)
    await session.flush()
    await session.refresh(delivery)

    # Send webhook
    success, status_code, error = await send_webhook(webhook, delivery)

    # Update delivery
    delivery.status = "success" if success else "failed"
    delivery.status_code = status_code
    delivery.error_message = error
    delivery.last_attempted_at = datetime.utcnow()
    delivery.attempt_count = 1

    if success:
        delivery.completed_at = datetime.utcnow()
        webhook.last_success_at = datetime.utcnow()
    else:
        webhook.last_failure_at = datetime.utcnow()

    await session.flush()

    return {
        "success": success,
        "status_code": status_code,
        "error": error,
        "delivery_id": delivery.id,
    }
