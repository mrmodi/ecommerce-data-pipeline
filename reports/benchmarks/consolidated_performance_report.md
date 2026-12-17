# E-commerce Data Engineering Pipeline
## Consolidated Performance Report

**Phase 14 | Package 8E | Exercise 118**

Generated: 2026-12-17T14:39:23.939993+00:00

Verification status: **Passed**

---

## 1. Executive Summary

This report consolidates database loading, chunk size optimization, Python memory analysis, PostgreSQL index benchmarking, execution plans and historical pipeline throughput measurements.

| Metric | Verified result |
| --- | --- |
| Raw records processed | 10,000,000 |
| Accepted records | 9,697,561 |
| Rejected records | 302,439 |
| Acceptance rate | 96.9756% |
| Successful full-run batches | 1,090 |
| Current core records | 9,698,111 |
| Database size | 15.3403 GiB |
| Insertion benchmark trials | 27/27 |
| Chunk and memory benchmark trials | 28/28 |
| Index benchmark scenarios | 5/5 |
| Maximum observed index speedup | 12,550.79x |
| Consolidated verification | 29/29 |

## 2. System Environment

| Component | Configuration |
| --- | --- |
| Operating system | Windows-10-10.0.26300-SP0 |
| Python version | 3.10.11 |
| PostgreSQL version | PostgreSQL 18.7 on x86_64-windows, compiled by msvc-19.44.35230, 64-bit |
| Processor (project environment) | Intel Core i7-1185G7 |
| RAM (project environment) | 16 GB |
| Database | ecommerce_db |
| Database schemas | core, staging, audit |

Hardware details are previously reported project environment specifications, not independently measured by this consolidation script.

## 3. Dataset Scale and Record Accounting

| Source | Processed | Accepted | Rejected | Batches |
| --- | --- | --- | --- | --- |
| customers | 500,000 | 496,419 | 3,581 | 50 |
| order_items | 5,000,000 | 4,806,314 | 193,686 | 500 |
| orders | 2,000,000 | 1,966,457 | 33,543 | 200 |
| payments | 2,400,000 | 2,329,619 | 70,381 | 240 |
| products | 100,000 | 98,752 | 1,248 | 100 |
| Total | 10,000,000 | 9,697,561 | 302,439 | 1,090 |

All processed records are accounted for by the accepted and rejected record totals.

## 4. Database Loading Performance

| Dataset size | Method | Median seconds | Rows/sec | Speedup vs INSERT |
| --- | --- | --- | --- | --- |
| 10,000 | COPY | 0.0746 | 134,118.37 | 22.1600 |
| 10,000 | INSERT | 1.6523 | 6,052.17 | 1.0000 |
| 10,000 | executemany | 1.7068 | 5,859.06 | 0.9700 |
| 50,000 | COPY | 0.2967 | 168,507.33 | 23.3800 |
| 50,000 | INSERT | 6.9362 | 7,208.60 | 1.0000 |
| 50,000 | executemany | 7.3267 | 6,824.34 | 0.9500 |
| 100,000 | COPY | 0.5728 | 174,577.35 | 23.0000 |
| 100,000 | executemany | 12.9099 | 7,746.00 | 1.0200 |
| 100,000 | INSERT | 13.1744 | 7,590.46 | 1.0000 |

### Fastest Method by Dataset Size

| Dataset size | Method | Median seconds | Rows/sec |
| --- | --- | --- | --- |
| 10,000 | COPY | 0.0746 | 134,118.37 |
| 50,000 | COPY | 0.2967 | 168,507.33 |
| 100,000 | COPY | 0.5728 | 174,577.35 |

## 5. Chunk Size Optimization and Memory Analysis

| Chunk size | Median seconds | Rows/sec | Peak Python MiB | Slowdown % | Recommended |
| --- | --- | --- | --- | --- | --- |
| 1,000 | 11.8813 | 84,166.16 | 0.6801 | 23.0100% | No |
| 5,000 | 10.1842 | 98,191.66 | 2.8793 | 5.4400% | No |
| 10,000 | 9.8406 | 101,619.64 | 5.6290 | 1.8900% | Yes |
| 25,000 | 9.6585 | 103,536.13 | 13.8831 | 0.0000% | No |
| 50,000 | 10.3760 | 96,375.83 | 27.6418 | 7.4300% | No |
| 100,000 | 10.0968 | 99,040.80 | 55.0685 | 4.5400% | No |
| 250,000 | 10.9145 | 91,621.10 | 137.5258 | 13.0000% | No |

### Recommended Configuration

| Metric | Result |
| --- | --- |
| Fastest chunk size | 25,000 |
| Recommended chunk size | 10,000 |
| Recommended median duration | 9.8406 |
| Recommended rows/sec | 101,619.64 |
| Recommended peak Python memory (MiB) | 5.6290 |
| Slowdown vs fastest | 1.8900% |
| Memory reduction vs fastest | 59.4543% |
| Selection rule | Lowest measured Python peak memory among chunk sizes within 5% of the fastest median execution time |

## 6. PostgreSQL Index Performance

| Benchmark | Before (ms) | After (ms) | Speedup | Time reduction | Index used | Results match |
| --- | --- | --- | --- | --- | --- | --- |
| Customer order lookup | 373.6130 | 0.0710 | 5,262.1549x | 99.9810% | Yes | Yes |
| Customer order history | 527.1330 | 0.0420 | 12,550.7857x | 99.9920% | Yes | Yes |
| Order date filtering | 484.7170 | 295.8510 | 1.6384x | 38.9642% | Yes | Yes |
| Failed payment lookup | 638.1070 | 0.6390 | 998.6025x | 99.8999% | Yes | Yes |
| Product sales lookup | 904.5590 | 0.1030 | 8,782.1262x | 99.9886% | Yes | Yes |

Maximum observed speedup: **12,550.7857x** (Customer order history).

Minimum observed speedup: **1.6384x** (Order date filtering).

Missing optional nested timing fields are shown as N/A rather than inferred or fabricated.

## 7. Execution Plans and Index Details

### Customer order lookup

**Index definition:**

```sql
CREATE INDEX idx_bench_customer
                ON pg_temp.bench_orders
                (customer_id)
```

**Index metadata:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "index_name": "idx_bench_customer",
  "index_type": "Single-column B-tree",
  "creation_seconds": 2.519603,
  "size_bytes": 21061632,
  "size_mib": 20.0859
}
```

</details>

**Before indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "Before index",
  "repetitions": 5,
  "median_execution_ms": 373.613,
  "average_execution_ms": 419.69,
  "minimum_execution_ms": 357.904,
  "maximum_execution_ms": 596.158,
  "standard_deviation_ms": 100.15026594323153,
  "median_planning_ms": 0.071,
  "scan_types": [
    "Seq Scan"
  ],
  "used_indexes": [],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 0,
    "Local Read Blocks": 37056,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Sort",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 61640.48,
      "Total Cost": 61640.53,
      "Plan Rows": 17,
      "Plan Width": 32,
      "Actual Startup Time": 373.59,
      "Actual Total Time": 373.592,
      "Actual Rows": 12.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Sort Key": [
        "order_id"
      ],
      "Sort Method": "quicksort",
      "Sort Space Used": 25,
      "Sort Space Type": "Memory",
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 37056,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Seq Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_orders",
          "Alias": "bench_orders",
          "Startup Cost": 0.0,
          "Total Cost": 61640.14,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 24.575,
          "Actual Total Time": 373.53,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Filter": "(customer_id = 8)",
          "Rows Removed by Filter": 1966445,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.069,
    "Triggers": [],
    "Execution Time": 373.613
  },
  "query_result": {
    "result_rows": 12,
    "checksum": "7cfe61eee6fe8e88d99c075e475ae5ed42148ee820b2e8172e644ee4389a74b0",
    "result": [
      [
        326602,
        8,
        "2022-06-01 12:07:22",
        "2767.18"
      ],
      [
        491968,
        8,
        "2022-11-13 06:00:53",
        "32498.31"
      ],
      [
        720088,
        8,
        "2024-10-19 15:52:06",
        "1353.77"
      ],
      [
        857425,
        8,
        "2026-11-29 17:05:07",
        "4004.81"
      ],
      [
        887450,
        8,
        "2023-03-20 02:07:39",
        "29199.01"
      ],
      [
        1082859,
        8,
        "2024-09-03 07:32:07",
        "204584.62"
      ],
      [
        1226155,
        8,
        "2024-11-06 18:51:34",
        "21461.33"
      ],
      [
        1573822,
        8,
        "2022-05-22 18:35:03",
        "76513.70"
      ],
      [
        1745045,
        8,
        "2025-06-26 20:52:43",
        "21831.79"
      ],
      [
        1806308,
        8,
        "2023-09-24 12:38:40",
        "2142.59"
      ],
      [
        1963400,
        8,
        "2023-02-15 03:21:28",
        "313634.02"
      ],
      [
        1967016,
        8,
        "2025-12-12 02:23:24",
        "15628.61"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.095,
      "execution_time_ms": 596.158,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 596.133,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 596.071,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61640.48,
          "Total Cost": 61640.53,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 596.132,
          "Actual Total Time": 596.133,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61640.14,
              "Plan Rows": 17,
              "Plan Width": 32,
              "Actual Startup Time": 32.066,
              "Actual Total Time": 596.071,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.095,
        "Triggers": [],
        "Execution Time": 596.158
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.067,
      "execution_time_ms": 357.904,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 357.883,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 357.825,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61640.48,
          "Total Cost": 61640.53,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 357.881,
          "Actual Total Time": 357.883,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61640.14,
              "Plan Rows": 17,
              "Plan Width": 32,
              "Actual Startup Time": 24.539,
              "Actual Total Time": 357.825,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.067,
        "Triggers": [],
        "Execution Time": 357.904
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.069,
      "execution_time_ms": 373.613,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 373.592,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 373.53,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61640.48,
          "Total Cost": 61640.53,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 373.59,
          "Actual Total Time": 373.592,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61640.14,
              "Plan Rows": 17,
              "Plan Width": 32,
              "Actual Startup Time": 24.575,
              "Actual Total Time": 373.53,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.069,
        "Triggers": [],
        "Execution Time": 373.613
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.078,
      "execution_time_ms": 366.875,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 366.853,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 366.8,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61640.48,
          "Total Cost": 61640.53,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 366.851,
          "Actual Total Time": 366.853,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61640.14,
              "Plan Rows": 17,
              "Plan Width": 32,
              "Actual Startup Time": 26.478,
              "Actual Total Time": 366.8,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.078,
        "Triggers": [],
        "Execution Time": 366.875
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.071,
      "execution_time_ms": 403.9,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 403.879,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 17,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 403.822,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61640.48,
          "Total Cost": 61640.53,
          "Plan Rows": 17,
          "Plan Width": 32,
          "Actual Startup Time": 403.877,
          "Actual Total Time": 403.879,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61640.14,
              "Plan Rows": 17,
              "Plan Width": 32,
              "Actual Startup Time": 27.669,
              "Actual Total Time": 403.822,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.071,
        "Triggers": [],
        "Execution Time": 403.9
      },
      "repetition": 5
    }
  ]
}
```

