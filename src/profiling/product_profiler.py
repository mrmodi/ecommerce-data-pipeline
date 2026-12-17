
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from src.profiling.profiler import (
    get_source_query,
    get_table_structure,
    get_record_count,
    profile_multiple_rules,
    profile_normalized_duplicates,
    profile_consolidated_issues,
    save_profiling_report
)


PRODUCT_TYPES = {
    "product_id": "number",
    "sku": "string",
    "product_name": "string",
    "description": "string",
    "category": "string",
    "subcategory": "string",
    "brand": "string",
    "cost_price": "number",
    "selling_price": "number",
    "currency": "string",
    "stock_quantity": "number",
    "reorder_level": "number",
    "tax_rate": "number",
    "weight_kg": "number",
    "rating": "number",
    "is_active": "boolean",
    "created_at": "string",
    "updated_at": "string"
}


OPTIONAL_FIELDS = (
    "description",
    "subcategory",
    "brand",
    "weight_kg",
    "rating"
)


CATEGORY_FIELDS = (
    "category",
    "subcategory",
    "brand",
    "currency",
    "is_active"
)


NUMERIC_LIMITS = {
    "product_id": ("bigint", "> 0"),
    "cost_price": ("numeric(12,2)", ">= 0"),
    "selling_price": ("numeric(12,2)", "> 0"),
    "stock_quantity": ("integer", ">= 0"),
    "reorder_level": ("integer", ">= 0"),
    "tax_rate": ("numeric(5,2)", "BETWEEN 0 AND 100"),
    "weight_kg": ("numeric(10,3)", "> 0"),
    "rating": ("numeric(3,2)", "BETWEEN 0 AND 5")
}


TEXT_LIMITS = {
    "sku": 50,
    "product_name": 200,
    "category": 100,
    "subcategory": 100,
    "brand": 100,
    "currency": 3
}


PRODUCT_NORMALIZATIONS = {
    "product_id": sql.SQL("""
        CASE
            WHEN pg_input_is_valid(
                s.raw_payload ->> 'product_id',
                'bigint'
            )
            THEN (s.raw_payload ->> 'product_id')::bigint
        END
    """),

    "sku": sql.SQL("""
        UPPER(TRIM(s.raw_payload ->> 'sku'))
    """)
}


def fetch_rows(conn, query, parameters):

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, parameters)

        return [dict(row) for row in cur.fetchall()]


def profile_json_structure(conn, run_id):

    query = (
        sql.SQL("""
            SELECT
                jsonb_typeof(s.raw_payload) AS payload_type,
                COUNT(*) AS record_count
        """)

        + get_source_query("products")

        + sql.SQL("""
            GROUP BY jsonb_typeof(s.raw_payload)
            ORDER BY record_count DESC
        """)
    )

    payload_types = fetch_rows(
        conn, query, (run_id, "products")
    )

    query = """
        SELECT
            j.key AS field_name,
            jsonb_typeof(j.value) AS json_type,
            COUNT(*) AS record_count
        FROM staging.products AS s
        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id
        CROSS JOIN LATERAL jsonb_each(
            CASE
                WHEN jsonb_typeof(s.raw_payload) = 'object'
                THEN s.raw_payload
                ELSE '{}'::jsonb
            END
        ) AS j
        WHERE b.run_id = %s
          AND b.source_name = %s
        GROUP BY j.key, jsonb_typeof(j.value)
        ORDER BY j.key, record_count DESC
    """

    field_types = fetch_rows(
        conn, query, (run_id, "products")
    )

    return {
        "payload_types": payload_types,
        "field_types": field_types
    }


