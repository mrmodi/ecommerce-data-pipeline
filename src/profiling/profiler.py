import json

from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from src.config.settings import REPORTS_DIR


ALLOWED_TABLES = (
    "customers",
    "products",
    "orders",
    "order_items",
    "payments"
)


def get_source_query(table_name):

    if table_name not in ALLOWED_TABLES:
        raise ValueError("Invalid staging table.")

    return sql.SQL("""
        FROM staging.{table} AS s
        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id
        WHERE b.run_id = %s
          AND b.source_name = %s
    """).format(
        table=sql.Identifier(table_name)
    )


def get_table_structure(conn, table_name):

    query = """
        SELECT
            ordinal_position,
            column_name,
            data_type,
            is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'staging'
          AND table_name = %s
        ORDER BY ordinal_position;
    """

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, (table_name,))
        return [dict(row) for row in cur.fetchall()]


def get_record_count(conn, table_name, run_id):

    query = (
        sql.SQL("SELECT COUNT(*) ")
        + get_source_query(table_name)
    )

    with conn.cursor() as cur:
        cur.execute(query, (run_id, table_name))
        return cur.fetchone()[0]


def calculate_issue_percentage(issue_count, total_records):

    if total_records == 0:
        return 0.0

    return round(
        issue_count / total_records * 100,
        4
    )


def profile_missing_values(
    conn,
    table_name,
    run_id,
    columns
):

    if not columns:
        return {}

    expressions = []

    for column in columns:

        identifier = sql.Identifier("s", column)

        expressions.extend([
            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {col} IS NULL
                ) AS {alias}
            """).format(
                col=identifier,
                alias=sql.Identifier(f"{column}_null")
            ),

            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {col}::text = ''
                ) AS {alias}
            """).format(
                col=identifier,
                alias=sql.Identifier(f"{column}_empty")
            ),

            sql.SQL("""
                COUNT(*) FILTER (
                    WHERE {col}::text <> ''
                      AND {col}::text ~ '^[[:space:]]+$'
                ) AS {alias}
            """).format(
                col=identifier,
                alias=sql.Identifier(f"{column}_whitespace")
            )
        ])

    query = (
        sql.SQL("SELECT COUNT(*) AS total_records, ")
        + sql.SQL(", ").join(expressions)
        + get_source_query(table_name)
    )

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, (run_id, table_name))
        result = cur.fetchone()

    total_records = result["total_records"]

    report = {}

    for column in columns:

        null_count = result[f"{column}_null"]
        empty_count = result[f"{column}_empty"]
        whitespace_count = result[f"{column}_whitespace"]

        missing_count = (
            null_count
            + empty_count
            + whitespace_count
        )

        report[column] = {
            "null_count": null_count,
            "empty_count": empty_count,
            "whitespace_count": whitespace_count,
            "total_missing": missing_count,
            "missing_percentage": calculate_issue_percentage(
                missing_count,
                total_records
            )
        }

    return report


def profile_duplicates(
    conn,
    table_name,
    run_id,
    column
):

    query = (
        sql.SQL("""
            WITH duplicate_groups AS (
                SELECT
                    {col},
                    COUNT(*) AS occurrences
        """).format(
            col=sql.Identifier("s", column)
        )

        + get_source_query(table_name)

        + sql.SQL("""
                AND {col} IS NOT NULL
                AND {col}::text !~ '^[[:space:]]*$'
                GROUP BY {col}
                HAVING COUNT(*) > 1
            )
            SELECT
                COUNT(*) AS duplicate_groups,
                COALESCE(SUM(occurrences), 0)
                    AS affected_records,
                COALESCE(SUM(occurrences - 1), 0)
                    AS extra_duplicates
            FROM duplicate_groups;
        """).format(
            col=sql.Identifier("s", column)
        )
    )

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, (run_id, table_name))
        result = cur.fetchone()

    return {
        "column": column,
        "duplicate_groups": int(result["duplicate_groups"]),
        "affected_records": int(result["affected_records"]),
        "extra_duplicates": int(result["extra_duplicates"])
    }


def profile_column_distribution(
    conn,
    table_name,
    run_id,
    column,
    limit=30
):

    query = (
        sql.SQL("""
            SELECT
                {col} AS value,
                COUNT(*) AS record_count
        """).format(
            col=sql.Identifier("s", column)
        )

        + get_source_query(table_name)

        + sql.SQL("""
            GROUP BY {col}
            ORDER BY record_count DESC, value
            LIMIT %s;
        """).format(
            col=sql.Identifier("s", column)
        )
    )

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            query,
            (run_id, table_name, limit)
        )

        return [dict(row) for row in cur.fetchall()]


