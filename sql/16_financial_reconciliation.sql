-- =========================================================
-- FINANCIAL RECONCILIATION
-- Pipeline run: 5
-- Version: 1.0.0
-- =========================================================


-- =========================================================
-- 1. AGGREGATE ORDER ITEMS
-- =========================================================

CREATE TEMP TABLE tmp_item_totals
ON COMMIT DROP AS

SELECT
    order_id,

    COUNT(*) AS item_count,

    SUM(subtotal) AS items_subtotal,

    SUM(discount_amount) AS items_discount_amount,

    SUM(tax_amount) AS items_tax_amount,

    SUM(total_amount) AS items_total_amount

FROM core.order_items

GROUP BY order_id;


CREATE UNIQUE INDEX
    idx_tmp_item_totals_order

ON tmp_item_totals(order_id);


ANALYZE tmp_item_totals;


-- =========================================================
-- 2. AGGREGATE PAYMENTS AND REFUNDS
-- =========================================================

CREATE TEMP TABLE tmp_payment_totals
ON COMMIT DROP AS

SELECT
    order_id,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Payment'
    ) AS payment_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Payment'
            AND payment_status = 'Success'
    ) AS successful_payment_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Payment'
            AND payment_status = 'Failed'
    ) AS failed_payment_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Payment'
            AND payment_status = 'Pending'
    ) AS pending_payment_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Payment'
            AND payment_status = 'Cancelled'
    ) AS cancelled_payment_count,

    COALESCE(
        SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Payment'
                AND payment_status = 'Success'
        ),
        0
    ) AS successful_payment_amount,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Refund'
    ) AS refund_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Refund'
            AND payment_status = 'Success'
    ) AS successful_refund_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Refund'
            AND payment_status = 'Failed'
    ) AS failed_refund_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Refund'
            AND payment_status = 'Pending'
    ) AS pending_refund_count,

    COUNT(*) FILTER (
        WHERE transaction_type = 'Refund'
            AND payment_status = 'Cancelled'
    ) AS cancelled_refund_count,

    COALESCE(
        SUM(payment_amount) FILTER (
            WHERE transaction_type = 'Refund'
                AND payment_status = 'Success'
        ),
        0
    ) AS successful_refund_amount

FROM core.payments

GROUP BY order_id;


CREATE UNIQUE INDEX
    idx_tmp_payment_totals_order

ON tmp_payment_totals(order_id);


ANALYZE tmp_payment_totals;


-- =========================================================
-- 3. VALIDATE INDIVIDUAL REFUNDS
-- =========================================================

CREATE TEMP TABLE tmp_invalid_refunds
ON COMMIT DROP AS

SELECT
    r.order_id,

    COUNT(*) AS invalid_refund_count

FROM core.payments r

LEFT JOIN core.payments p
    ON p.payment_id = r.original_payment_id

WHERE r.transaction_type = 'Refund'

    AND (
        p.payment_id IS NULL

        OR p.transaction_type <> 'Payment'

        OR p.order_id <> r.order_id

        OR p.currency <> r.currency

        OR r.payment_amount > p.payment_amount

        OR r.payment_date < p.payment_date

        OR (
            r.payment_status = 'Success'

            AND p.payment_status <> 'Success'
        )
    )

GROUP BY r.order_id;


CREATE UNIQUE INDEX
    idx_tmp_invalid_refunds_order

ON tmp_invalid_refunds(order_id);


-- =========================================================
-- 4. DETECT CUMULATIVE EXCESS REFUNDS
-- =========================================================

CREATE TEMP TABLE tmp_excess_refunds
ON COMMIT DROP AS

WITH refund_totals AS (

    SELECT
        original_payment_id,

        SUM(payment_amount) AS refunded_amount

    FROM core.payments

    WHERE transaction_type = 'Refund'

        AND payment_status = 'Success'

    GROUP BY original_payment_id

)

SELECT
    p.order_id,

    SUM(
        GREATEST(
            r.refunded_amount - p.payment_amount,
            0
        )
    ) AS excess_refund_amount

FROM refund_totals r

JOIN core.payments p
    ON p.payment_id = r.original_payment_id

WHERE r.refunded_amount > p.payment_amount

GROUP BY p.order_id;


CREATE UNIQUE INDEX
    idx_tmp_excess_refunds_order

ON tmp_excess_refunds(order_id);


-- =========================================================
-- 5. IDENTIFY KNOWN QUARANTINED CHILD RECORDS
-- =========================================================

CREATE TEMP TABLE tmp_quarantined_children
ON COMMIT DROP AS

