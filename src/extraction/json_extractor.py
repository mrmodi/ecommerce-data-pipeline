"""Memory-efficient streaming JSON extraction."""

import ijson

from src.config.settings import JSON_BATCH_SIZE
from src.config.validators import (
    validate_file,
    validate_positive_integer
)
from src.utils.logger import setup_logger
from src.utils.exceptions import ExtractionError


def extract_json_batches(file_path, batch_size=JSON_BATCH_SIZE):
    """Stream a large JSON array file and yield lists of record dictionaries.

    Each record is {"source_row_number": n, "raw_payload": obj}, where n is the
    one-based position in the JSON array and obj is the parsed object, not
    cleaned. The file is streamed with ijson, so only one batch is in memory.
    This is a generator: validation and reading start on the first request.
    The last batch may be smaller than batch_size. Any failure is raised as
    ExtractionError with the original exception chained. Logs hold counts
    only, never record contents.
    """
    logger = setup_logger()
    batch = []
    batch_number = 0
    total_records = 0

    try:
        validate_file("JSON_FILE", file_path)
        validate_positive_integer("JSON_BATCH_SIZE", batch_size)

        logger.info("JSON extraction started: %s (batch size %s)",
                    file_path.name, batch_size)

        with open(file_path, "rb") as file:
            for row_number, item in enumerate(ijson.items(file, "item"), start=1):
                batch.append({"source_row_number": row_number, "raw_payload": item})
                total_records += 1

                if len(batch) == batch_size:
                    batch_number += 1
                    logger.info("Batch %s extracted: %s records", batch_number, len(batch))
                    yield batch
                    batch = []

        if batch:
            batch_number += 1
            logger.info("Final batch %s extracted: %s records", batch_number, len(batch))
            yield batch

        logger.info("JSON extraction completed: %s batches, %s records",
                    batch_number, total_records)

    except Exception as error:
        logger.error("JSON extraction failed after %s batches (%s records): %s",
                     batch_number, total_records, type(error).__name__)
        raise ExtractionError(
            f"JSON extraction failed for {getattr(file_path, 'name', file_path)}: "
            f"{type(error).__name__}"
        ) from error