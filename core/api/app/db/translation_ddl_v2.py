"""Frozen PostgreSQL projection for migration 029 and new test databases."""

from sqlalchemy import Connection


def install(connection: Connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    # A pair contains the ordinary JSON and the identity-indexed sections.
    # Keep ordinary arrays positional, even if their entries have a type key.
    connection.exec_driver_sql("""
        CREATE OR REPLACE FUNCTION mdhaps_translation_parts(
            doc jsonb, identities jsonb, block_list boolean
        ) RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $$
        DECLARE
            body jsonb;
            sections jsonb := '{}'::jsonb;
            child jsonb;
            element jsonb;
            name text;
            key_id text;
            typed boolean;
        BEGIN
            IF jsonb_typeof(doc) = 'array' THEN
                body := '[]'::jsonb;
                FOR element IN SELECT * FROM jsonb_array_elements(doc) LOOP
                    child := mdhaps_translation_parts(element, identities, false);
                    sections := sections || (child->1);
                    key_id := element->>'_block_id';
                    IF jsonb_typeof(element->'type') = 'string' AND key_id ~ '^[0-9a-f]{32}$'
                        AND identities ? key_id THEN
                        sections := sections || jsonb_build_object(key_id, child->0);
                    ELSE
                        body := body || jsonb_build_array(child->0);
                        IF jsonb_typeof(element->'type') IS DISTINCT FROM 'string' THEN
                            block_list := false;
                        END IF;
                    END IF;
                END LOOP;
                IF block_list AND jsonb_array_length(body) > 1 THEN
                    SELECT jsonb_agg(item ORDER BY item) INTO body
                    FROM jsonb_array_elements(body) AS legacy(item);
                END IF;
            ELSIF jsonb_typeof(doc) = 'object' THEN
                body := '{}'::jsonb;
                typed := jsonb_typeof(doc->'type') = 'string';
                FOR name, element IN SELECT * FROM jsonb_each(doc) LOOP
                    IF typed AND name IN ('_design', '_block_id') THEN CONTINUE; END IF;
                    child := mdhaps_translation_parts(element, identities, name = 'blocks');
                    body := body || jsonb_build_object(name, child->0);
                    sections := sections || (child->1);
                END LOOP;
            ELSE
                body := doc;
            END IF;
            RETURN jsonb_build_array(body, sections);
        END $$""")
    connection.exec_driver_sql("""
        CREATE OR REPLACE FUNCTION mdhaps_translation_fields(value jsonb)
        RETURNS jsonb LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
            SELECT mdhaps_translation_parts(value, '[]'::jsonb, false)->0
        $$""")
    connection.exec_driver_sql("""
        CREATE OR REPLACE FUNCTION mdhaps_same_translation(a jsonb, b jsonb)
        RETURNS boolean LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $$
        DECLARE
            left_ids jsonb := jsonb_path_query_array(a, 'lax $.**._block_id');
            right_ids jsonb := jsonb_path_query_array(b, 'lax $.**._block_id');
            identities jsonb;
        BEGIN
            -- Adding IDs to a whole or partially migrated page is metadata.
            -- Replacing IDs on both sides is a change in block membership.
            identities := CASE
                WHEN left_ids <@ right_ids THEN left_ids
                WHEN right_ids <@ left_ids THEN right_ids
                ELSE left_ids || right_ids END;
            RETURN mdhaps_translation_parts(a, identities, false)
                 = mdhaps_translation_parts(b, identities, false);
        END $$""")


def uninstall_helpers(connection: Connection) -> None:
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("DROP FUNCTION IF EXISTS mdhaps_same_translation(jsonb,jsonb)")
        connection.exec_driver_sql("DROP FUNCTION IF EXISTS mdhaps_translation_parts(jsonb,jsonb,boolean)")
