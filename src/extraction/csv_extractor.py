"""Memory-efficient CSV extraction for the data pipeline."""

import pandas as pd

from src.config.settings import CSV_CHUNK_SIZE, DEFAULT_ENCODING
from src.config.validators import validate_file, validate_positive_integer
from src.utils.logger import setup_logger
from src.utils.exceptions import ExtractionError

def extract_csv_chunks(file_path, chunk_size=CSV_CHUNK_SIZE):
    """Yield a CSV file as DataFrame chunks of at most chunk_size rows.

    This is a generator: nothing runs, including validation, until the first
    chunk is requested. Every value is read as text and empty cells stay as
    empty strings, so raw data reaches staging unchanged. The file is closed
    when the generator finishes, fails or is closed early. 
    Extraction failures are raised as ExtractionError, with the original exception chained.
    """
    logger = setup_logger()
    chunk_number = 0
    total_records = 0

    try:
        validate_file("CSV_FILE", file_path)
        validate_positive_integer("CSV_CHUNK_SIZE", chunk_size)

        logger.info("CSV extraction started: %s (chunk size %s)", file_path.name, chunk_size)

        with pd.read_csv(
            file_path,
            chunksize=chunk_size,
            dtype=str,                  # assumed: keep raw text for staging
            keep_default_na=False,      # assumed: keep empty cells as ""
            encoding=DEFAULT_ENCODING,
            na_filter=False,
            on_bad_lines="error"
        ) as reader:
            for chunk in reader:
                chunk_number += 1
                total_records += len(chunk)
                logger.info("Chunk %s extracted: %s records", chunk_number, len(chunk))
                yield chunk

        logger.info("CSV extraction completed: %s chunks, %s records",
                    chunk_number, total_records)

    except Exception as error:
        logger.error("CSV extraction failed after %s chunks (%s records): %s",
                     chunk_number, total_records, type(error).__name__)
        raise ExtractionError(
            f"CSV extraction failed for {getattr(file_path, 'name', file_path)}: "
            f"{type(error).__name__}"
        ) from error