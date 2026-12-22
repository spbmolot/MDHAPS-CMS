"""Versioned DDL used by migration 025 and disposable create_all databases."""

SOURCES = {"content": "id", "content_versions": "content_id", "content_translations": "content_id"}


def install(connection):
    # Each table has an immutable source id in normal use. Also mark the old
    # source if a bulk import re-parents a translation or history snapshot.
    if connection.dialect.name == "postgresql":
        for column in set(SOURCES.values()):
            connection.exec_driver_sql(
                f"""
                CREATE OR REPLACE FUNCTION mark_catalog_{column}() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF TG_OP = 'DELETE' OR (TG_OP = 'UPDATE' AND OLD.{column} <> NEW.{column}) THEN
                        INSERT INTO catalog_changes VALUES (OLD.{column}, txid_current())
                        ON CONFLICT (content_id) DO UPDATE SET revision = excluded.revision;
                    END IF;
                    IF TG_OP <> 'DELETE' THEN
                        INSERT INTO catalog_changes VALUES (NEW.{column}, txid_current())
                        ON CONFLICT (content_id) DO UPDATE SET revision = excluded.revision;
                    END IF;
                    RETURN NULL;
                END $$"""
            )
        for table, column in SOURCES.items():
            connection.exec_driver_sql(
                f"""
                CREATE TRIGGER catalog_track_{table} AFTER INSERT OR UPDATE OR DELETE
                ON {table} FOR EACH ROW EXECUTE FUNCTION mark_catalog_{column}()"""
            )
    else:
        for table, column in SOURCES.items():
            for op, row in (
                ("insert", "NEW"),
                ("update", "NEW"),
                ("delete", "OLD"),
                ("move", "OLD"),
            ):
                operation = "update" if op == "move" else op
                condition = f"WHEN OLD.{column} <> NEW.{column}" if op == "move" else ""
                connection.exec_driver_sql(
                    f"""
                    CREATE TRIGGER catalog_track_{table}_{op} AFTER {operation} ON {table}
                    FOR EACH ROW {condition}
                    BEGIN
                        INSERT INTO catalog_changes (content_id, revision)
                        VALUES ({row}.{column}, (SELECT coalesce(max(revision),0)+1 FROM catalog_changes))
                        ON CONFLICT(content_id) DO UPDATE SET revision = excluded.revision;
                    END"""
                )


def uninstall(connection):
    if connection.dialect.name == "postgresql":
        for table in SOURCES:
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS catalog_track_{table} ON {table}")
        for column in set(SOURCES.values()):
            connection.exec_driver_sql(f"DROP FUNCTION IF EXISTS mark_catalog_{column}()")
    else:
        for table in SOURCES:
            for op in ("insert", "update", "delete", "move"):
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS catalog_track_{table}_{op}")
