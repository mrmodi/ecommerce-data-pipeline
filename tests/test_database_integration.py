"""Phase 16, Package 10B: reconciliation, PostgreSQL and incremental tests.

Database tests require the explicitly provisioned, marked test database.
They never use production environment settings.
"""
import csv
import json
import os
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal

from psycopg2 import errors, sql
from psycopg2.extras import RealDictCursor
import pytest

from src.database import audit, connection
from src.database.bulk_loader import bulk_copy, serialize_csv_value
from src.database.transaction import database_transaction
from src.incremental import incremental_manager as incremental
from src.incremental.incremental_extractor import extract_customers
from src.incremental.upsert_engine import CUSTOMER_COLUMNS, upsert_customer
from src.incremental.watermark_manager import (
    advance_watermark, get_watermark, is_incremental_record,
)
from src.reconciliation import reconciliation_manager as reconciliation

TEST_DB = "ecommerce_phase16_test"
GUARD = "phase16-package10b-isolated-v1"
T0 = datetime(2024, 1, 1, 10, 0)
T1 = T0 + timedelta(days=1)
T2 = T1 + timedelta(days=1)


@pytest.fixture(autouse=True)
def prevent_unconfigured_database_access(monkeypatch):
    """Never allow a test in this module to fall back to the project .env."""
    def blocked():
        raise RuntimeError("Database access outside the dedicated test fixture is blocked")

    monkeypatch.setattr(connection, "get_environment_config", blocked)


@pytest.fixture
def isolated_database(monkeypatch):
    """Redirect the production connection helper only after a safety check."""
    explicit_name = os.environ.get("PHASE16_TEST_DB")
    if not explicit_name:
        pytest.skip("Use scripts/run_integration_tests.ps1 for database tests")
    if explicit_name != TEST_DB:
        pytest.fail("Refusing to operate outside the dedicated Phase 16 test DB")
    required = ["PHASE16_TEST_HOST", "PHASE16_TEST_PORT",
                "PHASE16_TEST_USER", "PHASE16_TEST_PASSWORD"]
    if any(key not in os.environ for key in required):
        pytest.fail("Incomplete dedicated test database configuration")
    config = {
        "DB_HOST": os.environ[required[0]],
        "DB_PORT": int(os.environ[required[1]]),
        "DB_USER": os.environ[required[2]],
        "DB_PASSWORD": os.environ[required[3]],
        "DB_NAME": TEST_DB,
    }
    # The production helper has no chance to read the normal .env.
    monkeypatch.setattr(connection, "get_environment_config", lambda: config)
    conn = connection.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == TEST_DB
            cur.execute("SELECT token FROM public.package_10b_guard")
            assert cur.fetchall() == [(GUARD,)]
            # The original dataset must never be present in the test instance.
            for schema, tables in (
                ("core", ("customers", "products", "orders", "order_items", "payments")),
                ("staging", ("customers", "products", "orders", "order_items",
                             "payments", "cleaned_records", "validation_issues")),
                ("audit", ("pipeline_runs", "ingestion_batches", "reconciliation",
                           "rejected_records", "incremental_watermarks")),
            ):
                for table in tables:
                    cur.execute(sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(
                        sql.Identifier(schema, table)
                    ))
                    assert cur.fetchone() == (False,), f"Test DB is not empty: {schema}.{table}"
    finally:
        conn.close()
    return config


@pytest.fixture
def db(isolated_database):
    """Real PostgreSQL transaction, always rolled back after each test."""
    conn = connection.get_connection()
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def cur(db):
    with db.cursor(cursor_factory=RealDictCursor) as cursor:
        yield cursor


@pytest.fixture
def transaction_in_test(db, monkeypatch):
    """Keep production manager statements in the test's rollback boundary."""
    @contextmanager
    def transaction():
        yield db

    monkeypatch.setattr(incremental, "database_transaction", transaction)
    monkeypatch.setattr(audit, "database_transaction", transaction)


