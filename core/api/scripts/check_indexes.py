#!/usr/bin/env python3
"""
PostgreSQL Index Health Check Script
Проверяет использование индексов, bloat, missing indexes
"""

import asyncio
import asyncpg
from typing import List, Dict
from datetime import datetime


async def check_index_usage(conn: asyncpg.Connection) -> List[Dict]:
    """Проверка использования индексов"""
    query = """
        SELECT
            schemaname,
            tablename,
            indexname,
            idx_scan,
            idx_tup_read,
            idx_tup_fetch,
            pg_size_pretty(pg_relation_size(indexrelid)) AS size,
            CASE
                WHEN idx_scan = 0 THEN 'UNUSED'
                WHEN idx_scan < 100 THEN 'LOW_USAGE'
                ELSE 'ACTIVE'
            END AS status
        FROM pg_stat_user_indexes
        WHERE schemaname = 'public'
        ORDER BY pg_relation_size(indexrelid) DESC;
    """

    rows = await conn.fetch(query)
    return [dict(row) for row in rows]


async def check_missing_indexes(conn: asyncpg.Connection) -> List[Dict]:
    """Поиск таблиц без индексов (много seq scans)"""
    query = """
        SELECT
            schemaname,
            tablename,
            seq_scan,
            seq_tup_read,
            idx_scan,
            ROUND(seq_tup_read::numeric / NULLIF(seq_scan, 0), 2) AS avg_rows_per_scan,
            pg_size_pretty(pg_relation_size(schemaname||'.'||tablename)) AS table_size
        FROM pg_stat_user_tables
        WHERE schemaname = 'public'
          AND seq_scan > 0
          AND idx_scan < seq_scan
        ORDER BY seq_tup_read DESC;
    """

    rows = await conn.fetch(query)
    return [dict(row) for row in rows]


async def check_index_bloat(conn: asyncpg.Connection) -> List[Dict]:
    """Проверка bloat индексов"""
    query = """
        SELECT
            schemaname,
            tablename,
            indexname,
            pg_size_pretty(pg_relation_size(indexrelid)) AS index_size,
            idx_scan,
            CASE
                WHEN idx_scan = 0 AND pg_relation_size(indexrelid) > 1048576
                THEN 'CONSIDER_DROP'
                ELSE 'OK'
            END AS recommendation
        FROM pg_stat_user_indexes
        WHERE schemaname = 'public'
        ORDER BY pg_relation_size(indexrelid) DESC;
    """

    rows = await conn.fetch(query)
    return [dict(row) for row in rows]


async def check_cache_hit_ratio(conn: asyncpg.Connection) -> Dict:
    """Проверка cache hit ratio"""
    query = """
        SELECT
            sum(heap_blks_read) AS heap_read,
            sum(heap_blks_hit) AS heap_hit,
            ROUND(
                sum(heap_blks_hit)::numeric /
                NULLIF(sum(heap_blks_hit) + sum(heap_blks_read), 0) * 100,
                2
            ) AS cache_hit_ratio
        FROM pg_statio_user_tables;
    """

    row = await conn.fetchrow(query)
    return dict(row) if row else {}


async def check_slow_queries(conn: asyncpg.Connection) -> List[Dict]:
    """Проверка медленных запросов (требует pg_stat_statements)"""
    try:
        query = """
            SELECT
                LEFT(query, 100) AS query_preview,
                calls,
                ROUND(total_exec_time::numeric, 2) AS total_time_ms,
                ROUND(mean_exec_time::numeric, 2) AS mean_time_ms,
                ROUND(max_exec_time::numeric, 2) AS max_time_ms
            FROM pg_stat_statements
            WHERE mean_exec_time > 100
            ORDER BY total_exec_time DESC
            LIMIT 20;
        """

        rows = await conn.fetch(query)
        return [dict(row) for row in rows]
    except asyncpg.UndefinedTableError:
        return []


def print_section(title: str):
    """Печать секции отчета"""
    print(f"\n{'=' * 80}")
    print(f"  {title}")
    print('=' * 80)


