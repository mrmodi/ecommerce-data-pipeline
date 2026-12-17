# Financial Reconciliation Assessment

[Project overview](../README.md) · [System architecture](architecture.md) · [Data quality assessment](data_quality_report.md)

## Executive summary

The financial reconciliation process evaluates agreement between validated order headers, order items, payment transactions and refund transactions. It applies order-status-dependent settlement expectations and records differences and classifications in `audit.reconciliation`.

The historical run-5 evaluation (reconciliation version `1.0.0`) contains 1,966,457 order-level results. Of these, 1,773,333 were classified as Matched and 193,124 as Mismatch. A total of 440,304 discrepancy occurrences were recorded in the mismatched population.

| Metric | Historical result |
| --- | ---: |
| Reconciled orders | 1,966,457 |
| Matched orders | 1,773,333 |
| Mismatched orders | 193,124 |
| Match rate | 90.1791% |
| Mismatch rate | 9.8209% |
| Pending overall reconciliation results | 0 |
| Recorded discrepancy occurrences | 440,304 |
| Total successful payment amount | INR 171,925,141,041.88 |
| Total successful refund amount | INR 16,467,767,252.86 |
| Net successful collections | INR 155,457,373,789.02 |

The reconciliation process completed its checks; a Mismatch classification is a detected data or business-control exception, not a failure to execute the reconciliation process.

## Scope and calculation method

- Historical full-load run ID: 5.
- Reconciliation version: 1.0.0.
- Grain: one order per run and reconciliation version.
- Currency: INR. All financial amounts below are synthetic.
- Evidence: read-only aggregation of stored reconciliation results, supported by the existing SQL and report outputs.

The implemented [financial reconciliation SQL](../sql/16_financial_reconciliation.sql) aggregates item and transaction records by order before comparison. This prevents multiplying financial values when an order contains multiple items and payment/refund records.

### Order and item reconciliation

The reconciliation compares the order header with the sum of item subtotals, discounts, taxes and total amounts. Shipping is accounted for separately.

```text
Expected order total = sum of item total amounts + shipping charge

Order total difference = recorded order total - expected order total
Subtotal difference    = recorded subtotal - summed item subtotal
Discount difference    = recorded discount - summed item discount
Tax difference         = recorded tax - summed item tax
```

An order with no items is classified as an item mismatch. The historical SQL uses a tolerance of INR 0.00 for its amount-comparison rules.

### Payment and refund reconciliation

Only successful payment and refund transactions contribute to the respective collected/refunded amount aggregates.

```text
Net payment amount = successful payment amount - successful refund amount

Expected payment amount = 0 for Cancelled or Returned orders;
                          order total amount for other orders

Payment difference = expected payment amount - net payment amount
```

The payment classification distinguishes fully paid, partially paid, unpaid, overpaid, no payment required, refund outstanding and excess refund cases. Certain unsettled payment differences within the settlement deadline result in a Pending component status instead of an immediate mismatch.

The refund checks include original-payment relationships, invalid refund counts, excess refund amounts, negative net payments and pending refunds. Failed or pending transactions are not automatically treated as successful collections.

### Overall reconciliation status

| Status | Rule |
| --- | --- |
| Mismatch | At least one of the item, payment or refund component statuses is Mismatch. |
| Pending | No component mismatch exists, but a payment or refund component is Pending. |
| Matched | No component mismatch or pending status exists. |

These classifications implement the project's business rules; they are not an independent accounting or financial audit.

## Reconciliation results by status

| Status | Orders | Share of orders | Recorded discrepancies |
| --- | ---: | ---: | ---: |
| Matched | 1,773,333 | 90.1791% | 0 |
| Mismatch | 193,124 | 9.8209% | 440,304 |
| Pending | 0 | 0.0000% | 0 |
| **Total** | **1,966,457** | **100.0000%** | **440,304** |

The aggregate contains only Matched and Mismatch rows. The total number of reconciled orders equals the historical validated order count of 1,966,457.