def scalar(cursor, query, params=None):
    cursor.execute(query, params)
    row = cursor.fetchone()
    if isinstance(row, dict):
        return next(iter(row.values()))
    return row[0]


def customer(customer_id=1, updated_at=T1, **changes):
    payload = {
        "customer_id": customer_id,
        "first_name": "Rahul",
        "last_name": "Shah",
        "email": f"phase16_{customer_id}@example.com",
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


def write_customers(path, records):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CUSTOMER_COLUMNS)
        writer.writeheader()
        writer.writerows(records)
    return path


def seed_watermark(cur):
    cur.execute("""
        INSERT INTO audit.pipeline_runs (pipeline_name, load_type, status,
            started_at, completed_at, duration_seconds)
        VALUES ('Package 10B fixture', 'Full', 'Success',
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0)
        RETURNING run_id
    """)
    run_id = cur.fetchone()["run_id"]
    cur.execute("""
        INSERT INTO audit.incremental_watermarks
            (source_name, watermark_column, last_watermark,
             last_record_key, last_successful_run_id)
        VALUES ('customers', 'updated_at', %s, 1, %s)
    """, (T0, run_id))
    return run_id


# Exercise 132 — Reconciliation manager checks

@pytest.fixture
def full_run_totals():
    return {
        "reconciled_orders": 1966457,
        "successful_payment_amount": Decimal("171925141041.88"),
        "successful_refund_amount": Decimal("16467767252.86"),
        "net_payment_amount": Decimal("155457373789.02"),
        "total_items": 4806314,
        "total_payment_transactions": 2156771,
        "total_refund_transactions": 172848,
    }


def test_reconciliation_expected_totals(full_run_totals):
    result = reconciliation.verify_financial_totals(full_run_totals)
    assert set(result) == set(full_run_totals)
    assert all(entry["status"] == "Passed" for entry in result.values())
    assert all(entry["actual"] == entry["expected"] for entry in result.values())


@pytest.mark.parametrize("field", [
    "reconciled_orders", "successful_payment_amount",
    "successful_refund_amount", "net_payment_amount", "total_items",
    "total_payment_transactions", "total_refund_transactions",
])
def test_reconciliation_mismatched_totals_fail(full_run_totals, field):
    full_run_totals[field] += 1
    with pytest.raises(RuntimeError, match=field):
        reconciliation.verify_financial_totals(full_run_totals)


@pytest.mark.parametrize("value,expected", [
    (Decimal("12.30"), "12.30"),
    (date(2024, 1, 1), "2024-01-01"),
    (T0, "2024-01-01T10:00:00"),
])
def test_reconciliation_json_serializer(value, expected):
    assert reconciliation.serialize_json(value) == expected


def test_reconciliation_unsupported_serialization():
    with pytest.raises(TypeError, match="Unsupported JSON type"):
        reconciliation.serialize_json(object())


def test_reconciliation_wrong_run_rejected():
    with pytest.raises(ValueError, match="pipeline run 5"):
        reconciliation.run_reconciliation(6)


def test_reconciliation_report_written_to_temp(monkeypatch, tmp_path):
    monkeypatch.setattr(reconciliation, "REPORTS_DIR", tmp_path)
    report = {"run_id": 5, "amount": Decimal("100.25"), "date": T0}
    path = reconciliation.write_report(report)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "run_id": 5, "amount": "100.25", "date": T0.isoformat(),
    }
    assert not path.with_suffix(".tmp").exists()


def test_reconciliation_preconditions_wrong_count(cur):
    with pytest.raises(RuntimeError, match="Unexpected core order count"):
        reconciliation.verify_preconditions(cur, 5)


