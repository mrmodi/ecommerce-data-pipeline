
import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal
from getpass import getpass

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")

REPORT_DIR = PROJECT_ROOT / "reports" / "benchmarks"

REPORT_FILE = (
    REPORT_DIR / "pipeline_throughput_benchmark_report.json"
)

FULL_RUN_ID = 5
EXPECTED_FULL_RECORDS = 10_000_000

RUN_LABELS = {
    5: "Full pipeline",
    7: "Incremental loading",
    8: "Incremental replay",
    9: "Simulated failure",
    10: "Recovery replay",
    11: "Rejected record reprocessing",
}

CORE_TABLES = [
    "customers",
    "products",
    "orders",
    "order_items",
    "payments",
]


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_connection():

    password = (
        os.getenv("DB_PASSWORD")
        or os.getenv("POSTGRES_PASSWORD")
        or os.getenv("PGPASSWORD")
    )

    if password is None:
        password = getpass("PostgreSQL password: ")

    connection = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=(
            os.getenv("DB_NAME")
            or os.getenv("DB_DATABASE")
            or "ecommerce_db"
        ),
        user=(
            os.getenv("DB_USER")
            or os.getenv("DB_USERNAME")
            or "postgres"
        ),
        password=password,
    )

    connection.set_session(
        readonly=True,
        isolation_level="REPEATABLE READ",
    )

    return connection


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def calculate_throughput(records, duration):

    if duration is None or duration <= 0:
        return None

    return round(float(records) / float(duration), 4)


def calculate_percentage(numerator, denominator):

    if denominator == 0:
        return None

    return round(
        float(numerator) / float(denominator) * 100,
        4,
    )


def json_serializer(value):

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, datetime):
        return value.isoformat()

    raise TypeError(
        f"Unsupported JSON type: {type(value).__name__}"
    )


def print_heading(title):

    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)


# ============================================================
# PIPELINE RUN METRICS
# ============================================================

def fetch_pipeline_runs(cursor):

    cursor.execute("""
        SELECT
            run_id,
            pipeline_name,
            load_type,
            status,
            started_at,
            completed_at,
            duration_seconds,
            records_extracted,
            records_staged,
            records_processed,
            records_accepted,
            records_rejected,
            records_inserted,
            records_updated,
            records_unchanged,
            total_batches,
            successful_batches,
            failed_batches,
            error_message
        FROM audit.pipeline_runs
        ORDER BY run_id;
    """)

    results = []

    for row in cursor.fetchall():

        run = dict(row)

        run["run_label"] = RUN_LABELS.get(
            run["run_id"],
            run["load_type"],
        )

        processed = run["records_processed"] or 0
        accepted = run["records_accepted"] or 0
        rejected = run["records_rejected"] or 0

        inserted = run["records_inserted"] or 0
        updated = run["records_updated"] or 0
        unchanged = run["records_unchanged"] or 0

        duration = run["duration_seconds"]

        run["elapsed_throughput"] = (
            calculate_throughput(processed, duration)
            if run["status"] == "Success"
            else None
        )

        run["acceptance_rate"] = calculate_percentage(
            accepted,
            processed,
        )

        run["rejection_rate"] = calculate_percentage(
            rejected,
            processed,
        )

        run["batch_success_rate"] = calculate_percentage(
            run["successful_batches"] or 0,
            run["total_batches"] or 0,
        )

        run["record_accounting_valid"] = (
            processed == accepted + rejected
        )

        run["accepted_record_accounting_valid"] = (
            accepted == inserted + updated + unchanged
        )

        run["batch_accounting_valid"] = (
            (run["total_batches"] or 0)
            ==
            (run["successful_batches"] or 0)
            + (run["failed_batches"] or 0)
        )

        results.append(run)

    return results


# ============================================================
# SOURCE-LEVEL BATCH METRICS
# ============================================================