</details>

**After indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "After index",
  "repetitions": 5,
  "median_execution_ms": 0.071,
  "average_execution_ms": 0.0704,
  "minimum_execution_ms": 0.057,
  "maximum_execution_ms": 0.086,
  "standard_deviation_ms": 0.012934450123604014,
  "median_planning_ms": 0.082,
  "scan_types": [
    "Bitmap Heap Scan",
    "Bitmap Index Scan"
  ],
  "used_indexes": [
    "idx_bench_customer"
  ],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 15,
    "Local Read Blocks": 0,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Sort",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 68.07,
      "Total Cost": 68.11,
      "Plan Rows": 16,
      "Plan Width": 32,
      "Actual Startup Time": 0.051,
      "Actual Total Time": 0.053,
      "Actual Rows": 12.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Sort Key": [
        "order_id"
      ],
      "Sort Method": "quicksort",
      "Sort Space Used": 25,
      "Sort Space Type": "Memory",
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 15,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Bitmap Heap Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_orders",
          "Alias": "bench_orders",
          "Startup Cost": 4.55,
          "Total Cost": 67.75,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.028,
          "Actual Total Time": 0.043,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Recheck Cond": "(customer_id = 8)",
          "Rows Removed by Index Recheck": 0,
          "Exact Heap Blocks": 12,
          "Lossy Heap Blocks": 0,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Index Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Index Name": "idx_bench_customer",
              "Startup Cost": 0.0,
              "Total Cost": 4.55,
              "Plan Rows": 16,
              "Plan Width": 0,
              "Actual Startup Time": 0.014,
              "Actual Total Time": 0.014,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Index Cond": "(customer_id = 8)",
              "Index Searches": 1,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.1,
    "Triggers": [],
    "Execution Time": 0.071
  },
  "query_result": {
    "result_rows": 12,
    "checksum": "7cfe61eee6fe8e88d99c075e475ae5ed42148ee820b2e8172e644ee4389a74b0",
    "result": [
      [
        326602,
        8,
        "2022-06-01 12:07:22",
        "2767.18"
      ],
      [
        491968,
        8,
        "2022-11-13 06:00:53",
        "32498.31"
      ],
      [
        720088,
        8,
        "2024-10-19 15:52:06",
        "1353.77"
      ],
      [
        857425,
        8,
        "2026-11-29 17:05:07",
        "4004.81"
      ],
      [
        887450,
        8,
        "2023-03-20 02:07:39",
        "29199.01"
      ],
      [
        1082859,
        8,
        "2024-09-03 07:32:07",
        "204584.62"
      ],
      [
        1226155,
        8,
        "2024-11-06 18:51:34",
        "21461.33"
      ],
      [
        1573822,
        8,
        "2022-05-22 18:35:03",
        "76513.70"
      ],
      [
        1745045,
        8,
        "2025-06-26 20:52:43",
        "21831.79"
      ],
      [
        1806308,
        8,
        "2023-09-24 12:38:40",
        "2142.59"
      ],
      [
        1963400,
        8,
        "2023-02-15 03:21:28",
        "313634.02"
      ],
      [
        1967016,
        8,
        "2025-12-12 02:23:24",
        "15628.61"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.1,
      "execution_time_ms": 0.071,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.053,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.043,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.014,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.051,
          "Actual Total Time": 0.053,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 32,
              "Actual Startup Time": 0.028,
              "Actual Total Time": 0.043,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.014,
                  "Actual Total Time": 0.014,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.1,
        "Triggers": [],
        "Execution Time": 0.071
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.102,
      "execution_time_ms": 0.086,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.062,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.05,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.017,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.06,
          "Actual Total Time": 0.062,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 32,
              "Actual Startup Time": 0.036,
              "Actual Total Time": 0.05,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.017,
                  "Actual Total Time": 0.017,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.102,
        "Triggers": [],
        "Execution Time": 0.086
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.082,
      "execution_time_ms": 0.08,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.06,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.046,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.015,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.059,
          "Actual Total Time": 0.06,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 32,
              "Actual Startup Time": 0.031,
              "Actual Total Time": 0.046,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.014,
                  "Actual Total Time": 0.015,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.082,
        "Triggers": [],
        "Execution Time": 0.08
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.057,
      "execution_time_ms": 0.058,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.042,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.033,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.011,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.041,
          "Actual Total Time": 0.042,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 32,
              "Actual Startup Time": 0.022,
              "Actual Total Time": 0.033,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.011,
                  "Actual Total Time": 0.011,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.057,
        "Triggers": [],
        "Execution Time": 0.058
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.073,
      "execution_time_ms": 0.057,
      "plan_nodes": [
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.041,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.032,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.01,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Sort",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 32,
          "Actual Startup Time": 0.039,
          "Actual Total Time": 0.041,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_id"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 32,
              "Actual Startup Time": 0.022,
              "Actual Total Time": 0.032,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.01,
                  "Actual Total Time": 0.01,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.073,
        "Triggers": [],
        "Execution Time": 0.057
      },
      "repetition": 5
    }
  ]
}
```

</details>

### Customer order history

**Index definition:**

```sql
CREATE INDEX idx_bench_customer_date
                ON pg_temp.bench_orders
                (customer_id, order_date DESC)
```

**Index metadata:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "index_name": "idx_bench_customer_date",
  "index_type": "Composite B-tree",
  "creation_seconds": 2.193513,
  "size_bytes": 62038016,
  "size_mib": 59.1641
}
```

</details>

