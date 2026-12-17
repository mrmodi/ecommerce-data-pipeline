import argparse
import csv
import json
import tempfile
import time
import xml.etree.ElementTree as ET

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

REPORT_DIR = PROJECT_ROOT / "reports" / "testing"

PRODUCTION_DB = "ecommerce_db"
TEST_DB = "ecommerce_phase16_test"
TEST_GUARD = "phase16-package10b-isolated-v1"

T0 = datetime(2024, 1, 1, 10, 0)
T1 = T0 + timedelta(days=1)
T2 = T1 + timedelta(days=1)
T3 = T2 + timedelta(days=1)

SOURCE_COUNTS = {
    "customers": (500000, 496419),
    "products": (100000, 98752),
    "orders": (2000000, 1966457),
    "order_items": (5000000, 4806314),
    "payments": (2400000, 2329619),
}

SOURCE_BATCHES = {
    "customers": 50,
    "products": 100,
    "orders": 200,
    "order_items": 500,
    "payments": 240,
}


class VerificationError(RuntimeError):
    """A required orchestration check did not pass."""


class SimulatedStageFailure(RuntimeError):
    """Intentional error inside the isolated smoke workflow."""


# ============================================================
# GENERAL UTILITIES
# ============================================================


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def json_default(value):

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Path):
        return str(value)

    raise TypeError(
        f"Unsupported report value: {type(value).__name__}"
    )


def write_json(path, payload):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=path.stem + "_",
            suffix=".tmp",
            delete=False,
        ) as file:

            temp_path = Path(file.name)

            json.dump(
                payload,
                file,
                indent=4,
                default=json_default,
                allow_nan=False,
            )

            file.write("\n")

        temp_path.replace(path)

    finally:

        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

    return path


def require(condition, message):

    if not condition:
        raise VerificationError(message)


def check(checks, name, actual, expected):

    passed = actual == expected

    checks.append({
        "check": name,
        "actual": actual,
        "expected": expected,
        "passed": passed,
    })

    print(
        f"[{'PASS' if passed else 'FAIL'}] {name}",
        flush=True,
    )

    if not passed:

        print(
            f"  Expected: {expected}; actual: {actual}",
            flush=True,
        )

    return passed


def ensure_checks(checks):

    failures = [
        item["check"]
        for item in checks
        if not item["passed"]
    ]

    require(
        not failures,
        "Failed checks: " + ", ".join(failures),
    )


# ============================================================
# ORCHESTRATION ENGINE
# ============================================================


def execute_steps(steps):

    results = []
    failed = False

    for name, operation in steps:

        if failed:

            results.append({
                "stage": name,
                "status": "Skipped",
                "reason": "An earlier stage failed",
            })

            continue

        start = time.perf_counter()

        print(f"\n--- {name} ---", flush=True)

        try:

            details = operation()

        except Exception as exc:

            failed = True

            result = {
                "stage": name,
                "status": "Failed",
                "error_type": type(exc).__name__,
                "error": str(exc),
            }

            print(
                f"[FAIL] {name}: {type(exc).__name__}: {exc}",
                flush=True,
            )

        else:

            result = {
                "stage": name,
                "status": "Passed",
                "details": details,
            }

            print(f"[PASS] {name}", flush=True)

        result["execution_seconds"] = round(
            time.perf_counter() - start,
            4,
        )

        results.append(result)

    return results


# ============================================================
# STAGE 1 — EXISTING TEST AND BENCHMARK EVIDENCE
# ============================================================


