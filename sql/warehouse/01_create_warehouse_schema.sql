--
-- PostgreSQL database dump
--

\restrict 0RdJkaKIFH82ZOAHybzuzsa5aU7m32nJCRR3Gl5fKdHKWsTpYSawfNTOvlOtlFg

-- Dumped from database version 18.7
-- Dumped by pg_dump version 18.7

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: warehouse; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA warehouse;


--
-- Name: SCHEMA warehouse; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA warehouse IS 'Store fact and dimension tables for ecommerce analytics';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: dim_customer; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_customer (
    customer_key bigint NOT NULL,
    customer_id bigint NOT NULL,
    first_name text NOT NULL,
    last_name text,
    gender text,
    city text,
    state text,
    country text,
    registration_date date NOT NULL,
    customer_status character varying(10) NOT NULL,
    source_updated_at timestamp without time zone NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_dim_customer_id_positive CHECK ((customer_id > 0)),
    CONSTRAINT chk_dim_customer_status CHECK (((customer_status)::text = ANY ((ARRAY['Active'::character varying, 'Inactive'::character varying, 'Suspended'::character varying])::text[])))
);


--
-- Name: TABLE dim_customer; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_customer IS 'Current-state customer dimension (one row per customer, sourced from ecommerce_db.core.customers; no cross-database FK) referenced by fact_orders, fact_order_items, and fact_payments.';


--
-- Name: dim_customer_customer_key_seq; Type: SEQUENCE; Schema: warehouse; Owner: -
--

ALTER TABLE warehouse.dim_customer ALTER COLUMN customer_key ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME warehouse.dim_customer_customer_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: dim_date; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_date (
    date_key integer NOT NULL,
    full_date date NOT NULL,
    year smallint NOT NULL,
    quarter smallint NOT NULL,
    month smallint NOT NULL,
    month_name character varying(9) NOT NULL,
    day smallint NOT NULL,
    day_of_week smallint NOT NULL,
    day_name character varying(9) NOT NULL,
    is_weekend boolean NOT NULL,
    CONSTRAINT chk_dim_date_day CHECK (((day >= 1) AND (day <= 31))),
    CONSTRAINT chk_dim_date_day_of_week CHECK (((day_of_week >= 1) AND (day_of_week <= 7))),
    CONSTRAINT chk_dim_date_key_format CHECK ((date_key = (to_char((full_date)::timestamp with time zone, 'YYYYMMDD'::text))::integer)),
    CONSTRAINT chk_dim_date_month CHECK (((month >= 1) AND (month <= 12))),
    CONSTRAINT chk_dim_date_quarter CHECK (((quarter >= 1) AND (quarter <= 4))),
    CONSTRAINT chk_dim_date_weekend CHECK ((((day_of_week = ANY (ARRAY[6, 7])) AND (is_weekend = true)) OR (((day_of_week >= 1) AND (day_of_week <= 5)) AND (is_weekend = false))))
);


--
-- Name: TABLE dim_date; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_date IS 'Calendar date dimension (one row per date, ISO weekday 1=Monday..7=Sunday) referenced by fact_orders, fact_order_items, and fact_payments.';


--
-- Name: dim_order_status; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_order_status (
    order_status_key bigint NOT NULL,
    order_status character varying(10) NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_dim_order_status_valid CHECK (((order_status)::text = ANY ((ARRAY['Pending'::character varying, 'Confirmed'::character varying, 'Processing'::character varying, 'Shipped'::character varying, 'Delivered'::character varying, 'Cancelled'::character varying, 'Returned'::character varying])::text[])))
);


--
-- Name: TABLE dim_order_status; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_order_status IS 'Order status dimension (one row per distinct order status, sourced from ecommerce_db.core.orders.order_status) referenced by fact_orders and fact_order_items.';


--
-- Name: dim_order_status_order_status_key_seq; Type: SEQUENCE; Schema: warehouse; Owner: -
--

