-- Convert the current-state customer dimension to SCD Type 2.
-- Run after creating the original warehouse schema.
-- This migration requires an empty customer dimension.

BEGIN;

LOCK TABLE warehouse.dim_customer
IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM warehouse.dim_customer
    ) THEN
        RAISE EXCEPTION
            'This migration requires an empty customer dimension.';
    END IF;
END;
$$;

CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE warehouse.dim_customer
    DROP CONSTRAINT uq_dim_customer_customer_id;

ALTER TABLE warehouse.dim_customer
    ADD COLUMN effective_from TIMESTAMP NOT NULL,
    ADD COLUMN effective_to TIMESTAMP DEFAULT NULL,
    ADD COLUMN is_current BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE warehouse.dim_customer
    ADD CONSTRAINT uq_dim_customer_version
        UNIQUE (customer_id, effective_from),

    ADD CONSTRAINT chk_dim_customer_effective_period
        CHECK (
            effective_to IS NULL
            OR effective_to > effective_from
        ),

    ADD CONSTRAINT chk_dim_customer_current_version
        CHECK (
            (is_current = TRUE AND effective_to IS NULL)
            OR
            (is_current = FALSE AND effective_to IS NOT NULL)
        );

CREATE UNIQUE INDEX uq_dim_customer_current
    ON warehouse.dim_customer (customer_id)
    WHERE is_current = TRUE;

ALTER TABLE warehouse.dim_customer
    ADD CONSTRAINT excl_dim_customer_overlapping_versions
        EXCLUDE USING GIST (
            customer_id WITH =,
            tsrange(effective_from, effective_to, '[)') WITH &&
        );

COMMENT ON TABLE warehouse.dim_customer IS
    'SCD Type 2 customer dimension. One row per customer version, with non-overlapping validity periods and at most one current version per customer.';

COMMIT;