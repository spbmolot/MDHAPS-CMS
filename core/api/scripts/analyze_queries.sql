-- Query Performance Analysis Script для MDHAPS
-- Запустить: psql -d mdhaps -f analyze_queries.sql

\timing on
\x auto

-- ====================
-- 1. Homepage Query (Published Content)
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug, excerpt, featured_image, published_at, content_type
FROM content
WHERE site_id = 1
  AND status = 'published'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT 10;

-- Expected: Index Only Scan using idx_content_list_covering
-- Target: < 1ms execution time

-- ====================
-- 2. Author Posts Query
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug, published_at
FROM content
WHERE author_id = 1
  AND status = 'published'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT 20;

-- Expected: Index Scan using idx_content_author
-- Target: < 2ms execution time

-- ====================
-- 3. Category Filtering
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug, excerpt, published_at
FROM content
WHERE category_id = 1
  AND status = 'published'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT 20;

-- Expected: Index Scan using idx_content_category
-- Target: < 2ms execution time

-- ====================
-- 4. Full-Text Search
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    id,
    title,
    slug,
    ts_rank(
        to_tsvector('english', coalesce(title, '') || ' ' || coalesce(body, '')),
        to_tsquery('english', 'nextjs & performance')
    ) AS rank
FROM content
WHERE to_tsvector('english', coalesce(title, '') || ' ' || coalesce(body, ''))
      @@ to_tsquery('english', 'nextjs & performance')
  AND status = 'published'
  AND deleted_at IS NULL
ORDER BY rank DESC
LIMIT 10;

-- Expected: Bitmap Index Scan on idx_content_search
-- Target: < 10ms execution time

-- ====================
-- 5. Slug Lookup (Single Record)
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug, body, metadata, published_at
FROM content
WHERE site_id = 1
  AND slug = 'my-awesome-post'
  AND deleted_at IS NULL;

-- Expected: Index Scan using idx_content_slug_unique
-- Target: < 0.5ms execution time

-- ====================
-- 6. JSONB Metadata Query
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, metadata
FROM content
WHERE metadata @> '{"featured": true}'
  AND status = 'published'
  AND deleted_at IS NULL
LIMIT 20;

-- Expected: Bitmap Index Scan on idx_content_metadata_gin
-- Target: < 5ms execution time

-- ====================
-- 7. Scheduled Content (Background Job)
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, published_at
FROM content
WHERE status = 'scheduled'
  AND published_at <= NOW()
  AND deleted_at IS NULL
LIMIT 100;

-- Expected: Index Scan using idx_content_scheduled
-- Target: < 2ms execution time

-- ====================
-- 8. Draft Content (Admin)
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug, updated_at
FROM content
WHERE site_id = 1
  AND status = 'draft'
  AND deleted_at IS NULL
ORDER BY updated_at DESC
LIMIT 20;

-- Expected: Index Scan using idx_content_draft
-- Target: < 2ms execution time

-- ====================
-- 9. Content by Type
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, content_type, published_at
FROM content
WHERE site_id = 1
  AND content_type = 'post'
  AND status = 'published'
  AND deleted_at IS NULL
ORDER BY published_at DESC
LIMIT 20;

-- Expected: Index Scan using idx_content_type_status
-- Target: < 2ms execution time

-- ====================
-- 10. Related Content (Tags)
-- ====================

EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, title, slug
FROM content
WHERE metadata @> '{"tags": ["nextjs"]}'
  AND status = 'published'
  AND deleted_at IS NULL
  AND id != 123
LIMIT 5;

-- Expected: Bitmap Index Scan on idx_content_metadata_gin
-- Target: < 5ms execution time

\echo '\n=== Query Analysis Complete ==='
\echo 'Check execution times and index usage above'
\echo 'All queries should use indexes (no Seq Scan)'
