"""Content/media changes reach search, theme revalidation and webhooks after commit."""

import asyncio
import json
import ssl
from datetime import timedelta

import httpx
import pytest
from fastapi import BackgroundTasks, HTTPException

import app.core.revalidation as revalidation
import app.services.events as content_events
import app.services.scheduling as scheduling
import app.services.search_indexer as search_indexer
import app.services.webhook_delivery as webhook_delivery
from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.models.webhook import WebhookDelivery
from app.db.session import get_session_context


@pytest.fixture
def recorded(api, monkeypatch):
    """Record every side effect instead of calling Meilisearch, the theme or webhook URLs."""
    calls = {"indexed": [], "unindexed": [], "revalidated": [], "sent": []}

    async def index_content_in_search_indexes(content_id):
        calls["indexed"].append(content_id)

    async def delete_content_from_search_indexes(content_id, content_type_id):
        calls["unindexed"].append(content_id)

    async def revalidate_content(content_type, slug, previous_slug=None):
        calls["revalidated"].append((content_type, slug, previous_slug))

    async def send_webhook(webhook, delivery, timeout=10):
        calls["sent"].append((webhook.url, delivery.event_type, delivery.payload))
        return True, 200, None

    monkeypatch.setattr(search_indexer, "index_content_in_search_indexes", index_content_in_search_indexes)
    monkeypatch.setattr(search_indexer, "delete_content_from_search_indexes", delete_content_from_search_indexes)
    monkeypatch.setattr("app.services.sync_jobs.theme_enabled", lambda: True)
    monkeypatch.setattr(revalidation, "revalidate_content", revalidate_content)
    monkeypatch.setattr(webhook_delivery, "send_webhook", send_webhook)
    monkeypatch.setattr("app.core.webhooks.send_webhook", send_webhook)  # /test endpoint
    return api, calls


def add_webhook(client, headers, events_, filters=None):
    response = client.post(
        "/api/webhooks",
        headers=headers,
        json={"url": "https://hooks.example.com/cms", "events": events_, "filters": filters},
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_post(client, headers, slug="hello", status="draft"):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={"content_type_id": "post", "slug": slug, "status": status,
              "fields": {"title": "Hello", "body": "Body", "tags": "a, b"}},
    )
    assert response.status_code == 201
    return response.json()


def create_locale(client, headers, code="ru"):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": "Russian", "native_name": "Русский"},
    )
    assert response.status_code == 201
    return response.json()


def test_deleting_webhook_removes_only_its_deliveries(recorded):
    (client, headers), _ = recorded
    deleted = add_webhook(client, headers, ["content.created"])
    kept = add_webhook(client, headers, ["content.created"])
    create_post(client, headers)
    path = f"/api/webhooks/{deleted}"
    assert client.delete(path, headers=headers).status_code == 204
    assert client.get(path, headers=headers).status_code == 404

    async def remaining():
        from sqlalchemy import select
        async with get_session_context() as session:
            return list(await session.scalars(select(WebhookDelivery.webhook_id)))

    assert asyncio.run(remaining()) == [kept]


