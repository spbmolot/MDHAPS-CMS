"""Plugins on the API side, against a fake plugin host.

The real host (Node.js, core/plugin-host) has its own tests; the browser e2e
test runs both together.
"""

import pytest

import app.api.plugin_routes as plugin_routes_api
import app.api.plugins as plugins_api
import app.services.plugins as plugins_service
from app.services.plugins import PluginHostUnavailable
from tests.test_security import add_user, bearer, ensure_roles, login

SEO = {
    "slug": "seo",
    "name": "SEO",
    "version": "1.0.0",
    "description": "Meta tags",
    "author": None,
    "homepage": None,
    "settings": {
        "type": "object",
        "properties": {
            "siteUrl": {"type": "string", "title": "Site URL"},
            "maxLength": {"type": "integer", "default": 160, "minimum": 50},
            "apiSecret": {"type": "string", "format": "password", "title": "API key"},
        },
        "required": ["siteUrl"],
    },
    "contentTypes": [
        {"name": "landing", "label": "Landing", "fields": [{"name": "headline", "type": "text", "label": "Headline"}]}
    ],
    "fields": {"post": [{"name": "meta_description", "type": "textarea", "label": "Meta description"}]},
    "hooks": ["content.beforeSave", "content.beforeDelete", "content.created", "content.published"],
    "routes": [
        {"method": "GET", "path": "/sitemap.xml", "auth": "public"},
        {"method": "POST", "path": "/rebuild/:type", "auth": "admin"},
        {"method": "POST", "path": "/translate", "auth": "editor"},
        {"method": "POST", "path": "/report", "auth": "admin"},
        {"method": "POST", "path": "/suggest", "auth": "user"},
    ],
    "adminActions": [
        {"id": "translate", "label": "AI translate", "labels": {"ru": "Перевести с ИИ"},
         "placement": "translation-editor", "route": "/translate", "auth": "editor"},
        {"id": "site-report", "label": "Site report", "placement": "content-editor",
         "route": "/report", "auth": "admin"},
        {"id": "suggest", "label": "Suggest", "placement": "content-editor",
         "route": "/suggest", "auth": "user"},
    ],
    "error": None,
}
BROKEN = {**SEO, "slug": "broken", "name": "Broken", "settings": None, "contentTypes": [], "fields": {},
          "hooks": [], "routes": [], "error": "failed to load: SyntaxError"}


class FakeHost:
    """Answers like core/plugin-host; `before` decides what a before-hook returns."""

    def __init__(self):
        self.plugins = [SEO, BROKEN]
        self.calls: list[tuple] = []
        self.down = False
        self.before = lambda hook, payload: {"ok": True, "payload": payload}

    async def list_plugins(self):
        if self.down:
            raise PluginHostUnavailable("down")
        return self.plugins

    async def run_hook(self, hook, calls, payload, caller):
        self.calls.append((hook, calls, payload, caller))
        if self.down:
            raise PluginHostUnavailable("down")
        if hook.startswith("content.before"):
            return self.before(hook, payload)
        return {"results": [{"slug": c["slug"], "ok": True} for c in calls]}

    async def run_route(self, slug, settings, request, caller):
        self.calls.append(("route", slug, settings, request, caller))
        if self.down:
            raise PluginHostUnavailable("down")
        return {
            "status": 200,
            "headers": {"content-type": "application/xml", "x-internal": "dropped"},
            "body": f"<urlset site='{settings['siteUrl']}' path='{request['path']}'/>",
        }


@pytest.fixture
def host(monkeypatch):
    fake = FakeHost()
    for module in (plugins_service, plugins_api, plugin_routes_api):
        monkeypatch.setattr(module, "get_plugin_host", lambda: fake)
    return fake


