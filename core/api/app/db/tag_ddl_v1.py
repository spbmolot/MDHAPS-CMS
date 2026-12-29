"""Transactional tag projection for revision 032, including bulk SQL and COPY.

An empty locale denotes the original. Only published translations can override
it, and only a non-empty translation replaces the original field. The index
prefix keeps even an unbounded legacy tag below PostgreSQL's B-tree key limit.
"""
SOURCES = ("content", "content_translations")
PREFIX = 128
# Both engines must trim exactly the same characters as str.strip().
_SPACE = "\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"


def _project(table, postgres, *, backfill=False):
    """Reuse the exact same projection for migration and subsequent writes."""
    translated = table == "content_translations"
    row = "src" if backfill else "NEW"
    content = row + (".content_id" if translated else ".id")
    locale = row + ".locale_id" if translated else "''"
    source = f"{table} AS src CROSS JOIN" if backfill else ""
    active = f"{row}.status = 'published' AND" if translated else ""
    # Keep an empty token for a nonempty override like "," or [" "]. It
    # suppresses fallback but can never match a non-empty requested tag.
    if postgres:
        raw = f"({row}.fields -> 'tags')"
        values = f"""jsonb_array_elements(
            CASE jsonb_typeof({raw})
                WHEN 'array' THEN {raw}
                WHEN 'string' THEN to_jsonb(string_to_array(
                    nullif(btrim({row}.fields ->> 'tags', '{_SPACE}'), ''), ','))
            END
        ) AS parts(item)"""
        tag = f"btrim(CASE WHEN jsonb_typeof(item)='string' THEN item #>> '{{}}' ELSE '' END, '{_SPACE}')"
    else:
        raw = f"json_extract({row}.fields, '$.tags')"
        # Quote first to preserve embedded quotes and backslashes. Arrays
        # are already tokenized, so a comma inside a legacy array item stays.
        values = f"""json_each(
            CASE json_type({row}.fields, '$.tags')
                WHEN 'array' THEN {raw}
                WHEN 'text' THEN CASE WHEN trim({raw}, '{_SPACE}') <> ''
                    THEN '[' || replace(json_quote({raw}), ',', '","') || ']' END
            END
        ) AS parts"""
        tag = f"trim(CASE WHEN parts.type='text' THEN parts.value ELSE '' END, '{_SPACE}')"
    return f"""
        INSERT INTO content_tag_index (content_id, locale_id, prefix, tag)
        SELECT DISTINCT {content}, {locale}, substr({tag}, 1, {PREFIX}), {tag}
        FROM {source} {values}
        WHERE {active} {row}.fields IS NOT NULL"""


def _delete(table):
    identity = (
        "content_id = OLD.id AND locale_id = ''"
        if table == "content"
        else "content_id = OLD.content_id AND locale_id = OLD.locale_id"
    )
    return f"DELETE FROM content_tag_index WHERE {identity}"


def install(connection, *, backfill=False):
    pg = connection.dialect.name == "postgresql"
    execute = connection.exec_driver_sql
    if pg and backfill:
        # Prevent a window where the trigger and the initial copy both see
        # the same insert. Readers continue to use the old schema until commit.
        execute("LOCK TABLE content, content_translations IN SHARE ROW EXCLUSIVE MODE")
    for table in SOURCES:
        keys = ("id",) if table == "content" else ("content_id", "locale_id", "status")
        changes = ", ".join((*keys, "fields"))
        name = f"tag_index_{table}"
        if pg:
            same = " AND ".join(f"OLD.{k} = NEW.{k}" for k in keys)
            execute(f"""
                CREATE OR REPLACE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF TG_OP = 'UPDATE' AND {same}
                        AND (OLD.fields -> 'tags') IS NOT DISTINCT FROM (NEW.fields -> 'tags') THEN
                        RETURN NULL;
                    END IF;
                    IF TG_OP <> 'INSERT' THEN {_delete(table)}; END IF;
                    IF TG_OP <> 'DELETE' THEN {_project(table, pg)}; END IF;
                    RETURN NULL;
                END $$""")
            execute(f"""CREATE TRIGGER {name} AFTER INSERT OR DELETE OR UPDATE OF {changes}
                ON {table} FOR EACH ROW EXECUTE FUNCTION {name}()""")
        else:
            different = " OR ".join(f"OLD.{k} IS NOT NEW.{k}" for k in keys)
            changed = f"""WHEN {different}
                OR json_type(OLD.fields, '$.tags') IS NOT json_type(NEW.fields, '$.tags')
                OR json_extract(OLD.fields, '$.tags') IS NOT json_extract(NEW.fields, '$.tags')"""
            for event in ("insert", "update", "delete"):
                update = event == "update"
                execute(f"""
                    CREATE TRIGGER {name}_{event} AFTER {event} {f'OF {changes}' if update else ''}
                    ON {table} FOR EACH ROW {changed if update else ''}
                    BEGIN
                        {_delete(table) + ';' if event != 'insert' else ''}
                        {_project(table, pg) + ';' if event != 'delete' else ''}
                    END""")
        if backfill:
            execute(_project(table, pg, backfill=True))


def uninstall(connection):
    for table in SOURCES:
        name = f"tag_index_{table}"
        if connection.dialect.name == "postgresql":
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {name} ON {table}")
            connection.exec_driver_sql(f"DROP FUNCTION IF EXISTS {name}()")
        else:
            for event in ("insert", "update", "delete"):
                connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {name}_{event}")
