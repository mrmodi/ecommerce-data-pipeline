-- Populate the calendar dimension for 2020–2026.
-- Grain: one row per calendar date.
-- Expected records: 2,557.

BEGIN;

WITH date_series AS (
    SELECT gs::DATE AS full_date
    FROM generate_series(
        DATE '2020-01-01',
        DATE '2026-12-31',
        INTERVAL '1 day'
    ) AS gs
)
INSERT INTO warehouse.dim_date (
    date_key,
    full_date,
    year,
    quarter,
    month,
    month_name,
    day,
    day_of_week,
    day_name,
    is_weekend
)
SELECT
    TO_CHAR(full_date, 'YYYYMMDD')::INTEGER,
    full_date,
    EXTRACT(YEAR FROM full_date)::SMALLINT,
    EXTRACT(QUARTER FROM full_date)::SMALLINT,
    EXTRACT(MONTH FROM full_date)::SMALLINT,
    TO_CHAR(full_date, 'FMMonth'),
    EXTRACT(DAY FROM full_date)::SMALLINT,
    EXTRACT(ISODOW FROM full_date)::SMALLINT,
    TO_CHAR(full_date, 'FMDay'),
    EXTRACT(ISODOW FROM full_date) IN (6, 7)
FROM date_series
ORDER BY full_date
ON CONFLICT (date_key) DO NOTHING;

COMMIT;