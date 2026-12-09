-- E-Commerce Data Pipeline | Staging schema
-- Run in ecommerce_db after creating the staging schema.
BEGIN;

-- CUSTOMERS
CREATE TABLE IF NOT EXISTS staging.customers (
    customer_id TEXT,
    first_name TEXT,
    last_name TEXT,
    email TEXT,
    phone TEXT,
    gender TEXT,
    date_of_birth TEXT,
    city TEXT,
    state TEXT,
    country TEXT,
    registration_date TEXT,
    status TEXT,
    updated_at TEXT,
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY,
    batch_id BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_row_number BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_staging_customers
        PRIMARY KEY (staging_id),
    CONSTRAINT chk_staging_customers_batch_positive
        CHECK (batch_id > 0),
    CONSTRAINT chk_staging_customers_source_row_positive
        CHECK (source_row_number > 0),
    CONSTRAINT chk_staging_customers_source_file_not_blank
        CHECK (BTRIM(source_file) <> '')
);

COMMENT ON TABLE staging.customers IS
    'Raw customer records with ingestion metadata for data quality validation';

-- PRODUCTS
CREATE TABLE IF NOT EXISTS staging.products (
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY,
    raw_payload JSONB NOT NULL,
    batch_id BIGINT NOT NULL,
    source_endpoint TEXT NOT NULL,
    page_number INTEGER NOT NULL,
    source_record_number BIGINT NOT NULL,
    http_status_code INTEGER NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_staging_products
        PRIMARY KEY (staging_id),
    CONSTRAINT chk_staging_products_batch_positive
        CHECK (batch_id > 0),
    CONSTRAINT chk_staging_products_endpoint_not_blank
        CHECK (BTRIM(source_endpoint) <> ''),
    CONSTRAINT chk_staging_products_page_positive
        CHECK (page_number > 0),
    CONSTRAINT chk_staging_products_record_positive
        CHECK (source_record_number > 0),
    CONSTRAINT chk_staging_products_http_status
        CHECK (http_status_code = 200)
);

COMMENT ON TABLE staging.products IS
    'Raw product API payloads with ingestion metadata for data quality validation';

-- ORDERS
CREATE TABLE IF NOT EXISTS staging.orders (
    order_id TEXT,
    customer_id TEXT,
    order_date TEXT,
    order_status TEXT,
    subtotal TEXT,
    discount_amount TEXT,
    tax_amount TEXT,
    shipping_charge TEXT,
    total_amount TEXT,
    currency TEXT,
    shipping_city TEXT,
    shipping_state TEXT,
    shipping_pincode TEXT,
    shipped_at TEXT,
    delivered_at TEXT,
    updated_at TEXT,
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY,
    batch_id BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_row_number BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_staging_orders
        PRIMARY KEY (staging_id),
    CONSTRAINT chk_staging_orders_batch_positive
        CHECK (batch_id > 0),
    CONSTRAINT chk_staging_orders_source_row_positive
        CHECK (source_row_number > 0),
    CONSTRAINT chk_staging_orders_source_file_not_blank
        CHECK (BTRIM(source_file) <> '')
);

COMMENT ON TABLE staging.orders IS
    'Raw order records with ingestion metadata for data quality validation';

-- ORDER_ITEMS
CREATE TABLE IF NOT EXISTS staging.order_items (
    item_id TEXT,
    order_id TEXT,
    product_id TEXT,
    quantity TEXT,
    unit_price TEXT,
    subtotal TEXT,
    discount_amount TEXT,
    tax_rate TEXT,
    tax_amount TEXT,
    total_amount TEXT,
    created_at TEXT,
    updated_at TEXT,
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY,
    batch_id BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_row_number BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_staging_order_items
        PRIMARY KEY (staging_id),
    CONSTRAINT chk_staging_order_items_batch_positive
        CHECK (batch_id > 0),
    CONSTRAINT chk_staging_order_items_source_row_positive
        CHECK (source_row_number > 0),
    CONSTRAINT chk_staging_order_items_source_file_not_blank
        CHECK (BTRIM(source_file) <> '')
);

COMMENT ON TABLE staging.order_items IS
    'Raw order item records with ingestion metadata for data quality validation';

-- PAYMENTS
CREATE TABLE IF NOT EXISTS staging.payments (
    raw_payload TEXT NOT NULL,
    parsed_payload JSONB,
    is_valid_json BOOLEAN NOT NULL,
    parse_error TEXT,
    staging_id BIGINT GENERATED ALWAYS AS IDENTITY,
    batch_id BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_row_number BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_staging_payments
        PRIMARY KEY (staging_id),
    CONSTRAINT chk_staging_payments_batch_positive
        CHECK (batch_id > 0),
    CONSTRAINT chk_staging_payments_source_row_positive
        CHECK (source_row_number > 0),
    CONSTRAINT chk_staging_payments_source_file_not_blank
        CHECK (BTRIM(source_file) <> ''),
    CONSTRAINT chk_staging_payments_valid_json_payload
        CHECK ((is_valid_json AND parsed_payload IS NOT NULL)
        OR (NOT is_valid_json AND parsed_payload IS NULL)),
    CONSTRAINT chk_staging_payments_parse_error
        CHECK ((is_valid_json AND parse_error IS NULL)
        OR (NOT is_valid_json AND parse_error IS NOT NULL AND BTRIM(parse_error) <> ''))
);

COMMENT ON TABLE staging.payments IS
    'Raw payment JSONL records with parsing status and ingestion metadata for data quality validation';

COMMIT;