def seed_reconciliation(cur):
    # The existing SQL is configured for historical run ID 5.
    # This is a wholly synthetic run inside the dedicated test database.
    cur.execute("""
        INSERT INTO audit.pipeline_runs
            (run_id, pipeline_name, load_type, status)
        OVERRIDING SYSTEM VALUE
        VALUES (5, 'Package 10B synthetic reconciliation', 'Full', 'Running')
    """)
    assert upsert_customer(cur, customer()) == "Inserted"
    cur.execute("""
        INSERT INTO core.products
            (product_id, sku, product_name, category, cost_price, selling_price)
        VALUES (1, 'P16-TEST-1', 'Test product', 'Test', 60, 100)
    """)
    # Relative date is evaluated by PostgreSQL in the source timezone.
    # This keeps the within-deadline fixture valid in future reruns.
    recent = scalar(cur, """
        SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Kolkata') - INTERVAL '1 day'
    """)
    # Each case has explicitly chosen values, independent of the SQL calculation.
    # Format: order ID, status, item amounts, (status, amount) payments,
    # (status, amount) refunds, order timestamp.
    scenarios = [
        (1, "Delivered", [100], [("Success", 100)], [], T0),
        (2, "Delivered", [100], [("Success", 60)], [], T0),
        (3, "Delivered", [100], [("Success", 120)], [], T0),
        (4, "Delivered", [100], [], [], T0),
        (5, "Cancelled", [100], [("Success", 100)], [("Success", 100)], T0),
        (6, "Cancelled", [100], [("Success", 100)], [], T0),
        (7, "Returned", [100], [("Success", 100)], [("Success", 30)], T0),
        (8, "Delivered", [100], [("Success", 100)],
         [("Success", 60), ("Success", 60)], T0),
        (9, "Delivered", [100], [("Success", 100)], [("Pending", 50)], T0),
        (10, "Delivered", [], [("Success", 100)], [], T0),
        (11, "Delivered", [90], [("Success", 100)], [], T0),
        (12, "Confirmed", [100], [], [], recent),
        (13, "Delivered", [100], [("Success", 100)], [("Success", 120)], T0),
        (14, "Delivered", [50, 50],
         [("Success", 40), ("Success", 60), ("Failed", 100)], [], T0),
    ]
    for order_id, status, items, payments, refunds, order_date in scenarios:
        delivered = status in ("Delivered", "Returned")
        shipped_at = order_date + timedelta(hours=1) if delivered else None
        delivered_at = order_date + timedelta(hours=2) if delivered else None
        updated_at = delivered_at or order_date
        cur.execute("""
            INSERT INTO core.orders
            (order_id, customer_id, order_date, order_status,
             subtotal, total_amount, shipping_city, shipping_state,
             shipping_pincode, shipped_at, delivered_at, updated_at)
            VALUES (%s, 1, %s, %s, 100, 100, 'Surat', 'Gujarat',
                '395001', %s, %s, %s)
        """, (order_id, order_date, status, shipped_at,
              delivered_at, updated_at))
        for item_number, amount in enumerate(items, start=1):
            cur.execute("""
                INSERT INTO core.order_items
                    (item_id, order_id, product_id, quantity, unit_price,
                     subtotal, total_amount, created_at, updated_at)
                VALUES (%s, %s, 1, 1, %s, %s, %s, %s, %s)
            """, (order_id * 10 + item_number, order_id,
                  amount, amount, amount, order_date, order_date))
        for number, (payment_status, amount) in enumerate(payments, start=1):
            payment_id = order_id * 100 + number
            cur.execute("""
                INSERT INTO core.payments
                (payment_id, order_id, transaction_id, payment_amount,
                 payment_method, payment_status, transaction_type, failure_reason,
                 payment_gateway, payment_date, created_at, updated_at)
                VALUES (%s, %s, %s, %s, 'UPI', %s, 'Payment', %s,
                        'Razorpay', %s, %s, %s)
            """, (payment_id, order_id, f"P16-PAY-{payment_id}", amount,
                  payment_status, "Test payment failure" if payment_status == "Failed" else None,
                  order_date, order_date, order_date))
        for number, (refund_status, amount) in enumerate(refunds, start=1):
            refund_id = order_id * 100 + 50 + number
            refund_date = order_date + timedelta(hours=3)
            cur.execute("""
                INSERT INTO core.payments
                (payment_id, order_id, transaction_id, payment_amount,
                 payment_method, payment_status, transaction_type,
                 payment_gateway, payment_date, original_payment_id,
                 created_at, updated_at)
                VALUES (%s, %s, %s, %s, 'UPI', %s, 'Refund',
                        'Razorpay', %s, %s, %s, %s)
            """, (refund_id, order_id, f"P16-REF-{refund_id}", amount,
                  refund_status, refund_date, order_id * 100 + 1,
                  refund_date, refund_date))
    return scenarios


