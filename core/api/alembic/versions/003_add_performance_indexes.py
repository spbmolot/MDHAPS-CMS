"""Add performance indexes for content queries (адаптировано под реальную схему)

Revision ID: 003
Revises: 20250103_0010
Create Date: 2025-01-03 01:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '003'
down_revision = '20250103_0010'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Добавляет производительные индексы для реальной схемы БД.

    Реальная схема использует:
    - tenant_id (вместо site_id)
    - НЕТ deleted_at (hard delete)
    - fields JSONB (вместо отдельных title, body, excerpt)
    - meta JSONB (вместо metadata)
    - created_by/updated_by (вместо author_id)
    """
    # Partial, GIN and covering indexes: PostgreSQL only
    if op.get_bind().dialect.name != "postgresql":
        return

    # 1. Partial index for published content by tenant
    # Оптимизирует запросы публичного контента для конкретного тенанта
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_tenant_published
        ON content (tenant_id, published_at DESC)
        WHERE status = 'published';
    """)

    # 2. Partial index for draft content (admin queries)
    # Оптимизирует список черновиков в админке
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_tenant_draft
        ON content (tenant_id, updated_at DESC)
        WHERE status = 'draft';
    """)

    # 3. Composite index for content type + tenant filtering
    # Оптимизирует фильтрацию по типу контента в рамках тенанта
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_tenant_type_published
        ON content (tenant_id, content_type_id, published_at DESC)
        WHERE status = 'published';
    """)

    # 4. Index for created_by (author) queries
    # Оптимизирует запросы "контент созданный пользователем X"
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_created_by_published
        ON content (created_by, published_at DESC)
        WHERE status = 'published';
    """)

    # 5. GIN index for full-text search в JSONB fields
    # Позволяет искать по полям внутри JSONB (title, body, excerpt и т.д.)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_fields_text_search
        ON content USING GIN (
            to_tsvector('english',
                coalesce(fields->>'title', '') || ' ' ||
                coalesce(fields->>'excerpt', '') || ' ' ||
                coalesce(fields->>'body', '')
            )
        );
    """)

    # 6. Covering index для list queries
    # Index-only scan для списков контента (все нужные данные в индексе)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_list_covering
        ON content (tenant_id, content_type_id, status, published_at DESC)
        INCLUDE (id, slug, version)
        WHERE status = 'published';
    """)

    # 7. Index для updated_by (последний редактор)
    # Оптимизирует запросы "контент отредактированный пользователем X"
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_updated_by_recent
        ON content (updated_by, updated_at DESC);
    """)

    # 8. Partial index для будущего функционала scheduled publishing
    # Если будет добавлен статус 'scheduled'
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_content_scheduled
        ON content (published_at)
        WHERE status = 'scheduled';
    """)

    # 9. GIN index для поиска по meta JSONB с jsonb_path_ops
    # Уже есть базовый GIN индекс, добавляем оптимизированный для @> оператора
    # (пропускаем, т.к. ix_content_meta_gin уже создан в базовой миграции)


def downgrade() -> None:
    """Удаляет все производительные индексы"""
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP INDEX IF EXISTS idx_content_tenant_published;")
    op.execute("DROP INDEX IF EXISTS idx_content_tenant_draft;")
    op.execute("DROP INDEX IF EXISTS idx_content_tenant_type_published;")
    op.execute("DROP INDEX IF EXISTS idx_content_created_by_published;")
    op.execute("DROP INDEX IF EXISTS idx_content_fields_text_search;")
    op.execute("DROP INDEX IF EXISTS idx_content_list_covering;")
    op.execute("DROP INDEX IF EXISTS idx_content_updated_by_recent;")
    op.execute("DROP INDEX IF EXISTS idx_content_scheduled;")
