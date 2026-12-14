"""Reusable validation helpers for configuration values."""

from pathlib import Path
from src.config import settings

def validate_directory(name, path):
    """Check that a configuration value is an existing absolute directory.

    Returns None when valid. Raises TypeError, ValueError,
    FileNotFoundError or NotADirectoryError otherwise.
    """
    if not isinstance(path, Path):
        raise TypeError(f"{name} must be a Path object.")
    if not path.is_absolute():
        raise ValueError(f"{name} must be an absolute path.")
    if not path.exists():
        raise FileNotFoundError(f"{name} does not exist: {path}")
    if not path.is_dir():
        raise NotADirectoryError(f"{name} is not a directory: {path}")

def validate_file(name, path):
    """Check that a configuration value is an existing, non-empty absolute file.

    Only file metadata is inspected; the file contents are never read.
    Returns None when valid. Raises TypeError for a non-Path value,
    ValueError for a relative path, an unusual filesystem object or an
    empty file, FileNotFoundError for a missing path, and IsADirectoryError
    when the path is a directory.
    """
    if not isinstance(path, Path):
        raise TypeError(f"{name} must be a Path object.")
    if not path.is_absolute():
        raise ValueError(f"{name} must be an absolute path.")
    if not path.exists():
        raise FileNotFoundError(f"{name} does not exist: {path}")
    if path.is_dir():
        raise IsADirectoryError(f"{name} is not a file: {path}")
    if not path.is_file():
        raise ValueError(f"{name} is not a regular file: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"{name} is empty: {path}")      

def validate_positive_integer(name, value):
    """Validate that a named configuration value is an exact positive integer.

    Rejects booleans, strings, floats, and other non-int types with TypeError,
    and rejects zero or negative integers with ValueError. Returns None on valid
    input without altering values or applying defaults.
    """
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer.")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero.")   

def validate_api_settings(page_size, max_page_size, timeout):
    """Validate API configuration settings in a fixed rule order.

    Checks that page_size, max_page_size, and timeout are positive integers
    using validate_positive_integer, ensures page_size does not exceed
    max_page_size, and verifies max_page_size does not exceed the source API
    limit of 1000. Returns None when valid.
    """
    validate_positive_integer("API_PAGE_SIZE", page_size)
    validate_positive_integer("API_MAX_PAGE_SIZE", max_page_size)
    validate_positive_integer("API_TIMEOUT", timeout)

    if page_size > max_page_size:
        raise ValueError("API_PAGE_SIZE must not exceed API_MAX_PAGE_SIZE.")

    if max_page_size > 1000:
        raise ValueError(
            "API_MAX_PAGE_SIZE must not exceed the source API limit of 1000."
        )     



def validate_string_setting(name, value):
    """Validate that a configuration value is a non-empty, non-whitespace string."""
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string.")
    if not value.strip():
        raise ValueError(f"{name} must not be empty.")


def validate_configuration():
    """Validate all project configuration settings across Categories A through E.

    Checks identification defaults, directory paths, dataset file paths,
    processing batch/chunk sizes, and API settings in strict category order,
    stopping immediately on the first invalid setting. Returns None when valid.
    """
    # Category A — Project identification and defaults
    for attr_name in (
        "PROJECT_NAME",
        "PROJECT_VERSION",
        "DEFAULT_ENCODING",
        "DEFAULT_CURRENCY",
    ):
        validate_string_setting(attr_name, getattr(settings, attr_name))

    if settings.DEFAULT_ENCODING != "utf-8":
        raise ValueError("DEFAULT_ENCODING must be utf-8.")

    if settings.DEFAULT_CURRENCY != "INR":
        raise ValueError("DEFAULT_CURRENCY must be INR.")

    # Category B — Project and directory paths
    directory_constants = (
        "PROJECT_ROOT",
        "DATA_DIR",
        "RAW_DATA_DIR",
        "CLEANED_DATA_DIR",
        "REJECTED_DATA_DIR",
        "LOGS_DIR",
        "SQL_DIR",
        "REPORTS_DIR",
        "BENCHMARKS_DIR",
        "DOCS_DIR",
        "TESTS_DIR",
    )
    for attr_name in directory_constants:
        validate_directory(attr_name, getattr(settings, attr_name))

    # Category C — Dataset file paths
    file_constants = (
        "CUSTOMERS_FILE",
        "PRODUCTS_FILE",
        "ORDERS_FILE",
        "ORDER_ITEMS_FILE",
        "PAYMENTS_FILE",
    )
    for attr_name in file_constants:
        validate_file(attr_name, getattr(settings, attr_name))

    # Category D — Processing configuration
    processing_constants = (
        "CSV_CHUNK_SIZE",
        "JSON_BATCH_SIZE",
        "JSONL_BATCH_SIZE",
        "DB_BATCH_SIZE",
    )
    for attr_name in processing_constants:
        validate_positive_integer(attr_name, getattr(settings, attr_name))

    # Category E — API configuration
    validate_api_settings(
        settings.API_PAGE_SIZE,
        settings.API_MAX_PAGE_SIZE,
        settings.API_TIMEOUT,
    )        