def test_comment_moderation_and_delivery(recorded, monkeypatch, tmp_path):
    (client, headers), calls = recorded
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    events = ["comment.created", "comment.approved", "comment.rejected", "comment.deleted"]
    add_webhook(client, headers, events)
    create_post(client, headers, status="published")
    create_post(client, headers, slug="draft")
    thread = "/api/comments/post/hello"
    queue = "/api/comments"
    data = {"author": "  Ada  ", "body": " <b>hi</b> "}
    assert client.get("/api/comments/post/draft").status_code == 404
    assert client.post("/api/comments/post/draft", json=data).status_code == 404
    assert client.get(queue).status_code == 401
    for invalid in [{"author": " "}, {"body": ""}, {"body": "A" * 3001}, {"status": "approved"}]:
        assert client.post(thread, json={**data, **invalid}).status_code == 422
    result = client.post(thread, json=data)
    assert result.status_code == 201 and result.json()["status"] == "pending"
    assert client.get(thread).json()["total"] == 0
    item = client.get(queue, headers=headers).json()["items"][0]
    assert item["slug"] == "hello" and item["author"] == "Ada"
    url = f"{queue}/{item['id']}"
    decision = {"expected_status": "pending", "status": "approved"}
    assert client.patch(url, json=decision).status_code == 401
    assert client.patch(url, headers=headers, json=decision).is_success
    assert client.patch(url, headers=headers, json=decision).status_code == 409
    assert client.delete(url + "?expected_status=pending", headers=headers).status_code == 409
    [visible] = client.get(thread).json()["items"]
    assert visible["body"] == "<b>hi</b>" and "status" not in visible
    assert client.post("/api/admin/settings", headers=headers, json={"commentsEnabled": False}).is_success
    assert client.get(thread).json() == {"enabled": False, "items": [], "total": 0}
    assert client.post(thread, json=data).status_code == 403
    assert client.post("/api/admin/settings", headers=headers, json={"commentsEnabled": True}).is_success
    assert client.get(thread).json()["total"] == 1
    assert client.patch(url, headers=headers, json={"expected_status": "approved", "status": "rejected"}).is_success
    assert client.get(thread).json()["total"] == 0
    assert client.delete(url + "?expected_status=rejected", headers=headers).status_code == 204
    assert [event for _, event, _ in calls["sent"]] == events
    assert all("Ada" not in str(payload) and "<b>hi" not in str(payload) for _, _, payload in calls["sent"])
    assert client.post(thread, json=data).is_success
    assert client.delete("/api/content/post/hello", headers=headers).is_success
    assert client.get(queue, headers=headers).json()["total"] == 0


def test_translation_events_only_report_actual_status_changes(recorded):
    (client, headers), calls = recorded
    events = ["translation.created", "translation.updated", "translation.published",
              "translation.unpublished", "translation.deleted"]
    add_webhook(client, headers, events, filters={"locale_code": "ru"})
    create_post(client, headers, status="published")
    create_locale(client, headers)
    path = "/api/i18n/content/post/hello/translations"
    data = {"fields": {"title": "Привет"}, "locale_code": "ru", "status": "draft"}
    assert client.post(path, headers=headers, json=data).is_success
    for state in ["published", "published", "draft"]:
        assert client.put(path + "/ru", headers=headers, json={"status": state}).is_success
    assert client.delete(path + "/ru", headers=headers).is_success
    assert [event for _, event, _ in calls["sent"]] == [
        "translation.created", "translation.updated", "translation.published",
        "translation.updated", "translation.updated", "translation.unpublished", "translation.deleted",
    ]


def test_user_events_do_not_disclose_credentials(recorded):
    (client, headers), calls = recorded
    events = ["user.created", "user.updated", "user.deleted"]
    add_webhook(client, headers, events)
    role = client.post("/api/admin/roles", headers=headers, json={"name": "observer"}).json()
    data = {"role_id": role["id"], "username": "observer", "email": "reader@example.com",
            "password": "testing-credentials"}
    created = client.post("/api/admin/users", headers=headers, json=data)
    assert created.is_success
    path = "/api/admin/users/" + created.json()["id"]
    assert client.patch(path, headers=headers, json={"is_active": False}).is_success
    assert client.delete(path, headers=headers).is_success
    assert [event for _, event, _ in calls["sent"]] == events
    for _, _, payload in calls["sent"]:
        assert "reader@example.com" not in str(payload)
        assert "password" not in str(payload)


def test_create_indexes_revalidates_and_notifies(recorded):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created", "content.published"])

    post = create_post(client, headers, status="published")

    assert calls["indexed"] == [post["id"]]
    assert calls["revalidated"] == [("post", "hello", None)]
    assert [event for _, event, _ in calls["sent"]] == ["content.created", "content.published"]
    assert all(payload["timestamp"].endswith("Z") for _, _, payload in calls["sent"])

    deliveries = client.get(f"/api/webhooks/{webhook_id}/deliveries", headers=headers).json()
    assert {d["status"] for d in deliveries["items"]} == {"success"}


