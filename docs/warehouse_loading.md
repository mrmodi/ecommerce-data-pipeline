# Dimensional Data Warehouse

## Overview

The e-commerce data engineering pipeline includes a separate PostgreSQL
analytics database designed for analytical queries and business reporting.

The warehouse is populated from validated records in the normalized
core schema without modifying the source database.

## Architecture

```mermaid
flowchart TD
    A["Source Database: ecommerce_db"] --> B["Normalized Core Tables"]
    B --> C["Python Cross-Database Extraction"]
    C --> D["Temporary File - PostgreSQL COPY"]
    D --> E["Warehouse Temporary Tables"]
    E --> F["SQL Dimensional Transformations"]
    F --> G["Dimension Tables"]
    F --> H["Fact Tables"]
    G --> I["SQL Business Analytics"]
    H --> I
```

## Database Design

| Database | Purpose |
|---|---|
| ecommerce_db | Normalized core data and operational pipeline |
| ecommerce_analytics_db | Dimensional analytics warehouse |

The warehouse uses three fact tables and six shared dimension tables,
forming a dimensional fact constellation.

## Dimension Tables

| Table | Grain | Records |
|---|---|---:|
| dim_date | One row per calendar date | 2,557 |
| dim_customer | One row per customer version | 496,969 |
| dim_product | One row per product | 98,752 |
| dim_order_status | One row per order status | 7 |
| dim_shipping_location | One row per city, state and pincode combination | 110 |
| dim_payment_details | One row per payment attribute combination | 102 |
| **Total** | | **598,497** |

## Fact Tables

| Table | Grain | Records |
|---|---|---:|
| fact_orders | One row per order | 1,966,457 |
| fact_order_items | One row per order item | 4,806,314 |
| fact_payments | One row per payment or refund transaction | 2,329,619 |
| **Total** | | **9,102,390** |

The warehouse contains 9,700,887 records across nine tables.

## Slowly Changing Dimensions

The customer dimension supports SCD Type 2 historical versioning.

Its tracking columns are:

- effective_from
- effective_to
- is_current

Each customer version receives a unique surrogate key. A partial
unique index prevents multiple current versions, while a GiST
exclusion constraint prevents overlapping validity periods.

Validity periods use inclusive start and exclusive end boundaries.

Customer dimension lookups use the order or payment timestamp to
identify the applicable historical version.

The initial load uses registration_date as the effective_from
boundary and stores the available current customer profile.
Historical attribute versions before warehouse initialization
cannot be reconstructed from the available source snapshot.

The SCD Type 2 lifecycle and integrity constraints have been tested.
Automated incremental customer version processing remains future work.

## Loading Architecture

| Module | Responsibility |
|---|---|
| connections.py | Source and warehouse database connections |
| data_transfer.py | Reusable cross-database COPY transfer |
| dimension_loader.py | Initial dimension loading and verification |
| fact_loader.py | Surrogate key resolution and fact loading |
| warehouse_verification.py | Consolidated source-to-warehouse verification |

Source connections operate in read-only mode.

Extracted records are transferred using disk-backed temporary files
and loaded into session-specific PostgreSQL temporary tables.

SQL performs dimensional transformations, surrogate key lookups,
financial measure preparation and final insertion.

Transactions are committed only after verification succeeds.
Failed loading transactions are rolled back.

## Reproduction Instructions

Use the following commands from the project root with the Python
virtual environment activated.

The database creation and schema migration scripts are intended
for a fresh warehouse. Do not run them on an already populated warehouse.

### 1. Create the warehouse database and schema

```powershell
psql -U postgres -d postgres -v ON_ERROR_STOP=1 -f sql/warehouse/00_create_analytics_database.sql

psql -U postgres -d ecommerce_analytics_db -v ON_ERROR_STOP=1 -f sql/warehouse/01_create_warehouse_schema.sql

psql -U postgres -d ecommerce_analytics_db -v ON_ERROR_STOP=1 -f sql/warehouse/02_enable_customer_scd_type2.sql

psql -U postgres -d ecommerce_analytics_db -v ON_ERROR_STOP=1 -f sql/warehouse/03_load_date_dimension.sql
```

### 2. Verify database connections and data transfer

```powershell
python -m src.warehouse.connections
python -m src.warehouse.data_transfer
```

### 3. Load dimensions

```powershell
python -m src.warehouse.dimension_loader customer
python -m src.warehouse.dimension_loader product
python -m src.warehouse.dimension_loader order_status
python -m src.warehouse.dimension_loader shipping_location
python -m src.warehouse.dimension_loader payment_details
```

### 4. Load facts

```powershell
python -m src.warehouse.fact_loader orders
python -m src.warehouse.fact_loader order_items
python -m src.warehouse.fact_loader payments
```

### 5. Verify the complete warehouse

```powershell
python -m src.warehouse.warehouse_verification
```

The generated verification report is available at:

`reports/warehouse/initial_warehouse_verification.json`

## Recorded Loading Performance

| Table | Initial Load (seconds) | Identical Replay (seconds) |
|---|---:|---:|
| dim_customer | 26.0131 | 5.3646 |
| dim_product | 3.0131 | 1.1077 |
| dim_order_status | 0.7027 | 0.7706 |
| dim_shipping_location | 2.6588 | 2.1227 |
| dim_payment_details | 1.5295 | 1.3892 |
| fact_orders | 135.9247 | 45.4165 |
| fact_order_items | 313.2610 | 119.0683 |
| fact_payments | 160.2445 | 47.3595 |

These are observed execution times from individual local runs.
They are not repeated-trial performance benchmarks.

## Verification Results

| Metric | Result |
|---|---:|
| Dimension records | 598,497 |
| Fact records | 9,102,390 |
| Total warehouse records | 9,700,887 |
| Validated dimension foreign keys | 11 |
| Consolidated verification checks | 24 |
| Passed checks | 24 |
| Failed checks | 0 |
| Additional records inserted during identical replay | 0 |
| Verification execution time | 37.2682 seconds |

Source-to-warehouse financial totals and transaction distributions
were verified successfully.

This reconciliation confirms that the warehouse preserves source
financial information. It does not imply that every original
business transaction is financially reconciled.

## Limitations

- Initial historical customer attribution uses the available
  source snapshot rather than reconstructed historical profiles.
- Initial loaders support identical replay, but not incremental
  warehouse updates.
- Product attributes are stored in a current-state dimension.
- Independent source and warehouse snapshots require stable source
  data during initial loading and verification.
- Temporary files and database tables require additional disk space.
- The calendar dimension currently covers 2020 through 2026.