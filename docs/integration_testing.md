# Database Integration Testing

## Overview

The project includes automated integration tests for PostgreSQL connectivity, transaction management, financial reconciliation, incremental loading, watermark management and idempotent processing.

Integration tests execute against a dedicated test database rather than the production database.

## Test Database Setup

Ensure PostgreSQL is available and the existing project virtual environment is activated.

From the repository root, execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_test_database.ps1
```

The setup script creates an isolated PostgreSQL database named `ecommerce_phase16_test` and copies the production schema definitions without copying production records.

Database creation is required only once.

## Execute Integration Tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_integration_tests.ps1
```

The integration suite contains 52 automated test cases covering:

- Financial reconciliation and transaction classifications.
- PostgreSQL connectivity and constraints.
- Transaction commit and rollback.
- Bulk COPY serialization and loading.
- Incremental extraction and composite watermarks.
- UPSERT behavior and idempotent replay.
- Duplicate and conflicting record handling.

## Final Pipeline Verification

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_pipeline_verification.ps1
```

The verification workflow validates historical execution evidence, checks production data in a read-only transaction and executes an isolated incremental pipeline.

## Test Evidence

| Report | Description |
|---|---|
| `reports/testing/unit_test_results.xml` | Unit test execution results |
| `reports/testing/database_integration_test_results.xml` | PostgreSQL integration test results |
| `reports/testing/orchestration_test_results.xml` | Pipeline orchestration unit tests |
| `reports/testing/coverage.json` | Scoped unit test coverage |
| `reports/testing/pipeline_verification_report.json` | Consolidated pipeline verification |

## Database Safety

- Production data is not modified during testing.
- Integration tests use isolated synthetic records.
- Synthetic table changes are rolled back.
- Test database sequence values may advance despite transaction rollback.
- The historical 10-million-record full load is verified rather than repeated.

## Verified Results

The completed testing workflow recorded 447 passing automated tests, 43 historical database verification checks and 39 isolated incremental workflow checks.