def print_table(data: List[Dict], headers: List[str] = None):
    """Печать таблицы данных"""
    if not data:
        print("  No data")
        return

    if headers is None:
        headers = list(data[0].keys())

    # Calculate column widths
    widths = {}
    for header in headers:
        widths[header] = max(
            len(str(header)),
            max(len(str(row.get(header, ''))) for row in data)
        )

    # Print header
    header_row = "  " + " | ".join(
        str(header).ljust(widths[header]) for header in headers
    )
    print(header_row)
    print("  " + "-" * (len(header_row) - 2))

    # Print rows
    for row in data:
        print("  " + " | ".join(
            str(row.get(header, '')).ljust(widths[header]) for header in headers
        ))


async def main():
    """Основная функция"""
    print(f"\n🔍 PostgreSQL Index Health Check")
    print(f"   Timestamp: {datetime.now().isoformat()}\n")

    # Connection
    conn = await asyncpg.connect(
        host='localhost',
        port=5432,
        user='postgres',
        password='postgres',
        database='mdhaps'
    )

    try:
        # 1. Index Usage
        print_section("1. Index Usage")
        index_usage = await check_index_usage(conn)
        if index_usage:
            print_table(
                index_usage[:20],  # Top 20
                ['tablename', 'indexname', 'idx_scan', 'size', 'status']
            )

            unused = [idx for idx in index_usage if idx['status'] == 'UNUSED']
            if unused:
                print(f"\n  ⚠️  Found {len(unused)} unused indexes!")

        # 2. Missing Indexes
        print_section("2. Potential Missing Indexes")
        missing = await check_missing_indexes(conn)
        if missing:
            print_table(
                missing[:10],
                ['tablename', 'seq_scan', 'idx_scan', 'avg_rows_per_scan', 'table_size']
            )
            if missing:
                print(f"\n  ⚠️  Consider adding indexes to tables with high seq_scan")
        else:
            print("  ✅ No tables with excessive sequential scans")

        # 3. Index Bloat
        print_section("3. Index Bloat Check")
        bloat = await check_index_bloat(conn)
        bloat_issues = [b for b in bloat if b['recommendation'] == 'CONSIDER_DROP']
        if bloat_issues:
            print_table(
                bloat_issues[:10],
                ['indexname', 'index_size', 'idx_scan', 'recommendation']
            )
            print(f"\n  ⚠️  Found {len(bloat_issues)} unused large indexes")
        else:
            print("  ✅ No significant bloat detected")

        # 4. Cache Hit Ratio
        print_section("4. Cache Hit Ratio")
        cache_stats = await check_cache_hit_ratio(conn)
        if cache_stats:
            ratio = cache_stats.get('cache_hit_ratio', 0)
            print(f"  Heap Reads:  {cache_stats.get('heap_read', 0):,}")
            print(f"  Heap Hits:   {cache_stats.get('heap_hit', 0):,}")
            print(f"  Hit Ratio:   {ratio}%")

            if ratio > 99:
                print(f"  ✅ Excellent cache performance")
            elif ratio > 95:
                print(f"  ⚠️  Good but could be improved")
            else:
                print(f"  ❌ Poor cache performance - consider increasing shared_buffers")

        # 5. Slow Queries
        print_section("5. Slow Queries (> 100ms)")
        slow_queries = await check_slow_queries(conn)
        if slow_queries:
            print_table(
                slow_queries[:10],
                ['query_preview', 'calls', 'mean_time_ms', 'max_time_ms']
            )
            print(f"\n  ⚠️  Found {len(slow_queries)} slow queries")
        else:
            print("  ✅ No slow queries found (or pg_stat_statements not enabled)")

        # Summary
        print_section("Summary")
        print(f"  Total Indexes: {len(index_usage)}")
        print(f"  Unused Indexes: {len([i for i in index_usage if i['status'] == 'UNUSED'])}")
        print(f"  Low Usage Indexes: {len([i for i in index_usage if i['status'] == 'LOW_USAGE'])}")
        print(f"  Tables with Missing Indexes: {len(missing)}")
        print(f"  Cache Hit Ratio: {cache_stats.get('cache_hit_ratio', 0)}%")
        print(f"  Slow Queries: {len(slow_queries)}")

        print("\n" + "=" * 80)
        print("  ✅ Check complete!")
        print("=" * 80 + "\n")

    finally:
        await conn.close()


if __name__ == '__main__':
    asyncio.run(main())
