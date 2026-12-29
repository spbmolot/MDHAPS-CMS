"""A public consultation, its private attachments, and a separate lead desk."""

import asyncio
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from PIL import Image
from sqlalchemy import func, select, update

from app.core.datetimes import utc_now
from app.db.delivery_models import FormDelivery
from app.db.form_models import FormChallenge, Lead, LeadFile
from app.db.session import get_session_context
from app.services import form_channels
from tests.test_api_keys import auth_key, create_key
from tests.test_content_types import create_type
from tests.test_i18n import create_locale
from tests.test_permissions import as_user, create_role

PUBLIC = "/api/public/forms/consultation"
FORMS = "/api/forms"
LEADS = "/api/leads"
FILE = ("brief.pdf", b"%PDF-1.7\n% example\n%%EOF", "application/pdf")


def field(key, kind="text", **extra):
    return {"key": key, "label": {"en": key}, "type": kind, "required": True} | extra


def definition(*fields, **extra):
    return {
        "slug": "consultation",
        "title": {"ru": "Заявка", "en": "Consultation"},
        "submit_label": {"en": "Send"},
        "fields": list(fields) or [field("email", "email")],
        "published": True,
    } | extra


def create(api, data=None):
    client, admin = api
    res = client.post(FORMS, headers=admin, json=data or definition())
    assert res.status_code == 201, res.text
    return res.json()


def stats(api):
    client, admin = api
    return client.get(FORMS, headers=admin).json()["forms"][0]


def visitor(client, *, version=1, locale="en"):
    data = {"locale": locale, "version": version}
    response = client.post(PUBLIC + "/view", json=data)
    assert response.status_code == 200, response.text
    return {
        **data,
        **response.json(),
        "consent": True,
        "website": "",
        "values": {"email": "reader@example.org"},
    }


def send(client, payload, *files, url=PUBLIC):
    return client.post(
        url + "/submit",
        files=[("payload", (None, json.dumps(payload, ensure_ascii=False))), *files],
    )


def test_form_builder_visibility_revisions_and_stats(api):
    client, admin = api
    assert client.get(FORMS).status_code == 401
    assert client.get(PUBLIC).status_code == 404
    form = create(api)
    assert form["views"] == form["submissions"] == 0
    assert form["created_at"].endswith("Z") and form["updated_at"].endswith("Z")
    url = FORMS + "/" + form["id"]
    assert client.post(FORMS, headers=admin, json=definition()).status_code == 409
    visible = client.get(PUBLIC).json()
    assert set(visible) == {"slug", "version", "title", "description", "submit_label", "fields"}
    assert stats(api)["views"] == 0
    first = visitor(client)
    assert send(client, first).json() == {"ok": True}
    assert stats(api)["counts"] == {"new": 1}
    assert stats(api)["submissions"] == stats(api)["views"] == 1
    old = visitor(client)
    change = definition(field("other"), version=1)
    assert client.put(url, headers=admin, json={**change, "slug": "other"}).status_code == 422
    result = client.put(url, headers=admin, json=change)
    assert result.status_code == 200, result.text
    assert result.json()["version"] == 2
    assert client.put(url, headers=admin, json=change).status_code == 409
    assert send(client, old).json()["detail"]["code"] == "version_conflict"
    assert client.get(LEADS, headers=admin).json()["items"][0]["fields"] == visible["fields"]
    latest = visitor(client, version=2)
    hide = {**change, "version": 2, "published": False}
    assert client.put(url, headers=admin, json=hide).status_code == 200
    assert client.get(PUBLIC).status_code == 404
    assert client.post(PUBLIC + "/view", json={"locale": "en", "version": 3}).status_code == 404
    assert send(client, latest).status_code == 404


def test_builder_rejects_invalid_fields_channels_and_conditions(api):
    client, admin = api
    choice = {"value": "foo", "label": {"en": "Choice"}}
    check = field("ok", "checkbox")
    child = field("name", condition={"field": "ok", "value": "true"})
    examples = [
        definition(slug="../s"),
        definition(submit_label={"en": " "}),
        definition(title={"xx": "abc"}),
        definition(channels=["crm"]),
        definition(channels=["telegram", "telegram"]),
        definition(field("a"), field("a")),
        definition(field("file1", "file"), field("file2", "file"), field("file3", "file")),
        definition(field("msg", "html")),
        definition(field("x", "select", options=[])),
        definition(field("x", "select", options=[choice, choice])),
        definition(field("x", "service", options=[choice])),
        definition(child, check),
        definition(field("ok"), child),
        definition(field("ok", "select", options=[choice]), child),
        definition(field("ok", "checkbox", condition={"field": "ok", "value": "false"})),
    ]
    for item in examples:
        assert client.post(FORMS, headers=admin, json=item).status_code == 422
    assert not client.get(FORMS, headers=admin).json()["forms"]