def fetch_source_metrics(cursor):

    cursor.execute("""
        SELECT
            source_name,
            COUNT(*) AS total_batches,

            COUNT(*) FILTER (
                WHERE status = 'Success'
            ) AS successful_batches,

            COUNT(*) FILTER (
                WHERE status = 'Failed'
            ) AS failed_batches,

            COUNT(*) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ) AS timed_successful_batches,

            COALESCE(SUM(records_extracted), 0)
                AS records_extracted,

            COALESCE(SUM(records_staged), 0)
                AS records_staged,

            COALESCE(SUM(records_processed), 0)
                AS records_processed,

            COALESCE(SUM(records_accepted), 0)
                AS records_accepted,

            COALESCE(SUM(records_rejected), 0)
                AS records_rejected,

            COALESCE(SUM(records_processed) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ), 0) AS timed_processed_records,

            COALESCE(SUM(records_staged) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ), 0) AS timed_staged_records,

            COALESCE(SUM(duration_seconds) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ), 0) AS cumulative_batch_seconds,

            MIN(duration_seconds) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ) AS minimum_batch_seconds,

            AVG(duration_seconds) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ) AS average_batch_seconds,

            MAX(duration_seconds) FILTER (
                WHERE status = 'Success'
                  AND duration_seconds > 0
            ) AS maximum_batch_seconds

        FROM audit.ingestion_batches

        WHERE run_id = %s

        GROUP BY source_name

        ORDER BY source_name;
    """, (FULL_RUN_ID,))

    results = []

    for row in cursor.fetchall():

        source = dict(row)

        duration = source["cumulative_batch_seconds"]

        source["processed_records_per_batch_second"] = (
            calculate_throughput(
                source["timed_processed_records"],
                duration,
            )
        )

        source["staged_records_per_batch_second"] = (
            calculate_throughput(
                source["timed_staged_records"],
                duration,
            )
        )

        source["timing_coverage_percentage"] = (
            calculate_percentage(
                source["timed_successful_batches"],
                source["successful_batches"],
            )
        )

        source["acceptance_rate"] = calculate_percentage(
            source["records_accepted"],
            source["records_processed"],
        )

        source["rejection_rate"] = calculate_percentage(
            source["records_rejected"],
            source["records_processed"],
        )

        results.append(source)

    return results


# ============================================================
# DATABASE STORAGE METRICS
# ============================================================

def fetch_storage_metrics(cursor):

    cursor.execute("""
        SELECT
            current_database() AS database_name,
            pg_database_size(current_database())
                AS database_size_bytes,
            version() AS postgresql_version,
            current_setting('block_size')
                AS block_size_bytes,
            current_setting('shared_buffers')
                AS shared_buffers,
            current_setting('work_mem')
                AS work_mem,
            current_setting('maintenance_work_mem')
                AS maintenance_work_mem;
    """)

    database = dict(cursor.fetchone())

    database["database_size_mib"] = round(
        database["database_size_bytes"] / 1024 ** 2,
        2,
    )

    database["database_size_gib"] = round(
        database["database_size_bytes"] / 1024 ** 3,
        4,
    )

    cursor.execute("""
        SELECT
            n.nspname AS schema_name,
            c.relname AS table_name,
            pg_relation_size(c.oid) AS heap_bytes,
            pg_table_size(c.oid) AS table_bytes,
            pg_indexes_size(c.oid) AS index_bytes,
            pg_total_relation_size(c.oid)
                AS total_bytes
        FROM pg_class c
        JOIN pg_namespace n
            ON n.oid = c.relnamespace
        WHERE n.nspname IN (
            'core',
            'staging',
            'audit'
        )
        AND c.relkind = 'r'
        ORDER BY
            n.nspname,
            c.relname;
    """)

    tables = []
    schemas = {}

    for row in cursor.fetchall():

        table = dict(row)

        for metric in [
            "heap",
            "table",
            "index",
            "total",
        ]:

            table[f"{metric}_mib"] = round(
                table[f"{metric}_bytes"] / 1024 ** 2,
                4,
            )

        schema = table["schema_name"]

        if schema not in schemas:

            schemas[schema] = {
                "table_count": 0,
                "table_bytes": 0,
                "index_bytes": 0,
                "total_bytes": 0,
            }

        schemas[schema]["table_count"] += 1

        for metric in [
            "table_bytes",
            "index_bytes",
            "total_bytes",
        ]:

            schemas[schema][metric] += table[metric]

        tables.append(table)

    for schema in schemas.values():

        schema["total_mib"] = round(
            schema["total_bytes"] / 1024 ** 2,
            4,
        )

        schema["total_gib"] = round(
            schema["total_bytes"] / 1024 ** 3,
            4,
        )

    return {
        "database": database,
        "schemas": schemas,
        "tables": tables,
    }