def test_real_reconciliation_sql(cur, monkeypatch):
    scenarios = seed_reconciliation(cur)
    monkeypatch.setattr(reconciliation, "EXPECTED_ORDERS", len(scenarios))
    reconciliation.verify_preconditions(cur, 5)
    assert reconciliation.execute_reconciliation(cur) == len(scenarios)
    summary = reconciliation.get_financial_summary(cur, 5)

    # Independent expected totals for all 14 deliberately constructed orders.
    expected_summary = {
        "reconciled_orders": 14,
        "total_order_amount": Decimal("1400"),
        "total_expected_payment": Decimal("1100"),
        "successful_payment_amount": Decimal("1180"),
        "successful_refund_amount": Decimal("370"),
        "net_payment_amount": Decimal("810"),
        "net_payment_difference": Decimal("290"),
        "total_underpayment": Decimal("480"),
        "total_overpayment": Decimal("190"),
        "outstanding_refund_amount": Decimal("170"),
        "invalid_refund_count": 1,
        "excess_refund_amount": Decimal("40"),
        "total_discrepancies": 13,
        "total_items": 14,
        "total_payment_transactions": 14,
        "total_refund_transactions": 6,
    }
    for key, expected in expected_summary.items():
        assert summary[key] == expected, key

    cur.execute("""
        SELECT order_id, payment_classification, refund_classification,
               item_reconciliation_status, payment_reconciliation_status,
               refund_reconciliation_status, reconciliation_status,
               settlement_status, severity, payment_difference,
               invalid_refund_count, excess_refund_amount,
               item_count, payment_count, refund_count, failed_payment_count,
               successful_payment_amount, successful_refund_amount, net_payment_amount,
               discrepancy_details, discrepancy_count, metadata
        FROM audit.reconciliation
        WHERE run_id = 5 AND reconciliation_version = '1.0.0'
        ORDER BY order_id
    """)
    rows = {row["order_id"]: row for row in cur.fetchall()}

    # Each expectation is derived from the business scenario, not copied
    # from the output of the reconciliation SQL.
    # Payment classification, refund classification, overall, settlement,
    # severity, signed payment difference, discrepancy codes.
    expected = {
        1: ("Fully Paid", "No Refund", "Matched", "Settled", "None", 0, []),
        2: ("Partially Paid", "No Refund", "Mismatch", "Overdue", "Error", 40,
            ["PAYMENT_MISMATCH"]),
        3: ("Overpaid", "No Refund", "Mismatch", "Overdue", "Error", -20,
            ["PAYMENT_MISMATCH"]),
        4: ("Unpaid", "No Refund", "Mismatch", "Overdue", "Error", 100,
            ["PAYMENT_MISMATCH"]),
        5: ("No Payment Required", "Fully Refunded", "Matched", "Not Applicable", "None", 0, []),
        6: ("Refund Outstanding", "No Refund", "Mismatch", "Overdue", "Error", -100,
            ["PAYMENT_MISMATCH"]),
        7: ("Refund Outstanding", "Partially Refunded", "Mismatch", "Overdue", "Error", -70,
            ["PAYMENT_MISMATCH"]),
        8: ("Excess Refund", "Excess Refund", "Mismatch", "Overdue", "Critical", 120,
            ["PAYMENT_MISMATCH", "EXCESS_REFUND"]),
        9: ("Fully Paid", "Pending Refund", "Pending", "Settled", "None", 0, []),
        10: ("Fully Paid", "No Refund", "Mismatch", "Settled", "Error", 0,
             ["MISSING_ORDER_ITEMS"]),
        11: ("Fully Paid", "No Refund", "Mismatch", "Settled", "Error", 0,
             ["SUBTOTAL_MISMATCH", "ORDER_TOTAL_MISMATCH"]),
        12: ("Unpaid", "No Refund", "Pending", "Within Deadline", "None", 100, []),
        13: ("Excess Refund", "Excess Refund", "Mismatch", "Overdue", "Critical", 120,
             ["PAYMENT_MISMATCH", "INVALID_REFUND", "EXCESS_REFUND"]),
        14: ("Fully Paid", "No Refund", "Matched", "Settled", "None", 0, []),
    }
    assert set(rows) == set(expected)
    fields = ("payment_classification", "refund_classification", "reconciliation_status",
              "settlement_status", "severity", "payment_difference")
    for order_id, case in expected.items():
        row = rows[order_id]
        assert tuple(row[field] for field in fields) == case[:6], f"Order {order_id}"
        assert [detail["code"] for detail in row["discrepancy_details"]] == case[6]
        assert row["discrepancy_count"] == len(case[6])
        assert row["metadata"]["evaluation_scope"] == "Accepted core records only"
        assert row["metadata"]["known_quarantined_children"] is False

    # Check specific component branches independently.
    assert rows[8]["invalid_refund_count"] == 0
    assert rows[8]["excess_refund_amount"] == Decimal("20")
    assert rows[13]["invalid_refund_count"] == 1
    assert rows[13]["excess_refund_amount"] == Decimal("20")
    assert rows[8]["refund_reconciliation_status"] == "Mismatch"
    assert rows[13]["refund_reconciliation_status"] == "Mismatch"
    assert rows[9]["refund_reconciliation_status"] == "Pending"
    assert rows[9]["successful_refund_amount"] == Decimal("0")
    assert rows[10]["item_reconciliation_status"] == "Mismatch"
    assert rows[10]["item_count"] == 0
    assert rows[11]["item_reconciliation_status"] == "Mismatch"
    assert rows[12]["payment_reconciliation_status"] == "Pending"

    # Two items and three payments (one failure) must not cause join fanout.
    assert rows[14]["item_count"] == 2
    assert rows[14]["payment_count"] == 3
    assert rows[14]["failed_payment_count"] == 1
    assert rows[14]["successful_payment_amount"] == Decimal("100")
    assert rows[14]["net_payment_amount"] == Decimal("100")

    # Do not allow accidental duplicate reconciliation.
    with pytest.raises(RuntimeError, match="Reconciliation records already exist"):
        reconciliation.verify_preconditions(cur, 5)


