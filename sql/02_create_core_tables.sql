-- E-Commerce Data Integration & Reconciliation System
-- File: 02_create_core_tables.sql
-- Purpose: Create the five validated business tables.
-- Prerequisite: Run 01_create_schemas.sql in ecommerce_db.
-- Secondary indexes are managed separately in 05_create_indexes.sql.

BEGIN;

-- 1. Customers
CREATE TABLE IF NOT EXISTS core.customers (
    customer_id BIGINT NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50),
    email VARCHAR(150),
    phone VARCHAR(20),
    gender VARCHAR(20),
    date_of_birth DATE,
    city VARCHAR(100),
    state VARCHAR(100),
    country VARCHAR(100) DEFAULT 'India',
    registration_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Active',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT chk_customers_id_positive CHECK (customer_id > 0),
    CONSTRAINT chk_customers_status CHECK (status IN ('Active', 'Inactive', 'Suspended')),
    CONSTRAINT chk_customers_dob_before_registration CHECK (date_of_birth IS NULL OR date_of_birth <= registration_date)
);
COMMENT ON TABLE core.customers IS 'Cleaned and validated customer records';

-- 2. Products
CREATE TABLE IF NOT EXISTS core.products (
    product_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    description TEXT,
    category VARCHAR(100) NOT NULL,
    subcategory VARCHAR(100),
    brand VARCHAR(100),
    cost_price NUMERIC(12,2) NOT NULL,
    selling_price NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    stock_quantity INTEGER NOT NULL DEFAULT 0,
    reorder_level INTEGER NOT NULL DEFAULT 0,
    tax_rate NUMERIC(5,2) NOT NULL DEFAULT 0,
    weight_kg NUMERIC(10,3),
    rating NUMERIC(3,2),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT chk_products_id_positive CHECK (product_id > 0),
    CONSTRAINT chk_products_cost_price_non_negative CHECK (cost_price >= 0),
    CONSTRAINT chk_products_selling_price_positive CHECK (selling_price > 0),
    CONSTRAINT chk_products_currency_inr CHECK (currency = 'INR'),
    CONSTRAINT chk_products_stock_non_negative CHECK (stock_quantity >= 0),
    CONSTRAINT chk_products_reorder_non_negative CHECK (reorder_level >= 0),
    CONSTRAINT chk_products_tax_rate_range CHECK (tax_rate BETWEEN 0 AND 100),
    CONSTRAINT chk_products_weight_positive CHECK (weight_kg IS NULL OR weight_kg > 0),
    CONSTRAINT chk_products_rating_range CHECK (rating IS NULL OR rating BETWEEN 0 AND 5),
    CONSTRAINT chk_products_updated_after_created CHECK (updated_at >= created_at)
);
COMMENT ON TABLE core.products IS 'Cleaned and validated product records from the REST API';

-- 3. Orders
CREATE TABLE IF NOT EXISTS core.orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_date TIMESTAMP NOT NULL,
    order_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    subtotal NUMERIC(12,2) NOT NULL,
    discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    tax_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    shipping_charge NUMERIC(10,2) NOT NULL DEFAULT 0,
    total_amount NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    shipping_city VARCHAR(100) NOT NULL,
    shipping_state VARCHAR(100) NOT NULL,
    shipping_pincode VARCHAR(10) NOT NULL,
    shipped_at TIMESTAMP,
    delivered_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES core.customers (customer_id) ON DELETE RESTRICT,
    CONSTRAINT chk_orders_id_positive CHECK (order_id > 0),
    CONSTRAINT chk_orders_status CHECK (order_status IN ('Pending', 'Confirmed', 'Processing', 'Shipped', 'Delivered', 'Cancelled', 'Returned')),
    CONSTRAINT chk_orders_subtotal_non_negative CHECK (subtotal >= 0),
    CONSTRAINT chk_orders_discount_non_negative CHECK (discount_amount >= 0),
    CONSTRAINT chk_orders_discount_within_subtotal CHECK (discount_amount <= subtotal),
    CONSTRAINT chk_orders_tax_non_negative CHECK (tax_amount >= 0),
    CONSTRAINT chk_orders_shipping_non_negative CHECK (shipping_charge >= 0),
    CONSTRAINT chk_orders_total_non_negative CHECK (total_amount >= 0),
    CONSTRAINT chk_orders_total_formula CHECK (total_amount = subtotal - discount_amount + tax_amount + shipping_charge),
    CONSTRAINT chk_orders_currency_inr CHECK (currency = 'INR'),
    CONSTRAINT chk_orders_shipped_after_order CHECK (shipped_at IS NULL OR shipped_at >= order_date),
    CONSTRAINT chk_orders_delivered_requires_shipped CHECK (delivered_at IS NULL OR (shipped_at IS NOT NULL AND delivered_at >= shipped_at)),
    CONSTRAINT chk_orders_updated_after_order CHECK (updated_at >= order_date)
);
COMMENT ON TABLE core.orders IS 'Cleaned and validated customer orders';

