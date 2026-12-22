"""Optional GeoIP lookup for /api/geo/locale.

The dependency is deliberately soft: neither maxminddb nor geoip2 is in
requirements.txt, because a MaxMind database is a deployment choice, not a
core feature. When GEOIP_DB_PATH is unset, the library is missing or the file
does not open, every lookup quietly answers None and the caller falls back to
the Accept-Language header — the endpoint must never fail over a missing
optional integration.

The reader is opened lazily on the first lookup and cached. A failed open is
retried at most once a minute: a database that appears later (mounted volume,
finished download) gets picked up without a restart, yet a broken path does
not cost a file open per request.

Lookups are cached per IP with a TTL: the theme middleware calls the endpoint
on every first visit, and the mmddb lookup itself may be fast, but there is no
reason to repeat it for every page view of the same visitor.
"""

import time

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ISO 3166-1 alpha-2 country code -> supported UI locale. Only the 9
# non-default locales are mapped: "en" is the default and is deliberately not
# tied to any country, so an unmapped country falls through to the
# Accept-Language header instead of forcing English.
COUNTRY_TO_LOCALE: dict[str, str] = {}

_locale_groups = {
    "ru": "RU BY KZ KG UA MD AM AZ UZ TJ TM GE",
    "zh": "CN TW HK MO",
    "es": "ES MX AR CO CL PE VE EC GT CU BO DO UY PY CR PA SV HN NI GQ",
    "fr": "FR BE LU MC SN CI ML NE BF TG BJ CD CG GA CM",
    "de": "DE AT CH LI",
    "pt": "PT BR AO MZ",
    "ja": "JP",
    "ar": "SA AE EG QA KW MA DZ TN LY SD IQ SY JO LB YE OM BH PS MR DJ KM SO TD ER",
    "hi": "IN",
}
for _locale, _countries in _locale_groups.items():
    for _country in _countries.split():
        COUNTRY_TO_LOCALE[_country] = _locale

CACHE_TTL_SECONDS = 3600.0
CACHE_MAX_SIZE = 10000
READER_RETRY_SECONDS = 60.0

# ip -> (ISO2 country or None, monotonic expiry); negative results are cached
# too, they are the common case for private networks reaching the lookup
_cache: dict[str, tuple[str | None, float]] = {}

_reader = None
_reader_path: str | None = None  # path the current reader state belongs to
_reader_retry_at = 0.0  # a failed open may be retried after this moment
_no_driver = False  # neither maxminddb nor geoip2 importable: permanent for this process


def locale_for_country(country_code: str | None) -> str | None:
    """Supported UI locale for an ISO2 country code, None when unmapped.

    Case-insensitive; anything outside the mapping (including "US"/"GB" —
    English is the default locale, not a regional one) answers None so the
    caller continues down the detection chain.
    """
    if not country_code:
        return None
    return COUNTRY_TO_LOCALE.get(country_code.strip().upper())


class _Geoip2Adapter:
    """Give a geoip2.Reader the tiny piece of the maxminddb API used here."""

    def __init__(self, reader) -> None:
        self._reader = reader

    def get(self, ip: str):
        try:
            response = self._reader.country(ip)
        except Exception:
            return None
        iso_code = response.country.iso_code or response.registered_country.iso_code
        return {"country": {"iso_code": iso_code}} if iso_code else None

    def close(self) -> None:
        try:
            self._reader.close()
        except Exception:
            pass


def _open_database(path: str):
    """Open the MMDB file with whichever optional driver is installed.

    Returns the reader, or None when neither maxminddb nor geoip2 is
    importable. Errors of the file itself (missing, corrupt) propagate to the
    caller, which treats them as a failed open with a delayed retry.
    """
    global _no_driver
    try:
        import maxminddb

        return maxminddb.open_database(path)
    except ImportError:
        pass
    try:
        import geoip2.database

        return _Geoip2Adapter(geoip2.database.Reader(path))
    except ImportError:
        _no_driver = True
        return None


def _get_reader():
    """The cached MMDB reader for the configured path, None when unavailable."""
    global _reader, _reader_path, _reader_retry_at
    if _no_driver:
        return None
    try:
        path = (get_settings().geoip_db_path or "").strip()
    except Exception:
        return None
    if not path:
        return None
    if _reader_path == path:
        if _reader is not None:
            return _reader
        if time.monotonic() < _reader_retry_at:
            return None
    try:
        reader = _open_database(path)
    except Exception as e:
        logger.warning("GeoIP database not opened, IP step skipped", path=path, error=str(e))
        reader = None
    if reader is None and _no_driver:
        return None
    # Close the reader of a previous path before replacing it
    if _reader is not None and _reader_path != path:
        try:
            _reader.close()
        except Exception:
            pass
    _reader = reader
    _reader_path = path
    if reader is None:
        _reader_retry_at = time.monotonic() + READER_RETRY_SECONDS
    return reader


def country_for_ip(ip: str) -> str | None:
    """ISO2 country code for a public IP, None when unknown or GeoIP is off.

    Never raises: this is an optional decoration of a public endpoint that
    must always answer 200, so every failure mode (no library, no file, broken
    record, unexpected driver error) collapses to None.
    """
    try:
        reader = _get_reader()
    except Exception:
        return None
    if reader is None:
        return None

    now = time.monotonic()
    cached = _cache.get(ip)
    if cached is not None and cached[1] > now:
        return cached[0]

    try:
        data = reader.get(ip)
    except Exception:
        data = None

    country = None
    if isinstance(data, dict):
        # GeoLite2-Country fills "country"; in City databases the most precise
        # answer may sit in "registered_country" (e.g. an IP registered to the
        # ISP's country while physically elsewhere)
        for section in ("country", "registered_country"):
            record = data.get(section)
            if isinstance(record, dict):
                iso_code = record.get("iso_code")
                if isinstance(iso_code, str) and len(iso_code) == 2:
                    country = iso_code.upper()
                    break

    if len(_cache) >= CACHE_MAX_SIZE:
        expired = [key for key, (_, expiry) in _cache.items() if expiry <= now]
        for key in expired:
            del _cache[key]
        if len(_cache) >= CACHE_MAX_SIZE:
            _cache.clear()
    _cache[ip] = (country, now + CACHE_TTL_SECONDS)
    return country