ALTER TABLE warehouse.dim_order_status ALTER COLUMN order_status_key ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME warehouse.dim_order_status_order_status_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: dim_payment_details; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_payment_details (
    payment_details_key bigint NOT NULL,
    payment_method character varying(20) NOT NULL,
    payment_gateway character varying(20) NOT NULL,
    payment_status character varying(10) NOT NULL,
    transaction_type character varying(10) NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_dim_payment_details_gateway CHECK (((payment_gateway)::text = ANY ((ARRAY['Razorpay'::character varying, 'PayU'::character varying, 'Cashfree'::character varying, 'Stripe'::character varying, 'Internal'::character varying])::text[]))),
    CONSTRAINT chk_dim_payment_details_method CHECK (((payment_method)::text = ANY ((ARRAY['UPI'::character varying, 'Credit Card'::character varying, 'Debit Card'::character varying, 'Net Banking'::character varying, 'Wallet'::character varying, 'COD'::character varying])::text[]))),
    CONSTRAINT chk_dim_payment_details_status CHECK (((payment_status)::text = ANY ((ARRAY['Success'::character varying, 'Failed'::character varying, 'Pending'::character varying, 'Cancelled'::character varying])::text[]))),
    CONSTRAINT chk_dim_payment_details_type CHECK (((transaction_type)::text = ANY ((ARRAY['Payment'::character varying, 'Refund'::character varying])::text[])))
);


--
-- Name: TABLE dim_payment_details; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_payment_details IS 'Junk dimension storing distinct combinations of payment method, gateway, status, and transaction type (sourced from ecommerce_db.core.payments) referenced by fact_payments.';


--
-- Name: dim_payment_details_payment_details_key_seq; Type: SEQUENCE; Schema: warehouse; Owner: -
--

ALTER TABLE warehouse.dim_payment_details ALTER COLUMN payment_details_key ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME warehouse.dim_payment_details_payment_details_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: dim_product; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_product (
    product_key bigint NOT NULL,
    product_id bigint NOT NULL,
    sku text NOT NULL,
    product_name text NOT NULL,
    category text NOT NULL,
    subcategory text,
    brand text,
    is_active boolean NOT NULL,
    source_updated_at timestamp without time zone NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_dim_product_id_positive CHECK ((product_id > 0))
);


--
-- Name: TABLE dim_product; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_product IS 'Current-state product dimension (one row per product, sourced from ecommerce_db.core.products; no cross-database FK) referenced by fact_order_items.';


--
-- Name: dim_product_product_key_seq; Type: SEQUENCE; Schema: warehouse; Owner: -
--

