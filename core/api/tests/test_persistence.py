"""Writes made through the API must be committed and uploads must be served."""

import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import insert

from app.db.core_models import Content
from app.db.session import get_session_context


def test_tag_filter_precedes_pagination_and_supports_legacy_arrays(api):
    client, headers = api
    url = "/api/content/post"
    created = client.post(
        url, headers=headers, json={"slug": "draft", "fields": {"title": "Draft", "body": "Text", "tags": "C++"}}
    ).json()
    author = created["created_by"]
    now = datetime.now(UTC)

    async def seed():
        # Matching posts are older than the theme's former 1,000-row cap.
        tags = ["C+++, misc"] * 1001 + ["misc,  C++  , notes", [" C++ ", "notes"]]
        rows = [
            {
                "content_type_id": "post",
                "slug": f"story-{i}",
                "status": "published",
                "created_by": author,
                "updated_by": author,
                "created_at": now - timedelta(seconds=i),
                "fields": {"title": f"Story {i}", "tags": value},
            }
            for i, value in enumerate(tags)
        ]
        async with get_session_context() as session:
            await session.execute(insert(Content), rows)
            await session.commit()

    asyncio.run(seed())
    for page in (1, 2):
        response = client.get(url, params={"tag": "C++", "limit": 1, "page": page})
        assert response.status_code == 200, response.text
        result = response.json()
        assert (result["total"], result["pages"]) == (2, 2)
        assert [item["slug"] for item in result["items"]] == [f"story-{1000 + page}"]
    assert client.get(url, params={"tag": "c++"}).json()["total"] == 0
    assert client.get(url, params={"tag": "C++"}, headers=headers).json()["total"] == 3


def test_created_content_is_persisted(api):
    client, headers = api
    payload = {"content_type_id": "post", "slug": "hello", "fields": {"title": "Hi", "body": "Body"}}

    assert client.post("/api/content/post", headers=headers, json=payload).status_code == 201

    listing = client.get("/api/content/post", headers=headers).json()
    assert [item["slug"] for item in listing["items"]] == ["hello"]


def test_content_update_is_persisted(api):
    client, headers = api
    payload = {"content_type_id": "post", "slug": "hello", "fields": {"title": "Old", "body": "Body"}}
    client.post("/api/content/post", headers=headers, json=payload)

    response = client.put(
        "/api/content/post/hello", headers=headers, json={"fields": {"title": "New"}}
    )
    assert response.status_code == 200

    stored = client.get("/api/content/post/hello", headers=headers).json()
    assert stored["fields"] == {"title": "New", "body": "Body"}
    assert stored["version"] == 2


def test_uploaded_media_is_persisted_and_served(api):
    client, headers = api
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

    response = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("pic.png", png, "image/png")},
    )
    assert response.status_code == 201
    media = response.json()

    assert client.get(f"/api/media/{media['id']}", headers=headers).status_code == 200

    served = client.get(media["url"])
    assert served.status_code == 200
    assert served.content == png



def test_upload_with_unknown_extension_is_rejected(api):
    client, headers = api

    response = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("x.html", b"<script>alert(1)</script>", "image/png")},
    )
    assert response.status_code == 400


def test_uploads_are_served_sandboxed(api):
    client, headers = api
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    media = client.post(
        "/api/media/upload",
        headers=headers,
        files={"file": ("pic.svg", svg, "image/svg+xml")},
    ).json()

    served = client.get(media["url"])
    assert served.status_code == 200
    assert "sandbox" in served.headers["content-security-policy"]
