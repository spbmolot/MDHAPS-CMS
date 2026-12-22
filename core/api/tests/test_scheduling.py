"""Scheduled publication and unpublication."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from threading import Event

import pytest
from fastapi import BackgroundTasks

import app.services.scheduling as scheduling
from app.services.scheduling import process_due_content
from tests.test_audit_log import one_audit
from tests.test_events import add_webhook
from tests.test_sync_jobs import configure_theme, queue


def process_due(now=None) -> int:
    """Run one scheduler tick directly; tests never wait for the real interval."""
    return asyncio.run(process_due_content(now))


@pytest.fixture
def scheduler_calls(monkeypatch):
    """Observe the post-commit event pipeline without external services."""
    calls = []

    async def fake_handle_content_event(events, content, previous_slug=None):
        calls.append((list(events), dict(content), previous_slug))

    monkeypatch.setattr(scheduling, "handle_content_event", fake_handle_content_event)
    return calls


def create_post(client, headers, slug="hello", status="draft", **extra):
    payload = {
        "content_type_id": "post",
        "slug": slug,
        "status": status,
        "fields": {"title": "Hello", "body": "Body"},
    }
    payload.update(extra)
    response = client.post("/api/content/post", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def assert_iso_utc(value: str, expected: str) -> None:
    """FastAPI emits UTC as 'Z'; compare instants rather than spelling."""
    assert datetime.fromisoformat(value) == datetime.fromisoformat(expected)


def get_auth(client, headers, slug="hello"):
    response = client.get(f"/api/content/post/{slug}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_create_update_list_and_detail_return_schedule(api):
    client, headers = api
    post = create_post(
        client,
        headers,
        publish_at="2031-01-02T03:04:05",  # naive ISO means UTC
        unpublish_at="2031-01-02T08:04:05+04:00",  # aware ISO is converted to UTC
    )

    assert_iso_utc(post["publish_at"], "2031-01-02T03:04:05+00:00")
    assert_iso_utc(post["unpublish_at"], "2031-01-02T04:04:05+00:00")

    updated = client.put(
        "/api/content/post/hello",
        headers=headers,
        json={
            "publish_at": "2031-02-03T06:30:00+02:00",
            "unpublish_at": "2031-02-03T10:30:00",
        },
    )
    assert updated.status_code == 200, updated.text
    assert_iso_utc(updated.json()["publish_at"], "2031-02-03T04:30:00+00:00")
    assert_iso_utc(updated.json()["unpublish_at"], "2031-02-03T10:30:00+00:00")

    detail = get_auth(client, headers)
    assert detail["publish_at"] == updated.json()["publish_at"]
    assert detail["unpublish_at"] == updated.json()["unpublish_at"]

    listing = client.get("/api/content/post", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["items"][0]["publish_at"] == updated.json()["publish_at"]
    assert listing.json()["items"][0]["unpublish_at"] == updated.json()["unpublish_at"]


def test_unpublish_must_be_later_than_publish(api):
    client, headers = api
    publish_at = datetime.now(UTC) + timedelta(hours=2)

    response = client.post(
        "/api/content/post",
        headers=headers,
        json={
            "content_type_id": "post",
            "slug": "bad-create",
            "fields": {"title": "Bad", "body": "Body"},
            "publish_at": publish_at.isoformat(),
            "unpublish_at": publish_at.isoformat(),
        },
    )
    assert response.status_code == 422

    create_post(client, headers, publish_at=publish_at.isoformat())
    response = client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"unpublish_at": (publish_at - timedelta(seconds=1)).isoformat()},
    )
    assert response.status_code == 422
    assert "unpublish_at" in response.text


def test_due_publish_makes_post_public_and_writes_system_version(api, scheduler_calls):
    client, headers = api
    past = datetime.now(UTC) - timedelta(seconds=5)
    create_post(client, headers, publish_at=past.isoformat())

    # A scheduled draft is still a draft for public readers until the scheduler tick.
    assert client.get("/api/content/post/hello").status_code == 404

    assert process_due() == 1

    assert len(scheduler_calls) == 1
    events, payload, previous_slug = scheduler_calls[0]
    assert events == ["content.published"]
    assert payload["status"] == "published"
    assert payload["publish_at"] is None
    assert previous_slug is None

    public = client.get("/api/content/post/hello")
    assert public.status_code == 200
    assert public.json()["status"] == "published"
    assert public.json()["version"] == 2
    assert public.json()["publish_at"] is None
    assert public.json()["published_at"] is not None

    versions = client.get("/api/content/post/hello/versions", headers=headers).json()["items"]
    latest = versions[0]
    assert latest["version"] == 2
    assert latest["change_type"] == "publish"
    assert latest["created_by"] is None
    assert "scheduled" in latest["change_summary"].lower()

    # The consumed timestamp is cleared, so a second tick cannot repeat the
    # transition or its side effects (this is also the loser path in a race).
    assert process_due() == 0
    assert len(scheduler_calls) == 1
    assert client.get("/api/content/post/hello").json()["version"] == 2


def test_due_unpublish_moves_published_post_back_to_draft(api, scheduler_calls):
    client, headers = api
    past = datetime.now(UTC) - timedelta(seconds=5)
    create_post(client, headers, status="published", unpublish_at=past.isoformat())

    assert client.get("/api/content/post/hello").status_code == 200

    assert process_due() == 1
    assert scheduler_calls[0][0] == ["content.unpublished"]

    assert client.get("/api/content/post/hello").status_code == 404
    detail = get_auth(client, headers)
    assert detail["status"] == "draft"
    assert detail["version"] == 2
    assert detail["published_at"] is None
    assert detail["unpublish_at"] is None

    versions = client.get("/api/content/post/hello/versions", headers=headers).json()["items"]
    assert versions[0]["change_type"] == "unpublish"
    assert versions[0]["created_by"] is None

    assert process_due() == 0
    assert len(scheduler_calls) == 1


def assert_hidden(client):
    assert client.get("/api/content/post/hello").status_code == 404
    assert client.get("/api/content/post").json()["items"] == []
    query = '{ post(slug: "hello") { title } }'
    assert client.post("/api/graphql", json={"query": query}).json()["data"]["post"] is None


def test_elapsed_publication_window_is_never_public(api, scheduler_calls, monkeypatch):
    client, headers = api
    publish_at = datetime.now(UTC) - timedelta(minutes=2)
    unpublish_at = datetime.now(UTC) - timedelta(minutes=1)
    post = create_post(
        client,
        headers,
        publish_at=publish_at.isoformat(),
        unpublish_at=unpublish_at.isoformat(),
    )
    hook = add_webhook(client, headers, ["content.published", "content.unpublished"])
    configure_theme(monkeypatch)
    before = {job.id for job in asyncio.run(queue())}
    first_commit, resume = Event(), Event()
    apply = scheduling._apply_due_transition

    async def pause_after_transition(*args):
        result = await apply(*args)
        if result is not None:
            first_commit.set()
            assert resume.wait(timeout=10)
        return result

    monkeypatch.setattr(scheduling, "_apply_due_transition", pause_after_transition)
    with ThreadPoolExecutor(2) as pool:
        ticks = [pool.submit(process_due, unpublish_at) for _ in range(2)]
        try:
            assert first_commit.wait(timeout=10)
            assert_hidden(client)
        finally:
            resume.set()
        assert sum(tick.result() for tick in ticks) == 1
    assert process_due() == 0
    assert_hidden(client)
    assert scheduler_calls == []
    assert {job.id for job in asyncio.run(queue())} == before
    assert client.get(f"/api/webhooks/{hook}/deliveries", headers=headers).json()["items"] == []
    detail = get_auth(client, headers)
    assert detail["status"] == "draft"
    assert detail["version"] == 2
    assert detail["publish_at"] is None
    assert detail["unpublish_at"] is None
    assert detail["published_at"] is None
    audit = one_audit(client, headers, action="content.schedule_expired", entity_id=post["id"])
    assert audit["user_id"] is None
    assert_iso_utc(audit["payload"]["publish_at"], publish_at.isoformat())
    assert_iso_utc(audit["payload"]["unpublish_at"], unpublish_at.isoformat())
    versions = client.get("/api/content/post/hello/versions", headers=headers).json()["items"]
    assert [v["change_type"] for v in versions] == ["schedule_expired", "create"]
    assert all(v["status"] == "draft" for v in versions)


def test_expired_candidate_cannot_overwrite_rescheduled_content(api, monkeypatch):
    client, headers = api
    now = datetime.now(UTC)
    create_post(
        client,
        headers,
        publish_at=(now - timedelta(hours=1)).isoformat(),
        unpublish_at=now.isoformat(),
    )
    start, end = now + timedelta(hours=1), now + timedelta(hours=2)
    apply = scheduling._apply_due_transition

    async def reschedule(*args):
        updated = client.put(
            "/api/content/post/hello",
            headers=headers,
            json={"publish_at": start.isoformat(), "unpublish_at": end.isoformat()},
        )
        assert updated.status_code == 200
        return await apply(*args)

    with monkeypatch.context() as patch:
        patch.setattr(scheduling, "_apply_due_transition", reschedule)
        assert process_due(now) == 0
    assert_hidden(client)
    assert_iso_utc(get_auth(client, headers)["publish_at"], start.isoformat())
    assert process_due(start) == 1
    assert client.get("/api/content/post/hello").status_code == 200


def test_release_check_crossing_end_rolls_back_before_commit(api, scheduler_calls, monkeypatch):
    client, headers = api
    current = datetime.now(UTC)
    end = current + timedelta(seconds=1)
    create_post(client, headers, publish_at=current.isoformat(), unpublish_at=end.isoformat())
    before = {job.id for job in asyncio.run(queue())}

    async def slow_check(*args, **kwargs):
        nonlocal current
        current = end

    monkeypatch.setattr(scheduling, "utc_now", lambda: current)
    monkeypatch.setattr("app.services.themes.check_page_release", slow_check)
    assert process_due() == 0
    assert current == end
    assert_hidden(client)
    assert get_auth(client, headers)["version"] == 1
    assert process_due() == 1
    assert_hidden(client)
    assert get_auth(client, headers)["version"] == 2
    assert scheduler_calls == []
    assert {job.id for job in asyncio.run(queue())} == before


def test_future_schedule_does_not_fire(api, scheduler_calls):
    client, headers = api
    future = datetime.now(UTC) + timedelta(hours=1)
    create_post(client, headers, publish_at=future.isoformat())

    assert process_due(datetime.now(UTC) + timedelta(minutes=30)) == 0
    assert scheduler_calls == []

    detail = get_auth(client, headers)
    assert detail["status"] == "draft"
    assert detail["publish_at"] is not None
    assert client.get("/api/content/post/hello").status_code == 404


def test_manual_publish_cancels_pending_publish_schedule(api, scheduler_calls):
    client, headers = api
    future = datetime.now(UTC) + timedelta(hours=1)
    create_post(client, headers, publish_at=future.isoformat())

    response = client.post("/api/content/post/hello/publish", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["publish_at"] is None

    assert process_due(datetime.now(UTC) + timedelta(hours=2)) == 0
    assert scheduler_calls == []


def test_manual_unpublish_cancels_pending_unpublish_schedule(api, scheduler_calls):
    client, headers = api
    future = datetime.now(UTC) + timedelta(hours=1)
    create_post(client, headers, status="published", unpublish_at=future.isoformat())

    response = client.post("/api/content/post/hello/unpublish", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["unpublish_at"] is None

    assert process_due(datetime.now(UTC) + timedelta(hours=2)) == 0
    assert scheduler_calls == []


def test_naive_and_non_utc_aware_timestamps_are_processed_as_utc(api, scheduler_calls):
    client, headers = api
    naive_past = (datetime.now(UTC) - timedelta(minutes=2)).replace(tzinfo=None)
    positive_offset = timezone(timedelta(hours=5, minutes=30))
    aware_past = datetime.now(positive_offset) - timedelta(minutes=2)

    create_post(client, headers, slug="naive", publish_at=naive_past.isoformat())
    create_post(client, headers, slug="aware", publish_at=aware_past.isoformat())

    assert process_due() == 2
    assert len(scheduler_calls) == 2
    assert client.get("/api/content/post/naive").status_code == 200
    assert client.get("/api/content/post/aware").status_code == 200


def test_one_failing_row_does_not_stop_other_rows(api, monkeypatch):
    client, headers = api
    past = datetime.now(UTC) - timedelta(seconds=5)
    create_post(client, headers, slug="first", publish_at=past.isoformat())
    create_post(client, headers, slug="second", publish_at=past.isoformat())

    attempts = []

    async def flaky_apply(candidate, action, clock):
        attempts.append(candidate.id)
        if len(attempts) == 1:
            raise RuntimeError("simulated row failure")
        return BackgroundTasks()

    monkeypatch.setattr(scheduling, "_apply_due_transition", flaky_apply)

    assert process_due() == 1
    assert len(attempts) == 2


def test_lifespan_starts_and_cancels_scheduler_cleanly(api):
    client, _ = api

    with client:
        assert client.get("/api/health/live").status_code == 200


def test_update_of_published_content_cancels_future_publish_schedule(api):
    client, headers = api
    future = datetime.now(UTC) + timedelta(hours=1)

    create_post(client, headers, slug="already-published", status="published")
    updated = client.put(
        "/api/content/post/already-published",
        headers=headers,
        json={"publish_at": future.isoformat()},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "published"
    assert updated.json()["publish_at"] is None

    create_post(client, headers, slug="becomes-published", status="draft")
    published = client.put(
        "/api/content/post/becomes-published",
        headers=headers,
        json={"status": "published", "publish_at": future.isoformat()},
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["publish_at"] is None
