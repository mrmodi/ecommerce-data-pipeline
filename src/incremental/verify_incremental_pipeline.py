import json
import time

from psycopg2.extras import RealDictCursor

from src.config.settings import REPORTS_DIR

from src.database.transaction import (
    database_transaction,
)

from src.cleaning.cleaning_utils import (
    serialize_value,
)


EXPECTED_CORE_COUNTS = {
    "customers": 496969,
    "products": 98752,
    "orders": 1966457,
    "order_items": 4806314,
    "payments": 2329619,
}


EXPECTED_RUNS = {
    5: (
        "Full", "Success",
        10000000, 9697561, 302439,
        9697561, 0, 0, 1090, 0
    ),
    7: (
        "Incremental", "Success",
        850, 800, 50,
        500, 300, 0, 1, 0
    ),
    8: (
        "Incremental", "Success",
        1000, 950, 50,
        0, 0, 950, 1, 0
    ),
    9: (
        "Incremental", "Failed",
        0, 0, 0,
        0, 0, 0, 0, 1
    ),
    10: (
        "Incremental", "Success",
        1000, 950, 50,
        0, 0, 950, 1, 0
    ),
    11: (
        "Reprocess", "Success",
        50, 50, 0,
        50, 0, 0, 1, 0
    ),
}


RUN_COLUMNS = [
    "load_type",
    "status",
    "records_processed",
    "records_accepted",
    "records_rejected",
    "records_inserted",
    "records_updated",
    "records_unchanged",
    "successful_batches",
    "failed_batches",
]


def add_check(
    checks,
    name,
    actual,
    expected,
):

    passed = actual == expected

    checks.append({
        "check": name,
        "expected": expected,
        "actual": actual,
        "passed": passed,
    })

    result = "PASS" if passed else "FAIL"

    print(f"[{result}] {name}")

    if not passed:

        print(f"  Expected: {expected}")
        print(f"  Actual:   {actual}")


def scalar(cursor, query, params=None):

    cursor.execute(query, params)

    return next(
        iter(cursor.fetchone().values())
    )


def verify_core_counts(cursor, checks):

    counts = {}

    for table, expected in (
        EXPECTED_CORE_COUNTS.items()
    ):

        actual = scalar(
            cursor,
            f"SELECT COUNT(*) FROM core.{table}"
        )

        counts[table] = actual

        add_check(
            checks,
            f"Core {table} count",
            actual,
            expected,
        )

    add_check(
        checks,
        "Total core records",
        sum(counts.values()),
        9698111,
    )

    return counts


def verify_pipeline_runs(cursor, checks):

    cursor.execute(
        """
        SELECT
            run_id,
            load_type,
            status,
            records_processed,
            records_accepted,
            records_rejected,
            records_inserted,
            records_updated,
            records_unchanged,
            successful_batches,
            failed_batches,
            duration_seconds

        FROM audit.pipeline_runs

        ORDER BY run_id
        """
    )

    runs = [
        dict(row)
        for row in cursor.fetchall()
    ]

    run_map = {
        row["run_id"]: row
        for row in runs
    }

    add_check(
        checks,
        "Expected pipeline run IDs",
        sorted(run_map),
        sorted(EXPECTED_RUNS),
    )

    for run_id, expected in (
        EXPECTED_RUNS.items()
    ):

        row = run_map.get(run_id)

        actual = (
            tuple(
                row[column]
                for column in RUN_COLUMNS
            )
            if row is not None
            else None
        )

        add_check(
            checks,
            f"Pipeline run {run_id}",
            actual,
            expected,
        )

    invalid_runs = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM audit.pipeline_runs

        WHERE
            records_processed <>
                records_accepted + records_rejected

            OR records_accepted <>
                records_inserted
                + records_updated
                + records_unchanged

            OR (
                status = 'Success'

                AND (
                    records_extracted <>
                        records_staged

                    OR records_staged <>
                        records_processed

                    OR successful_batches <>
                        total_batches

                    OR failed_batches <> 0
                )
            )
        """
    )

    add_check(
        checks,
        "Pipeline counter balance violations",
        invalid_runs,
        0,
    )

    return runs


def verify_watermark(cursor, checks):

    cursor.execute(
        """
        SELECT
            source_name,
            watermark_column,
            last_watermark,
            last_record_key,
            last_successful_run_id

        FROM audit.incremental_watermarks

        WHERE source_name = 'customers'
        """
    )

    row = cursor.fetchone()

    watermark = dict(row) if row else {}

    actual = (
        (
            row["watermark_column"],
            str(row["last_watermark"]),
            row["last_record_key"],
            row["last_successful_run_id"],
        )
        if row else None
    )

    add_check(
        checks,
        "Customer watermark protection",
        actual,
        (
            "updated_at",
            "2026-12-17 18:57:12",
            500550,
            7,
        ),
    )

    return watermark


def verify_incremental_customers(
    cursor,
    checks,
):

    inserted = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM core.customers

        WHERE customer_id
            BETWEEN 500001 AND 500500
        """
    )

    add_check(
        checks,
        "New incremental customers",
        inserted,
        500,
    )

    updated = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM core.customers

        WHERE customer_id <= 500000

            AND updated_at =
                '2026-12-17 18:57:12'
        """
    )

    add_check(
        checks,
        "Updated existing customers",
        updated,
        300,
    )

    recovered = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM core.customers

        WHERE customer_id
            BETWEEN 500501 AND 500550

            AND status = 'Active'
        """
    )

    add_check(
        checks,
        "Recovered active customers",
        recovered,
        50,
    )

    duplicates = scalar(
        cursor,
        """
        SELECT
            COUNT(*) -
            COUNT(DISTINCT customer_id)

        FROM core.customers
        """
    )

    add_check(
        checks,
        "Duplicate core customer IDs",
        duplicates,
        0,
    )


