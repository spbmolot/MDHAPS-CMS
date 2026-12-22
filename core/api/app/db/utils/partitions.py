"""Table partitioning utilities for PostgreSQL"""

from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger

logger = get_logger(__name__)


async def create_monthly_partitions(
    session: AsyncSession,
    table_name: str = "content",
    months_ahead: int = 3,
    date_column: str = "created_at",
) -> list[str]:
    """
    Create monthly partitions for time-based partitioning

    Args:
        session: Database session
        table_name: Name of the parent table
        months_ahead: Number of months to create partitions for
        date_column: Column to partition by

    Returns:
        List of created partition names

    Example:
        async with get_session_context() as session:
            partitions = await create_monthly_partitions(session, months_ahead=6)
            print(f"Created {len(partitions)} partitions")
    """
    created_partitions = []
    current = datetime.utcnow()

    for i in range(months_ahead):
        # Calculate month
        month_date = current + timedelta(days=30 * i)
        partition_name = f"{table_name}_{month_date.strftime('%Y_%m')}"
        start_date = month_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Calculate end date (first day of next month)
        if month_date.month == 12:
            end_date = month_date.replace(year=month_date.year + 1, month=1, day=1)
        else:
            end_date = month_date.replace(month=month_date.month + 1, day=1)

        try:
            # Check if partition exists
            check_query = text("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_class
                    WHERE relname = :partition_name
                )
            """)
            result = await session.execute(check_query, {"partition_name": partition_name})
            exists = result.scalar()

            if exists:
                logger.info(f"Partition {partition_name} already exists, skipping")
                continue

            # Create partition
            create_query = text(f"""
                CREATE TABLE {partition_name} PARTITION OF {table_name}
                FOR VALUES FROM ('{start_date.isoformat()}') TO ('{end_date.isoformat()}')
            """)
            await session.execute(create_query)
            await session.commit()

            created_partitions.append(partition_name)
            logger.info(
                f"Created partition: {partition_name}",
                start_date=start_date.isoformat(),
                end_date=end_date.isoformat(),
            )

        except Exception as e:
            logger.error(f"Failed to create partition {partition_name}", error=str(e))
            await session.rollback()
            raise

    return created_partitions


async def create_tenant_partition(
    session: AsyncSession, tenant_id: str, table_name: str = "content"
) -> str:
    """
    Create partition for a specific tenant

    Args:
        session: Database session
        tenant_id: Tenant identifier
        table_name: Name of the parent table

    Returns:
        Name of the created partition

    Example:
        async with get_session_context() as session:
            partition = await create_tenant_partition(session, "tenant_123")
            print(f"Created partition: {partition}")
    """
    partition_name = f"{table_name}_tenant_{tenant_id.replace('-', '_')}"

    try:
        # Check if partition exists
        check_query = text("""
            SELECT EXISTS (
                SELECT 1 FROM pg_class
                WHERE relname = :partition_name
            )
        """)
        result = await session.execute(check_query, {"partition_name": partition_name})
        exists = result.scalar()

        if exists:
            logger.info(f"Partition {partition_name} already exists")
            return partition_name

        # Create partition
        create_query = text(f"""
            CREATE TABLE {partition_name} PARTITION OF {table_name}
            FOR VALUES IN ('{tenant_id}')
        """)
        await session.execute(create_query)
        await session.commit()

        logger.info(f"Created tenant partition: {partition_name}", tenant_id=tenant_id)
        return partition_name

    except Exception as e:
        logger.error(f"Failed to create tenant partition {partition_name}", error=str(e))
        await session.rollback()
        raise


async def drop_old_partitions(
    session: AsyncSession,
    table_name: str = "content",
    months_to_keep: int = 12,
) -> list[str]:
    """
    Drop partitions older than specified months

    Args:
        session: Database session
        table_name: Name of the parent table
        months_to_keep: Number of months of data to keep

    Returns:
        List of dropped partition names

    Example:
        async with get_session_context() as session:
            dropped = await drop_old_partitions(session, months_to_keep=12)
            print(f"Dropped {len(dropped)} old partitions")
    """
    dropped_partitions = []
    cutoff_date = datetime.utcnow() - timedelta(days=30 * months_to_keep)

    try:
        # Find old partitions
        query = text("""
            SELECT
                child.relname AS partition_name
            FROM pg_inherits
            JOIN pg_class parent ON pg_inherits.inhparent = parent.oid
            JOIN pg_class child ON pg_inherits.inhrelid = child.oid
            WHERE parent.relname = :table_name
            AND child.relname LIKE :pattern
        """)

        result = await session.execute(
            query, {"table_name": table_name, "pattern": f"{table_name}_%"}
        )
        partitions = result.fetchall()

        for partition in partitions:
            partition_name = partition[0]

            # Extract date from partition name (e.g., content_2024_01)
            try:
                parts = partition_name.split("_")
                if len(parts) >= 3:
                    year = int(parts[-2])
                    month = int(parts[-1])
                    partition_date = datetime(year, month, 1)

                    if partition_date < cutoff_date:
                        # Drop partition
                        drop_query = text(f"DROP TABLE IF EXISTS {partition_name}")
                        await session.execute(drop_query)
                        await session.commit()

                        dropped_partitions.append(partition_name)
                        logger.info(
                            f"Dropped old partition: {partition_name}",
                            partition_date=partition_date.isoformat(),
                        )
            except (ValueError, IndexError):
                logger.warning(f"Could not parse date from partition name: {partition_name}")
                continue

    except Exception as e:
        logger.error("Failed to drop old partitions", error=str(e))
        await session.rollback()
        raise

    return dropped_partitions


async def list_partitions(session: AsyncSession, table_name: str = "content") -> list[dict]:
    """
    List all partitions for a table

    Args:
        session: Database session
        table_name: Name of the parent table

    Returns:
        List of partition info dicts

    Example:
        async with get_session_context() as session:
            partitions = await list_partitions(session)
            for partition in partitions:
                print(f"{partition['name']}: {partition['size']}")
    """
    query = text("""
        SELECT
            child.relname AS partition_name,
            pg_size_pretty(pg_total_relation_size(child.oid)) AS size,
            pg_stat_get_tuples_inserted(child.oid) AS inserts,
            pg_stat_get_tuples_updated(child.oid) AS updates,
            pg_stat_get_tuples_deleted(child.oid) AS deletes
        FROM pg_inherits
        JOIN pg_class parent ON pg_inherits.inhparent = parent.oid
        JOIN pg_class child ON pg_inherits.inhrelid = child.oid
        WHERE parent.relname = :table_name
        ORDER BY child.relname
    """)

    result = await session.execute(query, {"table_name": table_name})
    rows = result.fetchall()

    partitions = []
    for row in rows:
        partitions.append(
            {
                "name": row[0],
                "size": row[1],
                "inserts": row[2],
                "updates": row[3],
                "deletes": row[4],
            }
        )

    return partitions
