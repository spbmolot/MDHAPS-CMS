"""Tests for Pydantic schemas"""

import pytest
from pydantic import ValidationError

from app.schemas.content import ContentCreate, ContentUpdate
from app.schemas.media import MediaCreate, MediaUpdate
from app.schemas.user import UserCreate, PasswordChange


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
        from pydantic import Field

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