# ============================================================
# CORE TABLE COUNTS
# ============================================================

def fetch_core_counts(cursor):

    counts = {}

    for table in CORE_TABLES:

        # Table names come from a fixed internal list.
        cursor.execute(
            f"SELECT COUNT(*) AS total FROM core.{table};"
        )

        counts[table] = cursor.fetchone()["total"]

    counts["total"] = sum(counts.values())

    return counts


# ============================================================
# FULL-VOLUME PERFORMANCE EVALUATION
# ============================================================

def evaluate_full_run(runs, sources, core_counts):

    full_run = next(
        (
            run for run in runs
            if run["run_id"] == FULL_RUN_ID
        ),
        None,
    )

    if full_run is None:
        raise ValueError(
            f"Full pipeline run {FULL_RUN_ID} not found."
        )

    cumulative_batch_seconds = sum(
        float(source["cumulative_batch_seconds"])
        for source in sources
    )

    timed_processed_records = sum(
        source["timed_processed_records"]
        for source in sources
    )

    timed_staged_records = sum(
        source["timed_staged_records"]
        for source in sources
    )

    successful_batches = sum(
        source["successful_batches"]
        for source in sources
    )

    timed_batches = sum(
        source["timed_successful_batches"]
        for source in sources
    )

    source_totals = {}

    for field in [
        "records_extracted",
        "records_staged",
        "records_processed",
        "records_accepted",
        "records_rejected",
        "total_batches",
        "successful_batches",
        "failed_batches",
    ]:

        source_totals[field] = sum(
            source[field]
            for source in sources
        )

    checks = {
        "full_run_successful":
            full_run["status"] == "Success",

        "expected_records_extracted":
            full_run["records_extracted"]
            == EXPECTED_FULL_RECORDS,

        "expected_records_staged":
            full_run["records_staged"]
            == EXPECTED_FULL_RECORDS,

        "expected_records_processed":
            full_run["records_processed"]
            == EXPECTED_FULL_RECORDS,

        "processed_record_accounting":
            full_run["record_accounting_valid"],

        "accepted_record_accounting":
            full_run["accepted_record_accounting_valid"],

        "batch_accounting":
            full_run["batch_accounting_valid"],

        "all_full_run_batches_successful":
            full_run["failed_batches"] == 0
            and full_run["successful_batches"]
            == full_run["total_batches"],

        "source_batch_count_matches_run":
            source_totals["total_batches"]
            == full_run["total_batches"],

        "source_extracted_count_matches_run":
            source_totals["records_extracted"]
            == full_run["records_extracted"],

        "source_staged_count_matches_run":
            source_totals["records_staged"]
            == full_run["records_staged"],

        "source_processed_count_matches_run":
            source_totals["records_processed"]
            == full_run["records_processed"],

        "source_accepted_count_matches_run":
            source_totals["records_accepted"]
            == full_run["records_accepted"],

        "source_rejected_count_matches_run":
            source_totals["records_rejected"]
            == full_run["records_rejected"],

        "batch_timing_available":
            cumulative_batch_seconds > 0,

        "successful_batch_timing_complete":
            successful_batches > 0
            and timed_batches == successful_batches,
    }

    slowest_source = (
        max(
            sources,
            key=lambda source:
                source["cumulative_batch_seconds"],
        )["source_name"]
        if sources
        else None
    )

    for source in sources:

        source["batch_duration_share_percentage"] = (
            calculate_percentage(
                source["cumulative_batch_seconds"],
                cumulative_batch_seconds,
            )
        )

    return {
        "full_run_id": FULL_RUN_ID,
        "expected_records": EXPECTED_FULL_RECORDS,
        "full_run": full_run,
        "source_totals": source_totals,
        "cumulative_batch_seconds":
            round(cumulative_batch_seconds, 4),

        "timed_processed_records":
            timed_processed_records,

        "timed_staged_records":
            timed_staged_records,

        "processed_records_per_batch_second":
            calculate_throughput(
                timed_processed_records,
                cumulative_batch_seconds,
            ),

        "staged_records_per_batch_second":
            calculate_throughput(
                timed_staged_records,
                cumulative_batch_seconds,
            ),

        "batch_timing_coverage_percentage":
            calculate_percentage(
                timed_batches,
                successful_batches,
            ),

        "largest_cumulative_batch_duration_source":
            slowest_source,

        "current_core_records": core_counts["total"],

        "verification": checks,

        "passed_checks": sum(checks.values()),

        "total_checks": len(checks),

        "status": (
            "Passed"
            if all(checks.values())
            else "Review Required"
        ),
    }