@pytest.fixture
def seo(api, host):
    """SEO synced, configured and enabled."""
    client, root = api
    assert client.post("/api/plugins/sync", headers=root).status_code == 200
    client.put("/api/plugins/seo/settings", headers=root, json={"siteUrl": "https://example.com"})
    assert client.post("/api/plugins/seo/enable", headers=root).status_code == 200
    host.calls.clear()
    return client, root


def create_post(client, headers, slug="hello", **fields):
    return client.post(
        "/api/content/post",
        headers=headers,
        json={"content_type_id": "post", "slug": slug, "status": "draft", "fields": {"title": "Hi", "body": "Body", **fields}},
    )


# --- registry and settings --------------------------------------------------------

def test_sync_lists_installed_plugins_with_load_errors(api, host):
    client, root = api
    listed = client.post("/api/plugins/sync", headers=root).json()
    assert listed["host_configured"] is True
    by_slug = {p["slug"]: p for p in listed["items"]}
    assert by_slug["seo"]["routes"][0] == {"method": "GET", "path": "/sitemap.xml", "auth": "public"}
    assert by_slug["seo"]["content_types"] == ["landing"]
    assert by_slug["seo"]["extra_fields"] == {"post": ["meta_description"]}
    assert by_slug["broken"]["load_error"] == "failed to load: SyntaxError"

    refused = client.post("/api/plugins/broken/enable", headers=root)
    assert refused.status_code == 409 and "failed to load" in refused.json()["detail"]


def test_incompatible_plugin_rejects_entire_sync_before_registry_changes(seo, host):
    client, admin = seo
    previous = client.get("/api/plugins", headers=admin).json()
    for error in (
        {"requires": {"pluginApi": ">=2.0.0"}},
        {"requires": {"capabilities": ["pageBlocks"]}},
        {"errorCode": "extension_incompatible"},
    ):
        host.plugins = [
            {**SEO, "version": "2.0.0"},
            {**SEO, "slug": "new"},
            {**SEO, "slug": "candidate", **error},
        ]
        response = client.post("/api/plugins/sync", headers=admin)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "extension_incompatible"
        assert client.get("/api/plugins", headers=admin).json() == previous


def test_plugin_requires_are_rechecked_on_enable(api, host, monkeypatch):
    from app.config import get_settings

    client, admin = api
    url = "/api/plugins/check-compatibility"
    # Sync on a supported 1.x HTTP API, then attempt activation after upgrading.
    monkeypatch.setattr(get_settings(), "api_version", "1.9.0")
    candidate = {
        "name": "Example",
        "version": "1.0.0",
        "slug": "example",
        "requires": {"api": "^1.8.0", "pluginApi": "^1.2.0", "capabilities": ["routes"]},
    }
    response = client.post(url, headers=admin, json=candidate)
    assert response.status_code == 200
    assert response.json()["versions"]["pluginApi"] == "1.2.0"
    assert client.get("/api/plugins", headers=admin).json()["items"] == []
    host.plugins = [candidate]
    assert client.post("/api/plugins/sync", headers=admin).status_code == 200
    monkeypatch.setattr(get_settings(), "api_version", "2.0.0-beta.1")
    assert client.post(url, headers=admin, json=candidate).status_code == 409
    refused = client.post("/api/plugins/example/enable", headers=admin)
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "extension_incompatible"
    assert not client.get("/api/plugins/example", headers=admin).json()["is_enabled"]


def test_plugins_are_admin_only(api, host):
    client, root = api
    ids = ensure_roles(client, root)
    add_user(client, root, "ed", ids["editor"])
    editor = bearer(login(client, "ed").json())
    assert client.get("/api/plugins", headers=editor).status_code == 403
    assert client.get("/api/plugins/seo/settings", headers=editor).status_code == 403