def test_chained_conditions_are_enforced_on_the_server(api):
    client, _ = api
    create(
        api,
        definition(
            field(
                "contact",
                "select",
                options=[{"value": value, "label": {"en": value}} for value in ("email", "phone")],
            ),
            field(
                "date", "checkbox", required=False, condition={"field": "contact", "value": "phone"}
            ),
            field("phone", "tel", condition={"field": "date", "value": "false"}),
            field("email", "email", condition={"field": "contact", "value": "email"}),
        ),
    )
    data = visitor(client)
    for values in (
        {"contact": "wrong"},
        {"contact": "email", "email": "bad"},
        {"contact": "email", "email": "ok@example.org", "phone": "123456"},
        {"contact": "email", "email": "ok@example.org", "date": "false"},
        {"contact": "email", "email": "ok@example.org", "admin": "true"},
        {"contact": "phone", "date": "false"},
        {"contact": "phone", "phone": "bad-number"},
        {"contact": "phone", "date": "true", "phone": "123456"},
    ):
        bad = send(client, {**data, "values": values})
        assert bad.status_code == 422
    valid = send(client, {**data, "values": {"contact": "phone", "phone": "+1 343 8888"}})
    assert valid.status_code == 201, valid.text
    ok = send(
        client, {**visitor(client), "values": {"contact": "email", "email": "ok@example.org"}}
    )
    assert ok.status_code == 201
    assert stats(api)["submissions"] == 2


def test_one_view_one_submission_even_after_erasure_and_validation_failures(api):
    client, admin = api
    create(api)
    create(api, definition(slug="other"))
    payload = visitor(client)
    assert send(client, dict(payload, website="bot")).status_code == 429
    assert send(client, dict(payload, consent=False)).status_code == 422
    assert send(client, dict(payload, consent="yes")).status_code == 422
    assert send(client, dict(payload, locale="es")).status_code == 409
    assert send(client, payload, url="/api/public/forms/other").status_code == 409
    assert send(client, dict(payload, token="made-up")).status_code == 409
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: send(client, payload).status_code, range(2)))
    assert sorted(results) == [201, 409]
    lead = client.get(LEADS, headers=admin).json()["items"][0]
    url = LEADS + "/" + lead["id"]
    assert client.delete(url, headers=admin, params={"version": 1}).status_code == 204
    assert send(client, payload).status_code == 409


def test_expiry_rate_and_no_echo_of_submitted_data(api, monkeypatch):
    client, _ = api
    create(api)
    fixed = utc_now()
    monkeypatch.setattr("app.services.form_submissions.utc_now", lambda: fixed)
    payload = visitor(client)

    async def expire():
        async with get_session_context() as session:
            await session.execute(
                update(FormChallenge).values(expires_at=fixed - timedelta(seconds=1))
            )
            await session.commit()

    asyncio.run(expire())
    assert send(client, payload).json()["detail"]["code"] == "token_expired"
    for _ in range(9):
        rejected = send(client, {**payload, "consent": None})
        assert rejected.status_code == 422
        assert "reader" not in rejected.text
    limited = send(client, visitor(client))
    assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1
    assert stats(api)["submissions"] == 0


