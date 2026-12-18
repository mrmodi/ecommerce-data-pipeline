-- Create the dedicated e-commerce analytics database.
-- Execute while connected to the postgres database.

CREATE DATABASE ecommerce_analytics_db
    WITH OWNER = postgres
    ENCODING = 'UTF8';