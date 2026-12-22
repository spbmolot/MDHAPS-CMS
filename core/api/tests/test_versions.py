"""Content mutations write ContentVersion snapshots; history, compare and restore work."""

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import app.api.content as content_api


def create_post(client, headers, slug="hello", status="draft", body="v1"):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={"content_type_id": "post", "slug": slug, "status": status,
              "fields": {"title": "Hello", "body": body}},
    )
    assert response.status_code == 201
    return response.json()


def versions(client, headers, slug="hello"):
    response = client.get(f"/api/content/post/{slug}/versions", headers=headers)
    assert response.status_code == 200
    return response.json()["items"]


def test_create_writes_snapshot(api):
    client, headers = api
    post = create_post(client, headers, status="published")

    [version] = versions(client, headers)
    assert version["version"] == 1
    assert version["change_type"] == "create"
    assert version["status"] == "published"
    assert version["fields"]["body"] == "v1"
    assert version["content_id"] == post["id"]


def test_update_publish_unpublish_write_snapshots(api):
    client, headers = api
    create_post(client, headers)

    response = client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"fields": {"title": "Hello", "body": "v2"}},
    )
    assert response.status_code == 200

    response = client.post("/api/content/post/hello/publish", headers=headers)
    assert response.status_code == 200

    response = client.post("/api/content/post/hello/unpublish", headers=headers)
    assert response.status_code == 200

    items = versions(client, headers)
    assert [v["change_type"] for v in items] == ["unpublish", "publish", "update", "create"]
    assert [v["version"] for v in items] == [4, 3, 2, 1]
    by_type = {v["change_type"]: v for v in items}
    assert by_type["update"]["fields"]["body"] == "v2"
    assert by_type["publish"]["status"] == "published"
    assert by_type["unpublish"]["status"] == "draft"


def test_snapshot_captures_state_at_mutation_time(api):
    client, headers = api
    create_post(client, headers, body="original")

    client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"fields": {"title": "Hello", "body": "rewritten"}},
    )

    items = versions(client, headers)
    by_version = {v["version"]: v for v in items}
    assert by_version[1]["fields"]["body"] == "original"
    assert by_version[2]["fields"]["body"] == "rewritten"


def test_compare_versions(api):
    client, headers = api
    create_post(client, headers, body="original")

    client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"fields": {"title": "Hello", "body": "rewritten"}},
    )

    response = client.get(
        "/api/content/post/hello/versions/compare?version_a=1&version_b=2",
        headers=headers,
    )
    assert response.status_code == 200
    changes = response.json()["changes"]
    assert changes["fields"]["body"] == {"old": "original", "new": "rewritten"}


def test_restore_recovers_old_content(api):
    client, headers = api
    create_post(client, headers, body="original")

    client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"fields": {"title": "Hello", "body": "rewritten"}},
    )

    response = client.post("/api/content/post/hello/versions/1/restore", headers=headers)
    assert response.status_code == 200

    current = client.get("/api/content/post/hello", headers=headers).json()
    assert current["fields"]["body"] == "original"

    # Restore itself is a mutation and is recorded too
    items = versions(client, headers)
    assert items[0]["change_type"] == "restore"


def test_restore_slug_collision_returns_409_not_database_error(api):
    client, headers = api
    create_post(client, headers, slug="hello", body="original")

    renamed = client.put(
        "/api/content/post/hello", headers=headers, json={"slug": "hello-renamed"}
    )
    assert renamed.status_code == 200, renamed.text
    create_post(client, headers, slug="hello", body="newer owner")

    response = client.post(
        "/api/content/post/hello-renamed/versions/1/restore", headers=headers
    )
    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "Slug 'hello' already exists"


def test_version_numbers_are_unique_per_content(api):
    client, headers = api
    create_post(client, headers)
    client.put("/api/content/post/hello", headers=headers,
               json={"fields": {"title": "Hello", "body": "v2"}})
    client.post("/api/content/post/hello/publish", headers=headers)
    client.post("/api/content/post/hello/versions/1/restore", headers=headers)

    items = versions(client, headers)
    numbers = [v["version"] for v in items]
    assert len(numbers) == len(set(numbers)), f"duplicate version numbers: {sorted(numbers)}"


