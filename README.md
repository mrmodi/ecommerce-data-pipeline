# E-commerce Data Engineering Pipeline

An end-to-end batch data engineering project that ingests, cleans, validates and reconciles **10 million synthetic e-commerce source records** into a relational PostgreSQL database. The pipeline combines file-based and paginated REST API ingestion with data quality controls, financial reconciliation, incremental updates, failure recovery and SQL business analytics.

The project was implemented and evaluated on a local Windows workstation using Python and PostgreSQL. Its purpose is to demonstrate practical data engineering decisions and verifiable results, rather than simply load a dataset.

## Results at a glance

| Metric | Observed result |
| --- | ---: |
| Records processed in the original full run | 10,000,000 |
| Accepted records | 9,697,561 (96.98%) |
| Rejected records | 302,439 (3.02%) |
| Successful full-run ingestion batches | 1,090 / 1,090 |
| Core records after incremental loading and correction | 9,698,111 |
| Referential integrity violations in final verification | 0 |
| Valid and ready core indexes | 25 |
| Automated pytest cases across three suites | 447 passed |
| Final historical database checks | 43 / 43 passed |
| Isolated incremental workflow checks | 39 / 39 passed |
| Consolidated performance report checks | 29 / 29 passed |

Counts are from the recorded full load (run 5) and subsequent verified customer updates and reprocessing. The full source count is not the same measure as the later count of persisted core rows.

## Architecture

```mermaid
flowchart LR
    A["CSV, JSON, JSONL & product REST API"] --> B["Python extraction & batch ingestion"]
    B --> C[("PostgreSQL staging")]
    C --> D["Cleaning & validation"]
    D --> E["Quality scoring & eligibility"]
    E --> F[("PostgreSQL core")]
    D --> G[("Audit & rejected records")]
    E --> G
    F --> H["Financial reconciliation"]
    H --> G
    F --> I["SQL business analytics"]
    G --> J["Monitoring & reports"]
```

The database separates raw and intermediate records from validated business entities and operational evidence. See the [system architecture](docs/architecture.md) for data flow, component boundaries and recovery behavior, and the [database ER diagram](docs/database_er_diagram.md) and [data dictionary](docs/data_dictionary.md) for the physical schema.

## Source data

All source data is synthetic. Customer and order attributes are generated for demonstration; the payment and refund records are not real financial transactions.

| Dataset | Source format | Original source rows |
| --- | --- | ---: |
| Customers | CSV | 500,000 |
| Products | JSON-backed paginated REST API | 100,000 |
| Orders | JSON | 2,000,000 |
| Order items | CSV | 5,000,000 |
| Payments and refunds | JSON Lines | 2,400,000 |
| **Total** | | **10,000,000** |

The data generation workflow deliberately introduces quality problems to demonstrate profiling, normalization, validation and rejection handling. The full raw datasets, virtual environment and local credentials are not intended to be committed to Git.

## Engineering features

- Chunked CSV extraction, JSON and JSONL parsing, and paginated API ingestion.
- PostgreSQL bulk loading using COPY, explicit transactions, rollback and batch-level audit counters.
- Data profiling and rule-based cleaning with field-level cleaning history.
- Completeness, uniqueness, validity and consistency checks; weighted quality scores and quality gates.
- Relational integrity and financial checks, including order-item totals, taxes, successful payments and refunds.
- Customer incremental extraction using a composite timestamp and record-key watermark.
- Idempotent UPSERT, stale-version protection, checksum-validated recovery and rejected-record correction/reprocessing.
- SQL analytics for revenue, customer spending and ranking, product/category performance, monthly sales, payment failures, refunds and operational quality monitoring.
- Isolated PostgreSQL integration tests and orchestration that verifies recorded historical evidence together with a fresh, rollback-only incremental smoke workflow.

## Database design