# Exercise 133 — Real PostgreSQL integration

def test_database_connection(isolated_database):
    assert connection.check_database_connection() is True


def test_transaction_commit_rollback_and_close(isolated_database):
    # Probe table is exclusively in the isolated test database.
    # Use the real transaction context, with reads through a new connection.
    import uuid
    name = "phase16_probe_" + uuid.uuid4().hex
    relation = sql.Identifier("public", name)
    try:
        with database_transaction() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql.SQL("CREATE TABLE {} (id INTEGER PRIMARY KEY)").format(relation))
                cursor.execute(sql.SQL("INSERT INTO {} VALUES (1)").format(relation))
        assert conn.closed
        with pytest.raises(RuntimeError, match="simulated rollback"):
            with database_transaction() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql.SQL("INSERT INTO {} VALUES (2)").format(relation))
                raise RuntimeError("simulated rollback")
        assert conn.closed
        with database_transaction() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql.SQL("SELECT id FROM {} ORDER BY id").format(relation))
                assert cursor.fetchall() == [(1,)]
    finally:
        with database_transaction() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(relation))


@pytest.mark.parametrize("value,expected", [
    (None, r"\N"), ("", '""'), (123, '"123"'),
    ('a"b', '"a""b"'), (r"\N", '"\\N"'),
])
def test_copy_serialization(value, expected):
    assert serialize_csv_value(value) == expected


