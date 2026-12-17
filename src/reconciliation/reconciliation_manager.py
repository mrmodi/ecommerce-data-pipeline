import argparse
import json
import time

from decimal import Decimal
from datetime import datetime, timezone

from psycopg2.extras import RealDictCursor

from src.config.settings import (
    SQL_DIR,
    REPORTS_DIR,
)

from src.database.transaction import (
    database_transaction,
)


EXPECTED_ORDERS = 1966457

EXPECTED_SUCCESSFUL_PAYMENTS = Decimal(
    "171925141041.88"
)

EXPECTED_SUCCESSFUL_REFUNDS = Decimal(
    "16467767252.86"
)

EXPECTED_NET_PAYMENTS = Decimal(
    "155457373789.02"
)


def serialize_json(value):

    if isinstance(value, Decimal):
        return str(value)

    if hasattr(value, "isoformat"):
        return value.isoformat()

    raise TypeError(
        f"Unsupported JSON type: {type(value)}"
    )


def fetch_one(cursor, query, parameters=None):

    cursor.execute(
        query,
        parameters,
    )

    return dict(cursor.fetchone())


def fetch_all(cursor, query, parameters=None):

    cursor.execute(
        query,
        parameters,
    )

    return [
        dict(row)
        for row in cursor.fetchall()
    ]


def verify_preconditions(cursor, run_id):

    result = fetch_one(
        cursor,
        """
        SELECT COUNT(*) AS total_orders
        FROM core.orders
        """,
    )

    if result["total_orders"] != EXPECTED_ORDERS:

        raise RuntimeError(
            "Unexpected core order count"
        )

    result = fetch_one(
        cursor,
        """
        SELECT COUNT(*) AS existing_records

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'
        """,
        (run_id,),
    )

    if result["existing_records"] != 0:

        raise RuntimeError(
            "Reconciliation records already exist. "
            "Do not repeat the initial reconciliation."
        )

    print(
        "Preconditions verified",
        flush=True,
    )


def execute_reconciliation(cursor):

    sql_path = (
        SQL_DIR
        / "16_financial_reconciliation.sql"
    )

    with open(
        sql_path,
        "r",
        encoding="utf-8",
    ) as file:

        reconciliation_sql = file.read()

    print(
        "Executing financial reconciliation...",
        flush=True,
    )

    cursor.execute(reconciliation_sql)

    inserted_records = cursor.rowcount

    if inserted_records != EXPECTED_ORDERS:

        raise RuntimeError(
            f"Expected {EXPECTED_ORDERS:,} records, "
            f"inserted {inserted_records:,}"
        )

    print(
        f"Inserted reconciliation records: "
        f"{inserted_records:,}",
        flush=True,
    )

    return inserted_records


def get_financial_summary(cursor, run_id):

    return fetch_one(
        cursor,
        """
        SELECT
            COUNT(*) AS reconciled_orders,

            SUM(order_total_amount)
                AS total_order_amount,

            SUM(expected_payment_amount)
                AS total_expected_payment,

            SUM(successful_payment_amount)
                AS successful_payment_amount,

            SUM(successful_refund_amount)
                AS successful_refund_amount,

            SUM(net_payment_amount)
                AS net_payment_amount,

            SUM(payment_difference)
                AS net_payment_difference,

            SUM(
                GREATEST(payment_difference, 0)
            ) AS total_underpayment,

            SUM(
                GREATEST(-payment_difference, 0)
            ) AS total_overpayment,

            SUM(
                CASE

                    WHEN payment_classification
                        = 'Refund Outstanding'

                    THEN net_payment_amount

                    ELSE 0

                END
            ) AS outstanding_refund_amount,

            SUM(invalid_refund_count)
                AS invalid_refund_count,

            SUM(excess_refund_amount)
                AS excess_refund_amount,

            SUM(discrepancy_count)
                AS total_discrepancies,

            SUM(item_count)
                AS total_items,

            SUM(payment_count)
                AS total_payment_transactions,

            SUM(refund_count)
                AS total_refund_transactions

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'
        """,
        (run_id,),
    )


