"""Exercise the importer against a real API, including a lost response after commit."""

import httpx
import pytest
from fastapi import HTTPException

from scripts.site_bundle import export_site, import_site
from tests import test_reuse
from tests.test_i18n import add_user, bearer

studio = test_reuse.studio


@pytest.fixture
def writes(studio, monkeypatch):
    client, _, _ = studio
    sent = []
    request = client.request

    def record(method, url, **kwargs):
        if method in {"POST", "PUT"} and "dry_run=true" not in url:
            sent.append((url, kwargs["json"].get("slug")))
        return request(method, url, **kwargs)

    monkeypatch.setattr(client, "request", record)
    return sent


def test_incompatible_theme_rejected_before_any_import_write(studio, writes, monkeypatch, tmp_path):
    client, profile, content = studio
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    target = tmp_path / profile["theme"]
    target.mkdir()
    (target / "theme.json").write_text('{"requires":{"sdk":">=2.0.0"}}', encoding="utf-8")
    before = export_site(client)
    for apply in (False, True):
        with pytest.raises(ValueError, match="extension_incompatible"):
            import_site(client, profile, apply=apply, content=content)
    assert not writes
    assert export_site(client) == before


@pytest.mark.parametrize("end", ["05:00:00Z", "13:00:00+03:00"])
def test_invalid_last_window_rejected_before_any_write(studio, writes, end):
    client, profile, content = studio
    before = export_site(client)
    content[-1].update(publish_at="2070-01-01T10:00:00Z", unpublish_at=f"2070-01-01T{end}")
    for apply in (False, True):
        with pytest.raises(HTTPException) as exc:
            import_site(client, profile, apply=apply, content=content)
        assert exc.value.status_code == 422
        assert "unpublish_at" in exc.value.detail
    assert not writes
    assert export_site(client) == before


def test_reserved_page_rejected_for_immediate_and_scheduled_publication(studio, writes):
    client, profile, content = studio
    page = content[-1]
    page["slug"] = "services"
    for status, publish_at in [("published", None), ("draft", "2070-01-01T10:00:00Z")]:
        page.update(status=status, publish_at=publish_at)
        with pytest.raises(HTTPException) as exc:
            import_site(client, profile, content=content, apply=True)
        assert exc.value.status_code == 409
        assert "services" in exc.value.detail
    assert not writes
    page["publish_at"] = None
    assert import_site(client, profile, content=[page])["new_entries"] == 1


@pytest.mark.parametrize("after", [1, 2, 3, 4, 5, 7, 11])
def test_resume_after_lost_response(studio, writes, monkeypatch, after):
    client, profile, content = studio
    # Both the applied and compared data must reflect the API's defaults and
    # conversion to UTC. Publishing immediately consumes a future publish_at.
    profile["types"]["specialist"]["fields"].append(
        {"name": "active", "type": "boolean", "label": "Active", "default": True}
    )
    content[0].update(publish_at="2070-01-01T10:00:00+03:00", meta={"n": 1})
    content[1].update(status="draft", publish_at="2070-01-01T10:00:00+03:00")
    request = client.request

    def lose_response(method, url, **kwargs):
        response = request(method, url, **kwargs)
        if len(writes) == after:
            assert response.is_success, response.text
            raise httpx.ReadTimeout("lost after commit")
        return response

    with monkeypatch.context() as patch:
        patch.setattr(client, "request", lose_response)
        with pytest.raises(httpx.ReadTimeout):
            import_site(client, profile, content=content, apply=True)
    preview = import_site(client, profile, content=content, resume=True)
    assert len(writes) == after
    assert preview["matched_entries"] == max(after - 5, 0)
    actual = import_site(client, profile, content=content, apply=True, resume=True)
    assert actual == {**preview, "applied": True}
    done = import_site(client, profile, content=content, apply=True, resume=True)
    assert not done["new_entries"] and not done["new_sections"]
    assert done["matched_entries"] == 6
    assert len(writes) == len(set(writes)) == 11
    assert export_site(client)["sections"] == profile["sections"]
    for entry in content:
        saved = client.get(f"/api/content/{entry['content_type_id']}/{entry['slug']}")
        assert saved.json()["version"] == 1


def test_resume_refuses_conflicts_and_duplicate_input_before_writing(studio, writes):
    client, profile, content = studio
    content[1]["meta"] = {"count": 1}
    import_site(client, profile, apply=True, content=content[:2])
    writes.clear()
    with pytest.raises(ValueError, match="duplicate entry"):
        import_site(client, profile, apply=True, resume=True, content=[*content, content[0]])
    with pytest.raises(ValueError, match="site profile differs"):
        import_site(
            client,
            {**profile, "settings": {"siteName": "Changed"}},
            apply=True,
            resume=True,
            content=content,
        )
    content[1]["meta"] = {"count": True}
    with pytest.raises(ValueError, match="Cannot resume content/specialist/ilya"):
        import_site(client, profile, apply=True, resume=True, content=content)
    assert not writes
    assert client.get("/api/content/service/house").status_code == 404


def test_preflight_checks_permission_to_publish(studio):
    client, profile, content = studio
    grants = ["content_types:manage", "settings:manage", "themes:manage", "content:write"]
    role = client.post("/api/admin/roles", json={"name": "importer", "permissions": grants})
    add_user(client, {}, "importer", role.json()["id"])
    client.headers.update(bearer(client, "importer"))
    before = export_site(client)
    with pytest.raises(ValueError, match="content:publish"):
        import_site(client, profile, apply=True, content=content)
    assert export_site(client) == before


def test_schema_change_after_preview_stops_import(studio, monkeypatch):
    client, profile, content = studio
    request = client.request

    def update_after_preview(method, url, **kwargs):
        response = request(method, url, **kwargs)
        if url == "/api/content-types/import?dry_run=true":
            edit = request("PUT", "/api/content-types/page", json={"label": "Edited"})
            assert edit.is_success
        return response

    monkeypatch.setattr(client, "request", update_after_preview)
    with pytest.raises(ValueError, match="schema_changed"):
        import_site(client, profile, apply=True, content=content)
    saved = export_site(client)
    assert saved["types"]["page"]["label"] == "Edited"
    assert "service" not in saved["types"]
    assert saved["theme"] == "default" and not saved["sections"]
