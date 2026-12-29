import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.session import get_engine
from app.services.scheduling import process_due_content
from scripts.site_bundle import export_site, import_site
from tests.test_editorial import body
from tests.test_i18n import add_user, bearer, create_locale, roles
from tests.test_page_builder import without_generated_ids

STUDIO = Path(__file__).resolve().parents[3] / "examples" / "studio"
PAGE = "/api/content/page/home"


@pytest.fixture
def studio(api, monkeypatch, tmp_path):
    client, headers = api
    client.headers.update(headers)
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    profile = json.loads((STUDIO / "site.json").read_text("utf-8"))
    content = json.loads((STUDIO / "content.json").read_text("utf-8"))
    return client, profile, content


def test_transfer(studio):
    client, profile, content = studio
    assert import_site(client, profile, content=content)["new_entries"] == 6
    assert client.get("/api/settings/theme").json()["theme"] == "default"
    assert client.get("/api/sections").json() == []
    import_site(client, profile, apply=True, content=content)
    exported = export_site(client)
    assert exported["theme"] == "studio"
    assert exported["settings"] == profile["settings"]
    assert exported["presentation"] == profile["presentation"]
    assert exported["sections"] == profile["sections"]
    assert "adminEmail" not in exported["settings"]
    assert not import_site(client, exported, apply=True)["new_sections"]
    with pytest.raises(ValueError, match="Cannot create"):
        import_site(client, exported, apply=True, content=content)
    assert client.put("/api/themes/active", json={"name": "default"}).status_code == 409
    assert client.get("/api/settings/theme").json()["theme"] == "studio"


def test_bundle_resume_ignores_only_generated_ids_and_keeps_authored_ids(studio):
    client, profile, content = studio
    page = content[-1]
    blocks = page["fields"]["blocks"]
    blocks[0]["_block_id"] = "a" * 32
    import_site(client, profile, content=content, apply=True)
    stored = client.get(PAGE).json()["fields"]["blocks"]
    assert stored[0]["_block_id"] == blocks[0]["_block_id"]
    assert stored[1]["_block_id"] != stored[0]["_block_id"]
    assert import_site(client, profile, content=content, resume=True)["matched_entries"] == len(content)
    blocks[0]["_block_id"] = "b" * 32
    with pytest.raises(ValueError, match="Cannot resume"):
        import_site(client, profile, content=content, resume=True)
    assert client.get(PAGE).json()["fields"]["blocks"] == stored


def test_studio_demo_import_needs_consent_to_switch_default(studio, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(STUDIO.parents[1]))
    from examples.studio.translations import seed_translations

    client, profile, content = studio
    import_site(client, profile, apply=True, content=content)
    create_locale(client, {}, "en", "English", "English", is_default=True)
    before = client.get("/api/i18n/locales").json()
    assert seed_translations(client, {}, dry_run=True) == 54
    assert "--set-source-ru" in capsys.readouterr().out
    with pytest.raises(ValueError, match="--set-source-ru"):
        seed_translations(client, {})
    assert client.get("/api/i18n/locales").json() == before
    assert client.get("/api/i18n/content/service/house/translations").json()["total"] == 0

    assert seed_translations(client, {}, set_source_ru=True) == 54
    locales = client.get("/api/i18n/locales").json()
    assert [row["code"] for row in locales if row["is_default"]] == ["ru"]
    counts = client.get("/api/i18n/center").json()["counts"]
    assert counts["missing"] == 0 and counts["published"] == 54
    assert seed_translations(client, {}) == 0


