# System Architecture

[Project overview](../README.md) · [Physical database model](database_er_diagram.md) · [Data dictionary](data_dictionary.md)

## Overview

The pipeline is a local, batch-oriented ETL system implemented in Python and PostgreSQL. It processes five synthetic e-commerce sources through separate staging, core and audit schemas. The primary design objectives are traceability, data quality, referential and financial integrity, restartability and measurable performance.

## Logical data flow

```mermaid
flowchart TB
    subgraph Sources["Synthetic source systems"]
        C["Customers CSV: 500k"]
        P["Products JSON via REST API: 100k"]
        O["Orders JSON: 2M"]
        I["Order items CSV: 5M"]
        T["Payments JSONL: 2.4M"]
    end
    subgraph Python["Python batch processing"]
        EX["Extraction: chunked files & paginated HTTP"]
        IN["Ingestion: batches & bulk COPY"]
        CL["Profiling, normalization & cleaning"]
        VA["Validation & quality evaluation"]
        LO["Dependency-ordered core loading"]
        RE["Financial reconciliation"]
    end
    subgraph Database["PostgreSQL"]
        S[("staging: raw source records")]
        W[("staging: cleaned records & checkpoints")]
        V[("staging: validation issues")]
        E["staging.eligible_records view"]
        K[("core: validated business entities")]
        A[("audit: runs, batches, quality, cleaning, rejects, reconciliation")]
    end
    C --> EX
    P --> EX
    O --> EX
    I --> EX
    T --> EX
    EX --> IN --> S --> CL --> W --> VA --> V
    W --> E
    V --> E
    E --> LO --> K --> RE
    IN --> A
    CL --> A
    VA --> A
    LO --> A
    RE --> A
    K --> BA["SQL business analytics"]
    A --> MO["Operational reports & monitoring"]
    K --> BE["Index benchmark copies"]
    A --> BE2["Historical throughput analysis"]
```

The eligibility view exposes cleaned candidates that have no Error or Critical validation issue for the same run, source and staging identifier. Eligibility is distinct from the broader quality-gate policy. Loading follows entity dependencies rather than treating every source as independent.

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| `api/` | Simulate the paginated product source; serve product JSON data through REST |
| `src/extraction/` | Read CSV, JSON and JSONL; request API pages with configurable timeout and page size |
| `src/ingestion/` | Track ingestion work and persist raw staging records with source metadata |
| `src/database/` | Connection handling, transaction boundaries, bulk COPY serialization and audit operations |
| `src/profiling/` | Describe source structure, distributions and quality problems before cleaning |
| `src/cleaning/` | Normalize data, convert types, classify candidates and record cleaning decisions |
| `src/validation/` | Apply validation, compute quality scores and evaluate gate thresholds |
| `src/loading/` | Transfer eligible records to typed, constrained business tables |
| `src/reconciliation/` | Compare order, item, payment and refund amounts and track discrepancies |
| `src/incremental/` | Extract customer changes, maintain watermarks, UPSERT, recover failures and reprocess corrected records |
| `src/benchmarking/` | Compare insertion methods, chunk sizes, indexes and historical workload evidence |
| `src/orchestration/` | Coordinate verification steps, test evidence, read-only historical checks and isolated smoke runs |

## Storage boundaries

| Layer | Grain and responsibility |
| --- | --- |
| Raw staging | One ingested source record, with batch and source position/endpoint metadata; file fields may remain text and JSON sources retain payloads |
| Cleaned staging | One cleaned record per run, source and staging ID; JSONB payload, cleaning state, errors and warnings |
| Validation | Rule violations associated with a cleaned record; identifies quality dimension, rule and field |
| Core | Typed business entities and financial records protected by keys and relational/financial constraints |
| Audit | Run and batch lifecycle, cleaning events, rejected-record state, scores, reconciliation results and incremental watermarks |

The core dependency order is customers/products → orders → order items/payments. Refund transactions can additionally reference their original payment. Audit runs and batches are parent entities for operational records; cross-schema foreign keys preserve batch and reconciliation lineage.

