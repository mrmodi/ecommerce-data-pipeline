-- ============================================================================
-- 05_create_indexes.sql
-- Project: E-commerce Data Engineering and Data Quality Pipeline
-- Database: PostgreSQL | ecommerce_db
-- Purpose: Create 38 performance indexes across core, staging and audit.
-- Prerequisites: All 16 tables, constraints and staging foreign keys exist.
-- Run once on a fresh baseline. Do not rerun on the already indexed database.
-- Existing primary key, unique and partial unique indexes belong to table DDL.
-- Performance benefits and potential overlaps will be benchmarked with real data.
-- ============================================================================

BEGIN;

-- 1. CORE FOREIGN KEY INDEXES (5)
CREATE INDEX idx_orders_customer_date
    ON core.orders USING btree (customer_id, order_date);
CREATE INDEX idx_order_items_order_product
    ON core.order_items USING btree (order_id, product_id);
CREATE INDEX idx_order_items_product
    ON core.order_items USING btree (product_id);
CREATE INDEX idx_payments_order_date
    ON core.payments USING btree (order_id, payment_date);
CREATE INDEX idx_payments_original_payment
    ON core.payments USING btree (original_payment_id);

-- 2. STAGING FOREIGN KEY INDEXES (5)
CREATE INDEX idx_staging_customers_batch_row
    ON staging.customers USING btree (batch_id, source_row_number);
CREATE INDEX idx_staging_orders_batch_row
    ON staging.orders USING btree (batch_id, source_row_number);
CREATE INDEX idx_staging_order_items_batch_row
    ON staging.order_items USING btree (batch_id, source_row_number);
CREATE INDEX idx_staging_payments_batch_row
    ON staging.payments USING btree (batch_id, source_row_number);
CREATE INDEX idx_staging_products_batch_record
    ON staging.products USING btree (batch_id, source_record_number);

-- 3. AUDIT FOREIGN KEY INDEXES (5)
CREATE INDEX idx_cleaning_audit_original_rejection
    ON audit.cleaning_audit USING btree (original_rejection_id);
CREATE INDEX idx_ingestion_batches_retry
    ON audit.ingestion_batches USING btree (retry_of_batch_id);
CREATE INDEX idx_quality_scores_run_batch
    ON audit.quality_scores USING btree (run_id, batch_id);
CREATE INDEX idx_reconciliation_order_date
    ON audit.reconciliation USING btree (order_id, reconciled_at);
CREATE INDEX idx_rejected_records_reprocess_batch
    ON audit.rejected_records USING btree (reprocess_batch_id);

-- 4. INCREMENTAL LOADING INDEXES (5)
CREATE INDEX idx_customers_updated_at
    ON core.customers USING btree (updated_at);
CREATE INDEX idx_products_updated_at
    ON core.products USING btree (updated_at);
CREATE INDEX idx_orders_updated_at
    ON core.orders USING btree (updated_at);
CREATE INDEX idx_order_items_updated_at
    ON core.order_items USING btree (updated_at);
CREATE INDEX idx_payments_updated_at
    ON core.payments USING btree (updated_at);

-- 5. CORE FILTERING AND COMPOSITE INDEXES (4)
CREATE INDEX idx_orders_order_date
    ON core.orders USING btree (order_date);
CREATE INDEX idx_payments_payment_date
    ON core.payments USING btree (payment_date);
CREATE INDEX idx_products_category_subcategory
    ON core.products USING btree (category, subcategory);
CREATE INDEX idx_customers_state_city
    ON core.customers USING btree (state, city);

-- 6. AUDIT COMPOSITE INDEXES (6)
CREATE INDEX idx_pipeline_runs_name_started
    ON audit.pipeline_runs USING btree (pipeline_name, started_at);
CREATE INDEX idx_ingestion_batches_status_created
    ON audit.ingestion_batches USING btree (status, created_at);
CREATE INDEX idx_rejected_records_status_date
    ON audit.rejected_records USING btree (status, rejected_at);
CREATE INDEX idx_quality_scores_source_date
    ON audit.quality_scores USING btree (source_name, evaluated_at);
CREATE INDEX idx_reconciliation_status_deadline
    ON audit.reconciliation USING btree (settlement_status, settlement_deadline);
CREATE INDEX idx_cleaning_audit_table_record_date
    ON audit.cleaning_audit USING btree (staging_table, staging_id, cleaned_at);

-- 7A. PARTIAL INDEXES (7): targeted operational exception searches.
CREATE INDEX idx_orders_pending_date
    ON core.orders USING btree (order_date)
    WHERE order_status = 'Pending';
CREATE INDEX idx_payments_failed_date
    ON core.payments USING btree (payment_date)
    WHERE payment_status = 'Failed';
CREATE INDEX idx_products_low_stock
    ON core.products USING btree (product_id)
    WHERE stock_quantity <= reorder_level;
CREATE INDEX idx_staging_payments_invalid_json
    ON staging.payments USING btree (batch_id)
    WHERE is_valid_json = FALSE;
CREATE INDEX idx_pipeline_runs_failed_started
    ON audit.pipeline_runs USING btree (started_at)
    WHERE status = 'Failed';
CREATE INDEX idx_ingestion_batches_failed_created
    ON audit.ingestion_batches USING btree (created_at)
    WHERE status = 'Failed';
CREATE INDEX idx_cleaning_audit_failed_date
    ON audit.cleaning_audit USING btree (cleaned_at)
    WHERE cleaning_status = 'Failed';

-- 7B. JSONB GIN INDEX (1): default jsonb_ops operator class.
CREATE INDEX idx_rejected_records_reasons_gin
    ON audit.rejected_records USING gin (rejection_reasons);

COMMIT;

-- POST-DEPLOYMENT VERIFICATION (read-only)
-- Expected totals with the 26 baseline indexes: audit 28, core 25, staging 11.
-- Overall: 64 indexes, 63 B-tree, 1 GIN, 9 partial, 25 composite,
-- 26 unique (including 16 primary keys), 38 non-unique, all valid and ready.
SELECT
    n.nspname AS schema_name,
    COUNT(*) AS total_indexes,
    COUNT(*) FILTER (WHERE ix.indisprimary) AS primary_indexes,
    COUNT(*) FILTER (WHERE ix.indisunique) AS unique_indexes,
    COUNT(*) FILTER (WHERE NOT ix.indisunique) AS non_unique_indexes,
    COUNT(*) FILTER (WHERE am.amname = 'btree') AS btree_indexes,
    COUNT(*) FILTER (WHERE am.amname = 'gin') AS gin_indexes,
    COUNT(*) FILTER (WHERE ix.indnkeyatts > 1) AS composite_indexes,
    COUNT(*) FILTER (WHERE ix.indpred IS NOT NULL) AS partial_indexes,
    COUNT(*) FILTER (WHERE ix.indisvalid) AS valid_indexes,
    COUNT(*) FILTER (WHERE ix.indisready) AS ready_indexes,
    COUNT(*) FILTER (WHERE NOT ix.indisvalid) AS invalid_indexes,
    COUNT(*) FILTER (WHERE NOT ix.indisready) AS not_ready_indexes
FROM pg_index AS ix
JOIN pg_class AS t ON t.oid = ix.indrelid
JOIN pg_namespace AS n ON n.oid = t.relnamespace
JOIN pg_class AS i ON i.oid = ix.indexrelid
JOIN pg_am AS am ON am.oid = i.relam
WHERE n.nspname IN ('core', 'staging', 'audit')
GROUP BY n.nspname
ORDER BY n.nspname;
