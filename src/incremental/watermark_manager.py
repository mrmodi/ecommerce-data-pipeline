def get_watermark(cursor, source_name):

    cursor.execute(
        """
        SELECT
            last_watermark,
            last_record_key,
            last_successful_run_id

        FROM audit.incremental_watermarks

        WHERE source_name = %s
        """,
        (source_name,),
    )

    result = cursor.fetchone()

    if result is None:

        raise RuntimeError(
            f"Watermark not initialized: {source_name}"
        )

    return dict(result)


def is_incremental_record(
    updated_at,
    record_key,
    watermark,
):

    record_position = (
        updated_at,
        record_key,
    )

    watermark_position = (
        watermark["last_watermark"],
        watermark["last_record_key"],
    )

    return record_position > watermark_position


def advance_watermark(
    cursor,
    source_name,
    updated_at,
    record_key,
    run_id,
):

    cursor.execute(
        """
        UPDATE audit.incremental_watermarks

        SET
            last_watermark = %s,
            last_record_key = %s,
            last_successful_run_id = %s,
            updated_at = CURRENT_TIMESTAMP

        WHERE source_name = %s

            AND (
                last_watermark,
                last_record_key
            ) < (%s, %s)
        """,
        (
            updated_at,
            record_key,
            run_id,
            source_name,
            updated_at,
            record_key,
        ),
    )

    return cursor.rowcount