def get_status_distribution(cursor, run_id):

    return fetch_all(
        cursor,
        """
        SELECT
            reconciliation_status,

            severity,

            COUNT(*) AS order_count,

            SUM(discrepancy_count)
                AS discrepancy_count

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'

        GROUP BY
            reconciliation_status,
            severity

        ORDER BY
            reconciliation_status,
            severity
        """,
        (run_id,),
    )


def get_payment_distribution(cursor, run_id):

    return fetch_all(
        cursor,
        """
        SELECT
            payment_classification,

            COUNT(*) AS order_count,

            SUM(expected_payment_amount)
                AS expected_payment_amount,

            SUM(net_payment_amount)
                AS net_payment_amount,

            SUM(payment_difference)
                AS payment_difference

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'

        GROUP BY payment_classification

        ORDER BY order_count DESC
        """,
        (run_id,),
    )


def get_refund_distribution(cursor, run_id):

    return fetch_all(
        cursor,
        """
        SELECT
            refund_classification,

            COUNT(*) AS order_count,

            SUM(successful_refund_amount)
                AS successful_refund_amount

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'

        GROUP BY refund_classification

        ORDER BY order_count DESC
        """,
        (run_id,),
    )


def get_discrepancy_distribution(cursor, run_id):

    return fetch_all(
        cursor,
        """
        SELECT
            detail ->> 'code'
                AS discrepancy_code,

            detail ->> 'severity'
                AS severity,

            COUNT(*) AS occurrences

        FROM audit.reconciliation r

        CROSS JOIN LATERAL
            JSONB_ARRAY_ELEMENTS(
                r.discrepancy_details
            ) AS d(detail)

        WHERE r.run_id = %s

            AND r.reconciliation_version = '1.0.0'

        GROUP BY
            detail ->> 'code',
            detail ->> 'severity'

        ORDER BY occurrences DESC
        """,
        (run_id,),
    )


def get_settlement_distribution(cursor, run_id):

    return fetch_all(
        cursor,
        """
        SELECT
            settlement_status,

            COUNT(*) AS order_count,

            SUM(
                GREATEST(payment_difference, 0)
            ) AS outstanding_payment_amount

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'

        GROUP BY settlement_status

        ORDER BY order_count DESC
        """,
        (run_id,),
    )


def get_coverage_summary(cursor, run_id):

    return fetch_one(
        cursor,
        """
        SELECT
            COUNT(*) FILTER (
                WHERE (
                    metadata
                    ->> 'known_quarantined_children'
                )::BOOLEAN
            ) AS orders_with_known_quarantined_children,

            SUM(
                (
                    metadata
                    ->> 'rejected_item_count'
                )::BIGINT
            ) AS known_rejected_items,

            SUM(
                (
                    metadata
                    ->> 'rejected_payment_count'
                )::BIGINT
            ) AS known_rejected_payments

        FROM audit.reconciliation

        WHERE run_id = %s

            AND reconciliation_version = '1.0.0'
        """,
        (run_id,),
    )


def verify_financial_totals(summary):

    expected_values = {

        "reconciled_orders":
            EXPECTED_ORDERS,

        "successful_payment_amount":
            EXPECTED_SUCCESSFUL_PAYMENTS,

        "successful_refund_amount":
            EXPECTED_SUCCESSFUL_REFUNDS,

        "net_payment_amount":
            EXPECTED_NET_PAYMENTS,

        "total_items":
            4806314,

        "total_payment_transactions":
            2156771,

        "total_refund_transactions":
            172848,

    }

    verification = {}

    for field, expected in expected_values.items():

        actual = summary[field]

        if actual != expected:

            raise RuntimeError(
                f"{field}: expected {expected}, "
                f"found {actual}"
            )

        verification[field] = {
            "expected": expected,
            "actual": actual,
            "status": "Passed",
        }

    return verification


def write_report(report):

    report_dir = (
        REPORTS_DIR
        / "reconciliation"
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path = (
        report_dir
        / (
            f"reconciliation_run_"
            f"{report['run_id']}_report.json"
        )
    )

    temporary_path = file_path.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            default=serialize_json,
            allow_nan=False,
        )

    temporary_path.replace(file_path)

    return file_path