def test_copy_preserves_postgres_values(db, cur):
    cur.execute("CREATE TEMP TABLE phase16_copy (id INTEGER PRIMARY KEY, value TEXT)")
    records = [(1, None), (2, ""), (3, r"\N"), (4, 'a,b"c'), (5, "line1\nline2")]
    assert bulk_copy(db, "pg_temp", "phase16_copy", ["id", "value"], records) == 5
    cur.execute("SELECT id, value FROM phase16_copy ORDER BY id")
    assert [tuple(row.values()) for row in cur.fetchall()] == records


def test_copy_empty_returns_zero(db):
    assert bulk_copy(db, "pg_temp", "not_created", ["id"], []) == 0


def test_copy_arity_mismatch(db):
    with pytest.raises(ValueError, match="Record length"):
        bulk_copy(db, "pg_temp", "not_created", ["id"], [(1, 2)])


def test_copy_invalid_integer_rolls_back(db, cur):
    cur.execute("CREATE TEMP TABLE phase16_bad_copy (id INTEGER PRIMARY KEY)")
    cur.execute("SAVEPOINT bad_copy")
    with pytest.raises(errors.InvalidTextRepresentation):
        bulk_copy(db, "pg_temp", "phase16_bad_copy", ["id"], [(1,), ("bad",)])
    cur.execute("ROLLBACK TO SAVEPOINT bad_copy")
    assert scalar(cur, "SELECT COUNT(*) FROM phase16_bad_copy") == 0


def test_primary_key_enforced(cur):
    assert upsert_customer(cur, customer()) == "Inserted"
    with pytest.raises(errors.UniqueViolation):
        cur.execute("""
            INSERT INTO core.customers
                (customer_id, first_name, registration_date)
            VALUES (1, 'Test', '2023-01-01')
        """)


def test_unique_email_enforced(cur):
    assert upsert_customer(cur, customer()) == "Inserted"
    with pytest.raises(errors.UniqueViolation):
        upsert_customer(cur, customer(2, email=customer()["email"]))


def test_customer_status_check_enforced(cur):
    with pytest.raises(errors.CheckViolation):
        upsert_customer(cur, customer(status="Unknown"))


def test_core_foreign_key_enforced(cur):
    with pytest.raises(errors.ForeignKeyViolation):
        cur.execute("""
            INSERT INTO core.orders
                (order_id, customer_id, order_date, subtotal, total_amount,
                 shipping_city, shipping_state, shipping_pincode)
            VALUES (1, 999, %s, 100, 100, 'Surat', 'Gujarat', '395001')
        """, (T0,))


def test_audit_run_batch_accounting(cur, transaction_in_test):
    run_id = audit.start_pipeline_run(load_type="Incremental")
    batch_id = audit.start_batch(run_id, 1, "customers", "CSV",
                                 "phase16_test.csv", 2, 1, 2)
    counts = dict(records_extracted=2, records_staged=2, records_processed=2,
                  records_accepted=1, records_rejected=1, records_inserted=1)
    audit.finish_batch(batch_id, "Success", **counts)
    audit.finish_pipeline_run(run_id, "Success", **counts, total_batches=1,
                              successful_batches=1, failed_batches=0)
    cur.execute("""
        SELECT status, records_processed, records_accepted,
               records_rejected, records_inserted, total_batches
        FROM audit.pipeline_runs WHERE run_id = %s
    """, (run_id,))
    assert tuple(cur.fetchone().values()) == ("Success", 2, 1, 1, 1, 1)
    cur.execute("""
        SELECT status, records_processed, records_accepted,
               records_rejected, records_inserted
        FROM audit.ingestion_batches WHERE batch_id = %s
    """, (batch_id,))
    assert tuple(cur.fetchone().values()) == ("Success", 2, 1, 1, 1)