| Schema | Responsibility | Objects |
| --- | --- | --- |
| `staging` | Raw ingestion, cleaned candidates, validation issues and checkpoints | 8 tables, 1 view |
| `core` | Validated customers, products, orders, items and transactions | 5 tables |
| `audit` | Pipeline runs, batch lineage, rejection lifecycle, quality, reconciliation, watermarks and cleaning history | 7 tables |

Final verified core inventory:

| Table | Rows |
| --- | ---: |
| `core.customers` | 496,969 |
| `core.products` | 98,752 |
| `core.orders` | 1,966,457 |
| `core.order_items` | 4,806,314 |
| `core.payments` | 2,329,619 |
| **Total** | **9,698,111** |

The additional 550 retained customers beyond the original accepted count are 500 new incremental customers and 50 corrected/reprocessed customers. An additional 300 existing customers were updated without increasing row counts.

## Performance evaluation

The benchmarks were performed using isolated temporary tables or read-only historical audit analysis.

| Measurement | Result |
| --- | --- |
| Fastest loading method at 100,000 synthetic records | PostgreSQL COPY |
| Recommended database chunk size | 10,000 records |
| Median throughput of recommended chunk in the isolated loading benchmark | 101,619.64 records/s |
| Traced peak Python memory at recommended chunk | 5.629 MiB |
| Traced memory reduction compared with fastest tested chunk | 59.45% |
| Observed median index speedups | 1.64x–12,550.79x across five workloads |
| Full-run recorded elapsed time | 66,534.280 s (18 h 28 min 54 s) |
| Historical processed records / recorded run elapsed second | 150.30 records/s |
| Database size at measurement | 15.3403 GiB |

The index benchmark included five repetitions before and after indexing, default planner settings, separate index creation measurements and execution plans. All five queries returned matching results and used their test indexes. Index performance depends on query selectivity and data/cache conditions; these results are not general guarantees.

The full-run duration is historical elapsed audit time, not measured active processing time. Batch lifecycles overlap and share a completion timestamp, so active throughput and source-level bottlenecks cannot be established from those timestamps. The memory benchmark measures traced Python allocations, not total process or PostgreSQL server memory. Chunk selection used a project-specific 5% tolerance and a single memory measurement per configuration.

See [consolidated performance evidence](reports/benchmarks/consolidated_performance_report.md) for the detailed benchmark results and limitations.

## Repository layout

```text
ecommerce-data-pipeline/
|-- api/                     # Simulated product REST API
|-- data/                    # Local synthetic datasets and generated artifacts
|-- docs/                    # Design and operating documentation
|-- reports/                 # Benchmark, quality, reconciliation and test evidence
|-- scripts/                 # Data generation, test setup and verification
|   |-- data_generation/
|   |-- verification/
|   |-- setup_test_database.ps1
|   |-- run_integration_tests.ps1
|   `-- run_pipeline_verification.ps1
|-- sql/                     # Schema, constraints, validation and loading SQL
|   `-- analytics/           # Business and operational queries
|-- src/
|   |-- config/              # Paths, environment and validators
|   |-- database/            # Connections, transactions, audit and bulk COPY
|   |-- extraction/           # CSV, JSON, JSONL and REST extraction
|   |-- ingestion/            # Staging and batch management
|   |-- profiling/            # Source data profiling
|   |-- cleaning/             # Entity-specific cleaners and cleaning audit
|   |-- validation/           # Rule evaluation, quality scores and gates
|   |-- loading/              # Core loading
|   |-- reconciliation/       # Financial verification
|   |-- incremental/          # Watermarks, UPSERT, recovery and correction
|   |-- benchmarking/         # Database and Python benchmark tooling
|   |-- orchestration/        # Evidence and pipeline verification
|   `-- utils/
|-- tests/                   # Unit, integration and orchestration tests
|-- .env.example
|-- .gitignore
|-- pytest.ini
|-- requirements.txt
|-- requirements-dev.txt
`-- README.md
```

## Local setup