def test_settings_follow_the_schema(api, host):
    client, root = api
    client.post("/api/plugins/sync", headers=root)

    # a required setting is missing
    early = client.post("/api/plugins/seo/enable", headers=root)
    assert early.status_code == 409 and "siteUrl: required" in early.json()["detail"]

    assert client.put("/api/plugins/seo/settings", headers=root, json={"siteUrl": 5}).status_code == 422
    assert client.put("/api/plugins/seo/settings", headers=root,
                      json={"siteUrl": "https://x", "maxLength": 10}).status_code == 422
    assert client.put("/api/plugins/seo/settings", headers=root,
                      json={"siteUrl": "https://x", "nope": 1}).status_code == 422

    saved = client.put("/api/plugins/seo/settings", headers=root, json={"siteUrl": "https://x"})
    assert saved.json()["settings"] == {"siteUrl": "https://x", "maxLength": 160}
    assert client.post("/api/plugins/seo/enable", headers=root).status_code == 200


def test_vanished_plugins_can_be_forgotten(api, host):
    client, root = api
    client.post("/api/plugins/sync", headers=root)
    assert client.delete("/api/plugins/seo", headers=root).status_code == 409

    host.plugins = [BROKEN]
    listed = client.post("/api/plugins/sync", headers=root).json()
    assert {p["slug"]: p["is_available"] for p in listed["items"]} == {"broken": True, "seo": False}
    assert client.post("/api/plugins/seo/enable", headers=root).status_code == 409
    assert client.delete("/api/plugins/seo", headers=root).status_code == 204


# --- hooks -----------------------------------------------------------------------

def test_before_save_can_change_fields(seo, host):
    client, root = seo

    def add_meta(hook, payload):
        fields = {**payload["fields"], "meta_description": payload["fields"]["title"].upper()}
        return {"ok": True, "payload": {**payload, "fields": fields, "slug": "ignored"}}

    host.before = add_meta
    created = create_post(client, root)
    assert created.status_code == 201, created.text
    assert created.json()["fields"] == {"title": "Hi", "body": "Body", "meta_description": "HI"}
    assert created.json()["slug"] == "hello"  # slug is not the plugin's to change

    hook, calls, payload, caller = host.calls[0]
    assert hook == "content.beforeSave"
    assert calls == [{"slug": "seo", "settings": {"siteUrl": "https://example.com"}}]
    assert payload["isNew"] is True and payload["previous"] is None
    assert caller.user.role == "super_admin" and caller.token == root["Authorization"][7:]

    host.calls.clear()
    client.put("/api/content/post/hello", headers=root, json={"fields": {"title": "Changed"}})
    payload = host.calls[0][2]
    assert payload["isNew"] is False and payload["previous"]["fields"]["title"] == "Hi"


def test_machine_api_key_is_not_forwarded_to_the_plugin_host(seo, host):
    client, root = seo
    created = client.post(
        "/api/api-keys",
        headers=root,
        json={"name": "machine writer", "scopes": ["write:content"]},
    )
    assert created.status_code == 201, created.text
    machine = {"Authorization": f"Bearer {created.json()['key']}"}

    response = create_post(client, machine, slug="machine-post")
    assert response.status_code == 201, response.text
    caller = host.calls[0][3]
    assert caller.user.auth_type == "api_key"
    assert caller.token is None


def test_before_save_refusal_and_failure_stop_the_save(seo, host):
    client, root = seo
    host.before = lambda hook, payload: {"ok": False, "kind": "rejected", "plugin": "seo",
                                         "message": "Add a meta description"}
    refused = create_post(client, root)
    assert refused.status_code == 422 and refused.json()["detail"] == "Add a meta description"

    host.before = lambda hook, payload: {"ok": False, "kind": "failed", "plugin": "seo", "message": "boom"}
    failed = create_post(client, root)
    assert failed.status_code == 502 and "seo" in failed.json()["detail"]

    assert client.get("/api/content/post/hello", headers=root).status_code == 404