def read_junit(path, expected_tests):

    path = Path(path)

    root = ET.parse(path).getroot()

    suites = (
        [root]
        if root.tag == "testsuite"
        else list(root.findall("testsuite"))
    )

    require(
        bool(suites),
        f"No test suites in {path.name}",
    )

    totals = {
        key: sum(
            int(suite.get(key, "0"))
            for suite in suites
        )
        for key in (
            "tests",
            "failures",
            "errors",
            "skipped",
        )
    }

    actual_cases = len(
        list(root.iter("testcase"))
    )

    require(
        totals["tests"] == expected_tests,
        f"{path.name} expected {expected_tests} tests, "
        f"found {totals['tests']}",
    )

    require(
        actual_cases == totals["tests"],
        f"{path.name} inconsistent test count",
    )

    require(
        not any(
            totals[key]
            for key in ("failures", "errors", "skipped")
        ),
        f"{path.name} contains failed, errored or skipped tests",
    )

    require(
        not any(
            case.find(tag) is not None
            for case in root.iter("testcase")
            for tag in ("failure", "error", "skipped")
        ),
        f"{path.name} contains non-passing testcase elements",
    )

    return {
        "path": str(path),
        **totals,
        "passed": totals["tests"],
    }


def read_project_evidence(report_dir=REPORT_DIR):

    report_dir = Path(report_dir)

    originals = {
        "10A": read_junit(
            report_dir / "unit_test_results.xml",
            381,
        ),
        "10B": read_junit(
            report_dir / "database_integration_test_results.xml",
            52,
        ),
        "10C": read_junit(
            report_dir / "orchestration_test_results.xml",
            14,
        ),
    }

    coverage_path = report_dir / "coverage.json"

    with coverage_path.open(encoding="utf-8") as file:
        coverage = json.load(file)

    percent = float(
        coverage["totals"]["percent_covered"]
    )

    require(
        0 <= percent <= 100,
        "Invalid reported coverage percentage",
    )

    benchmark_path = (
        report_dir.parent
        / "benchmarks"
        / "consolidated_performance_report.json"
    )

    with benchmark_path.open(encoding="utf-8") as file:
        benchmark = json.load(file)

    require(
        benchmark["status"] == "Passed",
        "Consolidated performance report did not pass",
    )

    fields = {
        "passed_checks",
        "failed_checks",
        "total_checks",
        "status",
    }

    summary = benchmark.get("verification_summary")

    if (
        not isinstance(summary, dict)
        or not fields.issubset(summary)
    ):

        candidates = [
            value
            for value in benchmark.values()
            if isinstance(value, dict)
            and fields.issubset(value)
        ]

        require(
            len(candidates) == 1,
            "Cannot identify the consolidated "
            "benchmark verification summary",
        )

        summary = candidates[0]

    require(
        summary["passed_checks"] == 29
        and summary["total_checks"] == 29
        and summary["failed_checks"] == 0
        and summary["status"] == "Passed",
        "Expected 29/29 successful consolidated benchmark checks",
    )

    return {
        "test_reports": originals,
        "combined_passed_tests": sum(
            item["passed"]
            for item in originals.values()
        ),
        "package_10a_scoped_coverage_percent": round(
            percent,
            4,
        ),
        "coverage_scope": (
            "Original Package 10A measured modules only"
        ),
        "benchmark_verification": summary,
        "benchmark_report": str(benchmark_path),
    }


def scalar(cursor, query, params=None):

    cursor.execute(query, params)

    row = cursor.fetchone()

    if isinstance(row, dict):
        return next(iter(row.values()))

    return row[0]


# ============================================================
# STAGE 2 — READ-ONLY PRODUCTION VERIFICATION
# ============================================================


