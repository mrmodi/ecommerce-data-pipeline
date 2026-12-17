# Full-Scale Staging Ingestion Benchmark

## Execution Information

- Execution date: December 17, 2026
- Pipeline run ID: 5
- Load type: Full
- Staging ingestion status: Completed
- Overall pipeline status: Running

## Environment

| Component | Configuration |
|---|---|
| Operating system | Windows |
| Processor | Intel Core i7-1185G7 |
| RAM | 16 GB |
| Python | 3.10.11 |
| PostgreSQL | 18.7 |
| CSV chunk size | 50,000 |
| Database batch size | 10,000 |
| API page size | 1,000 |
| Loading method | PostgreSQL COPY |
| Transaction strategy | Per-batch commit |

## Ingestion Results

| Source | Format | Records | Batches |
|---|---|---:|---:|
| Customers | CSV | 500,000 | 50 |
| Products | REST API | 100,000 | 100 |
| Orders | JSON | 2,000,000 | 200 |
| Order items | CSV | 5,000,000 | 500 |
| Payments | JSONL | 2,400,000 | 240 |
| **Total** | | **10,000,000** | **1,090** |

## Performance Results

- Total execution time: 550.41 seconds
- Execution time in minutes: 9.17
- Overall throughput: 18,168.11 records per second
- Failed batches: 0
- Staging checkpoints: 1,090
- Invalid checkpoints: 0
- Batch record count discrepancies: 0
- Duplicate source positions: 0

## JSONL Handling

- Total payment records: 2,400,000
- Valid JSON records: 2,395,848
- Malformed JSON records: 4,152
- Missing raw payloads: 0
- JSON metadata inconsistencies: 0

## Independent SQL Verification

| Verification | Result |
|---|---|
| Actual staging table counts | PASS |
| Pipeline-level audit counters | PASS |
| Batch-level audit counters | PASS |
| Checkpoint completeness | PASS |
| Actual records vs audit records | PASS |
| Source row number continuity | PASS |
| Actual staging source positions | PASS |
| API pagination metadata | PASS |
| Payment JSON metadata | PASS |
| Core table isolation | PASS |

**Verification result: 10/10 checks passed.**

## Conclusion

The ingestion pipeline successfully staged 10 million records from five datasets across four source formats using memory-conscious extraction, PostgreSQL COPY, batch-level transactions, audit tracking and checkpoints.

All independent SQL verification checks passed.

This execution establishes the initial staging ingestion performance baseline.

## Benchmark Limitations

- Peak memory consumption was not measured.
- Individual source execution times were not measured.
- INSERT, executemany and COPY comparisons have not yet been performed.
- Automatic checkpoint-based recovery has not yet been implemented.
- Exact source-to-staging payload equality was not independently verified.
- Business-level data quality, cleaning, validation and core loading remain outside the scope of this benchmark.

Further performance testing and optimization will be conducted during Phase 14.