def test_publishing_runs_before_save_with_the_new_status(seo, host):
    client, root = seo
    create_post(client, root)
    host.calls.clear()
    host.before = lambda hook, payload: {"ok": False, "kind": "rejected", "plugin": "seo", "message": "not yet"}
    refused = client.post("/api/content/post/hello/publish", headers=root)
    assert refused.status_code == 422
    assert host.calls[0][2]["status"] == "published"
    assert client.get("/api/content/post/hello", headers=root).json()["status"] == "draft"


def test_before_delete_can_refuse(seo, host):
    client, root = seo
    create_post(client, root)
    host.before = lambda hook, payload: (
        {"ok": False, "kind": "rejected", "plugin": "seo", "message": "keep it"}
        if hook == "content.beforeDelete" else {"ok": True, "payload": payload}
    )
    assert client.delete("/api/content/post/hello", headers=root).status_code == 422
    assert client.get("/api/content/post/hello", headers=root).status_code == 200


def test_saves_fail_closed_while_the_host_is_down(seo, host):
    client, root = seo
    host.down = True
    down = create_post(client, root)
    assert down.status_code == 503
    assert client.get("/api/content/post/hello", headers=root).status_code == 404

    # without enabled plugins on the hook nothing is asked of the host
    client.post("/api/plugins/seo/disable", headers=root)
    host.calls.clear()
    assert create_post(client, root).status_code == 201
    assert host.calls == []


def test_after_hooks_receive_committed_changes(seo, host):
    client, root = seo
    created = create_post(client, root).json()
    client.post("/api/content/post/hello/publish", headers=root)
    after = [(c[0], c[2]["id"]) for c in host.calls if not c[0].startswith("content.before")]
    assert ("content.created", created["id"]) in after
    assert ("content.published", created["id"]) in after
    # "content.updated" has no subscriber in the manifest, so it is not sent
    assert all(hook in SEO["hooks"] for hook, _ in after)


# --- routes ----------------------------------------------------------------------

def test_public_route_is_proxied_and_sandboxed(seo, host):
    client, _ = seo
    response = client.get("/api/ext/seo/sitemap.xml?page=2")
    assert response.status_code == 200
    assert response.text == "<urlset site='https://example.com' path='/sitemap.xml'/>"
    assert response.headers["content-type"] == "application/xml"
    assert "x-internal" not in response.headers
    assert "sandbox" in response.headers["content-security-policy"]
    request = host.calls[-1][3]
    assert request["query"] == {"page": "2"} and host.calls[-1][4].user is None


def test_route_auth_is_checked_by_the_api(seo, host):
    client, root = seo
    ids = ensure_roles(client, root)
    add_user(client, root, "ed", ids["editor"])
    editor = bearer(login(client, "ed").json())

    assert client.post("/api/ext/seo/rebuild/post").status_code == 401
    assert client.post("/api/ext/seo/rebuild/post", headers=editor).status_code == 403
    host.calls.clear()
    assert client.post("/api/ext/seo/rebuild/post", headers=root, json={"all": True}).status_code == 200
    assert host.calls[0][3]["body"] == {"all": True}
    assert client.get("/api/ext/seo/unknown").status_code == 404
    assert client.get("/api/ext/broken/sitemap.xml").status_code == 404


def test_fleet_clients_do_not_get_cms_plugin_access(seo, host, tmp_path, monkeypatch):
    from app.config import get_settings
    from tests.test_fleet import account

    client, root = seo
    monkeypatch.setattr(get_settings(), "fleet_dir", tmp_path)
    _, headers = account(client, root, "client")
    assert client.get("/api/plugins/capabilities", headers=headers).json() == {"actions": []}
    assert client.post("/api/ext/seo/suggest", headers=headers).status_code == 403
    assert client.get("/api/ext/seo/sitemap.xml", headers=headers).status_code == 200
    caller = host.calls[-1][4]
    assert caller.user is None and caller.token is None


def test_routes_of_disabled_plugins_are_gone(seo, host):
    client, root = seo
    client.post("/api/plugins/seo/disable", headers=root)
    assert client.get("/api/ext/seo/sitemap.xml").status_code == 404


