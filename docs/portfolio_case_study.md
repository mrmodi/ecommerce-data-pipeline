# Building a Reliable E-commerce Data Pipeline at 10-Million-Record Scale

**Project:** E-commerce Data Engineering Pipeline  
**Author:** Manan Modi  
**Project type:** Personal data engineering portfolio project  
**Environment:** Local Python and PostgreSQL development environment  
**Data:** Synthetic e-commerce records in CSV, JSON, JSONL and simulated REST API sources

## Project at a glance

| Outcome | Verified result |
| --- | ---: |
| Source records processed | 10,000,000 |
| Full-load accepted records | 9,697,561 (96.98%) |
| Full-load rejected records with audit evidence | 302,439 |
| Final verified core records | 9,698,111 |
| Core referential-integrity violations | 0 |
| Cleaned dataset quality gates | 5/5 passed |
| Orders financially reconciled | 1,966,457 |
| Automated pytest cases | 447 passed |
| COPY speedup at 100,000 synthetic records | 23x vs. individual INSERT |
| Selected database chunk size | 10,000 records |

## 1. Engineering problem

An e-commerce organization needs reliable data about customers, product catalogs, orders, order items, payments and refunds. Those entities arrive from different source formats, may contain malformed or duplicate records, and have important parent-child and financial dependencies.

Loading every incoming record without controls can introduce invalid references and inconsistent transaction totals. Reprocessing an interrupted load without a deterministic strategy can also duplicate records or overwrite newer versions.

This project simulates those engineering challenges at a scale of 10 million source records. Its objectives were to:

- Integrate file-based data and a paginated REST API.
- Identify and handle quality problems before loading typed business data.
- Preserve rejected records and field-level transformation evidence.
- Reconcile order and transaction amounts while retaining discrepancies.
- Support incremental customer loading with safe retry and replay.
- Measure insertion, memory and query performance using repeatable experiments.

The workload is synthetic; the goal is to demonstrate engineering practices and measurable results, not to claim a production deployment or business revenue impact.

## 2. Architecture and implementation

```mermaid
flowchart LR
    A["CSV / JSON / JSONL / REST API"] --> B["Python extraction and batch ingestion"]
    B --> C[("PostgreSQL staging")]
    C --> D["Profiling, cleaning and validation"]
    D --> E["Quality gate / eligible records"]
    E --> F[("PostgreSQL core")]
    D --> G[("Audit and rejection history")]
    E --> G
    F --> H["Financial reconciliation"]
    H --> G
    F --> I["SQL business analytics"]
    G --> J["Quality and operational monitoring"]
```

The pipeline separates flexible source storage from typed business records and operational evidence. Three PostgreSQL schemas contain 20 base tables and one validation view:

- **Staging:** Source records, raw payloads, cleaned candidates, rule violations and cleaning checkpoints.
- **Core:** Validated customers, products, orders, order items and payment/refund transactions.
- **Audit:** Pipeline and batch status, quality metrics, rejection lifecycle, cleaning history, reconciliation and incremental watermarks.

Python modules separate configuration, extraction, database access, cleaning, validation, loading, reconciliation and orchestration responsibilities. PostgreSQL enforces primary, unique, foreign-key and check constraints. SQL analytics operate on the validated business data.

| Technology | Application |
| --- | --- |
| Python, pandas, ijson | Data extraction, profiling and transformations |
| Faker | Synthetic dataset generation |
| FastAPI, requests | Simulated product REST API and paginated extraction |
| PostgreSQL, psycopg2 | Relational storage, COPY, transactions, constraints and UPSERT |
| SQL | Validation, reconciliation, analytics and monitoring |
| pytest, pytest-cov | Automated unit, integration and orchestration verification |
| Git, GitHub | Version-controlled source, SQL and engineering evidence |

See the [system architecture](architecture.md), [ER diagram](database_er_diagram.md) and [data dictionary](data_dictionary.md) for technical details.

## 3. Challenge: processing imperfect source data

The initial full load included five sources with intentionally introduced quality problems:

| Source | Format | Original records |
| --- | --- | ---: |
| Customers | CSV | 500,000 |
| Products | JSON-backed REST API | 100,000 |
| Orders | JSON | 2,000,000 |
| Order items | CSV | 5,000,000 |
| Payments and refunds | JSON Lines | 2,400,000 |
| **Total** | | **10,000,000** |

### Engineering approach

Rather than compare directly against a known clean baseline to classify problems, the workflow profiled source data, applied cleaning and validation rules, recorded field-level changes and retained rejection evidence. Required attributes, uniqueness, allowed values, relationships and business formulas were checked before core loading.

### Result

The full load accepted 9,697,561 records and rejected 302,439. All five cleaned dataset quality gates passed with recorded overall scores of 100%. These scores describe the evaluated cleaned population under the implemented rules, not the correctness of every original input.

Referential-integrity category entries represented 74.61% of recorded rejections. Order items contributed 64.04% of the rejected population. These findings demonstrate the importance of validating entity dependencies and investigating rejected parent records, rather than bypassing foreign keys.

All original full-run rejection entries remained Pending in the reporting snapshot. Later customer recovery was demonstrated separately. Final core verification found zero referential-integrity violations.

## 4. Challenge: financial consistency beyond database constraints

A record can satisfy its schema constraints and still be inconsistent with related business transactions. A correct order total on the header does not establish that all order items, successful payments and refunds agree with it.

The reconciliation logic aggregates order items and payment/refund transactions separately at order grain, compares business totals, evaluates settlement expectations according to order status, and stores discrepancies with component classifications.

The historical reconciliation evaluated all 1,966,457 validated orders:

| Outcome | Orders | Share |
| --- | ---: | ---: |
| Matched | 1,773,333 | 90.18% |
| Mismatch | 193,124 | 9.82% |