def verify_full_history():

    from psycopg2.extras import RealDictCursor

    from src.database import connection

    from src.incremental import (
        verify_incremental_pipeline as historical,
    )

    from src.loading import (
        core_loading_manager as loading,
    )

    from src.reconciliation import (
        reconciliation_manager as reconciliation,
    )

    cfg = connection.get_environment_config()

    require(
        cfg["DB_NAME"] == PRODUCTION_DB,
        "Expected production configuration ecommerce_db",
    )

    checks = []

    conn = connection.get_connection()

    try:

        conn.set_session(
            readonly=True,
            isolation_level="REPEATABLE READ",
            autocommit=False,
        )

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cur:

            cur.execute("""
                SELECT
                    current_database() AS database,

                    current_setting(
                        'transaction_read_only'
                    ) AS read_only,

                    current_setting(
                        'transaction_isolation'
                    ) AS isolation
            """)

            safety = dict(cur.fetchone())

            require(
                safety == {
                    "database": PRODUCTION_DB,
                    "read_only": "on",
                    "isolation": "repeatable read",
                },
                "Production verification is not in "
                "the expected read-only snapshot",
            )

            check(
                checks,
                "Production read-only transaction",
                safety["read_only"],
                "on",
            )

            core_counts = historical.verify_core_counts(
                cur,
                checks,
            )

            runs = historical.verify_pipeline_runs(
                cur,
                checks,
            )

            watermark = historical.verify_watermark(
                cur,
                checks,
            )

            historical.verify_incremental_customers(
                cur,
                checks,
            )

            recovery = historical.verify_recovery(
                cur,
                checks,
            )

            rejection_lifecycle = historical.verify_reprocessing(
                cur,
                checks,
            )

            integrity = historical.verify_referential_integrity(
                cur,
                checks,
            )

            cur.execute("""
                SELECT
                    records_extracted,
                    records_staged,
                    records_processed,
                    records_accepted,
                    records_rejected,
                    records_inserted,
                    total_batches,
                    successful_batches,
                    failed_batches
                FROM audit.pipeline_runs
                WHERE run_id = 5
            """)

            run = cur.fetchone()

            expected = (
                10000000,
                10000000,
                10000000,
                9697561,
                302439,
                9697561,
                1090,
                1090,
                0,
            )

            check(
                checks,
                "Full historical run accounting",
                tuple(run.values()) if run else None,
                expected,
            )

            cur.execute("""
                SELECT
                    source_name,

                    COUNT(*) AS batches,

                    COUNT(*) FILTER (
                        WHERE status = 'Success'
                    ) AS successful_batches,

                    SUM(records_extracted) AS extracted,
                    SUM(records_staged) AS staged,
                    SUM(records_processed) AS processed,
                    SUM(records_accepted) AS accepted,
                    SUM(records_rejected) AS rejected

                FROM audit.ingestion_batches

                WHERE run_id = 5

                GROUP BY source_name

                ORDER BY source_name
            """)

            source_rows = {
                row["source_name"]: dict(row)
                for row in cur.fetchall()
            }

            check(
                checks,
                "Full historical source coverage",
                sorted(source_rows),
                sorted(SOURCE_COUNTS),
            )

            for source, (raw, accepted) in SOURCE_COUNTS.items():

                row = source_rows.get(source)

                actual = (
                    tuple(
                        row[key]
                        for key in (
                            "batches",
                            "successful_batches",
                            "extracted",
                            "staged",
                            "processed",
                            "accepted",
                            "rejected",
                        )
                    )
                    if row
                    else None
                )

                batches = SOURCE_BATCHES[source]

                check(
                    checks,
                    f"Full run source accounting: {source}",
                    actual,
                    (
                        batches,
                        batches,
                        raw,
                        raw,
                        raw,
                        accepted,
                        raw - accepted,
                    ),
                )

            financial = reconciliation.get_financial_summary(
                cur,
                5,
            )

            verified = reconciliation.verify_financial_totals(
                financial,
            )

            check(
                checks,
                "Historical financial reconciliation totals",
                len(verified),
                7,
            )

            cur.execute("""
                SELECT
                    COUNT(*) AS total_indexes,

                    COUNT(*) FILTER (
                        WHERE NOT i.indisvalid
                        OR NOT i.indisready
                    ) AS invalid_indexes

                FROM pg_index i

                JOIN pg_class t
                    ON t.oid = i.indrelid

                JOIN pg_namespace n
                    ON n.oid = t.relnamespace

                WHERE n.nspname = 'core'
            """)

            indexes = dict(cur.fetchone())

            check(
                checks,
                "Core index inventory",
                indexes["total_indexes"],
                25,
            )

            check(
                checks,
                "Core invalid or unready indexes",
                indexes["invalid_indexes"],
                0,
            )

        with conn.cursor() as cur:

            loading.verify_quality_gate(cur, 5)

            foreign_keys = loading.verify_foreign_keys(cur)

        check(
            checks,
            "Full historical quality gate",
            True,
            True,
        )

        check(
            checks,
            "Validated core foreign keys",
            len(foreign_keys),
            5,
        )

        ensure_checks(checks)

        return {
            "production_database": PRODUCTION_DB,
            "transaction": safety,
            "full_run_rerun": False,
            "core_counts": core_counts,
            "total_core_records": sum(core_counts.values()),
            "historical_runs": runs,
            "full_run_sources": source_rows,
            "watermark": watermark,
            "recovery": recovery,
            "rejection_lifecycle": rejection_lifecycle,
            "referential_integrity": integrity,
            "financial_summary": financial,
            "financial_verification": verified,
            "core_indexes": indexes,
            "checks": checks,
            "passed_checks": len(checks),
            "total_checks": len(checks),
        }

    finally:

        try:
            conn.rollback()
        finally:
            conn.close()


