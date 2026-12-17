# Database Data Dictionary

[Project overview](../README.md) · [Architecture](architecture.md) · [ER diagram](database_er_diagram.md)

## Scope and conventions

This dictionary describes the PostgreSQL catalog snapshot from the completed historical pipeline. It is generated from the supplied schema metadata, including declared data types, sizes, nullability, defaults, identity status, generated expressions and database constraints. Business descriptions explain intended usage; the actual database definitions are authoritative. No data values, credentials or full source datasets are included.

| Schema | Base tables | Views | Column definitions | Catalog constraints |
| --- | ---: | ---: | ---: | ---: |
| `core` | 5 | 0 | 73 | 121 |
| `staging` | 8 | 1 | 113 | 102 |
| `audit` | 7 | 0 | 228 | 362 |
| **Total** | **20** | **1** | **414** | **585** |

The 585 constraints comprise 20 primary keys, 8 unique constraints, 25 foreign keys, 261 checks and 271 NOT NULL catalog constraints. All were validated in the supplied snapshot. Standalone indexes are not counted as constraints.

- **PK** = primary key membership; **FK** = foreign-key membership; **UK** = unique constraint membership. For composite keys, the combined columns form the constraint.
- **Nullable** reports the catalog value, not a promise that a view will produce NULL values.
- An em dash means there is no declared value for that attribute. Identity columns are populated by PostgreSQL; generated columns use the displayed expressions.
- Monetary columns are numeric; timestamps retain their actual time-zone types. Raw staging text is not equivalent to typed core data.
- Click a table heading in GitHub’s document outline to navigate.

## Table and view inventory

