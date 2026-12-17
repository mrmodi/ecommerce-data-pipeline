
from psycopg2 import sql

from src.profiling.dataset_profiler import (
    build_rules,
    safe_cast,
    fetch_rows,
    profile_dataset
)

from src.profiling.profiler import save_profiling_report


PAYLOAD = "parsed_payload"


PAYMENT_FIELDS = (
    "payment_id",
    "order_id",
    "transaction_id",
    "payment_amount",
    "currency",
    "payment_method",
    "payment_status",
    "transaction_type",
    "payment_gateway",
    "payment_date",
    "failure_reason",
    "original_payment_id",
    "created_at",
    "updated_at"
)


OPTIONAL_FIELDS = (
    "failure_reason",
    "original_payment_id"
)


NUMERIC_LIMITS = {
    "payment_id": ("bigint", "> 0"),
    "order_id": ("bigint", "> 0"),
    "payment_amount": ("numeric(12,2)", "> 0"),
    "original_payment_id": ("bigint", "> 0")
}


TIMESTAMP_FIELDS = (
    "payment_date",
    "created_at",
    "updated_at"
)


TEXT_LIMITS = {
    "transaction_id": 100,
    "currency": 3,
    "payment_method": 30,
    "payment_status": 20,
    "transaction_type": 20,
    "payment_gateway": 30,
    "failure_reason": 200
}


ALLOWED_VALUES = {
    "currency": ("INR",),

    "payment_method": (
        "UPI",
        "Credit Card",
        "Debit Card",
        "Net Banking",
        "Wallet",
        "COD"
    ),

    "payment_status": (
        "Success",
        "Failed",
        "Pending",
        "Cancelled"
    ),

    "transaction_type": (
        "Payment",
        "Refund"
    ),

    "payment_gateway": (
        "Razorpay",
        "PayU",
        "Cashfree",
        "Stripe",
        "Internal"
    )
}


CATEGORY_FIELDS = (
    "payment_method",
    "payment_status",
    "transaction_type",
    "payment_gateway",
    "currency"
)


NORMALIZATIONS = {
    "payment_id": safe_cast(
        "payment_id", "bigint", PAYLOAD
    ),

    "transaction_id": sql.SQL("""
        UPPER(TRIM(
            s.parsed_payload ->> 'transaction_id'
        ))
    """)
}


