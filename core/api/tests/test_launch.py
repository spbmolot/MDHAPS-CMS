"""Launch check boundaries, decisions and changes on a disposable site."""
import asyncio

from sqlalchemy import select

from app.db.models import AuditLog, WordPressJob, WordPressRecord
from app.db.session import get_session_context
from tests.test_forms import create, send, visitor
from tests.test_i18n import create_locale, create_machine_key, create_post
from tests.test_permissions import as_user, create_role

URL = "/api/launch"


def report(api):
    client, headers = api
    response = client.get(URL, headers=headers)
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["cache-control"]
    assert "_basis" not in response.text
    return {item["code"]: item for item in response.json()["items"]}


def decide(api, item, action, reference="QA-725"):
    client, headers = api
    return client.post(
        URL + "/decisions",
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