def test_audit_invalid_final_status():
    with pytest.raises(ValueError, match="Invalid final batch status"):
        audit.finish_batch(1, "Running")
    with pytest.raises(ValueError, match="Invalid final pipeline status"):
        audit.finish_pipeline_run(1, "Running")


# Exercise 134 — Incremental extraction, UPSERT, watermark, replay

@pytest.mark.parametrize("timestamp,key,expected", [
    (T0 - timedelta(seconds=1), 999, False),
    (T0, 1, False), (T0, 0, False), (T0, 2, True), (T1, 1, True),
])
def test_composite_watermark(timestamp, key, expected):
    assert is_incremental_record(timestamp, key, {
        "last_watermark": T0, "last_record_key": 1,
    }) is expected


def test_incremental_extraction_sort_filter_and_replay(tmp_path):
    path = write_customers(tmp_path / "customers.csv", [
        customer(4, T2), customer(2, T0), customer(1, T0), customer(3, T1),
    ])
    watermark = {"last_watermark": T0, "last_record_key": 1}
    result = extract_customers(path, watermark)
    assert result["total_records"] == 4
    assert result["extracted_records"] == 3
    assert result["filtered_records"] == 1
    assert [r["customer_id"] for r in result["records"]] == [2, 3, 4]
    assert result["upper_watermark"] == {"updated_at": T2, "record_key": 4}
    replay = extract_customers(path, watermark, replay=True)
    assert [r["customer_id"] for r in replay["records"]] == [1, 2, 3, 4]
    assert replay["filtered_records"] == 0
    empty = extract_customers(path, {"last_watermark": T2, "last_record_key": 4})
    assert empty["extracted_records"] == 0 and empty["upper_watermark"] is None


@pytest.mark.parametrize("changes", [
    {"customer_id": 0}, {"customer_id": "bad"},
    {"updated_at": "not-a-date"}, {"updated_at": "2024-01-01T10:00:00+05:30"},
])
def test_invalid_extraction_boundary(tmp_path, changes):
    path = write_customers(tmp_path / "invalid.csv", [customer(**changes)])
    with pytest.raises(RuntimeError, match="Invalid extraction boundary at source row 1"):
        extract_customers(path, {"last_watermark": T0, "last_record_key": 1})


def test_upsert_insert_and_identical_replay(cur):
    record = customer()
    assert upsert_customer(cur, record) == "Inserted"
    assert upsert_customer(cur, record) == "Unchanged"
    assert scalar(cur, "SELECT COUNT(*) FROM core.customers") == 1


def test_upsert_newer_version_updates(cur):
    assert upsert_customer(cur, customer()) == "Inserted"
    assert upsert_customer(cur, customer(updated_at=T2, status="Inactive")) == "Updated"
    cur.execute("SELECT status, updated_at FROM core.customers WHERE customer_id = 1")
    assert tuple(cur.fetchone().values()) == ("Inactive", T2)


def test_upsert_older_version_cannot_overwrite(cur):
    assert upsert_customer(cur, customer(updated_at=T2, status="Inactive")) == "Inserted"
    assert upsert_customer(cur, customer(updated_at=T1)) == "Unchanged"
    assert scalar(cur, "SELECT status FROM core.customers WHERE customer_id = 1") == "Inactive"


def test_upsert_conflicting_same_version_rejected(cur):
    assert upsert_customer(cur, customer()) == "Inserted"
    with pytest.raises(ValueError, match="Conflicting customer version"):
        upsert_customer(cur, customer(status="Inactive"))
    assert scalar(cur, "SELECT status FROM core.customers WHERE customer_id = 1") == "Active"


def test_watermark_missing_fails(cur):
    with pytest.raises(RuntimeError, match="Watermark not initialized"):
        get_watermark(cur, "customers")


def test_watermark_advance_is_monotonic(cur):
    run_id = seed_watermark(cur)
    assert advance_watermark(cur, "customers", T0, 1, run_id) == 0
    assert advance_watermark(cur, "customers", T0, 2, run_id) == 1
    assert advance_watermark(cur, "customers", T0, 1, run_id) == 0
    assert advance_watermark(cur, "customers", T1, 1, run_id) == 1
    assert get_watermark(cur, "customers") == {
        "last_watermark": T1, "last_record_key": 1, "last_successful_run_id": run_id,
    }