def profile_product_missing_values(conn, run_id):

    query = """
        WITH fields AS (
            SELECT UNNEST(%s::text[]) AS field_name
        )
        SELECT
            f.field_name,
            COUNT(*) AS total_objects,

            COUNT(*) FILTER (
                WHERE NOT (
                    s.raw_payload ? f.field_name
                )
            ) AS missing_keys,

            COUNT(*) FILTER (
                WHERE jsonb_typeof(
                    s.raw_payload -> f.field_name
                ) = 'null'
            ) AS json_nulls,

            COUNT(*) FILTER (
                WHERE s.raw_payload ->> f.field_name = ''
            ) AS empty_strings,

            COUNT(*) FILTER (
                WHERE s.raw_payload ->> f.field_name
                    ~ '^[[:space:]]+$'
            ) AS whitespace_only

        FROM staging.products AS s
        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id
        CROSS JOIN fields AS f
        WHERE b.run_id = %s
          AND b.source_name = %s
          AND jsonb_typeof(s.raw_payload) = 'object'
        GROUP BY f.field_name
        ORDER BY f.field_name
    """

    return fetch_rows(
        conn,
        query,
        (list(PRODUCT_TYPES), run_id, "products")
    )


def get_product_profiling_rules():

    rules = {
        "invalid_payload_type": sql.SQL("""
            jsonb_typeof(s.raw_payload)
                IS DISTINCT FROM 'object'
        """)
    }

    for field, expected_type in PRODUCT_TYPES.items():

        key = sql.Literal(field)

        if field not in OPTIONAL_FIELDS:

            rules[f"missing_{field}"] = sql.SQL("""
                (
                    s.raw_payload ->> {key} IS NULL
                    OR s.raw_payload ->> {key}
                        ~ '^[[:space:]]*$'
                )
            """).format(key=key)

        rules[f"invalid_type_{field}"] = sql.SQL("""
            jsonb_typeof(s.raw_payload -> {key})
                NOT IN ('null', {expected_type})
        """).format(
            key=key,
            expected_type=sql.Literal(expected_type)
        )

        if expected_type == "string":

            rules[f"whitespace_{field}"] = sql.SQL("""
                s.raw_payload ->> {key}
                    ~ '^[[:space:]]|[[:space:]]$'
            """).format(key=key)

    for field, limit in TEXT_LIMITS.items():

        rules[f"invalid_length_{field}"] = sql.SQL("""
            LENGTH(s.raw_payload ->> {key}) > {limit}
        """).format(
            key=sql.Literal(field),
            limit=sql.Literal(limit)
        )

    for field, specification in NUMERIC_LIMITS.items():

        data_type, condition = specification

        rules[f"invalid_numeric_{field}"] = sql.SQL("""
            CASE
                WHEN s.raw_payload ->> {key} IS NULL
                    THEN FALSE

                WHEN NOT pg_input_is_valid(
                    s.raw_payload ->> {key},
                    {type_literal}
                )
                    THEN TRUE

                ELSE NOT (
                    (s.raw_payload ->> {key})::{data_type}
                    {condition}
                )
            END
        """).format(
            key=sql.Literal(field),
            type_literal=sql.Literal(data_type),
            data_type=sql.SQL(data_type),
            condition=sql.SQL(condition)
        )

    rules["invalid_currency"] = sql.SQL("""
        UPPER(TRIM(s.raw_payload ->> 'currency'))
            <> 'INR'
    """)

    for field in ("created_at", "updated_at"):

        rules[f"invalid_timestamp_{field}"] = sql.SQL("""
            (
                s.raw_payload ->> {key}
                    !~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}} [0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}([.][0-9]+)?$'

                OR NOT pg_input_is_valid(
                    s.raw_payload ->> {key},
                    'timestamp without time zone'
                )
            )
        """).format(key=sql.Literal(field))

    rules["updated_before_created"] = sql.SQL("""
        CASE
            WHEN pg_input_is_valid(
                s.raw_payload ->> 'created_at',
                'timestamp'
            )
            AND pg_input_is_valid(
                s.raw_payload ->> 'updated_at',
                'timestamp'
            )
            THEN
                (s.raw_payload ->> 'updated_at')::timestamp
                <
                (s.raw_payload ->> 'created_at')::timestamp
            ELSE FALSE
        END
    """)

    rules["selling_price_below_cost"] = sql.SQL("""
        CASE
            WHEN pg_input_is_valid(
                s.raw_payload ->> 'selling_price',
                'numeric'
            )
            AND pg_input_is_valid(
                s.raw_payload ->> 'cost_price',
                'numeric'
            )
            THEN
                (s.raw_payload ->> 'selling_price')::numeric
                <
                (s.raw_payload ->> 'cost_price')::numeric
            ELSE FALSE
        END
    """)

    return rules