def get_payment_rules():

    rules = build_rules(
        PAYMENT_FIELDS,
        OPTIONAL_FIELDS,
        NUMERIC_LIMITS,
        TIMESTAMP_FIELDS,
        TEXT_LIMITS,
        ALLOWED_VALUES,
        PAYLOAD
    )

    rules["failed_without_reason"] = sql.SQL("""
        LOWER(TRIM(
            s.parsed_payload ->> 'payment_status'
        )) = 'failed'

        AND (
            s.parsed_payload ->> 'failure_reason' IS NULL

            OR s.parsed_payload ->> 'failure_reason'
                ~ '^[[:space:]]*$'
        )
    """)

    rules["non_failed_with_reason"] = sql.SQL("""
        LOWER(TRIM(
            s.parsed_payload ->> 'payment_status'
        )) <> 'failed'

        AND s.parsed_payload ->> 'failure_reason'
            IS NOT NULL

        AND s.parsed_payload ->> 'failure_reason'
            !~ '^[[:space:]]*$'
    """)

    rules["payment_with_original_reference"] = sql.SQL("""
        LOWER(TRIM(
            s.parsed_payload ->> 'transaction_type'
        )) = 'payment'

        AND s.parsed_payload ->> 'original_payment_id'
            IS NOT NULL

        AND s.parsed_payload ->> 'original_payment_id'
            !~ '^[[:space:]]*$'
    """)

    rules["refund_without_original_reference"] = sql.SQL("""
        LOWER(TRIM(
            s.parsed_payload ->> 'transaction_type'
        )) = 'refund'

        AND (
            s.parsed_payload ->> 'original_payment_id'
                IS NULL

            OR s.parsed_payload ->> 'original_payment_id'
                ~ '^[[:space:]]*$'
        )
    """)

    rules["self_referencing_payment"] = sql.SQL("""
        {payment_id} = {original_payment_id}
    """).format(
        payment_id=safe_cast(
            "payment_id", "bigint", PAYLOAD
        ),

        original_payment_id=safe_cast(
            "original_payment_id", "bigint", PAYLOAD
        )
    )

    rules["updated_before_created"] = sql.SQL("""
        {updated} < {created}
    """).format(
        updated=safe_cast(
            "updated_at", "timestamp", PAYLOAD
        ),

        created=safe_cast(
            "created_at", "timestamp", PAYLOAD
        )
    )

    numeric_fields = set(NUMERIC_LIMITS)

    for field in PAYMENT_FIELDS:

        expected_type = (
            "number"
            if field in numeric_fields
            else "string"
        )

        rules[f"invalid_json_type_{field}"] = sql.SQL("""
            jsonb_typeof(
                s.parsed_payload -> {key}
            ) NOT IN ('null', {expected_type})
        """).format(
            key=sql.Literal(field),
            expected_type=sql.Literal(expected_type)
        )

    # Evaluate field rules only for valid JSON objects.

    rules = {
        name: sql.SQL("""
            (
                s.is_valid_json

                AND jsonb_typeof(
                    s.parsed_payload
                ) = 'object'

                AND ({condition})
            )
        """).format(condition=condition)

        for name, condition in rules.items()
    }

    rules["malformed_json"] = sql.SQL("""
        NOT s.is_valid_json
    """)

    rules["invalid_payload_type"] = sql.SQL("""
        s.is_valid_json

        AND jsonb_typeof(s.parsed_payload)
            IS DISTINCT FROM 'object'
    """)

    return rules


def profile_payment_json(conn, run_id):

    query = """
        SELECT
            s.is_valid_json,

            jsonb_typeof(
                s.parsed_payload
            ) AS payload_type,

            COUNT(*) AS record_count

        FROM staging.payments AS s

        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id

        WHERE b.run_id = %s
          AND b.source_name = 'payments'

        GROUP BY
            s.is_valid_json,
            jsonb_typeof(s.parsed_payload)

        ORDER BY record_count DESC
    """

    return fetch_rows(conn, query, (run_id,))


def profile_payment_json_fields(conn, run_id):

    query = """
        SELECT
            j.key AS field_name,

            jsonb_typeof(j.value) AS json_type,

            COUNT(*) AS record_count

        FROM staging.payments AS s

        JOIN audit.ingestion_batches AS b
            ON s.batch_id = b.batch_id

        CROSS JOIN LATERAL jsonb_each(
            CASE
                WHEN s.is_valid_json
                 AND jsonb_typeof(s.parsed_payload) = 'object'
                THEN s.parsed_payload
                ELSE '{}'::jsonb
            END
        ) AS j

        WHERE b.run_id = %s
          AND b.source_name = 'payments'

        GROUP BY j.key, jsonb_typeof(j.value)

        ORDER BY j.key, record_count DESC
    """

    return fetch_rows(conn, query, (run_id,))


def profile_payments(conn, run_id):

    report = profile_dataset(
        conn=conn,
        table_name="payments",
        run_id=run_id,
        fields=PAYMENT_FIELDS,
        rules=get_payment_rules(),
        normalizations=NORMALIZATIONS,
        category_fields=CATEGORY_FIELDS,
        numeric_limits=NUMERIC_LIMITS,
        payload=PAYLOAD
    )

    report["json_structure"] = {
        "payload_types": profile_payment_json(
            conn, run_id
        ),

        "field_types": profile_payment_json_fields(
            conn, run_id
        )
    }

    return report


def generate_payment_profile(conn, run_id):

    report = profile_payments(conn, run_id)

    return save_profiling_report(
        "payments", run_id, report
    )