# ============================================================
# CONSOLE REPORT
# ============================================================

def print_report(runs, sources, storage, counts, evaluation):

    print_heading("PIPELINE RUN PERFORMANCE")

    print(
        f"{'Run':<6}"
        f"{'Type':<15}"
        f"{'Status':<12}"
        f"{'Processed':>15}"
        f"{'Seconds':>16}"
        f"{'Rows/sec':>15}"
    )

    print("-" * 100)

    for run in runs:

        throughput = run["elapsed_throughput"]

        throughput_text = (
            f"{throughput:,.2f}"
            if throughput is not None
            else "N/A"
        )

        print(
            f"{run['run_id']:<6}"
            f"{run['load_type']:<15}"
            f"{run['status']:<12}"
            f"{run['records_processed'] or 0:>15,}"
            f"{float(run['duration_seconds'] or 0):>16,.4f}"
            f"{throughput_text:>15}"
        )

    print_heading("SOURCE-LEVEL BATCH PERFORMANCE")

    for source in sources:

        print(f"\nSource: {source['source_name']}")

        print(
            f"  Total batches: "
            f"{source['total_batches']:,}"
        )

        print(
            f"  Records processed: "
            f"{source['records_processed']:,}"
        )

        print(
            f"  Cumulative batch lifecycle seconds: "
            f"{source['cumulative_batch_seconds']:,.4f}"
        )

        print(
            f"  Lifecycle ratio (processed, not active throughput): "
            f"{source['processed_records_per_batch_second']}"
        )

        print(
            f"  Lifecycle ratio (staged, not active throughput): "
            f"{source['staged_records_per_batch_second']}"
        )

        print(
            f"  Timing coverage: "
            f"{source['timing_coverage_percentage']}%"
        )

        print(
            f"  Batch lifecycle duration share: "
            f"{source['batch_duration_share_percentage']}%"
        )

    print_heading("DATABASE STORAGE")

    print(
        f"Database: "
        f"{storage['database']['database_name']}"
    )

    print(
        f"Database size: "
        f"{storage['database']['database_size_gib']} GiB"
    )

    for name, schema in storage["schemas"].items():

        print(
            f"{name:<12} | "
            f"{schema['table_count']:>3} tables | "
            f"{schema['total_mib']:>12,.2f} MiB"
        )

    print_heading("CURRENT CORE TABLE COUNTS")

    for table, count in counts.items():

        print(f"{table:<20} | {count:>15,}")

    print_heading("10-MILLION-RECORD PERFORMANCE EVALUATION")

    print(f"Full run ID: {FULL_RUN_ID}")

    print(
        f"Expected records: "
        f"{EXPECTED_FULL_RECORDS:,}"
    )

    print(
        f"Audit elapsed seconds: "
        f"{evaluation['full_run']['duration_seconds']}"
    )

    print(
        f"Audit elapsed throughput: "
        f"{evaluation['full_run']['elapsed_throughput']}"
    )

    print(
        f"Cumulative batch lifecycle seconds: "
        f"{evaluation['cumulative_batch_seconds']}"
    )

    print(
        f"Lifecycle ratio (processed, not active throughput): "
        f"{evaluation['processed_records_per_batch_second']}"
    )

    print(
        f"Lifecycle ratio (staged, not active throughput): "
        f"{evaluation['staged_records_per_batch_second']}"
    )

    print(
        f"Batch timing coverage: "
        f"{evaluation['batch_timing_coverage_percentage']}%"
    )

    print(
        "Largest cumulative lifecycle duration source: "
        f"{evaluation['largest_cumulative_batch_duration_source']}"
    )

    print_heading("FINAL VERIFICATION")

    for name, passed in evaluation["verification"].items():

        status = "PASS" if passed else "REVIEW"

        print(f"{name:<65} | {status}")

    print("-" * 100)

    print(
        f"Passed checks: "
        f"{evaluation['passed_checks']}/"
        f"{evaluation['total_checks']}"
    )

    print(f"Status: {evaluation['status']}")


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    started = time.perf_counter()

    print_heading("PIPELINE THROUGHPUT BENCHMARK")

    print("Measurement mode: Historical audit analysis")
    print("Database access: Read-only")
    print("Full pipeline rerun: Disabled")
    print(f"Target full run: {FULL_RUN_ID}")

    connection = None

    try:

        connection = get_connection()

        with connection.cursor(
            cursor_factory=RealDictCursor
        ) as cursor:

            runs = fetch_pipeline_runs(cursor)

            sources = fetch_source_metrics(cursor)

            storage = fetch_storage_metrics(cursor)

            counts = fetch_core_counts(cursor)

            evaluation = evaluate_full_run(
                runs,
                sources,
                counts,
            )

        connection.rollback()

        print_report(
            runs,
            sources,
            storage,
            counts,
            evaluation,
        )

        report = {
            "benchmark_name":
                "Pipeline throughput and full-volume evaluation",

            "generated_at":
                datetime.now(timezone.utc).isoformat(),

            "batch_timing_interpretation": {
                "duration_type": "Overlapping batch lifecycles",
                "active_processing_timing_valid": False,
                "shared_completion_timestamp_verified": True,
                "batch_throughput_valid": False,
                "active_full_pipeline_throughput": None,
                "bottleneck_identification_valid": False,
                "reason": "All full-run batches share a common completion timestamp."
            },

            "measurement_mode":
                "Historical audit analysis",

            "database_read_only": True,

            "full_pipeline_rerun": False,

            "pipeline_runs": runs,

            "source_metrics": sources,

            "storage_metrics": storage,

            "current_core_counts": counts,

            "full_volume_evaluation": evaluation,

            "limitations": [
                "Run elapsed duration may include manual pauses.",
                "Batch durations are cumulative, not necessarily "
                "continuous wall-clock processing time.",
                "Batch throughput is not independently measured "
                "end-to-end pipeline throughput.",
                "Batch timing may represent only selected "
                "pipeline operations.",
                "Historical measurements are not controlled "
                "repeated performance experiments.",
                "Current database storage includes later "
                "incremental and reprocessing operations.",
                "No new full-volume pipeline execution was performed.",
            ],

            "benchmark_execution_seconds": round(
                time.perf_counter() - started,
                4,
            ),
        }

        REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        with REPORT_FILE.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                report,
                file,
                indent=4,
                default=json_serializer,
            )

        print_heading("REPORT GENERATED")

        print(f"Report: {REPORT_FILE}")

        print(
            f"Execution time: "
            f"{time.perf_counter() - started:.4f}s"
        )

        print("Database modifications: None")

        return 0 if evaluation["status"] == "Passed" else 1

    except Exception as error:

        if connection is not None:
            connection.rollback()

        print(f"\nBENCHMARK FAILED: {error}")

        return 1

    finally:

        if connection is not None:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())