# ============================================================
# ISOLATED DATABASE SAFETY
# ============================================================


def connect_isolated():

    import psycopg2

    from src.database import connection

    cfg = connection.get_environment_config()

    require(
        cfg["DB_NAME"] == PRODUCTION_DB,
        "Unexpected project DB configuration",
    )

    return psycopg2.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        dbname=TEST_DB,
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        connect_timeout=10,
    )


def check_test_guard(conn):

    with conn.cursor() as cur:

        require(
            scalar(cur, "SELECT current_database()") == TEST_DB,
            "Refusing to write outside the isolated test database",
        )

        cur.execute("""
            SELECT token
            FROM public.package_10b_guard
        """)

        require(
            cur.fetchall() == [(TEST_GUARD,)],
            "Test database guard does not match",
        )


def empty_schema_snapshot(conn):

    from psycopg2 import sql

    with conn.cursor() as cur:

        cur.execute("""
            SELECT
                schemaname,
                tablename
            FROM pg_tables
            WHERE schemaname IN (
                'core',
                'staging',
                'audit'
            )
            ORDER BY schemaname, tablename
        """)

        tables = cur.fetchall()

        require(
            len(tables) >= 20,
            "Cloned schema is incomplete",
        )

        result = {}

        for schema, table in tables:

            query = sql.SQL(
                "SELECT EXISTS(SELECT 1 FROM {})"
            ).format(
                sql.Identifier(schema, table)
            )

            cur.execute(query)

            result[f"{schema}.{table}"] = cur.fetchone()[0]

    return result


def smoke_snapshot(conn):

    with conn.cursor() as cur:

        counts = {}

        queries = {
            "customers":
                "SELECT COUNT(*) FROM core.customers",

            "staged":
                "SELECT COUNT(*) FROM staging.customers",

            "cleaned":
                "SELECT COUNT(*) FROM staging.cleaned_records",

            "issues":
                "SELECT COUNT(*) FROM staging.validation_issues",

            "rejected":
                "SELECT COUNT(*) FROM audit.rejected_records",

            "runs":
                "SELECT COUNT(*) FROM audit.pipeline_runs",

            "batches":
                "SELECT COUNT(*) FROM audit.ingestion_batches",
        }

        for name, query in queries.items():

            counts[name] = scalar(cur, query)

        cur.execute("""
            SELECT
                last_watermark,
                last_record_key,
                last_successful_run_id
            FROM audit.incremental_watermarks
            WHERE source_name = 'customers'
        """)

        counts["watermark"] = cur.fetchone()

    return counts


# ============================================================
# SYNTHETIC DATA PREPARATION
# ============================================================


def make_customer(customer_id, updated_at=T1, **changes):

    payload = {
        "customer_id": customer_id,
        "first_name": "Rahul",
        "last_name": "Shah",
        "email": f"phase16_smoke_{customer_id}@example.com",
        "phone": "9876543210",
        "gender": "Male",
        "date_of_birth": date(1995, 5, 20),
        "city": "Surat",
        "state": "Gujarat",
        "country": "India",
        "registration_date": date(2023, 1, 1),
        "status": "Active",
        "updated_at": updated_at,
    }

    payload.update(changes)

    return payload


def write_customer_csv(path, records, columns):

    with Path(path).open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns,
        )

        writer.writeheader()

        writer.writerows(records)