def profile_product_categories(conn, run_id):

    report = {}

    for field in CATEGORY_FIELDS:

        query = (
            sql.SQL("""
                SELECT
                    s.raw_payload ->> {key} AS value,
                    COUNT(*) AS record_count
            """).format(key=sql.Literal(field))

            + get_source_query("products")

            + sql.SQL("""
                GROUP BY value
                ORDER BY record_count DESC, value
                LIMIT 100
            """)
        )

        report[field] = fetch_rows(
            conn,
            query,
            (run_id, "products")
        )

    return report


def profile_product_numeric_ranges(conn, run_id):

    report = {}

    for field in NUMERIC_LIMITS:

        query = (
            sql.SQL("""
                WITH numeric_values AS (
                    SELECT
                        CASE
                            WHEN jsonb_typeof(
                                s.raw_payload -> {key}
                            ) = 'number'
                            THEN
                                (s.raw_payload ->> {key})::numeric
                        END AS value
            """).format(key=sql.Literal(field))

            + get_source_query("products")

            + sql.SQL("""
                )
                SELECT
                    COUNT(value) AS numeric_records,
                    MIN(value) AS minimum,
                    MAX(value) AS maximum,
                    ROUND(AVG(value), 4) AS average
                FROM numeric_values
            """)
        )

        report[field] = fetch_rows(
            conn,
            query,
            (run_id, "products")
        )[0]

    return report


def profile_products(conn, run_id):

    table_name = "products"

    rules = get_product_profiling_rules()

    report = {
        "table_name": table_name,
        "run_id": run_id,
        "table_structure": get_table_structure(
            conn, table_name
        ),
        "total_records": get_record_count(
            conn, table_name, run_id
        )
    }

    report["json_structure"] = profile_json_structure(
        conn, run_id
    )

    report["missing_values"] = (
        profile_product_missing_values(conn, run_id)
    )

    report["duplicates"] = {}

    for field in PRODUCT_NORMALIZATIONS:

        expression = sql.SQL(
            "s.raw_payload ->> {}"
        ).format(sql.Literal(field))

        report["duplicates"][field] = (
            profile_normalized_duplicates(
                conn,
                table_name,
                run_id,
                field,
                expression
            )
        )

    report["normalized_duplicates"] = {}

    for field, expression in PRODUCT_NORMALIZATIONS.items():

        report["normalized_duplicates"][field] = (
            profile_normalized_duplicates(
                conn,
                table_name,
                run_id,
                field,
                expression
            )
        )

    report["category_distributions"] = (
        profile_product_categories(conn, run_id)
    )

    report["numeric_ranges"] = (
        profile_product_numeric_ranges(conn, run_id)
    )

    report["advanced_profiling"] = profile_multiple_rules(
        conn,
        table_name,
        run_id,
        rules
    )

    report["consolidated_profiling"] = (
        profile_consolidated_issues(
            conn,
            table_name,
            run_id,
            rules,
            (),
            PRODUCT_NORMALIZATIONS
        )
    )

    return report


def generate_product_profile(conn, run_id):

    report = profile_products(conn, run_id)

    return save_profiling_report(
        "products",
        run_id,
        report
    )


if __name__ == "__main__":

    import time

    from src.database.transaction import (
        database_transaction
    )

    start = time.perf_counter()

    with database_transaction() as conn:

        file_path = generate_product_profile(conn, 5)

    elapsed = time.perf_counter() - start

    print("Product profiling completed.")
    print("Report:", file_path)
    print(f"Execution time: {elapsed:.2f} seconds")
    print(f"Throughput: {100000 / elapsed:,.2f} records/second")