# --- content types -----------------------------------------------------------------

def test_plugin_composite_validation_applies_to_added_fields_and_whole_types(seo, host):
    client, root = seo
    title = {"name": "title", "label": "Title", "type": "text", "required": True}
    hero = {"name": "hero", "label": "Hero", "children": [title]}
    blocks = {"name": "layout", "label": "Layout", "type": "blocks", "block_types": [hero]}
    manifest = {
        **SEO,
        "fields": {"post": [blocks]},
        "contentTypes": [{"name": "landing", "label": "Landing", "fields": [blocks]}],
    }
    host.plugins = [manifest]
    assert client.post("/api/plugins/sync", headers=root).status_code == 200
    for name in ("post", "landing"):
        definition = client.get(f"/api/content-types/{name}", headers=root).json()
        assert definition["fields"][-1]["source"] == "seo"
        bad = client.post(
            f"/api/content/{name}", headers=root,
            json={"slug": "bad", "fields": {"title": "T", "body": "B", "layout": [{"type": "hero"}]}},
        )
        assert bad.status_code == 422 and bad.json()["detail"][0]["field"] == "layout.0.title"

    assert create_post(client, root, layout=[{"type": "hero", "title": "Welcome"}]).status_code == 201

    def bad_hook(hook, payload):
        return {"ok": True, "payload": {**payload, "fields": {**payload["fields"], "layout": [None]}}}

    original_hook = host.before
    host.before = bad_hook
    publish = client.post("/api/content/post/hello/publish", headers=root)
    assert publish.status_code == 422 and publish.json()["detail"][0]["field"] == "layout.0"
    assert client.get("/api/content/post/hello", headers=root).json()["status"] == "draft"
    host.before = original_hook
    assert client.post("/api/content/post/hello/publish", headers=root).status_code == 200
    host.before = bad_hook
    unpublish = client.post("/api/content/post/hello/unpublish", headers=root)
    assert unpublish.status_code == 422 and unpublish.json()["detail"][0]["field"] == "layout.0"
    assert client.get("/api/content/post/hello", headers=root).json()["status"] == "published"

    # Schema errors on sync disable the broken plugin instead of breaking content forms.
    host.plugins = [{**manifest, "fields": {"post": [{**blocks, "block_types": [hero, hero]}]}}]
    synced = client.post("/api/plugins/sync", headers=root).json()["items"]
    broken = next(p for p in synced if p["slug"] == "seo")
    assert not broken["is_enabled"] and "block names must be unique" in broken["load_error"]


def test_plugin_types_and_fields_appear_while_enabled(seo, host):
    client, root = seo
    types = {t["name"]: t for t in client.get("/api/content-types", headers=root).json()}
    assert types["landing"]["source"] == "seo"
    post_fields = {f["name"]: f.get("source") for f in types["post"]["fields"]}
    assert post_fields["meta_description"] == "seo" and post_fields["title"] is None

    # plugin types are read-only; plugin fields sent back with a core type are not stored
    assert client.put("/api/content-types/landing", headers=root, json={"label": "X"}).status_code == 409
    updated = client.put("/api/content-types/post", headers=root,
                         json={"fields": types["post"]["fields"]}).json()
    assert [f["name"] for f in updated["fields"]].count("meta_description") == 1

    client.post("/api/plugins/seo/disable", headers=root)
    types = {t["name"]: t for t in client.get("/api/content-types", headers=root).json()}
    assert "landing" not in types
    assert "meta_description" not in {f["name"] for f in types["post"]["fields"]}


