# Database Entity–Relationship Diagram

[Project overview](../README.md) · [Architecture](architecture.md) · [Data dictionary](data_dictionary.md)

## Physical model

The verified PostgreSQL schema contains 20 base tables and one view. Diagrams below show the actual foreign keys extracted from PostgreSQL. Names use an underscore between schema and table for Mermaid compatibility; for example, `core_orders` denotes `core.orders`.

Crow’s-foot notation represents cardinality. A nullable foreign key permits zero or one parent; a mandatory one requires exactly one parent. Every parent may have zero or more child records unless uniqueness limits the relationship. Solid lines indicate foreign keys included in the child primary key; dotted lines indicate non-identifying relationships. Composite PK, FK and UK labels in entity blocks denote membership, not independent single-column uniqueness.

## Core business entities

```mermaid
erDiagram
    core_payments |o..o{ core_payments : "original_payment_id"
    core_customers ||..o{ core_orders : "customer_id"
    core_orders ||..o{ core_order_items : "order_id"
    core_products ||..o{ core_order_items : "product_id"
    core_orders ||..o{ core_payments : "order_id"
    core_customers {
        bigint customer_id PK
        varchar email UK
    }
    core_products {
        bigint product_id PK
        varchar sku UK
    }
    core_orders {
        bigint order_id PK
        bigint customer_id FK
    }
    core_order_items {
        bigint item_id PK
        bigint order_id FK
        bigint product_id FK
    }
    core_payments {
        bigint payment_id PK
        bigint order_id FK
        varchar transaction_id UK
        bigint original_payment_id FK
    }
```

The refund relationship is optional: payment records need no original payment; refund records must reference one under the transaction-type check. This self-reference does not alone enforce every refund business rule. Financial reconciliation supplies additional validation.

## Operational lineage

```mermaid
erDiagram
    audit_pipeline_runs ||..o{ audit_ingestion_batches : "run_id"
    audit_ingestion_batches |o..o{ audit_ingestion_batches : "retry_of_batch_id"
    audit_ingestion_batches ||..o{ audit_rejected_records : "batch_id"
    audit_ingestion_batches |o..o{ audit_rejected_records : "reprocess_batch_id"
    audit_pipeline_runs ||..o{ audit_quality_scores : "run_id"
    audit_ingestion_batches |o..o{ audit_quality_scores : "run_id, batch_id"
    audit_pipeline_runs ||..o{ audit_reconciliation : "run_id"
    core_orders ||..o{ audit_reconciliation : "order_id"
    audit_pipeline_runs ||..o{ audit_cleaning_audit : "run_id"
    audit_ingestion_batches ||..o{ audit_cleaning_audit : "run_id, batch_id"
    audit_rejected_records |o..o{ audit_cleaning_audit : "original_rejection_id"
    audit_ingestion_batches ||..o{ staging_customers : "batch_id"
    audit_ingestion_batches ||..o{ staging_products : "batch_id"
    audit_ingestion_batches ||..o{ staging_orders : "batch_id"
    audit_ingestion_batches ||..o{ staging_payments : "batch_id"
    audit_ingestion_batches ||..o{ staging_order_items : "batch_id"
    audit_ingestion_batches ||..o{ staging_cleaned_records : "run_id, batch_id"
    audit_ingestion_batches ||--o| staging_cleaning_checkpoints : "run_id, batch_id"
    staging_cleaned_records ||--o{ staging_validation_issues : "run_id, source_name, staging_id"
    audit_pipeline_runs ||..o{ audit_incremental_watermarks : "last_successful_run_id"
    audit_pipeline_runs {
        bigint run_id PK
    }
    audit_ingestion_batches {
        bigint batch_id PK, UK
        bigint run_id FK, UK
        bigint batch_number UK
        integer attempt_number UK
        bigint retry_of_batch_id FK
    }
    audit_cleaning_audit {
        bigint cleaning_audit_id PK
        bigint run_id FK, UK
        bigint batch_id FK, UK
        varchar staging_table UK
        bigint staging_id UK
        varchar field_name UK
        integer operation_sequence UK
        bigint original_rejection_id FK
    }
    audit_rejected_records {
        bigint rejection_id PK
        bigint batch_id FK, UK
        varchar staging_table UK
        bigint staging_id UK
        bigint reprocess_batch_id FK
    }
    audit_quality_scores {
        bigint quality_score_id PK
        bigint run_id FK
        bigint batch_id FK
    }
    audit_reconciliation {
        bigint reconciliation_id PK
        bigint run_id FK, UK
        bigint order_id FK, UK
        varchar reconciliation_version UK
    }
    audit_incremental_watermarks {
        varchar source_name PK
        bigint last_successful_run_id FK
    }
    staging_customers {
        bigint staging_id PK
        bigint batch_id FK
    }
    staging_products {
        bigint staging_id PK
        bigint batch_id FK
    }
    staging_orders {
        bigint staging_id PK
        bigint batch_id FK
    }
    staging_order_items {
        bigint staging_id PK
        bigint batch_id FK
    }
    staging_payments {
        bigint staging_id PK
        bigint batch_id FK
    }
    staging_cleaned_records {
        bigint run_id PK, FK
        bigint batch_id FK
        varchar source_name PK
        bigint staging_id PK
    }
    staging_cleaning_checkpoints {
        bigint run_id PK, FK
        bigint batch_id PK, FK
    }
    staging_validation_issues {
        bigint run_id PK, FK
        varchar source_name PK, FK
        bigint staging_id PK, FK
        varchar rule_code PK
        varchar field_name PK
    }
    core_orders {
        bigint order_id PK
        bigint customer_id FK
    }
```