The mismatched orders retained 440,304 recorded discrepancy occurrences for investigation. Successful payment totals less successful refund totals balanced at INR 155,457,373,789.02 in synthetic net collections.

The identified discrepancies are evidence that the financial controls work on imperfect data, not a claim that all exceptions were resolved. Net collections are not equivalent to profit or recognized revenue.

## 5. Challenge: incremental loading and failure recovery

A reliable customer reload should not duplicate accepted rows, overwrite newer values with older updates or advance a checkpoint after an unsuccessful transaction.

The incremental workflow uses a composite timestamp and record-key watermark, PostgreSQL UPSERT, transaction boundaries, run and batch audit records, checksum-validated retry lineage and rejection correction/reprocessing.

The recorded later-run results demonstrate:

- 500 newly inserted customer records and 300 updates to existing customers.
- Idempotent replay without inserting duplicate customer rows.
- A simulated failure with rollback and preserved retry evidence, followed by successful recovery.
- Recovery of 50 invalid customer records through correction and reprocessing.

The final core population increased from 9,697,561 to 9,698,111 rows. The increase of 550 represents 500 new customers and 50 reprocessed customers; the 300 updates did not increase the count.

The incremental implementation and tests demonstrate the customer workflow. A generalized multi-entity incremental platform is outside the verified scope.

## 6. Challenge: measuring performance without sacrificing correctness

### Bulk loading

Individual INSERT, executemany and COPY were compared at 10,000, 50,000 and 100,000 synthetic rows. At 100,000 rows, COPY reduced median insertion time from 13.174433 seconds to 0.572812 seconds, approximately a 23x speedup. All 27 insertion trials passed.

### Batch-size selection

The lowest recorded median execution time occurred at 25,000 records per chunk. A 10,000-record chunk was chosen instead because it was within the project-specific 5% timing tolerance while using less measured Python memory.

| Metric | Fastest chunk | Recommended chunk |
| --- | ---: | ---: |
| Chunk records | 25,000 | 10,000 |
| Median seconds | 9.658464 | 9.840617 |
| Peak traced Python memory | 13.8831 MiB | 5.6290 MiB |

The recommendation traded a 1.89% median slowdown for a 59.45% reduction in traced peak Python memory. The memory measurement excludes PostgreSQL memory and some native allocations, and was performed once per configuration.

### Query optimization

Five indexing workloads were tested independently on temporary copies of existing core tables, with five measured repetitions per stage. All five indexes were used, all query results matched and no permanent indexes were modified. Observed median speedups ranged from 1.6384x for date filtering to 12,550.7857x for customer order history.

The wide range illustrates the role of workload selectivity and access patterns. Results from tiny indexed query times must not be extrapolated to arbitrary workloads.

### Full-volume evaluation

The original full run successfully processed 10 million records in 1,090 successful batches. The recorded historical elapsed time was 66,534.280 seconds, or 150.30 processed records per elapsed second. Batch completion timestamps overlap, so active pipeline throughput and stage-level bottlenecks cannot be established from these historical measurements.

See the [performance assessment](performance_report.md) for benchmark methodology, execution evidence and limitations.

## 7. Verification and data-driven outcomes

Verification combined automated tests, read-only historical checks, a fresh isolated customer incremental smoke workflow and existing benchmark evidence.

| Verification layer | Result |
| --- | ---: |
| Cleaning, validation and scoring unit tests | 381 passed |
| Database and incremental integration tests | 52 passed |
| Orchestration unit tests | 14 passed |
| **Combined pytest cases** | **447 passed** |
| Live historical database checks | 43/43 |
| Isolated incremental smoke checks | 39/39 |
| Consolidated benchmark checks | 29/29 |

The final isolated incremental smoke workflow was rollback-only and used a dedicated test database. The final orchestration verified the historical full load rather than executing another 10-million-record run. Evidence includes JSON reports, JUnit test outputs and saved execution plans.

## 8. Engineering takeaways

- **Quality before loading:** Reject and retain invalid data, rather than silently coercing all input into core tables.
- **Integrity is multidimensional:** Database keys, validation rules and financial reconciliation serve different purposes.
- **Recovery is part of the design:** Watermarks, deterministic replay, explicit transaction boundaries and retry evidence support reliable incremental processing.
- **Benchmark decisions need context:** COPY, chunk sizing and indexes should be chosen using observed workload results and clearly stated measurement boundaries.
- **Evidence matters:** Audit counts, rejection state, execution plans and automated tests make technical claims reviewable.

## 9. Future improvements

This local batch pipeline is a foundation for further development. A next iteration could generalize incremental processing across all entities, introduce independent active-stage instrumentation, add scheduled orchestration and alerting, and implement a reproducible clean-environment bootstrap. Other improvements could include broader data-quality coverage, automated reconciliation-exception triage and operational testing under concurrent workloads.

These are proposed extensions, not features or outcomes already demonstrated.

## Supporting project documentation

- [Repository README](../README.md)
- [System architecture](architecture.md)
- [Database ER diagram](database_er_diagram.md)
- [Data dictionary](data_dictionary.md)
- [Data quality assessment](data_quality_report.md)
- [Financial reconciliation assessment](financial_reconciliation_report.md)
- [Performance assessment](performance_report.md)
- [Final pipeline verification evidence](../reports/testing/pipeline_verification_report.json)

## Portfolio summary

A Python and PostgreSQL batch data engineering project that processes 10 million synthetic e-commerce records from CSV, JSON, JSONL and a simulated REST API. It combines auditable quality controls, relational and financial reconciliation, customer incremental loading, recovery and idempotency, and SQL analytics. Verified outcomes include 9.7 million retained core records, zero core referential-integrity violations, 447 passing automated tests and measured bulk-loading and indexing improvements.