-- 4. Order items
CREATE TABLE IF NOT EXISTS core.order_items (
    item_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    subtotal NUMERIC(12,2) NOT NULL,
    discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    tax_rate NUMERIC(5,2) NOT NULL DEFAULT 0,
    tax_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    total_amount NUMERIC(12,2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_order_items PRIMARY KEY (item_id),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES core.orders (order_id) ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES core.products (product_id) ON DELETE RESTRICT,
    CONSTRAINT chk_order_items_id_positive CHECK (item_id > 0),
    CONSTRAINT chk_order_items_quantity_positive CHECK (quantity > 0),
    CONSTRAINT chk_order_items_unit_price_positive CHECK (unit_price > 0),
    CONSTRAINT chk_order_items_subtotal_non_negative CHECK (subtotal >= 0),
    CONSTRAINT chk_order_items_subtotal_formula CHECK (subtotal = quantity * unit_price),
    CONSTRAINT chk_order_items_discount_non_negative CHECK (discount_amount >= 0),
    CONSTRAINT chk_order_items_discount_within_subtotal CHECK (discount_amount <= subtotal),
    CONSTRAINT chk_order_items_tax_rate_range CHECK (tax_rate BETWEEN 0 AND 100),
    CONSTRAINT chk_order_items_tax_non_negative CHECK (tax_amount >= 0),
    CONSTRAINT chk_order_items_tax_formula CHECK (tax_amount = ROUND((subtotal - discount_amount) * tax_rate / 100, 2)),
    CONSTRAINT chk_order_items_total_non_negative CHECK (total_amount >= 0),
    CONSTRAINT chk_order_items_total_formula CHECK (total_amount = subtotal - discount_amount + tax_amount),
    CONSTRAINT chk_order_items_updated_after_created CHECK (updated_at >= created_at)
);
COMMENT ON TABLE core.order_items IS 'Line items belonging to customer orders';

-- 5. Payments and refunds
CREATE TABLE IF NOT EXISTS core.payments (
    payment_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    transaction_id VARCHAR(100) NOT NULL,
    payment_amount NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'INR',
    payment_method VARCHAR(30) NOT NULL,
    payment_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    transaction_type VARCHAR(20) NOT NULL DEFAULT 'Payment',
    payment_gateway VARCHAR(30) NOT NULL,
    payment_date TIMESTAMP NOT NULL,
    failure_reason VARCHAR(200),
    original_payment_id BIGINT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_payments PRIMARY KEY (payment_id),
    CONSTRAINT uq_payments_transaction_id UNIQUE (transaction_id),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES core.orders (order_id) ON DELETE RESTRICT,
    CONSTRAINT fk_payments_original_payment FOREIGN KEY (original_payment_id) REFERENCES core.payments (payment_id) ON DELETE RESTRICT,
    CONSTRAINT chk_payments_id_positive CHECK (payment_id > 0),
    CONSTRAINT chk_payments_amount_positive CHECK (payment_amount > 0),
    CONSTRAINT chk_payments_currency_inr CHECK (currency = 'INR'),
    CONSTRAINT chk_payments_method CHECK (payment_method IN ('UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Wallet', 'COD')),
    CONSTRAINT chk_payments_status CHECK (payment_status IN ('Success', 'Failed', 'Pending', 'Cancelled')),
    CONSTRAINT chk_payments_transaction_type CHECK (transaction_type IN ('Payment', 'Refund')),
    CONSTRAINT chk_payments_gateway CHECK (payment_gateway IN ('Razorpay', 'PayU', 'Cashfree', 'Stripe', 'Internal')),
    CONSTRAINT chk_payments_failed_has_reason CHECK (payment_status <> 'Failed' OR (failure_reason IS NOT NULL AND BTRIM(failure_reason) <> '')),
    CONSTRAINT chk_payments_non_failed_no_reason CHECK (payment_status = 'Failed' OR failure_reason IS NULL),
    CONSTRAINT chk_payments_payment_no_original CHECK (transaction_type <> 'Payment' OR original_payment_id IS NULL),
    CONSTRAINT chk_payments_refund_has_original CHECK (transaction_type <> 'Refund' OR original_payment_id IS NOT NULL),
    CONSTRAINT chk_payments_no_self_reference CHECK (original_payment_id IS NULL OR original_payment_id <> payment_id),
    CONSTRAINT chk_payments_updated_after_created CHECK (updated_at >= created_at)
);
COMMENT ON TABLE core.payments IS 'Payment and refund transactions for customer orders';

COMMIT;
