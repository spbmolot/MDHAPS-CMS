"""Content preview tokens for anonymous draft rendering."""

import secrets
from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings
from tests.test_security import add_user, bearer, ensure_roles, login


def create_content(client, headers, slug="draft-page", content_type="post", status="draft", fields=None):
    response = client.post(
        f"/api/content/{content_type}",
        headers=headers,
        json={
            "content_type_id": content_type,
            "slug": slug,
            "status": status,
            "fields": fields or {"title": "Draft title", "body": "Draft body"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_key(client, headers, scopes):
    response = client.post(
        "/api/api-keys",
        headers=headers,
        json={"name": "preview test key", "scopes": scopes},
    )
    assert response.status_code == 201, response.text
    return response.json()


def key_headers(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def mint_preview_token(
    content_type="post",
    slug="draft-page",
    expires_at=None,
    secret=None,
):
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "type": content_type,
        "slug": slug,
        "typ": "content_preview",
        "iat": now,
        "exp": expires_at or now + timedelta(minutes=30),
    }
    return jwt.encode(payload, secret or settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def preview_token(client, headers, slug="draft-page", content_type="post"):
    response = client.post(f"/api/content/{content_type}/{slug}/preview-token", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["preview_token"]


def test_editor_and_admin_can_get_preview_token_for_draft(api):
    client, admin = api
    create_content(client, admin)

    roles = ensure_roles(client, admin)
    for role in ("editor", "admin"):
        name = f"preview-{role}"
        add_user(client, admin, name, roles[role])
        response = client.post(
            "/api/content/post/draft-page/preview-token",
            headers=bearer(login(client, name).json()),
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["preview_token"]
        assert datetime.fromisoformat(body["expires_at"]) > datetime.now(UTC)

        claims = jwt.decode(
            body["preview_token"],
            get_settings().jwt_secret_key,
            algorithms=[get_settings().jwt_algorithm],
        )
        assert claims["typ"] == "content_preview"
        assert claims["type"] == "post"
        assert claims["slug"] == "draft-page"
        assert claims["exp"] - claims["iat"] == 30 * 60
        assert "sub" not in claims and "email" not in claims and "role" not in claims


def test_preview_token_endpoint_returns_404_for_missing_content(api):
    client, admin = api
    response = client.post("/api/content/post/missing/preview-token", headers=admin)
    assert response.status_code == 404


def test_anonymous_get_draft_without_token_is_404(api):
    client, admin = api
    create_content(client, admin)

    response = client.get("/api/content/post/draft-page")
    assert response.status_code == 404


def test_anonymous_get_draft_with_valid_token_sees_draft_fields(api):
    client, admin = api
    create_content(client, admin, fields={"title": "Secret draft", "body": "Secret body", "teaser": "not public yet"})
    token = preview_token(client, admin)

    response = client.get("/api/content/post/draft-page", params={"draft_token": token})
    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    assert response.json()["fields"] == {"title": "Secret draft", "body": "Secret body", "teaser": "not public yet"}


def test_preview_token_for_another_slug_or_type_is_404(api):
    client, admin = api
    create_content(client, admin)
    create_content(client, admin, slug="other-draft")
    create_content(client, admin, slug="draft-page", content_type="page")
    token = preview_token(client, admin)

    assert client.get(
        "/api/content/post/other-draft", params={"draft_token": token}
    ).status_code == 404
    assert client.get(
        "/api/content/page/draft-page", params={"draft_token": token}
    ).status_code == 404


def test_expired_preview_token_is_404(api):
    client, admin = api
    create_content(client, admin)
    token = mint_preview_token(expires_at=datetime.now(UTC) - timedelta(minutes=1))

    response = client.get("/api/content/post/draft-page", params={"draft_token": token})
    assert response.status_code == 404


def test_invalid_signature_preview_token_is_404(api):
    client, admin = api
    create_content(client, admin)
    token = mint_preview_token(secret=secrets.token_hex(32))

    response = client.get("/api/content/post/draft-page", params={"draft_token": token})
    assert response.status_code == 404


def test_published_content_is_unchanged_with_or_without_preview_token(api):
    client, admin = api
    create_content(
        client, admin, slug="published-page", status="published",
        fields={"title": "Public", "body": "Public body"},
    )
    token = preview_token(client, admin, slug="published-page")

    without_token = client.get("/api/content/post/published-page")
    assert without_token.status_code == 200
    assert without_token.json()["fields"]["title"] == "Public"

    with_token = client.get("/api/content/post/published-page", params={"draft_token": token})
    assert with_token.status_code == 200
    assert with_token.json() == without_token.json()

    with_bad_token = client.get("/api/content/post/published-page", params={"draft_token": "bad"})
    assert with_bad_token.status_code == 200
    assert with_bad_token.json() == without_token.json()


def test_preview_token_is_not_an_access_token(api):
    client, admin = api
    create_content(client, admin)
    token = preview_token(client, admin)

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token type"


def test_machine_api_key_scopes_control_preview_token_creation(api):
    client, admin = api
    create_content(client, admin)

    read_key = create_key(client, admin, ["read:content"])
    response = client.post(
        "/api/content/post/draft-page/preview-token",
        headers=key_headers(read_key["key"]),
    )
    assert response.status_code == 200, response.text

    write_key = create_key(client, admin, ["write:content"])
    response = client.post(
        "/api/content/post/draft-page/preview-token",
        headers=key_headers(write_key["key"]),
    )
    assert response.status_code == 200, response.text

    media_key = create_key(client, admin, ["read:media"])
    response = client.post(
        "/api/content/post/draft-page/preview-token",
        headers=key_headers(media_key["key"]),
    )
    assert response.status_code == 403


def create_locale(client, headers, code="ru"):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": "Russian", "native_name": "Русский"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_translation(
    client,
    headers,
    slug="draft-page",
    locale_code="ru",
    status="draft",
    content_type="post",
):
    response = client.post(
        f"/api/i18n/content/{content_type}/{slug}/translations",
        headers=headers,
        json={
            "locale_code": locale_code,
            "fields": {"title": "Черновик", "body": "Черновой текст"},
            "status": status,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def translation_url(slug="draft-page", locale_code="ru", content_type="post"):
    return f"/api/i18n/content/{content_type}/{slug}/translations/{locale_code}"


def test_draft_translation_requires_valid_preview_token(api):
    client, admin = api
    create_content(client, admin, status="published")
    create_locale(client, admin)
    create_translation(client, admin, status="draft")
    token = preview_token(client, admin)

    assert client.get(translation_url()).status_code == 404
    assert client.get(translation_url(), params={"draft_token": "bad"}).status_code == 404

    response = client.get(translation_url(), params={"draft_token": token})
    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    assert response.json()["fields"]["title"] == "Черновик"


def test_translation_preview_token_for_another_slug_or_type_is_404(api):
    client, admin = api
    create_locale(client, admin)
    create_content(client, admin, status="published")
    create_content(client, admin, slug="other-draft", status="published")
    create_content(client, admin, content_type="page", status="published")
    create_translation(client, admin)
    create_translation(client, admin, slug="other-draft")
    create_translation(client, admin, content_type="page")
    token = preview_token(client, admin)

    assert client.get(translation_url(), params={"draft_token": token}).status_code == 200
    assert client.get(
        translation_url(slug="other-draft"), params={"draft_token": token}
    ).status_code == 404
    assert client.get(
        translation_url(content_type="page"), params={"draft_token": token}
    ).status_code == 404


def test_invalid_translation_preview_token_keeps_published_translation_public(api):
    client, admin = api
    create_content(client, admin, slug="published-page", status="published")
    create_locale(client, admin)
    create_translation(client, admin, slug="published-page", status="published")

    without_token = client.get(translation_url(slug="published-page"))
    assert without_token.status_code == 200

    with_bad_token = client.get(
        translation_url(slug="published-page"), params={"draft_token": "bad"}
    )
    assert with_bad_token.status_code == 200
    assert with_bad_token.json() == without_token.json()


def test_review_translation_is_visible_with_preview_token(api):
    client, admin = api
    create_content(client, admin, status="published")
    create_locale(client, admin)
    create_translation(client, admin, status="review")
    token = preview_token(client, admin)

    assert client.get(translation_url()).status_code == 404
    response = client.get(translation_url(), params={"draft_token": token})
    assert response.status_code == 200
    assert response.json()["status"] == "review"


def test_translation_of_draft_content_is_visible_with_preview_token(api):
    client, admin = api
    create_content(client, admin, status="draft")
    create_locale(client, admin)
    create_translation(client, admin, status="published")
    token = preview_token(client, admin)

    assert client.get(translation_url()).status_code == 404
    response = client.get(translation_url(), params={"draft_token": token})
    assert response.status_code == 200
    assert response.json()["status"] == "published"


def test_inactive_locale_translation_is_visible_with_preview_token(api):
    client, admin = api
    create_content(client, admin, status="published")
    create_locale(client, admin)
    create_translation(client, admin, status="published")
    token = preview_token(client, admin)

    response = client.put("/api/i18n/locales/ru", headers=admin, json={"is_active": False})
    assert response.status_code == 200

    assert client.get(translation_url()).status_code == 404
    response = client.get(translation_url(), params={"draft_token": token})
    assert response.status_code == 200
    assert response.json()["locale_code"] == "ru"