def test_plugin_types_and_fields_participate_in_content_validation(seo, host):
    client, root = seo

    bad_extra = create_post(client, root, slug="bad-plugin-field", meta_description=5)
    assert bad_extra.status_code == 422
    assert "meta_description" in str(bad_extra.json()["detail"])

    bad_type_field = client.post(
        "/api/content/landing",
        headers=root,
        json={"content_type_id": "landing", "slug": "bad-landing", "fields": {"headline": 5}},
    )
    assert bad_type_field.status_code == 422

    valid = client.post(
        "/api/content/landing",
        headers=root,
        json={"content_type_id": "landing", "slug": "good-landing", "fields": {"headline": "Hello"}},
    )
    assert valid.status_code == 201, valid.text


# --- capabilities ------------------------------------------------------------------

def user_headers(client, root, name, role):
    ids = ensure_roles(client, root)
    add_user(client, root, name, ids[role])
    return bearer(login(client, name).json())


def action_ids(response):
    return [a["id"] for a in response.json()["actions"]]


def test_capabilities_are_filtered_by_the_callers_role(seo, host):
    client, root = seo

    admin_actions = client.get("/api/plugins/capabilities", headers=root)
    assert admin_actions.status_code == 200
    assert action_ids(admin_actions) == ["translate", "site-report", "suggest"]
    first = admin_actions.json()["actions"][0]
    assert first == {
        "plugin": "seo",
        "plugin_label": "SEO",
        "id": "translate",
        "label": "AI translate",
        "labels": {"ru": "Перевести с ИИ"},
        "placement": "translation-editor",
        "route": "/translate",
        "auth": "editor",
    }
    # An action without translations keeps its single caption
    assert admin_actions.json()["actions"][1]["label"] == "Site report"
    assert admin_actions.json()["actions"][1]["labels"] == {}

    editor = user_headers(client, root, "cap-ed", "editor")
    assert action_ids(client.get("/api/plugins/capabilities", headers=editor)) == ["translate", "suggest"]

    contributor = user_headers(client, root, "cap-contributor", "contributor")
    assert action_ids(client.get("/api/plugins/capabilities", headers=contributor)) == ["suggest"]


def test_capabilities_require_login_and_enabled_plugins(seo, host):
    client, root = seo
    assert client.get("/api/plugins/capabilities").status_code == 401

    client.post("/api/plugins/seo/disable", headers=root)
    editor = user_headers(client, root, "cap-off", "editor")
    assert client.get("/api/plugins/capabilities", headers=editor).json()["actions"] == []


def test_invalid_admin_actions_fail_the_plugin_load(api, host):
    client, root = api
    bad = {**SEO, "slug": "bad-actions", "name": "Bad actions", "settings": None,
           "contentTypes": [], "fields": {}, "hooks": [], "routes": [],
           "adminActions": [{"id": "X!", "label": "Bad", "placement": "nowhere",
                             "route": "no-slash", "auth": "root"}]}
    host.plugins = [SEO, bad]
    listed = client.post("/api/plugins/sync", headers=root).json()
    plugin = {p["slug"]: p for p in listed["items"]}["bad-actions"]
    assert "adminActions[0]" in plugin["load_error"] and "id must be slug-like" in plugin["load_error"]
    assert client.post("/api/plugins/bad-actions/enable", headers=root).status_code == 409

    host.plugins = [SEO, {**bad, "adminActions": [{"id": "ok", "label": "Ok", "placement": "sidebar",
                                                   "route": "/ok", "auth": "editor"}]}]
    listed = client.post("/api/plugins/sync", headers=root).json()
    plugin = {p["slug"]: p for p in listed["items"]}["bad-actions"]
    assert "placement must be one of" in plugin["load_error"]

    host.plugins = [SEO, {**bad, "adminActions": [{"id": "ok", "label": "Ok", "placement": "content-editor",
                                                   "route": "ok", "auth": "editor"}]}]
    listed = client.post("/api/plugins/sync", headers=root).json()
    plugin = {p["slug"]: p for p in listed["items"]}["bad-actions"]
    assert 'route must start with "/"' in plugin["load_error"]

    for labels in (["Ок"], {"ru": ""}, {"ru": 5}, {"Русский язык": "Ок"}):
        host.plugins = [SEO, {**bad, "routes": [{"method": "POST", "path": "/ok", "auth": "editor"}],
                              "adminActions": [{"id": "ok", "label": "Ok", "labels": labels,
                                                "placement": "content-editor", "route": "/ok",
                                                "auth": "editor"}]}]
        listed = client.post("/api/plugins/sync", headers=root).json()
        plugin = {p["slug"]: p for p in listed["items"]}["bad-actions"]
        assert "adminActions[0]" in plugin["load_error"] and "labels" in plugin["load_error"]