The recorded environment used Python 3.10.11 and PostgreSQL 18, with pandas, psycopg2, Faker, ijson, requests, FastAPI, Uvicorn, pytest and pytest-cov. Dependencies are pinned in the requirements files. PostgreSQL client tools (`psql`, `pg_dump`, `createdb`) must be available on PATH for the database scripts.

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Configure the local database connection in the untracked `.env`: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `APP_ENV`, `LOG_LEVEL` and `API_BASE_URL`. For the original historical environment, the database was named `ecommerce_db`. Use local credentials; never commit them.

See [configuration](docs/configuration.md) and the [environment contract](docs/environment_contract.md).

### Rebuilding the full dataset and database

The original pipeline was developed in ordered stages. The repository includes synthetic data generation scripts, the simulated API, schema definitions, validation and loading modules, and SQL for the historical full run. Start with the generators in `scripts/data_generation/` and inspect their required inputs and output paths. Generate parent records before their dependent orders, order items and payments.

Some numbered SQL scripts and verification routines refer to the historical run ID and expected counts. Do not blindly execute every SQL file against a new or existing database. Schema setup, generation, staging, validation and historical run-specific operations have different prerequisites. A clean clone does not contain the original 10-million-record load, and a single-command, arbitrary-data bootstrap has not been established. Use a separate database for reconstruction or experimentation.

### Run automated unit tests

These six test modules do not require the full historical database:

```powershell
python -m pytest tests/test_cleaning_audit.py tests/test_cleaning_utils.py tests/test_quality_gate.py tests/test_quality_scoring.py tests/test_record_cleaners.py tests/test_validation_boundaries.py -v
```

### Run database integration tests

The setup script copies schema definitions (not production rows) from the existing full project database into a dedicated test database. Use a local test account/environment and read [integration testing instructions](docs/integration_testing.md) before executing the scripts. The dedicated database must not be the historical data database.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_test_database.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_integration_tests.ps1
```

The final verification workflow requires the previously completed historical load, associated reports and prepared isolated database:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_pipeline_verification.ps1
```

It verifies the historical database in read-only transactions and runs a real incremental smoke workflow in the isolated database with rollback. It does not rerun the original 10-million-record load.

### Run SQL analytics

With the original database available, execute a report with `psql` (authentication is prompted when necessary):

```powershell
psql -U postgres -d ecommerce_db -v ON_ERROR_STOP=1 -P pager=off -f ".\sql\analytics\01_revenue_analysis.sql"
```

The analytics directory contains nine business/operational analysis scripts and a separate verification script. Monetary metrics use INR. Order values, gross successful payments, successful refunds and net collections are distinct measures; net collection is not profit or necessarily recognized accounting revenue.

## Verification evidence

| Suite | Recorded result | Evidence |
| --- | ---: | --- |
| Cleaning, validation and scoring unit tests | 381 passed | [Unit results](reports/testing/unit_test_results.xml) |
| Reconciliation, database and incremental integration tests | 52 passed | [Integration results](reports/testing/database_integration_test_results.xml) |
| Pipeline orchestration tests | 14 passed | [Orchestration results](reports/testing/orchestration_test_results.xml) |
| Live historical checks and isolated smoke checks | 43/43 and 39/39 | [Pipeline verification](reports/testing/pipeline_verification_report.json) |
| Benchmark consolidation | 29/29 | [Performance report](reports/benchmarks/consolidated_performance_report.json) |

The unit coverage report is scoped to the modules included in its measurement; it is not a whole-repository coverage claim. The final workflow combines historical evidence with fresh isolated testing, not a new full-volume execution.

## Scope and limitations

- Synthetic data and a local API simulator are used; no real customer or payment data is required.
- The incremental workflow was demonstrated for customers; multi-entity incremental processing is not claimed.
- This is a local, batch-oriented project, not a distributed streaming platform or a production deployment with SLA guarantees.
- Historical run timing does not establish active stage-level throughput, and performance experiments represent the tested machine, data and configuration.
- Raw data and credentials should remain local. Review generated reports and their metadata before public release; synthetic records may still resemble personal information.

## Author

**Manan Modi** — Data Engineering Portfolio Project
