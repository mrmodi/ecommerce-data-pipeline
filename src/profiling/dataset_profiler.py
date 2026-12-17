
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


def field_expression(field, payload=None):

    if payload is None:
        return sql.Identifier("s", field)

    return sql.SQL("{} ->> {}").format(
        sql.Identifier("s", payload),
        sql.Literal(field)
    )


def safe_cast(field, data_type, payload=None):

    expression = field_expression(field, payload)

    return sql.SQL("""
        CASE
            WHEN pg_input_is_valid(
                {value}, {type_name}
            )
            THEN ({value})::{data_type}
            ELSE NULL
        END
    """).format(
        value=expression,
        type_name=sql.Literal(data_type),
        data_type=sql.SQL(data_type)
    )


def fetch_rows(conn, query, parameters):

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, parameters)

        return [dict(row) for row in cur.fetchall()]


def build_rules(
    fields,
    optional_fields,
    numeric_limits,
    timestamp_fields,
    text_limits,
    allowed_values,
    payload=None
):

    rules = {}

    for field in fields:

        expression = field_expression(field, payload)

        if field not in optional_fields:

            rules[f"missing_{field}"] = sql.SQL("""
                (
                    {value} IS NULL
                    OR {value} ~ '^[[:space:]]*$'
                )
            """).format(value=expression)

        rules[f"whitespace_{field}"] = sql.SQL("""
            {value} ~ '^[[:space:]]|[[:space:]]$'
        """).format(value=expression)

    for field, specification in numeric_limits.items():

        data_type, condition = specification

        expression = field_expression(field, payload)

        rules[f"invalid_numeric_{field}"] = sql.SQL("""
            CASE
                WHEN {value} IS NULL
                  OR {value} ~ '^[[:space:]]*$'
                    THEN FALSE

                WHEN NOT pg_input_is_valid(
                    {value}, {type_name}
                )
                    THEN TRUE

                WHEN LOWER(TRIM({value})) IN (
                    'nan', 'infinity', '-infinity',
                    'inf', '-inf', '+inf', '+infinity'
                )
                    THEN TRUE

                ELSE NOT (
                    ({value})::{data_type}
                    {condition}
                )
            END
        """).format(
            value=expression,
            type_name=sql.Literal(data_type),
            data_type=sql.SQL(data_type),
            condition=sql.SQL(condition)
        )

    for field in timestamp_fields:

        expression = field_expression(field, payload)

        rules[f"invalid_timestamp_{field}"] = sql.SQL("""
            CASE
                WHEN {value} IS NULL
                  OR {value} ~ '^[[:space:]]*$'
                    THEN FALSE

                ELSE (
                    {value} !~
                    '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}[ T][0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}([.][0-9]+)?$'

                    OR NOT pg_input_is_valid(
                        {value}, 'timestamp'
                    )
                )
            END
        """).format(value=expression)

    for field, limit in text_limits.items():

        rules[f"invalid_length_{field}"] = sql.SQL("""
            LENGTH({value}) > {limit}
        """).format(
            value=field_expression(field, payload),
            limit=sql.Literal(limit)
        )

    for field, values in allowed_values.items():

        allowed = sql.SQL(", ").join(
            sql.Literal(value.lower())
            for value in values
        )

        rules[f"invalid_category_{field}"] = sql.SQL("""
            LOWER(TRIM({value})) NOT IN ({allowed})
        """).format(
            value=field_expression(field, payload),
            allowed=allowed
        )

    return rules