The operational view separates raw ingestion lineage, cleaned-record validation and audit history from the business model. The repeated `core.orders` entity connects reconciliation to the business data.

## Foreign-key register

All 25 foreign keys were validated in the supplied catalog snapshot. The table below records the authoritative column mappings, including composite keys.

| Child | Foreign key | Parent | Referenced key | Parent required? | Delete action |
| --- | --- | --- | --- | --- | --- |
| `audit.cleaning_audit` | `original_rejection_id` | `audit.rejected_records` | `rejection_id` | No | RESTRICT |
| `audit.cleaning_audit` | `run_id` | `audit.pipeline_runs` | `run_id` | Yes | RESTRICT |
| `audit.cleaning_audit` | `run_id, batch_id` | `audit.ingestion_batches` | `run_id, batch_id` | Yes | RESTRICT |
| `audit.incremental_watermarks` | `last_successful_run_id` | `audit.pipeline_runs` | `run_id` | Yes | RESTRICT |
| `audit.ingestion_batches` | `retry_of_batch_id` | `audit.ingestion_batches` | `batch_id` | No | RESTRICT |
| `audit.ingestion_batches` | `run_id` | `audit.pipeline_runs` | `run_id` | Yes | RESTRICT |
| `audit.quality_scores` | `run_id` | `audit.pipeline_runs` | `run_id` | Yes | RESTRICT |
| `audit.quality_scores` | `run_id, batch_id` | `audit.ingestion_batches` | `run_id, batch_id` | No | RESTRICT |
| `audit.reconciliation` | `order_id` | `core.orders` | `order_id` | Yes | RESTRICT |
| `audit.reconciliation` | `run_id` | `audit.pipeline_runs` | `run_id` | Yes | RESTRICT |
| `audit.rejected_records` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `audit.rejected_records` | `reprocess_batch_id` | `audit.ingestion_batches` | `batch_id` | No | RESTRICT |
| `core.order_items` | `order_id` | `core.orders` | `order_id` | Yes | RESTRICT |
| `core.order_items` | `product_id` | `core.products` | `product_id` | Yes | RESTRICT |
| `core.orders` | `customer_id` | `core.customers` | `customer_id` | Yes | RESTRICT |
| `core.payments` | `order_id` | `core.orders` | `order_id` | Yes | RESTRICT |
| `core.payments` | `original_payment_id` | `core.payments` | `payment_id` | No | RESTRICT |
| `staging.cleaned_records` | `run_id, batch_id` | `audit.ingestion_batches` | `run_id, batch_id` | Yes | Default (NO ACTION) |
| `staging.cleaning_checkpoints` | `run_id, batch_id` | `audit.ingestion_batches` | `run_id, batch_id` | Yes | Default (NO ACTION) |
| `staging.customers` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `staging.order_items` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `staging.orders` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `staging.payments` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `staging.products` | `batch_id` | `audit.ingestion_batches` | `batch_id` | Yes | RESTRICT |
| `staging.validation_issues` | `run_id, source_name, staging_id` | `staging.cleaned_records` | `run_id, source_name, staging_id` | Yes | Default (NO ACTION) |

## Derived view and logical references

```mermaid
flowchart LR
    C[("staging.cleaned_records")] -->|Candidate| E["staging.eligible_records"]
    V[("staging.validation_issues")] -->|Exclude Error or Critical| E
```

The eligibility view is not a base table and has no physical FK of its own. Logical references such as `source_name`, `staging_table`, `staging_id` and `record_key` link records across heterogeneous staging sources; not all such references are enforced by a direct database foreign key. In particular, raw business IDs in staging remain raw attributes rather than references to validated core entities.

## Entity inventory

| Entity | Grain / purpose |
| --- | --- |
| `core.customers` | One validated customer per customer ID. |
| `core.products` | One validated catalog product per product ID; SKU is unique. |
| `core.orders` | One order header per order ID, including status, totals and shipping details. |
| `core.order_items` | One order line per item ID; references an order and a product. |
| `core.payments` | One payment or refund transaction per payment ID, with a unique transaction ID. |
| `staging.customers` | One raw ingested customer row, with source and batch metadata. |
| `staging.products` | One raw product API response record, retained as JSONB with page metadata. |
| `staging.orders` | One raw ingested order record, with source and batch metadata. |
| `staging.order_items` | One raw ingested order-item row, with source and batch metadata. |
| `staging.payments` | One raw JSONL payment line with parse results and source metadata. |
| `staging.cleaned_records` | One cleaned representation per run, source and staging ID. |
| `staging.cleaning_checkpoints` | One cleaning completion checkpoint per run and batch. |
| `staging.validation_issues` | One recorded validation issue per run, source, staging ID, rule and field. |
| `staging.eligible_records` | View of cleaned candidates with no Error or Critical issue for the same run, source and staging ID. |
| `audit.pipeline_runs` | One pipeline execution with status, timestamps, record counts and batch counts. |
| `audit.ingestion_batches` | One batch attempt per run, batch number and attempt number, with retry lineage. |
| `audit.cleaning_audit` | One field-level cleaning operation, including before/after values and rule evidence. |
| `audit.rejected_records` | One rejected record per batch, staging table and staging ID, including its correction and reprocessing lifecycle. |
| `audit.quality_scores` | Quality evaluation for a run or batch/source scope, with dimension counts, weights, thresholds and gate status. |
| `audit.reconciliation` | One reconciliation result per run, order and reconciliation version. |
| `audit.incremental_watermarks` | One committed incremental extraction boundary per source. |
