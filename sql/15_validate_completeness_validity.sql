BEGIN;

CREATE TEMP TABLE tmp_quality_verification (
    source_name TEXT PRIMARY KEY,
    total_records BIGINT NOT NULL,
    completeness_evaluated BIGINT NOT NULL,
    completeness_failed BIGINT NOT NULL,
    validity_evaluated BIGINT NOT NULL,
    validity_failed BIGINT NOT NULL
) ON COMMIT DROP;


DO $$
DECLARE
    dataset TEXT;
    required_columns TEXT[];
    required_column_count BIGINT;
BEGIN

    FOREACH dataset IN ARRAY ARRAY[
        'customers',
        'products',
        'orders',
        'order_items',
        'payments'
    ]

    LOOP

        SELECT ARRAY_AGG(
            a.attname::TEXT
            ORDER BY a.attnum
        )
        INTO required_columns

        FROM pg_attribute a

        WHERE a.attrelid =
            format('core.%I', dataset)::regclass

            AND a.attnum > 0
            AND NOT a.attisdropped
            AND a.attnotnull;

        required_column_count :=
            cardinality(required_columns);


        EXECUTE format(
            $query$

            WITH evaluated_records AS (
                SELECT
                    cleaned_payload,

                    (
                        SELECT COUNT(*)
                        FROM unnest($1) AS f(field_name)

                        WHERE NULLIF(
                            BTRIM(
                                cleaned_payload ->> f.field_name
                            ),
                            ''
                        ) IS NULL

                    ) AS missing_fields,

                    jsonb_populate_record_valid(
                        NULL::core.%I,
                        cleaned_payload
                    ) AS valid_types

                FROM staging.eligible_records

                WHERE run_id = 5
                    AND source_name = $2
            )

            INSERT INTO tmp_quality_verification (
                source_name,
                total_records,
                completeness_evaluated,
                completeness_failed,
                validity_evaluated,
                validity_failed
            )

            SELECT
                $2,
                COUNT(*),
                COUNT(*) * $3,
                COALESCE(SUM(missing_fields), 0),
                COUNT(*),

                COUNT(*) FILTER (
                    WHERE valid_types IS NOT TRUE
                )

            FROM evaluated_records

            $query$,

            dataset

        )

        USING
            required_columns,
            dataset,
            required_column_count;


        RAISE NOTICE
            'Verification completed: %',
            dataset;

    END LOOP;

END $$;


SELECT
    source_name,
    total_records,

    completeness_evaluated,

    completeness_evaluated
        - completeness_failed
        AS completeness_passed,

    completeness_failed,

    ROUND(
        (
            completeness_evaluated
            - completeness_failed
        ) * 100.0
        / NULLIF(completeness_evaluated, 0),
        2
    ) AS completeness_score,

    validity_evaluated,

    validity_evaluated
        - validity_failed
        AS validity_passed,

    validity_failed,

    ROUND(
        (
            validity_evaluated
            - validity_failed
        ) * 100.0
        / NULLIF(validity_evaluated, 0),
        2
    ) AS type_validity_score

FROM tmp_quality_verification

ORDER BY source_name;

COMMIT;