**Before indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "Before index",
  "repetitions": 5,
  "median_execution_ms": 527.133,
  "average_execution_ms": 551.9898000000001,
  "minimum_execution_ms": 484.827,
  "maximum_execution_ms": 690.996,
  "standard_deviation_ms": 79.96115844395952,
  "median_planning_ms": 0.099,
  "scan_types": [
    "Seq Scan"
  ],
  "used_indexes": [],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 0,
    "Local Read Blocks": 37056,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Limit",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 61638.94,
      "Total Cost": 61638.99,
      "Plan Rows": 16,
      "Plan Width": 33,
      "Actual Startup Time": 527.097,
      "Actual Total Time": 527.102,
      "Actual Rows": 12.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 37056,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Sort",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 527.095,
          "Actual Total Time": 527.098,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_date DESC",
            "order_id DESC"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 61638.62,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 39.38,
              "Actual Total Time": 527.028,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(customer_id = 8)",
              "Rows Removed by Filter": 1966445,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.108,
    "Triggers": [],
    "Execution Time": 527.133
  },
  "query_result": {
    "result_rows": 12,
    "checksum": "e6382dae237d4ffec1082de9c0c3a098255e06feba83bc0875c538305a156ef2",
    "result": [
      [
        857425,
        "2026-11-29 17:05:07",
        "Confirmed",
        "4004.81"
      ],
      [
        1967016,
        "2025-12-12 02:23:24",
        "Delivered",
        "15628.61"
      ],
      [
        1745045,
        "2025-06-26 20:52:43",
        "Delivered",
        "21831.79"
      ],
      [
        1226155,
        "2024-11-06 18:51:34",
        "Delivered",
        "21461.33"
      ],
      [
        720088,
        "2024-10-19 15:52:06",
        "Cancelled",
        "1353.77"
      ],
      [
        1082859,
        "2024-09-03 07:32:07",
        "Delivered",
        "204584.62"
      ],
      [
        1806308,
        "2023-09-24 12:38:40",
        "Delivered",
        "2142.59"
      ],
      [
        887450,
        "2023-03-20 02:07:39",
        "Delivered",
        "29199.01"
      ],
      [
        1963400,
        "2023-02-15 03:21:28",
        "Delivered",
        "313634.02"
      ],
      [
        491968,
        "2022-11-13 06:00:53",
        "Delivered",
        "32498.31"
      ],
      [
        326602,
        "2022-06-01 12:07:22",
        "Delivered",
        "2767.18"
      ],
      [
        1573822,
        "2022-05-22 18:35:03",
        "Delivered",
        "76513.70"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.137,
      "execution_time_ms": 690.996,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 690.966,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 690.963,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 690.892,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 690.962,
          "Actual Total Time": 690.966,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 61638.94,
              "Total Cost": 61638.99,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 690.96,
              "Actual Total Time": 690.963,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Seq Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 0.0,
                  "Total Cost": 61638.62,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 66.555,
                  "Actual Total Time": 690.892,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Filter": "(customer_id = 8)",
                  "Rows Removed by Filter": 1966445,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 0,
                  "Local Read Blocks": 37056,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.137,
        "Triggers": [],
        "Execution Time": 690.996
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.099,
      "execution_time_ms": 531.647,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 531.615,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 531.612,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 531.542,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 531.61,
          "Actual Total Time": 531.615,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 61638.94,
              "Total Cost": 61638.99,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 531.608,
              "Actual Total Time": 531.612,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Seq Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 0.0,
                  "Total Cost": 61638.62,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 31.015,
                  "Actual Total Time": 531.542,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Filter": "(customer_id = 8)",
                  "Rows Removed by Filter": 1966445,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 0,
                  "Local Read Blocks": 37056,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.099,
        "Triggers": [],
        "Execution Time": 531.647
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.108,
      "execution_time_ms": 527.133,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 527.102,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 527.098,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 527.028,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 527.097,
          "Actual Total Time": 527.102,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 61638.94,
              "Total Cost": 61638.99,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 527.095,
              "Actual Total Time": 527.098,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Seq Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 0.0,
                  "Total Cost": 61638.62,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 39.38,
                  "Actual Total Time": 527.028,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Filter": "(customer_id = 8)",
                  "Rows Removed by Filter": 1966445,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 0,
                  "Local Read Blocks": 37056,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.108,
        "Triggers": [],
        "Execution Time": 527.133
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.082,
      "execution_time_ms": 525.346,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 525.319,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 525.315,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 525.244,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 525.314,
          "Actual Total Time": 525.319,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 61638.94,
              "Total Cost": 61638.99,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 525.313,
              "Actual Total Time": 525.315,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Seq Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 0.0,
                  "Total Cost": 61638.62,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 31.75,
                  "Actual Total Time": 525.244,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Filter": "(customer_id = 8)",
                  "Rows Removed by Filter": 1966445,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 0,
                  "Local Read Blocks": 37056,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.082,
        "Triggers": [],
        "Execution Time": 525.346
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.081,
      "execution_time_ms": 484.827,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 484.806,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 484.803,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 484.736,
          "rows_removed_by_filter": 1966445
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 61638.94,
          "Total Cost": 61638.99,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 484.802,
          "Actual Total Time": 484.806,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 61638.94,
              "Total Cost": 61638.99,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 484.8,
              "Actual Total Time": 484.803,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Seq Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 0.0,
                  "Total Cost": 61638.62,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 31.724,
                  "Actual Total Time": 484.736,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Filter": "(customer_id = 8)",
                  "Rows Removed by Filter": 1966445,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 0,
                  "Local Read Blocks": 37056,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.081,
        "Triggers": [],
        "Execution Time": 484.827
      },
      "repetition": 5
    }
  ]
}
```

</details>

**After indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "After index",
  "repetitions": 5,
  "median_execution_ms": 0.042,
  "average_execution_ms": 0.0454,
  "minimum_execution_ms": 0.038,
  "maximum_execution_ms": 0.058,
  "standard_deviation_ms": 0.00792464510246358,
  "median_planning_ms": 0.052,
  "scan_types": [
    "Bitmap Heap Scan",
    "Bitmap Index Scan"
  ],
  "used_indexes": [
    "idx_bench_customer_date"
  ],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 15,
    "Local Read Blocks": 0,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Limit",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 68.07,
      "Total Cost": 68.11,
      "Plan Rows": 16,
      "Plan Width": 33,
      "Actual Startup Time": 0.027,
      "Actual Total Time": 0.029,
      "Actual Rows": 12.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 15,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Sort",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.027,
          "Actual Total Time": 0.028,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Sort Key": [
            "order_date DESC",
            "order_id DESC"
          ],
          "Sort Method": "quicksort",
          "Sort Space Used": 25,
          "Sort Space Type": "Memory",
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 4.55,
              "Total Cost": 67.75,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.016,
              "Actual Total Time": 0.022,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(customer_id = 8)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 12,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_customer_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.55,
                  "Plan Rows": 16,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.007,
                  "Actual Total Time": 0.007,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(customer_id = 8)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.052,
    "Triggers": [],
    "Execution Time": 0.042
  },
  "query_result": {
    "result_rows": 12,
    "checksum": "e6382dae237d4ffec1082de9c0c3a098255e06feba83bc0875c538305a156ef2",
    "result": [
      [
        857425,
        "2026-11-29 17:05:07",
        "Confirmed",
        "4004.81"
      ],
      [
        1967016,
        "2025-12-12 02:23:24",
        "Delivered",
        "15628.61"
      ],
      [
        1745045,
        "2025-06-26 20:52:43",
        "Delivered",
        "21831.79"
      ],
      [
        1226155,
        "2024-11-06 18:51:34",
        "Delivered",
        "21461.33"
      ],
      [
        720088,
        "2024-10-19 15:52:06",
        "Cancelled",
        "1353.77"
      ],
      [
        1082859,
        "2024-09-03 07:32:07",
        "Delivered",
        "204584.62"
      ],
      [
        1806308,
        "2023-09-24 12:38:40",
        "Delivered",
        "2142.59"
      ],
      [
        887450,
        "2023-03-20 02:07:39",
        "Delivered",
        "29199.01"
      ],
      [
        1963400,
        "2023-02-15 03:21:28",
        "Delivered",
        "313634.02"
      ],
      [
        491968,
        "2022-11-13 06:00:53",
        "Delivered",
        "32498.31"
      ],
      [
        326602,
        "2022-06-01 12:07:22",
        "Delivered",
        "2767.18"
      ],
      [
        1573822,
        "2022-05-22 18:35:03",
        "Delivered",
        "76513.70"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.056,
      "execution_time_ms": 0.048,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.035,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.033,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.026,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer_date",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.009,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.033,
          "Actual Total Time": 0.035,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 68.07,
              "Total Cost": 68.11,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.032,
              "Actual Total Time": 0.033,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Heap Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 4.55,
                  "Total Cost": 67.75,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 0.018,
                  "Actual Total Time": 0.026,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Recheck Cond": "(customer_id = 8)",
                  "Rows Removed by Index Recheck": 0,
                  "Exact Heap Blocks": 12,
                  "Lossy Heap Blocks": 0,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 15,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0,
                  "Plans": [
                    {
                      "Node Type": "Bitmap Index Scan",
                      "Parent Relationship": "Outer",
                      "Parallel Aware": false,
                      "Async Capable": false,
                      "Index Name": "idx_bench_customer_date",
                      "Startup Cost": 0.0,
                      "Total Cost": 4.55,
                      "Plan Rows": 16,
                      "Plan Width": 0,
                      "Actual Startup Time": 0.009,
                      "Actual Total Time": 0.009,
                      "Actual Rows": 12.0,
                      "Actual Loops": 1,
                      "Disabled": false,
                      "Index Cond": "(customer_id = 8)",
                      "Index Searches": 1,
                      "Shared Hit Blocks": 0,
                      "Shared Read Blocks": 0,
                      "Shared Dirtied Blocks": 0,
                      "Shared Written Blocks": 0,
                      "Local Hit Blocks": 3,
                      "Local Read Blocks": 0,
                      "Local Dirtied Blocks": 0,
                      "Local Written Blocks": 0,
                      "Temp Read Blocks": 0,
                      "Temp Written Blocks": 0
                    }
                  ]
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.056,
        "Triggers": [],
        "Execution Time": 0.048
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.052,
      "execution_time_ms": 0.042,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.029,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.028,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.022,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer_date",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.007,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.027,
          "Actual Total Time": 0.029,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 68.07,
              "Total Cost": 68.11,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.027,
              "Actual Total Time": 0.028,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Heap Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 4.55,
                  "Total Cost": 67.75,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 0.016,
                  "Actual Total Time": 0.022,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Recheck Cond": "(customer_id = 8)",
                  "Rows Removed by Index Recheck": 0,
                  "Exact Heap Blocks": 12,
                  "Lossy Heap Blocks": 0,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 15,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0,
                  "Plans": [
                    {
                      "Node Type": "Bitmap Index Scan",
                      "Parent Relationship": "Outer",
                      "Parallel Aware": false,
                      "Async Capable": false,
                      "Index Name": "idx_bench_customer_date",
                      "Startup Cost": 0.0,
                      "Total Cost": 4.55,
                      "Plan Rows": 16,
                      "Plan Width": 0,
                      "Actual Startup Time": 0.007,
                      "Actual Total Time": 0.007,
                      "Actual Rows": 12.0,
                      "Actual Loops": 1,
                      "Disabled": false,
                      "Index Cond": "(customer_id = 8)",
                      "Index Searches": 1,
                      "Shared Hit Blocks": 0,
                      "Shared Read Blocks": 0,
                      "Shared Dirtied Blocks": 0,
                      "Shared Written Blocks": 0,
                      "Local Hit Blocks": 3,
                      "Local Read Blocks": 0,
                      "Local Dirtied Blocks": 0,
                      "Local Written Blocks": 0,
                      "Temp Read Blocks": 0,
                      "Temp Written Blocks": 0
                    }
                  ]
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.052,
        "Triggers": [],
        "Execution Time": 0.042
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.046,
      "execution_time_ms": 0.038,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.026,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.025,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.019,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer_date",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.006,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.025,
          "Actual Total Time": 0.026,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 68.07,
              "Total Cost": 68.11,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.024,
              "Actual Total Time": 0.025,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Heap Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 4.55,
                  "Total Cost": 67.75,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 0.014,
                  "Actual Total Time": 0.019,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Recheck Cond": "(customer_id = 8)",
                  "Rows Removed by Index Recheck": 0,
                  "Exact Heap Blocks": 12,
                  "Lossy Heap Blocks": 0,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 15,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0,
                  "Plans": [
                    {
                      "Node Type": "Bitmap Index Scan",
                      "Parent Relationship": "Outer",
                      "Parallel Aware": false,
                      "Async Capable": false,
                      "Index Name": "idx_bench_customer_date",
                      "Startup Cost": 0.0,
                      "Total Cost": 4.55,
                      "Plan Rows": 16,
                      "Plan Width": 0,
                      "Actual Startup Time": 0.006,
                      "Actual Total Time": 0.006,
                      "Actual Rows": 12.0,
                      "Actual Loops": 1,
                      "Disabled": false,
                      "Index Cond": "(customer_id = 8)",
                      "Index Searches": 1,
                      "Shared Hit Blocks": 0,
                      "Shared Read Blocks": 0,
                      "Shared Dirtied Blocks": 0,
                      "Shared Written Blocks": 0,
                      "Local Hit Blocks": 3,
                      "Local Read Blocks": 0,
                      "Local Dirtied Blocks": 0,
                      "Local Written Blocks": 0,
                      "Temp Read Blocks": 0,
                      "Temp Written Blocks": 0
                    }
                  ]
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.046,
        "Triggers": [],
        "Execution Time": 0.038
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.051,
      "execution_time_ms": 0.041,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.028,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.027,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.021,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer_date",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.006,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.027,
          "Actual Total Time": 0.028,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 68.07,
              "Total Cost": 68.11,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.026,
              "Actual Total Time": 0.027,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Heap Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 4.55,
                  "Total Cost": 67.75,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 0.015,
                  "Actual Total Time": 0.021,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Recheck Cond": "(customer_id = 8)",
                  "Rows Removed by Index Recheck": 0,
                  "Exact Heap Blocks": 12,
                  "Lossy Heap Blocks": 0,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 15,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0,
                  "Plans": [
                    {
                      "Node Type": "Bitmap Index Scan",
                      "Parent Relationship": "Outer",
                      "Parallel Aware": false,
                      "Async Capable": false,
                      "Index Name": "idx_bench_customer_date",
                      "Startup Cost": 0.0,
                      "Total Cost": 4.55,
                      "Plan Rows": 16,
                      "Plan Width": 0,
                      "Actual Startup Time": 0.006,
                      "Actual Total Time": 0.006,
                      "Actual Rows": 12.0,
                      "Actual Loops": 1,
                      "Disabled": false,
                      "Index Cond": "(customer_id = 8)",
                      "Index Searches": 1,
                      "Shared Hit Blocks": 0,
                      "Shared Read Blocks": 0,
                      "Shared Dirtied Blocks": 0,
                      "Shared Written Blocks": 0,
                      "Local Hit Blocks": 3,
                      "Local Read Blocks": 0,
                      "Local Dirtied Blocks": 0,
                      "Local Written Blocks": 0,
                      "Temp Read Blocks": 0,
                      "Temp Written Blocks": 0
                    }
                  ]
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.051,
        "Triggers": [],
        "Execution Time": 0.041
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.063,
      "execution_time_ms": 0.058,
      "plan_nodes": [
        {
          "node_type": "Limit",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.042,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Sort",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.04,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.031,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_customer_date",
          "estimated_rows": 16,
          "actual_rows": 12.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.01,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 15,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Limit",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 68.07,
          "Total Cost": 68.11,
          "Plan Rows": 16,
          "Plan Width": 33,
          "Actual Startup Time": 0.04,
          "Actual Total Time": 0.042,
          "Actual Rows": 12.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 15,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Sort",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Startup Cost": 68.07,
              "Total Cost": 68.11,
              "Plan Rows": 16,
              "Plan Width": 33,
              "Actual Startup Time": 0.039,
              "Actual Total Time": 0.04,
              "Actual Rows": 12.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Sort Key": [
                "order_date DESC",
                "order_id DESC"
              ],
              "Sort Method": "quicksort",
              "Sort Space Used": 25,
              "Sort Space Type": "Memory",
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 15,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Heap Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Relation Name": "bench_orders",
                  "Alias": "bench_orders",
                  "Startup Cost": 4.55,
                  "Total Cost": 67.75,
                  "Plan Rows": 16,
                  "Plan Width": 33,
                  "Actual Startup Time": 0.022,
                  "Actual Total Time": 0.031,
                  "Actual Rows": 12.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Recheck Cond": "(customer_id = 8)",
                  "Rows Removed by Index Recheck": 0,
                  "Exact Heap Blocks": 12,
                  "Lossy Heap Blocks": 0,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 15,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0,
                  "Plans": [
                    {
                      "Node Type": "Bitmap Index Scan",
                      "Parent Relationship": "Outer",
                      "Parallel Aware": false,
                      "Async Capable": false,
                      "Index Name": "idx_bench_customer_date",
                      "Startup Cost": 0.0,
                      "Total Cost": 4.55,
                      "Plan Rows": 16,
                      "Plan Width": 0,
                      "Actual Startup Time": 0.009,
                      "Actual Total Time": 0.01,
                      "Actual Rows": 12.0,
                      "Actual Loops": 1,
                      "Disabled": false,
                      "Index Cond": "(customer_id = 8)",
                      "Index Searches": 1,
                      "Shared Hit Blocks": 0,
                      "Shared Read Blocks": 0,
                      "Shared Dirtied Blocks": 0,
                      "Shared Written Blocks": 0,
                      "Local Hit Blocks": 3,
                      "Local Read Blocks": 0,
                      "Local Dirtied Blocks": 0,
                      "Local Written Blocks": 0,
                      "Temp Read Blocks": 0,
                      "Temp Written Blocks": 0
                    }
                  ]
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.063,
        "Triggers": [],
        "Execution Time": 0.058
      },
      "repetition": 5
    }
  ]
}
```