WINDOW = {
    "fields": [{"name": "tone", "label": {"en": "Tone", "ru": "Тон"}, "type": "select", "default": "plain",
                "options": [{"value": "plain", "label": "Plain"}]}],
    "send": {"text": "selected-text", "title": "field:title"},
    "requires": [{"field": "body", "type": "richtext"}],
    "result": {"type": "list", "key": "rows", "item": "{field:path}: **{count}**",
               "more": {"key": "truncated", "text": "First 100 rows."}},
}


def window_plugin(ui):
    return {**SEO, "slug": "window", "name": "Window", "settings": None, "contentTypes": [], "fields": {},
            "hooks": [], "routes": [{"method": "POST", "path": "/run", "auth": "editor"}],
            "adminActions": [{"id": "run", "label": "Run", "placement": "content-editor",
                              "route": "/run", "auth": "editor", "ui": ui}]}


def test_a_plugin_window_reaches_the_admin_as_declared(seo, host):
    client, root = seo
    host.plugins = [SEO, window_plugin(WINDOW)]
    client.post("/api/plugins/sync", headers=root)
    assert client.post("/api/plugins/window/enable", headers=root).status_code == 200
    actions = client.get("/api/plugins/capabilities", headers=root).json()["actions"]
    assert [a.get("ui") for a in actions] == [None, None, None, WINDOW]


@pytest.mark.parametrize("ui, problem", [
    ("form", "ui must be an object"),
    ({"script": "alert(1)"}, "ui.script is not supported"),
    ({"title": {"Русский": "Окно"}}, "ui.title"),
    ({"fields": [{"name": "a b", "label": "A"}]}, "ui.fields[0].name"),
    ({"fields": [{"name": "a", "label": "A"}, {"name": "a", "label": "B"}]}, "ui.fields[1].name"),
    ({"fields": [{"name": "a", "label": "A", "type": "html"}]}, "ui.fields[0].type"),
    ({"fields": [{"name": "a", "label": "A", "type": "select"}]}, "ui.fields[0].options"),
    ({"fields": [{"name": "a", "label": "A", "type": "checkbox", "default": "yes"}]}, "ui.fields[0].default"),
    ({"send": {"text": "cookies"}}, "ui.send.text"),
    ({"requires": [{"type": "richtext"}]}, "ui.requires"),
    ({"result": {"type": "html", "key": "body"}}, "ui.result.type"),
    ({"result": {"type": "copy", "key": "url", "extension": "md"}}, "ui.result.extension is not supported"),
    ({"result": {"type": "download", "key": "file", "extension": "../x"}}, "ui.result.extension"),
    ({"result": {"type": "list", "key": "rows", "item": "no values"}}, "ui.result.item"),
])
def test_an_invalid_plugin_window_fails_the_plugin_load(api, host, ui, problem):
    client, root = api
    host.plugins = [SEO, window_plugin(ui)]
    listed = client.post("/api/plugins/sync", headers=root).json()
    error = {p["slug"]: p for p in listed["items"]}["window"]["load_error"]
    assert "adminActions[0]" in error and problem in error


