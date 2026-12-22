"""Client locale detection for the theme and admin auto-switching.

GET /api/geo/locale is public and cheap: the theme middleware calls it on a
visitor's first visit (and the admin in the browser), so the endpoint must
always answer 200 with a valid payload — a 500 here would break locale
switching for every new visitor. Everything that can fail (the optional GeoIP
database, odd client addresses, malformed headers) collapses into the next
fallback step:

1. the visitor's country from the GeoIP database (only when GEOIP_DB_PATH is
   configured and the client IP is public), mapped to one of the 9 regional
   locales;
2. the first supported language of the Accept-Language header;
3. the default English.
"""

import ipaddress
import math
from typing import Literal, get_args

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.core import geoip
from app.core.appearance import InterfaceLocale
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()

# The 10 interface locales of the platform; "en" is the default and is never
# produced by the GeoIP step (it is not mapped to any country)
SUPPORTED_LOCALES = frozenset(get_args(InterfaceLocale))
DEFAULT_LOCALE = "en"


class GeoLocaleResponse(BaseModel):
    """Locale detection result; `country` is the ISO2 code whenever GeoIP
    recognized the client IP, even when the locale itself came from a later
    fallback step (the country is a fact about the client, not a guess)"""

    locale: str
    source: Literal["ip", "accept-language", "default"]
    country: str | None


def client_ip(request: Request) -> str | None:
    """The visitor's IP: the first address of X-Forwarded-For when present
    (the dev/proxy setup is trusted, same as the rate limiter assumes), else
    the direct peer. None when there is no peer at all (e.g. the ASGI test
    client) — never raises on odd input.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client is not None:
        return request.client.host
    return None


def is_public_ip(ip_str: str) -> bool:
    """True for globally routable addresses only.

    Loopback, private, link-local, CGNAT and reserved ranges (and plain
    garbage that does not parse) are all False: the GeoIP step is skipped for
    them, since a mmddb lookup there is meaningless.
    """
    try:
        return ipaddress.ip_address(ip_str.strip()).is_global
    except (ValueError, AttributeError):
        return False


def parse_accept_language(header: str) -> list[tuple[str, float]]:
    """Parse an Accept-Language header into (tag, q) pairs sorted by
    preference, best first; ties keep the header order (stable sort).

    Malformed entries are dropped rather than failing the whole header —
    browsers do not send those, but this input is attacker-controlled.
    """
    parsed: list[tuple[str, float]] = []
    for part in header.split(","):
        part = part.strip()
        if not part:
            continue
        tag, _, params = part.partition(";")
        tag = tag.strip()
        if not tag:
            continue
        q = 1.0
        valid = True
        for param in params.split(";"):
            param = param.strip()
            if not param:
                continue
            if param.lower().startswith("q="):
                try:
                    q = float(param[2:])
                    if not (math.isfinite(q) and 0.0 <= q <= 1.0):
                        valid = False
                except ValueError:
                    valid = False
        if valid:
            parsed.append((tag, q))
    parsed.sort(key=lambda item: item[1], reverse=True)
    return parsed


def locale_from_accept_language(header: str | None) -> str | None:
    """First supported locale of the header, honoring q-weights and regions.

    The region and script subtags do not matter for the 10 interface locales:
    ru-RU -> ru, zh-CN/zh-TW/zh-Hans -> zh, pt-BR -> pt, es-419 -> es. Entries
    with q=0 are explicitly unacceptable per RFC 7231 and skipped. The "*"
    range matches no concrete language and is skipped too. None when nothing
    supported is found.
    """
    if not header:
        return None
    for tag, q in parse_accept_language(header):
        if q <= 0:
            break  # sorted by preference: everything after is unacceptable too
        if tag == "*":
            continue
        primary = tag.split("-")[0].strip().lower()
        if primary in SUPPORTED_LOCALES:
            return primary
    return None


def detect_locale(request: Request) -> GeoLocaleResponse:
    """The detection chain; never raises (the endpoint contract is 200)."""
    country = None
    ip = client_ip(request)
    if ip is not None and is_public_ip(ip):
        country = geoip.country_for_ip(ip)
        locale = geoip.locale_for_country(country)
        if locale is not None:
            return GeoLocaleResponse(locale=locale, source="ip", country=country)

    locale = locale_from_accept_language(request.headers.get("accept-language"))
    if locale is not None:
        return GeoLocaleResponse(locale=locale, source="accept-language", country=country)

    return GeoLocaleResponse(locale=DEFAULT_LOCALE, source="default", country=country)


@router.get("/locale", response_model=GeoLocaleResponse)
async def geo_locale(request: Request, response: Response) -> GeoLocaleResponse:
    """Detect the visitor's UI locale for the first-visit auto-switch.

    Always 200: the theme middleware depends on it for every new visitor, so
    any unexpected failure is answered with the default rather than a 500.
    The response is per-client, hence private; a short browser cache keeps the
    admin's repeated page loads from re-asking constantly.
    """
    # The answer depends on the client IP: shared caches must not serve it
    response.headers["Cache-Control"] = "private, max-age=300"
    response.headers["Vary"] = "Accept-Language"
    try:
        return detect_locale(request)
    except Exception as e:
        logger.warning("Locale detection failed, answering default", error=str(e))
        return GeoLocaleResponse(locale=DEFAULT_LOCALE, source="default", country=None)