SELECT
    o.order_id,

    COUNT(*) FILTER (
        WHERE r.source_name = 'order_items'
    ) AS rejected_item_count,

    COUNT(*) FILTER (
        WHERE r.source_name = 'payments'
    ) AS rejected_payment_count

FROM audit.rejected_records r

JOIN audit.ingestion_batches b
    ON b.batch_id = r.batch_id

JOIN core.orders o

    ON o.order_id::TEXT = COALESCE(
        r.metadata -> 'cleaned_payload' ->> 'order_id',
        ''
    )

WHERE b.run_id = 5

    AND r.source_name IN (
        'order_items',
        'payments'
    )

GROUP BY o.order_id;


CREATE UNIQUE INDEX
    idx_tmp_quarantined_children_order

ON tmp_quarantined_children(order_id);


ANALYZE tmp_quarantined_children;


-- =========================================================
-- 6. BUILD ORDER-LEVEL FINANCIAL BASE
-- =========================================================

CREATE TEMP TABLE tmp_reconciliation_base
ON COMMIT DROP AS

SELECT
    o.order_id,

    o.order_status,

    o.currency,

    o.order_date
        AT TIME ZONE 'Asia/Kolkata'
        AS order_date,

    o.updated_at
        AT TIME ZONE 'Asia/Kolkata'
        AS order_updated_at,

    o.subtotal AS order_subtotal,

    o.discount_amount AS order_discount_amount,

    o.tax_amount AS order_tax_amount,

    o.shipping_charge,

    o.total_amount AS order_total_amount,

    COALESCE(i.item_count, 0)
        AS item_count,

    COALESCE(i.items_subtotal, 0)
        AS items_subtotal,

    COALESCE(i.items_discount_amount, 0)
        AS items_discount_amount,

    COALESCE(i.items_tax_amount, 0)
        AS items_tax_amount,

    COALESCE(i.items_total_amount, 0)
        AS items_total_amount,

    COALESCE(p.payment_count, 0)
        AS payment_count,

    COALESCE(p.successful_payment_count, 0)
        AS successful_payment_count,

    COALESCE(p.failed_payment_count, 0)
        AS failed_payment_count,

    COALESCE(p.pending_payment_count, 0)
        AS pending_payment_count,

    COALESCE(p.cancelled_payment_count, 0)
        AS cancelled_payment_count,

    COALESCE(p.successful_payment_amount, 0)
        AS successful_payment_amount,

    COALESCE(p.refund_count, 0)
        AS refund_count,

    COALESCE(p.successful_refund_count, 0)
        AS successful_refund_count,

    COALESCE(p.failed_refund_count, 0)
        AS failed_refund_count,

    COALESCE(p.pending_refund_count, 0)
        AS pending_refund_count,

    COALESCE(p.cancelled_refund_count, 0)
        AS cancelled_refund_count,

    COALESCE(p.successful_refund_amount, 0)
        AS successful_refund_amount,

    COALESCE(r.invalid_refund_count, 0)
        AS invalid_refund_count,

    COALESCE(e.excess_refund_amount, 0)
        AS excess_refund_amount,

    COALESCE(q.rejected_item_count, 0)
        AS rejected_item_count,

    COALESCE(q.rejected_payment_count, 0)
        AS rejected_payment_count,

    0.00::NUMERIC AS tolerance_amount,

    (
        o.order_date AT TIME ZONE 'Asia/Kolkata'
    ) + INTERVAL '7 days'
        AS settlement_deadline

FROM core.orders o

LEFT JOIN tmp_item_totals i
    ON i.order_id = o.order_id

LEFT JOIN tmp_payment_totals p
    ON p.order_id = o.order_id

LEFT JOIN tmp_invalid_refunds r
    ON r.order_id = o.order_id

LEFT JOIN tmp_excess_refunds e
    ON e.order_id = o.order_id

LEFT JOIN tmp_quarantined_children q
    ON q.order_id = o.order_id;


ANALYZE tmp_reconciliation_base;


-- =========================================================
-- 7. CALCULATE DIFFERENCES AND CLASSIFICATIONS
-- =========================================================

WITH calculated AS (

    SELECT
        b.*,

        items_total_amount + shipping_charge
            AS expected_order_total,

        order_subtotal - items_subtotal
            AS subtotal_difference,

        order_discount_amount - items_discount_amount
            AS discount_difference,

        order_tax_amount - items_tax_amount
            AS tax_difference,

        order_total_amount
            - items_total_amount
            - shipping_charge
            AS order_total_difference,

        successful_payment_amount
            - successful_refund_amount
            AS net_payment_amount,

        CASE

            WHEN order_status IN (
                'Cancelled',
                'Returned'
            )

            THEN 0

            ELSE order_total_amount

        END AS expected_payment_amount

    FROM tmp_reconciliation_base b

),