## Data quality and financial integrity

1. Profile raw sources independently of the clean baseline.
2. Normalize supported representations and apply entity-specific cleaning rules.
3. Separate candidate records from rejected records and retain the original payload and reasons.
4. Validate completeness, uniqueness, validity, consistency, foreign keys and financial formulas.
5. Compute weighted quality metrics and evaluate the quality gate.
6. Load eligible entities using the database constraints as an additional safety boundary.
7. Reconcile order headers to order items and payments/refunds, maintaining statuses and discrepancy evidence.

Financial amounts are stored as PostgreSQL numeric values in INR, with tax, discount and shipping components separated. Payment attempts, successful collections and refunds have separate business meaning. Reconciliation classification depends on the order and transaction status, not just arithmetic equality.

## Incremental loading and recovery

```mermaid
flowchart TD
    A["Customer change source"] --> B["Read committed composite watermark"]
    B --> C["Extract records beyond timestamp + record key"]
    C --> D["Stage, clean & validate"]
    D --> E["UPSERT accepted records"]
    D --> R["Record rejected inputs"]
    E --> F["Account for outcomes"]
    R --> F
    F --> G{"Transaction successful?"}
    G -->|Yes| H["Commit and advance watermark"]
    G -->|No| I["Rollback affected work; preserve failure evidence"]
    I --> J["Validate retry source checksum and checkpoint"]
    J --> D
    R --> K["Correct rejected input"]
    K --> L["Reprocess corrected record"]
    L --> M["Update rejection resolution state"]
```

The composite boundary orders updates deterministically when multiple records share a timestamp. Customer UPSERT tests cover insert, identical replay, newer-version update, stale-version protection and same-version conflict handling. A failed load must not move the committed watermark. Retrying uses recorded batch/checkpoint information and source checksum verification.

The historical workflow demonstrated 500 inserts and 300 updates, idempotent replay, a simulated failure and retry, and reprocessing of 50 corrected customers. The final isolated smoke test also uses rollback-only transactions; test data is not intended to persist. PostgreSQL sequences may advance even when table changes roll back.

## Batch sizing and resource management

The static configuration defines 50,000-row CSV chunks, 10,000-row JSON/JSONL batches, 10,000-row database batches, a 1,000-record API page size and a 30-second API timeout. Processing and database batch sizes are independently configurable.

COPY minimizes per-row insertion overhead. The benchmark supported a 10,000-record database chunk for the tested workload under the chosen tolerance. It did not establish a universally optimal batch size. Source positions, checkpoints, counts and audit events support troubleshooting without requiring full dataset regeneration.

## Verification and safety boundaries

```mermaid
flowchart LR
    U["Automated unit and integration evidence"] --> V["Verification orchestrator"]
    B["Performance reports"] --> V
    V --> H["Historical database: read only"]
    V --> T["Dedicated test database: rollback-only smoke"]
    H --> R["Verification JSON report"]
    T --> R
```

The historical full run processed 10 million records. Final verification checked 9,698,111 persisted core records and zero foreign-key violations. The recorded results include 447 pytest cases, 43 historical checks and 39 isolated workflow checks. This is evidence of the implemented workflow, not a production reliability guarantee.

The final verification does not repeat the historical full load. The time attributed to each batch is a lifecycle duration ending at a shared completion timestamp; summing these overlapping values does not reveal active processing time or source bottlenecks.

## Configuration and security

- Non-sensitive paths and batch sizes live in `src/config/settings.py`.
- Runtime credentials use environment variables and an ignored local `.env`.
- Configuration validation precedes database and API access; sanitized configuration masks credentials.
- Integration testing uses a dedicated schema-only test database.
- The repository is intended to contain source code, SQL, small synthetic fixtures and evidence, not full raw datasets or secrets.

See [configuration reference](configuration.md), [environment contract](environment_contract.md) and [integration testing](integration_testing.md) for operating details.