def test_inbox_is_private_versioned_and_erases_files_jobs_and_history(api, monkeypatch):
    client, admin = api
    routes = {"email": "mail-desk", "crm": "customer-system"}
    monkeypatch.setattr(form_channels, "destinations", lambda _: routes)
    form = create(api, definition(field("name"), field("brief", "file"), channels=list(routes)))
    api_key = auth_key(create_key(client, admin, ["*"])["key"])
    builder_role = create_role(client, admin, "builder", ["forms:manage"])
    _, builder = as_user(client, admin, "creator", builder_role)
    desk_role = create_role(client, admin, "desk", ["leads:manage"])
    uid, desk = as_user(client, admin, "operator", desk_role)

    assert client.get(FORMS, headers=api_key).status_code == 403
    assert client.get(FORMS, headers=desk).status_code == 200
    assert client.get(FORMS + "/options", headers=desk).status_code == 403
    assert client.get(FORMS + "/options", headers=builder).status_code == 200
    assert client.post(FORMS, headers=desk, json=definition()).status_code == 403
    assert client.get(LEADS, headers=builder).status_code == 403
    assert client.get(LEADS, headers=api_key).status_code == 403
    assert client.get(LEADS).status_code == 401
    del routes["crm"]
    data = {**visitor(client, locale="hi"), "values": {"name": "नमस्ते"}}
    assert send(client, data, ("file_brief", FILE)).status_code == 201
    leads = client.get(LEADS, headers=desk, params={"form_id": form["id"], "status": "new"})
    assert leads.status_code == 200, leads.text
    (item,) = leads.json()["items"]
    assert item["locale"] == "hi" and item["consent_at"]
    assert item["created_at"].endswith("Z") and item["consent_at"].endswith("Z")
    assert item["values"] == data["values"]
    assert item["deliveries"] == [
        {"channel": "crm", "status": "failed", "attempts": 0},
        {"channel": "email", "status": "pending", "attempts": 0},
    ]
    assert "mail-desk" not in leads.text and "नमस्ते" not in client.get(FORMS, headers=builder).text
    assert client.get(LEADS, headers=desk, params={"status": "won"}).json()["total"] == 0
    assert client.get(LEADS, headers=desk, params={"form_id": "other"}).json()["total"] == 0
    details = LEADS + "/" + item["id"]
    assert client.get(details, headers=desk).json() == item
    (attachment,) = item["files"]
    assert set(attachment) == {"id", "key", "name", "size"}
    file_url = details + "/files/" + attachment["id"]
    assert client.get(file_url).status_code == 401
    assert client.get(file_url, headers=builder).status_code == 403
    assert client.get(LEADS + "/wrong/files/" + attachment["id"], headers=desk).status_code == 404
    response = client.get(file_url, headers=desk)
    assert response.content == FILE[1]
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["content-type"] == "application/octet-stream"
    assert "no-store" in response.headers["cache-control"]

    routes["crm"] = "customer-system"
    assert client.post(details + "/retry", headers=desk).json() == {"queued": 1}
    update_lead = {"version": 1, "status": "spam", "note": "private-note"}
    assert client.patch(details, headers=builder, json=update_lead).status_code == 403
    changed = client.patch(details, headers=desk, json=update_lead)
    assert changed.status_code == 200 and changed.json()["history"][-1]["actor_id"] == uid
    assert changed.json()["version"] == 2 and changed.json()["note"] == "private-note"
    assert all(job["status"] == "failed" for job in changed.json()["deliveries"])
    assert stats(api)["counts"] == {"spam": 1} and stats(api)["submissions"] == 0
    assert client.post(details + "/retry", headers=desk).status_code == 409
    assert client.patch(details, headers=desk, json=update_lead).status_code == 409
    assert client.delete(details, headers=desk, params={"version": 1}).status_code == 409
    assert client.get(details, headers=desk).json() == changed.json()
    assert client.get(file_url, headers=desk).content == FILE[1]
    assert (
        client.patch(
            details, headers=desk, json=dict(update_lead, version=2, status="won")
        ).status_code
        == 200
    )
    assert stats(api)["counts"] == {"won": 1} and stats(api)["submissions"] == 1
    assert client.delete(details, headers=desk, params={"version": 3}).status_code == 204
    assert client.get(details, headers=desk).status_code == 404
    assert client.get(file_url, headers=desk).status_code == 404
    audit = client.get("/api/audit-log", headers=admin)
    assert "private-note" not in audit.text and "नमस्ते" not in audit.text
    assert "lead.delete" in audit.text

    async def erased():
        async with get_session_context() as session:
            for model in (Lead, LeadFile, FormDelivery):
                assert not await session.scalar(select(func.count()).select_from(model))

    asyncio.run(erased())