def profile_rule(
    conn,
    table_name,
    run_id,
    rule_name,
    condition
):

    if not isinstance(condition, sql.Composable):
        raise ValueError(
            "Condition must be a trusted SQL expression."
        )

    query = (
        sql.SQL("""
            SELECT
                COUNT(*) AS total_records,
                COUNT(*) FILTER (
                    WHERE {condition}
                ) AS affected_records
        """).format(condition=condition)

        + get_source_query(table_name)
    )

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, (run_id, table_name))
        result = cur.fetchone()

    return {
        "rule_name": rule_name,
        "total_records": result["total_records"],
        "affected_records": result["affected_records"],
        "issue_percentage": calculate_issue_percentage(
            result["affected_records"],
            result["total_records"]
        )
    }


def profile_normalized_duplicates(
    conn,
    table_name,
    run_id,
    column,
    normalization
):

    if not isinstance(normalization, sql.Composable):
        raise ValueError(
            "Normalization must be a trusted SQL expression."
        )
    

    query = (
        sql.SQL("""
            WITH normalized_records AS (
                SELECT
                    {normalization} AS normalized_value
        """).format(
            normalization=normalization
        )

        + get_source_query(table_name)

        + sql.SQL("""
            ),

            duplicate_groups AS (
                SELECT
                    normalized_value,
                    COUNT(*) AS occurrences
                FROM normalized_records
                WHERE normalized_value IS NOT NULL
                  AND normalized_value::text
                      !~ '^[[:space:]]*$'
                GROUP BY normalized_value
                HAVING COUNT(*) > 1
            )

            SELECT
                COUNT(*) AS duplicate_groups,
                COALESCE(
                    SUM(occurrences), 0
                ) AS affected_records,
                COALESCE(
                    SUM(occurrences - 1), 0
                ) AS extra_duplicates
            FROM duplicate_groups;
        """)
    )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, (run_id, table_name))
        result = cur.fetchone()

    return {
        "column": column,
        "duplicate_groups": int(
            result["duplicate_groups"]
        ),
        "affected_records": int(
            result["affected_records"]
        ),
        "extra_duplicates": int(
            result["extra_duplicates"]
        )
    }


def profile_column_combinations(
    conn,
    table_name,
    run_id,
    columns
):

    if not columns:
        return []

    identifiers = [
        sql.Identifier("s", column)
        for column in columns
    ]

    column_list = sql.SQL(", ").join(identifiers)

    query = (
        sql.SQL("""
            SELECT
                {columns},
                COUNT(*) AS record_count
        """).format(
            columns=column_list
        )

        + get_source_query(table_name)

        + sql.SQL("""
            GROUP BY {columns}
            ORDER BY {columns};
        """).format(
            columns=column_list
        )
    )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, (run_id, table_name))

        return [dict(row) for row in cur.fetchall()]



def profile_category_conflicts(
    conn,
    table_name,
    run_id,
    group_column,
    related_column
):

    query = (
        sql.SQL("""
            SELECT
                {group_column} AS group_value,
                COUNT(DISTINCT {related_column})
                    AS distinct_values,
                COUNT(*) AS total_records
        """).format(
            group_column=sql.Identifier(
                "s", group_column
            ),
            related_column=sql.Identifier(
                "s", related_column
            )
        )

        + get_source_query(table_name)

        + sql.SQL("""
            GROUP BY {group_column}
            HAVING COUNT(DISTINCT {related_column}) > 1
            ORDER BY {group_column};
        """).format(
            group_column=sql.Identifier(
                "s", group_column
            ),
            related_column=sql.Identifier(
                "s", related_column
            )
        )
    )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, (run_id, table_name))

        return [dict(row) for row in cur.fetchall()]