</details>

### Order date filtering

**Index definition:**

```sql
CREATE INDEX idx_bench_order_date
                ON pg_temp.bench_orders
                (order_date)
```

**Index metadata:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "index_name": "idx_bench_order_date",
  "index_type": "Single-column B-tree",
  "creation_seconds": 1.685933,
  "size_bytes": 43892736,
  "size_mib": 41.8594
}
```

</details>

**Before indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "Before index",
  "repetitions": 5,
  "median_execution_ms": 484.717,
  "average_execution_ms": 485.2658,
  "minimum_execution_ms": 398.329,
  "maximum_execution_ms": 575.806,
  "standard_deviation_ms": 66.60388228699586,
  "median_planning_ms": 0.076,
  "scan_types": [
    "Seq Scan"
  ],
  "used_indexes": [],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 0,
    "Local Read Blocks": 37056,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 66844.89,
      "Total Cost": 66844.9,
      "Plan Rows": 1,
      "Plan Width": 40,
      "Actual Startup Time": 484.687,
      "Actual Total Time": 484.688,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 37056,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Seq Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_orders",
          "Alias": "bench_orders",
          "Startup Cost": 0.0,
          "Total Cost": 66554.73,
          "Plan Rows": 58031,
          "Plan Width": 8,
          "Actual Startup Time": 0.066,
          "Actual Total Time": 471.128,
          "Actual Rows": 58119.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
          "Rows Removed by Filter": 1908338,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.089,
    "Triggers": [],
    "Execution Time": 484.717
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "542dc298f26fdb91908f853ce15ddeb35e2fd0e3c01928f617098fd30ad28521",
    "result": [
      [
        58119,
        "5662339080.97"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.086,
      "execution_time_ms": 398.329,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 398.298,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 58031,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 388.563,
          "rows_removed_by_filter": 1908338
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 66844.89,
          "Total Cost": 66844.9,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 398.297,
          "Actual Total Time": 398.298,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 66554.73,
              "Plan Rows": 58031,
              "Plan Width": 8,
              "Actual Startup Time": 0.074,
              "Actual Total Time": 388.563,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Filter": 1908338,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.086,
        "Triggers": [],
        "Execution Time": 398.329
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.073,
      "execution_time_ms": 515.233,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 515.204,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 58031,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 500.901,
          "rows_removed_by_filter": 1908338
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 66844.89,
          "Total Cost": 66844.9,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 515.203,
          "Actual Total Time": 515.204,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 66554.73,
              "Plan Rows": 58031,
              "Plan Width": 8,
              "Actual Startup Time": 0.053,
              "Actual Total Time": 500.901,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Filter": 1908338,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.073,
        "Triggers": [],
        "Execution Time": 515.233
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.074,
      "execution_time_ms": 575.806,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 575.776,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 58031,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 562.815,
          "rows_removed_by_filter": 1908338
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 66844.89,
          "Total Cost": 66844.9,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 575.775,
          "Actual Total Time": 575.776,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 66554.73,
              "Plan Rows": 58031,
              "Plan Width": 8,
              "Actual Startup Time": 0.05,
              "Actual Total Time": 562.815,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Filter": 1908338,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.074,
        "Triggers": [],
        "Execution Time": 575.806
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.076,
      "execution_time_ms": 452.244,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 452.21,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 58031,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 439.77,
          "rows_removed_by_filter": 1908338
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 66844.89,
          "Total Cost": 66844.9,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 452.208,
          "Actual Total Time": 452.21,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 66554.73,
              "Plan Rows": 58031,
              "Plan Width": 8,
              "Actual Startup Time": 0.057,
              "Actual Total Time": 439.77,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Filter": 1908338,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.076,
        "Triggers": [],
        "Execution Time": 452.244
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.089,
      "execution_time_ms": 484.717,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 484.688,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 58031,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 471.128,
          "rows_removed_by_filter": 1908338
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 37056,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 66844.89,
          "Total Cost": 66844.9,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 484.687,
          "Actual Total Time": 484.688,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 37056,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 0.0,
              "Total Cost": 66554.73,
              "Plan Rows": 58031,
              "Plan Width": 8,
              "Actual Startup Time": 0.066,
              "Actual Total Time": 471.128,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Filter": 1908338,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 37056,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.089,
        "Triggers": [],
        "Execution Time": 484.717
      },
      "repetition": 5
    }
  ]
}
```

</details>

