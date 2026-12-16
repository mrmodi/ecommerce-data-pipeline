"""Memory-efficient JSONL extraction and parsing."""

import json

from src.config.settings import JSONL_BATCH_SIZE, DEFAULT_ENCODING
from src.config.validators import validate_file, validate_positive_integer
from src.utils.logger import setup_logger
from src.utils.exceptions import ExtractionError



def reject_invalid_json_constant(value):
    """Reject non-standard JSON numeric constants."""

    raise ValueError(f"Invalid JSON constant: {value}")



def parse_json_line(raw_line, line_number):
    """Parse a JSONL record while preserving its raw payload."""

    raw_payload = raw_line.rstrip("\r\n")

    try:
        parsed_payload = json.loads(
            raw_payload,
            parse_constant=reject_invalid_json_constant,
        )

        return {
            "source_row_number": line_number,
            "raw_payload": raw_payload,
            "parsed_payload": parsed_payload,
            "is_valid_json": True,
            "parse_error": None,
        }

    except ValueError as error:

        if isinstance(error, json.JSONDecodeError):
            parse_error = (
                f"{error.msg} at column {error.colno}"
            )
        else:
            parse_error = str(error)

        return {
            "source_row_number": line_number,
            "raw_payload": raw_payload,
            "parsed_payload": None,
            "is_valid_json": False,
            "parse_error": parse_error,
        }


def extract_jsonl_batches(file_path, batch_size=JSONL_BATCH_SIZE):

    logger = setup_logger()
    batch = []
    batch_number = 0
    total_records = 0
    valid_records = 0
    invalid_records = 0    

    try:
        validate_file("JSONL_FILE", file_path)
        validate_positive_integer("JSONL_BATCH_SIZE", batch_size)

        logger.info("JSONL extraction started: %s (batch size %s)",
                    file_path.name, batch_size)
        
        with open(file_path, "r", encoding=DEFAULT_ENCODING) as file:
            for line_number, raw_line in enumerate(file, start=1):
                record = parse_json_line(raw_line, line_number)
                total_records += 1
                if record["is_valid_json"]:          # assumed field name
                    valid_records += 1
                else:
                    invalid_records += 1

                batch.append(record)

                if len(batch) == batch_size:
                    batch_number += 1
                    logger.info("Batch %s extracted: %s records",
                                batch_number, len(batch))
                    yield batch
                    batch = []

            if batch:
                batch_number += 1
                logger.info("Final batch %s extracted: %s records",
                        batch_number, len(batch))
                yield batch    

            logger.info(
            "JSONL extraction completed: %s batches, %s records (%s valid, %s invalid)",
            batch_number, total_records, valid_records, invalid_records)     

    except Exception as error:
        logger.error("JSONL extraction failed after %s batches (%s records): %s",
                     batch_number, total_records, type(error).__name__)
        raise ExtractionError(
            f"JSONL extraction failed for {getattr(file_path, 'name', file_path)}: "
            f"{type(error).__name__}"
        ) from error 