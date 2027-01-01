"""Tests for Pydantic schemas"""

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.schemas.base import TimestampMixin
from app.schemas.content import ContentCreate, ContentRead, ContentUpdate
from app.schemas.media import MediaCreate
from app.schemas.user import PasswordChange, UserCreate, UserRead


class TestDateTimeSchemas:
    def test_schedule_normalizes_to_utc_and_keeps_python_datetimes(self):
        schedule = {
            "publish_at": "2026-12-01T10:00:00",
            "unpublish_at": "2026-12-01T14:00:00+03:00",
        }
        for model in (
            ContentCreate(content_type_id="article", slug="post", **schedule),
            ContentUpdate(**schedule),
        ):
            python_data = model.model_dump()
            assert python_data["publish_at"] == datetime(2026, 12, 1, 10, tzinfo=UTC)
            assert python_data["unpublish_at"] == datetime(2026, 12, 1, 11, tzinfo=UTC)
            json_data = model.model_dump(mode="json")
            assert json_data["publish_at"] == "2026-12-01T10:00:00+00:00"
            assert json_data["unpublish_at"] == "2026-12-01T11:00:00+00:00"
            assert json.loads(model.model_dump_json()) == json_data

    def test_explicit_null_clears_schedule_without_setting_other_fields(self):
        update = ContentUpdate.model_validate_json('{"publish_at":null}')
        assert update.model_dump(mode="json", exclude_unset=True) == {"publish_at": None}

    @pytest.mark.parametrize(
        "value",
        [
            datetime(2026, 12, 1, tzinfo=UTC),
            datetime(2026, 12, 1, 10, 0, 0, 123456),
            datetime.fromisoformat("2026-12-01T12:00:00+03:00"),
            None,
        ],
    )
    def test_read_dates_and_timestamp_mixin(self, value):
        stamps = {
            "created_at": datetime(2026, 12, 1, tzinfo=UTC),
            "updated_at": datetime(2026, 12, 2),
        }
        content = ContentRead(
            **stamps,
            id="1",
            content_type_id="article",
            slug="post",
            version=1,
            status="draft",
            created_by="user",
            updated_by="user",
            published_at=value,
        )
        user = UserRead(
            **stamps,
            id="user",
            username="tester",
            email="tester@example.com",
            role={"id": "editor", "name": "Editor"},
            last_login=value,
        )
        expected = value.isoformat() if value is not None else None
        assert content.model_dump()["published_at"] == value
        assert user.model_dump()["last_login"] == value
        assert content.model_dump_public()["publishedAt"] == expected
        assert user.model_dump_admin()["lastLogin"] == expected
        for model in (TimestampMixin(**stamps), content, user):
            for mode in ("python", "json"):
                data = model.model_dump(mode=mode)
                assert data["created_at"] == "2026-12-01T00:00:00+00:00"
                assert data["updated_at"] == "2026-12-02T00:00:00"

    @pytest.mark.parametrize("mode", ["validation", "serialization"])
    def test_json_schema_preserves_nullable_dates_and_aliases(self, mode):
        for model, names in (
            (ContentCreate, ("publish_at", "unpublish_at")),
            (ContentUpdate, ("publish_at", "unpublish_at")),
            (ContentRead, ("publishAt", "unpublishAt", "publishedAt")),
            (UserRead, ("lastLogin",)),
        ):
            props = model.model_json_schema(mode=mode)["properties"]
            for name in names:
                assert props[name]["anyOf"] == [
                    {"type": "string", "format": "date-time"},
                    {"type": "null"},
                ]
            if issubclass(model, TimestampMixin):
                for name in ("createdAt", "updatedAt"):
                    assert props[name]["format"] == "date-time"


class TestContentSchemas:
    """Tests for content schemas"""

    def test_content_create_valid(self):
        """Test valid content creation"""
        content = ContentCreate(
            content_type_id="article",
            slug="my-first-article",
            fields={"title": "My Article", "body": "Content here"},
            status="draft",
        )
        assert content.slug == "my-first-article"
        assert content.status == "draft"

    def test_content_create_invalid_slug(self):
        """Test content creation with invalid slug"""
        with pytest.raises(ValidationError) as exc_info:
            ContentCreate(
                content_type_id="article",
                slug="My Article!",  # Invalid: uppercase and special chars
                fields={},
            )
        assert "slug" in str(exc_info.value).lower()

    def test_content_create_slug_with_hyphen_edges(self):
        """Test slug validation for leading/trailing hyphens"""
        with pytest.raises(ValidationError):
            ContentCreate(
                content_type_id="article",
                slug="-invalid-slug",
                fields={},
            )

    def test_content_update_at_least_one_field(self):
        """Test that update requires at least one field"""
        with pytest.raises(ValidationError) as exc_info:
            ContentUpdate()
        assert "at least one field" in str(exc_info.value).lower()

    def test_content_update_valid(self):
        """Test valid content update"""
        update = ContentUpdate(slug="updated-slug")
        assert update.slug == "updated-slug"
        assert update.status is None