def test_file_validation_and_only_visible_private_fields(api):
    client, admin = api
    create(
        api,
        definition(
            field("include", "checkbox", required=False),
            field("brief", "file", condition={"field": "include", "value": "true"}),
            field("image", "file", required=False),
        ),
    )
    data = {**visitor(client), "values": {"include": "true"}}
    assert send(client, data).status_code == 422
    assert send(client, {**data, "values": {}}, ("file_brief", FILE)).status_code == 422
    assert send(client, data, ("file_brief", FILE), ("file_other", FILE)).status_code == 422
    assert send(client, data, ("file_brief", FILE), ("file_brief", FILE)).status_code == 422
    for name, content in (
        ("broken.pdf", b"<svg/>"),
        ("../foo.pdf", FILE[1]),
        ("broken.png", FILE[1]),
    ):
        assert send(client, data, ("file_brief", (name, content))).status_code == 422
    big = ("big.pdf", b"a" * (5 * 1024 * 1024 + 1))
    assert send(client, data, ("file_brief", big)).status_code == 413
    huge = ("body.png", b"a" * (11 * 1024 * 1024))
    assert send(client, data, ("file_brief", huge)).status_code == 413

    def picture(fmt):
        buf = io.BytesIO()
        Image.new("RGB", (2, 2)).save(buf, fmt)
        return buf.getvalue()

    upload = send(
        client,
        data,
        ("file_brief", ("図面.png", picture("PNG"))),
        ("file_image", ("Фото.jpg", picture("JPEG"))),
    )
    assert upload.status_code == 201, upload.text
    item = client.get(LEADS, headers=admin).json()["items"][0]
    assert {f["name"] for f in item["files"]} == {"図面.png", "Фото.jpg"}
    assert stats(api)["submissions"] == 1


def test_required_catalog_fields_need_published_choices_only_on_publish(api):
    client, admin = api
    options = FORMS + "/options"
    assert client.get(options).status_code == 401
    assert client.get(options, headers=admin).json() == {"service": [], "specialist": []}
    required = definition(field("offer", "service"))
    rejected = client.post(FORMS, headers=admin, json=required)
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == {
        "code": "catalog_empty",
        "field": "offer",
        "kind": "service",
    }
    draft = create(api, {**required, "published": False})
    path = FORMS + "/" + draft["id"]
    publish = definition(field("staff", "specialist"), version=1)
    blocked = client.put(path, headers=admin, json=publish)
    assert blocked.status_code == 422 and blocked.json()["detail"]["kind"] == "specialist"
    assert stats(api)["version"] == 1 and client.get(PUBLIC).status_code == 404
    optional = definition(field("staff", "specialist", required=False), version=1)
    assert client.put(path, headers=admin, json=optional).status_code == 200
    assert client.get(PUBLIC).json()["fields"][0]["options"] == []