def verify_recovery(cursor, checks):

    cursor.execute(
        """
        SELECT
            retry.batch_id,
            retry.attempt_number,
            retry.status,

            original.batch_id
                AS original_batch_id,

            original.status
                AS original_status,

            retry.source_checksum =
                original.source_checksum
                AS checksum_matches

        FROM audit.ingestion_batches retry

        JOIN audit.ingestion_batches original

            ON original.batch_id =
                retry.retry_of_batch_id

        WHERE retry.batch_id = 1105
        """
    )

    row = cursor.fetchone()

    actual = (
        tuple(row.values())
        if row else None
    )

    add_check(
        checks,
        "Retry relationship and checksum",
        actual,
        (
            1105,
            2,
            "Success",
            1104,
            "Failed",
            True,
        ),
    )

    cursor.execute(
        """
        SELECT
            (
                SELECT COUNT(*)

                FROM staging.customers

                WHERE batch_id = 1104
            ) AS staging_records,

            (
                SELECT COUNT(*)

                FROM staging.cleaned_records

                WHERE run_id = 9
            ) AS cleaned_records,

            (
                SELECT COUNT(*)

                FROM staging.validation_issues

                WHERE run_id = 9
            ) AS validation_issues,

            (
                SELECT COUNT(*)

                FROM audit.rejected_records

                WHERE batch_id = 1104
            ) AS rejected_records
        """
    )

    rollback = dict(cursor.fetchone())

    add_check(
        checks,
        "Failed transaction rollback",
        rollback,
        {
            "staging_records": 0,
            "cleaned_records": 0,
            "validation_issues": 0,
            "rejected_records": 0,
        },
    )

    checkpoint = scalar(
        cursor,
        """
        SELECT checkpoint

        FROM audit.ingestion_batches

        WHERE batch_id = 1104
        """
    )

    add_check(
        checks,
        "Failure checkpoint preserved",
        checkpoint,
        {
            "stage": "failed",
            "committed_records": 0,
            "transaction_rolled_back": True,
            "processed_before_rollback": 100,
        },
    )

    return {
        "rollback_verification": rollback,
        "failure_checkpoint": checkpoint,
    }