def test_a_plugin_window_is_refused_in_the_media_library(api, host):
    client, root = api
    plugin = window_plugin({})
    plugin["adminActions"][0]["placement"] = "media-library"
    host.plugins = [SEO, plugin]
    listed = client.post("/api/plugins/sync", headers=root).json()
    error = {p["slug"]: p for p in listed["items"]}["window"]["load_error"]
    assert "ui is not supported in the media library" in error


# --- password-format settings -------------------------------------------------------

def host_settings(host):
    """What the plugin actually received as ctx.settings on the last route call."""
    return [c for c in host.calls if c[0] == "route"][-1][2]


def test_password_settings_are_masked_and_kept(seo, host):
    client, root = seo
    saved = client.put("/api/plugins/seo/settings", headers=root,
                       json={"siteUrl": "https://example.com", "apiSecret": "s3cret"})
    assert saved.status_code == 200
    assert saved.json()["settings"]["apiSecret"] == "********"
    assert client.get("/api/plugins/seo/settings", headers=root).json()["settings"]["apiSecret"] == "********"

    # the plugin itself still gets the real secret
    client.get("/api/ext/seo/sitemap.xml")
    assert host_settings(host)["apiSecret"] == "s3cret"

    # sending the mask back keeps the stored secret
    kept = client.put("/api/plugins/seo/settings", headers=root,
                      json={"siteUrl": "https://example.com", "apiSecret": "********"})
    assert kept.status_code == 200
    host.calls.clear()
    client.get("/api/ext/seo/sitemap.xml")
    assert host_settings(host)["apiSecret"] == "s3cret"

    # a new value replaces it
    client.put("/api/plugins/seo/settings", headers=root,
               json={"siteUrl": "https://example.com", "apiSecret": "n3w"})
    host.calls.clear()
    client.get("/api/ext/seo/sitemap.xml")
    assert host_settings(host)["apiSecret"] == "n3w"

    # an empty string clears it
    cleared = client.put("/api/plugins/seo/settings", headers=root,
                         json={"siteUrl": "https://example.com", "apiSecret": ""})
    assert cleared.status_code == 200
    assert "apiSecret" not in cleared.json()["settings"]
    host.calls.clear()
    client.get("/api/ext/seo/sitemap.xml")
    assert "apiSecret" not in host_settings(host)


def test_admin_action_must_point_at_a_declared_route(api, host):
    client, root = api
    base = {**SEO, "slug": "bad-link", "name": "Bad link", "settings": None,
            "contentTypes": [], "fields": {}, "hooks": [],
            "routes": [{"method": "POST", "path": "/translate", "auth": "editor"}]}

    # dead link: no such route in the manifest
    dead = {**base, "adminActions": [{"id": "translate", "label": "T", "placement": "translation-editor",
                                      "route": "/missing", "auth": "editor"}]}
    host.plugins = [dead]
    listed = client.post("/api/plugins/sync", headers=root).json()
    error = {p["slug"]: p for p in listed["items"]}["bad-link"]["load_error"]
    assert "no route with path /missing" in error

    # weaker auth than the route: a dead button for users the route rejects
    weak = {**base, "adminActions": [{"id": "translate", "label": "T", "placement": "translation-editor",
                                      "route": "/translate", "auth": "user"}]}
    host.plugins = [weak]
    listed = client.post("/api/plugins/sync", headers=root).json()
    error = {p["slug"]: p for p in listed["items"]}["bad-link"]["load_error"]
    assert "weaker than the route's auth" in error

    # valid: same auth, and a trailing slash on the button's route is fine
    good = {**base, "adminActions": [{"id": "translate", "label": "T", "placement": "translation-editor",
                                      "route": "/translate/", "auth": "editor"},
                                     {"id": "translate-strict", "label": "TS", "placement": "content-editor",
                                      "route": "/translate", "auth": "admin"}]}
    host.plugins = [good]
    listed = client.post("/api/plugins/sync", headers=root).json()
    plugin = {p["slug"]: p for p in listed["items"]}["bad-link"]
    assert plugin["load_error"] is None