def test_update_with_new_slug_revalidates_old_slug(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.updated", "content.unpublished"])
    create_post(client, headers, status="published")

    response = client.put(
        "/api/content/post/hello", headers=headers, json={"slug": "renamed", "status": "draft"}
    )
    assert response.status_code == 200

    assert calls["revalidated"][-1] == ("post", "renamed", "hello")
    assert [event for _, event, _ in calls["sent"]] == ["content.updated", "content.unpublished"]


def test_plugins_learn_the_previous_slug_only_when_it_changed(monkeypatch):
    seen = []

    async def run_after_hook(event, payload):
        seen.append(payload)

    monkeypatch.setattr(content_events, "run_after_hook", run_after_hook)
    content = {"id": "1", "slug": "new"}
    asyncio.run(content_events.handle_content_event({"content.unpublished": []}, content, "old"))
    asyncio.run(content_events.handle_content_event({"content.updated": []}, content, "new"))
    assert seen == [{"id": "1", "slug": "new", "previous_slug": "old"}, content]


def test_publish_endpoint_sends_only_published(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.updated", "content.published"])
    create_post(client, headers)

    assert client.post("/api/content/post/hello/publish", headers=headers).status_code == 200

    assert [event for _, event, _ in calls["sent"]] == ["content.published"]
    assert len(calls["indexed"]) == 2  # create, then publish


def test_restore_published_post_emits_update_without_republishing(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.updated", "content.published", "content.unpublished"])
    create_post(client, headers, status="published")
    response = client.put(
        "/api/content/post/hello", headers=headers, json={"fields": {"title": "Revised"}}
    )
    assert response.status_code == 200
    calls["sent"].clear()

    response = client.post("/api/content/post/hello/versions/1/restore", headers=headers)
    assert response.status_code == 200
    assert [event for _, event, _ in calls["sent"]] == ["content.updated"]
    assert calls["sent"][0][2]["data"]["status"] == "published"


def test_delete_removes_from_index(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.deleted"])
    post = create_post(client, headers)

    assert client.delete("/api/content/post/hello", headers=headers).status_code == 204

    assert calls["unindexed"] == [post["id"]]
    assert [event for _, event, _ in calls["sent"]] == ["content.deleted"]


def test_translation_changes_revalidate_and_notify_as_content_updates(recorded):
    """Translation writes invalidate the content's tags and emit content.updated.

    The theme caches translations under the content's own ISR tags, so the
    revalidation must be the content one. The content is already published:
    a translation change must not replay a publish/unpublish transition.
    """
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.updated", "content.published", "content.unpublished"])
    create_locale(client, headers)
    create_post(client, headers, status="published")
    calls["revalidated"].clear()
    calls["sent"].clear()

    created = client.post(
        "/api/i18n/content/post/hello/translations",
        headers=headers,
        json={"locale_code": "ru", "fields": {"title": "Привет"}, "status": "published"},
    )
    assert created.status_code == 201
    assert calls["revalidated"] == [("post", "hello", None)]
    assert [event for _, event, _ in calls["sent"]] == ["content.updated"]

    updated = client.put(
        "/api/i18n/content/post/hello/translations/ru",
        headers=headers,
        json={"fields": {"title": "Обновлено"}},
    )
    assert updated.status_code == 200
    assert calls["revalidated"] == [("post", "hello", None)] * 2
    assert [event for _, event, _ in calls["sent"]] == ["content.updated"] * 2

    assert client.delete(
        "/api/i18n/content/post/hello/translations/ru", headers=headers
    ).status_code == 204
    assert calls["revalidated"] == [("post", "hello", None)] * 3
    assert [event for _, event, _ in calls["sent"]] == ["content.updated"] * 3


def test_failed_request_has_no_side_effects(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.created"])
    create_post(client, headers)
    calls["indexed"].clear()
    calls["sent"].clear()

    duplicate = client.post(
        "/api/content/post", headers=headers, json={"content_type_id": "post", "slug": "hello"}
    )
    assert duplicate.status_code == 409
    assert calls["indexed"] == [] and calls["sent"] == []


def test_webhook_filters_are_respected(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["content.created"], filters={"content_type_id": "page"})

    create_post(client, headers)

    assert calls["sent"] == []


def test_media_upload_notifies(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["media.uploaded"])

    response = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("pic.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert response.status_code == 201

    [(_, event, payload)] = calls["sent"]
    assert event == "media.uploaded"
    assert payload["data"]["filename"] == "pic.png"


def test_media_focus_notifies_only_when_changed(recorded):
    (client, headers), calls = recorded
    add_webhook(client, headers, ["media.updated"])
    media = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("photo.png", b"opaque", "image/png")},
    ).json()
    point = {"x": 0.8, "y": 0.4}
    for _ in range(2):
        response = client.put(
            f"/api/media/{media['id']}", headers=headers, json={"focal_point": point}
        )
        assert response.status_code == 200
    [(_, event, payload)] = calls["sent"]
    assert event == "media.updated"
    assert payload["data"]["focal_point"] == point


def test_webhook_test_endpoint_records_delivery(recorded):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created"])

    response = client.post(f"/api/webhooks/{webhook_id}/test", headers=headers)

    assert response.status_code == 200
    assert response.json()["success"] is True


def single_delivery(client, headers, webhook_id):
    response = client.get(f"/api/webhooks/{webhook_id}/deliveries", headers=headers)
    assert response.status_code == 200
    [delivery] = response.json()["items"]
    return delivery


async def make_due(delivery_id):
    async with get_session_context() as session:
        row = await session.get(WebhookDelivery, delivery_id)
        row.next_retry_at = utc_now() - timedelta(seconds=1)
        await session.commit()


def test_failed_delivery_is_retried_once_by_competing_workers(recorded, monkeypatch):
    (client, headers), calls = recorded

    async def send_webhook(webhook, delivery, timeout=10):
        return False, 500, "boom"

    webhook_id = add_webhook(client, headers, ["content.created"])
    with monkeypatch.context() as patch:
        patch.setattr(webhook_delivery, "send_webhook", send_webhook)
        create_post(client, headers)

    delivery = single_delivery(client, headers, webhook_id)
    assert delivery["status"] == "retrying"

    async def race():
        await make_due(delivery["id"])
        worker = webhook_delivery.WebhookDeliveryService
        claim = worker._claim
        selected = asyncio.Barrier(2)

        async def race_for_same_row(self, delivery_id):
            # Both workers have read the same candidate before either can claim it.
            await asyncio.wait_for(selected.wait(), timeout=10)
            return await claim(self, delivery_id)

        monkeypatch.setattr(worker, "_claim", race_for_same_row)
        return await asyncio.gather(worker().retry_due_deliveries(), worker().retry_due_deliveries())

    assert sorted(asyncio.run(race())) == [0, 1]
    assert len(calls["sent"]) == 1
    delivery = single_delivery(client, headers, webhook_id)
    assert delivery["status"] == "success"
    assert delivery["attempt_count"] == 2


def test_worker_recovers_delivery_after_commit_before_background_tasks(recorded, monkeypatch):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created"])

    async def skip_background_tasks(self):
        pass

    # Simulate a crash after the article commits, before ANY background work.
    with monkeypatch.context() as patch:
        patch.setattr(BackgroundTasks, "__call__", skip_background_tasks)
        create_post(client, headers)
    assert not calls["indexed"] and not calls["sent"]
    assert client.get("/api/content/post/hello", headers=headers).status_code == 200
    delivery = single_delivery(client, headers, webhook_id)
    assert delivery["status"] == "pending" and delivery["attempt_count"] == 0

    worker = webhook_delivery.WebhookDeliveryService()
    assert asyncio.run(worker.retry_due_deliveries()) == 1
    assert len(calls["sent"]) == 1
    recovered = single_delivery(client, headers, webhook_id)
    assert recovered["id"] == delivery["id"]
    assert recovered["event_id"] == delivery["event_id"]
    assert recovered["status"] == "success" and recovered["attempt_count"] == 1


def test_content_and_pending_webhook_roll_back_together(recorded, monkeypatch):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created"])
    service = webhook_delivery.get_webhook_delivery_service()
    enqueue = service.enqueue

    async def fail_after_enqueue(session, *args, **kwargs):
        queued = await enqueue(session, *args, **kwargs)
        await session.flush()
        [delivery_id] = queued["content.created"]
        assert await session.get(WebhookDelivery, delivery_id) is not None
        raise HTTPException(status_code=409, detail="Abort the transaction")

    monkeypatch.setattr(service, "enqueue", fail_after_enqueue)
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={"slug": "hello", "fields": {"title": "Title", "body": "Body"}},
    )
    assert response.status_code == 409 and response.json()["detail"] == "Abort the transaction"
    assert client.get("/api/content/post/hello", headers=headers).status_code == 404
    deliveries = client.get(f"/api/webhooks/{webhook_id}/deliveries", headers=headers).json()
    assert deliveries["total"] == 0
    assert asyncio.run(service.retry_due_deliveries()) == 0
    assert not calls["sent"]


def test_scheduled_transition_queues_before_post_commit_work(recorded, monkeypatch):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.published"])
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={
            "slug": "scheduled",
            "fields": {"title": "Title", "body": "Body"},
            "publish_at": (utc_now() - timedelta(seconds=1)).isoformat(),
        },
    )
    assert response.status_code == 201

    async def interrupt(*args, **kwargs):
        raise RuntimeError("scheduler stopped after commit")

    monkeypatch.setattr(scheduling, "handle_content_event", interrupt)
    assert asyncio.run(scheduling.process_due_content()) == 1
    assert single_delivery(client, headers, webhook_id)["status"] == "pending"
    assert not calls["sent"]
    assert asyncio.run(webhook_delivery.WebhookDeliveryService().retry_due_deliveries()) == 1
    assert [event for _, event, _ in calls["sent"]] == ["content.published"]
    assert calls["sent"][0][2]["data"]["status"] == "published"


def test_expired_worker_cannot_overwrite_new_attempt_or_subscription_stats(recorded, monkeypatch):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created"])
    interrupted = []

    async def interrupt(webhook, delivery, timeout=10):
        interrupted.append(delivery)
        raise RuntimeError("worker stopped during send")

    with monkeypatch.context() as patch:
        patch.setattr(webhook_delivery, "send_webhook", interrupt)
        create_post(client, headers)
    [old_attempt] = interrupted

    async def recover():
        worker = webhook_delivery.WebhookDeliveryService()
        assert await worker.retry_due_deliveries() == 0  # lease still valid
        await make_due(old_attempt.id)
        claimed = await worker._claim(old_attempt.id)
        assert claimed is not None
        _, new_attempt = claimed
        assert new_attempt.attempt_count == 2
        assert new_attempt.event_id == old_attempt.event_id
        # The old response arrives while the replacement is still sending.
        await worker._finish(old_attempt, True, 200, None)
        await worker._finish(new_attempt, False, 503, "unavailable")

    asyncio.run(recover())
    delivery = single_delivery(client, headers, webhook_id)
    assert delivery["status"] == "retrying"
    assert delivery["attempt_count"] == 2 and delivery["status_code"] == 503
    webhook = client.get(f"/api/webhooks/{webhook_id}", headers=headers).json()
    assert webhook["last_success_at"] is None


def test_expired_final_attempt_does_not_send_again(recorded, monkeypatch):
    (client, headers), calls = recorded
    webhook_id = add_webhook(client, headers, ["content.created"])

    async def interrupt(webhook, delivery, timeout=10):
        calls["sent"].append(delivery.id)
        raise RuntimeError("worker stopped during send")

    monkeypatch.setattr(webhook_delivery, "send_webhook", interrupt)
    create_post(client, headers)
    delivery = single_delivery(client, headers, webhook_id)

    async def simulate_restarts():
        worker = webhook_delivery.WebhookDeliveryService()
        for _ in range(3):
            await make_due(delivery["id"])
            await worker.retry_due_deliveries()

    asyncio.run(simulate_restarts())
    assert calls["sent"] == [delivery["id"]] * 3
    failed = single_delivery(client, headers, webhook_id)
    assert failed["status"] == "failed" and failed["attempt_count"] == 3
    webhook = client.get(f"/api/webhooks/{webhook_id}", headers=headers).json()
    assert webhook["failure_count"] == 1


def test_anonymous_search_cannot_see_drafts_or_inject(recorded, monkeypatch):
    (client, headers), _ = recorded
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": "en", "name": "English", "native_name": "English", "is_default": True},
    )
    assert response.status_code == 201
    seen = []

    async def setup_content_indexes(index_names):
        pass

    async def search_content(query, index_names, filters=None, sort=None, limit=20, offset=0, hybrid=None):
        seen.append((index_names, filters))
        return {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 0}

    # Exercise both discovery and the single-type lookup against the same
    # database. The public filter must hide this real draft in both paths.
    create_post(client, headers, status="draft")
    monkeypatch.setattr("app.api.search.setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr("app.api.search.search_content", search_content)

    assert client.get("/api/search", params={"q": "x", "status": "draft"}).status_code == 200
    assert client.get("/api/search", params={"q": "x", "content_type": "post"}).status_code == 200
    injected = client.get("/api/search", params={"q": "x", "content_type": 'post" OR status = "draft'})

    assert injected.status_code == 400
    assert seen[0][1] == 'status = "published"'
    assert seen[1] == (["post_en"], 'content_type_id = "post" AND status = "published"')
    assert len(seen) == 2


def test_revalidation_calls_theme_with_sdk_tags(monkeypatch):
    sent = []
    contexts = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-revalidate-secret"] == "s3cret"
        assert str(request.url) == "https://theme.test/api/revalidate"
        sent.append((request.method, json.loads(request.content)))
        return httpx.Response(200, json={"revalidated": True})

    real_client = httpx.AsyncClient

    def mock_client(**kwargs):
        assert kwargs["trust_env"] is True
        contexts.append(kwargs["verify"])
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(revalidation.httpx, "AsyncClient", mock_client)
    settings = get_settings()
    monkeypatch.setattr(settings, "theme_revalidate_url", "https://theme.test/api/revalidate")
    monkeypatch.setattr(settings, "revalidate_secret", "s3cret")

    tags = ["content-post-new", "content-post-old", "content-post", "content"]
    for _ in range(2):
        result = asyncio.run(revalidation.revalidate_content("post", "new", previous_slug="old"))
        assert result == revalidation.RevalidationResult(tags, [])
    assert sent == [("PUT", {"type": "tags", "value": tags})] * 2
    assert contexts[0] is contexts[1]
    assert contexts[0].check_hostname and contexts[0].verify_mode == ssl.CERT_REQUIRED


@pytest.mark.parametrize("status", [400, 404, 405, 422, 401, 403, 429, 503, None])
def test_only_unsupported_batch_requests_fall_back_to_post(monkeypatch, status):
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-revalidate-secret"] == "s3cret"
        sent.append((request.method, request.url.params.get("value")))
        if request.method == "PUT":
            if status is None:
                raise httpx.ReadTimeout("unavailable")
            return httpx.Response(status)
        assert request.url.params["type"] == "tag"
        return httpx.Response(200 if request.url.params["value"] == "content" else 503)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        revalidation.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    settings = get_settings()
    monkeypatch.setattr(settings, "theme_revalidate_url", "https://theme.test/api/revalidate")
    monkeypatch.setattr(settings, "revalidate_secret", "s3cret")
    tags = ["content-post-new", "content-post", "content"]
    result = asyncio.run(revalidation.revalidate_content("post", "new"))
    if status in (400, 404, 405, 422):
        assert sent == [("PUT", None)] + [("POST", tag) for tag in tags]
        assert result == revalidation.RevalidationResult(["content"], tags[:2])
    else:
        assert sent == [("PUT", None)]
        assert result == revalidation.RevalidationResult([], tags)


def test_manual_revalidation_requires_editor_and_config(api):
    client, headers = api

    assert client.post("/api/revalidate/all").status_code == 401
    assert client.post("/api/revalidate/all", headers=headers).status_code == 503


def test_search_document_indexes_text_of_rich_text_body():
    from app.services.search_indexer import build_search_document

    document = build_search_document({
        "id": "1", "content_type_id": "post", "slug": "s", "status": "draft",
        "fields": {"body": "<p>meilisearch&nbsp;<b>works</b></p><p>again</p>"},
    })

    assert document["body"] == "meilisearch works again"
