# Performance Benchmarking Assessment

[Project overview](../README.md) · [System architecture](architecture.md)

## Executive summary

Four benchmark studies evaluated insertion methods, batch sizing and Python allocation pressure, PostgreSQL indexing, and the existing 10-million-record pipeline run. The benchmark files and execution plans remain the detailed technical evidence; this report summarizes the engineering findings and their limitations.

| Finding | Observed result |
| --- | --- |
| Fastest insertion method at 100,000 synthetic rows | COPY — 0.572812 s median |
| COPY speedup at 100,000 rows relative to individual INSERT | 23.00x |
| Recommended database chunk size | 10,000 records |
| Recommended chunk median throughput | 101,619.64 rows/s |
| Recommended chunk traced peak Python allocation | 5.6290 MiB |
| Traced memory reduction vs. fastest tested chunk | 59.45% |
| Index median execution speedup range | 1.6384x–12,550.7857x |
| Original full-load records processed | 10,000,000 |
| Original full-load recorded elapsed time | 66,534.280 s |
| Historical processed rows per elapsed second | 150.2985 |
| Database size at measurement | 15.3403 GiB |
| Active full-pipeline throughput | Not established |
| Consolidated benchmark verification | 29/29 passed |

The experiments ran in the local project environment using PostgreSQL and Python, with temporary benchmark tables or read-only historical audit analysis. No permanent database data or indexes were modified by these benchmark activities.

## 1. Bulk insertion methods

### Methodology

Three insertion strategies were evaluated using synthetic datasets of 10,000, 50,000 and 100,000 records. Three timing repetitions per combination resulted in 27 measured trials. Temporary tables, comparable constraints and transaction-per-trial loading were used. The reported metric is median execution time, with throughput calculated over the same measured interval.

| Dataset rows | Method | Median seconds | Median rows/s | Speedup vs. INSERT |
| ---: | --- | ---: | ---: | ---: |
| 10,000 | INSERT | 1.652299 | 6,052.17 | 1.00x |
| 10,000 | executemany | 1.706759 | 5,859.06 | 0.97x |
| 10,000 | COPY | 0.074561 | 134,118.37 | 22.16x |
| 50,000 | INSERT | 6.936159 | 7,208.60 | 1.00x |
| 50,000 | executemany | 7.326721 | 6,824.34 | 0.95x |
| 50,000 | COPY | 0.296723 | 168,507.33 | 23.38x |
| 100,000 | INSERT | 13.174433 | 7,590.46 | 1.00x |
| 100,000 | executemany | 12.909886 | 7,746.00 | 1.02x |
| 100,000 | COPY | 0.572812 | 174,577.35 | 23.00x |

**Decision:** Retain PostgreSQL COPY for bulk staging ingestion. COPY was fastest at all three tested dataset sizes. The particular executemany implementation did not provide a material improvement over individual INSERT at these sizes. This finding does not generalize to alternative driver implementations, pipelining, network conditions or every database workload.

Verification: 27/27 trials passed.

## 2. Database chunk sizing and memory

### Methodology

Seven database chunk sizes were evaluated over one million synthetic records per trial. Each configuration used three timing repetitions and a separate single traced-memory measurement. Timing and memory passes were separate to avoid treating tracing overhead as normal timing. The measurement covers Python allocations recorded by the benchmark, not all process or database memory.

| Chunk rows | Median seconds | Median rows/s | Peak traced Python MiB | Slowdown vs. fastest |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 11.881259 | 84,166.16 | 0.6801 | 23.01% |
| 5,000 | 10.184164 | 98,191.66 | 2.8793 | 5.44% |
| 10,000 | 9.840617 | 101,619.64 | 5.6290 | 1.89% |
| 25,000 | 9.658464 | 103,536.13 | 13.8831 | 0.00% |
| 50,000 | 10.376045 | 96,375.83 | 27.6418 | 7.43% |
| 100,000 | 10.096849 | 99,040.80 | 55.0685 | 4.54% |
| 250,000 | 10.914516 | 91,621.10 | 137.5258 | 13.00% |

