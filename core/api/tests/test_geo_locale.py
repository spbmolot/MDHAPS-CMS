"""Geo locale detection: the /api/geo/locale contract, Accept-Language
parsing, country-to-locale mapping, private IP skipping and X-Forwarded-For
priority.

No real MaxMind database exists in the test environment (the driver library
is not even installed): the geoip lookup is either genuinely absent — which
itself is a supported runtime mode — or replaced with a stub. The mapping and
the lookup cache are unit-tested directly against app.core.geoip.
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app.api.geo as geo
import app.core.geoip as geoip
from app.config import get_settings

SUPPORTED = {"en", "ru", "zh", "es", "fr", "de", "pt", "ja", "ar", "hi"}


@pytest.fixture(autouse=True)
def clean_geoip_cache():
    """The lookup cache is module-global; keep the tests independent"""
    geoip._cache.clear()
    yield
    geoip._cache.clear()


def stub_geoip(monkeypatch, answers: dict[str, str | None]) -> list[str]:
    """Replace the GeoIP lookup with a stub; returns the list of IPs it was called with"""
    calls = []

    def fake_country_for_ip(ip: str):
        calls.append(ip)
        return answers.get(ip)

    monkeypatch.setattr(geoip, "country_for_ip", fake_country_for_ip)
    return calls


# --- country -> locale mapping (unit, direct import) --------------------------

# The full mapping from the contract, pinned so a careless edit of one group
# is caught even though COUNTRY_TO_LOCALE is built from the same strings
EXPECTED_GROUPS = {
    "ru": "RU BY KZ KG UA MD AM AZ UZ TJ TM GE".split(),
    "zh": "CN TW HK MO".split(),
    "es": "ES MX AR CO CL PE VE EC GT CU BO DO UY PY CR PA SV HN NI GQ".split(),
    "fr": "FR BE LU MC SN CI ML NE BF TG BJ CD CG GA CM".split(),
    "de": "DE AT CH LI".split(),
    "pt": "PT BR AO MZ".split(),
    "ja": ["JP"],
    "ar": "SA AE EG QA KW MA DZ TN LY SD IQ SY JO LB YE OM BH PS MR DJ KM SO TD ER".split(),
    "hi": ["IN"],
}


def test_country_mapping_covers_every_contract_country():
    for locale, countries in EXPECTED_GROUPS.items():
        for country in countries:
            assert geoip.locale_for_country(country) == locale, f"{country} should map to {locale}"


def test_country_mapping_has_no_countries_outside_the_contract():
    contract_countries = {c for countries in EXPECTED_GROUPS.values() for c in countries}
    assert set(geoip.COUNTRY_TO_LOCALE) == contract_countries
    assert set(geoip.COUNTRY_TO_LOCALE.values()) == set(EXPECTED_GROUPS)


def test_country_mapping_unmapped_countries_return_none():
    # notably US/GB/AU: English is the default locale, not a regional one
    for country in ("US", "GB", "AU", "NL", "PL", "TR", "KR", "VN", "XX"):
        assert geoip.locale_for_country(country) is None


def test_country_mapping_is_case_insensitive_and_none_safe():
    assert geoip.locale_for_country("ru") == "ru"
    assert geoip.locale_for_country("jp") == "ja"
    assert geoip.locale_for_country(None) is None
    assert geoip.locale_for_country("") is None


# --- Accept-Language parsing (unit) -------------------------------------------


def test_parse_simple_header():
    assert geo.parse_accept_language("ru") == [("ru", 1.0)]


def test_parse_q_weights_sorted_best_first():
    parsed = geo.parse_accept_language("en;q=0.5, de;q=0.9, fr;q=0.7")
    assert [tag for tag, _ in parsed] == ["de", "fr", "en"]


def test_parse_default_q_is_one():
    parsed = geo.parse_accept_language("en;q=0.9, ru")
    assert parsed[0] == ("ru", 1.0)


def test_parse_keeps_header_order_on_equal_q():
    parsed = geo.parse_accept_language("ru;q=0.8, de;q=0.8")
    assert [tag for tag, _ in parsed] == ["ru", "de"]


def test_parse_drops_malformed_entries():
    parsed = geo.parse_accept_language("ru, ;q=0.5, ,de;q=abc, fr")
    tags = [tag for tag, _ in parsed]
    assert "de" not in tags  # invalid q value drops the entry
    assert "ru" in tags and "fr" in tags


@pytest.mark.parametrize(
    "header,expected",
    [
        ("ru", "ru"),
        ("ru-RU", "ru"),
        ("zh-CN", "zh"),
        ("zh-TW", "zh"),
        ("zh-Hans", "zh"),
        ("zh-Hant-HK", "zh"),
        ("en-US", "en"),
        ("en-GB", "en"),
        ("pt-BR", "pt"),
        ("es-419", "es"),
        ("es-MX", "es"),
        ("fr-CA", "fr"),
        ("de-AT", "de"),
        ("ar-SA", "ar"),
        ("hi-IN", "hi"),
        ("ja-JP", "ja"),
    ],
)
def test_locale_from_accept_language_regions(header, expected):
    assert geo.locale_from_accept_language(header) == expected


def test_locale_from_accept_language_picks_first_supported_by_preference():
    # ko is unsupported, so the best supported one wins even with a lower q
    assert geo.locale_from_accept_language("ko, ja;q=0.9") == "ja"
    assert geo.locale_from_accept_language("it-IT;q=0.9, es;q=0.8") == "es"


def test_locale_from_accept_language_q_zero_is_unacceptable():
    assert geo.locale_from_accept_language("ru;q=0") is None
    assert geo.locale_from_accept_language("ru;q=0, en;q=0.5") == "en"


def test_locale_from_accept_language_wildcard_is_skipped():
    assert geo.locale_from_accept_language("*") is None
    assert geo.locale_from_accept_language("*;q=1.0, ru;q=0.5") == "ru"


def test_locale_from_accept_language_unsupported_or_empty():
    assert geo.locale_from_accept_language("ko") is None
    assert geo.locale_from_accept_language("it-IT") is None
    assert geo.locale_from_accept_language("") is None
    assert geo.locale_from_accept_language(None) is None
    assert geo.locale_from_accept_language(";;;garbage") is None


# --- helpers: client IP, public/private (unit) --------------------------------


def test_client_ip_prefers_first_x_forwarded_for():
    request = SimpleNamespace(
        headers={"x-forwarded-for": "8.8.8.8, 10.0.0.1, 192.168.1.1"},
        client=None,
    )
    assert geo.client_ip(request) == "8.8.8.8"


def test_client_ip_falls_back_to_peer_host():
    request = SimpleNamespace(headers={}, client=SimpleNamespace(host="9.9.9.9"))
    assert geo.client_ip(request) == "9.9.9.9"


def test_client_ip_none_without_peer_and_header():
    # the ASGI test transport is exactly this case: no peer at all
    request = SimpleNamespace(headers={}, client=None)
    assert geo.client_ip(request) is None


@pytest.mark.parametrize(
    "ip",
    ["127.0.0.1", "10.0.0.1", "10.255.255.255", "192.168.0.1", "192.168.255.255",
     "172.16.0.1", "::1", "fc00::1", "fd00::12", "169.254.1.1", "100.64.0.1"],
)
def test_private_and_special_ips_are_not_public(ip):
    assert geo.is_public_ip(ip) is False


@pytest.mark.parametrize("ip", ["8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"])
def test_public_ips(ip):
    assert geo.is_public_ip(ip) is True


def test_unparseable_ip_is_not_public():
    assert geo.is_public_ip("garbage") is False
    assert geo.is_public_ip("") is False
    assert geo.is_public_ip("999.999.999.999") is False


# --- the geoip lookup itself (no real database in tests) ----------------------


def test_country_for_ip_none_without_configured_database(monkeypatch):
    """Without GEOIP_DB_PATH the lookup is a silent miss, not an error"""
    monkeypatch.setattr(get_settings(), "geoip_db_path", None)
    assert geoip.country_for_ip("8.8.8.8") is None


def test_country_for_ip_none_for_a_missing_database_file(monkeypatch):
    """A configured but unreadable file never raises — the fallback chain goes on"""
    monkeypatch.setattr(get_settings(), "geoip_db_path", "/no/such/file-anywhere.mmdb")
    assert geoip.country_for_ip("8.8.8.8") is None


class FakeReader:
    """Minimal stand-in for a maxminddb reader"""

    def __init__(self, records: dict[str, object]):
        self.records = records
        self.queries = []

    def get(self, ip):
        self.queries.append(ip)
        return self.records.get(ip)


def test_country_for_ip_reads_iso_code_and_normalizes_case(monkeypatch):
    reader = FakeReader({"8.8.8.8": {"country": {"iso_code": "ru"}}})
    monkeypatch.setattr(geoip, "_get_reader", lambda: reader)
    assert geoip.country_for_ip("8.8.8.8") == "RU"


def test_country_for_ip_falls_back_to_registered_country(monkeypatch):
    reader = FakeReader({"8.8.8.8": {"registered_country": {"iso_code": "BR"}}})
    monkeypatch.setattr(geoip, "_get_reader", lambda: reader)
    assert geoip.country_for_ip("8.8.8.8") == "BR"


def test_country_for_ip_caches_positive_and_negative_results(monkeypatch):
    reader = FakeReader({"8.8.8.8": {"country": {"iso_code": "JP"}}})
    monkeypatch.setattr(geoip, "_get_reader", lambda: reader)

    assert geoip.country_for_ip("8.8.8.8") == "JP"
    assert geoip.country_for_ip("8.8.8.8") == "JP"
    assert geoip.country_for_ip("9.9.9.9") is None  # unknown IP: cached as a miss
    assert geoip.country_for_ip("9.9.9.9") is None
    assert reader.queries == ["8.8.8.8", "9.9.9.9"]  # one real lookup per IP


def test_country_for_ip_survives_a_raising_reader(monkeypatch):
    class BrokenReader:
        def get(self, ip):
            raise RuntimeError("corrupt database")

    monkeypatch.setattr(geoip, "_get_reader", lambda: BrokenReader())
    assert geoip.country_for_ip("8.8.8.8") is None


# --- the endpoint -------------------------------------------------------------


def test_no_headers_answers_default(client: TestClient):
    response = client.get("/api/geo/locale")
    assert response.status_code == 200
    assert response.json() == {"locale": "en", "source": "default", "country": None}


def test_simple_accept_language(client: TestClient):
    response = client.get("/api/geo/locale", headers={"accept-language": "ru"})
    assert response.status_code == 200
    assert response.json() == {"locale": "ru", "source": "accept-language", "country": None}


def test_accept_language_with_q_weights(client: TestClient):
    response = client.get(
        "/api/geo/locale",
        headers={"accept-language": "en;q=0.5, de;q=0.9, fr;q=0.7"},
    )
    assert response.json()["locale"] == "de"
    assert response.json()["source"] == "accept-language"


def test_accept_language_with_regions(client: TestClient):
    response = client.get(
        "/api/geo/locale",
        headers={"accept-language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"},
    )
    assert response.json()["locale"] == "ru"


def test_accept_language_es_419(client: TestClient):
    response = client.get("/api/geo/locale", headers={"accept-language": "es-419"})
    assert response.json()["locale"] == "es"
    assert response.json()["source"] == "accept-language"


def test_english_from_header_is_accept_language_not_default(client: TestClient):
    """The source distinguishes a deliberate en from the fallback en"""
    response = client.get("/api/geo/locale", headers={"accept-language": "en-US,en;q=0.9"})
    assert response.json() == {"locale": "en", "source": "accept-language", "country": None}


def test_unsupported_languages_fall_to_default(client: TestClient):
    response = client.get("/api/geo/locale", headers={"accept-language": "ko, it;q=0.9"})
    assert response.status_code == 200
    assert response.json() == {"locale": "en", "source": "default", "country": None}


def test_public_endpoint_needs_no_auth(client: TestClient):
    """No Authorization header anywhere in this file: the endpoint is public
    by contract (the theme middleware has no token)"""
    response = client.get("/api/geo/locale")
    assert response.status_code == 200


def test_geoip_hit_beats_accept_language(client: TestClient, monkeypatch):
    stub_geoip(monkeypatch, {"8.8.8.8": "JP"})
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "8.8.8.8", "accept-language": "ru"},
    )
    assert response.json() == {"locale": "ja", "source": "ip", "country": "JP"}


def test_geoip_hit_for_every_mapped_group(client: TestClient, monkeypatch):
    for country, locale in [("RU", "ru"), ("CN", "zh"), ("MX", "es"), ("SN", "fr"),
                            ("CH", "de"), ("BR", "pt"), ("JP", "ja"), ("EG", "ar"), ("IN", "hi")]:
        stub_geoip(monkeypatch, {"8.8.8.8": country})
        response = client.get("/api/geo/locale", headers={"x-forwarded-for": "8.8.8.8"})
        assert response.json()["locale"] == locale
        assert response.json()["source"] == "ip"
        assert response.json()["country"] == country


def test_unmapped_country_falls_through_to_accept_language(client: TestClient, monkeypatch):
    """A known but unmapped country is still reported, the locale goes on"""
    stub_geoip(monkeypatch, {"8.8.8.8": "US"})
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "8.8.8.8", "accept-language": "ru"},
    )
    assert response.json() == {"locale": "ru", "source": "accept-language", "country": "US"}


def test_geoip_miss_falls_through(client: TestClient, monkeypatch):
    stub_geoip(monkeypatch, {"8.8.8.8": None})
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "8.8.8.8", "accept-language": "fr"},
    )
    assert response.json() == {"locale": "fr", "source": "accept-language", "country": None}


@pytest.mark.parametrize(
    "ip",
    ["127.0.0.1", "10.1.2.3", "192.168.1.1", "::1", "fc00::1", "garbage"],
)
def test_private_or_broken_ips_skip_the_geoip_step(client: TestClient, monkeypatch, ip):
    """The lookup must not even be attempted for non-public addresses"""
    calls = stub_geoip(monkeypatch, {ip: "RU"})  # would force ru/ip if consulted
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": ip, "accept-language": "de"},
    )
    assert calls == []
    assert response.json() == {"locale": "de", "source": "accept-language", "country": None}


def test_x_forwarded_for_first_address_wins(client: TestClient, monkeypatch):
    calls = stub_geoip(monkeypatch, {"8.8.8.8": "RU"})
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "8.8.8.8, 10.0.0.1, 1.1.1.1"},
    )
    assert calls == ["8.8.8.8"]
    assert response.json()["source"] == "ip"


def test_x_forwarded_for_first_private_skips_even_with_public_later(client: TestClient, monkeypatch):
    """The chain behind the first hop is the proxy's, not the visitor's"""
    calls = stub_geoip(monkeypatch, {"8.8.8.8": "RU"})
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "10.0.0.1, 8.8.8.8", "accept-language": "de"},
    )
    assert calls == []
    assert response.json()["source"] == "accept-language"


def test_no_client_and_no_forwarded_for_skips_geoip(client: TestClient, monkeypatch):
    """The test transport has no peer; with no header there is no IP at all"""
    calls = stub_geoip(monkeypatch, {})
    response = client.get("/api/geo/locale", headers={"accept-language": "pt"})
    assert calls == []
    assert response.json()["locale"] == "pt"


def test_geoip_exception_still_answers_200(client: TestClient, monkeypatch):
    def explode(ip):
        raise RuntimeError("database corruption")

    monkeypatch.setattr(geoip, "country_for_ip", explode)
    response = client.get(
        "/api/geo/locale",
        headers={"x-forwarded-for": "8.8.8.8", "accept-language": "ru"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["locale"] in SUPPORTED
    # the detection chain is intact: the failure degrades to the next step,
    # never to a 500 for the theme middleware
    assert data["source"] in ("accept-language", "default")


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"accept-language": ""},
        {"accept-language": ";;;"},
        {"accept-language": "q=0.5"},
        {"accept-language": "!!!!!!!!"},
        {"accept-language": "ru;q=abc"},
        {"x-forwarded-for": ""},
        {"x-forwarded-for": ",,,"},
        {"x-forwarded-for": "not-an-ip"},
        {"x-forwarded-for": "999.999.999.999"},
        {"accept-language": "en;q=0"},
    ],
)
def test_response_is_always_200_and_valid(client: TestClient, headers):
    response = client.get("/api/geo/locale", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"locale", "source", "country"}
    assert data["locale"] in SUPPORTED
    assert data["source"] in ("ip", "accept-language", "default")
    assert data["country"] is None or (isinstance(data["country"], str) and len(data["country"]) == 2)


@pytest.mark.parametrize(
    "accept_language",
    ["ru", "zh-CN", "es-419", "fr-FR", "de", "pt-BR", "ja", "ar-EG", "hi", "en-US",
     "ko", "", "*", "ru;q=0.4,de;q=0.9"],
)
def test_detected_locale_is_always_one_of_the_ten(client: TestClient, accept_language):
    response = client.get("/api/geo/locale", headers={"accept-language": accept_language})
    assert response.status_code == 200
    assert response.json()["locale"] in SUPPORTED


def test_answer_is_cacheable_privately_only(client: TestClient):
    """The payload is per-client-IP: shared caches must never serve it"""
    response = client.get("/api/geo/locale")
    assert "private" in response.headers.get("cache-control", "")