def verify_reprocessing(cursor, checks):

    cursor.execute(
        """
        SELECT
            b.run_id,
            r.status,
            COUNT(*) AS total

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b

            ON b.batch_id = r.batch_id

        WHERE b.run_id IN (7, 8, 10)

        GROUP BY
            b.run_id,
            r.status

        ORDER BY
            b.run_id,
            r.status
        """
    )

    lifecycle = [
        dict(row)
        for row in cursor.fetchall()
    ]

    add_check(
        checks,
        "Final rejection lifecycle",
        lifecycle,
        [
            {
                "run_id": 7,
                "status": "Resolved",
                "total": 50,
            },
            {
                "run_id": 8,
                "status": "Ignored",
                "total": 50,
            },
            {
                "run_id": 10,
                "status": "Ignored",
                "total": 50,
            },
        ],
    )

    preserved = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b

            ON b.batch_id = r.batch_id

        WHERE b.run_id = 7

            AND r.raw_payload::JSONB
                ->> 'status' = 'INVALID_STATUS'

            AND r.corrected_payload
                ->> 'status' = 'Active'

            AND r.status = 'Resolved'

            AND r.reprocess_batch_id = 1106

            AND r.reprocess_attempts = 1

            AND r.resolved_at IS NOT NULL
        """
    )

    add_check(
        checks,
        "Correction history and resolution",
        preserved,
        50,
    )

    full_load_rejections = scalar(
        cursor,
        """
        SELECT COUNT(*)

        FROM audit.rejected_records r

        JOIN audit.ingestion_batches b

            ON b.batch_id = r.batch_id

        WHERE b.run_id = 5
        """
    )

    add_check(
        checks,
        "Original full-load rejection count",
        full_load_rejections,
        302439,
    )

    return lifecycle


def verify_referential_integrity(
    cursor,
    checks,
):

    queries = {
        "Orders without customers": """
            SELECT COUNT(*)

            FROM core.orders o

            LEFT JOIN core.customers c

                ON c.customer_id = o.customer_id

            WHERE c.customer_id IS NULL
        """,

        "Order items without orders": """
            SELECT COUNT(*)

            FROM core.order_items i

            LEFT JOIN core.orders o

                ON o.order_id = i.order_id

            WHERE o.order_id IS NULL
        """,

        "Order items without products": """
            SELECT COUNT(*)

            FROM core.order_items i

            LEFT JOIN core.products p

                ON p.product_id = i.product_id

            WHERE p.product_id IS NULL
        """,

        "Payments without orders": """
            SELECT COUNT(*)

            FROM core.payments p

            LEFT JOIN core.orders o

                ON o.order_id = p.order_id

            WHERE o.order_id IS NULL
        """,

        "Payments without original payments": """
            SELECT COUNT(*)

            FROM core.payments p

            LEFT JOIN core.payments original

                ON original.payment_id =
                    p.original_payment_id

            WHERE p.original_payment_id IS NOT NULL

                AND original.payment_id IS NULL
        """,
    }

    results = {}

    for name, query in queries.items():

        actual = scalar(cursor, query)

        results[name] = actual

        add_check(
            checks,
            name,
            actual,
            0,
        )

    return results


def write_report(report):

    directory = (
        REPORTS_DIR / "incremental"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        directory
        / "incremental_verification_report.json"
    )

    temporary_path = (
        report_path.with_suffix(".tmp")
    )

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            serialize_value(report),
            file,
            indent=4,
        )

    temporary_path.replace(report_path)

    return report_path


def run_verification():

    start_time = time.perf_counter()

    checks = []

    print("\nPHASE 13 INTEGRATION VERIFICATION")
    print("=" * 65)

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SET TRANSACTION
                ISOLATION LEVEL REPEATABLE READ,
                READ ONLY
                """
            )

            core_counts = verify_core_counts(
                cursor,
                checks,
            )

            runs = verify_pipeline_runs(
                cursor,
                checks,
            )

            watermark = verify_watermark(
                cursor,
                checks,
            )

            verify_incremental_customers(
                cursor,
                checks,
            )

            recovery = verify_recovery(
                cursor,
                checks,
            )

            lifecycle = verify_reprocessing(
                cursor,
                checks,
            )

            referential_integrity = (
                verify_referential_integrity(
                    cursor,
                    checks,
                )
            )

    total_checks = len(checks)

    passed_checks = sum(
        check["passed"]
        for check in checks
    )

    failed_checks = (
        total_checks - passed_checks
    )

    report = {
        "phase": 13,

        "phase_name":
            "Incremental Loading and Recovery",

        "status": (
            "Passed"
            if failed_checks == 0
            else "Failed"
        ),

        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,

        "pass_rate": round(
            passed_checks / total_checks * 100,
            2,
        ),

        "core_counts": core_counts,

        "total_core_records":
            sum(core_counts.values()),

        "pipeline_runs": runs,

        "watermark": watermark,

        "recovery": recovery,

        "rejection_lifecycle": lifecycle,

        "referential_integrity":
            referential_integrity,

        "database_modified": False,

        "checks": checks,

        "execution_time_seconds": round(
            time.perf_counter() - start_time,
            4,
        ),
    }

    report_path = write_report(report)

    print("\n" + "=" * 65)
    print("FINAL VERIFICATION SUMMARY")
    print("=" * 65)

    print(f"Status: {report['status']}")
    print(f"Total checks: {total_checks}")
    print(f"Passed checks: {passed_checks}")
    print(f"Failed checks: {failed_checks}")
    print(f"Pass rate: {report['pass_rate']}%")

    print(
        f"Total core records: "
        f"{report['total_core_records']:,}"
    )

    print(
        f"Execution time: "
        f"{report['execution_time_seconds']}s"
    )

    print("Database modified: False")
    print(f"Report: {report_path}")

    if failed_checks:

        raise SystemExit(1)

    return report


if __name__ == "__main__":

    run_verification()