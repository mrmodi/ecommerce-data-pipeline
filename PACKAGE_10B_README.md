# Phase 16 — Package 10B (Exercises 132–134)

Extract these new files into the repository root, preserving the folder structure.
No existing production Python/SQL code needs to be replaced.

## Prerequisites

- Activate the existing Python virtual environment with pytest and psycopg2 installed.
- PostgreSQL is running on localhost:5432; PostgreSQL user is postgres.
- pg_dump, createdb and psql are available in PATH.
- You have already completed the real ecommerce_db database and Phase 13 schema.

## 1. Create the dedicated test database once

In PowerShell from the project root:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_phase16_test_database.ps1

Enter the PostgreSQL password when prompted. It is not printed or saved in the repository.

The script exports schema definitions only from ecommerce_db, creates a new empty
ecommerce_phase16_test database, and restores the core, staging and audit schemas
there. It never drops a database and never copies production table data.
If the setup already succeeded, do not run setup again; proceed to tests.

## 2. Run the package

    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_package_10b_tests.ps1

The runner verifies that no tests failed or were skipped. The XML evidence report
is saved to reports/testing/package_10b_junit.xml.

All SQL write tests require the exact test database name and a special readiness
marker. Every test checks that the core tables are empty before writing, and
fixtures roll back their test transactions. The transaction context test creates
a uniquely named probe table in the test database and drops it afterward.
The incremental manager uses a temporary synthetic CSV and temporary report
directory; nothing is written to the project's production data or benchmark reports.

## 3. Acceptance criteria

- Run the new test suite with no failures, errors or skips.
- Actual reconciliation SQL processes 14 synthetic orders, verifies payment/refund
  classifications, settlement deadlines, component and overall statuses,
  discrepancy codes, invalid and cumulative excess refunds, aggregate totals,
  missing/mismatched items, join fanout protection and duplicate-run prevention.
- PostgreSQL connection, transaction commit/rollback, constraints, COPY and
  pipeline audit counters are verified.
- Composite watermark, invalid boundaries, UPSERT versions, repeated/replayed
  incremental processing and duplicate rejection are verified.

The financial manager validates historical constants in unit tests; the
synthetic test separately invokes the actual existing reconciliation SQL.
Version 2 includes explicit expected results reviewed against the supplied
16_financial_reconciliation.sql. The suite contains 52 pytest cases; the SQL
integration case checks 14 synthetic order scenarios. Python syntax and expected
fixture aggregates were checked, but PostgreSQL execution must be performed in
your local environment before declaring the package completed. If you already
created the marked test database using version 1, do not repeat setup; replace
only tests/test_phase16_package10b.py and run the existing test runner.

Keep the existing test database for subsequent Phase 16 exercises. Do not
delete or modify ecommerce_db. Do not commit any database dump or credentials.
