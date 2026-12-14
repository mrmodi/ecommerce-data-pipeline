"""Central configuration for the e-commerce data pipeline.

This module is the single place where reusable, non-sensitive application
settings are defined, such as project paths, default values and pipeline
constants. Future modules (generation, ingestion, cleaning, validation and
reconciliation) import their settings from here instead of repeating them,
so a value is changed once and applies everywhere.

Configuration is kept separate from pipeline execution: this module only
describes how the pipeline should be set up and contains no pipeline logic.
Secrets such as database passwords do not belong here and should come from
environment variables or an untracked .env file.
"""

from pathlib import Path

# Project identification
PROJECT_NAME = "E-commerce Data Engineering Pipeline"
PROJECT_VERSION = "0.1.0"

# Defaults shared across modules
DEFAULT_ENCODING = "utf-8"
DEFAULT_CURRENCY = "INR"

# Project paths
# Derived from this file's own location, so it works from any working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
REJECTED_DATA_DIR = DATA_DIR / "rejected"

# Project directories
LOGS_DIR = PROJECT_ROOT / "logs"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
BENCHMARKS_DIR = PROJECT_ROOT / "benchmarks"
DOCS_DIR = PROJECT_ROOT / "docs"
TESTS_DIR = PROJECT_ROOT / "tests"

# Source dataset paths
# Simulated source files stored under the raw data directory. These are path values only;
# the extraction modules decide how each file is read.
CUSTOMERS_FILE = RAW_DATA_DIR / "customers.csv"
PRODUCTS_FILE = RAW_DATA_DIR / "products.json"
ORDERS_FILE = RAW_DATA_DIR / "orders.json"
ORDER_ITEMS_FILE = RAW_DATA_DIR / "order_items.csv"
PAYMENTS_FILE = RAW_DATA_DIR / "payments.jsonl"

# Processing configuration
# Initial batch sizes, in records. These are starting values, not benchmarked
# optimums, and will be tuned later using memory and performance measurements.
CSV_CHUNK_SIZE = 50_000
#CSV_CHUNK_SIZE = 0
JSON_BATCH_SIZE = 10_000
JSONL_BATCH_SIZE = 10_000
DB_BATCH_SIZE = 10_000

# API configuration
# Settings for the simulated products REST API. Page sizes are in records and
# the timeout is in seconds. These are initial values, not benchmarked ones.
API_PAGE_SIZE = 1_000
API_MAX_PAGE_SIZE = 1_000
API_TIMEOUT = 30