ALTER TABLE warehouse.dim_product ALTER COLUMN product_key ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME warehouse.dim_product_product_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: dim_shipping_location; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.dim_shipping_location (
    shipping_location_key bigint NOT NULL,
    shipping_city text NOT NULL,
    shipping_state text NOT NULL,
    shipping_pincode text NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: TABLE dim_shipping_location; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.dim_shipping_location IS 'Shipping location dimension (one row per distinct city, state, and pincode combination, sourced from ecommerce_db.core.orders) referenced by fact_orders.';


--
-- Name: dim_shipping_location_shipping_location_key_seq; Type: SEQUENCE; Schema: warehouse; Owner: -
--

ALTER TABLE warehouse.dim_shipping_location ALTER COLUMN shipping_location_key ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME warehouse.dim_shipping_location_shipping_location_key_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: fact_order_items; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.fact_order_items (
    item_id bigint NOT NULL,
    order_id bigint NOT NULL,
    customer_key bigint NOT NULL,
    product_key bigint NOT NULL,
    date_key integer NOT NULL,
    order_status_key bigint NOT NULL,
    order_item_count smallint DEFAULT 1 NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric NOT NULL,
    subtotal numeric NOT NULL,
    discount_amount numeric NOT NULL,
    tax_rate numeric NOT NULL,
    tax_amount numeric NOT NULL,
    total_amount numeric NOT NULL,
    net_merchandise_amount numeric GENERATED ALWAYS AS ((subtotal - discount_amount)) STORED NOT NULL,
    order_date timestamp without time zone NOT NULL,
    source_created_at timestamp without time zone NOT NULL,
    source_updated_at timestamp without time zone NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_fact_order_items_amounts CHECK (((subtotal >= (0)::numeric) AND (discount_amount >= (0)::numeric) AND (tax_amount >= (0)::numeric) AND (total_amount >= (0)::numeric))),
    CONSTRAINT chk_fact_order_items_count CHECK ((order_item_count = 1)),
    CONSTRAINT chk_fact_order_items_date_key CHECK ((date_key = (to_char(order_date, 'YYYYMMDD'::text))::integer)),
    CONSTRAINT chk_fact_order_items_discount CHECK ((discount_amount <= subtotal)),
    CONSTRAINT chk_fact_order_items_ids_positive CHECK (((item_id > 0) AND (order_id > 0))),
    CONSTRAINT chk_fact_order_items_quantity CHECK ((quantity > 0)),
    CONSTRAINT chk_fact_order_items_subtotal_formula CHECK ((subtotal = ((quantity)::numeric * unit_price))),
    CONSTRAINT chk_fact_order_items_tax_formula CHECK ((tax_amount = round((((subtotal - discount_amount) * tax_rate) / 100.0), 2))),
    CONSTRAINT chk_fact_order_items_tax_rate CHECK (((tax_rate >= (0)::numeric) AND (tax_rate <= (100)::numeric))),
    CONSTRAINT chk_fact_order_items_total_formula CHECK ((total_amount = ((subtotal - discount_amount) + tax_amount))),
    CONSTRAINT chk_fact_order_items_unit_price CHECK ((unit_price > (0)::numeric)),
    CONSTRAINT chk_fact_order_items_updated_after_created CHECK ((source_updated_at >= source_created_at))
);


--
-- Name: TABLE fact_order_items; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.fact_order_items IS 'Order-line fact table (grain: one row per order item, sourced from ecommerce_db.core.order_items joined with core.orders) with stored net_merchandise_amount and foreign keys to dim_customer, dim_product, dim_date, and dim_order_status.';


--
-- Name: fact_orders; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.fact_orders (
    order_id bigint NOT NULL,
    customer_key bigint NOT NULL,
    date_key integer NOT NULL,
    order_status_key bigint NOT NULL,
    shipping_location_key bigint NOT NULL,
    order_date timestamp without time zone NOT NULL,
    shipped_at timestamp without time zone,
    delivered_at timestamp without time zone,
    order_count smallint DEFAULT 1 NOT NULL,
    subtotal numeric NOT NULL,
    discount_amount numeric NOT NULL,
    tax_amount numeric NOT NULL,
    shipping_charge numeric NOT NULL,
    total_amount numeric NOT NULL,
    order_to_ship_hours numeric(18,4) GENERATED ALWAYS AS (
CASE
    WHEN (shipped_at IS NOT NULL) THEN round((EXTRACT(epoch FROM (shipped_at - order_date)) / 3600.0), 4)
    ELSE NULL::numeric
END) STORED,
    ship_to_delivery_hours numeric(18,4) GENERATED ALWAYS AS (
CASE
    WHEN ((shipped_at IS NOT NULL) AND (delivered_at IS NOT NULL)) THEN round((EXTRACT(epoch FROM (delivered_at - shipped_at)) / 3600.0), 4)
    ELSE NULL::numeric
END) STORED,
    order_to_delivery_hours numeric(18,4) GENERATED ALWAYS AS (
CASE
    WHEN (delivered_at IS NOT NULL) THEN round((EXTRACT(epoch FROM (delivered_at - order_date)) / 3600.0), 4)
    ELSE NULL::numeric
END) STORED,
    source_updated_at timestamp without time zone NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_fact_orders_amounts CHECK (((subtotal >= (0)::numeric) AND (discount_amount >= (0)::numeric) AND (tax_amount >= (0)::numeric) AND (shipping_charge >= (0)::numeric) AND (total_amount >= (0)::numeric))),
    CONSTRAINT chk_fact_orders_count CHECK ((order_count = 1)),
    CONSTRAINT chk_fact_orders_date_key CHECK ((date_key = (to_char(order_date, 'YYYYMMDD'::text))::integer)),
    CONSTRAINT chk_fact_orders_delivered_after_shipped CHECK (((delivered_at IS NULL) OR ((shipped_at IS NOT NULL) AND (delivered_at >= shipped_at)))),
    CONSTRAINT chk_fact_orders_discount CHECK ((discount_amount <= subtotal)),
    CONSTRAINT chk_fact_orders_id_positive CHECK ((order_id > 0)),
    CONSTRAINT chk_fact_orders_shipped_after_order CHECK (((shipped_at IS NULL) OR (shipped_at >= order_date))),
    CONSTRAINT chk_fact_orders_total_formula CHECK ((total_amount = (((subtotal - discount_amount) + tax_amount) + shipping_charge))),
    CONSTRAINT chk_fact_orders_updated_after_order CHECK ((source_updated_at >= order_date))
);


--
-- Name: TABLE fact_orders; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.fact_orders IS 'Order-level fact table (grain: one row per order, sourced from ecommerce_db.core.orders) with stored duration measures and foreign keys to dim_customer, dim_date, dim_order_status, and dim_shipping_location.';


--
-- Name: fact_payments; Type: TABLE; Schema: warehouse; Owner: -
--

CREATE TABLE warehouse.fact_payments (
    payment_id bigint NOT NULL,
    order_id bigint NOT NULL,
    transaction_id text NOT NULL,
    original_payment_id bigint,
    customer_key bigint NOT NULL,
    date_key integer NOT NULL,
    payment_details_key bigint NOT NULL,
    transaction_count smallint DEFAULT 1 NOT NULL,
    payment_count smallint NOT NULL,
    refund_count smallint NOT NULL,
    successful_payment_count smallint NOT NULL,
    failed_payment_count smallint NOT NULL,
    successful_refund_count smallint NOT NULL,
    payment_amount numeric NOT NULL,
    successful_payment_amount numeric GENERATED ALWAYS AS ((payment_amount * (successful_payment_count)::numeric)) STORED NOT NULL,
    failed_payment_amount numeric GENERATED ALWAYS AS ((payment_amount * (failed_payment_count)::numeric)) STORED NOT NULL,
    successful_refund_amount numeric GENERATED ALWAYS AS ((payment_amount * (successful_refund_count)::numeric)) STORED NOT NULL,
    net_collected_amount numeric GENERATED ALWAYS AS ((payment_amount * ((successful_payment_count - successful_refund_count))::numeric)) STORED NOT NULL,
    payment_date timestamp without time zone NOT NULL,
    source_created_at timestamp without time zone NOT NULL,
    source_updated_at timestamp without time zone NOT NULL,
    warehouse_loaded_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_fact_payments_amount_positive CHECK ((payment_amount > (0)::numeric)),
    CONSTRAINT chk_fact_payments_date_key CHECK ((date_key = (to_char(payment_date, 'YYYYMMDD'::text))::integer)),
    CONSTRAINT chk_fact_payments_ids_positive CHECK (((payment_id > 0) AND (order_id > 0))),
    CONSTRAINT chk_fact_payments_original_payment_id CHECK (((original_payment_id IS NULL) OR ((original_payment_id > 0) AND (original_payment_id <> payment_id)))),
    CONSTRAINT chk_fact_payments_original_payment_type CHECK ((((refund_count = 1) AND (original_payment_id IS NOT NULL)) OR ((payment_count = 1) AND (original_payment_id IS NULL)))),
    CONSTRAINT chk_fact_payments_outcome_counts CHECK (((successful_payment_count = ANY (ARRAY[0, 1])) AND (failed_payment_count = ANY (ARRAY[0, 1])) AND (successful_refund_count = ANY (ARRAY[0, 1])) AND ((successful_payment_count + failed_payment_count) <= payment_count) AND (successful_refund_count <= refund_count))),
    CONSTRAINT chk_fact_payments_transaction_count CHECK ((transaction_count = 1)),
    CONSTRAINT chk_fact_payments_type_counts CHECK (((payment_count = ANY (ARRAY[0, 1])) AND (refund_count = ANY (ARRAY[0, 1])) AND ((payment_count + refund_count) = 1))),
    CONSTRAINT chk_fact_payments_updated_after_created CHECK ((source_updated_at >= source_created_at))
);


--
-- Name: TABLE fact_payments; Type: COMMENT; Schema: warehouse; Owner: -
--

COMMENT ON TABLE warehouse.fact_payments IS 'Payment and refund transaction fact table (grain: one row per payment/refund transaction, sourced from ecommerce_db.core.payments) with indicator counts, stored financial measures, and foreign keys to dim_customer, dim_date, and dim_payment_details.';


--
-- Name: dim_customer pk_dim_customer; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_customer
    ADD CONSTRAINT pk_dim_customer PRIMARY KEY (customer_key);


--
-- Name: dim_date pk_dim_date; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_date
    ADD CONSTRAINT pk_dim_date PRIMARY KEY (date_key);


--
-- Name: dim_order_status pk_dim_order_status; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_order_status
    ADD CONSTRAINT pk_dim_order_status PRIMARY KEY (order_status_key);


--
-- Name: dim_payment_details pk_dim_payment_details; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_payment_details
    ADD CONSTRAINT pk_dim_payment_details PRIMARY KEY (payment_details_key);


--
-- Name: dim_product pk_dim_product; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_product
    ADD CONSTRAINT pk_dim_product PRIMARY KEY (product_key);


--
-- Name: dim_shipping_location pk_dim_shipping_location; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_shipping_location
    ADD CONSTRAINT pk_dim_shipping_location PRIMARY KEY (shipping_location_key);


--
-- Name: fact_order_items pk_fact_order_items; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_order_items
    ADD CONSTRAINT pk_fact_order_items PRIMARY KEY (item_id);


--
-- Name: fact_orders pk_fact_orders; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_orders
    ADD CONSTRAINT pk_fact_orders PRIMARY KEY (order_id);


--
-- Name: fact_payments pk_fact_payments; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_payments
    ADD CONSTRAINT pk_fact_payments PRIMARY KEY (payment_id);


--
-- Name: dim_customer uq_dim_customer_customer_id; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_customer
    ADD CONSTRAINT uq_dim_customer_customer_id UNIQUE (customer_id);


--
-- Name: dim_date uq_dim_date_full_date; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_date
    ADD CONSTRAINT uq_dim_date_full_date UNIQUE (full_date);


--
-- Name: dim_order_status uq_dim_order_status_status; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_order_status
    ADD CONSTRAINT uq_dim_order_status_status UNIQUE (order_status);


--
-- Name: dim_payment_details uq_dim_payment_details; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_payment_details
    ADD CONSTRAINT uq_dim_payment_details UNIQUE (payment_method, payment_gateway, payment_status, transaction_type);


--
-- Name: dim_product uq_dim_product_product_id; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_product
    ADD CONSTRAINT uq_dim_product_product_id UNIQUE (product_id);


--
-- Name: dim_product uq_dim_product_sku; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_product
    ADD CONSTRAINT uq_dim_product_sku UNIQUE (sku);


--
-- Name: dim_shipping_location uq_dim_shipping_location; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.dim_shipping_location
    ADD CONSTRAINT uq_dim_shipping_location UNIQUE (shipping_city, shipping_state, shipping_pincode);


--
-- Name: fact_payments uq_fact_payments_transaction_id; Type: CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_payments
    ADD CONSTRAINT uq_fact_payments_transaction_id UNIQUE (transaction_id);


--
-- Name: fact_order_items fk_fact_order_items_customer; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_order_items
    ADD CONSTRAINT fk_fact_order_items_customer FOREIGN KEY (customer_key) REFERENCES warehouse.dim_customer(customer_key) ON DELETE RESTRICT;


--
-- Name: fact_order_items fk_fact_order_items_date; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_order_items
    ADD CONSTRAINT fk_fact_order_items_date FOREIGN KEY (date_key) REFERENCES warehouse.dim_date(date_key) ON DELETE RESTRICT;


--
-- Name: fact_order_items fk_fact_order_items_product; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_order_items
    ADD CONSTRAINT fk_fact_order_items_product FOREIGN KEY (product_key) REFERENCES warehouse.dim_product(product_key) ON DELETE RESTRICT;


--
-- Name: fact_order_items fk_fact_order_items_status; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_order_items
    ADD CONSTRAINT fk_fact_order_items_status FOREIGN KEY (order_status_key) REFERENCES warehouse.dim_order_status(order_status_key) ON DELETE RESTRICT;


--
-- Name: fact_orders fk_fact_orders_customer; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_orders
    ADD CONSTRAINT fk_fact_orders_customer FOREIGN KEY (customer_key) REFERENCES warehouse.dim_customer(customer_key) ON DELETE RESTRICT;


--
-- Name: fact_orders fk_fact_orders_date; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_orders
    ADD CONSTRAINT fk_fact_orders_date FOREIGN KEY (date_key) REFERENCES warehouse.dim_date(date_key) ON DELETE RESTRICT;


--
-- Name: fact_orders fk_fact_orders_shipping_location; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_orders
    ADD CONSTRAINT fk_fact_orders_shipping_location FOREIGN KEY (shipping_location_key) REFERENCES warehouse.dim_shipping_location(shipping_location_key) ON DELETE RESTRICT;


--
-- Name: fact_orders fk_fact_orders_status; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_orders
    ADD CONSTRAINT fk_fact_orders_status FOREIGN KEY (order_status_key) REFERENCES warehouse.dim_order_status(order_status_key) ON DELETE RESTRICT;


--
-- Name: fact_payments fk_fact_payments_customer; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_payments
    ADD CONSTRAINT fk_fact_payments_customer FOREIGN KEY (customer_key) REFERENCES warehouse.dim_customer(customer_key) ON DELETE RESTRICT;


--
-- Name: fact_payments fk_fact_payments_date; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_payments
    ADD CONSTRAINT fk_fact_payments_date FOREIGN KEY (date_key) REFERENCES warehouse.dim_date(date_key) ON DELETE RESTRICT;


--
-- Name: fact_payments fk_fact_payments_details; Type: FK CONSTRAINT; Schema: warehouse; Owner: -
--

ALTER TABLE ONLY warehouse.fact_payments
    ADD CONSTRAINT fk_fact_payments_details FOREIGN KEY (payment_details_key) REFERENCES warehouse.dim_payment_details(payment_details_key) ON DELETE RESTRICT;


--
-- PostgreSQL database dump complete
--

\unrestrict 0RdJkaKIFH82ZOAHybzuzsa5aU7m32nJCRR3Gl5fKdHKWsTpYSawfNTOvlOtlFg

