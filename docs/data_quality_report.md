# Data Quality Assessment

[Project overview](../README.md) · [System architecture](architecture.md) · [Data dictionary](data_dictionary.md)

## Executive summary

The historical full-load run processed 10,000,000 synthetic source records through profiling, cleaning, validation and quality-gate evaluation. A total of 9,697,561 records were accepted and 302,439 were rejected with recorded reasons. All five cleaned dataset quality gates passed.

The findings demonstrate a controlled data-quality process: invalid source records were identified and quarantined instead of being silently loaded into the core database.

| Metric | Result |
| --- | ---: |
| Historical full-load run | 5 |
| Extracted, staged and processed records | 10,000,000 each |
| Accepted records | 9,697,561 |
| Rejected records | 302,439 |
| Record acceptance rate | 96.9756% |
| Record rejection rate | 3.0244% |
| Successful ingestion batches | 1,090 / 1,090 |
| Cleaned dataset quality gates passed | 5 / 5 |
| Final verified core rows after later customer updates and reprocessing | 9,698,111 |
| Referential integrity violations in final verification | 0 |

## Scope and methodology

The report uses the historical full run (run ID 5), with raw and cleaned dataset-level evaluations from `audit.quality_scores`, run and source counts from `audit.pipeline_runs` and `audit.ingestion_batches`, and original rejection entries from `audit.rejected_records`. The supplied aggregation results were obtained in a read-only transaction. The report does not rerun or change quality scoring.

The original dataset is synthetic and contains intentionally introduced quality issues. Source profiling examined structure and quality before cleaning. Cleaning normalized supported values; validation evaluated required fields, keys, allowable representations, relationships and business rules. Record outcomes and rejection reasons were persisted for traceability. Quality gates were evaluated at the cleaned dataset stage.

## Source-level record outcomes

Acceptance and rejection percentages use the number of processed records for each source as the denominator.

| Source | Processed | Accepted | Rejected | Acceptance | Rejection |
| --- | ---: | ---: | ---: | ---: | ---: |
| Customers | 500,000 | 496,419 | 3,581 | 99.2838% | 0.7162% |
| Products | 100,000 | 98,752 | 1,248 | 98.7520% | 1.2480% |
| Orders | 2,000,000 | 1,966,457 | 33,543 | 98.3228% | 1.6772% |
| Order items | 5,000,000 | 4,806,314 | 193,686 | 96.1263% | 3.8737% |
| Payments | 2,400,000 | 2,329,619 | 70,381 | 97.0675% | 2.9325% |
| **Total** | **10,000,000** | **9,697,561** | **302,439** | **96.9756%** | **3.0244%** |

For each source and the full run, processed records equal accepted plus rejected records. Order items contributed 64.04% of all rejected records and had the highest source-level rejection rate. Payments contributed 23.27% of all rejected records.

## Data quality dimensions

| Dimension | Purpose |
| --- | --- |
| Completeness | Check required data availability according to the implemented rules. |
| Uniqueness | Detect duplicate identities or other violations of uniqueness rules. |
| Validity | Check data types, formats, permitted values and business constraints. |
| Consistency | Check cross-field and cross-entity relationships and business formulas. |

### Raw dataset evaluations

All values are percentages as stored in the dataset-level audit evaluations.

| Source | Completeness | Uniqueness | Validity | Consistency | Overall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Customers | 100.00 | 99.53 | 99.03 | Not evaluated | Not evaluated |
| Products | 99.79 | 99.80 | 98.95 | 97.86 | 99.06 |
| Orders | 100.00 | 100.00 | 99.00 | 99.80 | 99.65 |
| Order items | 100.00 | 99.80 | 99.40 | 99.60 | 99.68 |
| Payments | 97.92 | 99.83 | 99.14 | 99.98 | 99.18 |

The lowest recorded raw completeness score was for payments (97.92%). Products had the lowest recorded raw consistency score among evaluated datasets (97.86%). The raw customer consistency and overall scores were NULL and are not treated as zero or estimated. Raw quality gates were recorded as Not Evaluated for all five sources.

### Cleaned dataset evaluations

| Source | Completeness | Uniqueness | Validity | Consistency | Overall | Quality level | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Customers | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | Excellent | Passed |
| Products | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | Excellent | Passed |
| Orders | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | Excellent | Passed |
| Order items | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | Excellent | Passed |
| Payments | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | Excellent | Passed |

