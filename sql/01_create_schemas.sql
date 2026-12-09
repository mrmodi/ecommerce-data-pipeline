CREATE DATABASE ecommerce_db
    OWNER postgres
    ENCODING 'UTF8';


CREATE SCHEMA IF NOT EXISTS staging AUTHORIZATION postgres;
COMMENT ON SCHEMA staging IS 'Raw data ingestion and validation';

CREATE SCHEMA IF NOT EXISTS core AUTHORIZATION postgres;
COMMENT ON SCHEMA core IS 'Cleaned and validated business data';

CREATE SCHEMA IF NOT EXISTS audit AUTHORIZATION postgres;
COMMENT ON SCHEMA audit IS 'Quality monitoring and reconciliation';