def profile_consolidated_issues(
    conn,
    table_name,
    run_id,
    rules,
    required_columns,
    normalizations
):

    issue_conditions = []

    # Advanced profiling conditions

    for condition in rules.values():

        if not isinstance(condition, sql.Composable):
            raise ValueError(
                "Rule must be a trusted SQL expression."
            )

        issue_conditions.append(
            sql.SQL("({})").format(condition)
        )

    # Missing-value conditions

    for column in required_columns:

        identifier = sql.Identifier("s", column)

        issue_conditions.append(
            sql.SQL("""
                (
                    {column} IS NULL
                    OR {column}::text ~ '^[[:space:]]*$'
                )
            """).format(column=identifier)
        )

    # Combine all row-level conditions

    if issue_conditions:

        row_issue_expression = sql.SQL(" OR ").join(
            issue_conditions
        )

    else:

        row_issue_expression = sql.SQL("FALSE")

    # Generate normalized columns

    normalized_expressions = []
    duplicate_conditions = []

    for index, normalization in enumerate(
        normalizations.values()
    ):

        if not isinstance(normalization, sql.Composable):
            raise ValueError(
                "Normalization must be a trusted SQL expression."
            )

        alias = sql.Identifier(
            f"normalized_{index}"
        )

        normalized_expressions.append(
            sql.SQL("{expression} AS {alias}").format(
                expression=normalization,
                alias=alias
            )
        )

        duplicate_conditions.append(
            sql.SQL("""
                (
                    {alias} IS NOT NULL
                    AND {alias}::text !~ '^[[:space:]]*$'
                    AND COUNT(*) OVER (
                        PARTITION BY {alias}
                    ) > 1
                )
            """).format(alias=alias)
        )

    normalized_select = sql.SQL("")

    if normalized_expressions:

        normalized_select = (
            sql.SQL(", ")
            + sql.SQL(", ").join(
                normalized_expressions
            )
        )

    duplicate_expression = sql.SQL("FALSE")

    if duplicate_conditions:

        duplicate_expression = sql.SQL(" OR ").join(
            duplicate_conditions
        )

    # Build consolidated query

    query = (
        sql.SQL("""
            WITH profiled_records AS (
                SELECT
                    s.staging_id,
                    ({row_issues}) AS has_row_issue
                    {normalized_columns}
        """).format(
            row_issues=row_issue_expression,
            normalized_columns=normalized_select
        )

        + get_source_query(table_name)

        + sql.SQL("""
            ),

            evaluated_records AS (
                SELECT
                    staging_id,
                    has_row_issue,
                    ({duplicate_issues}) AS has_duplicate
                FROM profiled_records
            )

            SELECT
                COUNT(*) AS total_records,

                COUNT(*) FILTER (
                    WHERE has_row_issue
                ) AS row_issue_records,

                COUNT(*) FILTER (
                    WHERE has_duplicate
                ) AS duplicate_affected_records,

                COUNT(*) FILTER (
                    WHERE has_row_issue
                      AND has_duplicate
                ) AS overlapping_records,

                COUNT(*) FILTER (
                    WHERE has_row_issue
                       OR has_duplicate
                ) AS unique_affected_records

            FROM evaluated_records;
        """).format(
            duplicate_issues=duplicate_expression
        )
    )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(query, (run_id, table_name))
        result = dict(cur.fetchone())

    total_records = result["total_records"]

    affected_records = result[
        "unique_affected_records"
    ]

    result["unaffected_records"] = (
        total_records - affected_records
    )

    result["affected_percentage"] = (
        calculate_issue_percentage(
            affected_records,
            total_records
        )
    )

    result["unaffected_percentage"] = (
        calculate_issue_percentage(
            result["unaffected_records"],
            total_records
        )
    )

    return result

def save_profiling_report(
    table_name,
    run_id,
    report
):

    if table_name not in ALLOWED_TABLES:
        raise ValueError("Invalid staging table.")

    report_directory = REPORTS_DIR / "profiling"

    report_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = (
        report_directory
        / f"{table_name}_run_{run_id}_profile.json"
    )

    with file_path.open("w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    return file_path


def profile_multiple_rules(conn, table_name, run_id, rules):

    if not rules:
        return {}

    expressions = []
    conditions = []

    for rule_name, condition in rules.items():

        if not isinstance(condition, sql.Composable):
            raise ValueError("Condition must be a trusted SQL expression.")

        expressions.append(
            sql.SQL(
                "COUNT(*) FILTER (WHERE {condition}) AS {alias}"
            ).format(
                condition=condition,
                alias=sql.Identifier(rule_name)
            )
        )

        conditions.append(
            sql.SQL("({})").format(condition)
        )

    expressions.append(
        sql.SQL(
            "COUNT(*) FILTER (WHERE {conditions}) "
            "AS unique_affected_records"
        ).format(
            conditions=sql.SQL(" OR ").join(conditions)
        )
    )

    query = (
        sql.SQL("SELECT COUNT(*) AS total_records, ")
        + sql.SQL(", ").join(expressions)
        + get_source_query(table_name)
    )

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, (run_id, table_name))
        result = cur.fetchone()

    total_records = result["total_records"]

    report = {
        "total_records": total_records,
        "rules": {}
    }

    for rule_name in rules:

        affected_records = result[rule_name]

        report["rules"][rule_name] = {
            "affected_records": affected_records,
            "issue_percentage": calculate_issue_percentage(
                affected_records,
                total_records
            )
        }

    unique_affected = result["unique_affected_records"]

    report["total_issue_occurrences"] = sum(
        result[rule_name] for rule_name in rules
    )

    report["unique_affected_records"] = unique_affected

    report["unique_affected_percentage"] = (
        calculate_issue_percentage(
            unique_affected,
            total_records
        )
    )

    return report