differences AS (

    SELECT
        c.*,

        expected_payment_amount
            - net_payment_amount
            AS payment_difference

    FROM calculated c

),

classified AS (

    SELECT
        d.*,

        CASE

            WHEN net_payment_amount < 0
                THEN 'Excess Refund'

            WHEN order_status IN (
                'Cancelled',
                'Returned'
            )
                AND net_payment_amount > tolerance_amount
                THEN 'Refund Outstanding'

            WHEN expected_payment_amount = 0
                AND ABS(net_payment_amount)
                    <= tolerance_amount
                THEN 'No Payment Required'

            WHEN ABS(payment_difference)
                <= tolerance_amount
                THEN 'Fully Paid'

            WHEN net_payment_amount
                > expected_payment_amount
                THEN 'Overpaid'

            WHEN net_payment_amount = 0
                THEN 'Unpaid'

            ELSE 'Partially Paid'

        END AS payment_classification,

        CASE

            WHEN excess_refund_amount > 0

                OR successful_refund_amount
                    > successful_payment_amount

                THEN 'Excess Refund'

            WHEN pending_refund_count > 0
                THEN 'Pending Refund'

            WHEN successful_refund_amount = 0
                THEN 'No Refund'

            WHEN successful_refund_amount
                = successful_payment_amount

                THEN 'Fully Refunded'

            ELSE 'Partially Refunded'

        END AS refund_classification,

        CASE

            WHEN item_count = 0
                THEN 'Mismatch'

            WHEN ABS(subtotal_difference)
                    <= tolerance_amount

                AND ABS(discount_difference)
                    <= tolerance_amount

                AND ABS(tax_difference)
                    <= tolerance_amount

                AND ABS(order_total_difference)
                    <= tolerance_amount

                THEN 'Matched'

            ELSE 'Mismatch'

        END AS item_reconciliation_status

    FROM differences d

),

component_status AS (

    SELECT
        c.*,

        CASE

            WHEN net_payment_amount < 0
                THEN 'Mismatch'

            WHEN ABS(payment_difference)
                <= tolerance_amount

                THEN 'Matched'

            WHEN payment_classification IN (
                'Unpaid',
                'Partially Paid',
                'Refund Outstanding'
            )

                AND CURRENT_TIMESTAMP
                    <= settlement_deadline

                THEN 'Pending'

            ELSE 'Mismatch'

        END AS payment_reconciliation_status,

        CASE

            WHEN invalid_refund_count > 0

                OR excess_refund_amount > 0

                OR net_payment_amount < 0

                THEN 'Mismatch'

            WHEN pending_refund_count > 0
                THEN 'Pending'

            ELSE 'Matched'

        END AS refund_reconciliation_status,

        CASE

            WHEN expected_payment_amount = 0

                AND net_payment_amount = 0

                THEN 'Not Applicable'

            WHEN ABS(payment_difference)
                <= tolerance_amount

                THEN 'Settled'

            WHEN CURRENT_TIMESTAMP
                <= settlement_deadline

                THEN 'Within Deadline'

            ELSE 'Overdue'

        END AS settlement_status

    FROM classified c

),

overall_status AS (

    SELECT
        c.*,

        CASE

            WHEN 'Mismatch' IN (
                item_reconciliation_status,
                payment_reconciliation_status,
                refund_reconciliation_status
            )

                THEN 'Mismatch'

            WHEN 'Pending' IN (
                payment_reconciliation_status,
                refund_reconciliation_status
            )

                THEN 'Pending'

            ELSE 'Matched'

        END AS reconciliation_status

    FROM component_status c

),