def test_incremental_manager_load_and_replay(
    cur, transaction_in_test, monkeypatch, tmp_path
):
    """Real extraction, cleaning, validation, staging, UPSERT and auditing."""
    seed_watermark(cur)
    source_path = write_customers(tmp_path / "customers.csv", [customer(1), customer(2)])
    monkeypatch.setattr(incremental, "SOURCE_FILE", source_path)
    monkeypatch.setattr(incremental, "REPORTS_DIR", tmp_path / "reports")

    first = incremental.run_incremental()
    assert first["status"] == "Success"
    assert (first["inserted_records"], first["updated_records"],
            first["unchanged_records"], first["rejected_records"]) == (2, 0, 0, 0)
    assert first["watermark_advanced"] is True
    assert first["final_watermark"]["last_record_key"] == 2

    second = incremental.run_incremental()
    assert second["status"] == "No Changes"
    assert second["extracted_records"] == 0
    assert second["watermark_advanced"] is False

    write_customers(source_path, [customer(1, T2, status="Inactive"), customer(2)])
    third = incremental.run_incremental()
    assert third["updated_records"] == 1 and third["inserted_records"] == 0
    assert third["rejected_records"] == 0
    assert third["final_watermark"]["last_watermark"] == T2

    replay = incremental.run_incremental(replay=True)
    assert replay["unchanged_records"] == 2
    assert replay["inserted_records"] == replay["updated_records"] == replay["rejected_records"] == 0
    assert replay["watermark_advanced"] is False
    assert replay["final_watermark"] == third["final_watermark"]
    assert scalar(cur, "SELECT COUNT(*) FROM core.customers") == 2
    assert scalar(cur, "SELECT status FROM core.customers WHERE customer_id = 1") == "Inactive"
    assert scalar(cur, "SELECT COUNT(*) FROM audit.pipeline_runs WHERE load_type = 'Incremental' AND status = 'Success'") == 3
    assert (tmp_path / "reports" / "incremental").is_dir()


def test_incremental_manager_rejects_duplicate_email(
    cur, transaction_in_test, monkeypatch, tmp_path
):
    seed_watermark(cur)
    assert upsert_customer(cur, customer(1, T0)) == "Inserted"
    source_path = write_customers(tmp_path / "customers.csv", [
        customer(2, T2, email=customer()["email"]),
    ])
    monkeypatch.setattr(incremental, "SOURCE_FILE", source_path)
    monkeypatch.setattr(incremental, "REPORTS_DIR", tmp_path / "reports")
    result = incremental.run_incremental()
    assert result["rejected_records"] == 1
    assert result["inserted_records"] == 0
    assert scalar(cur, "SELECT COUNT(*) FROM core.customers") == 1
    assert scalar(cur, """
        SELECT COUNT(*) FROM audit.rejected_records
        WHERE record_key = '2' AND source_name = 'customers'
    """) == 1
    assert scalar(cur, """
        SELECT COUNT(*) FROM staging.validation_issues
        WHERE rule_code = 'DUPLICATE_UNIQUE_KEY'
    """) == 1


def test_incremental_manager_duplicate_id_fails_before_load(
    cur, transaction_in_test, monkeypatch, tmp_path
):
    seed_watermark(cur)
    path = write_customers(tmp_path / "duplicate.csv", [customer(2, T1), customer(2, T2)])
    monkeypatch.setattr(incremental, "SOURCE_FILE", path)
    monkeypatch.setattr(incremental, "REPORTS_DIR", tmp_path / "reports")
    with pytest.raises(RuntimeError, match="Duplicate customer IDs"):
        incremental.run_incremental()
    assert scalar(cur, "SELECT COUNT(*) FROM core.customers") == 0
    assert get_watermark(cur, "customers")["last_watermark"] == T0