@contextmanager
def manager_transaction_overrides(
    manager,
    conn,
    source_file,
    report_dir,
):

    old_transaction = manager.database_transaction

    old_source = manager.SOURCE_FILE

    old_report_dir = manager.REPORTS_DIR

    @contextmanager
    def rollback_only_transaction():

        with conn.cursor() as cur:

            cur.execute(
                "SAVEPOINT phase16_orchestration_stage"
            )

            try:

                yield conn

            except BaseException:

                cur.execute(
                    "ROLLBACK TO SAVEPOINT "
                    "phase16_orchestration_stage"
                )

                cur.execute(
                    "RELEASE SAVEPOINT "
                    "phase16_orchestration_stage"
                )

                raise

            else:

                cur.execute(
                    "RELEASE SAVEPOINT "
                    "phase16_orchestration_stage"
                )

    manager.database_transaction = rollback_only_transaction

    manager.SOURCE_FILE = source_file

    manager.REPORTS_DIR = report_dir

    try:

        yield

    finally:

        manager.database_transaction = old_transaction

        manager.SOURCE_FILE = old_source

        manager.REPORTS_DIR = old_report_dir


def seed_smoke_watermark(conn):

    with conn.cursor() as cur:

        cur.execute("""
            INSERT INTO audit.pipeline_runs (
                pipeline_name,
                load_type,
                status,
                started_at,
                completed_at,
                duration_seconds
            )
            VALUES (
                'Phase 16 synthetic bootstrap',
                'Full',
                'Success',
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP,
                0
            )
            RETURNING run_id
        """)

        bootstrap_run = cur.fetchone()[0]

        cur.execute("""
            INSERT INTO audit.incremental_watermarks (
                source_name,
                watermark_column,
                last_watermark,
                last_record_key,
                last_successful_run_id
            )
            VALUES (
                'customers',
                'updated_at',
                %s,
                1,
                %s
            )
        """, (T0, bootstrap_run))


def check_incremental_result(
    checks,
    label,
    report,
    expected,
    advanced,
):

    fields = (
        "inserted_records",
        "updated_records",
        "unchanged_records",
        "rejected_records",
    )

    check(
        checks,
        label + " outcomes",
        tuple(report[key] for key in fields),
        expected,
    )

    check(
        checks,
        label + " watermark advancement",
        report["watermark_advanced"],
        advanced,
    )

    check(
        checks,
        label + " processed accounting",
        report["processed_records"],
        sum(expected),
    )


# ============================================================
# STAGE 3 — LIVE ISOLATED PIPELINE EXECUTION
# ============================================================