| Object | Purpose | Columns | Constraints |
| --- | --- | ---: | ---: |
| [`core.customers`](#corecustomers) | One validated customer per customer ID. | 13 | 10 |
| [`core.products`](#coreproducts) | One validated catalog product per product ID; SKU is unique. | 18 | 25 |
| [`core.orders`](#coreorders) | One order header per order ID, including status, totals and shipping details. | 16 | 29 |
| [`core.order_items`](#coreorder_items) | One order line per item ID; references an order and a product. | 12 | 28 |
| [`core.payments`](#corepayments) | One payment or refund transaction per payment ID, with a unique transaction ID. | 14 | 29 |
| [`staging.customers`](#stagingcustomers) | One raw ingested customer row, with source and batch metadata. | 18 | 10 |
| [`staging.products`](#stagingproducts) | One raw product API response record, retained as JSONB with page metadata. | 8 | 15 |
| [`staging.orders`](#stagingorders) | One raw ingested order record, with source and batch metadata. | 21 | 10 |
| [`staging.order_items`](#stagingorder_items) | One raw ingested order-item row, with source and batch metadata. | 17 | 10 |
| [`staging.payments`](#stagingpayments) | One raw JSONL payment line with parse results and source metadata. | 9 | 14 |
| [`staging.cleaned_records`](#stagingcleaned_records) | One cleaned representation per run, source and staging ID. | 10 | 15 |
| [`staging.cleaning_checkpoints`](#stagingcleaning_checkpoints) | One cleaning completion checkpoint per run and batch. | 11 | 15 |
| [`staging.validation_issues`](#stagingvalidation_issues) | One recorded validation issue per run, source, staging ID, rule and field. | 9 | 13 |
| [`staging.eligible_records`](#stagingeligible_records) | View of cleaned candidates with no Error or Critical issue for the same run, source and staging ID. | 10 | 0 |
| [`audit.pipeline_runs`](#auditpipeline_runs) | One pipeline execution with status, timestamps, record counts and batch counts. | 21 | 34 |
| [`audit.ingestion_batches`](#auditingestion_batches) | One batch attempt per run, batch number and attempt number, with retry lineage. | 30 | 46 |
| [`audit.cleaning_audit`](#auditcleaning_audit) | One field-level cleaning operation, including before/after values and rule evidence. | 34 | 64 |
| [`audit.rejected_records`](#auditrejected_records) | One rejected record per batch, staging table and staging ID, including its correction and reprocessing lifecycle. | 30 | 51 |
| [`audit.quality_scores`](#auditquality_scores) | Quality evaluation for a run or batch/source scope, with dimension counts, weights, thresholds and gate status. | 46 | 75 |
| [`audit.reconciliation`](#auditreconciliation) | One reconciliation result per run, order and reconciliation version. | 60 | 79 |
| [`audit.incremental_watermarks`](#auditincremental_watermarks) | One committed incremental extraction boundary per source. | 7 | 13 |

## Core schema

### core.customers

One validated customer per customer ID.

**Object type:** Base table · **Columns:** 13 · **Constraints:** 10

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `customer_id` | `bigint` | No | PK | — | Customer business identifier. |
| 2 | `first_name` | `varchar(50)` | No | — | — | Customer given name. |
| 3 | `last_name` | `varchar(50)` | Yes | — | — | Customer family name. |
| 4 | `email` | `varchar(150)` | Yes | UK | — | Customer email address. |
| 5 | `phone` | `varchar(20)` | Yes | — | — | Customer telephone number. |
| 6 | `gender` | `varchar(20)` | Yes | — | — | Customer gender value. |
| 7 | `date_of_birth` | `date` | Yes | — | — | Customer birth date. |
| 8 | `city` | `varchar(100)` | Yes | — | — | Customer city. |
| 9 | `state` | `varchar(100)` | Yes | — | — | Customer state or region. |
| 10 | `country` | `varchar(100)` | Yes | — | `'India'::character varying` | Customer country. |
| 11 | `registration_date` | `date` | No | — | — | Date the customer registered. |
| 12 | `status` | `varchar(20)` | No | — | `'Active'::character varying` | Customer lifecycle state: Active, Inactive or Suspended. |
| 13 | `updated_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (10)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_customers` | PRIMARY KEY | `PRIMARY KEY (customer_id)` | Yes |
| `uq_customers_email` | UNIQUE | `UNIQUE (email)` | Yes |
| `chk_customers_dob_before_registration` | CHECK | `CHECK (((date_of_birth IS NULL) OR (date_of_birth <= registration_date)))` | Yes |
| `chk_customers_id_positive` | CHECK | `CHECK ((customer_id > 0))` | Yes |
| `chk_customers_status` | CHECK | `CHECK (((status)::text = ANY ((ARRAY['Active'::character varying, 'Inactive'::character varying, 'Suspended'::character varying])::text[])))` | Yes |
| `customers_customer_id_not_null` | NOT NULL | `NOT NULL customer_id` | Yes |
| `customers_first_name_not_null` | NOT NULL | `NOT NULL first_name` | Yes |
| `customers_registration_date_not_null` | NOT NULL | `NOT NULL registration_date` | Yes |
| `customers_status_not_null` | NOT NULL | `NOT NULL status` | Yes |
| `customers_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### core.products

One validated catalog product per product ID; SKU is unique.

**Object type:** Base table · **Columns:** 18 · **Constraints:** 25

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `product_id` | `bigint` | No | PK | — | Product business identifier. |
| 2 | `sku` | `varchar(50)` | No | UK | — | Stock keeping unit for the catalog product. |
| 3 | `product_name` | `varchar(200)` | No | — | — | Product display name. |
| 4 | `description` | `text` | Yes | — | — | Product description. |
| 5 | `category` | `varchar(100)` | No | — | — | Primary catalog category. |
| 6 | `subcategory` | `varchar(100)` | Yes | — | — | Secondary catalog category. |
| 7 | `brand` | `varchar(100)` | Yes | — | — | Brand name. |
| 8 | `cost_price` | `numeric(12,2)` | No | — | — | Unit acquisition cost. |
| 9 | `selling_price` | `numeric(12,2)` | No | — | — | Catalog unit selling price. |
| 10 | `currency` | `varchar(3)` | No | — | `'INR'::character varying` | Transaction or product currency; core constraints require INR where applicable. |
| 11 | `stock_quantity` | `integer` | No | — | `0` | Current inventory units. |
| 12 | `reorder_level` | `integer` | No | — | `0` | Stock level that triggers restocking. |
| 13 | `tax_rate` | `numeric(5,2)` | No | — | `0` | Tax percentage. |
| 14 | `weight_kg` | `numeric(10,3)` | Yes | — | — | Product weight in kilograms. |
| 15 | `rating` | `numeric(3,2)` | Yes | — | — | Product rating on a 0–5 scale. |
| 16 | `is_active` | `boolean` | No | — | `true` | Whether the product is active. |
| 17 | `created_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 18 | `updated_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (25)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_products` | PRIMARY KEY | `PRIMARY KEY (product_id)` | Yes |
| `uq_products_sku` | UNIQUE | `UNIQUE (sku)` | Yes |
| `chk_products_cost_price_non_negative` | CHECK | `CHECK ((cost_price >= (0)::numeric))` | Yes |
| `chk_products_currency_inr` | CHECK | `CHECK (((currency)::text = 'INR'::text))` | Yes |
| `chk_products_id_positive` | CHECK | `CHECK ((product_id > 0))` | Yes |
| `chk_products_rating_range` | CHECK | `CHECK (((rating IS NULL) OR ((rating >= (0)::numeric) AND (rating <= (5)::numeric))))` | Yes |
| `chk_products_reorder_non_negative` | CHECK | `CHECK ((reorder_level >= 0))` | Yes |
| `chk_products_selling_price_positive` | CHECK | `CHECK ((selling_price > (0)::numeric))` | Yes |
| `chk_products_stock_non_negative` | CHECK | `CHECK ((stock_quantity >= 0))` | Yes |
| `chk_products_tax_rate_range` | CHECK | `CHECK (((tax_rate >= (0)::numeric) AND (tax_rate <= (100)::numeric)))` | Yes |
| `chk_products_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `chk_products_weight_positive` | CHECK | `CHECK (((weight_kg IS NULL) OR (weight_kg > (0)::numeric)))` | Yes |
| `products_category_not_null` | NOT NULL | `NOT NULL category` | Yes |
| `products_cost_price_not_null` | NOT NULL | `NOT NULL cost_price` | Yes |
| `products_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `products_currency_not_null` | NOT NULL | `NOT NULL currency` | Yes |
| `products_is_active_not_null` | NOT NULL | `NOT NULL is_active` | Yes |
| `products_product_id_not_null` | NOT NULL | `NOT NULL product_id` | Yes |
| `products_product_name_not_null` | NOT NULL | `NOT NULL product_name` | Yes |
| `products_reorder_level_not_null` | NOT NULL | `NOT NULL reorder_level` | Yes |
| `products_selling_price_not_null` | NOT NULL | `NOT NULL selling_price` | Yes |
| `products_sku_not_null` | NOT NULL | `NOT NULL sku` | Yes |
| `products_stock_quantity_not_null` | NOT NULL | `NOT NULL stock_quantity` | Yes |
| `products_tax_rate_not_null` | NOT NULL | `NOT NULL tax_rate` | Yes |
| `products_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### core.orders

One order header per order ID, including status, totals and shipping details.

**Object type:** Base table · **Columns:** 16 · **Constraints:** 29

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `order_id` | `bigint` | No | PK | — | Order business identifier. |
| 2 | `customer_id` | `bigint` | No | FK | — | Customer business identifier. |
| 3 | `order_date` | `timestamp without time zone` | No | — | — | Date and time the order was placed. |
| 4 | `order_status` | `varchar(20)` | No | — | `'Pending'::character varying` | Order lifecycle status. |
| 5 | `subtotal` | `numeric(12,2)` | No | — | — | Amount before discount, tax and applicable shipping. |
| 6 | `discount_amount` | `numeric(12,2)` | No | — | `0` | Discount deducted from subtotal. |
| 7 | `tax_amount` | `numeric(12,2)` | No | — | `0` | Tax charged on the applicable taxable amount. |
| 8 | `shipping_charge` | `numeric(10,2)` | No | — | `0` | Shipping fee included in the order total. |
| 9 | `total_amount` | `numeric(12,2)` | No | — | — | Final line or order amount, including applicable tax and shipping. |
| 10 | `currency` | `varchar(3)` | No | — | `'INR'::character varying` | Transaction or product currency; core constraints require INR where applicable. |
| 11 | `shipping_city` | `varchar(100)` | No | — | — | Destination city. |
| 12 | `shipping_state` | `varchar(100)` | No | — | — | Destination state or region. |
| 13 | `shipping_pincode` | `varchar(10)` | No | — | — | Destination postal code. |
| 14 | `shipped_at` | `timestamp without time zone` | Yes | — | — | Shipment timestamp. |
| 15 | `delivered_at` | `timestamp without time zone` | Yes | — | — | Delivery timestamp. |
| 16 | `updated_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (29)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_orders` | PRIMARY KEY | `PRIMARY KEY (order_id)` | Yes |
| `fk_orders_customer` | FOREIGN KEY | `FOREIGN KEY (customer_id) REFERENCES core.customers(customer_id) ON DELETE RESTRICT` | Yes |
| `chk_orders_currency_inr` | CHECK | `CHECK (((currency)::text = 'INR'::text))` | Yes |
| `chk_orders_delivered_requires_shipped` | CHECK | `CHECK (((delivered_at IS NULL) OR ((shipped_at IS NOT NULL) AND (delivered_at >= shipped_at))))` | Yes |
| `chk_orders_discount_non_negative` | CHECK | `CHECK ((discount_amount >= (0)::numeric))` | Yes |
| `chk_orders_discount_within_subtotal` | CHECK | `CHECK ((discount_amount <= subtotal))` | Yes |
| `chk_orders_id_positive` | CHECK | `CHECK ((order_id > 0))` | Yes |
| `chk_orders_shipped_after_order` | CHECK | `CHECK (((shipped_at IS NULL) OR (shipped_at >= order_date)))` | Yes |
| `chk_orders_shipping_non_negative` | CHECK | `CHECK ((shipping_charge >= (0)::numeric))` | Yes |
| `chk_orders_status` | CHECK | `CHECK (((order_status)::text = ANY ((ARRAY['Pending'::character varying, 'Confirmed'::character varying, 'Processing'::character varying, 'Shipped'::character varying, 'Delivered'::character varying, 'Cancelled'::character varying, 'Returned'::character varying])::text[])))` | Yes |
| `chk_orders_subtotal_non_negative` | CHECK | `CHECK ((subtotal >= (0)::numeric))` | Yes |
| `chk_orders_tax_non_negative` | CHECK | `CHECK ((tax_amount >= (0)::numeric))` | Yes |
| `chk_orders_total_formula` | CHECK | `CHECK ((total_amount = (((subtotal - discount_amount) + tax_amount) + shipping_charge)))` | Yes |
| `chk_orders_total_non_negative` | CHECK | `CHECK ((total_amount >= (0)::numeric))` | Yes |
| `chk_orders_updated_after_order` | CHECK | `CHECK ((updated_at >= order_date))` | Yes |
| `orders_currency_not_null` | NOT NULL | `NOT NULL currency` | Yes |
| `orders_customer_id_not_null` | NOT NULL | `NOT NULL customer_id` | Yes |
| `orders_discount_amount_not_null` | NOT NULL | `NOT NULL discount_amount` | Yes |
| `orders_order_date_not_null` | NOT NULL | `NOT NULL order_date` | Yes |
| `orders_order_id_not_null` | NOT NULL | `NOT NULL order_id` | Yes |
| `orders_order_status_not_null` | NOT NULL | `NOT NULL order_status` | Yes |
| `orders_shipping_charge_not_null` | NOT NULL | `NOT NULL shipping_charge` | Yes |
| `orders_shipping_city_not_null` | NOT NULL | `NOT NULL shipping_city` | Yes |
| `orders_shipping_pincode_not_null` | NOT NULL | `NOT NULL shipping_pincode` | Yes |
| `orders_shipping_state_not_null` | NOT NULL | `NOT NULL shipping_state` | Yes |
| `orders_subtotal_not_null` | NOT NULL | `NOT NULL subtotal` | Yes |
| `orders_tax_amount_not_null` | NOT NULL | `NOT NULL tax_amount` | Yes |
| `orders_total_amount_not_null` | NOT NULL | `NOT NULL total_amount` | Yes |
| `orders_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### core.order_items

One order line per item ID; references an order and a product.

**Object type:** Base table · **Columns:** 12 · **Constraints:** 28

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `item_id` | `bigint` | No | PK | — | Order line identifier. |
| 2 | `order_id` | `bigint` | No | FK | — | Order business identifier. |
| 3 | `product_id` | `bigint` | No | FK | — | Product business identifier. |
| 4 | `quantity` | `integer` | No | — | — | Number of units on a line. |
| 5 | `unit_price` | `numeric(12,2)` | No | — | — | Price per unit on the order line. |
| 6 | `subtotal` | `numeric(12,2)` | No | — | — | Amount before discount, tax and applicable shipping. |
| 7 | `discount_amount` | `numeric(12,2)` | No | — | `0` | Discount deducted from subtotal. |
| 8 | `tax_rate` | `numeric(5,2)` | No | — | `0` | Tax percentage. |
| 9 | `tax_amount` | `numeric(12,2)` | No | — | `0` | Tax charged on the applicable taxable amount. |
| 10 | `total_amount` | `numeric(12,2)` | No | — | — | Final line or order amount, including applicable tax and shipping. |
| 11 | `created_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 12 | `updated_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (28)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_order_items` | PRIMARY KEY | `PRIMARY KEY (item_id)` | Yes |
| `fk_order_items_order` | FOREIGN KEY | `FOREIGN KEY (order_id) REFERENCES core.orders(order_id) ON DELETE RESTRICT` | Yes |
| `fk_order_items_product` | FOREIGN KEY | `FOREIGN KEY (product_id) REFERENCES core.products(product_id) ON DELETE RESTRICT` | Yes |
| `chk_order_items_discount_non_negative` | CHECK | `CHECK ((discount_amount >= (0)::numeric))` | Yes |
| `chk_order_items_discount_within_subtotal` | CHECK | `CHECK ((discount_amount <= subtotal))` | Yes |
| `chk_order_items_id_positive` | CHECK | `CHECK ((item_id > 0))` | Yes |
| `chk_order_items_quantity_positive` | CHECK | `CHECK ((quantity > 0))` | Yes |
| `chk_order_items_subtotal_formula` | CHECK | `CHECK ((subtotal = ((quantity)::numeric * unit_price)))` | Yes |
| `chk_order_items_subtotal_non_negative` | CHECK | `CHECK ((subtotal >= (0)::numeric))` | Yes |
| `chk_order_items_tax_formula` | CHECK | `CHECK ((tax_amount = round((((subtotal - discount_amount) * tax_rate) / (100)::numeric), 2)))` | Yes |
| `chk_order_items_tax_non_negative` | CHECK | `CHECK ((tax_amount >= (0)::numeric))` | Yes |
| `chk_order_items_tax_rate_range` | CHECK | `CHECK (((tax_rate >= (0)::numeric) AND (tax_rate <= (100)::numeric)))` | Yes |
| `chk_order_items_total_formula` | CHECK | `CHECK ((total_amount = ((subtotal - discount_amount) + tax_amount)))` | Yes |
| `chk_order_items_total_non_negative` | CHECK | `CHECK ((total_amount >= (0)::numeric))` | Yes |
| `chk_order_items_unit_price_positive` | CHECK | `CHECK ((unit_price > (0)::numeric))` | Yes |
| `chk_order_items_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `order_items_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `order_items_discount_amount_not_null` | NOT NULL | `NOT NULL discount_amount` | Yes |
| `order_items_item_id_not_null` | NOT NULL | `NOT NULL item_id` | Yes |
| `order_items_order_id_not_null` | NOT NULL | `NOT NULL order_id` | Yes |
| `order_items_product_id_not_null` | NOT NULL | `NOT NULL product_id` | Yes |
| `order_items_quantity_not_null` | NOT NULL | `NOT NULL quantity` | Yes |
| `order_items_subtotal_not_null` | NOT NULL | `NOT NULL subtotal` | Yes |
| `order_items_tax_amount_not_null` | NOT NULL | `NOT NULL tax_amount` | Yes |
| `order_items_tax_rate_not_null` | NOT NULL | `NOT NULL tax_rate` | Yes |
| `order_items_total_amount_not_null` | NOT NULL | `NOT NULL total_amount` | Yes |
| `order_items_unit_price_not_null` | NOT NULL | `NOT NULL unit_price` | Yes |
| `order_items_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### core.payments

One payment or refund transaction per payment ID, with a unique transaction ID.

**Object type:** Base table · **Columns:** 14 · **Constraints:** 29

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `payment_id` | `bigint` | No | PK | — | Payment/refund record identifier. |
| 2 | `order_id` | `bigint` | No | FK | — | Order business identifier. |
| 3 | `transaction_id` | `varchar(100)` | No | UK | — | External transaction identifier. |
| 4 | `payment_amount` | `numeric(12,2)` | No | — | — | Positive transaction amount; transaction type distinguishes payments from refunds. |
| 5 | `currency` | `varchar(3)` | No | — | `'INR'::character varying` | Transaction or product currency; core constraints require INR where applicable. |
| 6 | `payment_method` | `varchar(30)` | No | — | — | Payment instrument or method. |
| 7 | `payment_status` | `varchar(20)` | No | — | `'Pending'::character varying` | Transaction processing outcome. |
| 8 | `transaction_type` | `varchar(20)` | No | — | `'Payment'::character varying` | Payment or Refund classification. |
| 9 | `payment_gateway` | `varchar(30)` | No | — | — | Gateway or internal payment processor. |
| 10 | `payment_date` | `timestamp without time zone` | No | — | — | Transaction timestamp. |
| 11 | `failure_reason` | `varchar(200)` | Yes | — | — | Reason recorded for a failed payment transaction. |
| 12 | `original_payment_id` | `bigint` | Yes | FK | — | Reference to the original payment for a refund. |
| 13 | `created_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 14 | `updated_at` | `timestamp without time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (29)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_payments` | PRIMARY KEY | `PRIMARY KEY (payment_id)` | Yes |
| `uq_payments_transaction_id` | UNIQUE | `UNIQUE (transaction_id)` | Yes |
| `fk_payments_order` | FOREIGN KEY | `FOREIGN KEY (order_id) REFERENCES core.orders(order_id) ON DELETE RESTRICT` | Yes |
| `fk_payments_original_payment` | FOREIGN KEY | `FOREIGN KEY (original_payment_id) REFERENCES core.payments(payment_id) ON DELETE RESTRICT` | Yes |
| `chk_payments_amount_positive` | CHECK | `CHECK ((payment_amount > (0)::numeric))` | Yes |
| `chk_payments_currency_inr` | CHECK | `CHECK (((currency)::text = 'INR'::text))` | Yes |
| `chk_payments_failed_has_reason` | CHECK | `CHECK ((((payment_status)::text <> 'Failed'::text) OR ((failure_reason IS NOT NULL) AND (btrim((failure_reason)::text) <> ''::text))))` | Yes |
| `chk_payments_gateway` | CHECK | `CHECK (((payment_gateway)::text = ANY ((ARRAY['Razorpay'::character varying, 'PayU'::character varying, 'Cashfree'::character varying, 'Stripe'::character varying, 'Internal'::character varying])::text[])))` | Yes |
| `chk_payments_id_positive` | CHECK | `CHECK ((payment_id > 0))` | Yes |
| `chk_payments_method` | CHECK | `CHECK (((payment_method)::text = ANY ((ARRAY['UPI'::character varying, 'Credit Card'::character varying, 'Debit Card'::character varying, 'Net Banking'::character varying, 'Wallet'::character varying, 'COD'::character varying])::text[])))` | Yes |
| `chk_payments_no_self_reference` | CHECK | `CHECK (((original_payment_id IS NULL) OR (original_payment_id <> payment_id)))` | Yes |
| `chk_payments_non_failed_no_reason` | CHECK | `CHECK ((((payment_status)::text = 'Failed'::text) OR (failure_reason IS NULL)))` | Yes |
| `chk_payments_payment_no_original` | CHECK | `CHECK ((((transaction_type)::text <> 'Payment'::text) OR (original_payment_id IS NULL)))` | Yes |
| `chk_payments_refund_has_original` | CHECK | `CHECK ((((transaction_type)::text <> 'Refund'::text) OR (original_payment_id IS NOT NULL)))` | Yes |
| `chk_payments_status` | CHECK | `CHECK (((payment_status)::text = ANY ((ARRAY['Success'::character varying, 'Failed'::character varying, 'Pending'::character varying, 'Cancelled'::character varying])::text[])))` | Yes |
| `chk_payments_transaction_type` | CHECK | `CHECK (((transaction_type)::text = ANY ((ARRAY['Payment'::character varying, 'Refund'::character varying])::text[])))` | Yes |
| `chk_payments_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `payments_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `payments_currency_not_null` | NOT NULL | `NOT NULL currency` | Yes |
| `payments_order_id_not_null` | NOT NULL | `NOT NULL order_id` | Yes |
| `payments_payment_amount_not_null` | NOT NULL | `NOT NULL payment_amount` | Yes |
| `payments_payment_date_not_null` | NOT NULL | `NOT NULL payment_date` | Yes |
| `payments_payment_gateway_not_null` | NOT NULL | `NOT NULL payment_gateway` | Yes |
| `payments_payment_id_not_null` | NOT NULL | `NOT NULL payment_id` | Yes |
| `payments_payment_method_not_null` | NOT NULL | `NOT NULL payment_method` | Yes |
| `payments_payment_status_not_null` | NOT NULL | `NOT NULL payment_status` | Yes |
| `payments_transaction_id_not_null` | NOT NULL | `NOT NULL transaction_id` | Yes |
| `payments_transaction_type_not_null` | NOT NULL | `NOT NULL transaction_type` | Yes |
| `payments_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>


## Staging schema

### staging.customers

One raw ingested customer row, with source and batch metadata.

**Object type:** Base table · **Columns:** 18 · **Constraints:** 10

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `customer_id` | `text` | Yes | — | — | Raw source representation. Customer business identifier. |
| 2 | `first_name` | `text` | Yes | — | — | Raw source representation. Customer given name. |
| 3 | `last_name` | `text` | Yes | — | — | Raw source representation. Customer family name. |
| 4 | `email` | `text` | Yes | — | — | Raw source representation. Customer email address. |
| 5 | `phone` | `text` | Yes | — | — | Raw source representation. Customer telephone number. |
| 6 | `gender` | `text` | Yes | — | — | Raw source representation. Customer gender value. |
| 7 | `date_of_birth` | `text` | Yes | — | — | Raw source representation. Customer birth date. |
| 8 | `city` | `text` | Yes | — | — | Raw source representation. Customer city. |
| 9 | `state` | `text` | Yes | — | — | Raw source representation. Customer state or region. |
| 10 | `country` | `text` | Yes | — | — | Raw source representation. Customer country. |
| 11 | `registration_date` | `text` | Yes | — | — | Raw source representation. Date the customer registered. |
| 12 | `status` | `text` | Yes | — | — | Lifecycle state of the entity or operation. |
| 13 | `updated_at` | `text` | Yes | — | — | Timestamp for updated. |
| 14 | `staging_id` | `bigint` | No | PK | Identity | Identity or reference of the raw staging record. |
| 15 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 16 | `source_file` | `text` | No | — | — | Source file identifier or path. |
| 17 | `source_row_number` | `bigint` | No | — | — | Row position in the source file. |
| 18 | `ingested_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for ingested. |

<details>
<summary>Database constraints (10)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_staging_customers` | PRIMARY KEY | `PRIMARY KEY (staging_id)` | Yes |
| `fk_staging_customers_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_staging_customers_batch_positive` | CHECK | `CHECK ((batch_id > 0))` | Yes |
| `chk_staging_customers_source_file_not_blank` | CHECK | `CHECK ((btrim(source_file) <> ''::text))` | Yes |
| `chk_staging_customers_source_row_positive` | CHECK | `CHECK ((source_row_number > 0))` | Yes |
| `customers_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `customers_ingested_at_not_null` | NOT NULL | `NOT NULL ingested_at` | Yes |
| `customers_source_file_not_null` | NOT NULL | `NOT NULL source_file` | Yes |
| `customers_source_row_number_not_null` | NOT NULL | `NOT NULL source_row_number` | Yes |
| `customers_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.products

One raw product API response record, retained as JSONB with page metadata.

**Object type:** Base table · **Columns:** 8 · **Constraints:** 15

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `staging_id` | `bigint` | No | PK | Identity | Identity or reference of the raw staging record. |
| 2 | `raw_payload` | `jsonb` | No | — | — | Original source payload prior to normalization. |
| 3 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 4 | `source_endpoint` | `text` | No | — | — | API endpoint supplying the record. |
| 5 | `page_number` | `integer` | No | — | — | Page number in the paginated source. |
| 6 | `source_record_number` | `bigint` | No | — | — | Record position within its source context. |
| 7 | `http_status_code` | `integer` | No | — | — | HTTP response status code. |
| 8 | `ingested_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for ingested. |

<details>
<summary>Database constraints (15)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_staging_products` | PRIMARY KEY | `PRIMARY KEY (staging_id)` | Yes |
| `fk_staging_products_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_staging_products_batch_positive` | CHECK | `CHECK ((batch_id > 0))` | Yes |
| `chk_staging_products_endpoint_not_blank` | CHECK | `CHECK ((btrim(source_endpoint) <> ''::text))` | Yes |
| `chk_staging_products_http_status` | CHECK | `CHECK ((http_status_code = 200))` | Yes |
| `chk_staging_products_page_positive` | CHECK | `CHECK ((page_number > 0))` | Yes |
| `chk_staging_products_record_positive` | CHECK | `CHECK ((source_record_number > 0))` | Yes |
| `products_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `products_http_status_code_not_null` | NOT NULL | `NOT NULL http_status_code` | Yes |
| `products_ingested_at_not_null` | NOT NULL | `NOT NULL ingested_at` | Yes |
| `products_page_number_not_null` | NOT NULL | `NOT NULL page_number` | Yes |
| `products_raw_payload_not_null` | NOT NULL | `NOT NULL raw_payload` | Yes |
| `products_source_endpoint_not_null` | NOT NULL | `NOT NULL source_endpoint` | Yes |
| `products_source_record_number_not_null` | NOT NULL | `NOT NULL source_record_number` | Yes |
| `products_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.orders

One raw ingested order record, with source and batch metadata.

**Object type:** Base table · **Columns:** 21 · **Constraints:** 10

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `order_id` | `text` | Yes | — | — | Raw source representation. Order business identifier. |
| 2 | `customer_id` | `text` | Yes | — | — | Raw source representation. Customer business identifier. |
| 3 | `order_date` | `text` | Yes | — | — | Raw source representation. Date and time the order was placed. |
| 4 | `order_status` | `text` | Yes | — | — | Raw source representation. Order lifecycle status. |
| 5 | `subtotal` | `text` | Yes | — | — | Raw source representation. Amount before discount, tax and applicable shipping. |
| 6 | `discount_amount` | `text` | Yes | — | — | Raw source representation. Discount deducted from subtotal. |
| 7 | `tax_amount` | `text` | Yes | — | — | Raw source representation. Tax charged on the applicable taxable amount. |
| 8 | `shipping_charge` | `text` | Yes | — | — | Raw source representation. Shipping fee included in the order total. |
| 9 | `total_amount` | `text` | Yes | — | — | Raw source representation. Final line or order amount, including applicable tax and shipping. |
| 10 | `currency` | `text` | Yes | — | — | Raw source representation. Transaction or product currency; core constraints require INR where applicable. |
| 11 | `shipping_city` | `text` | Yes | — | — | Raw source representation. Destination city. |
| 12 | `shipping_state` | `text` | Yes | — | — | Raw source representation. Destination state or region. |
| 13 | `shipping_pincode` | `text` | Yes | — | — | Raw source representation. Destination postal code. |
| 14 | `shipped_at` | `text` | Yes | — | — | Raw source representation. Shipment timestamp. |
| 15 | `delivered_at` | `text` | Yes | — | — | Raw source representation. Delivery timestamp. |
| 16 | `updated_at` | `text` | Yes | — | — | Timestamp for updated. |
| 17 | `staging_id` | `bigint` | No | PK | Identity | Identity or reference of the raw staging record. |
| 18 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 19 | `source_file` | `text` | No | — | — | Source file identifier or path. |
| 20 | `source_row_number` | `bigint` | No | — | — | Row position in the source file. |
| 21 | `ingested_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for ingested. |

<details>
<summary>Database constraints (10)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_staging_orders` | PRIMARY KEY | `PRIMARY KEY (staging_id)` | Yes |
| `fk_staging_orders_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_staging_orders_batch_positive` | CHECK | `CHECK ((batch_id > 0))` | Yes |
| `chk_staging_orders_source_file_not_blank` | CHECK | `CHECK ((btrim(source_file) <> ''::text))` | Yes |
| `chk_staging_orders_source_row_positive` | CHECK | `CHECK ((source_row_number > 0))` | Yes |
| `orders_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `orders_ingested_at_not_null` | NOT NULL | `NOT NULL ingested_at` | Yes |
| `orders_source_file_not_null` | NOT NULL | `NOT NULL source_file` | Yes |
| `orders_source_row_number_not_null` | NOT NULL | `NOT NULL source_row_number` | Yes |
| `orders_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.order_items

One raw ingested order-item row, with source and batch metadata.

**Object type:** Base table · **Columns:** 17 · **Constraints:** 10

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `item_id` | `text` | Yes | — | — | Raw source representation. Order line identifier. |
| 2 | `order_id` | `text` | Yes | — | — | Raw source representation. Order business identifier. |
| 3 | `product_id` | `text` | Yes | — | — | Raw source representation. Product business identifier. |
| 4 | `quantity` | `text` | Yes | — | — | Raw source representation. Number of units on a line. |
| 5 | `unit_price` | `text` | Yes | — | — | Raw source representation. Price per unit on the order line. |
| 6 | `subtotal` | `text` | Yes | — | — | Raw source representation. Amount before discount, tax and applicable shipping. |
| 7 | `discount_amount` | `text` | Yes | — | — | Raw source representation. Discount deducted from subtotal. |
| 8 | `tax_rate` | `text` | Yes | — | — | Raw source representation. Tax percentage. |
| 9 | `tax_amount` | `text` | Yes | — | — | Raw source representation. Tax charged on the applicable taxable amount. |
| 10 | `total_amount` | `text` | Yes | — | — | Raw source representation. Final line or order amount, including applicable tax and shipping. |
| 11 | `created_at` | `text` | Yes | — | — | Timestamp for created. |
| 12 | `updated_at` | `text` | Yes | — | — | Timestamp for updated. |
| 13 | `staging_id` | `bigint` | No | PK | Identity | Identity or reference of the raw staging record. |
| 14 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 15 | `source_file` | `text` | No | — | — | Source file identifier or path. |
| 16 | `source_row_number` | `bigint` | No | — | — | Row position in the source file. |
| 17 | `ingested_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for ingested. |

<details>
<summary>Database constraints (10)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_staging_order_items` | PRIMARY KEY | `PRIMARY KEY (staging_id)` | Yes |
| `fk_staging_order_items_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_staging_order_items_batch_positive` | CHECK | `CHECK ((batch_id > 0))` | Yes |
| `chk_staging_order_items_source_file_not_blank` | CHECK | `CHECK ((btrim(source_file) <> ''::text))` | Yes |
| `chk_staging_order_items_source_row_positive` | CHECK | `CHECK ((source_row_number > 0))` | Yes |
| `order_items_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `order_items_ingested_at_not_null` | NOT NULL | `NOT NULL ingested_at` | Yes |
| `order_items_source_file_not_null` | NOT NULL | `NOT NULL source_file` | Yes |
| `order_items_source_row_number_not_null` | NOT NULL | `NOT NULL source_row_number` | Yes |
| `order_items_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.payments

One raw JSONL payment line with parse results and source metadata.

**Object type:** Base table · **Columns:** 9 · **Constraints:** 14

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `raw_payload` | `text` | No | — | — | Original source payload prior to normalization. |
| 2 | `parsed_payload` | `jsonb` | Yes | — | — | Parsed JSON payload when parsing succeeds. |
| 3 | `is_valid_json` | `boolean` | No | — | — | Whether the raw payment line is valid JSON. |
| 4 | `parse_error` | `text` | Yes | — | — | JSON parsing failure details, when applicable. |
| 5 | `staging_id` | `bigint` | No | PK | Identity | Identity or reference of the raw staging record. |
| 6 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 7 | `source_file` | `text` | No | — | — | Source file identifier or path. |
| 8 | `source_row_number` | `bigint` | No | — | — | Row position in the source file. |
| 9 | `ingested_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for ingested. |

<details>
<summary>Database constraints (14)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_staging_payments` | PRIMARY KEY | `PRIMARY KEY (staging_id)` | Yes |
| `fk_staging_payments_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_staging_payments_batch_positive` | CHECK | `CHECK ((batch_id > 0))` | Yes |
| `chk_staging_payments_parse_error` | CHECK | `CHECK (((is_valid_json AND (parse_error IS NULL)) OR ((NOT is_valid_json) AND (parse_error IS NOT NULL) AND (btrim(parse_error) <> ''::text))))` | Yes |
| `chk_staging_payments_source_file_not_blank` | CHECK | `CHECK ((btrim(source_file) <> ''::text))` | Yes |
| `chk_staging_payments_source_row_positive` | CHECK | `CHECK ((source_row_number > 0))` | Yes |
| `chk_staging_payments_valid_json_payload` | CHECK | `CHECK (((is_valid_json AND (parsed_payload IS NOT NULL)) OR ((NOT is_valid_json) AND (parsed_payload IS NULL))))` | Yes |
| `payments_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `payments_ingested_at_not_null` | NOT NULL | `NOT NULL ingested_at` | Yes |
| `payments_is_valid_json_not_null` | NOT NULL | `NOT NULL is_valid_json` | Yes |
| `payments_raw_payload_not_null` | NOT NULL | `NOT NULL raw_payload` | Yes |
| `payments_source_file_not_null` | NOT NULL | `NOT NULL source_file` | Yes |
| `payments_source_row_number_not_null` | NOT NULL | `NOT NULL source_row_number` | Yes |
| `payments_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.cleaned_records

One cleaned representation per run, source and staging ID.

**Object type:** Base table · **Columns:** 10 · **Constraints:** 15

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `run_id` | `bigint` | No | PK, FK | — | Identifier of the pipeline execution. |
| 2 | `batch_id` | `bigint` | No | FK | — | Identifier of the ingestion batch attempt. |
| 3 | `source_name` | `varchar(100)` | No | PK | — | Logical source entity name. |
| 4 | `staging_id` | `bigint` | No | PK | — | Identity or reference of the raw staging record. |
| 5 | `record_key` | `text` | Yes | — | — | Source business key used for record-level lineage. |
| 6 | `cleaned_payload` | `jsonb` | No | — | — | Normalized record payload as JSONB. |
| 7 | `cleaning_status` | `varchar(20)` | No | — | — | Cleaning outcome/classification. |
| 8 | `errors` | `jsonb` | No | — | `'[]'::jsonb` | Cleaning error details. |
| 9 | `warnings` | `jsonb` | No | — | `'[]'::jsonb` | Non-blocking warning details. |
| 10 | `cleaned_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for cleaned. |

<details>
<summary>Database constraints (15)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `cleaned_records_pkey` | PRIMARY KEY | `PRIMARY KEY (run_id, source_name, staging_id)` | Yes |
| `cleaned_records_run_id_batch_id_fkey` | FOREIGN KEY | `FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id)` | Yes |
| `cleaned_records_cleaned_payload_check` | CHECK | `CHECK ((jsonb_typeof(cleaned_payload) = 'object'::text))` | Yes |
| `cleaned_records_cleaning_status_check` | CHECK | `CHECK (((cleaning_status)::text = ANY ((ARRAY['Candidate'::character varying, 'Rejected'::character varying])::text[])))` | Yes |
| `cleaned_records_errors_check` | CHECK | `CHECK ((jsonb_typeof(errors) = 'array'::text))` | Yes |
| `cleaned_records_warnings_check` | CHECK | `CHECK ((jsonb_typeof(warnings) = 'array'::text))` | Yes |
| `cleaned_records_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `cleaned_records_cleaned_at_not_null` | NOT NULL | `NOT NULL cleaned_at` | Yes |
| `cleaned_records_cleaned_payload_not_null` | NOT NULL | `NOT NULL cleaned_payload` | Yes |
| `cleaned_records_cleaning_status_not_null` | NOT NULL | `NOT NULL cleaning_status` | Yes |
| `cleaned_records_errors_not_null` | NOT NULL | `NOT NULL errors` | Yes |
| `cleaned_records_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `cleaned_records_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `cleaned_records_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |
| `cleaned_records_warnings_not_null` | NOT NULL | `NOT NULL warnings` | Yes |

</details>

### staging.cleaning_checkpoints

One cleaning completion checkpoint per run and batch.

**Object type:** Base table · **Columns:** 11 · **Constraints:** 15

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `run_id` | `bigint` | No | PK, FK | — | Identifier of the pipeline execution. |
| 2 | `batch_id` | `bigint` | No | PK, FK | — | Identifier of the ingestion batch attempt. |
| 3 | `source_name` | `varchar(100)` | No | — | — | Logical source entity name. |
| 4 | `records_processed` | `bigint` | No | — | — | Number of records processed within the recorded scope. |
| 5 | `candidate_records` | `bigint` | No | — | — | Count of records classified as cleaning candidates. |
| 6 | `rejected_records` | `bigint` | No | — | — | Count of rejected records. |
| 7 | `routine_conversions` | `bigint` | No | — | — | Count of routine format/type conversions. |
| 8 | `substantive_changes` | `bigint` | No | — | — | Count of substantive cleaning changes. |
| 9 | `skipped_changes` | `bigint` | No | — | — | Count of skipped cleaning changes. |
| 10 | `execution_time_seconds` | `numeric(14,4)` | No | — | — | Recorded execution time in seconds. |
| 11 | `completed_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for completed. |

<details>
<summary>Database constraints (15)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `cleaning_checkpoints_pkey` | PRIMARY KEY | `PRIMARY KEY (run_id, batch_id)` | Yes |
| `cleaning_checkpoints_run_id_batch_id_fkey` | FOREIGN KEY | `FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id)` | Yes |
| `cleaning_checkpoints_check` | CHECK | `CHECK ((records_processed = (candidate_records + rejected_records)))` | Yes |
| `cleaning_checkpoints_check1` | CHECK | `CHECK (((records_processed >= 0) AND (candidate_records >= 0) AND (rejected_records >= 0) AND (routine_conversions >= 0) AND (substantive_changes >= 0) AND (skipped_changes >= 0)))` | Yes |
| `cleaning_checkpoints_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `cleaning_checkpoints_candidate_records_not_null` | NOT NULL | `NOT NULL candidate_records` | Yes |
| `cleaning_checkpoints_completed_at_not_null` | NOT NULL | `NOT NULL completed_at` | Yes |
| `cleaning_checkpoints_execution_time_seconds_not_null` | NOT NULL | `NOT NULL execution_time_seconds` | Yes |
| `cleaning_checkpoints_records_processed_not_null` | NOT NULL | `NOT NULL records_processed` | Yes |
| `cleaning_checkpoints_rejected_records_not_null` | NOT NULL | `NOT NULL rejected_records` | Yes |
| `cleaning_checkpoints_routine_conversions_not_null` | NOT NULL | `NOT NULL routine_conversions` | Yes |
| `cleaning_checkpoints_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `cleaning_checkpoints_skipped_changes_not_null` | NOT NULL | `NOT NULL skipped_changes` | Yes |
| `cleaning_checkpoints_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `cleaning_checkpoints_substantive_changes_not_null` | NOT NULL | `NOT NULL substantive_changes` | Yes |

</details>

### staging.validation_issues

One recorded validation issue per run, source, staging ID, rule and field.

**Object type:** Base table · **Columns:** 9 · **Constraints:** 13

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `run_id` | `bigint` | No | PK, FK | — | Identifier of the pipeline execution. |
| 2 | `source_name` | `varchar(100)` | No | PK, FK | — | Logical source entity name. |
| 3 | `staging_id` | `bigint` | No | PK, FK | — | Identity or reference of the raw staging record. |
| 4 | `rule_code` | `varchar(100)` | No | PK | — | Identifier of the cleaning or validation rule. |
| 5 | `quality_dimension` | `varchar(30)` | No | — | — | Quality dimension associated with the issue. |
| 6 | `field_name` | `varchar(200)` | No | PK | — | Field affected by the rule. |
| 7 | `severity` | `varchar(20)` | No | — | — | Severity assigned to the issue or discrepancy. |
| 8 | `error_message` | `text` | No | — | — | Recorded error message. |
| 9 | `detected_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for detected. |

<details>
<summary>Database constraints (13)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `validation_issues_pkey` | PRIMARY KEY | `PRIMARY KEY (run_id, source_name, staging_id, rule_code, field_name)` | Yes |
| `validation_issues_run_id_source_name_staging_id_fkey` | FOREIGN KEY | `FOREIGN KEY (run_id, source_name, staging_id) REFERENCES staging.cleaned_records(run_id, source_name, staging_id)` | Yes |
| `validation_issues_quality_dimension_check` | CHECK | `CHECK (((quality_dimension)::text = ANY ((ARRAY['Completeness'::character varying, 'Uniqueness'::character varying, 'Validity'::character varying, 'Consistency'::character varying, 'Accuracy'::character varying])::text[])))` | Yes |
| `validation_issues_severity_check` | CHECK | `CHECK (((severity)::text = ANY ((ARRAY['Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[])))` | Yes |
| `validation_issues_detected_at_not_null` | NOT NULL | `NOT NULL detected_at` | Yes |
| `validation_issues_error_message_not_null` | NOT NULL | `NOT NULL error_message` | Yes |
| `validation_issues_field_name_not_null` | NOT NULL | `NOT NULL field_name` | Yes |
| `validation_issues_quality_dimension_not_null` | NOT NULL | `NOT NULL quality_dimension` | Yes |
| `validation_issues_rule_code_not_null` | NOT NULL | `NOT NULL rule_code` | Yes |
| `validation_issues_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `validation_issues_severity_not_null` | NOT NULL | `NOT NULL severity` | Yes |
| `validation_issues_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `validation_issues_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |

</details>

### staging.eligible_records

View of cleaned candidates with no Error or Critical issue for the same run, source and staging ID.

**Object type:** View · **Columns:** 10 · **Constraints:** 0

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `run_id` | `bigint` | Yes | — | — | Identifier of the pipeline execution. |
| 2 | `batch_id` | `bigint` | Yes | — | — | Identifier of the ingestion batch attempt. |
| 3 | `source_name` | `varchar(100)` | Yes | — | — | Logical source entity name. |
| 4 | `staging_id` | `bigint` | Yes | — | — | Identity or reference of the raw staging record. |
| 5 | `record_key` | `text` | Yes | — | — | Source business key used for record-level lineage. |
| 6 | `cleaned_payload` | `jsonb` | Yes | — | — | Normalized record payload as JSONB. |
| 7 | `cleaning_status` | `varchar(20)` | Yes | — | — | Cleaning outcome/classification. |
| 8 | `errors` | `jsonb` | Yes | — | — | Cleaning error details. |
| 9 | `warnings` | `jsonb` | Yes | — | — | Non-blocking warning details. |
| 10 | `cleaned_at` | `timestamp with time zone` | Yes | — | — | Timestamp for cleaned. |

**View definition**

```sql
 SELECT run_id,
    batch_id,
    source_name,
    staging_id,
    record_key,
    cleaned_payload,
    cleaning_status,
    errors,
    warnings,
    cleaned_at
   FROM staging.cleaned_records c
  WHERE (((cleaning_status)::text = 'Candidate'::text) AND (NOT (EXISTS ( SELECT 1
           FROM staging.validation_issues v
          WHERE ((v.run_id = c.run_id) AND ((v.source_name)::text = (c.source_name)::text) AND (v.staging_id = c.staging_id) AND ((v.severity)::text = ANY ((ARRAY['Error'::character varying, 'Critical'::character varying])::text[])))))));
```


## Audit schema

### audit.pipeline_runs

One pipeline execution with status, timestamps, record counts and batch counts.

**Object type:** Base table · **Columns:** 21 · **Constraints:** 34

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `run_id` | `bigint` | No | PK | Identity | Identifier of the pipeline execution. |
| 2 | `pipeline_name` | `varchar(150)` | No | — | — | Name of the executed data pipeline. |
| 3 | `load_type` | `varchar(20)` | No | — | — | Full, incremental or reprocessing run classification. |
| 4 | `status` | `varchar(20)` | No | — | `'Running'::character varying` | Run execution status. |
| 5 | `started_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for started. |
| 6 | `completed_at` | `timestamp with time zone` | Yes | — | — | Timestamp for completed. |
| 7 | `duration_seconds` | `numeric(14,3)` | Yes | — | — | Recorded elapsed lifecycle seconds; not necessarily active processing time. |
| 8 | `records_extracted` | `bigint` | No | — | `0` | Number of records extracted within the recorded scope. |
| 9 | `records_staged` | `bigint` | No | — | `0` | Number of records staged within the recorded scope. |
| 10 | `records_processed` | `bigint` | No | — | `0` | Number of records processed within the recorded scope. |
| 11 | `records_accepted` | `bigint` | No | — | `0` | Number of records accepted within the recorded scope. |
| 12 | `records_rejected` | `bigint` | No | — | `0` | Number of records rejected within the recorded scope. |
| 13 | `records_inserted` | `bigint` | No | — | `0` | Number of records inserted within the recorded scope. |
| 14 | `records_updated` | `bigint` | No | — | `0` | Number of records updated within the recorded scope. |
| 15 | `records_unchanged` | `bigint` | No | — | `0` | Number of records unchanged within the recorded scope. |
| 16 | `total_batches` | `bigint` | No | — | `0` | Count of batches associated with the run. |
| 17 | `successful_batches` | `bigint` | No | — | `0` | Count of successful batches. |
| 18 | `failed_batches` | `bigint` | No | — | `0` | Count of failed batches. |
| 19 | `error_message` | `text` | Yes | — | — | Recorded error message. |
| 20 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 21 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (34)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_pipeline_runs` | PRIMARY KEY | `PRIMARY KEY (run_id)` | Yes |
| `chk_pipeline_runs_batch_balance` | CHECK | `CHECK (((successful_batches + failed_batches) <= total_batches))` | Yes |
| `chk_pipeline_runs_completion_status` | CHECK | `CHECK (((((status)::text = 'Running'::text) AND (completed_at IS NULL) AND (duration_seconds IS NULL)) OR (((status)::text <> 'Running'::text) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL))))` | Yes |
| `chk_pipeline_runs_completion_time` | CHECK | `CHECK (((completed_at IS NULL) OR (completed_at >= started_at)))` | Yes |
| `chk_pipeline_runs_counts_non_negative` | CHECK | `CHECK (((records_extracted >= 0) AND (records_staged >= 0) AND (records_processed >= 0) AND (records_accepted >= 0) AND (records_rejected >= 0) AND (records_inserted >= 0) AND (records_updated >= 0) AND (records_unchanged >= 0) AND (total_batches >= 0) AND (successful_batches >= 0) AND (failed_batches >= 0)))` | Yes |
| `chk_pipeline_runs_duration` | CHECK | `CHECK (((duration_seconds IS NULL) OR (duration_seconds >= (0)::numeric)))` | Yes |
| `chk_pipeline_runs_error_status` | CHECK | `CHECK (((((status)::text = ANY ((ARRAY['Failed'::character varying, 'Partial'::character varying])::text[])) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text)) OR (((status)::text = ANY ((ARRAY['Running'::character varying, 'Success'::character varying])::text[])) AND (error_message IS NULL))))` | Yes |
| `chk_pipeline_runs_load_type` | CHECK | `CHECK (((load_type)::text = ANY ((ARRAY['Full'::character varying, 'Incremental'::character varying, 'Reprocess'::character varying])::text[])))` | Yes |
| `chk_pipeline_runs_loaded_balance` | CHECK | `CHECK ((((records_inserted + records_updated) + records_unchanged) <= records_accepted))` | Yes |
| `chk_pipeline_runs_name_not_blank` | CHECK | `CHECK ((btrim((pipeline_name)::text) <> ''::text))` | Yes |
| `chk_pipeline_runs_processed_balance` | CHECK | `CHECK ((records_processed = (records_accepted + records_rejected)))` | Yes |
| `chk_pipeline_runs_processed_within_staged` | CHECK | `CHECK ((records_processed <= records_staged))` | Yes |
| `chk_pipeline_runs_staged_within_extracted` | CHECK | `CHECK ((records_staged <= records_extracted))` | Yes |
| `chk_pipeline_runs_status` | CHECK | `CHECK (((status)::text = ANY ((ARRAY['Running'::character varying, 'Success'::character varying, 'Partial'::character varying, 'Failed'::character varying])::text[])))` | Yes |
| `chk_pipeline_runs_success_balance` | CHECK | `CHECK ((((status)::text <> 'Success'::text) OR ((records_extracted = records_staged) AND (records_staged = records_processed) AND (records_accepted = ((records_inserted + records_updated) + records_unchanged)) AND (successful_batches = total_batches) AND (failed_batches = 0))))` | Yes |
| `chk_pipeline_runs_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `pipeline_runs_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `pipeline_runs_failed_batches_not_null` | NOT NULL | `NOT NULL failed_batches` | Yes |
| `pipeline_runs_load_type_not_null` | NOT NULL | `NOT NULL load_type` | Yes |
| `pipeline_runs_pipeline_name_not_null` | NOT NULL | `NOT NULL pipeline_name` | Yes |
| `pipeline_runs_records_accepted_not_null` | NOT NULL | `NOT NULL records_accepted` | Yes |
| `pipeline_runs_records_extracted_not_null` | NOT NULL | `NOT NULL records_extracted` | Yes |
| `pipeline_runs_records_inserted_not_null` | NOT NULL | `NOT NULL records_inserted` | Yes |
| `pipeline_runs_records_processed_not_null` | NOT NULL | `NOT NULL records_processed` | Yes |
| `pipeline_runs_records_rejected_not_null` | NOT NULL | `NOT NULL records_rejected` | Yes |
| `pipeline_runs_records_staged_not_null` | NOT NULL | `NOT NULL records_staged` | Yes |
| `pipeline_runs_records_unchanged_not_null` | NOT NULL | `NOT NULL records_unchanged` | Yes |
| `pipeline_runs_records_updated_not_null` | NOT NULL | `NOT NULL records_updated` | Yes |
| `pipeline_runs_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `pipeline_runs_started_at_not_null` | NOT NULL | `NOT NULL started_at` | Yes |
| `pipeline_runs_status_not_null` | NOT NULL | `NOT NULL status` | Yes |
| `pipeline_runs_successful_batches_not_null` | NOT NULL | `NOT NULL successful_batches` | Yes |
| `pipeline_runs_total_batches_not_null` | NOT NULL | `NOT NULL total_batches` | Yes |
| `pipeline_runs_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### audit.ingestion_batches

One batch attempt per run, batch number and attempt number, with retry lineage.

**Object type:** Base table · **Columns:** 30 · **Constraints:** 46

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `batch_id` | `bigint` | No | PK, UK | Identity | Identifier of the ingestion batch attempt. |
| 2 | `run_id` | `bigint` | No | FK, UK | — | Identifier of the pipeline execution. |
| 3 | `batch_number` | `bigint` | No | UK | — | Batch sequence number within the run. |
| 4 | `source_name` | `varchar(100)` | No | — | — | Logical source entity name. |
| 5 | `source_type` | `varchar(20)` | No | — | — | Source medium or system type. |
| 6 | `source_location` | `text` | No | — | — | Source path or endpoint associated with the record/batch. |
| 7 | `batch_size` | `bigint` | No | — | — | Configured or recorded size of the batch. |
| 8 | `source_start_row` | `bigint` | Yes | — | — | First source row covered by the batch. |
| 9 | `source_end_row` | `bigint` | Yes | — | — | Last source row covered by the batch. |
| 10 | `page_number` | `integer` | Yes | — | — | Page number in the paginated source. |
| 11 | `status` | `varchar(20)` | No | — | `'Pending'::character varying` | Batch attempt execution status. |
| 12 | `attempt_number` | `integer` | No | UK | `1` | Attempt sequence for a batch. |
| 13 | `retry_of_batch_id` | `bigint` | Yes | FK | — | Reference to the batch attempt being retried. |
| 14 | `started_at` | `timestamp with time zone` | Yes | — | — | Timestamp for started. |
| 15 | `completed_at` | `timestamp with time zone` | Yes | — | — | Timestamp for completed. |
| 16 | `duration_seconds` | `numeric(14,3)` | Yes | — | — | Recorded elapsed lifecycle seconds; not necessarily active processing time. |
| 17 | `records_extracted` | `bigint` | No | — | `0` | Number of records extracted within the recorded scope. |
| 18 | `records_staged` | `bigint` | No | — | `0` | Number of records staged within the recorded scope. |
| 19 | `records_processed` | `bigint` | No | — | `0` | Number of records processed within the recorded scope. |
| 20 | `records_accepted` | `bigint` | No | — | `0` | Number of records accepted within the recorded scope. |
| 21 | `records_rejected` | `bigint` | No | — | `0` | Number of records rejected within the recorded scope. |
| 22 | `records_inserted` | `bigint` | No | — | `0` | Number of records inserted within the recorded scope. |
| 23 | `records_updated` | `bigint` | No | — | `0` | Number of records updated within the recorded scope. |
| 24 | `records_unchanged` | `bigint` | No | — | `0` | Number of records unchanged within the recorded scope. |
| 25 | `error_message` | `text` | Yes | — | — | Recorded error message. |
| 26 | `checkpoint` | `jsonb` | Yes | — | — | Saved progress or recovery checkpoint as JSONB. |
| 27 | `source_checksum` | `varchar(64)` | Yes | — | — | Checksum of source content used for recovery verification. |
| 28 | `metadata` | `jsonb` | Yes | — | — | Additional structured context as JSONB. |
| 29 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 30 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (46)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_ingestion_batches` | PRIMARY KEY | `PRIMARY KEY (batch_id)` | Yes |
| `uq_ingestion_batches_run_batch` | UNIQUE | `UNIQUE (run_id, batch_id)` | Yes |
| `uq_ingestion_batches_run_batch_attempt` | UNIQUE | `UNIQUE (run_id, batch_number, attempt_number)` | Yes |
| `fk_ingestion_batches_retry` | FOREIGN KEY | `FOREIGN KEY (retry_of_batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `fk_ingestion_batches_run` | FOREIGN KEY | `FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT` | Yes |
| `chk_ingestion_batches_attempt_positive` | CHECK | `CHECK ((attempt_number > 0))` | Yes |
| `chk_ingestion_batches_checksum` | CHECK | `CHECK (((source_checksum IS NULL) OR ((source_checksum)::text ~ '^[0-9a-fA-F]{64}$'::text)))` | Yes |
| `chk_ingestion_batches_completion_time` | CHECK | `CHECK (((completed_at IS NULL) OR ((started_at IS NOT NULL) AND (completed_at >= started_at))))` | Yes |
| `chk_ingestion_batches_counts_non_negative` | CHECK | `CHECK (((records_extracted >= 0) AND (records_staged >= 0) AND (records_processed >= 0) AND (records_accepted >= 0) AND (records_rejected >= 0) AND (records_inserted >= 0) AND (records_updated >= 0) AND (records_unchanged >= 0)))` | Yes |
| `chk_ingestion_batches_duration` | CHECK | `CHECK (((duration_seconds IS NULL) OR (duration_seconds >= (0)::numeric)))` | Yes |
| `chk_ingestion_batches_execution_status` | CHECK | `CHECK (((((status)::text = 'Pending'::text) AND (started_at IS NULL) AND (completed_at IS NULL) AND (duration_seconds IS NULL) AND (error_message IS NULL) AND (records_extracted = 0) AND (records_staged = 0) AND (records_processed = 0) AND (records_accepted = 0) AND (records_rejected = 0) AND (records_inserted = 0) AND (records_updated = 0) AND (records_unchanged = 0)) OR (((status)::text = 'Running'::text) AND (started_at IS NOT NULL) AND (completed_at IS NULL) AND (duration_seconds IS NULL) AND (error_message IS NULL)) OR (((status)::text = 'Success'::text) AND (started_at IS NOT NULL) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL) AND (error_message IS NULL)) OR (((status)::text = ANY ((ARRAY['Partial'::character varying, 'Failed'::character varying])::text[])) AND (started_at IS NOT NULL) AND (completed_at IS NOT NULL) AND (duration_seconds IS NOT NULL) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text))))` | Yes |
| `chk_ingestion_batches_extracted_within_size` | CHECK | `CHECK ((records_extracted <= batch_size))` | Yes |
| `chk_ingestion_batches_loaded_balance` | CHECK | `CHECK ((((records_inserted + records_updated) + records_unchanged) <= records_accepted))` | Yes |
| `chk_ingestion_batches_no_self_retry` | CHECK | `CHECK (((retry_of_batch_id IS NULL) OR (retry_of_batch_id <> batch_id)))` | Yes |
| `chk_ingestion_batches_number_positive` | CHECK | `CHECK ((batch_number > 0))` | Yes |
| `chk_ingestion_batches_processed_balance` | CHECK | `CHECK ((records_processed = (records_accepted + records_rejected)))` | Yes |
| `chk_ingestion_batches_processed_within_staged` | CHECK | `CHECK ((records_processed <= records_staged))` | Yes |
| `chk_ingestion_batches_retry_status` | CHECK | `CHECK ((((attempt_number = 1) AND (retry_of_batch_id IS NULL)) OR ((attempt_number > 1) AND (retry_of_batch_id IS NOT NULL))))` | Yes |
| `chk_ingestion_batches_size_positive` | CHECK | `CHECK ((batch_size > 0))` | Yes |
| `chk_ingestion_batches_source_location` | CHECK | `CHECK ((btrim(source_location) <> ''::text))` | Yes |
| `chk_ingestion_batches_source_name` | CHECK | `CHECK ((btrim((source_name)::text) <> ''::text))` | Yes |
| `chk_ingestion_batches_source_position` | CHECK | `CHECK (((((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSON'::character varying, 'JSONL'::character varying])::text[])) AND (source_start_row IS NOT NULL) AND (source_start_row > 0) AND (source_end_row IS NOT NULL) AND (source_end_row >= source_start_row) AND (page_number IS NULL)) OR (((source_type)::text = 'API'::text) AND (source_start_row IS NULL) AND (source_end_row IS NULL) AND (page_number IS NOT NULL) AND (page_number > 0))))` | Yes |
| `chk_ingestion_batches_source_type` | CHECK | `CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSON'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[])))` | Yes |
| `chk_ingestion_batches_staged_within_extracted` | CHECK | `CHECK ((records_staged <= records_extracted))` | Yes |
| `chk_ingestion_batches_status` | CHECK | `CHECK (((status)::text = ANY ((ARRAY['Pending'::character varying, 'Running'::character varying, 'Success'::character varying, 'Partial'::character varying, 'Failed'::character varying])::text[])))` | Yes |
| `chk_ingestion_batches_success_balance` | CHECK | `CHECK ((((status)::text <> 'Success'::text) OR ((records_extracted = records_staged) AND (records_staged = records_processed) AND (records_accepted = ((records_inserted + records_updated) + records_unchanged)) AND (((source_type)::text = 'API'::text) OR (records_extracted = ((source_end_row - source_start_row) + 1))))))` | Yes |
| `chk_ingestion_batches_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `ingestion_batches_attempt_number_not_null` | NOT NULL | `NOT NULL attempt_number` | Yes |
| `ingestion_batches_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `ingestion_batches_batch_number_not_null` | NOT NULL | `NOT NULL batch_number` | Yes |
| `ingestion_batches_batch_size_not_null` | NOT NULL | `NOT NULL batch_size` | Yes |
| `ingestion_batches_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `ingestion_batches_records_accepted_not_null` | NOT NULL | `NOT NULL records_accepted` | Yes |
| `ingestion_batches_records_extracted_not_null` | NOT NULL | `NOT NULL records_extracted` | Yes |
| `ingestion_batches_records_inserted_not_null` | NOT NULL | `NOT NULL records_inserted` | Yes |
| `ingestion_batches_records_processed_not_null` | NOT NULL | `NOT NULL records_processed` | Yes |
| `ingestion_batches_records_rejected_not_null` | NOT NULL | `NOT NULL records_rejected` | Yes |
| `ingestion_batches_records_staged_not_null` | NOT NULL | `NOT NULL records_staged` | Yes |
| `ingestion_batches_records_unchanged_not_null` | NOT NULL | `NOT NULL records_unchanged` | Yes |
| `ingestion_batches_records_updated_not_null` | NOT NULL | `NOT NULL records_updated` | Yes |
| `ingestion_batches_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `ingestion_batches_source_location_not_null` | NOT NULL | `NOT NULL source_location` | Yes |
| `ingestion_batches_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `ingestion_batches_source_type_not_null` | NOT NULL | `NOT NULL source_type` | Yes |
| `ingestion_batches_status_not_null` | NOT NULL | `NOT NULL status` | Yes |
| `ingestion_batches_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### audit.cleaning_audit

One field-level cleaning operation, including before/after values and rule evidence.

**Object type:** Base table · **Columns:** 34 · **Constraints:** 64

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `cleaning_audit_id` | `bigint` | No | PK | Identity | Unique identity of a cleaning-history event. |
| 2 | `run_id` | `bigint` | No | FK, UK | — | Identifier of the pipeline execution. |
| 3 | `batch_id` | `bigint` | No | FK, UK | — | Identifier of the ingestion batch attempt. |
| 4 | `staging_table` | `varchar(100)` | No | UK | — | Name of the staging relation associated with the record. |
| 5 | `staging_id` | `bigint` | No | UK | — | Identity or reference of the raw staging record. |
| 6 | `record_key` | `text` | Yes | — | — | Source business key used for record-level lineage. |
| 7 | `source_name` | `varchar(100)` | No | — | — | Logical source entity name. |
| 8 | `source_type` | `varchar(20)` | No | — | — | Source medium or system type. |
| 9 | `source_location` | `text` | No | — | — | Source path or endpoint associated with the record/batch. |
| 10 | `source_record_number` | `bigint` | No | — | — | Record position within its source context. |
| 11 | `field_name` | `varchar(200)` | No | UK | — | Field affected by the rule. |
| 12 | `operation_sequence` | `integer` | No | UK | `1` | Order of cleaning operations applied to a field. |
| 13 | `source_data_type` | `varchar(30)` | No | — | — | Original data type classification. |
| 14 | `target_data_type` | `varchar(30)` | No | — | — | Expected or resulting data type classification. |
| 15 | `original_value` | `jsonb` | No | — | — | Field value before cleaning, preserved as JSONB. |
| 16 | `cleaned_value` | `jsonb` | Yes | — | — | Field value after cleaning, preserved as JSONB. |
| 17 | `value_changed` | `boolean` | No | — | Generated (ALWAYS): `(((cleaning_status)::text = 'Success'::text) AND (cleaned_value IS NOT NULL) AND (original_value IS DISTINCT FROM cleaned_value))` | Generated indicator of whether the value changed. |
| 18 | `data_type_changed` | `boolean` | No | — | Generated (ALWAYS): `(((cleaning_status)::text = 'Success'::text) AND (cleaned_value IS NOT NULL) AND ((source_data_type)::text IS DISTINCT FROM (target_data_type)::text))` | Generated indicator of whether the data type changed. |
| 19 | `rule_code` | `varchar(100)` | No | — | — | Identifier of the cleaning or validation rule. |
| 20 | `rule_category` | `varchar(50)` | No | — | — | Category of cleaning rule. |
| 21 | `rule_version` | `varchar(30)` | No | — | `'1.0.0'::character varying` | Version of the applied rule. |
| 22 | `cleaning_version` | `varchar(30)` | No | — | `'1.0.0'::character varying` | Version of the cleaning implementation. |
| 23 | `rule_parameters` | `jsonb` | Yes | — | — | Structured parameters used by the rule. |
| 24 | `cleaning_status` | `varchar(20)` | No | — | — | Cleaning outcome/classification. |
| 25 | `cleaning_method` | `varchar(20)` | No | — | `'Automatic'::character varying` | Method used to clean or transform a value. |
| 26 | `performed_by` | `varchar(100)` | No | — | — | Actor or component responsible for the cleaning operation. |
| 27 | `cleaning_reason` | `text` | No | — | — | Rationale for the cleaning decision. |
| 28 | `error_message` | `text` | Yes | — | — | Recorded error message. |
| 29 | `skip_reason` | `text` | Yes | — | — | Reason that an operation was skipped. |
| 30 | `evidence_reference` | `text` | Yes | — | — | Reference to supporting cleaning evidence. |
| 31 | `original_rejection_id` | `bigint` | Yes | FK | — | Reference to the original rejection associated with a correction. |
| 32 | `metadata` | `jsonb` | Yes | — | — | Additional structured context as JSONB. |
| 33 | `cleaned_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for cleaned. |
| 34 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |

<details>
<summary>Database constraints (64)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_cleaning_audit` | PRIMARY KEY | `PRIMARY KEY (cleaning_audit_id)` | Yes |
| `uq_cleaning_audit_operation` | UNIQUE | `UNIQUE (run_id, batch_id, staging_table, staging_id, field_name, operation_sequence)` | Yes |
| `fk_cleaning_audit_batch` | FOREIGN KEY | `FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id) ON DELETE RESTRICT` | Yes |
| `fk_cleaning_audit_rejection` | FOREIGN KEY | `FOREIGN KEY (original_rejection_id) REFERENCES audit.rejected_records(rejection_id) ON DELETE RESTRICT` | Yes |
| `fk_cleaning_audit_run` | FOREIGN KEY | `FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT` | Yes |
| `chk_cleaning_audit_cleaned_type` | CHECK | `CHECK ( CASE     WHEN ((cleaning_status)::text <> 'Success'::text) THEN true     WHEN (cleaned_value IS NULL) THEN false     ELSE     CASE target_data_type         WHEN 'String'::text THEN (jsonb_typeof(cleaned_value) = 'string'::text)         WHEN 'Integer'::text THEN         CASE             WHEN (jsonb_typeof(cleaned_value) = 'number'::text) THEN (((cleaned_value #>> '{}'::text[]))::numeric = trunc(((cleaned_value #>> '{}'::text[]))::numeric))             ELSE false         END         WHEN 'Decimal'::text THEN (jsonb_typeof(cleaned_value) = 'number'::text)         WHEN 'Boolean'::text THEN (jsonb_typeof(cleaned_value) = 'boolean'::text)         WHEN 'Date'::text THEN         CASE             WHEN (jsonb_typeof(cleaned_value) = 'string'::text) THEN (((cleaned_value #>> '{}'::text[]) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'::text) AND pg_input_is_valid((cleaned_value #>> '{}'::text[]), 'date'::text))             ELSE false         END         WHEN 'Timestamp'::text THEN         CASE             WHEN (jsonb_typeof(cleaned_value) = 'string'::text) THEN (((cleaned_value #>> '{}'::text[]) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z\|[+-][0-9]{2}:[0-9]{2})$'::text) AND pg_input_is_valid((cleaned_value #>> '{}'::text[]), 'timestamp with time zone'::text))             ELSE false         END         WHEN 'Array'::text THEN (jsonb_typeof(cleaned_value) = 'array'::text)         WHEN 'Object'::text THEN (jsonb_typeof(cleaned_value) = 'object'::text)         WHEN 'Null'::text THEN (jsonb_typeof(cleaned_value) = 'null'::text)         ELSE false     END END)` | Yes |
| `chk_cleaning_audit_cleaning_version` | CHECK | `CHECK (((cleaning_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `chk_cleaning_audit_derived_evidence` | CHECK | `CHECK (((NOT (((cleaning_status)::text = 'Success'::text) AND ((rule_category)::text = 'Derived Correction'::text))) OR ((evidence_reference IS NOT NULL) AND (btrim(evidence_reference) <> ''::text))))` | Yes |
| `chk_cleaning_audit_error_message` | CHECK | `CHECK (((error_message IS NULL) OR (btrim(error_message) <> ''::text)))` | Yes |
| `chk_cleaning_audit_evidence` | CHECK | `CHECK (((evidence_reference IS NULL) OR (btrim(evidence_reference) <> ''::text)))` | Yes |
| `chk_cleaning_audit_failed` | CHECK | `CHECK ((((cleaning_status)::text <> 'Failed'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NULL) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NOT NULL) AND (btrim(error_message) <> ''::text) AND (skip_reason IS NULL))))` | Yes |
| `chk_cleaning_audit_field_name` | CHECK | `CHECK ((btrim((field_name)::text) <> ''::text))` | Yes |
| `chk_cleaning_audit_manual_evidence` | CHECK | `CHECK (((NOT (((cleaning_status)::text = 'Success'::text) AND (((cleaning_method)::text = 'Manual'::text) OR ((rule_category)::text = 'Manual Correction'::text)))) OR ((evidence_reference IS NOT NULL) AND (btrim(evidence_reference) <> ''::text))))` | Yes |
| `chk_cleaning_audit_metadata` | CHECK | `CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text)))` | Yes |
| `chk_cleaning_audit_method` | CHECK | `CHECK (((cleaning_method)::text = ANY ((ARRAY['Automatic'::character varying, 'Manual'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_no_change` | CHECK | `CHECK ((((cleaning_status)::text <> 'No Change'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (original_value = cleaned_value) AND ((source_data_type)::text = (target_data_type)::text) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NULL))))` | Yes |
| `chk_cleaning_audit_original_type` | CHECK | `CHECK ( CASE source_data_type     WHEN 'String'::text THEN (jsonb_typeof(original_value) = 'string'::text)     WHEN 'Integer'::text THEN     CASE         WHEN (jsonb_typeof(original_value) = 'number'::text) THEN (((original_value #>> '{}'::text[]))::numeric = trunc(((original_value #>> '{}'::text[]))::numeric))         ELSE false     END     WHEN 'Decimal'::text THEN (jsonb_typeof(original_value) = 'number'::text)     WHEN 'Boolean'::text THEN (jsonb_typeof(original_value) = 'boolean'::text)     WHEN 'Date'::text THEN (jsonb_typeof(original_value) = 'string'::text)     WHEN 'Timestamp'::text THEN (jsonb_typeof(original_value) = 'string'::text)     WHEN 'Array'::text THEN (jsonb_typeof(original_value) = 'array'::text)     WHEN 'Object'::text THEN (jsonb_typeof(original_value) = 'object'::text)     WHEN 'Null'::text THEN (jsonb_typeof(original_value) = 'null'::text)     ELSE false END)` | Yes |
| `chk_cleaning_audit_performed_by` | CHECK | `CHECK ((btrim((performed_by)::text) <> ''::text))` | Yes |
| `chk_cleaning_audit_reason` | CHECK | `CHECK ((btrim(cleaning_reason) <> ''::text))` | Yes |
| `chk_cleaning_audit_rule_category` | CHECK | `CHECK (((rule_category)::text = ANY ((ARRAY['Whitespace'::character varying, 'Standardization'::character varying, 'Type Conversion'::character varying, 'Format Correction'::character varying, 'Category Mapping'::character varying, 'Missing Value Treatment'::character varying, 'Derived Correction'::character varying, 'Manual Correction'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_rule_code` | CHECK | `CHECK (((rule_code)::text ~ '^[A-Z][A-Z0-9_]*$'::text))` | Yes |
| `chk_cleaning_audit_rule_parameters` | CHECK | `CHECK (((rule_parameters IS NULL) OR (jsonb_typeof(rule_parameters) = 'object'::text)))` | Yes |
| `chk_cleaning_audit_rule_version` | CHECK | `CHECK (((rule_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `chk_cleaning_audit_sequence` | CHECK | `CHECK ((operation_sequence > 0))` | Yes |
| `chk_cleaning_audit_skip_reason` | CHECK | `CHECK (((skip_reason IS NULL) OR (btrim(skip_reason) <> ''::text)))` | Yes |
| `chk_cleaning_audit_skipped` | CHECK | `CHECK ((((cleaning_status)::text <> 'Skipped'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (original_value = cleaned_value) AND (NOT value_changed) AND (NOT data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NOT NULL) AND (btrim(skip_reason) <> ''::text))))` | Yes |
| `chk_cleaning_audit_source_data_type` | CHECK | `CHECK (((source_data_type)::text = ANY ((ARRAY['String'::character varying, 'Integer'::character varying, 'Decimal'::character varying, 'Boolean'::character varying, 'Date'::character varying, 'Timestamp'::character varying, 'Array'::character varying, 'Object'::character varying, 'Null'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_source_location` | CHECK | `CHECK ((btrim(source_location) <> ''::text))` | Yes |
| `chk_cleaning_audit_source_mapping` | CHECK | `CHECK (((((staging_table)::text = 'staging.customers'::text) AND ((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.products'::text) AND ((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((staging_table)::text = 'staging.orders'::text) AND ((source_name)::text = 'orders'::text) AND ((source_type)::text = 'JSON'::text)) OR (((staging_table)::text = 'staging.order_items'::text) AND ((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.payments'::text) AND ((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text))))` | Yes |
| `chk_cleaning_audit_source_name` | CHECK | `CHECK (((source_name)::text = ANY ((ARRAY['customers'::character varying, 'products'::character varying, 'orders'::character varying, 'order_items'::character varying, 'payments'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_source_record_positive` | CHECK | `CHECK ((source_record_number > 0))` | Yes |
| `chk_cleaning_audit_source_type` | CHECK | `CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSON'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_staging_positive` | CHECK | `CHECK ((staging_id > 0))` | Yes |
| `chk_cleaning_audit_staging_table` | CHECK | `CHECK (((staging_table)::text = ANY ((ARRAY['staging.customers'::character varying, 'staging.products'::character varying, 'staging.orders'::character varying, 'staging.order_items'::character varying, 'staging.payments'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_status` | CHECK | `CHECK (((cleaning_status)::text = ANY ((ARRAY['Success'::character varying, 'Failed'::character varying, 'Skipped'::character varying, 'No Change'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_success` | CHECK | `CHECK ((((cleaning_status)::text <> 'Success'::text) OR ((original_value IS NOT NULL) AND (cleaned_value IS NOT NULL) AND (value_changed OR data_type_changed) AND (error_message IS NULL) AND (skip_reason IS NULL))))` | Yes |
| `chk_cleaning_audit_target_data_type` | CHECK | `CHECK (((target_data_type)::text = ANY ((ARRAY['String'::character varying, 'Integer'::character varying, 'Decimal'::character varying, 'Boolean'::character varying, 'Date'::character varying, 'Timestamp'::character varying, 'Array'::character varying, 'Object'::character varying, 'Null'::character varying])::text[])))` | Yes |
| `chk_cleaning_audit_timestamps` | CHECK | `CHECK ((created_at >= cleaned_at))` | Yes |
| `cleaning_audit_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `cleaning_audit_cleaned_at_not_null` | NOT NULL | `NOT NULL cleaned_at` | Yes |
| `cleaning_audit_cleaning_audit_id_not_null` | NOT NULL | `NOT NULL cleaning_audit_id` | Yes |
| `cleaning_audit_cleaning_method_not_null` | NOT NULL | `NOT NULL cleaning_method` | Yes |
| `cleaning_audit_cleaning_reason_not_null` | NOT NULL | `NOT NULL cleaning_reason` | Yes |
| `cleaning_audit_cleaning_status_not_null` | NOT NULL | `NOT NULL cleaning_status` | Yes |
| `cleaning_audit_cleaning_version_not_null` | NOT NULL | `NOT NULL cleaning_version` | Yes |
| `cleaning_audit_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `cleaning_audit_data_type_changed_not_null` | NOT NULL | `NOT NULL data_type_changed` | Yes |
| `cleaning_audit_field_name_not_null` | NOT NULL | `NOT NULL field_name` | Yes |
| `cleaning_audit_operation_sequence_not_null` | NOT NULL | `NOT NULL operation_sequence` | Yes |
| `cleaning_audit_original_value_not_null` | NOT NULL | `NOT NULL original_value` | Yes |
| `cleaning_audit_performed_by_not_null` | NOT NULL | `NOT NULL performed_by` | Yes |
| `cleaning_audit_rule_category_not_null` | NOT NULL | `NOT NULL rule_category` | Yes |
| `cleaning_audit_rule_code_not_null` | NOT NULL | `NOT NULL rule_code` | Yes |
| `cleaning_audit_rule_version_not_null` | NOT NULL | `NOT NULL rule_version` | Yes |
| `cleaning_audit_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `cleaning_audit_source_data_type_not_null` | NOT NULL | `NOT NULL source_data_type` | Yes |
| `cleaning_audit_source_location_not_null` | NOT NULL | `NOT NULL source_location` | Yes |
| `cleaning_audit_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `cleaning_audit_source_record_number_not_null` | NOT NULL | `NOT NULL source_record_number` | Yes |
| `cleaning_audit_source_type_not_null` | NOT NULL | `NOT NULL source_type` | Yes |
| `cleaning_audit_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |
| `cleaning_audit_staging_table_not_null` | NOT NULL | `NOT NULL staging_table` | Yes |
| `cleaning_audit_target_data_type_not_null` | NOT NULL | `NOT NULL target_data_type` | Yes |
| `cleaning_audit_value_changed_not_null` | NOT NULL | `NOT NULL value_changed` | Yes |

</details>

### audit.rejected_records

One rejected record per batch, staging table and staging ID, including its correction and reprocessing lifecycle.

**Object type:** Base table · **Columns:** 30 · **Constraints:** 51

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `rejection_id` | `bigint` | No | PK | Identity | Unique identity of a rejected-record entry. |
| 2 | `batch_id` | `bigint` | No | FK, UK | — | Identifier of the ingestion batch attempt. |
| 3 | `staging_table` | `varchar(100)` | No | UK | — | Name of the staging relation associated with the record. |
| 4 | `staging_id` | `bigint` | No | UK | — | Identity or reference of the raw staging record. |
| 5 | `record_key` | `text` | Yes | — | — | Source business key used for record-level lineage. |
| 6 | `source_name` | `varchar(100)` | No | — | — | Logical source entity name. |
| 7 | `source_type` | `varchar(20)` | No | — | — | Source medium or system type. |
| 8 | `source_location` | `text` | No | — | — | Source path or endpoint associated with the record/batch. |
| 9 | `source_record_number` | `bigint` | No | — | — | Record position within its source context. |
| 10 | `raw_payload` | `text` | No | — | — | Original source payload prior to normalization. |
| 11 | `rejection_category` | `varchar(50)` | No | — | — | Classification of rejection cause. |
| 12 | `rejection_reasons` | `jsonb` | No | — | — | Structured reasons for rejecting the source record. |
| 13 | `reason_count` | `integer` | No | — | — | Number of recorded rejection reasons. |
| 14 | `severity` | `varchar(20)` | No | — | `'Error'::character varying` | Severity assigned to the issue or discrepancy. |
| 15 | `rejected_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for rejected. |
| 16 | `validation_version` | `varchar(30)` | No | — | `'1.0.0'::character varying` | Version of the applied validation rules. |
| 17 | `status` | `varchar(20)` | No | — | `'Pending'::character varying` | Rejected-record lifecycle status. |
| 18 | `corrected_payload` | `jsonb` | Yes | — | — | Corrected candidate payload for reprocessing. |
| 19 | `correction_notes` | `text` | Yes | — | — | Explanation of the correction. |
| 20 | `corrected_by` | `varchar(100)` | Yes | — | — | Actor responsible for correcting the record. |
| 21 | `corrected_at` | `timestamp with time zone` | Yes | — | — | Timestamp for corrected. |
| 22 | `reprocess_attempts` | `integer` | No | — | `0` | Number of attempts to reprocess the rejection. |
| 23 | `reprocess_batch_id` | `bigint` | Yes | FK | — | Reference to the batch used for reprocessing. |
| 24 | `last_reprocessed_at` | `timestamp with time zone` | Yes | — | — | Timestamp for last reprocessed. |
| 25 | `resolved_at` | `timestamp with time zone` | Yes | — | — | Timestamp for resolved. |
| 26 | `resolution_notes` | `text` | Yes | — | — | Notes describing the rejection resolution. |
| 27 | `last_error_message` | `text` | Yes | — | — | Most recent processing error. |
| 28 | `metadata` | `jsonb` | Yes | — | — | Additional structured context as JSONB. |
| 29 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 30 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (51)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_rejected_records` | PRIMARY KEY | `PRIMARY KEY (rejection_id)` | Yes |
| `uq_rejected_records_batch_staging` | UNIQUE | `UNIQUE (batch_id, staging_table, staging_id)` | Yes |
| `fk_rejected_records_batch` | FOREIGN KEY | `FOREIGN KEY (batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `fk_rejected_records_reprocess_batch` | FOREIGN KEY | `FOREIGN KEY (reprocess_batch_id) REFERENCES audit.ingestion_batches(batch_id) ON DELETE RESTRICT` | Yes |
| `chk_rejected_records_attempt_balance` | CHECK | `CHECK ((((reprocess_attempts = 0) AND (reprocess_batch_id IS NULL) AND (last_reprocessed_at IS NULL)) OR ((reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL))))` | Yes |
| `chk_rejected_records_attempts_non_negative` | CHECK | `CHECK ((reprocess_attempts >= 0))` | Yes |
| `chk_rejected_records_category` | CHECK | `CHECK (((rejection_category)::text = ANY ((ARRAY['Missing Value'::character varying, 'Invalid Type'::character varying, 'Invalid Format'::character varying, 'Invalid Range'::character varying, 'Duplicate'::character varying, 'Business Rule'::character varying, 'Referential Integrity'::character varying, 'Calculation Error'::character varying, 'Parsing Error'::character varying, 'Multiple'::character varying])::text[])))` | Yes |
| `chk_rejected_records_category_count` | CHECK | `CHECK (((((rejection_category)::text = 'Multiple'::text) AND (reason_count > 1)) OR (((rejection_category)::text <> 'Multiple'::text) AND (reason_count = 1))))` | Yes |
| `chk_rejected_records_corrected_by` | CHECK | `CHECK (((corrected_by IS NULL) OR (btrim((corrected_by)::text) <> ''::text)))` | Yes |
| `chk_rejected_records_corrected_payload` | CHECK | `CHECK (((corrected_payload IS NULL) OR (jsonb_typeof(corrected_payload) = 'object'::text)))` | Yes |
| `chk_rejected_records_corrected_time` | CHECK | `CHECK (((corrected_at IS NULL) OR (corrected_at >= rejected_at)))` | Yes |
| `chk_rejected_records_correction_balance` | CHECK | `CHECK ((((corrected_payload IS NULL) AND (correction_notes IS NULL) AND (corrected_by IS NULL) AND (corrected_at IS NULL)) OR ((corrected_payload IS NOT NULL) AND (correction_notes IS NOT NULL) AND (corrected_by IS NOT NULL) AND (corrected_at IS NOT NULL))))` | Yes |
| `chk_rejected_records_correction_notes` | CHECK | `CHECK (((correction_notes IS NULL) OR (btrim(correction_notes) <> ''::text)))` | Yes |
| `chk_rejected_records_distinct_batch` | CHECK | `CHECK (((reprocess_batch_id IS NULL) OR (reprocess_batch_id <> batch_id)))` | Yes |
| `chk_rejected_records_lifecycle` | CHECK | `CHECK (((((status)::text = 'Pending'::text) AND (corrected_payload IS NULL) AND (correction_notes IS NULL) AND (corrected_by IS NULL) AND (corrected_at IS NULL) AND (reprocess_attempts = 0) AND (reprocess_batch_id IS NULL) AND (last_reprocessed_at IS NULL) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL)) OR (((status)::text = 'Corrected'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL) AND ((last_reprocessed_at IS NULL) OR (corrected_at >= last_reprocessed_at))) OR (((status)::text = 'Reprocessing'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NULL)) OR (((status)::text = 'Resolved'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NOT NULL) AND (resolution_notes IS NOT NULL) AND (btrim(resolution_notes) <> ''::text) AND (last_error_message IS NULL)) OR (((status)::text = 'Failed'::text) AND (corrected_payload IS NOT NULL) AND (corrected_at IS NOT NULL) AND (reprocess_attempts > 0) AND (reprocess_batch_id IS NOT NULL) AND (last_reprocessed_at IS NOT NULL) AND (last_reprocessed_at >= corrected_at) AND (resolved_at IS NULL) AND (resolution_notes IS NULL) AND (last_error_message IS NOT NULL) AND (btrim(last_error_message) <> ''::text)) OR (((status)::text = 'Ignored'::text) AND (resolved_at IS NULL) AND (resolution_notes IS NOT NULL) AND (btrim(resolution_notes) <> ''::text) AND (last_error_message IS NULL))))` | Yes |
| `chk_rejected_records_metadata_object` | CHECK | `CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text)))` | Yes |
| `chk_rejected_records_reason_count_match` | CHECK | `CHECK ( CASE     WHEN (jsonb_typeof(rejection_reasons) = 'array'::text) THEN (reason_count = jsonb_array_length(rejection_reasons))     ELSE false END)` | Yes |
| `chk_rejected_records_reason_count_positive` | CHECK | `CHECK ((reason_count > 0))` | Yes |
| `chk_rejected_records_reasons_array` | CHECK | `CHECK ((jsonb_typeof(rejection_reasons) = 'array'::text))` | Yes |
| `chk_rejected_records_reprocessed_time` | CHECK | `CHECK (((last_reprocessed_at IS NULL) OR (last_reprocessed_at >= rejected_at)))` | Yes |
| `chk_rejected_records_resolved_time` | CHECK | `CHECK (((resolved_at IS NULL) OR ((last_reprocessed_at IS NOT NULL) AND (resolved_at >= last_reprocessed_at))))` | Yes |
| `chk_rejected_records_severity` | CHECK | `CHECK (((severity)::text = ANY ((ARRAY['Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[])))` | Yes |
| `chk_rejected_records_source_location` | CHECK | `CHECK ((btrim(source_location) <> ''::text))` | Yes |
| `chk_rejected_records_source_mapping` | CHECK | `CHECK (((((staging_table)::text = 'staging.customers'::text) AND ((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.products'::text) AND ((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((staging_table)::text = 'staging.orders'::text) AND ((source_name)::text = 'orders'::text) AND ((source_type)::text = 'JSON'::text)) OR (((staging_table)::text = 'staging.order_items'::text) AND ((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((staging_table)::text = 'staging.payments'::text) AND ((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text))))` | Yes |
| `chk_rejected_records_source_name` | CHECK | `CHECK ((btrim((source_name)::text) <> ''::text))` | Yes |
| `chk_rejected_records_source_record_positive` | CHECK | `CHECK ((source_record_number > 0))` | Yes |
| `chk_rejected_records_source_type` | CHECK | `CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSON'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[])))` | Yes |
| `chk_rejected_records_staging_positive` | CHECK | `CHECK ((staging_id > 0))` | Yes |
| `chk_rejected_records_staging_table` | CHECK | `CHECK (((staging_table)::text = ANY ((ARRAY['staging.customers'::character varying, 'staging.products'::character varying, 'staging.orders'::character varying, 'staging.order_items'::character varying, 'staging.payments'::character varying])::text[])))` | Yes |
| `chk_rejected_records_status` | CHECK | `CHECK (((status)::text = ANY ((ARRAY['Pending'::character varying, 'Corrected'::character varying, 'Reprocessing'::character varying, 'Resolved'::character varying, 'Failed'::character varying, 'Ignored'::character varying])::text[])))` | Yes |
| `chk_rejected_records_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `chk_rejected_records_validation_version` | CHECK | `CHECK (((validation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `rejected_records_batch_id_not_null` | NOT NULL | `NOT NULL batch_id` | Yes |
| `rejected_records_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `rejected_records_raw_payload_not_null` | NOT NULL | `NOT NULL raw_payload` | Yes |
| `rejected_records_reason_count_not_null` | NOT NULL | `NOT NULL reason_count` | Yes |
| `rejected_records_rejected_at_not_null` | NOT NULL | `NOT NULL rejected_at` | Yes |
| `rejected_records_rejection_category_not_null` | NOT NULL | `NOT NULL rejection_category` | Yes |
| `rejected_records_rejection_id_not_null` | NOT NULL | `NOT NULL rejection_id` | Yes |
| `rejected_records_rejection_reasons_not_null` | NOT NULL | `NOT NULL rejection_reasons` | Yes |
| `rejected_records_reprocess_attempts_not_null` | NOT NULL | `NOT NULL reprocess_attempts` | Yes |
| `rejected_records_severity_not_null` | NOT NULL | `NOT NULL severity` | Yes |
| `rejected_records_source_location_not_null` | NOT NULL | `NOT NULL source_location` | Yes |
| `rejected_records_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `rejected_records_source_record_number_not_null` | NOT NULL | `NOT NULL source_record_number` | Yes |
| `rejected_records_source_type_not_null` | NOT NULL | `NOT NULL source_type` | Yes |
| `rejected_records_staging_id_not_null` | NOT NULL | `NOT NULL staging_id` | Yes |
| `rejected_records_staging_table_not_null` | NOT NULL | `NOT NULL staging_table` | Yes |
| `rejected_records_status_not_null` | NOT NULL | `NOT NULL status` | Yes |
| `rejected_records_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |
| `rejected_records_validation_version_not_null` | NOT NULL | `NOT NULL validation_version` | Yes |

</details>

### audit.quality_scores

Quality evaluation for a run or batch/source scope, with dimension counts, weights, thresholds and gate status.

**Object type:** Base table · **Columns:** 46 · **Constraints:** 75

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `quality_score_id` | `bigint` | No | PK | Identity | Unique identity of the quality evaluation. |
| 2 | `run_id` | `bigint` | No | FK | — | Identifier of the pipeline execution. |
| 3 | `batch_id` | `bigint` | Yes | FK | — | Identifier of the ingestion batch attempt. |
| 4 | `source_name` | `varchar(100)` | No | — | — | Logical source entity name. |
| 5 | `source_type` | `varchar(20)` | No | — | — | Source medium or system type. |
| 6 | `score_scope` | `varchar(20)` | No | — | — | Level at which the score is evaluated. |
| 7 | `evaluation_stage` | `varchar(20)` | No | — | — | Pipeline stage evaluated for quality. |
| 8 | `validation_version` | `varchar(30)` | No | — | `'1.0.0'::character varying` | Version of the applied validation rules. |
| 9 | `scoring_version` | `varchar(30)` | No | — | `'1.0.0'::character varying` | Version of the scoring methodology. |
| 10 | `total_records` | `bigint` | No | — | — | Number of records in the evaluation scope. |
| 11 | `records_accepted` | `bigint` | Yes | — | — | Number of records accepted within the recorded scope. |
| 12 | `records_rejected` | `bigint` | Yes | — | — | Number of records rejected within the recorded scope. |
| 13 | `critical_issue_count` | `bigint` | Yes | — | — | Count of issues classified as critical. |
| 14 | `completeness_evaluated` | `bigint` | No | — | `0` | Number of completeness evaluations. |
| 15 | `completeness_passed` | `bigint` | No | — | `0` | Number of passing completeness evaluations. |
| 16 | `completeness_failed` | `bigint` | No | — | `0` | Number of failing completeness evaluations. |
| 17 | `completeness_score` | `numeric(5,2)` | Yes | — | Generated (ALWAYS): `round((((completeness_passed)::numeric * (100)::numeric) / (NULLIF(completeness_evaluated, 0))::numeric), 2)` | Calculated completeness score. |
| 18 | `uniqueness_evaluated` | `bigint` | No | — | `0` | Number of uniqueness evaluations. |
| 19 | `uniqueness_passed` | `bigint` | No | — | `0` | Number of passing uniqueness evaluations. |
| 20 | `uniqueness_failed` | `bigint` | No | — | `0` | Number of failing uniqueness evaluations. |
| 21 | `uniqueness_score` | `numeric(5,2)` | Yes | — | Generated (ALWAYS): `round((((uniqueness_passed)::numeric * (100)::numeric) / (NULLIF(uniqueness_evaluated, 0))::numeric), 2)` | Calculated uniqueness score. |
| 22 | `validity_evaluated` | `bigint` | No | — | `0` | Number of validity evaluations. |
| 23 | `validity_passed` | `bigint` | No | — | `0` | Number of passing validity evaluations. |
| 24 | `validity_failed` | `bigint` | No | — | `0` | Number of failing validity evaluations. |
| 25 | `validity_score` | `numeric(5,2)` | Yes | — | Generated (ALWAYS): `round((((validity_passed)::numeric * (100)::numeric) / (NULLIF(validity_evaluated, 0))::numeric), 2)` | Calculated validity score. |
| 26 | `consistency_evaluated` | `bigint` | No | — | `0` | Number of consistency evaluations. |
| 27 | `consistency_passed` | `bigint` | No | — | `0` | Number of passing consistency evaluations. |
| 28 | `consistency_failed` | `bigint` | No | — | `0` | Number of failing consistency evaluations. |
| 29 | `consistency_score` | `numeric(5,2)` | Yes | — | Generated (ALWAYS): `round((((consistency_passed)::numeric * (100)::numeric) / (NULLIF(consistency_evaluated, 0))::numeric), 2)` | Calculated consistency score. |
| 30 | `completeness_weight` | `numeric(5,2)` | No | — | `25.00` | Weight assigned to completeness in overall scoring. |
| 31 | `uniqueness_weight` | `numeric(5,2)` | No | — | `20.00` | Weight assigned to uniqueness in overall scoring. |
| 32 | `validity_weight` | `numeric(5,2)` | No | — | `30.00` | Weight assigned to validity in overall scoring. |
| 33 | `consistency_weight` | `numeric(5,2)` | No | — | `25.00` | Weight assigned to consistency in overall scoring. |
| 34 | `overall_quality_score` | `numeric(5,2)` | Yes | — | Generated (ALWAYS): `round((((((round((((completeness_passed)::numeric * (100)::numeric) / (NULLIF(completeness_evaluated, 0))::numeric), 2) * completeness_weight) + (round((((uniqueness_passed)::numeric * (100)::numeric) / (NULLIF(uniqueness_evaluated, 0))::numeric), 2) * uniqueness_weight)) + (round((((validity_passed)::numeric * (100)::numeric) / (NULLIF(validity_evaluated, 0))::numeric), 2) * validity_weight)) + (round((((consistency_passed)::numeric * (100)::numeric) / (NULLIF(consistency_evaluated, 0))::numeric), 2) * consistency_weight)) / (100)::numeric), 2)` | Weighted overall data quality score. |
| 35 | `overall_threshold` | `numeric(5,2)` | No | — | `90.00` | Minimum overall score required by the gate. |
| 36 | `completeness_threshold` | `numeric(5,2)` | No | — | `90.00` | Minimum completeness score required by the gate. |
| 37 | `uniqueness_threshold` | `numeric(5,2)` | No | — | `90.00` | Minimum uniqueness score required by the gate. |
| 38 | `validity_threshold` | `numeric(5,2)` | No | — | `90.00` | Minimum validity score required by the gate. |
| 39 | `consistency_threshold` | `numeric(5,2)` | No | — | `90.00` | Minimum consistency score required by the gate. |
| 40 | `quality_level` | `varchar(20)` | No | — | — | Quality band assigned to the evaluation. |
| 41 | `quality_gate_status` | `varchar(20)` | No | — | — | Result of the quality-gate evaluation. |
| 42 | `quality_gate_reasons` | `jsonb` | No | — | `'[]'::jsonb` | Structured explanation of the gate result. |
| 43 | `metadata` | `jsonb` | Yes | — | — | Additional structured context as JSONB. |
| 44 | `evaluated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for evaluated. |
| 45 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 46 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (75)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_quality_scores` | PRIMARY KEY | `PRIMARY KEY (quality_score_id)` | Yes |
| `fk_quality_scores_run` | FOREIGN KEY | `FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT` | Yes |
| `fk_quality_scores_run_batch` | FOREIGN KEY | `FOREIGN KEY (run_id, batch_id) REFERENCES audit.ingestion_batches(run_id, batch_id) ON DELETE RESTRICT` | Yes |
| `chk_quality_scores_accepted_non_negative` | CHECK | `CHECK (((records_accepted IS NULL) OR (records_accepted >= 0)))` | Yes |
| `chk_quality_scores_completeness_balance` | CHECK | `CHECK (((completeness_passed + completeness_failed) = completeness_evaluated))` | Yes |
| `chk_quality_scores_completeness_non_negative` | CHECK | `CHECK (((completeness_evaluated >= 0) AND (completeness_passed >= 0) AND (completeness_failed >= 0)))` | Yes |
| `chk_quality_scores_completeness_within_total` | CHECK | `CHECK ((completeness_evaluated <= total_records))` | Yes |
| `chk_quality_scores_consistency_balance` | CHECK | `CHECK (((consistency_passed + consistency_failed) = consistency_evaluated))` | Yes |
| `chk_quality_scores_consistency_non_negative` | CHECK | `CHECK (((consistency_evaluated >= 0) AND (consistency_passed >= 0) AND (consistency_failed >= 0)))` | Yes |
| `chk_quality_scores_consistency_within_total` | CHECK | `CHECK ((consistency_evaluated <= total_records))` | Yes |
| `chk_quality_scores_critical_non_negative` | CHECK | `CHECK (((critical_issue_count IS NULL) OR (critical_issue_count >= 0)))` | Yes |
| `chk_quality_scores_gate_match` | CHECK | `CHECK ( CASE     WHEN ((overall_quality_score IS NOT NULL) AND (completeness_score IS NOT NULL) AND (uniqueness_score IS NOT NULL) AND (validity_score IS NOT NULL) AND (consistency_score IS NOT NULL) AND (critical_issue_count IS NOT NULL)) THEN ((((quality_gate_status)::text = 'Passed'::text) AND ((overall_quality_score >= overall_threshold) AND (completeness_score >= completeness_threshold) AND (uniqueness_score >= uniqueness_threshold) AND (validity_score >= validity_threshold) AND (consistency_score >= consistency_threshold) AND (critical_issue_count = 0))) OR (((quality_gate_status)::text = 'Failed'::text) AND (NOT ((overall_quality_score >= overall_threshold) AND (completeness_score >= completeness_threshold) AND (uniqueness_score >= uniqueness_threshold) AND (validity_score >= validity_threshold) AND (consistency_score >= consistency_threshold) AND (critical_issue_count = 0)))))     ELSE ((quality_gate_status)::text = 'Not Evaluated'::text) END)` | Yes |
| `chk_quality_scores_gate_reasons_array` | CHECK | `CHECK ((jsonb_typeof(quality_gate_reasons) = 'array'::text))` | Yes |
| `chk_quality_scores_gate_reasons_balance` | CHECK | `CHECK ( CASE     WHEN (jsonb_typeof(quality_gate_reasons) = 'array'::text) THEN ((((quality_gate_status)::text = 'Passed'::text) AND (jsonb_array_length(quality_gate_reasons) = 0)) OR (((quality_gate_status)::text = ANY ((ARRAY['Failed'::character varying, 'Not Evaluated'::character varying])::text[])) AND (jsonb_array_length(quality_gate_reasons) > 0)))     ELSE false END)` | Yes |
| `chk_quality_scores_gate_status` | CHECK | `CHECK (((quality_gate_status)::text = ANY ((ARRAY['Passed'::character varying, 'Failed'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_quality_scores_level` | CHECK | `CHECK (((quality_level)::text = ANY ((ARRAY['Excellent'::character varying, 'Good'::character varying, 'Acceptable'::character varying, 'Poor'::character varying, 'Critical'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_quality_scores_level_match` | CHECK | `CHECK ( CASE     WHEN (overall_quality_score IS NULL) THEN ((quality_level)::text = 'Not Evaluated'::text)     ELSE ((((quality_level)::text = 'Excellent'::text) AND (overall_quality_score >= (95)::numeric)) OR (((quality_level)::text = 'Good'::text) AND (overall_quality_score >= (90)::numeric) AND (overall_quality_score < (95)::numeric)) OR (((quality_level)::text = 'Acceptable'::text) AND (overall_quality_score >= (80)::numeric) AND (overall_quality_score < (90)::numeric)) OR (((quality_level)::text = 'Poor'::text) AND (overall_quality_score >= (70)::numeric) AND (overall_quality_score < (80)::numeric)) OR (((quality_level)::text = 'Critical'::text) AND (overall_quality_score < (70)::numeric))) END)` | Yes |
| `chk_quality_scores_metadata_object` | CHECK | `CHECK (((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text)))` | Yes |
| `chk_quality_scores_rejected_non_negative` | CHECK | `CHECK (((records_rejected IS NULL) OR (records_rejected >= 0)))` | Yes |
| `chk_quality_scores_scope` | CHECK | `CHECK (((score_scope)::text = ANY ((ARRAY['Batch'::character varying, 'Dataset'::character varying])::text[])))` | Yes |
| `chk_quality_scores_scope_batch` | CHECK | `CHECK (((((score_scope)::text = 'Batch'::text) AND (batch_id IS NOT NULL)) OR (((score_scope)::text = 'Dataset'::text) AND (batch_id IS NULL))))` | Yes |
| `chk_quality_scores_scoring_version` | CHECK | `CHECK (((scoring_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `chk_quality_scores_source_mapping` | CHECK | `CHECK (((((source_name)::text = 'customers'::text) AND ((source_type)::text = 'CSV'::text)) OR (((source_name)::text = 'products'::text) AND ((source_type)::text = 'API'::text)) OR (((source_name)::text = 'orders'::text) AND ((source_type)::text = 'JSON'::text)) OR (((source_name)::text = 'order_items'::text) AND ((source_type)::text = 'CSV'::text)) OR (((source_name)::text = 'payments'::text) AND ((source_type)::text = 'JSONL'::text))))` | Yes |
| `chk_quality_scores_source_name` | CHECK | `CHECK (((source_name)::text = ANY ((ARRAY['customers'::character varying, 'products'::character varying, 'orders'::character varying, 'order_items'::character varying, 'payments'::character varying])::text[])))` | Yes |
| `chk_quality_scores_source_type` | CHECK | `CHECK (((source_type)::text = ANY ((ARRAY['CSV'::character varying, 'JSON'::character varying, 'JSONL'::character varying, 'API'::character varying])::text[])))` | Yes |
| `chk_quality_scores_stage` | CHECK | `CHECK (((evaluation_stage)::text = ANY ((ARRAY['Raw'::character varying, 'Cleaned'::character varying])::text[])))` | Yes |
| `chk_quality_scores_stage_balance` | CHECK | `CHECK (((((evaluation_stage)::text = 'Raw'::text) AND (records_accepted IS NULL) AND (records_rejected IS NULL)) OR (((evaluation_stage)::text = 'Cleaned'::text) AND (records_accepted IS NOT NULL) AND (records_rejected IS NOT NULL) AND ((records_accepted + records_rejected) = total_records))))` | Yes |
| `chk_quality_scores_thresholds_range` | CHECK | `CHECK ((((overall_threshold >= (0)::numeric) AND (overall_threshold <= (100)::numeric)) AND ((completeness_threshold >= (0)::numeric) AND (completeness_threshold <= (100)::numeric)) AND ((uniqueness_threshold >= (0)::numeric) AND (uniqueness_threshold <= (100)::numeric)) AND ((validity_threshold >= (0)::numeric) AND (validity_threshold <= (100)::numeric)) AND ((consistency_threshold >= (0)::numeric) AND (consistency_threshold <= (100)::numeric))))` | Yes |
| `chk_quality_scores_total_non_negative` | CHECK | `CHECK ((total_records >= 0))` | Yes |
| `chk_quality_scores_uniqueness_balance` | CHECK | `CHECK (((uniqueness_passed + uniqueness_failed) = uniqueness_evaluated))` | Yes |
| `chk_quality_scores_uniqueness_non_negative` | CHECK | `CHECK (((uniqueness_evaluated >= 0) AND (uniqueness_passed >= 0) AND (uniqueness_failed >= 0)))` | Yes |
| `chk_quality_scores_uniqueness_within_total` | CHECK | `CHECK ((uniqueness_evaluated <= total_records))` | Yes |
| `chk_quality_scores_updated_after_created` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `chk_quality_scores_validation_version` | CHECK | `CHECK (((validation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `chk_quality_scores_validity_balance` | CHECK | `CHECK (((validity_passed + validity_failed) = validity_evaluated))` | Yes |
| `chk_quality_scores_validity_non_negative` | CHECK | `CHECK (((validity_evaluated >= 0) AND (validity_passed >= 0) AND (validity_failed >= 0)))` | Yes |
| `chk_quality_scores_validity_within_total` | CHECK | `CHECK ((validity_evaluated <= total_records))` | Yes |
| `chk_quality_scores_weights_balance` | CHECK | `CHECK (((((completeness_weight + uniqueness_weight) + validity_weight) + consistency_weight) = (100)::numeric))` | Yes |
| `chk_quality_scores_weights_range` | CHECK | `CHECK ((((completeness_weight >= (0)::numeric) AND (completeness_weight <= (100)::numeric)) AND ((uniqueness_weight >= (0)::numeric) AND (uniqueness_weight <= (100)::numeric)) AND ((validity_weight >= (0)::numeric) AND (validity_weight <= (100)::numeric)) AND ((consistency_weight >= (0)::numeric) AND (consistency_weight <= (100)::numeric))))` | Yes |
| `quality_scores_completeness_evaluated_not_null` | NOT NULL | `NOT NULL completeness_evaluated` | Yes |
| `quality_scores_completeness_failed_not_null` | NOT NULL | `NOT NULL completeness_failed` | Yes |
| `quality_scores_completeness_passed_not_null` | NOT NULL | `NOT NULL completeness_passed` | Yes |
| `quality_scores_completeness_threshold_not_null` | NOT NULL | `NOT NULL completeness_threshold` | Yes |
| `quality_scores_completeness_weight_not_null` | NOT NULL | `NOT NULL completeness_weight` | Yes |
| `quality_scores_consistency_evaluated_not_null` | NOT NULL | `NOT NULL consistency_evaluated` | Yes |
| `quality_scores_consistency_failed_not_null` | NOT NULL | `NOT NULL consistency_failed` | Yes |
| `quality_scores_consistency_passed_not_null` | NOT NULL | `NOT NULL consistency_passed` | Yes |
| `quality_scores_consistency_threshold_not_null` | NOT NULL | `NOT NULL consistency_threshold` | Yes |
| `quality_scores_consistency_weight_not_null` | NOT NULL | `NOT NULL consistency_weight` | Yes |
| `quality_scores_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `quality_scores_evaluated_at_not_null` | NOT NULL | `NOT NULL evaluated_at` | Yes |
| `quality_scores_evaluation_stage_not_null` | NOT NULL | `NOT NULL evaluation_stage` | Yes |
| `quality_scores_overall_threshold_not_null` | NOT NULL | `NOT NULL overall_threshold` | Yes |
| `quality_scores_quality_gate_reasons_not_null` | NOT NULL | `NOT NULL quality_gate_reasons` | Yes |
| `quality_scores_quality_gate_status_not_null` | NOT NULL | `NOT NULL quality_gate_status` | Yes |
| `quality_scores_quality_level_not_null` | NOT NULL | `NOT NULL quality_level` | Yes |
| `quality_scores_quality_score_id_not_null` | NOT NULL | `NOT NULL quality_score_id` | Yes |
| `quality_scores_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `quality_scores_score_scope_not_null` | NOT NULL | `NOT NULL score_scope` | Yes |
| `quality_scores_scoring_version_not_null` | NOT NULL | `NOT NULL scoring_version` | Yes |
| `quality_scores_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `quality_scores_source_type_not_null` | NOT NULL | `NOT NULL source_type` | Yes |
| `quality_scores_total_records_not_null` | NOT NULL | `NOT NULL total_records` | Yes |
| `quality_scores_uniqueness_evaluated_not_null` | NOT NULL | `NOT NULL uniqueness_evaluated` | Yes |
| `quality_scores_uniqueness_failed_not_null` | NOT NULL | `NOT NULL uniqueness_failed` | Yes |
| `quality_scores_uniqueness_passed_not_null` | NOT NULL | `NOT NULL uniqueness_passed` | Yes |
| `quality_scores_uniqueness_threshold_not_null` | NOT NULL | `NOT NULL uniqueness_threshold` | Yes |
| `quality_scores_uniqueness_weight_not_null` | NOT NULL | `NOT NULL uniqueness_weight` | Yes |
| `quality_scores_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |
| `quality_scores_validation_version_not_null` | NOT NULL | `NOT NULL validation_version` | Yes |
| `quality_scores_validity_evaluated_not_null` | NOT NULL | `NOT NULL validity_evaluated` | Yes |
| `quality_scores_validity_failed_not_null` | NOT NULL | `NOT NULL validity_failed` | Yes |
| `quality_scores_validity_passed_not_null` | NOT NULL | `NOT NULL validity_passed` | Yes |
| `quality_scores_validity_threshold_not_null` | NOT NULL | `NOT NULL validity_threshold` | Yes |
| `quality_scores_validity_weight_not_null` | NOT NULL | `NOT NULL validity_weight` | Yes |

</details>

### audit.reconciliation

One reconciliation result per run, order and reconciliation version.

**Object type:** Base table · **Columns:** 60 · **Constraints:** 79

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `reconciliation_id` | `bigint` | No | PK | Identity | Unique identity of an order reconciliation result. |
| 2 | `run_id` | `bigint` | No | FK, UK | — | Identifier of the pipeline execution. |
| 3 | `order_id` | `bigint` | No | FK, UK | — | Order business identifier. |
| 4 | `reconciliation_version` | `varchar(30)` | No | UK | `'1.0.0'::character varying` | Version of the reconciliation result/rules. |
| 5 | `order_status` | `varchar(20)` | No | — | — | Order lifecycle status. |
| 6 | `currency` | `varchar(3)` | No | — | `'INR'::character varying` | Transaction or product currency; core constraints require INR where applicable. |
| 7 | `order_date` | `timestamp with time zone` | No | — | — | Date and time the order was placed. |
| 8 | `order_updated_at` | `timestamp with time zone` | No | — | — | Timestamp of the order version used for reconciliation. |
| 9 | `order_subtotal` | `numeric(12,2)` | No | — | — | Recorded order-header subtotal. |
| 10 | `order_discount_amount` | `numeric(12,2)` | No | — | — | Recorded order-header discount amount. |
| 11 | `order_tax_amount` | `numeric(12,2)` | No | — | — | Recorded order-header tax amount. |
| 12 | `shipping_charge` | `numeric(10,2)` | No | — | — | Shipping fee included in the order total. |
| 13 | `order_total_amount` | `numeric(12,2)` | No | — | — | Recorded order-header total amount. |
| 14 | `items_data_complete` | `boolean` | No | — | `false` | Whether order-item data is sufficiently complete for reconciliation. |
| 15 | `payments_data_complete` | `boolean` | No | — | `false` | Whether payment data is sufficiently complete for reconciliation. |
| 16 | `refund_validation_complete` | `boolean` | No | — | `false` | Whether refund validation was completed. |
| 17 | `item_count` | `bigint` | Yes | — | — | Number of item records associated with the order. |
| 18 | `items_subtotal` | `numeric(18,2)` | Yes | — | — | Aggregate order-item subtotal. |
| 19 | `items_discount_amount` | `numeric(18,2)` | Yes | — | — | Aggregate order-item discount amount. |
| 20 | `items_tax_amount` | `numeric(18,2)` | Yes | — | — | Aggregate order-item tax amount. |
| 21 | `items_total_amount` | `numeric(18,2)` | Yes | — | — | Aggregate order-item total amount. |
| 22 | `expected_order_total` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(items_total_amount + shipping_charge)` | Calculated expected order total from reconciliation inputs. |
| 23 | `subtotal_difference` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(order_subtotal - items_subtotal)` | Difference between reported and calculated subtotals. |
| 24 | `discount_difference` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(order_discount_amount - items_discount_amount)` | Difference between reported and calculated discounts. |
| 25 | `tax_difference` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(order_tax_amount - items_tax_amount)` | Difference between reported and calculated tax. |
| 26 | `order_total_difference` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(order_total_amount - (items_total_amount + shipping_charge))` | Difference between order total and expected order total. |
| 27 | `payment_count` | `bigint` | Yes | — | — | Number of payment records associated with the order. |
| 28 | `successful_payment_count` | `bigint` | Yes | — | — | Count of successful payment transactions. |
| 29 | `failed_payment_count` | `bigint` | Yes | — | — | Count of failed payment transactions. |
| 30 | `pending_payment_count` | `bigint` | Yes | — | — | Count of pending payment transactions. |
| 31 | `cancelled_payment_count` | `bigint` | Yes | — | — | Count of cancelled payment transactions. |
| 32 | `successful_payment_amount` | `numeric(18,2)` | Yes | — | — | Total value of successful payment transactions. |
| 33 | `refund_count` | `bigint` | Yes | — | — | Number of refund records associated with the order. |
| 34 | `successful_refund_count` | `bigint` | Yes | — | — | Count of successful refund transactions. |
| 35 | `failed_refund_count` | `bigint` | Yes | — | — | Count of failed refund transactions. |
| 36 | `pending_refund_count` | `bigint` | Yes | — | — | Count of pending refund transactions. |
| 37 | `cancelled_refund_count` | `bigint` | Yes | — | — | Count of cancelled refund transactions. |
| 38 | `successful_refund_amount` | `numeric(18,2)` | Yes | — | — | Total value of successful refund transactions. |
| 39 | `invalid_refund_count` | `bigint` | Yes | — | — | Number of refunds classified as invalid. |
| 40 | `excess_refund_amount` | `numeric(18,2)` | Yes | — | — | Amount of refunds in excess of the applicable allowed amount. |
| 41 | `net_payment_amount` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `(successful_payment_amount - successful_refund_amount)` | Successful payment amount less successful refund amount. |
| 42 | `expected_payment_amount` | `numeric(12,2)` | No | — | Generated (ALWAYS): ` CASE     WHEN ((order_status)::text = ANY ((ARRAY['Cancelled'::character varying, 'Returned'::character varying])::text[])) THEN (0)::numeric     ELSE order_total_amount END` | Expected payment amount under order/status rules. |
| 43 | `payment_difference` | `numeric(20,2)` | Yes | — | Generated (ALWAYS): `( CASE     WHEN ((order_status)::text = ANY ((ARRAY['Cancelled'::character varying, 'Returned'::character varying])::text[])) THEN (0)::numeric     ELSE order_total_amount END - (successful_payment_amount - successful_refund_amount))` | Difference between net and expected payment amount, as defined by reconciliation rules. |
| 44 | `payment_classification` | `varchar(30)` | No | — | `'Not Evaluated'::character varying` | Business classification of payment coverage/settlement. |
| 45 | `refund_classification` | `varchar(30)` | No | — | `'Not Evaluated'::character varying` | Business classification of refund behavior. |
| 46 | `item_reconciliation_status` | `varchar(20)` | No | — | `'Not Evaluated'::character varying` | Outcome of order-item reconciliation. |
| 47 | `payment_reconciliation_status` | `varchar(20)` | No | — | `'Not Evaluated'::character varying` | Outcome of payment reconciliation. |
| 48 | `refund_reconciliation_status` | `varchar(20)` | No | — | `'Not Evaluated'::character varying` | Outcome of refund reconciliation. |
| 49 | `reconciliation_status` | `varchar(20)` | No | — | `'Not Evaluated'::character varying` | Overall reconciliation outcome. |
| 50 | `discrepancy_count` | `integer` | No | — | `0` | Count of recorded reconciliation discrepancies. |
| 51 | `discrepancy_details` | `jsonb` | No | — | `'[]'::jsonb` | Structured details of detected differences. |
| 52 | `severity` | `varchar(20)` | No | — | `'None'::character varying` | Severity assigned to the issue or discrepancy. |
| 53 | `tolerance_amount` | `numeric(10,2)` | No | — | `0.00` | Allowed monetary difference used in reconciliation. |
| 54 | `settlement_deadline` | `timestamp with time zone` | Yes | — | — | Deadline for expected settlement. |
| 55 | `settlement_status` | `varchar(20)` | No | — | `'Not Evaluated'::character varying` | Settlement state under reconciliation rules. |
| 56 | `metadata` | `jsonb` | Yes | — | — | Additional structured context as JSONB. |
| 57 | `reconciliation_notes` | `text` | Yes | — | — | Notes explaining the reconciliation result. |
| 58 | `reconciled_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for reconciled. |
| 59 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 60 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (79)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `pk_reconciliation` | PRIMARY KEY | `PRIMARY KEY (reconciliation_id)` | Yes |
| `uq_reconciliation_measurement` | UNIQUE | `UNIQUE (run_id, order_id, reconciliation_version)` | Yes |
| `fk_reconciliation_order` | FOREIGN KEY | `FOREIGN KEY (order_id) REFERENCES core.orders(order_id) ON DELETE RESTRICT` | Yes |
| `fk_reconciliation_run` | FOREIGN KEY | `FOREIGN KEY (run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT` | Yes |
| `chk_reconciliation_critical_refund` | CHECK | `CHECK (((((refund_validation_complete AND ((invalid_refund_count > 0) OR (excess_refund_amount > (0)::numeric))) IS NOT TRUE) OR (((refund_reconciliation_status)::text = 'Mismatch'::text) AND ((severity)::text = 'Critical'::text))) AND (((payments_data_complete AND (net_payment_amount < (0)::numeric)) IS NOT TRUE) OR (((payment_reconciliation_status)::text = 'Mismatch'::text) AND ((severity)::text = 'Critical'::text)))))` | Yes |
| `chk_reconciliation_currency` | CHECK | `CHECK (((currency)::text = 'INR'::text))` | Yes |
| `chk_reconciliation_discrepancy_count` | CHECK | `CHECK ((discrepancy_count >= 0))` | Yes |
| `chk_reconciliation_discrepancy_details` | CHECK | `CHECK ( CASE     WHEN (jsonb_typeof(discrepancy_details) = 'array'::text) THEN (discrepancy_count = jsonb_array_length(discrepancy_details))     ELSE false END)` | Yes |
| `chk_reconciliation_discrepancy_status` | CHECK | `CHECK (((((reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Not Evaluated'::character varying])::text[])) AND (discrepancy_count = 0) AND ((severity)::text = 'None'::text)) OR (((reconciliation_status)::text = 'Mismatch'::text) AND (discrepancy_count > 0) AND ((severity)::text = ANY ((ARRAY['Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[])))))` | Yes |
| `chk_reconciliation_empty_items` | CHECK | `CHECK (((item_count IS NULL) OR (item_count <> 0) OR ((items_subtotal IS NOT NULL) AND (items_subtotal = (0)::numeric) AND (items_discount_amount IS NOT NULL) AND (items_discount_amount = (0)::numeric) AND (items_tax_amount IS NOT NULL) AND (items_tax_amount = (0)::numeric) AND (items_total_amount IS NOT NULL) AND (items_total_amount = (0)::numeric))))` | Yes |
| `chk_reconciliation_excess_refund_amount` | CHECK | `CHECK (((excess_refund_amount IS NULL) OR ((excess_refund_amount >= (0)::numeric) AND (successful_refund_amount IS NOT NULL) AND (excess_refund_amount <= successful_refund_amount))))` | Yes |
| `chk_reconciliation_invalid_refund_count` | CHECK | `CHECK (((invalid_refund_count IS NULL) OR ((invalid_refund_count >= 0) AND (refund_count IS NOT NULL) AND (invalid_refund_count <= refund_count))))` | Yes |
| `chk_reconciliation_item_amounts` | CHECK | `CHECK ((((items_subtotal IS NULL) OR (items_subtotal >= (0)::numeric)) AND ((items_discount_amount IS NULL) OR (items_discount_amount >= (0)::numeric)) AND ((items_tax_amount IS NULL) OR (items_tax_amount >= (0)::numeric)) AND ((items_total_amount IS NULL) OR (items_total_amount >= (0)::numeric))))` | Yes |
| `chk_reconciliation_item_count` | CHECK | `CHECK (((item_count IS NULL) OR (item_count >= 0)))` | Yes |
| `chk_reconciliation_item_coverage` | CHECK | `CHECK (((items_data_complete AND (item_count IS NOT NULL) AND (items_subtotal IS NOT NULL) AND (items_discount_amount IS NOT NULL) AND (items_tax_amount IS NOT NULL) AND (items_total_amount IS NOT NULL)) OR ((NOT items_data_complete) AND (item_count IS NULL) AND (items_subtotal IS NULL) AND (items_discount_amount IS NULL) AND (items_tax_amount IS NULL) AND (items_total_amount IS NULL))))` | Yes |
| `chk_reconciliation_item_discount` | CHECK | `CHECK (((items_discount_amount IS NULL) OR (items_subtotal IS NULL) OR (items_discount_amount <= items_subtotal)))` | Yes |
| `chk_reconciliation_item_formula` | CHECK | `CHECK (((items_subtotal IS NULL) OR (items_discount_amount IS NULL) OR (items_tax_amount IS NULL) OR (items_total_amount IS NULL) OR (items_total_amount = ((items_subtotal - items_discount_amount) + items_tax_amount))))` | Yes |
| `chk_reconciliation_item_status` | CHECK | `CHECK (((item_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_item_status_match` | CHECK | `CHECK ( CASE     WHEN (NOT items_data_complete) THEN ((item_reconciliation_status)::text = 'Not Evaluated'::text)     WHEN (item_count = 0) THEN ((item_reconciliation_status)::text = 'Mismatch'::text)     WHEN (item_count > 0) THEN ((((item_reconciliation_status)::text = 'Matched'::text) AND (abs(subtotal_difference) <= tolerance_amount) AND (abs(discount_difference) <= tolerance_amount) AND (abs(tax_difference) <= tolerance_amount) AND (abs(order_total_difference) <= tolerance_amount)) OR (((item_reconciliation_status)::text = 'Mismatch'::text) AND (NOT ((abs(subtotal_difference) <= tolerance_amount) AND (abs(discount_difference) <= tolerance_amount) AND (abs(tax_difference) <= tolerance_amount) AND (abs(order_total_difference) <= tolerance_amount)))))     ELSE false END)` | Yes |
| `chk_reconciliation_metadata` | CHECK | `CHECK ((((metadata IS NULL) OR (jsonb_typeof(metadata) = 'object'::text)) AND ((reconciliation_notes IS NULL) OR (btrim(reconciliation_notes) <> ''::text))))` | Yes |
| `chk_reconciliation_order_amounts` | CHECK | `CHECK (((order_subtotal >= (0)::numeric) AND (order_discount_amount >= (0)::numeric) AND (order_tax_amount >= (0)::numeric) AND (shipping_charge >= (0)::numeric) AND (order_total_amount >= (0)::numeric)))` | Yes |
| `chk_reconciliation_order_dates` | CHECK | `CHECK ((order_updated_at >= order_date))` | Yes |
| `chk_reconciliation_order_discount` | CHECK | `CHECK ((order_discount_amount <= order_subtotal))` | Yes |
| `chk_reconciliation_order_formula` | CHECK | `CHECK ((order_total_amount = (((order_subtotal - order_discount_amount) + order_tax_amount) + shipping_charge)))` | Yes |
| `chk_reconciliation_order_status` | CHECK | `CHECK (((order_status)::text = ANY ((ARRAY['Pending'::character varying, 'Confirmed'::character varying, 'Processing'::character varying, 'Shipped'::character varying, 'Delivered'::character varying, 'Cancelled'::character varying, 'Returned'::character varying])::text[])))` | Yes |
| `chk_reconciliation_overall_status` | CHECK | `CHECK (((reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_overall_status_match` | CHECK | `CHECK ( CASE     WHEN ((('Mismatch'::text = (item_reconciliation_status)::text) OR ('Mismatch'::text = (payment_reconciliation_status)::text)) OR ('Mismatch'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Mismatch'::text)     WHEN ((('Not Evaluated'::text = (item_reconciliation_status)::text) OR ('Not Evaluated'::text = (payment_reconciliation_status)::text)) OR ('Not Evaluated'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Not Evaluated'::text)     WHEN ((('Pending'::text = (item_reconciliation_status)::text) OR ('Pending'::text = (payment_reconciliation_status)::text)) OR ('Pending'::text = (refund_reconciliation_status)::text)) THEN ((reconciliation_status)::text = 'Pending'::text)     ELSE ((reconciliation_status)::text = 'Matched'::text) END)` | Yes |
| `chk_reconciliation_payment_amount` | CHECK | `CHECK (((successful_payment_amount IS NULL) OR (successful_payment_amount >= (0)::numeric)))` | Yes |
| `chk_reconciliation_payment_amount_balance` | CHECK | `CHECK (((successful_payment_count IS NULL) OR (successful_payment_amount IS NULL) OR ((successful_payment_count = 0) AND (successful_payment_amount = (0)::numeric)) OR ((successful_payment_count > 0) AND (successful_payment_amount > (0)::numeric))))` | Yes |
| `chk_reconciliation_payment_balance` | CHECK | `CHECK (((payment_count IS NULL) OR (successful_payment_count IS NULL) OR (failed_payment_count IS NULL) OR (pending_payment_count IS NULL) OR (cancelled_payment_count IS NULL) OR (payment_count = (((successful_payment_count + failed_payment_count) + pending_payment_count) + cancelled_payment_count))))` | Yes |
| `chk_reconciliation_payment_classification` | CHECK | `CHECK (((payment_classification)::text = ANY ((ARRAY['Fully Paid'::character varying, 'Partially Paid'::character varying, 'Unpaid'::character varying, 'Overpaid'::character varying, 'No Payment Required'::character varying, 'Refund Outstanding'::character varying, 'Excess Refund'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_payment_counts` | CHECK | `CHECK ((((payment_count IS NULL) OR (payment_count >= 0)) AND ((successful_payment_count IS NULL) OR (successful_payment_count >= 0)) AND ((failed_payment_count IS NULL) OR (failed_payment_count >= 0)) AND ((pending_payment_count IS NULL) OR (pending_payment_count >= 0)) AND ((cancelled_payment_count IS NULL) OR (cancelled_payment_count >= 0))))` | Yes |
| `chk_reconciliation_payment_coverage` | CHECK | `CHECK (((payments_data_complete AND (payment_count IS NOT NULL) AND (successful_payment_count IS NOT NULL) AND (failed_payment_count IS NOT NULL) AND (pending_payment_count IS NOT NULL) AND (cancelled_payment_count IS NOT NULL) AND (successful_payment_amount IS NOT NULL) AND (refund_count IS NOT NULL) AND (successful_refund_count IS NOT NULL) AND (failed_refund_count IS NOT NULL) AND (pending_refund_count IS NOT NULL) AND (cancelled_refund_count IS NOT NULL) AND (successful_refund_amount IS NOT NULL)) OR ((NOT payments_data_complete) AND (payment_count IS NULL) AND (successful_payment_count IS NULL) AND (failed_payment_count IS NULL) AND (pending_payment_count IS NULL) AND (cancelled_payment_count IS NULL) AND (successful_payment_amount IS NULL) AND (refund_count IS NULL) AND (successful_refund_count IS NULL) AND (failed_refund_count IS NULL) AND (pending_refund_count IS NULL) AND (cancelled_refund_count IS NULL) AND (successful_refund_amount IS NULL))))` | Yes |
| `chk_reconciliation_payment_evaluation` | CHECK | `CHECK ( CASE     WHEN (NOT payments_data_complete) THEN (((payment_classification)::text = 'Not Evaluated'::text) AND ((payment_reconciliation_status)::text = 'Not Evaluated'::text) AND ((settlement_status)::text = 'Not Evaluated'::text))     ELSE ((payment_classification)::text <> 'Not Evaluated'::text) END)` | Yes |
| `chk_reconciliation_payment_status` | CHECK | `CHECK (((payment_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_refund_amount` | CHECK | `CHECK (((successful_refund_amount IS NULL) OR (successful_refund_amount >= (0)::numeric)))` | Yes |
| `chk_reconciliation_refund_amount_balance` | CHECK | `CHECK (((successful_refund_count IS NULL) OR (successful_refund_amount IS NULL) OR ((successful_refund_count = 0) AND (successful_refund_amount = (0)::numeric)) OR ((successful_refund_count > 0) AND (successful_refund_amount > (0)::numeric))))` | Yes |
| `chk_reconciliation_refund_balance` | CHECK | `CHECK (((refund_count IS NULL) OR (successful_refund_count IS NULL) OR (failed_refund_count IS NULL) OR (pending_refund_count IS NULL) OR (cancelled_refund_count IS NULL) OR (refund_count = (((successful_refund_count + failed_refund_count) + pending_refund_count) + cancelled_refund_count))))` | Yes |
| `chk_reconciliation_refund_classification` | CHECK | `CHECK (((refund_classification)::text = ANY ((ARRAY['No Refund'::character varying, 'Pending Refund'::character varying, 'Partially Refunded'::character varying, 'Fully Refunded'::character varying, 'Excess Refund'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_refund_counts` | CHECK | `CHECK ((((refund_count IS NULL) OR (refund_count >= 0)) AND ((successful_refund_count IS NULL) OR (successful_refund_count >= 0)) AND ((failed_refund_count IS NULL) OR (failed_refund_count >= 0)) AND ((pending_refund_count IS NULL) OR (pending_refund_count >= 0)) AND ((cancelled_refund_count IS NULL) OR (cancelled_refund_count >= 0))))` | Yes |
| `chk_reconciliation_refund_evaluation` | CHECK | `CHECK ( CASE     WHEN (NOT refund_validation_complete) THEN (((refund_classification)::text = 'Not Evaluated'::text) AND ((refund_reconciliation_status)::text = 'Not Evaluated'::text))     ELSE ((refund_classification)::text <> 'Not Evaluated'::text) END)` | Yes |
| `chk_reconciliation_refund_status` | CHECK | `CHECK (((refund_reconciliation_status)::text = ANY ((ARRAY['Matched'::character varying, 'Pending'::character varying, 'Mismatch'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_refund_validation_coverage` | CHECK | `CHECK (((refund_validation_complete AND payments_data_complete AND (invalid_refund_count IS NOT NULL) AND (excess_refund_amount IS NOT NULL)) OR ((NOT refund_validation_complete) AND (invalid_refund_count IS NULL) AND (excess_refund_amount IS NULL))))` | Yes |
| `chk_reconciliation_settlement_status` | CHECK | `CHECK (((settlement_status)::text = ANY ((ARRAY['Settled'::character varying, 'Within Deadline'::character varying, 'Overdue'::character varying, 'Not Applicable'::character varying, 'Not Evaluated'::character varying])::text[])))` | Yes |
| `chk_reconciliation_severity` | CHECK | `CHECK (((severity)::text = ANY ((ARRAY['None'::character varying, 'Warning'::character varying, 'Error'::character varying, 'Critical'::character varying])::text[])))` | Yes |
| `chk_reconciliation_timestamps` | CHECK | `CHECK (((updated_at >= created_at) AND (reconciled_at >= order_updated_at)))` | Yes |
| `chk_reconciliation_tolerance` | CHECK | `CHECK ((tolerance_amount >= (0)::numeric))` | Yes |
| `chk_reconciliation_version` | CHECK | `CHECK (((reconciliation_version)::text ~ '^[0-9]+\.[0-9]+\.[0-9]+$'::text))` | Yes |
| `reconciliation_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `reconciliation_currency_not_null` | NOT NULL | `NOT NULL currency` | Yes |
| `reconciliation_discrepancy_count_not_null` | NOT NULL | `NOT NULL discrepancy_count` | Yes |
| `reconciliation_discrepancy_details_not_null` | NOT NULL | `NOT NULL discrepancy_details` | Yes |
| `reconciliation_expected_payment_amount_not_null` | NOT NULL | `NOT NULL expected_payment_amount` | Yes |
| `reconciliation_item_reconciliation_status_not_null` | NOT NULL | `NOT NULL item_reconciliation_status` | Yes |
| `reconciliation_items_data_complete_not_null` | NOT NULL | `NOT NULL items_data_complete` | Yes |
| `reconciliation_order_date_not_null` | NOT NULL | `NOT NULL order_date` | Yes |
| `reconciliation_order_discount_amount_not_null` | NOT NULL | `NOT NULL order_discount_amount` | Yes |
| `reconciliation_order_id_not_null` | NOT NULL | `NOT NULL order_id` | Yes |
| `reconciliation_order_status_not_null` | NOT NULL | `NOT NULL order_status` | Yes |
| `reconciliation_order_subtotal_not_null` | NOT NULL | `NOT NULL order_subtotal` | Yes |
| `reconciliation_order_tax_amount_not_null` | NOT NULL | `NOT NULL order_tax_amount` | Yes |
| `reconciliation_order_total_amount_not_null` | NOT NULL | `NOT NULL order_total_amount` | Yes |
| `reconciliation_order_updated_at_not_null` | NOT NULL | `NOT NULL order_updated_at` | Yes |
| `reconciliation_payment_classification_not_null` | NOT NULL | `NOT NULL payment_classification` | Yes |
| `reconciliation_payment_reconciliation_status_not_null` | NOT NULL | `NOT NULL payment_reconciliation_status` | Yes |
| `reconciliation_payments_data_complete_not_null` | NOT NULL | `NOT NULL payments_data_complete` | Yes |
| `reconciliation_reconciled_at_not_null` | NOT NULL | `NOT NULL reconciled_at` | Yes |
| `reconciliation_reconciliation_id_not_null` | NOT NULL | `NOT NULL reconciliation_id` | Yes |
| `reconciliation_reconciliation_status_not_null` | NOT NULL | `NOT NULL reconciliation_status` | Yes |
| `reconciliation_reconciliation_version_not_null` | NOT NULL | `NOT NULL reconciliation_version` | Yes |
| `reconciliation_refund_classification_not_null` | NOT NULL | `NOT NULL refund_classification` | Yes |
| `reconciliation_refund_reconciliation_status_not_null` | NOT NULL | `NOT NULL refund_reconciliation_status` | Yes |
| `reconciliation_refund_validation_complete_not_null` | NOT NULL | `NOT NULL refund_validation_complete` | Yes |
| `reconciliation_run_id_not_null` | NOT NULL | `NOT NULL run_id` | Yes |
| `reconciliation_settlement_status_not_null` | NOT NULL | `NOT NULL settlement_status` | Yes |
| `reconciliation_severity_not_null` | NOT NULL | `NOT NULL severity` | Yes |
| `reconciliation_shipping_charge_not_null` | NOT NULL | `NOT NULL shipping_charge` | Yes |
| `reconciliation_tolerance_amount_not_null` | NOT NULL | `NOT NULL tolerance_amount` | Yes |
| `reconciliation_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |

</details>

### audit.incremental_watermarks

One committed incremental extraction boundary per source.

**Object type:** Base table · **Columns:** 7 · **Constraints:** 13

| # | Column | Type | Nullable | Key | Default / identity / generated expression | Description |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `source_name` | `varchar(100)` | No | PK | — | Logical source entity name. |
| 2 | `watermark_column` | `varchar(100)` | No | — | `'updated_at'::character varying` | Source column used for the incremental time boundary. |
| 3 | `last_watermark` | `timestamp without time zone` | No | — | — | Last committed watermark timestamp. |
| 4 | `last_record_key` | `bigint` | No | — | `0` | Record-key tie-breaker at the committed timestamp. |
| 5 | `last_successful_run_id` | `bigint` | No | FK | — | Last successful pipeline run associated with the watermark. |
| 6 | `created_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for created. |
| 7 | `updated_at` | `timestamp with time zone` | No | — | `CURRENT_TIMESTAMP` | Timestamp for updated. |

<details>
<summary>Database constraints (13)</summary>

| Constraint | Type | Definition | Validated |
| --- | --- | --- | --- |
| `incremental_watermarks_pkey` | PRIMARY KEY | `PRIMARY KEY (source_name)` | Yes |
| `fk_watermark_pipeline_run` | FOREIGN KEY | `FOREIGN KEY (last_successful_run_id) REFERENCES audit.pipeline_runs(run_id) ON DELETE RESTRICT` | Yes |
| `chk_watermark_column` | CHECK | `CHECK (((watermark_column)::text = 'updated_at'::text))` | Yes |
| `chk_watermark_record_key` | CHECK | `CHECK ((last_record_key >= 0))` | Yes |
| `chk_watermark_source` | CHECK | `CHECK (((source_name)::text = ANY ((ARRAY['customers'::character varying, 'products'::character varying, 'orders'::character varying, 'order_items'::character varying, 'payments'::character varying])::text[])))` | Yes |
| `chk_watermark_timestamps` | CHECK | `CHECK ((updated_at >= created_at))` | Yes |
| `incremental_watermarks_created_at_not_null` | NOT NULL | `NOT NULL created_at` | Yes |
| `incremental_watermarks_last_record_key_not_null` | NOT NULL | `NOT NULL last_record_key` | Yes |
| `incremental_watermarks_last_successful_run_id_not_null` | NOT NULL | `NOT NULL last_successful_run_id` | Yes |
| `incremental_watermarks_last_watermark_not_null` | NOT NULL | `NOT NULL last_watermark` | Yes |
| `incremental_watermarks_source_name_not_null` | NOT NULL | `NOT NULL source_name` | Yes |
| `incremental_watermarks_updated_at_not_null` | NOT NULL | `NOT NULL updated_at` | Yes |
| `incremental_watermarks_watermark_column_not_null` | NOT NULL | `NOT NULL watermark_column` | Yes |

</details>


## Maintenance

Refresh this dictionary and the ER model after schema migrations, changes to constraints or changes to generated columns. The SQL definitions in the repository and live PostgreSQL catalog remain the sources of truth.