class TestMediaSchemas:
    """Tests for media schemas"""

    def test_media_create_valid(self):
        """Test valid media creation"""
        media = MediaCreate(
            filename="test.jpg",
            mime_type="image/jpeg",
            size=1024,
        )
        assert media.filename == "test.jpg"
        assert media.mime_type == "image/jpeg"

    def test_media_create_invalid_mime_type(self):
        """Test media creation with invalid MIME type"""
        with pytest.raises(ValidationError) as exc_info:
            MediaCreate(
                filename="test.exe",
                mime_type="application/x-executable",  # Not allowed
                size=1024,
            )
        assert "mime type" in str(exc_info.value).lower()

    def test_media_create_path_traversal(self):
        """Test filename validation prevents path traversal"""
        with pytest.raises(ValidationError):
            MediaCreate(
                filename="../../../etc/passwd",
                mime_type="image/jpeg",
                size=1024,
            )

    def test_media_create_size_limit(self):
        """Test file size limit (100MB)"""
        with pytest.raises(ValidationError):
            MediaCreate(
                filename="huge.mp4",
                mime_type="video/mp4",
                size=200_000_000,  # 200MB - exceeds limit
            )


class TestUserSchemas:
    """Tests for user schemas"""

    def test_user_create_valid(self):
        """Test valid user creation"""
        user = UserCreate(
            email="test@example.com",
            username="testuser",
            password="SecurePass123!",
            role_id="role-contributor-001",
        )
        assert user.email == "test@example.com"
        assert user.username == "testuser"

    def test_user_create_weak_password(self):
        """Test user creation with weak password"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(
                email="test@example.com",
                username="testuser",
                password="weak",  # Too short, no uppercase, no special
                role_id="role-contributor-001",
            )
        assert "password" in str(exc_info.value).lower()

    def test_user_create_no_uppercase(self):
        """Test password requires uppercase"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(
                email="test@example.com",
                username="testuser",
                password="securepass123!",  # No uppercase
                role_id="role-contributor-001",
            )
        assert "uppercase" in str(exc_info.value).lower()

    def test_user_create_no_special_char(self):
        """Test password requires special character"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(
                email="test@example.com",
                username="testuser",
                password="SecurePass123",  # No special char
                role_id="role-contributor-001",
            )
        assert "special character" in str(exc_info.value).lower()

    def test_user_username_lowercase(self):
        """Test username is normalized to lowercase"""
        user = UserCreate(
            email="Test@Example.com",
            username="TestUser",
            password="SecurePass123!",
            role_id="role-contributor-001",
        )
        assert user.username == "testuser"
        assert user.email == "test@example.com"

    def test_password_change_same_password(self):
        """Test password change rejects same password"""
        with pytest.raises(ValidationError) as exc_info:
            PasswordChange(
                current_password="SecurePass123!",
                new_password="SecurePass123!",  # Same as current
            )
        assert "different" in str(exc_info.value).lower()


class TestBaseSchemas:
    """Tests for base schemas"""

    def test_camel_case_serialization(self):
        """Test camelCase alias generation"""
        from app.schemas.base import CamelCaseSchema

        class TestSchema(CamelCaseSchema):
            first_name: str
            last_name: str
            email_address: str

        obj = TestSchema(
            first_name="John",
            last_name="Doe",
            email_address="john@example.com",
        )

        # Serialize with aliases
        data = obj.model_dump(by_alias=True)
        assert "firstName" in data
        assert "lastName" in data
        assert "emailAddress" in data

    def test_pagination_meta(self):
        """Test pagination metadata"""
        from app.schemas.base import PaginationMeta

        meta = PaginationMeta(
            page=2,
            page_size=10,
            total_items=100,
            total_pages=10,
        )
        assert meta.page == 2
        assert meta.total_pages == 10
