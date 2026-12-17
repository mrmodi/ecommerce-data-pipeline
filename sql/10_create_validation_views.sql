
CREATE OR REPLACE VIEW staging.eligible_records AS

SELECT c.*

FROM staging.cleaned_records c

WHERE c.cleaning_status = 'Candidate'

AND NOT EXISTS (
    SELECT 1
    FROM staging.validation_issues v
    WHERE v.run_id = c.run_id
        AND v.source_name = c.source_name
        AND v.staging_id = c.staging_id
        AND v.severity IN ('Error', 'Critical')
);