**After indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "After index",
  "repetitions": 5,
  "median_execution_ms": 295.851,
  "average_execution_ms": 293.4548,
  "minimum_execution_ms": 270.974,
  "maximum_execution_ms": 302.725,
  "standard_deviation_ms": 13.032657123549292,
  "median_planning_ms": 0.203,
  "scan_types": [
    "Bitmap Heap Scan",
    "Bitmap Index Scan"
  ],
  "used_indexes": [
    "idx_bench_order_date"
  ],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 3,
    "Local Read Blocks": 29588,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 41110.31,
      "Total Cost": 41110.32,
      "Plan Rows": 1,
      "Plan Width": 40,
      "Actual Startup Time": 295.595,
      "Actual Total Time": 295.597,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 3,
      "Local Read Blocks": 29588,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Bitmap Heap Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_orders",
          "Alias": "bench_orders",
          "Startup Cost": 1193.28,
          "Total Cost": 40828.92,
          "Plan Rows": 56278,
          "Plan Width": 8,
          "Actual Startup Time": 12.301,
          "Actual Total Time": 278.543,
          "Actual Rows": 58119.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
          "Rows Removed by Index Recheck": 0,
          "Exact Heap Blocks": 29442,
          "Lossy Heap Blocks": 0,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Index Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Index Name": "idx_bench_order_date",
              "Startup Cost": 0.0,
              "Total Cost": 1179.21,
              "Plan Rows": 56278,
              "Plan Width": 0,
              "Actual Startup Time": 7.16,
              "Actual Total Time": 7.16,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Index Searches": 1,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 146,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 4,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.186,
    "Triggers": [],
    "Execution Time": 295.851
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "542dc298f26fdb91908f853ce15ddeb35e2fd0e3c01928f617098fd30ad28521",
    "result": [
      [
        58119,
        "5662339080.97"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.232,
      "execution_time_ms": 295.408,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 295.142,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 278.609,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_order_date",
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 10.226,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 3,
        "Local Read Blocks": 29588,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 41110.31,
          "Total Cost": 41110.32,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 295.141,
          "Actual Total Time": 295.142,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 1193.28,
              "Total Cost": 40828.92,
              "Plan Rows": 56278,
              "Plan Width": 8,
              "Actual Startup Time": 16.218,
              "Actual Total Time": 278.609,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 29442,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 29588,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_order_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 1179.21,
                  "Plan Rows": 56278,
                  "Plan Width": 0,
                  "Actual Startup Time": 10.226,
                  "Actual Total Time": 10.226,
                  "Actual Rows": 58119.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 146,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 4,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.232,
        "Triggers": [],
        "Execution Time": 295.408
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.199,
      "execution_time_ms": 302.725,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 302.453,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 285.634,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_order_date",
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 9.139,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 3,
        "Local Read Blocks": 29588,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 41110.31,
          "Total Cost": 41110.32,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 302.452,
          "Actual Total Time": 302.453,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 1193.28,
              "Total Cost": 40828.92,
              "Plan Rows": 56278,
              "Plan Width": 8,
              "Actual Startup Time": 15.929,
              "Actual Total Time": 285.634,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 29442,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 29588,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_order_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 1179.21,
                  "Plan Rows": 56278,
                  "Plan Width": 0,
                  "Actual Startup Time": 9.139,
                  "Actual Total Time": 9.139,
                  "Actual Rows": 58119.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 146,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 4,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.199,
        "Triggers": [],
        "Execution Time": 302.725
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.861,
      "execution_time_ms": 302.316,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 302.055,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 285.009,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_order_date",
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 8.138,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 3,
        "Local Read Blocks": 29588,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 41110.31,
          "Total Cost": 41110.32,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 302.053,
          "Actual Total Time": 302.055,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 1193.28,
              "Total Cost": 40828.92,
              "Plan Rows": 56278,
              "Plan Width": 8,
              "Actual Startup Time": 14.462,
              "Actual Total Time": 285.009,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 29442,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 29588,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_order_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 1179.21,
                  "Plan Rows": 56278,
                  "Plan Width": 0,
                  "Actual Startup Time": 8.138,
                  "Actual Total Time": 8.138,
                  "Actual Rows": 58119.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 146,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 4,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.861,
        "Triggers": [],
        "Execution Time": 302.316
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.203,
      "execution_time_ms": 270.974,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 270.73,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 256.308,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_order_date",
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 7.15,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 3,
        "Local Read Blocks": 29588,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 41110.31,
          "Total Cost": 41110.32,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 270.729,
          "Actual Total Time": 270.73,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 1193.28,
              "Total Cost": 40828.92,
              "Plan Rows": 56278,
              "Plan Width": 8,
              "Actual Startup Time": 11.938,
              "Actual Total Time": 256.308,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 29442,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 29588,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_order_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 1179.21,
                  "Plan Rows": 56278,
                  "Plan Width": 0,
                  "Actual Startup Time": 7.149,
                  "Actual Total Time": 7.15,
                  "Actual Rows": 58119.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 146,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 4,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.203,
        "Triggers": [],
        "Execution Time": 270.974
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.186,
      "execution_time_ms": 295.851,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 295.597,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_orders",
          "index_name": null,
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 278.543,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_order_date",
          "estimated_rows": 56278,
          "actual_rows": 58119.0,
          "actual_loops": 1,
          "actual_total_time_ms": 7.16,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 3,
        "Local Read Blocks": 29588,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 41110.31,
          "Total Cost": 41110.32,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 295.595,
          "Actual Total Time": 295.597,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 3,
          "Local Read Blocks": 29588,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_orders",
              "Alias": "bench_orders",
              "Startup Cost": 1193.28,
              "Total Cost": 40828.92,
              "Plan Rows": 56278,
              "Plan Width": 8,
              "Actual Startup Time": 12.301,
              "Actual Total Time": 278.543,
              "Actual Rows": 58119.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 29442,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 29588,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_order_date",
                  "Startup Cost": 0.0,
                  "Total Cost": 1179.21,
                  "Plan Rows": 56278,
                  "Plan Width": 0,
                  "Actual Startup Time": 7.16,
                  "Actual Total Time": 7.16,
                  "Actual Rows": 58119.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((order_date >= '2026-11-30 23:59:56'::timestamp without time zone) AND (order_date < '2026-12-01 23:59:56'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 146,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 4,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.186,
        "Triggers": [],
        "Execution Time": 295.851
      },
      "repetition": 5
    }
  ]
}
```

</details>

### Failed payment lookup

**Index definition:**

```sql
CREATE INDEX idx_bench_failed_payments
                ON pg_temp.bench_payments
                (payment_date)
                WHERE payment_status = 'Failed'
```

**Index metadata:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "index_name": "idx_bench_failed_payments",
  "index_type": "Partial B-tree",
  "creation_seconds": 0.834147,
  "size_bytes": 4833280,
  "size_mib": 4.6094
}
```

</details>