def run_reconciliation(run_id):

    if run_id != 5:

        raise ValueError(
            "This implementation is configured "
            "for pipeline run 5"
        )

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    start_time = time.perf_counter()

    print("\nFINANCIAL RECONCILIATION")
    print("=" * 60)

    with database_transaction() as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            cursor.execute(
                """
                SELECT pg_advisory_xact_lock(%s, %s)
                """,
                (17005, run_id),
            )

            cursor.execute(
                """
                LOCK TABLE
                    core.orders,
                    core.order_items,
                    core.payments,
                    audit.rejected_records,
                    audit.ingestion_batches

                IN SHARE MODE
                """
            )

            verify_preconditions(
                cursor,
                run_id,
            )

            inserted = execute_reconciliation(
                cursor
            )

            print(
                "Verifying financial totals...",
                flush=True,
            )

            summary = get_financial_summary(
                cursor,
                run_id,
            )

            verification = verify_financial_totals(
                summary
            )

            print(
                "Generating report summaries...",
                flush=True,
            )

            status_distribution = (
                get_status_distribution(
                    cursor,
                    run_id,
                )
            )

            payment_distribution = (
                get_payment_distribution(
                    cursor,
                    run_id,
                )
            )

            refund_distribution = (
                get_refund_distribution(
                    cursor,
                    run_id,
                )
            )

            discrepancy_distribution = (
                get_discrepancy_distribution(
                    cursor,
                    run_id,
                )
            )

            settlement_distribution = (
                get_settlement_distribution(
                    cursor,
                    run_id,
                )
            )

            coverage_summary = (
                get_coverage_summary(
                    cursor,
                    run_id,
                )
            )

            print(
                "Financial totals verified. "
                "Committing transaction...",
                flush=True,
            )

    elapsed = time.perf_counter() - start_time

    report = {

        "run_id": run_id,

        "reconciliation_version": "1.0.0",

        "execution_status": "Success",

        "transaction_status": "Committed",

        "evaluation_scope":
            "Accepted core records only",

        "started_at": started_at,

        "completed_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "execution_time_seconds": round(
            elapsed,
            4,
        ),

        "orders_per_second": round(
            inserted / elapsed,
            2,
        ),

        "currency": "INR",

        "tolerance_amount": "0.00",

        "settlement_policy_days": 7,

        "financial_summary": summary,

        "financial_verification": verification,

        "reconciliation_status_distribution":
            status_distribution,

        "payment_classification_distribution":
            payment_distribution,

        "refund_classification_distribution":
            refund_distribution,

        "discrepancy_distribution":
            discrepancy_distribution,

        "settlement_status_distribution":
            settlement_distribution,

        "coverage_summary":
            coverage_summary,

        "limitations": [

            "Synthetic financial data",

            "Only accepted core records reconciled",

            "Known quarantined children reported "
            "when their order ID can be identified",

            "Seven-day settlement deadline "
            "is a project-specific assumption",

            "Successful execution does not imply "
            "all orders are financially matched",

        ],

    }

    file_path = write_report(report)

    print("\nRECONCILIATION COMPLETED")
    print("=" * 60)

    print(
        f"Reconciled orders: {inserted:,}"
    )

    print(
        f"Successful payments: "
        f"INR {summary['successful_payment_amount']:,.2f}"
    )

    print(
        f"Successful refunds: "
        f"INR {summary['successful_refund_amount']:,.2f}"
    )

    print(
        f"Net payments: "
        f"INR {summary['net_payment_amount']:,.2f}"
    )

    print(
        f"Total discrepancies: "
        f"{summary['total_discrepancies']:,}"
    )

    print(
        f"Execution time: {elapsed:.2f} seconds"
    )

    print(
        f"Throughput: "
        f"{report['orders_per_second']:,.2f} "
        f"orders/second"
    )

    print("Transaction: COMMITTED")

    print(f"Report: {file_path}")

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--run-id",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    run_reconciliation(args.run_id)