def test_studio_uses_published_localized_choices_and_rechecks_them(api):
    client, admin = api
    create_locale(client, admin, "ru", "Russian", "Русский", is_default=True)
    create_locale(client, admin, "en", "English", "English")
    for kind in ("service", "specialist"):
        fields = [{"name": "title", "type": "text", "label": "Name"}]
        if kind == "service":
            fields.append({"name": "specialist", "type": "text", "label": "Staff"})
        create_type(client, admin, {"name": kind, "label": kind, "fields": fields})

    def add(kind, slug, title, status="published", **extra):
        response = client.post(
            "/api/content/" + kind,
            headers=admin,
            json={
                "slug": slug,
                "content_type_id": kind,
                "status": status,
                "fields": {"title": title, **extra},
            },
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    vera_id = add("specialist", "vera", "Вера")
    add("specialist", "hidden", "Hidden", status="draft")
    service = add("service", "house", "Дом", specialist="vera")
    other = add("service", "loft", "Лофт", specialist="hidden")
    for slug, content_id, title, status in (
        ("house", service, "House", "published"),
        ("loft", other, "Secret", "draft"),
    ):
        response = client.post(
            f"/api/i18n/content/service/{slug}/translations",
            headers=admin,
            json={
                "locale_code": "en",
                "fields": {"title": title},
                "status": status,
                "expected_source_version": 1,
                "expected_content_id": content_id,
            },
        )
        assert response.status_code == 201, response.text
    required = definition(field("offer", "service"), field("staff", "specialist"))
    form = create(api, required)
    public = client.get(PUBLIC, params={"locale": "en"})
    assert public.status_code == 200
    assert "hidden" not in public.text and "Secret" not in public.text
    services, specialists = public.json()["fields"]
    preview = client.get(FORMS + "/options", headers=admin, params={"locale": "en"})
    # Preview choices have the same labels, without a visitor's signed snapshots.
    for item in (services, specialists):
        assert all(o["offer"]["token"] for o in item["options"])
        assert preview.json()[item["type"]] == [
            {k: v for k, v in o.items() if k != "offer"} for o in item["options"]
        ]
    assert preview.json()["service"][0] == {
        "label": {"en": "House"},
        "value": "house",
        "specialist": "vera",
    }
    assert preview.json()["specialist"] == [{"label": {"en": "Вера"}, "value": "vera"}]
    data = visitor(client)
    assert send(client, dict(data, values={"offer": "house", "staff": "hidden"})).status_code == 422
    assert send(client, dict(data, values={"offer": "made-up", "staff": "vera"})).status_code == 422
    assert send(client, dict(data, values={"offer": "house", "staff": "vera"})).status_code == 201
    saved = client.get(LEADS, headers=admin).json()["items"][0]
    assert saved["fields"][0]["options"] == [{"value": "house", "label": {"en": "House"}}]
    assert "token" not in json.dumps(saved)
    assert saved["values"] == {"offer": "house", "staff": "vera"}
    assert stats(api)["submissions"] == 1
    check = FORMS + "/catalog-impact?content_id="
    assert client.get(check + vera_id).status_code == 401
    assert client.get(check + vera_id, headers=admin).json() == {"affected": 1}
    assert client.get(check + service, headers=admin).json() == {"affected": 0}
    assert client.post("/api/content/specialist/vera/unpublish", headers=admin).status_code == 200
    assert client.get(PUBLIC).json()["fields"][1]["options"] == []
    assert client.get(FORMS, headers=admin).json()["blocked_forms"] == [form["id"]]
    path = FORMS + "/" + form["id"]
    blocked = client.put(path, headers=admin, json=dict(required, version=1))
    assert blocked.status_code == 422 and blocked.json()["detail"]["kind"] == "specialist"
    assert stats(api)["published"] and stats(api)["version"] == 1
    assert client.post("/api/content/specialist/vera/publish", headers=admin).status_code == 200
    assert client.get(PUBLIC).json()["fields"][1]["options"][0]["value"] == "vera"
    assert client.get(FORMS, headers=admin).json()["blocked_forms"] == []
    add("specialist", "ilya", "Илья")
    assert client.get(check + vera_id, headers=admin).json() == {"affected": 0}
    assert client.post("/api/content/specialist/vera/unpublish", headers=admin).status_code == 200
    assert client.get(PUBLIC).json()["fields"][1]["options"][0]["value"] == "ilya"
    assert client.put(
        path, headers=admin, json=dict(required, version=1, published=False)
    ).is_success


def test_offer_survives_a_later_edit_but_cannot_move_between_choices(api):
    client, admin = api
    create_locale(client, admin, "ru", "Russian", "Русский", is_default=True)
    create_locale(client, admin, "en", "English", "English")
    create_type(
        client,
        admin,
        {
            "name": "service",
            "label": "Service",
            "fields": [
                {"name": "title", "type": "text", "label": "Title"},
                {"name": "duration", "type": "text", "label": "Duration"},
            ],
        },
    )
    path = "/api/content/service"
    for slug in ("house", "interior"):
        response = client.post(
            path,
            headers=admin,
            json={
                "slug": slug,
                "status": "published",
                "fields": {"title": slug, "duration": "от 12 недель"},
            },
        )
        assert response.status_code == 201, response.text
    translation = "/api/i18n/content/service/house/translations"
    assert (
        client.post(
            translation,
            headers=admin,
            json={
                "locale_code": "en",
                "status": "published",
                "fields": {"title": "House", "duration": "From 12 weeks"},
            },
        ).status_code
        == 201
    )
    create(api, definition(field("project", "service")))

    def options(**query):
        result = client.get(PUBLIC, params={"locale": "en", **query})
        assert result.status_code == 200, result.text
        return [option["offer"] for option in result.json()["fields"][0]["options"]]

    assert client.get(PUBLIC, params={"link_service": ""}).json()["fields"] == []
    assert options(link_service="absent") == []
    assert len(options(link_service="house")) == 1
    initial, _ = options()
    legacy = visitor(client)
    legacy["values"] = {"project": "house"}
    assert send(client, legacy).status_code == 201
    assert "offer" not in client.get(LEADS, headers=admin).json()["items"][0]["fields"][0]
    assert initial["duration"] == "From 12 weeks" and initial["translation_version"] == 1
    data = visitor(client)
    data["values"] = {"project": "house"}
    data["offers"] = {"project": {"current": initial["token"]}}
    # A change before submission requires a fresh confirmation, without consuming the attempt.
    assert (
        client.put(
            translation + "/en",
            headers=admin,
            json={"fields": {"title": "New house", "duration": "From 16 weeks"}},
        ).status_code
        == 200
    )
    conflict = send(client, data)
    assert conflict.status_code == 409
    diff = conflict.json()["detail"]["option"]["offer"]
    assert diff["previous"] == initial and diff["duration"] == "From 16 weeks"
    assert stats(api)["submissions"] == 1
    data["offers"]["project"] = {"current": diff["token"], "previous": initial["token"]}
    assert send(client, data).status_code == 409
    data["offers"]["project"]["confirmed"] = True
    assert send(client, data).status_code == 201
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"][0]
    assert saved["options"] == [{"value": "house", "label": {"en": "New house"}}]
    assert saved["offer"]["previous"] == {k: v for k, v in initial.items() if k != "token"}
    assert "token" not in json.dumps(saved)
    # If the offer changed between the detail page and the form, keep both.
    changed, interior = options(offer=initial["token"])
    assert changed["previous"] == initial and changed["duration"] == "From 16 weeks"
    assert "previous" not in interior
    assert "previous" not in options(offer="not-a-valid-offer")[0]
    data = visitor(client)
    data["values"] = {"project": "house"}
    for bad in (
        {},
        {"current": "invalid"},
        {"current": interior["token"]},
        {"current": changed["token"], "previous": interior["token"]},
    ):
        data["offers"] = {"project": bad} if bad else {}
        assert send(client, data).status_code == 409
    data["offers"] = {
        "project": {"current": changed["token"], "previous": initial["token"], "confirmed": True}
    }
    assert send(client, data).status_code == 201
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"][0]["offer"]
    assert saved["previous"]["duration"] == "From 12 weeks"
    assert saved["duration"] == "From 16 weeks" and saved["translation_version"] == 2
    # The current publication status is still checked against the live catalog.
    data = visitor(client)
    data.update(values={"project": "house"}, offers={"project": {"current": changed["token"]}})
    assert client.post(path + "/house/unpublish", headers=admin).status_code == 200
    assert send(client, data).status_code == 422


def test_studio_confirms_a_changed_french_offer_and_keeps_it_after_submit(api):
    from tests.test_studio_shared import STUDIO

    client, admin = api
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(client, admin, {"name": "service", **schema})
    create_locale(client, admin, "fr", "French", "Français")
    fields = {"title": "Дом", "summary": "Проект", "specialist": "vera", "minimum_weeks": 12}
    path = "/api/content/service"
    assert (
        client.post(
            path, headers=admin, json={"slug": "house", "fields": fields, "status": "published"}
        ).status_code
        == 201
    )
    tr = client.post(
        "/api/i18n/content/service/house/translations",
        headers=admin,
        json={
            "locale_code": "fr",
            "status": "published",
            "fields": {"title": "Maison", "summary": "Projet"},
        },
    )
    assert tr.status_code == 201, tr.text
    create(api, definition(field("service", "service")))

    def page():
        return client.get(path + "/house?studio_locale=fr").json()["fields"]["duration"]

    def form(**kwargs):
        result = client.get(PUBLIC, params={"locale": "fr", **kwargs})
        return result.json()["fields"][0]["options"][0]["offer"]

    before = form()
    assert page() == before["duration"] == "À partir de 12 semaines"
    data = visitor(client, locale="fr")
    data.update(values={"service": "house"}, offers={"service": {"current": before["token"]}})
    assert client.put(
        path + "/house", headers=admin, json={"fields": {"minimum_weeks": 16}}
    ).is_success
    after = form(offer=before["token"])
    assert page() == after["duration"] == "À partir de 16 semaines"
    assert after["previous"] == before
    assert send(client, data).status_code == 409
    data["offers"]["service"] = {
        "current": after["token"],
        "previous": before["token"],
        "confirmed": True,
    }
    assert send(client, data).status_code == 201
    assert client.put(
        path + "/house", headers=admin, json={"fields": {"minimum_weeks": 20}}
    ).is_success
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"][0]["offer"]
    assert saved["duration"] == "À partir de 16 semaines" and saved["version"] == 2
    assert saved["previous"]["duration"] == "À partir de 12 semaines"
    assert saved["translation_version"] == 1
    assert after["version"] == 2 and after["translation_version"] == 1
