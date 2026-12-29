"""Launch check boundaries, decisions and changes on a disposable site."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr
from sqlalchemy import select, update

from app.config import get_settings
from app.db.core_models import Content
from app.db.models import AuditLog, ContentTranslation, WordPressJob, WordPressRecord
from app.db.session import get_session_context
from app.schemas.fleet import Site
from app.services import fleet, form_channels, form_delivery, launch, themes, wp_reports
from tests.test_forms import create, definition, send, visitor
from tests.test_i18n import create_locale, create_machine_key, create_post, create_translation
from tests.test_permissions import ROLES, USERS, as_user, create_role

URL = "/api/launch"


def report(api):
    client, headers = api
    response = client.get(URL, headers=headers)
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["cache-control"]
    assert "_basis" not in response.text
    return {item["code"]: item for item in response.json()["items"]}


def decide(api, item, action, reference="QA-725", *, inline=False):
    client, headers = api
    return client.post(
        URL + "/decisions",
        params={"include_report": inline},
        headers=headers,
        json={
            "code": item["code"],
            "snapshot": item["snapshot"],
            "decision": action,
            "reference": reference,
        },
    )


def test_permissions(api):
    client, headers = api
    assert client.get(URL).status_code == 401
    key = create_machine_key(client, headers, ["content:read"])
    assert client.get(URL, headers=key).status_code == 403
    role = create_role(client, headers, "delegate", ["settings:manage"])
    _, delegated = as_user(client, headers, "delegate", role)
    assert client.get(URL, headers=delegated).status_code == 403
    assert decide((client, delegated), report(api)["approval"], "accepted").status_code == 403


def test_decisions_are_scoped_revocable_and_audited(api):
    async def records():
        async with get_session_context() as s:
            return list(await s.scalars(select(AuditLog).where(AuditLog.action == "launch.review")))

    data = report(api)
    assert data["published"]["state"] == "blocker"
    assert data["import"]["state"] == "na"
    assert data["approval"]["state"] == "warning"
    assert data["restore"]["state"] == "manual"
    assert not asyncio.run(records())
    assert decide(api, data["published"], "accepted").status_code == 409
    assert decide(api, data["restore"], "accepted").status_code == 409
    assert decide(api, data["restore"], "verified", "x@y.test").status_code == 422
    assert decide(api, data["restore"], "verified").status_code == 204
    assert decide(api, data["approval"], "accepted").status_code == 204
    assert decide(api, data["approval"], "accepted").status_code == 409
    latest = report(api)
    assert latest["approval"]["state"] == "accepted"
    assert latest["restore"]["state"] == "verified"
    assert "QA-725" not in str(latest)
    assert decide(api, latest["approval"], "revoked").status_code == 204
    assert report(api)["approval"]["state"] == "warning"
    assert decide(api, data["approval"], "accepted").status_code == 409
    audits = asyncio.run(records())
    assert len(audits) == 3 and all(x.payload["reference"] == "QA-725" for x in audits)


def test_source_changes_invalidate_exceptions(api):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    create_post(client, headers)
    row = report(api)["translations"]
    assert row["count"] == 1
    assert decide(api, row, "accepted").status_code == 204
    assert report(api)["translations"]["state"] == "accepted"
    create_post(client, headers, "another")
    assert report(api)["translations"]["state"] == "warning"
    assert decide(api, row, "accepted").status_code == 409


def test_live_form_needs_current_intake_and_human_verification(api):
    client, _ = api
    create(api)
    before = report(api)["forms"]
    assert before["state"] == "blocker"
    assert decide(api, before, "verified").status_code == 409
    assert send(client, visitor(client)).is_success
    rows = report(api)
    assert "reader@example.org" not in str(rows)
    assert rows["forms"]["state"] == "manual"
    assert decide(api, rows["forms"], "verified").status_code == 204
    assert report(api)["forms"]["state"] == "verified"


def test_unresolved_import_and_redirect_cannot_be_waived(api):
    async def prepare():
        async with get_session_context() as s:
            s.add(
                WordPressJob(
                    id="a" * 32,
                    owner="private-owner",
                    stage_id="b" * 32,
                    site="https://private.example",
                    wp_type="page",
                    media=True,
                    batch_size=100,
                    status="completed",
                )
            )
            await s.flush()
            s.add(
                WordPressRecord(
                    job_id="a" * 32,
                    kind="page",
                    wp_id=1,
                    seen=1,
                    source_url="https://private.example/page",
                    state="missing",
                )
            )

            await s.commit()

    asyncio.run(prepare())
    data = report(api)
    assert data["import"]["state"] == data["redirects"]["state"] == "blocker"
    assert "private.example" not in str(data)
    assert decide(api, data["redirects"], "verified").status_code == 409


@pytest.mark.parametrize(
    ("channel", "attribute", "replacement"),
    [
        ("crm", "form_crm_url", SecretStr("https://other.example.org/submit")),
        ("email", "form_email_to", "manager@example.org"),
        ("telegram", "form_telegram_chat_id", "-111111"),
    ],
)
def test_submission_review_requires_current_channel_receipts(
    api, monkeypatch, channel, attribute, replacement
):
    client, _ = api
    cfg = get_settings()
    for key, value in {
        "form_smtp_host": "smtp.example.org",
        "form_email_from": "forms@example.org",
        "form_email_to": "owner@example.org",
        "form_crm_url": SecretStr("https://crm.example.org/submit"),
        "form_telegram_bot_token": SecretStr("1234:test-token"),
        "form_telegram_chat_id": "-222222",
    }.items():
        monkeypatch.setattr(cfg, key, value)
    mocked = AsyncMock()
    monkeypatch.setattr(form_channels, "send", mocked)
    create(api, definition(channels=["crm", "email", "telegram"]))

    def submit():
        assert send(client, visitor(client)).status_code == 201
        assert report(api)["forms"]["state"] == "blocker"
        asyncio.run(form_delivery.run_pending(cfg))
        item = report(api)["forms"]
        assert item["state"] == "manual"
        assert decide(api, item, "verified").status_code == 204
        verified = report(api)["forms"]
        assert verified["state"] == "verified"
        return verified

    before = submit()
    original = getattr(cfg, attribute)
    assert mocked.await_count == 3
    monkeypatch.setattr(cfg, attribute, None if channel == "crm" else "")
    disabled = report(api)
    assert disabled["forms"]["state"] == disabled["delivery"]["state"] == "blocker"
    assert disabled["delivery"]["count"] == 1
    assert decide(api, disabled["forms"], "verified").status_code == 409
    assert decide(api, before, "revoked").status_code == 409

    monkeypatch.setattr(cfg, attribute, replacement)
    changed = report(api)
    assert changed["forms"]["state"] == changed["delivery"]["state"] == "blocker"
    assert decide(api, changed["forms"], "verified").status_code == 409
    assert "example.org" not in str(changed)
    assert "-111111" not in str(changed)
    assert not any(value in str(changed) for value in form_channels.destinations(cfg).values())
    assert submit()["snapshot"] != before["snapshot"]
    monkeypatch.setattr(cfg, attribute, original)
    assert report(api)["forms"]["state"] == "blocker"


def test_access_review_tracks_roles_assignments_and_activation(api):
    client, admin = api
    role = create_role(client, admin, "proofing", ["content:read"])
    other = create_role(client, admin, "desk", ["analytics:read"])
    uid, _ = as_user(client, admin, "proofreader", role)
    item = report(api)["access"]
    assert decide(api, item, "verified").status_code == 204
    previous = report(api)["access"]
    assert previous["state"] == "verified"
    assert uid not in str(previous) and "proofreader" not in str(previous)

    def patch(path, **changes):
        assert client.patch(path, headers=admin, json=changes).is_success

    patch(USERS + "/" + uid, first_name="Sam")
    assert report(api)["access"]["snapshot"] == previous["snapshot"]
    patch(ROLES + "/" + role, permissions=["analytics:read"])
    assert report(api)["access"]["state"] == "manual"
    assert decide(api, previous, "revoked").status_code == 409
    # A restored set of grants still needs a fresh handover check.
    patch(ROLES + "/" + role, permissions=["content:read"])
    for change in ({"role_id": other}, {"is_active": False}):
        item = report(api)["access"]
        assert item["state"] == "manual"
        assert decide(api, item, "verified").status_code == 204
        patch(USERS + "/" + uid, **change)
        assert report(api)["access"]["state"] == "manual"


def test_redirect_review_tracks_live_routes_and_published_state(api, monkeypatch):
    client, admin = api
    post = create_post(client, admin, slug="initial")
    source = "https://old.example.org/old"
    job_id = "c" * 32

    async def prepare():
        async with get_session_context() as session:
            session.add(
                WordPressJob(
                    id=job_id,
                    owner="test",
                    stage_id="d" * 32,
                    site="https://old.example.org",
                    wp_type="posts",
                    media=False,
                    batch_size=50,
                    status="completed",
                    phase="apply",
                )
            )
            await session.flush()
            session.add(
                WordPressRecord(
                    job_id=job_id,
                    kind="post",
                    wp_id=1,
                    seen=1,
                    source_url=source,
                    state="created",
                    content_id=post["id"],
                    target_url="/blog/initial",
                    alias="https://old.example.org/alias",
                )
            )
            await session.commit()

    async def change(**fields):
        async with get_session_context() as session:
            content = await session.get(Content, post["id"])
            for key, value in fields.items():
                setattr(content, key, value)
            await session.commit()

    async def targets():
        async with get_session_context() as session:
            job = await session.get(WordPressJob, job_id)
            return [
                r["target_url"]
                async for r in wp_reports.entries(session, job, "all", redirects=True)
            ]

    asyncio.run(prepare())
    summaries = AsyncMock(wraps=wp_reports.summary_for_job)
    monkeypatch.setattr(wp_reports, "summary_for_job", summaries)
    first = report(api)["redirects"]
    assert first["state"] == "manual"
    assert decide(api, first, "verified").status_code == 204
    old = report(api)["redirects"]
    assert old["state"] == "verified"
    assert summaries.await_count == 1
    asyncio.run(change(slug="updated"))
    current = report(api)["redirects"]
    assert summaries.await_count == 2
    assert current["state"] == "manual" and current["snapshot"] != old["snapshot"]
    assert asyncio.run(targets()) == ["/blog/updated", "/blog/updated"]
    assert decide(api, old, "revoked").status_code == 409
    assert decide(api, current, "verified").status_code == 204

    asyncio.run(change(status="draft"))
    blocked = report(api)["redirects"]
    assert blocked["state"] == "blocker" and blocked["count"] == 2
    assert decide(api, blocked, "verified").status_code == 409
    asyncio.run(change(status="published"))
    pending = report(api)["redirects"]
    assert pending["state"] == "manual"
    assert decide(api, pending, "verified").status_code == 204
    active = themes.get_active_manifest(get_settings())
    studio = themes.scan_themes(get_settings())["studio"]
    monkeypatch.setattr(wp_reports, "get_active_manifest", lambda _: ("studio", studio))
    assert report(api)["redirects"]["state"] == "blocker"
    assert asyncio.run(targets()) == ["", ""]
    theme, manifest = active
    monkeypatch.setattr(
        wp_reports, "get_active_manifest", lambda _: (theme, {**manifest, "version": "2.0.0"})
    )
    reviewed = report(api)["redirects"]
    assert reviewed["state"] == "manual"

    async def reimport():
        async with get_session_context() as session:
            job = await session.get(WordPressJob, job_id)
            job.scan += 1
            await session.commit()

    async def repair():
        async with get_session_context() as session:
            # Even a direct receipt repair without a job revision must invalidate the graph.
            receipt = await session.get(WordPressRecord, (job_id, "post", 1))
            receipt.state = "missing"
            await session.commit()

    asyncio.run(reimport())
    assert reviewed["snapshot"] != report(api)["redirects"]["snapshot"]
    asyncio.run(repair())
    assert report(api)["redirects"]["state"] == "blocker"
    assert decide(api, reviewed, "verified").status_code == 409


def test_access_review_reads_fleet_assignments_without_writes(api, monkeypatch, tmp_path):
    registry = tmp_path / "console"
    monkeypatch.setattr(get_settings(), "fleet_dir", registry)
    assert report(api)["access"]["state"] == "blocker"
    assert not registry.exists()
    with fleet._registry(registry):
        pass
    empty = report(api)["access"]
    assert empty["state"] == "manual"
    assert decide(api, empty, "verified").status_code == 204
    site = Site(id="cedar", name="Cedar", template="default", client_ids=["private-client"])
    with fleet._registry(registry) as db:
        fleet._store(db, site)
    item = report(api)["access"]
    assert item["state"] == "manual"
    assert "private-client" not in str(item) and "cedar" not in str(item)
    assert decide(api, item, "verified").status_code == 204
    assert report(api)["access"]["state"] == "verified"
    fleet.set_access(registry, "cedar", [], "operator")
    assert report(api)["access"]["state"] == "manual"
    with fleet._registry(registry) as db:
        db.execute("UPDATE projects SET data='not-json'")
    failed = report(api)["access"]
    assert failed["state"] == "blocker"
    assert decide(api, failed, "verified").status_code == 409


def test_inline_decision_reuses_checks_and_keeps_the_private_basis_hidden(api, monkeypatch):
    counts = []
    original = launch.checks

    async def track(*args):
        counts.append(1)
        return await original(*args)

    monkeypatch.setattr(launch, "checks", track)
    row = report(api)["capacity"]
    for action, expected in [("verified", "verified"), ("revoked", "manual")]:
        before = len(counts)
        response = decide(api, row, action, inline=True)
        assert response.status_code == 200, response.text
        assert len(counts) == before + 1
        assert "no-store" in response.headers["cache-control"]
        assert "_basis" not in response.text and "QA-725" not in response.text
        new = {item["code"]: item for item in response.json()["items"]}["capacity"]
        assert new["state"] == expected and new["snapshot"] != row["snapshot"]
        assert ("decided_at" in new) == (expected == "verified")
        assert decide(api, row, action, inline=True).status_code == 409
        assert new["snapshot"] == report(api)["capacity"]["snapshot"]
        row = new


def test_launch_recounts_changed_sources_and_invalidates_locale_switches(api, monkeypatch):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    first = create_post(client, headers)
    second = create_post(client, headers, "other")
    create_post(client, headers, "draft", "draft")
    invalidations = []
    original = launch.translation_totals

    async def track(session, ids):
        invalidations.append(ids)
        return await original(session, ids)

    monkeypatch.setattr(launch, "translation_totals", track)
    row = report(api)["translations"]
    assert row["count"] == 2
    assert decide(api, row, "accepted").status_code == 204
    assert report(api)["translations"]["state"] == "accepted"
    assert invalidations == [None]
    create_translation(client, headers, "hello", "ru", "published")
    assert report(api)["translations"]["count"] == 1
    assert invalidations[-1] == {first["id"]}
    assert client.delete("/api/content/post/other", headers=headers).is_success
    assert report(api)["translations"]["count"] == 0
    assert invalidations[-1] == {second["id"]}
    create_locale(client, headers, "fr", "French", "Français")
    assert report(api)["translations"]["count"] == 1
    assert invalidations == [None, {first["id"]}, {second["id"]}, None]
    assert client.put("/api/i18n/locales/fr", headers=headers, json={"is_active": False}).is_success
    assert report(api)["translations"]["count"] == 0
    assert len(invalidations) == 5 and invalidations[-1] is None
    monkeypatch.setattr(launch, "MAX_DELTA", 1)
    for slug in ("entry-a", "entry-b", "entry-c"):
        create_post(client, headers, slug)
    assert report(api)["translations"]["count"] == 3
    assert len(invalidations) == 6 and invalidations[-1] is None


def test_launch_full_counts_match_changed_rows_for_every_baseline(api):
    client, headers = api
    english = create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers)
    create_locale(client, headers, "fr", "French", "Français")
    create_locale(client, headers, "de", "German", "Deutsch")
    assert client.put("/api/i18n/locales/de", headers=headers, json={"is_active": False}).is_success
    first = create_post(client, headers)["id"]
    other = create_post(client, headers, "other")["id"]
    hidden = create_post(client, headers, "hidden", "draft")["id"]
    create_translation(client, headers, "hello", "ru", "published")
    create_translation(client, headers, "other", "ru", "draft")
    create_translation(client, headers, "other", "fr", "published")

    async def check():
        async with get_session_context() as session:
            # The first source changed text. The other only changed version,
            # and also carries a real default-language row with no baseline.
            await session.execute(
                update(Content).where(Content.id == first).values(
                    version=2, fields={"title": "New", "body": "Text"}
                )
            )
            await session.execute(update(Content).where(Content.id == other).values(version=2))
            session.add(
                ContentTranslation(
                    content_id=other,
                    locale_id=english["id"],
                    status="published",
                    fields={"title": "Unknown"},
                    source_version=None,
                )
            )
            await session.flush()
            full = await launch.translation_totals(session, None)
            assert full == await launch.translation_totals(session, {first, other, hidden})
            assert full == {first: 2, other: 2}

    asyncio.run(check())
