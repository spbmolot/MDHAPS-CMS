"""The public offer and the editor's translation status must agree."""
import json
from copy import deepcopy
from pathlib import Path

from app.services.studio import localized_fields, week_label
from app.services.translation_state import version_differences
from tests.test_content_types import create_type
from tests.test_i18n import create_locale
from tests.test_page_builder import builder  # noqa: F401
from tests.test_translation_center import matrix

STUDIO = Path(__file__).resolve().parents[3] / "examples" / "studio"


def test_minimum_weeks_legacy_and_text():
    for n in (1, 2, 5, 11, 21, 111):
        assert week_label(n, "ru") == f"от {n} " + ("недели" if n in (1, 21) else "недель")
    assert week_label(1, "en") == "From 1 week"
    assert week_label(2, "ar") == "من أسبوعين"
    original = {"specialist": "vera", "duration": "от 16 недель"}
    old = {"specialist": "ilya", "duration": "À partir de 12 semaines"}
    result = localized_fields("service", original, old, "fr")
    assert result == {"specialist": "vera", "duration": "À partir de 16 semaines"}
    original["duration"] = "от 12 до 16 недель"
    assert localized_fields("service", original, old, "fr")["duration"] == old["duration"]


def test_shared_source_fields_are_not_translations(api):
    client, h = api
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(client, h, {"name": "service", **schema})
    create_locale(client, h, "fr", "French", "Français")
    fields = {"title": "Дом", "summary": "Проект", "specialist": "vera", "minimum_weeks": 12}
    path = "/api/content/service"
    assert client.post(path, headers=h, json={
        "slug": "house", "fields": fields, "status": "published"
    }).status_code == 201
    path += "/house"
    tr = client.post("/api/i18n/content/service/house/translations", headers=h, json={
        "locale_code": "fr", "status": "published",
        "fields": {**fields, "title": "Maison", "summary": "Projet", "minimum_weeks": 7},
    })
    assert tr.status_code == 201, tr.text
    assert tr.json()["fields"] == {"title": "Maison", "summary": "Projet"}
    assert tr.json()["progress"] == 100
    assert client.get(path + "?studio_locale=fr").json()["fields"]["duration"] == "À partir de 12 semaines"
    assert matrix(client, h, locale="fr")["counts"]["published"] == 1
    for value in (0, -1, 1.5, True, 10000):
        assert client.put(path, headers=h, json={"fields": {"minimum_weeks": value}}).status_code == 422
    assert client.put(path, headers=h, json={"fields": {
        "minimum_weeks": 16, "specialist": "ilya"
    }}).is_success
    new = client.get(path + "?studio_locale=fr").json()["fields"]
    assert new["duration"] == "À partir de 16 semaines"
    assert new["specialist"] == "ilya"
    assert matrix(client, h, locale="fr")["counts"]["published"] == 1
    compare = "/api/i18n/center/service/house/fr"
    assert client.get(compare, headers=h).json()["changes"] == []
    assert client.put(path, headers=h, json={"fields": {"summary": "Новый проект"}}).is_success
    assert matrix(client, h, locale="fr")["counts"]["stale"] == 1
    assert [c["path"] for c in client.get(compare, headers=h).json()["changes"]] == ["summary"]


def test_layout_is_retained_in_history_but_not_translation_queue(builder):  # noqa: F811
    client, h, page = builder
    create_locale(client, h)
    path = "/api/content/page/open-studio"
    source = page["fields"]["blocks"]
    translated = client.post("/api/i18n/content/page/open-studio/translations", headers=h, json={
        "locale_code": "ru", "fields": {"blocks": source}
    })
    assert translated.status_code == 201
    blocks = deepcopy(source)
    blocks[0]["_design"] = {
        "padX": 25,
        "tablet": {"hidden": True},
        "mobile": {"hidden": False, "columns": 1},
    }
    assert client.put(path, headers=h, json={"fields": {"blocks": blocks}}).is_success
    assert list(version_differences(source, blocks, []))
    assert matrix(client, h, locale="ru")["counts"]["draft"] == 1
    compare = "/api/i18n/center/page/open-studio/ru"
    assert client.get(compare, headers=h).json()["changes"] == []
    blocks[0]["title"] = "New headline"
    assert client.put(path, headers=h, json={"fields": {"blocks": blocks}}).is_success
    assert matrix(client, h, locale="ru")["counts"]["stale"] == 1
    assert [c["path"] for c in client.get(compare, headers=h).json()["changes"]] == ["blocks.0.title"]
