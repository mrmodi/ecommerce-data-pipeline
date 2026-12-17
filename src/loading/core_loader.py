from psycopg2 import sql


EXPECTED_COUNTS = {
    "customers": 496419,
    "products": 98752,
    "orders": 1966457,
    "order_items": 4806314,
    "payments": 2329619,
}


LOAD_ORDER = [
    "customers",
    "products",
    "orders",
    "order_items",
    "payments",
]


def get_core_count(cursor, table_name):
    cursor.execute(
        sql.SQL(
            "SELECT COUNT(*) FROM core.{}"
        ).format(
            sql.Identifier(table_name)
        )
    )

    return cursor.fetchone()[0]


def get_insertable_columns(cursor, table_name):
    cursor.execute(
        """
        SELECT column_name

        FROM information_schema.columns

        WHERE table_schema = 'core'
            AND table_name = %s
            AND is_generated = 'NEVER'
            AND is_identity = 'NO'

        ORDER BY ordinal_position
        """,
        (table_name,),
    )

    columns = [
        row[0]
        for row in cursor.fetchall()
    ]

    if not columns:
        raise ValueError(
            f"No insertable columns: {table_name}"
        )

    return columns


def load_core_table(
    cursor,
    run_id,
    table_name,
    transaction_type=None,
):
    if table_name not in LOAD_ORDER:
        raise ValueError(
            f"Unsupported table: {table_name}"
        )

    columns = get_insertable_columns(
        cursor,
        table_name,
    )

    target_columns = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in columns
    )

    source_columns = sql.SQL(", ").join(
        sql.Identifier("record", column)
        for column in columns
    )

    conditions = sql.SQL(
        """
        e.run_id = %s
        AND e.source_name = %s
        """
    )

    parameters = [
        run_id,
        table_name,
    ]

    if transaction_type is not None:
        conditions += sql.SQL(
            """
            AND e.cleaned_payload
                ->> 'transaction_type' = %s
            """
        )

        parameters.append(transaction_type)

    query = sql.SQL(
        """
        INSERT INTO core.{table} (
            {target_columns}
        )

        SELECT
            {source_columns}

        FROM staging.eligible_records e

        CROSS JOIN LATERAL
            jsonb_populate_record(
                NULL::core.{table},
                e.cleaned_payload
            ) AS record

        WHERE {conditions}
        """
    ).format(
        table=sql.Identifier(table_name),
        target_columns=target_columns,
        source_columns=source_columns,
        conditions=conditions,
    )

    cursor.execute(
        query,
        parameters,
    )

    return cursor.rowcount


def load_payments(cursor, run_id):
    print(
        "  Loading original payments...",
        flush=True,
    )

    payment_count = load_core_table(
        cursor,
        run_id,
        "payments",
        transaction_type="Payment",
    )

    print(
        f"  Original payments: "
        f"{payment_count:,}",
        flush=True,
    )

    print(
        "  Loading refunds...",
        flush=True,
    )

    refund_count = load_core_table(
        cursor,
        run_id,
        "payments",
        transaction_type="Refund",
    )

    print(
        f"  Refunds: {refund_count:,}",
        flush=True,
    )

    return {
        "payments": payment_count,
        "refunds": refund_count,
        "total": payment_count + refund_count,
    }