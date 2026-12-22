"""Initial schema with JSONB and optimized indexes

Revision ID: 20250103_0010
Revises:
Create Date: 2025-01-03 00:10:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on PostgreSQL, JSON elsewhere (SQLite)
JSON_ = sa.JSON().with_variant(JSONB(), "postgresql")


# revision identifiers, used by Alembic.
revision: str = '20250103_0010'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create initial schema with PostgreSQL optimizations"""

    # Create roles table
    op.create_table(
        'roles',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('permissions', JSON_, nullable=False, server_default='[]'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_roles_name', 'roles', ['name'], unique=True)

    # Create users table
    op.create_table(
        'users',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('username', sa.String(50), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=True),
        sa.Column('last_name', sa.String(100), nullable=True),
        sa.Column('avatar_url', sa.String(500), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('email_verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('last_login', sa.DateTime(timezone=True), nullable=True),
        sa.Column('role_id', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['role_id'], ['roles.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
    op.create_index('ix_users_username', 'users', ['username'], unique=True)
    op.create_index('ix_users_role_id', 'users', ['role_id'])
    op.create_index('ix_users_is_active', 'users', ['is_active'])
    op.create_index('ix_users_email_username', 'users', ['email', 'username'])

    # Create content table with JSONB and advanced indexes
    op.create_table(
        'content',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('content_type_id', sa.String(100), nullable=False),
        sa.Column('slug', sa.String(255), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('fields', JSON_, nullable=False, server_default='{}'),
        sa.Column('meta', JSON_, nullable=True),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tenant_id', sa.String(100), nullable=True),
        sa.Column('created_by', sa.String(), nullable=False),
        sa.Column('updated_by', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Standard indexes
    op.create_index('ix_content_content_type_id', 'content', ['content_type_id'])
    op.create_index('ix_content_slug', 'content', ['slug'])
    op.create_index('ix_content_status', 'content', ['status'])
    op.create_index('ix_content_published_at', 'content', ['published_at'])
    op.create_index('ix_content_tenant_id', 'content', ['tenant_id'])
    op.create_index('ix_content_created_by', 'content', ['created_by'])
    op.create_index('ix_content_updated_by', 'content', ['updated_by'])

    # Composite indexes
    op.create_index('ix_content_type_status', 'content', ['content_type_id', 'status'])
    op.create_index('ix_content_type_slug', 'content', ['content_type_id', 'slug'], unique=True)
    op.create_index('ix_content_tenant_type', 'content', ['tenant_id', 'content_type_id'])

    # PostgreSQL-only indexes: partial and GIN (JSONB)
    if op.get_bind().dialect.name == "postgresql":
        _postgres_indexes()

    # Create media table
    op.create_table(
        'media',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('mime_type', sa.String(100), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('storage_path', sa.String(500), nullable=False),
        sa.Column('url', sa.String(500), nullable=False),
        sa.Column('folder', sa.String(255), nullable=True),
        sa.Column('alt_text', sa.String(500), nullable=True),
        sa.Column('caption', sa.String(1000), nullable=True),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('duration', sa.Float(), nullable=True),
        sa.Column('uploaded_by', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_media_mime_type', 'media', ['mime_type'])
    op.create_index('ix_media_folder', 'media', ['folder'])
    op.create_index('ix_media_uploaded_by', 'media', ['uploaded_by'])
    op.create_index('ix_media_storage_path', 'media', ['storage_path'], unique=True)


def _postgres_indexes() -> None:
    # Partial index for published content only (more efficient)
    op.execute("""
        CREATE INDEX ix_content_published
        ON content (content_type_id, published_at)
        WHERE status = 'published'
    """)

    # GIN indexes for JSONB path queries
    op.create_index('ix_content_fields_gin', 'content', ['fields'], postgresql_using='gin')
    op.create_index('ix_content_meta_gin', 'content', ['meta'], postgresql_using='gin')


def downgrade() -> None:
    """Drop all tables"""
    op.drop_table('media')
    op.drop_table('content')
    op.drop_table('users')
    op.drop_table('roles')