def test_studio_services_batch_public_only_in_one_query(studio):
    client, profile, content = studio
    import_site(client, profile, apply=True, content=content)
    create_locale(client, {}, is_default=True)
    create_locale(client, {}, "fr", "French", "Français")
    for slug, status, title in (
        ("house", "published", "Maison"),
        ("interior", "draft", "SECRET"),
        ("site", "published", "SECRET"),
    ):
        response = client.post(
            f"/api/i18n/content/service/{slug}/translations",
            json={"locale_code": "fr", "fields": {"title": title}, "status": status},
        )
        assert response.status_code == 201, response.text
    assert client.post("/api/content/service/site/unpublish").is_success
    url = "/api/public/studio/services"
    slugs = ["interior", "missing", "house", "site", "house", "vera"]
    # Even the editor must see the same public cards when previewing a page.
    data = {"slugs": slugs, "locale": "fr"}
    interior = {"slug": "interior", "title": "Интерьер", "duration": "À partir de 8 semaines"}
    house = {"slug": "house", "title": "Maison", "duration": "À partir de 12 semaines"}
    expected = {"items": [interior, None, house, None, house, None]}
    assert client.post(url, json=data).json() == expected

    headers = client.headers.pop("Authorization")
    statements = []

    def capture(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    engine = get_engine(get_settings()).sync_engine
    event.listen(engine, "before_cursor_execute", capture)
    try:
        assert client.post(url, json=data).json() == expected
        for count in (3, 12, 48):
            cards = client.post(url, json={"slugs": [f"test-{i}" for i in range(count)]})
            assert cards.json() == {"items": [None] * count}
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert len(statements) == 4
    assert client.post(url, json={"slugs": ["house"]}).json()["items"][0]["title"] == "Загородный дом"
    assert client.put(
        "/api/i18n/locales/fr", headers={"Authorization": headers}, json={"is_active": False}
    ).is_success
    assert client.post(url, json=data).json()["items"][2]["title"] == "Загородный дом"
    for invalid in ([], ["../house"], ["a" * 256], ["house"] * 101):
        assert client.post(url, json={"slugs": invalid}).status_code == 422
    assert client.post(url, json={**data, "draft_token": "ignored"}).status_code == 422


def test_section_snapshots(studio):
    client, profile, content = studio
    import_site(client, profile, apply=True, content=content)
    url = "/api/sections"
    section = client.get(url).json()[0]
    assert section["valid"]
    assert client.post(url, json=profile["sections"][0]).status_code == 409
    assert client.post(url, json={"name": "Bad", "block": {"type": "hero"}}).status_code == 422
    assert client.delete(url + "/" + section["id"]).status_code == 204
    assert client.get(url).json() == []
    assert without_generated_ids(client.get(PAGE).json()["fields"])["blocks"][1] == section["block"]
    del client.headers["Authorization"]
    assert client.get(url).status_code == 401


def test_incompatible_drafts_and_translations(studio):
    client, profile, content = studio
    profile["theme"] = "default"
    with pytest.raises(ValueError, match="service_grid"):
        import_site(client, profile, apply=True)
    assert client.post("/api/content-types/import", json=profile["types"]).is_success
    page = content[-1]
    assert client.post("/api/content/page", json=page).status_code == 409
    assert client.post("/api/content/page", json={**page, "status": "draft"}).status_code == 201
    assert client.post(PAGE + "/publish").status_code == 409
    assert client.put(PAGE, json={"status": "published"}).status_code == 409
    assert client.get(PAGE).json()["status"] == "draft"
    create_locale(client, {})
    tr = "/api/i18n/content/page/home/translations"
    data = {"locale_code": "ru", "fields": page["fields"]}
    assert client.post(tr, json={**data, "status": "published"}).status_code == 409
    assert client.post(tr, json=data).status_code == 201
    assert client.put(tr + "/ru", json={"status": "published"}).status_code == 409
    work = "/api/editorial/page/home"

    def change(action, **kwargs):
        state = client.get(work).json()
        return client.post(work, json=body(state, action, **kwargs))

    assert change("save", fields=page["fields"]).is_success
    assert change("submit").status_code == 409


def test_recheck_scheduled_after_switch(studio):
    client, profile, content = studio
    import_site(client, profile, apply=True)
    due = utc_now() + timedelta(hours=1)
    page = dict(content[-1], status="draft", publish_at=due.isoformat())
    assert client.post("/api/content/page", json=page).status_code == 201
    assert client.put("/api/themes/active", json={"name": "default"}).is_success
    assert asyncio.run(process_due_content(due + timedelta(seconds=2))) == 0
    assert client.get(PAGE).json()["status"] == "draft"
    assert client.put("/api/themes/active", json={"name": "studio"}).is_success
    assert asyncio.run(process_due_content(due + timedelta(seconds=3))) == 1


def test_section_permissions_and_old_schema(studio):
    client, profile, _ = studio
    import_site(client, profile, apply=True)
    client.post("/api/admin/roles", json={"name": "contributor"})
    add_user(client, {}, "writer", roles(client, {})["contributor"])
    writer = bearer(client, "writer")
    url = "/api/sections"
    row = client.get(url, headers=writer).json()[0]
    assert row["valid"]
    assert client.post(url, headers=writer, json=profile["sections"][0]).status_code == 403
    assert client.delete(url + "/" + row["id"], headers=writer).status_code == 403
    assert client.put(
        "/api/content-types/page", json={"fields": profile["types"]["page"]["fields"][:1]}
    ).is_success
    assert not client.get(url).json()[0]["valid"]
    assert client.delete(url + "/" + row["id"]).status_code == 204


def test_site_rejects_non_portable_settings_and_conflicts(studio):
    client, profile, _ = studio
    profile["settings"]["registrationEnabled"] = True
    with pytest.raises(ValueError, match="non-portable"):
        import_site(client, profile, apply=True)
    del profile["settings"]["registrationEnabled"]
    import_site(client, profile, apply=True)
    profile["sections"][0]["block"]["title"] = "Other"
    profile["settings"]["siteName"] = "Other"
    with pytest.raises(ValueError, match="Section name conflict"):
        import_site(client, profile, apply=True)
    assert client.get("/api/admin/settings").json()["siteName"] == "Форма"