**Before indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "Before index",
  "repetitions": 5,
  "median_execution_ms": 638.107,
  "average_execution_ms": 629.9638,
  "minimum_execution_ms": 587.835,
  "maximum_execution_ms": 671.61,
  "standard_deviation_ms": 32.035745452540965,
  "median_planning_ms": 0.083,
  "scan_types": [
    "Seq Scan"
  ],
  "used_indexes": [],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 0,
    "Local Read Blocks": 40704,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 81476.88,
      "Total Cost": 81476.89,
      "Plan Rows": 1,
      "Plan Width": 40,
      "Actual Startup Time": 638.064,
      "Actual Total Time": 638.065,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 40704,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Seq Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_payments",
          "Alias": "bench_payments",
          "Startup Cost": 0.0,
          "Total Cost": 81472.72,
          "Plan Rows": 832,
          "Plan Width": 8,
          "Actual Startup Time": 0.279,
          "Actual Total Time": 637.651,
          "Actual Rows": 585.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
          "Rows Removed by Filter": 2329034,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.107,
    "Triggers": [],
    "Execution Time": 638.107
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "9b9e7fdc69f68722e9b938bee7b44c6cf8f590f28930b5045eacb6627803ef61",
    "result": [
      [
        585,
        "52811659.22"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.078,
      "execution_time_ms": 671.61,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 671.576,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 832,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 671.141,
          "rows_removed_by_filter": 2329034
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 40704,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 81476.88,
          "Total Cost": 81476.89,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 671.574,
          "Actual Total Time": 671.576,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 0.0,
              "Total Cost": 81472.72,
              "Plan Rows": 832,
              "Plan Width": 8,
              "Actual Startup Time": 0.183,
              "Actual Total Time": 671.141,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Filter": 2329034,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 40704,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.078,
        "Triggers": [],
        "Execution Time": 671.61
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.083,
      "execution_time_ms": 610.318,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 610.289,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 832,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 609.974,
          "rows_removed_by_filter": 2329034
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 40704,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 81476.88,
          "Total Cost": 81476.89,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 610.288,
          "Actual Total Time": 610.289,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 0.0,
              "Total Cost": 81472.72,
              "Plan Rows": 832,
              "Plan Width": 8,
              "Actual Startup Time": 0.182,
              "Actual Total Time": 609.974,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Filter": 2329034,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 40704,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.083,
        "Triggers": [],
        "Execution Time": 610.318
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.087,
      "execution_time_ms": 641.949,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 641.919,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 832,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 641.737,
          "rows_removed_by_filter": 2329034
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 40704,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 81476.88,
          "Total Cost": 81476.89,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 641.919,
          "Actual Total Time": 641.919,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 0.0,
              "Total Cost": 81472.72,
              "Plan Rows": 832,
              "Plan Width": 8,
              "Actual Startup Time": 0.181,
              "Actual Total Time": 641.737,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Filter": 2329034,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 40704,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.087,
        "Triggers": [],
        "Execution Time": 641.949
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.08,
      "execution_time_ms": 587.835,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 587.806,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 832,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 587.501,
          "rows_removed_by_filter": 2329034
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 40704,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 81476.88,
          "Total Cost": 81476.89,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 587.805,
          "Actual Total Time": 587.806,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 0.0,
              "Total Cost": 81472.72,
              "Plan Rows": 832,
              "Plan Width": 8,
              "Actual Startup Time": 0.188,
              "Actual Total Time": 587.501,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Filter": 2329034,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 40704,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.08,
        "Triggers": [],
        "Execution Time": 587.835
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.107,
      "execution_time_ms": 638.107,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 638.065,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 832,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 637.651,
          "rows_removed_by_filter": 2329034
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 40704,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 81476.88,
          "Total Cost": 81476.89,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 638.064,
          "Actual Total Time": 638.065,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 40704,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 0.0,
              "Total Cost": 81472.72,
              "Plan Rows": 832,
              "Plan Width": 8,
              "Actual Startup Time": 0.279,
              "Actual Total Time": 637.651,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Filter": 2329034,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 40704,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.107,
        "Triggers": [],
        "Execution Time": 638.107
      },
      "repetition": 5
    }
  ]
}
```

</details>

**After indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "After index",
  "repetitions": 5,
  "median_execution_ms": 0.639,
  "average_execution_ms": 0.5818,
  "minimum_execution_ms": 0.406,
  "maximum_execution_ms": 0.728,
  "standard_deviation_ms": 0.13565102284907402,
  "median_planning_ms": 0.092,
  "scan_types": [
    "Bitmap Heap Scan",
    "Bitmap Index Scan"
  ],
  "used_indexes": [
    "idx_bench_failed_payments"
  ],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 567,
    "Local Read Blocks": 0,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 2216.64,
      "Total Cost": 2216.65,
      "Plan Rows": 1,
      "Plan Width": 40,
      "Actual Startup Time": 0.613,
      "Actual Total Time": 0.613,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 567,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Bitmap Heap Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_payments",
          "Alias": "bench_payments",
          "Startup Cost": 14.63,
          "Total Cost": 2213.6,
          "Plan Rows": 606,
          "Plan Width": 8,
          "Actual Startup Time": 0.132,
          "Actual Total Time": 0.467,
          "Actual Rows": 585.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
          "Rows Removed by Index Recheck": 0,
          "Exact Heap Blocks": 562,
          "Lossy Heap Blocks": 0,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Index Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Index Name": "idx_bench_failed_payments",
              "Startup Cost": 0.0,
              "Total Cost": 14.48,
              "Plan Rows": 606,
              "Plan Width": 0,
              "Actual Startup Time": 0.066,
              "Actual Total Time": 0.066,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
              "Index Searches": 1,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 5,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.06,
    "Triggers": [],
    "Execution Time": 0.639
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "9b9e7fdc69f68722e9b938bee7b44c6cf8f590f28930b5045eacb6627803ef61",
    "result": [
      [
        585,
        "52811659.22"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.092,
      "execution_time_ms": 0.474,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.449,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.366,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_failed_payments",
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.065,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 567,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 2216.64,
          "Total Cost": 2216.65,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 0.448,
          "Actual Total Time": 0.449,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 14.63,
              "Total Cost": 2213.6,
              "Plan Rows": 606,
              "Plan Width": 8,
              "Actual Startup Time": 0.133,
              "Actual Total Time": 0.366,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 562,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 567,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_failed_payments",
                  "Startup Cost": 0.0,
                  "Total Cost": 14.48,
                  "Plan Rows": 606,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.065,
                  "Actual Total Time": 0.065,
                  "Actual Rows": 585.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 5,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.092,
        "Triggers": [],
        "Execution Time": 0.474
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.06,
      "execution_time_ms": 0.639,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.613,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.467,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_failed_payments",
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.066,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 567,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 2216.64,
          "Total Cost": 2216.65,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 0.613,
          "Actual Total Time": 0.613,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 14.63,
              "Total Cost": 2213.6,
              "Plan Rows": 606,
              "Plan Width": 8,
              "Actual Startup Time": 0.132,
              "Actual Total Time": 0.467,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 562,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 567,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_failed_payments",
                  "Startup Cost": 0.0,
                  "Total Cost": 14.48,
                  "Plan Rows": 606,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.066,
                  "Actual Total Time": 0.066,
                  "Actual Rows": 585.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 5,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.06,
        "Triggers": [],
        "Execution Time": 0.639
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.093,
      "execution_time_ms": 0.662,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.636,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.477,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_failed_payments",
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.079,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 567,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 2216.64,
          "Total Cost": 2216.65,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 0.635,
          "Actual Total Time": 0.636,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 14.63,
              "Total Cost": 2213.6,
              "Plan Rows": 606,
              "Plan Width": 8,
              "Actual Startup Time": 0.16,
              "Actual Total Time": 0.477,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 562,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 567,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_failed_payments",
                  "Startup Cost": 0.0,
                  "Total Cost": 14.48,
                  "Plan Rows": 606,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.079,
                  "Actual Total Time": 0.079,
                  "Actual Rows": 585.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 5,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.093,
        "Triggers": [],
        "Execution Time": 0.662
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.096,
      "execution_time_ms": 0.728,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.702,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.527,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_failed_payments",
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.085,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 567,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 2216.64,
          "Total Cost": 2216.65,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 0.701,
          "Actual Total Time": 0.702,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 14.63,
              "Total Cost": 2213.6,
              "Plan Rows": 606,
              "Plan Width": 8,
              "Actual Startup Time": 0.186,
              "Actual Total Time": 0.527,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 562,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 567,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_failed_payments",
                  "Startup Cost": 0.0,
                  "Total Cost": 14.48,
                  "Plan Rows": 606,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.085,
                  "Actual Total Time": 0.085,
                  "Actual Rows": 585.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 5,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.096,
        "Triggers": [],
        "Execution Time": 0.728
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.064,
      "execution_time_ms": 0.406,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.389,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_payments",
          "index_name": null,
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.301,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_failed_payments",
          "estimated_rows": 606,
          "actual_rows": 585.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.057,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 567,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 2216.64,
          "Total Cost": 2216.65,
          "Plan Rows": 1,
          "Plan Width": 40,
          "Actual Startup Time": 0.388,
          "Actual Total Time": 0.389,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 567,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_payments",
              "Alias": "bench_payments",
              "Startup Cost": 14.63,
              "Total Cost": 2213.6,
              "Plan Rows": 606,
              "Plan Width": 8,
              "Actual Startup Time": 0.116,
              "Actual Total Time": 0.301,
              "Actual Rows": 585.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone) AND ((payment_status)::text = 'Failed'::text))",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 562,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 567,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_failed_payments",
                  "Startup Cost": 0.0,
                  "Total Cost": 14.48,
                  "Plan Rows": 606,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.056,
                  "Actual Total Time": 0.057,
                  "Actual Rows": 585.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "((payment_date >= '2026-11-14 23:03:03'::timestamp without time zone) AND (payment_date < '2026-11-21 23:03:03'::timestamp without time zone))",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 5,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.064,
        "Triggers": [],
        "Execution Time": 0.406
      },
      "repetition": 5
    }
  ]
}
```

</details>

### Product sales lookup

**Index definition:**

```sql
CREATE INDEX idx_bench_product
                ON pg_temp.bench_order_items
                (product_id)
```

**Index metadata:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "index_name": "idx_bench_product",
  "index_type": "Single-column B-tree",
  "creation_seconds": 4.264902,
  "size_bytes": 34365440,
  "size_mib": 32.7734
}
```

</details>

**Before indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "Before index",
  "repetitions": 5,
  "median_execution_ms": 904.559,
  "average_execution_ms": 898.588,
  "minimum_execution_ms": 863.082,
  "maximum_execution_ms": 938.051,
  "standard_deviation_ms": 28.037333040073577,
  "median_planning_ms": 0.075,
  "scan_types": [
    "Seq Scan"
  ],
  "used_indexes": [],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 0,
    "Local Read Blocks": 68544,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 128637.76,
      "Total Cost": 128637.77,
      "Plan Rows": 1,
      "Plan Width": 48,
      "Actual Startup Time": 904.524,
      "Actual Total Time": 904.525,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 68544,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Seq Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_order_items",
          "Alias": "bench_order_items",
          "Startup Cost": 0.0,
          "Total Cost": 128637.24,
          "Plan Rows": 70,
          "Plan Width": 11,
          "Actual Startup Time": 18.451,
          "Actual Total Time": 904.02,
          "Actual Rows": 108.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Filter": "(product_id = 2)",
          "Rows Removed by Filter": 4806206,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.074,
    "Triggers": [],
    "Execution Time": 904.559
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "69a37c4f13c438dd1e6414b6639794f1876dc0409b396b1eb49b174466fd3a2f",
    "result": [
      [
        108,
        177,
        "9753833.15"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.074,
      "execution_time_ms": 904.559,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 904.525,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 70,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 904.02,
          "rows_removed_by_filter": 4806206
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 68544,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 128637.76,
          "Total Cost": 128637.77,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 904.524,
          "Actual Total Time": 904.525,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 0.0,
              "Total Cost": 128637.24,
              "Plan Rows": 70,
              "Plan Width": 11,
              "Actual Startup Time": 18.451,
              "Actual Total Time": 904.02,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(product_id = 2)",
              "Rows Removed by Filter": 4806206,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 68544,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.074,
        "Triggers": [],
        "Execution Time": 904.559
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.103,
      "execution_time_ms": 904.611,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 904.57,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 70,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 904.091,
          "rows_removed_by_filter": 4806206
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 68544,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 128637.76,
          "Total Cost": 128637.77,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 904.57,
          "Actual Total Time": 904.57,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 0.0,
              "Total Cost": 128637.24,
              "Plan Rows": 70,
              "Plan Width": 11,
              "Actual Startup Time": 18.1,
              "Actual Total Time": 904.091,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(product_id = 2)",
              "Rows Removed by Filter": 4806206,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 68544,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.103,
        "Triggers": [],
        "Execution Time": 904.611
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.071,
      "execution_time_ms": 863.082,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 863.053,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 70,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 862.564,
          "rows_removed_by_filter": 4806206
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 68544,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 128637.76,
          "Total Cost": 128637.77,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 863.052,
          "Actual Total Time": 863.053,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 0.0,
              "Total Cost": 128637.24,
              "Plan Rows": 70,
              "Plan Width": 11,
              "Actual Startup Time": 15.184,
              "Actual Total Time": 862.564,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(product_id = 2)",
              "Rows Removed by Filter": 4806206,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 68544,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.071,
        "Triggers": [],
        "Execution Time": 863.082
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.081,
      "execution_time_ms": 938.051,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 938.014,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 70,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 937.438,
          "rows_removed_by_filter": 4806206
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 68544,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 128637.76,
          "Total Cost": 128637.77,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 938.013,
          "Actual Total Time": 938.014,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 0.0,
              "Total Cost": 128637.24,
              "Plan Rows": 70,
              "Plan Width": 11,
              "Actual Startup Time": 16.214,
              "Actual Total Time": 937.438,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(product_id = 2)",
              "Rows Removed by Filter": 4806206,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 68544,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.081,
        "Triggers": [],
        "Execution Time": 938.051
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.075,
      "execution_time_ms": 882.637,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 882.606,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Seq Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 70,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 882.07,
          "rows_removed_by_filter": 4806206
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 0,
        "Local Read Blocks": 68544,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 128637.76,
          "Total Cost": 128637.77,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 882.605,
          "Actual Total Time": 882.606,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 68544,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Seq Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 0.0,
              "Total Cost": 128637.24,
              "Plan Rows": 70,
              "Plan Width": 11,
              "Actual Startup Time": 16.72,
              "Actual Total Time": 882.07,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Filter": "(product_id = 2)",
              "Rows Removed by Filter": 4806206,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 0,
              "Local Read Blocks": 68544,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.075,
        "Triggers": [],
        "Execution Time": 882.637
      },
      "repetition": 5
    }
  ]
}
```