Mismatched orders contain an average of approximately 2.28 recorded discrepancy occurrences per order. This is a count-based indicator, not a monetary loss estimate.

## Financial totals

Amounts are in INR.

| Reconciliation status | Recorded order total | Successful payments | Successful refunds | Net successful collections |
| --- | ---: | ---: | ---: | ---: |
| Matched | 166,786,554,229.09 | 159,616,511,827.28 | 15,298,093,322.41 | 144,318,418,504.87 |
| Mismatch | 21,306,255,047.82 | 12,308,629,214.60 | 1,169,673,930.45 | 11,138,955,284.15 |
| **Total** | **188,092,809,276.91** | **171,925,141,041.88** | **16,467,767,252.86** | **155,457,373,789.02** |

### Financial arithmetic check

```text
  171,925,141,041.88   successful payments
-  16,467,767,252.86   successful refunds
--------------------
  155,457,373,789.02   net successful collections
```

The net calculation also balances for each reconciliation-status group.

Successful refund amounts represent 9.58% of successful payment amounts in this historical population. This ratio is amount-based, not the fraction of payment transactions or orders that were refunded.

Recorded order totals and net collections are different business measures. Cancelled or Returned orders can have an expected settlement amount of zero even when the original order total was positive. The difference between aggregate order totals and net collections is therefore not a direct estimate of missing funds, lost revenue or profit.

## Findings and recommended investigation

| Control area | Investigation priority |
| --- | --- |
| Order-item totals | Inspect orders with missing lines and differences in subtotal, discount, tax or total; trace relevant rejected child records. |
| Payment settlement | Review the expected amount for each order status and separate overdue, unpaid, partially paid and overpaid cases. |
| Refund behavior | Validate the original successful transaction, refund amount and accumulated refunds before resolving an exception. |
| Repeated discrepancies | Prioritize orders with multiple discrepancy details and preserve component-level findings. |

The supplied aggregate does not include discrepancy counts by code, severity or component, nor the monetary amount of unresolved payment differences. Those breakdowns require querying the stored reconciliation detail fields. No unverified root-cause distribution or financial-loss estimate is asserted.

## Verification evidence

- All 1,966,457 historical core orders are represented in the supplied version-1.0.0 reconciliation aggregate.
- The reconciliation status counts sum to the full result count.
- The matched group contains zero recorded discrepancies.
- The successful payment/refund arithmetic balances for each group and the total.
- The historical verification confirmed the stored reconciliation totals.
- The automated integration suite includes reconciliation calculation and mismatch-detection tests; passing tests do not erase historical business-data exceptions.

The 193,124 financial exceptions are retained as audit evidence. There is no claim that they were subsequently resolved.

## Reproducing the summary

```sql
SELECT reconciliation_version,
       reconciliation_status,
       COUNT(*) AS reconciled_orders,
       SUM(order_total_amount) AS order_total,
       SUM(successful_payment_amount) AS successful_payments,
       SUM(successful_refund_amount) AS successful_refunds,
       SUM(net_payment_amount) AS net_payments,
       SUM(discrepancy_count) AS discrepancies
FROM audit.reconciliation
WHERE run_id = 5
  AND reconciliation_version = '1.0.0'
GROUP BY reconciliation_version, reconciliation_status
ORDER BY reconciliation_status;
```

## Supporting artifacts

- [Financial reconciliation SQL](../sql/16_financial_reconciliation.sql)
- [Historical reconciliation report](../reports/reconciliation/reconciliation_run_5_report.json)
- [Refund analysis](../sql/analytics/06_refund_rate_analysis.sql)
- [Database integration test results](../reports/testing/database_integration_test_results.xml)
- [Final historical verification](../reports/testing/pipeline_verification_report.json)

**Conclusion:** The reconciliation layer evaluated every validated historical order, classified 90.18% as matched, retained 193,124 exceptions for investigation and verified net successful collections of INR 155,457,373,789.02.