def profile_fields(
    conn,
    table_name,
    run_id,
    fields,
    payload=None
):

    expressions = []

    for field in fields:

        value = field_expression(field, payload)

        expressions.extend([
            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {value} IS NULL
                ) AS {alias}
            """).format(
                value=value,
                alias=sql.Identifier(f"{field}_null")
            ),

            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {value} = ''
                ) AS {alias}
            """).format(
                value=value,
                alias=sql.Identifier(f"{field}_empty")
            ),

            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {value} ~ '^[[:space:]]+$'
                ) AS {alias}
            """).format(
                value=value,
                alias=sql.Identifier(f"{field}_whitespace")
            )
        ])

    query = (
        sql.SQL("SELECT COUNT(*) AS total_records, ")
        + sql.SQL(", ").join(expressions)
        + get_source_query(table_name)
    )

    result = fetch_rows(
        conn, query, (run_id, table_name)
    )[0]

    report = {}

    total = result["total_records"]

    for field in fields:

        nulls = result[f"{field}_null"]
        empty = result[f"{field}_empty"]
        whitespace = result[f"{field}_whitespace"]

        missing = nulls + empty + whitespace

        report[field] = {
            "null_count": nulls,
            "empty_count": empty,
            "whitespace_count": whitespace,
            "total_missing": missing,
            "missing_percentage": (
                round(missing / total * 100, 4)
                if total else 0
            )
        }

    return report


def profile_categories(
    conn,
    table_name,
    run_id,
    fields,
    payload=None
):

    report = {}

    for field in fields:

        query = (
            sql.SQL("""
                SELECT
                    {value} AS value,
                    COUNT(*) AS record_count
            """).format(
                value=field_expression(field, payload)
            )

            + get_source_query(table_name)

            + sql.SQL("""
                GROUP BY value
                ORDER BY record_count DESC, value
                LIMIT 100
            """)
        )

        report[field] = fetch_rows(
            conn, query, (run_id, table_name)
        )

    return report


def profile_numeric_ranges(
    conn,
    table_name,
    run_id,
    numeric_limits,
    payload=None
):

    expressions = []

    for field, specification in numeric_limits.items():

        data_type = specification[0]

        value = safe_cast(field, data_type, payload)

        expressions.extend([
            sql.SQL("COUNT({value}) AS {alias}").format(
                value=value,
                alias=sql.Identifier(f"{field}_count")
            ),

            sql.SQL("MIN({value}) AS {alias}").format(
                value=value,
                alias=sql.Identifier(f"{field}_min")
            ),

            sql.SQL("MAX({value}) AS {alias}").format(
                value=value,
                alias=sql.Identifier(f"{field}_max")
            ),

            sql.SQL("""
                ROUND(AVG({value})::numeric, 4) AS {alias}
            """).format(
                value=value,
                alias=sql.Identifier(f"{field}_avg")
            )
        ])

    query = (
        sql.SQL("SELECT ")
        + sql.SQL(", ").join(expressions)
        + get_source_query(table_name)
    )

    result = fetch_rows(
        conn, query, (run_id, table_name)
    )[0]

    return {
        field: {
            "numeric_records": result[f"{field}_count"],
            "minimum": result[f"{field}_min"],
            "maximum": result[f"{field}_max"],
            "average": result[f"{field}_avg"]
        }
        for field in numeric_limits
    }


def profile_dataset(
    conn,
    table_name,
    run_id,
    fields,
    rules,
    normalizations,
    category_fields,
    numeric_limits,
    payload=None
):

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

    report["missing_values"] = profile_fields(
        conn, table_name, run_id, fields, payload
    )

    report["duplicates"] = {}

    for field in normalizations:

        report["duplicates"][field] = (
            profile_normalized_duplicates(
                conn,
                table_name,
                run_id,
                field,
                field_expression(field, payload)
            )
        )

    report["normalized_duplicates"] = {}

    for field, expression in normalizations.items():

        report["normalized_duplicates"][field] = (
            profile_normalized_duplicates(
                conn,
                table_name,
                run_id,
                field,
                expression
            )
        )

    report["category_distributions"] = profile_categories(
        conn,
        table_name,
        run_id,
        category_fields,
        payload
    )

    report["numeric_ranges"] = profile_numeric_ranges(
        conn,
        table_name,
        run_id,
        numeric_limits,
        payload
    )

    report["advanced_profiling"] = profile_multiple_rules(
        conn, table_name, run_id, rules
    )

    report["consolidated_profiling"] = (
        profile_consolidated_issues(
            conn,
            table_name,
            run_id,
            rules,
            (),
            normalizations
        )
    )

    return report