</details>

**After indexing:**

<details>
<summary>View recorded benchmark details</summary>

```json
{
  "stage": "After index",
  "repetitions": 5,
  "median_execution_ms": 0.103,
  "average_execution_ms": 0.1056,
  "minimum_execution_ms": 0.088,
  "maximum_execution_ms": 0.123,
  "standard_deviation_ms": 0.015931101656822103,
  "median_planning_ms": 0.048,
  "scan_types": [
    "Bitmap Heap Scan",
    "Bitmap Index Scan"
  ],
  "used_indexes": [
    "idx_bench_product"
  ],
  "representative_buffer_usage": {
    "Shared Hit Blocks": 0,
    "Shared Read Blocks": 0,
    "Shared Dirtied Blocks": 0,
    "Shared Written Blocks": 0,
    "Local Hit Blocks": 111,
    "Local Read Blocks": 0,
    "Local Dirtied Blocks": 0,
    "Local Written Blocks": 0,
    "Temp Read Blocks": 0,
    "Temp Written Blocks": 0
  },
  "representative_plan": {
    "Plan": {
      "Node Type": "Aggregate",
      "Strategy": "Plain",
      "Partial Mode": "Simple",
      "Parallel Aware": false,
      "Async Capable": false,
      "Startup Cost": 275.78,
      "Total Cost": 275.79,
      "Plan Rows": 1,
      "Plan Width": 48,
      "Actual Startup Time": 0.085,
      "Actual Total Time": 0.085,
      "Actual Rows": 1.0,
      "Actual Loops": 1,
      "Disabled": false,
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 111,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0,
      "Plans": [
        {
          "Node Type": "Bitmap Heap Scan",
          "Parent Relationship": "Outer",
          "Parallel Aware": false,
          "Async Capable": false,
          "Relation Name": "bench_order_items",
          "Alias": "bench_order_items",
          "Startup Cost": 4.97,
          "Total Cost": 275.26,
          "Plan Rows": 69,
          "Plan Width": 11,
          "Actual Startup Time": 0.026,
          "Actual Total Time": 0.064,
          "Actual Rows": 108.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Recheck Cond": "(product_id = 2)",
          "Rows Removed by Index Recheck": 0,
          "Exact Heap Blocks": 108,
          "Lossy Heap Blocks": 0,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Index Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Index Name": "idx_bench_product",
              "Startup Cost": 0.0,
              "Total Cost": 4.95,
              "Plan Rows": 69,
              "Plan Width": 0,
              "Actual Startup Time": 0.01,
              "Actual Total Time": 0.01,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Index Cond": "(product_id = 2)",
              "Index Searches": 1,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 3,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0
            }
          ]
        }
      ]
    },
    "Planning": {
      "Shared Hit Blocks": 0,
      "Shared Read Blocks": 0,
      "Shared Dirtied Blocks": 0,
      "Shared Written Blocks": 0,
      "Local Hit Blocks": 0,
      "Local Read Blocks": 0,
      "Local Dirtied Blocks": 0,
      "Local Written Blocks": 0,
      "Temp Read Blocks": 0,
      "Temp Written Blocks": 0
    },
    "Planning Time": 0.049,
    "Triggers": [],
    "Execution Time": 0.103
  },
  "query_result": {
    "result_rows": 1,
    "checksum": "69a37c4f13c438dd1e6414b6639794f1876dc0409b396b1eb49b174466fd3a2f",
    "result": [
      [
        108,
        177,
        "9753833.15"
      ]
    ]
  },
  "trials": [
    {
      "planning_time_ms": 0.054,
      "execution_time_ms": 0.123,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.105,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.082,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_product",
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.012,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 111,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 275.78,
          "Total Cost": 275.79,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 0.104,
          "Actual Total Time": 0.105,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 4.97,
              "Total Cost": 275.26,
              "Plan Rows": 69,
              "Plan Width": 11,
              "Actual Startup Time": 0.028,
              "Actual Total Time": 0.082,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(product_id = 2)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 108,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 111,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_product",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.95,
                  "Plan Rows": 69,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.012,
                  "Actual Total Time": 0.012,
                  "Actual Rows": 108.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(product_id = 2)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.054,
        "Triggers": [],
        "Execution Time": 0.123
      },
      "repetition": 1
    },
    {
      "planning_time_ms": 0.049,
      "execution_time_ms": 0.103,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.085,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.064,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_product",
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.01,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 111,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 275.78,
          "Total Cost": 275.79,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 0.085,
          "Actual Total Time": 0.085,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 4.97,
              "Total Cost": 275.26,
              "Plan Rows": 69,
              "Plan Width": 11,
              "Actual Startup Time": 0.026,
              "Actual Total Time": 0.064,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(product_id = 2)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 108,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 111,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_product",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.95,
                  "Plan Rows": 69,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.01,
                  "Actual Total Time": 0.01,
                  "Actual Rows": 108.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(product_id = 2)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.049,
        "Triggers": [],
        "Execution Time": 0.103
      },
      "repetition": 2
    },
    {
      "planning_time_ms": 0.043,
      "execution_time_ms": 0.093,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.078,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.058,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_product",
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.009,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 111,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 275.78,
          "Total Cost": 275.79,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 0.078,
          "Actual Total Time": 0.078,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 4.97,
              "Total Cost": 275.26,
              "Plan Rows": 69,
              "Plan Width": 11,
              "Actual Startup Time": 0.023,
              "Actual Total Time": 0.058,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(product_id = 2)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 108,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 111,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_product",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.95,
                  "Plan Rows": 69,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.009,
                  "Actual Total Time": 0.009,
                  "Actual Rows": 108.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(product_id = 2)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.043,
        "Triggers": [],
        "Execution Time": 0.093
      },
      "repetition": 3
    },
    {
      "planning_time_ms": 0.044,
      "execution_time_ms": 0.088,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.074,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.054,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_product",
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.008,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 111,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 275.78,
          "Total Cost": 275.79,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 0.074,
          "Actual Total Time": 0.074,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 4.97,
              "Total Cost": 275.26,
              "Plan Rows": 69,
              "Plan Width": 11,
              "Actual Startup Time": 0.021,
              "Actual Total Time": 0.054,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(product_id = 2)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 108,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 111,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_product",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.95,
                  "Plan Rows": 69,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.008,
                  "Actual Total Time": 0.008,
                  "Actual Rows": 108.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(product_id = 2)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.044,
        "Triggers": [],
        "Execution Time": 0.088
      },
      "repetition": 4
    },
    {
      "planning_time_ms": 0.048,
      "execution_time_ms": 0.121,
      "plan_nodes": [
        {
          "node_type": "Aggregate",
          "relation_name": null,
          "index_name": null,
          "estimated_rows": 1,
          "actual_rows": 1.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.103,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Heap Scan",
          "relation_name": "bench_order_items",
          "index_name": null,
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.073,
          "rows_removed_by_filter": 0
        },
        {
          "node_type": "Bitmap Index Scan",
          "relation_name": null,
          "index_name": "idx_bench_product",
          "estimated_rows": 69,
          "actual_rows": 108.0,
          "actual_loops": 1,
          "actual_total_time_ms": 0.01,
          "rows_removed_by_filter": 0
        }
      ],
      "buffer_usage": {
        "Shared Hit Blocks": 0,
        "Shared Read Blocks": 0,
        "Shared Dirtied Blocks": 0,
        "Shared Written Blocks": 0,
        "Local Hit Blocks": 111,
        "Local Read Blocks": 0,
        "Local Dirtied Blocks": 0,
        "Local Written Blocks": 0,
        "Temp Read Blocks": 0,
        "Temp Written Blocks": 0
      },
      "full_plan": {
        "Plan": {
          "Node Type": "Aggregate",
          "Strategy": "Plain",
          "Partial Mode": "Simple",
          "Parallel Aware": false,
          "Async Capable": false,
          "Startup Cost": 275.78,
          "Total Cost": 275.79,
          "Plan Rows": 1,
          "Plan Width": 48,
          "Actual Startup Time": 0.103,
          "Actual Total Time": 0.103,
          "Actual Rows": 1.0,
          "Actual Loops": 1,
          "Disabled": false,
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 111,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0,
          "Plans": [
            {
              "Node Type": "Bitmap Heap Scan",
              "Parent Relationship": "Outer",
              "Parallel Aware": false,
              "Async Capable": false,
              "Relation Name": "bench_order_items",
              "Alias": "bench_order_items",
              "Startup Cost": 4.97,
              "Total Cost": 275.26,
              "Plan Rows": 69,
              "Plan Width": 11,
              "Actual Startup Time": 0.026,
              "Actual Total Time": 0.073,
              "Actual Rows": 108.0,
              "Actual Loops": 1,
              "Disabled": false,
              "Recheck Cond": "(product_id = 2)",
              "Rows Removed by Index Recheck": 0,
              "Exact Heap Blocks": 108,
              "Lossy Heap Blocks": 0,
              "Shared Hit Blocks": 0,
              "Shared Read Blocks": 0,
              "Shared Dirtied Blocks": 0,
              "Shared Written Blocks": 0,
              "Local Hit Blocks": 111,
              "Local Read Blocks": 0,
              "Local Dirtied Blocks": 0,
              "Local Written Blocks": 0,
              "Temp Read Blocks": 0,
              "Temp Written Blocks": 0,
              "Plans": [
                {
                  "Node Type": "Bitmap Index Scan",
                  "Parent Relationship": "Outer",
                  "Parallel Aware": false,
                  "Async Capable": false,
                  "Index Name": "idx_bench_product",
                  "Startup Cost": 0.0,
                  "Total Cost": 4.95,
                  "Plan Rows": 69,
                  "Plan Width": 0,
                  "Actual Startup Time": 0.01,
                  "Actual Total Time": 0.01,
                  "Actual Rows": 108.0,
                  "Actual Loops": 1,
                  "Disabled": false,
                  "Index Cond": "(product_id = 2)",
                  "Index Searches": 1,
                  "Shared Hit Blocks": 0,
                  "Shared Read Blocks": 0,
                  "Shared Dirtied Blocks": 0,
                  "Shared Written Blocks": 0,
                  "Local Hit Blocks": 3,
                  "Local Read Blocks": 0,
                  "Local Dirtied Blocks": 0,
                  "Local Written Blocks": 0,
                  "Temp Read Blocks": 0,
                  "Temp Written Blocks": 0
                }
              ]
            }
          ]
        },
        "Planning": {
          "Shared Hit Blocks": 0,
          "Shared Read Blocks": 0,
          "Shared Dirtied Blocks": 0,
          "Shared Written Blocks": 0,
          "Local Hit Blocks": 0,
          "Local Read Blocks": 0,
          "Local Dirtied Blocks": 0,
          "Local Written Blocks": 0,
          "Temp Read Blocks": 0,
          "Temp Written Blocks": 0
        },
        "Planning Time": 0.048,
        "Triggers": [],
        "Execution Time": 0.121
      },
      "repetition": 5
    }
  ]
}
```