def test_stale_editor_cannot_change_publish_restore_or_delete(api):
    client, headers = api
    create_post(client, headers)
    url = "/api/content/post/hello"
    update = client.put(url, headers=headers, json={"expected_version": 1, "fields": {"title": "New"}})
    assert update.status_code == 200
    assert update.json()["version"] == 2
    stale = client.put(url, headers=headers, json={"expected_version": 1, "fields": {"title": "Old"}})
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "version_conflict"
    for action in ("publish", "unpublish", "versions/1/restore"):
        response = client.post(f"{url}/{action}?expected_version=1", headers=headers)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "version_conflict"
    assert client.delete(f"{url}?expected_version=1", headers=headers).status_code == 409
    assert client.put(url, headers=headers, json={"expected_version": 0}).status_code == 422
    assert [v["version"] for v in versions(client, headers)] == [2, 1]
    assert client.get(url, headers=headers).json()["fields"]["title"] == "New"
    assert client.post(f"{url}/publish?expected_version=2", headers=headers).status_code == 200
    assert client.post(f"{url}/versions/1/restore?expected_version=3", headers=headers).status_code == 200
    assert client.delete(f"{url}?expected_version=4", headers=headers).status_code == 204


def test_concurrent_updates_leave_one_readable_version(api, monkeypatch):
    client, headers = api
    create_post(client, headers)
    url = "/api/content/post/hello"
    barrier = threading.Barrier(2, timeout=15)
    before_save = content_api.plugins_before_save

    async def overlap(*args, **kwargs):
        result = await before_save(*args, **kwargs)
        # Both requests have read version 1 before either is allowed to write.
        await asyncio.to_thread(barrier.wait)
        return result

    monkeypatch.setattr(content_api, "plugins_before_save", overlap)

    def save(title):
        return client.put(url, headers=headers, json={"fields": {"title": title}})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = sorted(pool.map(save, ["A", "B"]), key=lambda response: response.status_code)
    winner, conflict = responses
    assert [r.status_code for r in responses] == [200, 409]
    assert conflict.json()["detail"]["code"] == "version_conflict"
    assert [v["version"] for v in versions(client, headers)] == [2, 1]
    snapshot = client.get(f"{url}/versions/2", headers=headers)
    assert snapshot.status_code == 200
    assert snapshot.json()["fields"] == winner.json()["fields"]
    assert client.post(f"{url}/versions/2/restore", headers=headers).status_code == 200


def create_machine_key(client, headers, scopes):
    response = client.post("/api/api-keys", headers=headers, json={"name": "machine", "scopes": scopes})
    assert response.status_code == 201, response.text
    key = response.json()["key"]
    return {"Authorization": f"Bearer {key}"}


def test_version_reads_require_read_content_scope_and_write_key_can_restore(api):
    client, headers = api
    create_post(client, headers, body="original")
    client.put(
        "/api/content/post/hello",
        headers=headers,
        json={"fields": {"title": "Hello", "body": "rewritten"}},
    )

    media_key = create_machine_key(client, headers, ["read:media"])
    read_key = create_machine_key(client, headers, ["read:content"])
    write_key = create_machine_key(client, headers, ["write:content"])

    read_urls = [
        "/api/content/post/hello/versions",
        "/api/content/post/hello/versions/compare?version_a=1&version_b=2",
        "/api/content/post/hello/versions/1",
    ]
    for url in read_urls:
        assert client.get(url, headers=media_key).status_code == 403
        assert client.get(url, headers=read_key).status_code == 200
        assert client.get(url, headers=write_key).status_code == 200  # write implies read

    restore_url = "/api/content/post/hello/versions/1/restore"
    assert client.post(restore_url, headers=read_key).status_code == 403
    restored = client.post(restore_url, headers=write_key)
    assert restored.status_code == 200, restored.text
