"""PostgreSQL translation projection for migration 027 and create_all test databases."""


def install(connection):
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("""
            CREATE OR REPLACE FUNCTION mdhaps_translation_fields(value jsonb)
            RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $$
            BEGIN
                IF jsonb_typeof(value) = 'array' THEN
                    RETURN coalesce((
                        SELECT jsonb_agg(mdhaps_translation_fields(item) ORDER BY ord)
                        FROM jsonb_array_elements(value) WITH ORDINALITY AS items(item, ord)
                    ), '[]'::jsonb);
                ELSIF jsonb_typeof(value) = 'object' THEN
                    RETURN coalesce((
                        SELECT jsonb_object_agg(k, mdhaps_translation_fields(v))
                        FROM jsonb_each(value) AS pairs(k,v)
                        WHERE k <> '_design' OR jsonb_typeof(value->'type') IS DISTINCT FROM 'string'
                    ), '{}'::jsonb);
                END IF;
                RETURN value;
            END $$""")


def uninstall(connection):
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("DROP FUNCTION IF EXISTS mdhaps_translation_fields(jsonb)")