</details>

Original execution plan files remain available in `reports/benchmarks/execution_plans/`.

## 8. Historical Pipeline Throughput

| Run | Operation | Status | Processed | Elapsed seconds | Elapsed rows/sec |
| --- | --- | --- | --- | --- | --- |
| 5 | Full pipeline | Success | 10,000,000 | 66,534.2800 | 150.2985 |
| 7 | Incremental loading | Success | 850 | 2.4450 | 347.6483 |
| 8 | Incremental replay | Success | 1,000 | 1.6680 | 599.5204 |
| 9 | Simulated failure | Failed | 0 | 0.5420 | N/A |
| 10 | Recovery replay | Success | 1,000 | 1.9000 | 526.3158 |
| 11 | Rejected record reprocessing | Success | 50 | 0.5710 | 87.5657 |

> Full-run elapsed throughput is not an independently measured uninterrupted processing rate. Active full-pipeline throughput has not been established.

All full-run batches share a completion timestamp. Their overlapping lifecycle durations are excluded from active throughput and bottleneck conclusions.

## 9. Ten-Million-Record Performance Evaluation

| Metric | Result |
| --- | --- |
| Records extracted | 10,000,000 |
| Records staged | 10,000,000 |
| Records processed | 10,000,000 |
| Records accepted | 9,697,561 |
| Records rejected | 302,439 |
| Successful batches | 1,090 |
| Failed batches | 0 |
| Batch success rate | 100.0000% |
| Historical elapsed duration (seconds) | 66,534.280 |
| Historical elapsed throughput | 150.2985 |
| Active full-pipeline throughput | Not established |

## 10. Database Storage Analysis

| Schema | Tables | Table MiB | Index MiB | Total MiB |
| --- | --- | --- | --- | --- |
| audit | 7 | 1,929.29 | 303.41 | 2,232.70 |
| core | 5 | 1,239.97 | 1,218.84 | 2,458.81 |
| staging | 8 | 8,819.15 | 2,187.90 | 11,007.05 |

Total database size: **15.3403 GiB**.

### Current Core Table Counts

| Table | Records |
| --- | --- |
| customers | 496,969 |
| products | 98,752 |
| orders | 1,966,457 |
| order_items | 4,806,314 |
| payments | 2,329,619 |
| total | 9,698,111 |

## 11. Engineering Decisions

### Bulk loading strategy

- **Selected method:** COPY
- **Evidence:** Lowest measured median duration at 100,000 records.
- **Scope:** Tested insertion benchmark workload

### Recommended database batch size

- **Selected chunk size:** 10000
- **Evidence:** Lowest measured Python peak memory among chunk sizes within 5% of the fastest median execution time
- **Scope:** Tested chunk configurations

### Memory and throughput trade-off

- **Memory reduction vs fastest percent:** 59.4543
- **Slowdown vs fastest percent:** 1.89
- **Scope:** Measured Python memory only

### Workload-specific indexing

- **Evidence:** 5 tested queries used their benchmark indexes.
- **Scope:** Temporary benchmark tables and tested queries

### Historical throughput analysis

- **Evidence:** Use recorded pipeline elapsed duration without rerunning the full pipeline.
- **Scope:** Historical execution evidence

### Exclude invalid active batch timing

- **Evidence:** All full-run batches share a completion timestamp. Their lifecycle durations overlap.
- **Scope:** Do not infer active throughput or processing bottlenecks from cumulative lifecycle durations.

## 12. Benchmark Limitations

- Insertion and chunk benchmarks represent the tested synthetic datasets and configurations.
- Benchmark timing boundaries differ between experiments. Consult the original configurations.
- Python memory measurements exclude PostgreSQL server memory and some native allocations.
- Chunk memory was measured once per configuration. The selection tolerance is an engineering criterion, not a universally optimal threshold.
- Index benchmarks used temporary copies of selected core tables rather than modifying permanent indexes.
- Caching, planner behavior, data distribution and temporary-table characteristics affect index results.
- Index maintenance overhead during production writes was not measured by the query benchmark.
- Historical full-run elapsed time may include manual development, verification and execution pauses.
- Cumulative batch lifecycle durations overlap and cannot establish active processing throughput.
- Incremental, replay, recovery and reprocessing operations represent different workloads.
- Database storage measurements include subsequent incremental and reprocessing operations.
- Preserved row counts do not independently prove that every stored field remained unchanged.
- Consolidation verifies existing reports; it does not independently rerun their original experiments.

## 13. Consolidated Verification

| Verification | Result |
| --- | --- |
| 8A report passed | PASS |
| 8A all trials passed | PASS |
| 8A trial count consistent | PASS |
| 8B report passed | PASS |
| 8B all trials passed | PASS |
| 8B trial count consistent | PASS |
| 8B recommended chunk exists | PASS |
| 8C report passed | PASS |
| 8C all benchmarks passed | PASS |
| 8C result count consistent | PASS |
| 8C all query results match | PASS |
| 8C all benchmark indexes used | PASS |
| 8C core counts preserved | PASS |
| 8C permanent indexes preserved | PASS |
| 8D report passed | PASS |
| 8D all original checks passed | PASS |
| 8D expected volume processed | PASS |
| 8D record accounting valid | PASS |
| 8D accepted accounting valid | PASS |
| 8D all full run batches successful | PASS |
| 8D core counts match verified baseline | PASS |
| 8D core total valid | PASS |
| 8D read only analysis | PASS |
| 8D batch lifecycle timing verified | PASS |
| 8D invalid active throughput excluded | PASS |
| 8D database storage available | PASS |
| cross package no reported data modifications | PASS |
| cross package core counts consistent | PASS |
| cross package all reports available | PASS |

**Passed: 29/29**

## 14. Benchmark Report Provenance

| Package | Source report | SHA-256 |
| --- | --- | --- |
| 8A | [insertion_benchmark_report.json](insertion_benchmark_report.json) | `7e5e85e712e33ae6e7ce6ea32ccc4b4a25c0cf3d00618b9565ee15e69012a56e` |
| 8B | [chunk_memory_benchmark_report.json](chunk_memory_benchmark_report.json) | `03d0bedfa0bc8374b3eace9368dec6f4112b0959dbd20c3469d0ad276488c11d` |
| 8C | [index_benchmark_report.json](index_benchmark_report.json) | `6672d0b536b2c0e3c7ecb69eb024bb752a1514bc741ec9f873976a2f24aca3dc` |
| 8D | [pipeline_throughput_benchmark_report.json](pipeline_throughput_benchmark_report.json) | `adb7cafe1b1f97a75e1c78e12d3b3f8cbb1424f4a9d4e8ea5fdb5f0125b22f7d` |

## 15. Conclusion

The project demonstrates full-volume record processing, database loading comparisons, memory-aware batch selection, workload-specific index optimization, historical throughput analysis and reproducible performance reporting.

Performance conclusions are limited to the measured workloads and documented timing boundaries.

---

*Generated automatically from the original benchmark JSON reports.*
