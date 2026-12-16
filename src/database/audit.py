"""Pipeline run and batch audit management."""
import json
from src.config.settings import PROJECT_NAME
from src.database.transaction import database_transaction


def start_pipeline_run(load_type="Full"):
    """Create a pipeline run and return its generated ID."""
    query = """
        INSERT INTO audit.pipeline_runs (
            pipeline_name,
            load_type
        )
        VALUES (%s, %s)
        RETURNING run_id;
    """
    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (PROJECT_NAME, load_type))
            run_id = cur.fetchone()[0]
    return run_id

def start_batch(
    run_id,
    batch_number,
    source_name,
    source_type,
    source_location,
    batch_size,
    source_start_row=None,
    source_end_row=None,
    page_number=None,
):
    """Create a batch audit record and return its generated batch ID."""
    query = """
        INSERT INTO audit.ingestion_batches (
            run_id,
            batch_number,
            source_name,
            source_type,
            source_location,
            batch_size,
            source_start_row,
            source_end_row,
            page_number,
            status,
            started_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Running', CURRENT_TIMESTAMP)
        RETURNING batch_id;
    """
    params = (
        run_id,
        batch_number,
        source_name,
        source_type,
        source_location,
        batch_size,
        source_start_row,
        source_end_row,
        page_number,
    )
    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            batch_id = cur.fetchone()[0]
    return batch_id


def finish_batch(
    batch_id,
    status,
    records_extracted=0,
    records_staged=0,
    records_processed=0,
    records_accepted=0,
    records_rejected=0,
    records_inserted=0,
    records_updated=0,
    records_unchanged=0,
    error_message=None
):
    """Finalize a batch and update its processing statistics."""

    if status not in ("Success", "Partial", "Failed"):
        raise ValueError("Invalid final batch status.")

    query = """
        UPDATE audit.ingestion_batches
        SET
            status = %s,
            records_extracted = %s,
            records_staged = %s,
            records_processed = %s,
            records_accepted = %s,
            records_rejected = %s,
            records_inserted = %s,
            records_updated = %s,
            records_unchanged = %s,
            error_message = %s,
            completed_at = CURRENT_TIMESTAMP,
            duration_seconds = EXTRACT(
                EPOCH FROM (CURRENT_TIMESTAMP - started_at)
            ),
            updated_at = CURRENT_TIMESTAMP
        WHERE batch_id = %s
          AND status = 'Running';
    """

    params = (
        status,
        records_extracted,
        records_staged,
        records_processed,
        records_accepted,
        records_rejected,
        records_inserted,
        records_updated,
        records_unchanged,
        error_message,
        batch_id
    )

    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)

            if cur.rowcount != 1:
                raise ValueError(
                    "Batch does not exist or is not running."
                )


def finish_pipeline_run(
    run_id,
    status,
    records_extracted=0,
    records_staged=0,
    records_processed=0,
    records_accepted=0,
    records_rejected=0,
    records_inserted=0,
    records_updated=0,
    records_unchanged=0,
    total_batches=0,
    successful_batches=0,
    failed_batches=0,
    error_message=None
):
    """Finalize a pipeline run and update its statistics."""

    if status not in ("Success", "Partial", "Failed"):
        raise ValueError("Invalid final pipeline status.")

    query = """
        UPDATE audit.pipeline_runs
        SET
            status = %s,
            records_extracted = %s,
            records_staged = %s,
            records_processed = %s,
            records_accepted = %s,
            records_rejected = %s,
            records_inserted = %s,
            records_updated = %s,
            records_unchanged = %s,
            total_batches = %s,
            successful_batches = %s,
            failed_batches = %s,
            error_message = %s,
            completed_at = CURRENT_TIMESTAMP,
            duration_seconds = EXTRACT(
                EPOCH FROM (CURRENT_TIMESTAMP - started_at)
            ),
            updated_at = CURRENT_TIMESTAMP
        WHERE run_id = %s
          AND status = 'Running';
    """

    params = (
        status,
        records_extracted,
        records_staged,
        records_processed,
        records_accepted,
        records_rejected,
        records_inserted,
        records_updated,
        records_unchanged,
        total_batches,
        successful_batches,
        failed_batches,
        error_message,
        run_id
    )

    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)

            if cur.rowcount != 1:
                raise ValueError(
                    "Pipeline run does not exist or is not running."
                )


def update_batch_staging_progress(
    conn,
    batch_id,
    records_extracted,
    records_staged,
    checkpoint,
):
    """Record staging progress using the caller's transaction."""

    if records_extracted < 0 or records_staged < 0:
        raise ValueError("Record counts cannot be negative.")

    if records_extracted != records_staged:
        raise ValueError(
            "Extracted and staged record counts must match."
        )

    query = """
        UPDATE audit.ingestion_batches
        SET
            records_extracted = %s,
            records_staged = %s,
            checkpoint = %s::jsonb,
            updated_at = CURRENT_TIMESTAMP
        WHERE batch_id = %s
          AND status = 'Running'
          AND records_staged = 0
          AND checkpoint IS NULL;
    """

    values = (
        records_extracted,
        records_staged,
        json.dumps(checkpoint, allow_nan=False),
        batch_id,
    )

    with conn.cursor() as cur:
        cur.execute(query, values)

        if cur.rowcount != 1:
            raise ValueError(
                "Batch does not exist, is not running, "
                "or staging progress has already been recorded."
            )


def update_pipeline_ingestion_progress(run_id):
    """Aggregate batch ingestion counters into the pipeline run."""

    query = """
        UPDATE audit.pipeline_runs AS p
        SET
            records_extracted = b.records_extracted,
            records_staged = b.records_staged,
            total_batches = b.total_batches,
            successful_batches = b.successful_batches,
            failed_batches = b.failed_batches,
            updated_at = CURRENT_TIMESTAMP
        FROM (
            SELECT
                COALESCE(SUM(records_extracted), 0)
                    AS records_extracted,
                COALESCE(SUM(records_staged), 0)
                    AS records_staged,
                COUNT(*) AS total_batches,
                COUNT(*) FILTER (WHERE status = 'Success')
                    AS successful_batches,
                COUNT(*) FILTER (WHERE status = 'Failed')
                    AS failed_batches
            FROM audit.ingestion_batches
            WHERE run_id = %s
        ) AS b
        WHERE p.run_id = %s
          AND p.status = 'Running'
        RETURNING
            p.records_extracted,
            p.records_staged,
            p.total_batches,
            p.successful_batches,
            p.failed_batches;
    """

    with database_transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (run_id, run_id))

            result = cur.fetchone()

            if result is None:
                raise ValueError(
                    "Pipeline run does not exist or is not running."
                )

    return {
        "records_extracted": result[0],
        "records_staged": result[1],
        "total_batches": result[2],
        "successful_batches": result[3],
        "failed_batches": result[4],
    }