The fastest median time was recorded at 25,000 records. The lowest traced peak memory was observed at 1,000 records, but its median time was 23.01% slower than the fastest configuration.

The selection criterion used the **lowest measured Python peak memory among chunk sizes within 5% of the fastest median execution time**. The eligible options were 10,000, 25,000 and 100,000 rows; the 10,000-row configuration had the lowest measured peak memory among them.

```text
Relative memory reduction = (13.8831 - 5.6290) / 13.8831 × 100
                          = 59.4543%
```

**Decision:** Retain the 10,000-record database chunk from the existing project configuration. It delivered a median of 101,619.64 records/s, was only 1.89% slower than the fastest measured setting and used substantially less traced Python memory. This is a measured engineering tradeoff under the chosen 5% criterion, not a universal optimum.

Verification: 21/21 timing trials and 7/7 memory trials passed (28/28 total).

## 3. PostgreSQL index performance

### Methodology

Independent index tests were performed against temporary copies of three existing core tables. Existing permanent indexes were not altered. Five before-index and five after-index measured executions per query produced 50 query trials. PostgreSQL planner settings remained at their defaults. Each benchmark verified matching results and actual use of its test index; index creation time and storage were measured separately. Execution plans and buffer information were retained in the original benchmark artifacts.

| Temporary table | Source rows | Table size (MiB) |
| --- | ---: | ---: |
| bench_orders | 1,966,457 | 289.50 |
| bench_order_items | 4,806,314 | 535.50 |
| bench_payments | 2,329,619 | 318.00 |
| **Total** | **9,102,390** | **1,143.00** |

### Query performance

| Query | Before median (ms) | After median (ms) | Speedup |
| --- | ---: | ---: | ---: |
| Customer order lookup | 373.6130 | 0.0710 | 5,262.1549x |
| Customer order history | 527.1330 | 0.0420 | 12,550.7857x |
| Order date filtering | 484.7170 | 295.8510 | 1.6384x |
| Failed payment lookup | 638.1070 | 0.6390 | 998.6025x |
| Product sales lookup | 904.5590 | 0.1030 | 8,782.1262x |

### Index construction and storage cost

| Query | Index creation seconds | Index size (MiB) | Index used | Results match |
| --- | ---: | ---: | --- | --- |
| Customer order lookup | 2.5196 | 20.0859 | Yes | Yes |
| Customer order history | 2.1935 | 59.1641 | Yes | Yes |
| Order date filtering | 1.6859 | 41.8594 | Yes | Yes |
| Failed payment lookup | 0.8341 | 4.6094 | Yes | Yes |
| Product sales lookup | 4.2649 | 32.7734 | Yes | Yes |

All five measured queries showed a Sequential Scan before indexing and a Bitmap Heap Scan with a Bitmap Index Scan after indexing. The order-date filter benefited less than the other queries, illustrating that index benefit depends on the amount and distribution of matching data, not merely on whether an index exists. Extremely large speedup ratios arise in part from tiny after-index median times; they are specific to the measured parameters.

**Decision:** Preserve the existing workload-aligned indexes. Use execution plans, result equivalence, selectivity, index size and build/maintenance cost to evaluate additional indexes; do not add indexes solely because a benchmark showed a large speedup elsewhere.

Verification: 5/5 benchmarks passed, 50 measured query trials, 5/5 indexes used, all results matched, original core counts preserved. No permanent indexes were modified.

## 4. Historical pipeline throughput and full-volume evaluation

The original full run (run ID 5) processed 10 million records and completed with 1,090 successful batches. The throughput report analyzed existing audit records without rerunning the full pipeline.

| Metric | Historical result |
| --- | ---: |
| Extracted | 10,000,000 |
| Staged | 10,000,000 |
| Processed | 10,000,000 |
| Accepted | 9,697,561 |
| Rejected | 302,439 |
| Inserted | 9,697,561 |
| Successful batches | 1,090 / 1,090 |
| Recorded run elapsed seconds | 66,534.280 |
| Processed records / recorded run elapsed second | 150.2985 |
| Active processing throughput | Not established |

