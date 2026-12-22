import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest

from app.config import get_settings
from app.core.datetimes import utc_now
from app.services.scheduling import process_due_content
from scripts.site_bundle import export_site, import_site
from tests.test_editorial import body
from tests.test_i18n import create_locale, add_user, bearer, roles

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
    assert client.get(PAGE).json()["fields"]["blocks"][1] == section["block"]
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