discrepancies AS (

    SELECT
        o.*,

        (

            CASE

                WHEN item_count = 0

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'MISSING_ORDER_ITEMS',
                        'severity', 'Error',
                        'message',
                        'No accepted order items found'
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN item_count > 0

                    AND ABS(subtotal_difference)
                        > tolerance_amount

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'SUBTOTAL_MISMATCH',
                        'severity', 'Error',
                        'difference', subtotal_difference
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN item_count > 0

                    AND ABS(discount_difference)
                        > tolerance_amount

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'DISCOUNT_MISMATCH',
                        'severity', 'Error',
                        'difference', discount_difference
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN item_count > 0

                    AND ABS(tax_difference)
                        > tolerance_amount

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'TAX_MISMATCH',
                        'severity', 'Error',
                        'difference', tax_difference
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN item_count > 0

                    AND ABS(order_total_difference)
                        > tolerance_amount

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'ORDER_TOTAL_MISMATCH',
                        'severity', 'Error',
                        'difference', order_total_difference
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN payment_reconciliation_status
                    = 'Mismatch'

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'PAYMENT_MISMATCH',
                        'classification',
                            payment_classification,
                        'severity',

                        CASE

                            WHEN net_payment_amount < 0
                                THEN 'Critical'

                            ELSE 'Error'

                        END,

                        'difference', payment_difference
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN invalid_refund_count > 0

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'INVALID_REFUND',
                        'severity', 'Critical',
                        'invalid_count',
                            invalid_refund_count
                    )
                )

                ELSE '[]'::JSONB

            END

            ||

            CASE

                WHEN excess_refund_amount > 0

                    OR net_payment_amount < 0

                THEN JSONB_BUILD_ARRAY(
                    JSONB_BUILD_OBJECT(
                        'code', 'EXCESS_REFUND',
                        'severity', 'Critical',
                        'excess_amount',

                        GREATEST(
                            excess_refund_amount,
                            -net_payment_amount,
                            0
                        )
                    )
                )

                ELSE '[]'::JSONB

            END

        ) AS discrepancy_details

    FROM overall_status o

)


-- =========================================================
-- 8. INSERT RECONCILIATION AUDIT RECORDS
-- =========================================================

INSERT INTO audit.reconciliation (

    run_id,

    order_id,

    reconciliation_version,

    order_status,

    currency,

    order_date,

    order_updated_at,

    order_subtotal,

    order_discount_amount,

    order_tax_amount,

    shipping_charge,

    order_total_amount,

    items_data_complete,

    payments_data_complete,

    refund_validation_complete,

    item_count,

    items_subtotal,

    items_discount_amount,

    items_tax_amount,

    items_total_amount,

    payment_count,

    successful_payment_count,

    failed_payment_count,

    pending_payment_count,

    cancelled_payment_count,

    successful_payment_amount,

    refund_count,

    successful_refund_count,

    failed_refund_count,

    pending_refund_count,

    cancelled_refund_count,

    successful_refund_amount,

    invalid_refund_count,

    excess_refund_amount,

    payment_classification,

    refund_classification,

    item_reconciliation_status,

    payment_reconciliation_status,

    refund_reconciliation_status,

    reconciliation_status,

    discrepancy_count,

    discrepancy_details,

    severity,

    tolerance_amount,

    settlement_deadline,

    settlement_status,

    metadata,

    reconciliation_notes

)

SELECT

    5,

    order_id,

    '1.0.0',

    order_status,

    currency,

    order_date,

    order_updated_at,

    order_subtotal,

    order_discount_amount,

    order_tax_amount,

    shipping_charge,

    order_total_amount,

    TRUE,

    TRUE,

    TRUE,

    item_count,

    items_subtotal,

    items_discount_amount,

    items_tax_amount,

    items_total_amount,

    payment_count,

    successful_payment_count,

    failed_payment_count,

    pending_payment_count,

    cancelled_payment_count,

    successful_payment_amount,

    refund_count,

    successful_refund_count,

    failed_refund_count,

    pending_refund_count,

    cancelled_refund_count,

    successful_refund_amount,

    invalid_refund_count,

    excess_refund_amount,

    payment_classification,

    refund_classification,

    item_reconciliation_status,

    payment_reconciliation_status,

    refund_reconciliation_status,

    reconciliation_status,

    JSONB_ARRAY_LENGTH(discrepancy_details),

    discrepancy_details,

    CASE

        WHEN reconciliation_status <> 'Mismatch'
            THEN 'None'

        WHEN invalid_refund_count > 0

            OR excess_refund_amount > 0

            OR net_payment_amount < 0

            THEN 'Critical'

        ELSE 'Error'

    END,

    tolerance_amount,

    settlement_deadline,

    settlement_status,

    JSONB_BUILD_OBJECT(

        'evaluation_scope',
            'Accepted core records only',

        'rejected_item_count',
            rejected_item_count,

        'rejected_payment_count',
            rejected_payment_count,

        'known_quarantined_children',
            rejected_item_count
                + rejected_payment_count > 0,

        'settlement_policy_days',
            7,

        'source_timezone',
            'Asia/Kolkata'

    ),

    CASE

        WHEN rejected_item_count > 0

            OR rejected_payment_count > 0

        THEN
            'Known quarantined child records exist. '
            'Reconciliation covers accepted core records only.'

        ELSE NULL

    END

FROM discrepancies;