The recorded full-run elapsed time is approximately 18 hours, 28 minutes and 54 seconds. It is not measured active execution time. All full-run batch records shared the same completion timestamp, making their durations overlapping batch lifecycles.

Consequently, the sum of batch-lifecycle durations (72,249,134.352 seconds) and its resulting ratio must not be interpreted as active batch throughput. Although timing coverage was 100%, valid source-level bottleneck identification and active full-pipeline throughput were not established.

### Historical non-full-run measurements

| Run ID | Load type | Status | Processed | Recorded seconds | Processed rows / elapsed second |
| ---: | --- | --- | ---: | ---: | ---: |
| 7 | Incremental | Success | 850 | 2.445 | 347.6483 |
| 8 | Incremental | Success | 1,000 | 1.668 | 599.5204 |
| 9 | Incremental | Failed (simulated) | 0 | 0.542 | Not applicable |
| 10 | Incremental | Success | 1,000 | 1.900 | 526.3158 |
| 11 | Reprocess | Success | 50 | 0.571 | 87.5657 |

These are recorded audit ratios for differing workloads and outcomes. They are not a controlled benchmark comparison of full, incremental and reprocessing modes.

### Storage footprint

| Schema | Tables | Measured total relation size (MiB) |
| --- | ---: | ---: |
| audit | 7 | 2,232.70 |
| core | 5 | 2,458.81 |
| staging | 8 | 11,007.05 |

The measured database size was 15.3403 GiB. The listed schema relation sizes include table and index storage; database-level overhead and objects outside those three schemas mean their sum need not equal the full database measurement.

Verification: 16/16 full-volume checks passed. Corrections to the timing interpretation were incorporated in the original report.

## 5. Consolidated verification

| Benchmark | Passed | Total |
| --- | ---: | ---: |
| Insertion | 27 | 27 |
| Chunk and memory | 28 | 28 |
| Index workloads | 5 | 5 |
| Historical full-volume checks | 16 | 16 |
| Consolidated report checks | 29 | 29 |

The consolidation script read the four original benchmark reports, generated JSON and Markdown evidence and passed all 29 checks. This step did not require a database connection or benchmark rerun.

## 6. Limitations and next steps

- Synthetic temporary-table ingestion throughput does not represent a full extraction, cleaning, validation, auditing and reconciliation pipeline.
- Benchmarks reflect the tested local machine, database state, parameters, cache conditions and implementation. They do not establish production service-level guarantees.
- Traced Python peak memory omits PostgreSQL server memory and some native allocations; memory was measured once per configuration.
- Index creation and storage costs were measured, but production write-amplification, concurrent-traffic impact and long-term maintenance were not independently quantified.
- Historical batch durations overlap and cannot establish active-stage throughput. Future instrumentation should record separate stage start/end times and distinguish waiting, execution and transaction completion.
- Retain COPY and the measured database chunk recommendation; reevaluate these settings when workload characteristics change.

## Original evidence

- [Insertion benchmark JSON](../reports/benchmarks/insertion_benchmark_report.json)
- [Chunk and memory benchmark JSON](../reports/benchmarks/chunk_memory_benchmark_report.json)
- [Index benchmark JSON](../reports/benchmarks/index_benchmark_report.json)
- [Execution plans](../reports/benchmarks/execution_plans/)
- [Pipeline throughput benchmark JSON](../reports/benchmarks/pipeline_throughput_benchmark_report.json)
- [Consolidated performance report (Markdown)](../reports/benchmarks/consolidated_performance_report.md)
- [Consolidated performance report (JSON)](../reports/benchmarks/consolidated_performance_report.json)

**Conclusion:** The results support COPY-based bulk loading, a 10,000-record database chunk and workload-specific indexing. They also establish successful processing of the original full 10-million-record dataset while explicitly limiting claims about active throughput and memory consumption.