These are recorded scores for the cleaned evaluation under the implemented rules and scoring scope. They do not imply that every input record was correct, that no input was rejected, or that every business discrepancy was financially reconciled. Raw and cleaned scores have different evaluation populations and coverage; a percentage-point comparison alone does not quantify defect removal.

## Rejection analysis

### Rejection counts by recorded category and source

| Source | Business rule | Duplicate | Referential integrity | Multiple | Parsing error | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Customers | 2,420 | 1,161 | 0 | 0 | 0 | 3,581 |
| Products | 1,043 | 205 | 0 | 0 | 0 | 1,248 |
| Orders | 15,993 | 0 | 17,550 | 0 | 0 | 33,543 |
| Order items | 0 | 10,137 | 162,319 | 21,230 | 0 | 193,686 |
| Payments | 16,469 | 3,994 | 45,766 | 0 | 4,152 | 70,381 |
| **Total** | **35,925** | **15,497** | **225,635** | **21,230** | **4,152** | **302,439** |

| Recorded category | Rejected records | Share of all rejected records |
| --- | ---: | ---: |
| Referential integrity | 225,635 | 74.61% |
| Business rule | 35,925 | 11.88% |
| Multiple | 21,230 | 7.02% |
| Duplicate | 15,497 | 5.12% |
| Parsing error | 4,152 | 1.37% |

Category totals count rejection entries, not individual rule violations. The Multiple category remains separate; its individual reasons are not allocated to the other categories without inspecting the structured reason details.

### Findings and engineering actions

1. **Parent-child dependencies:** Referential-integrity category entries dominate the rejected population. Validate parent entities before dependent orders, order items and payments. Preserve missing-parent evidence and investigate upstream issues before reprocessing dependent records.
2. **Order-item concentration:** Order items account for 193,686 rejected rows. Their larger source population and dependency on two parent tables make this a priority for investigation; category counts alone do not establish the exact root cause.
3. **Malformed transaction inputs:** The 4,152 Parsing Error entries are all from payments. Preserve raw JSONL input and parse-error context so corrected records can be revalidated without losing traceability.
4. **Duplicate and business-rule failures:** Use identifier uniqueness, deterministic duplicate handling and documented cleaning/validation rules. Do not treat every duplicate as a record to insert.

## Rejection lifecycle and recovery

At this reporting snapshot, all 302,439 rejection entries associated with run 5 were recorded with status Pending. They remain an auditable exception population; passing quality gates does not automatically resolve these exceptions.

Later incremental and reprocessing exercises demonstrated customer correction, retry and idempotency. They added 500 new customers and recovered 50 invalid customers, while updating 300 existing customers without increasing the core row count. These are later-run outcomes and are not subtracted from the original run-5 rejection count.

The final verified core inventory was:

| Entity | Final rows |
| --- | ---: |
| Customers | 496,969 |
| Products | 98,752 |
| Orders | 1,966,457 |
| Order items | 4,806,314 |
| Payments | 2,329,619 |
| **Total** | **9,698,111** |

## Quality assurance and limitations

- All five dataset-level cleaned quality gates passed and the final historical verification found zero core referential-integrity violations.
- Quality scores measure the implemented rule set, not independently established real-world accuracy.
- The original source records and business data are synthetic.
- The available rejection aggregate identifies a recorded category per rejection, not a complete taxonomy of overlapping rule failures.
- Original-run quality and acceptance statistics are historical. Later core rows and reprocessing outcomes are reported separately.
- Financial reconciliation is a separate control. See the [financial reconciliation report](financial_reconciliation_report.md).

## Evidence and reproducibility

- [Raw profiling summary](../reports/profiling/profiling_run_5_summary.json)
- [Profiling findings](../reports/profiling/profiling_run_5_findings.json)
- [Cleaning summary](../reports/cleaning/cleaning_run_5_summary.json)
- [Quality report](../reports/quality/quality_run_5_report.json)
- [Data quality monitoring SQL](../sql/analytics/08_data_quality_monitoring.sql)

The following read-only query reproduces the historical source record accounting:

```sql
SELECT source_name,
       SUM(records_processed) AS processed,
       SUM(records_accepted) AS accepted,
       SUM(records_rejected) AS rejected
FROM audit.ingestion_batches
WHERE run_id = 5
GROUP BY source_name
ORDER BY source_name;
```

**Conclusion:** The pipeline successfully processed the full 10-million-record input, separated 302,439 rejected records from accepted data, passed all five cleaned dataset quality gates and retained the evidence necessary for investigating and recovering invalid inputs.
