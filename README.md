## Dimensional Data Warehouse

A separate PostgreSQL analytics warehouse extends the normalized data
pipeline with dimensional modeling, SCD Type 2 customer history support,
surrogate key resolution and reusable bulk-loading modules.

- 6 dimension tables and 3 fact tables
- 9,700,887 warehouse records
- 9,102,390 fact records
- 11 validated dimension foreign keys
- 24/24 consolidated verification checks passed
- Idempotent initial warehouse loading
- Read-only source extraction and transactional destination loading

[Warehouse design, loading and verification](docs/warehouse_loading.md)

[Dimensional warehouse diagram](docs/diagrams/warehouse_star_schema_updated.svg)