def run_isolated_smoke():

    from src.incremental import (
        incremental_manager as manager,
    )

    from src.incremental.upsert_engine import (
        CUSTOMER_COLUMNS,
    )

    checks = []

    outputs = {}

    conn = connect_isolated()

    try:

        check_test_guard(conn)

        with conn.cursor() as cur:

            cur.execute(
                "SELECT pg_try_advisory_xact_lock(16010, 3)"
            )

            require(
                cur.fetchone()[0],
                "Another Package 10C smoke run is active",
            )

        before = empty_schema_snapshot(conn)

        require(
            not any(before.values()),
            "Test database contains data; refusing to run",
        )

        check(
            checks,
            "Isolated schema starts empty",
            not any(before.values()),
            True,
        )

        seed_smoke_watermark(conn)

        with tempfile.TemporaryDirectory(
            prefix="phase16_orchestration_",
        ) as directory:

            directory = Path(directory)

            source_file = directory / "customers.csv"

            temp_reports = directory / "reports"

            with manager_transaction_overrides(
                manager,
                conn,
                source_file,
                temp_reports,
            ):

                # --------------------------------------------
                # INITIAL INCREMENTAL LOAD
                # --------------------------------------------

                customer1 = make_customer(1)

                customer2 = make_customer(2)

                duplicate = make_customer(
                    3,
                    email=customer1["email"],
                )

                write_customer_csv(
                    source_file,
                    [
                        customer1,
                        customer2,
                        duplicate,
                    ],
                    CUSTOMER_COLUMNS,
                )

                outputs["initial_load"] = first = (
                    manager.run_incremental()
                )

                check_incremental_result(
                    checks,
                    "Initial load",
                    first,
                    (2, 0, 0, 1),
                    True,
                )

                check(
                    checks,
                    "Initial duplicate rejected",
                    first["core_customers_after"],
                    2,
                )

                check(
                    checks,
                    "Initial watermark includes "
                    "rejected input boundary",
                    first["final_watermark"]["last_record_key"],
                    3,
                )

                ensure_checks(checks)

                # --------------------------------------------
                # REPEATED NON-REPLAY EXECUTION
                # --------------------------------------------

                outputs["no_change_run"] = unchanged = (
                    manager.run_incremental()
                )

                check(
                    checks,
                    "Repeated non-replay source",
                    unchanged["status"],
                    "No Changes",
                )

                check_incremental_result(
                    checks,
                    "Repeated non-replay source",
                    unchanged,
                    (0, 0, 0, 0),
                    False,
                )

                check(
                    checks,
                    "No-change run keeps watermark",
                    unchanged["final_watermark"],
                    first["final_watermark"],
                )

                ensure_checks(checks)

                # --------------------------------------------
                # UPDATE AND INSERT
                # --------------------------------------------

                updated1 = make_customer(
                    1,
                    T2,
                    status="Inactive",
                )

                customer4 = make_customer(4, T2)

                write_customer_csv(
                    source_file,
                    [
                        updated1,
                        customer2,
                        customer4,
                    ],
                    CUSTOMER_COLUMNS,
                )

                outputs["incremental_update"] = changed = (
                    manager.run_incremental()
                )

                check_incremental_result(
                    checks,
                    "Incremental update",
                    changed,
                    (1, 1, 0, 0),
                    True,
                )

                check(
                    checks,
                    "Incremental update watermark",
                    changed["final_watermark"]["last_record_key"],
                    4,
                )

                ensure_checks(checks)

                # --------------------------------------------
                # IDEMPOTENT REPLAY
                # --------------------------------------------

                outputs["replay"] = replay = (
                    manager.run_incremental(replay=True)
                )

                check_incremental_result(
                    checks,
                    "Idempotent replay",
                    replay,
                    (0, 0, 3, 0),
                    False,
                )

                check(
                    checks,
                    "Replay does not advance watermark",
                    replay["final_watermark"],
                    changed["final_watermark"],
                )

                ensure_checks(checks)

                # --------------------------------------------
                # CONTROLLED FAILURE AND ROLLBACK
                # --------------------------------------------

                write_customer_csv(
                    source_file,
                    [
                        make_customer(5, T3),
                        make_customer(6, T3),
                    ],
                    CUSTOMER_COLUMNS,
                )

                before_failure = smoke_snapshot(conn)

                original = manager.process_customer

                processed_before_failure = []

                def fail_after_first_record(*args, **kwargs):

                    outcome = original(*args, **kwargs)

                    processed_before_failure.append(outcome)

                    raise SimulatedStageFailure(
                        "Intentional failure after one "
                        "real processed row"
                    )

                expected_failure = False

                manager.process_customer = (
                    fail_after_first_record
                )

                try:

                    manager.run_incremental()

                except SimulatedStageFailure:

                    expected_failure = True

                finally:

                    manager.process_customer = original

                check(
                    checks,
                    "Intentional failure reached",
                    expected_failure,
                    True,
                )

                check(
                    checks,
                    "Real record processed before failure",
                    processed_before_failure,
                    ["Inserted"],
                )

                check(
                    checks,
                    "Failed stage rolled back all "
                    "table changes and watermark",
                    smoke_snapshot(conn),
                    before_failure,
                )

                outputs["intentional_failure"] = {
                    "expected_failure_observed":
                        expected_failure,

                    "outcomes_before_rollback":
                        processed_before_failure,

                    "rollback_verified":
                        smoke_snapshot(conn) == before_failure,
                }

                ensure_checks(checks)

                # --------------------------------------------
                # RETRY AFTER FAILURE
                # --------------------------------------------

                outputs["retry"] = retry = (
                    manager.run_incremental()
                )

                check_incremental_result(
                    checks,
                    "Retry after rollback",
                    retry,
                    (2, 0, 0, 0),
                    True,
                )

                check(
                    checks,
                    "Retry watermark",
                    retry["final_watermark"]["last_record_key"],
                    6,
                )

                ensure_checks(checks)

        # --------------------------------------------
        # FINAL SYNTHETIC DATA VERIFICATION
        # --------------------------------------------

        snapshot = smoke_snapshot(conn)

        expected_counts = {
            "customers": 5,
            "staged": 10,
            "cleaned": 10,
            "issues": 1,
            "rejected": 1,
            "runs": 5,
            "batches": 4,
        }

        for key, expected in expected_counts.items():

            check(
                checks,
                f"Smoke table accounting: {key}",
                snapshot[key],
                expected,
            )

        check(
            checks,
            "Final synthetic watermark",
            snapshot["watermark"][:2],
            (T3, 6),
        )

        check(
            checks,
            "Final synthetic watermark belongs to retry",
            snapshot["watermark"][2],
            retry["run_id"],
        )

        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    customer_id,
                    status
                FROM core.customers
                ORDER BY customer_id
            """)

            check(
                checks,
                "Core customer identity and updated status",
                cur.fetchall(),
                [
                    (1, "Inactive"),
                    (2, "Active"),
                    (4, "Active"),
                    (5, "Active"),
                    (6, "Active"),
                ],
            )

            cur.execute("""
                SELECT
                    COUNT(*),
                    SUM(records_processed),
                    SUM(records_accepted),
                    SUM(records_rejected),
                    SUM(records_inserted),
                    SUM(records_updated),
                    SUM(records_unchanged)

                FROM audit.pipeline_runs

                WHERE load_type = 'Incremental'
                    AND status = 'Success'
            """)

            check(
                checks,
                "Successful incremental run accounting",
                cur.fetchone(),
                (4, 10, 9, 1, 5, 1, 3),
            )

            cur.execute("""
                SELECT COUNT(*)

                FROM audit.ingestion_batches

                WHERE status = 'Success'

                    AND checkpoint->>'stage'
                        = 'completed'

                    AND checkpoint->>'staging_completed'
                        = 'true'

                    AND checkpoint->>'cleaning_completed'
                        = 'true'

                    AND checkpoint->>'validation_completed'
                        = 'true'

                    AND checkpoint->>'core_loading_completed'
                        = 'true'
            """)

            check(
                checks,
                "All stage checkpoints completed",
                cur.fetchone()[0],
                4,
            )

        ensure_checks(checks)

    finally:

        # Always discard synthetic data, even on failure.

        try:

            conn.rollback()

        finally:

            conn.close()

    # Verify persisted state using a separate connection.

    verification_conn = connect_isolated()

    try:

        check_test_guard(verification_conn)

        after = empty_schema_snapshot(verification_conn)

        check(
            checks,
            "Independent connection confirms "
            "test schema restored",
            after,
            before,
        )

        ensure_checks(checks)

    finally:

        try:

            verification_conn.rollback()

        finally:

            verification_conn.close()

    return {
        "database": TEST_DB,

        "transaction_mode": (
            "Real PostgreSQL transaction with stage "
            "savepoints; outer rollback"
        ),

        "scope": (
            "Customer CSV incremental pipeline through "
            "extraction, staging, cleaning, validation, "
            "core UPSERT, audit finalization, watermark, "
            "replay and retry"
        ),

        "fresh_full_load_rerun": False,

        "synthetic_table_rows_persisted": False,

        "sequence_values_may_advance": True,

        "production_database_accessed_by_smoke": False,

        "expected_failure_recovery": (
            "Savepoint rollback and fresh retry; "
            "persistent failure audit and checksum "
            "recovery verified in historical stage"
        ),

        "step_outputs": outputs,

        "synthetic_snapshot_before_final_rollback":
            snapshot,

        "checked_empty_tables": sorted(after),

        "checks": checks,

        "passed_checks": len(checks),

        "total_checks": len(checks),
    }


# ============================================================
# CENTRALIZED PIPELINE EXECUTION
# ============================================================


def build_steps(mode):

    if mode == "final":

        return [
            (
                "Previously completed testing "
                "and benchmark evidence",
                read_project_evidence,
            ),
            (
                "Live read-only historical "
                "production verification",
                verify_full_history,
            ),
            (
                "Fresh isolated end-to-end "
                "incremental smoke",
                run_isolated_smoke,
            ),
        ]

    if mode == "verify":

        return [
            (
                "Live read-only historical "
                "production verification",
                verify_full_history,
            ),
        ]

    if mode == "smoke":

        return [
            (
                "Fresh isolated end-to-end "
                "incremental smoke",
                run_isolated_smoke,
            ),
        ]

    raise ValueError(
        f"Unsupported mode: {mode}"
    )


def run_orchestration(mode="final", report_dir=REPORT_DIR):

    started_at = utc_now()

    started = time.perf_counter()

    steps = execute_steps(
        build_steps(mode)
    )

    passed = sum(
        stage["status"] == "Passed"
        for stage in steps
    )

    failed = sum(
        stage["status"] == "Failed"
        for stage in steps
    )

    skipped = sum(
        stage["status"] == "Skipped"
        for stage in steps
    )

    report = {
        "phase": 16,
        "package": "10C",
        "exercises": [135, 136],
        "mode": mode,

        "status": (
            "Passed"
            if failed == 0 and skipped == 0
            else "Failed"
        ),

        "started_at": started_at,

        "completed_at": utc_now(),

        "execution_seconds": round(
            time.perf_counter() - started,
            4,
        ),

        "total_stages": len(steps),
        "passed_stages": passed,
        "failed_stages": failed,
        "skipped_stages": skipped,

        "full_pipeline_rerun": False,

        "production_access_policy": (
            "Read-only verification; no production write mode"
        ),

        "smoke_data_policy": (
            "Dedicated marked test database; "
            "outer transaction rollback"
        ),

        "scope_limitations": [
            "Full 10-million-record historical execution "
            "is verified, not re-executed.",

            "A fresh end-to-end run executes the "
            "existing customer incremental pipeline.",

            "The current full-load and reconciliation "
            "managers are tied to historical run 5.",

            "The smoke intentionally rolls back synthetic "
            "rows; test sequences may advance.",

            "Historical full-run throughput is elapsed "
            "audit timing, not active processing throughput.",
        ],

        "stages": steps,
    }

    filename = (
        "pipeline_verification_report.json"
        if mode == "final"
        else f"pipeline_{mode}_report.json"
    )

    path = write_json(
        Path(report_dir) / filename,
        report,
    )

    print("\n" + "=" * 80)
    print("PIPELINE ORCHESTRATION AND VERIFICATION SUMMARY")
    print("=" * 80)

    for stage in steps:

        print(
            f"{stage['status']:8} | {stage['stage']}"
        )

    print(
        f"Stages passed: {passed}/{len(steps)}"
    )

    print(f"Failed stages: {failed}")

    print(f"Skipped stages: {skipped}")

    for stage in steps:

        details = stage.get("details") or {}

        if "combined_passed_tests" in details:

            print(
                "Combined pytest evidence: "
                f"{details['combined_passed_tests']}"
            )

        if "total_core_records" in details:

            print(
                "Verified production core records: "
                f"{details['total_core_records']:,}"
            )

            print(
                "Live historical checks: "
                f"{details['passed_checks']}/"
                f"{details['total_checks']}"
            )

        elif "passed_checks" in details:

            print(
                "Isolated smoke checks: "
                f"{details['passed_checks']}/"
                f"{details['total_checks']}"
            )

    print("Full 10-million-record rerun: Disabled")

    print(f"Status: {report['status']}")

    print(f"Report: {path}")

    return report


def main():

    parser = argparse.ArgumentParser(
        description="Phase 16 final pipeline orchestration",
    )

    parser.add_argument(
        "--mode",
        choices=("final", "verify", "smoke"),
        default="final",
    )

    args = parser.parse_args()

    report = run_orchestration(args.mode)

    return (
        0
        if report["status"] == "Passed"
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())