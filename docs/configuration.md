# Python Project Configuration

**Project:** E-commerce Data Engineering Pipeline  
**Project version:** 0.1.0  
**Engineering tickets:** DE-038 (static configuration), DE-039 (runtime environment)

## 1. Overview

The centralized configuration module provides a single source of truth for reusable, non-sensitive application settings. It separates configuration from pipeline execution, reduces duplicated constants, and allows future extraction, ingestion, cleaning, validation and reconciliation modules to share consistent settings.

Configuration validation is explicitly invoked before pipeline processing. Invalid settings raise meaningful exceptions so that processing can stop before using an invalid configuration.

## 2. Module Structure

```text
ecommerce-data-pipeline/
├── src/
│   ├── __init__.py
│   └── config/
│       ├── __init__.py
│       ├── settings.py
│       ├── validators.py
│       └── environment.py
├── docs/
│   ├── configuration.md
│   └── environment_contract.md
├── .env.example
└── requirements.txt
```

| File | Responsibility |
| --- | --- |
| `src/__init__.py` | Python package initialization |
| `src/config/__init__.py` | Configuration package initialization |
| `src/config/settings.py` | Centralized non-sensitive settings |
| `src/config/validators.py` | Reusable configuration validation functions |
| `src/config/environment.py` | Runtime environment retrieval, validation and masking |
| `docs/environment_contract.md` | Runtime configuration contract and usage |
| `docs/configuration.md` | Developer configuration reference |
| `requirements.txt` | Pinned Python dependencies |

`settings.py` defines configuration values without executing pipeline logic. `validators.py` imports these settings and provides validation functions without automatically invoking them.

## 3. Configuration Reference

### Category A — Project Identification and Defaults

| Setting | Value | Purpose |
| --- | --- | --- |
| `PROJECT_NAME` | E-commerce Data Engineering Pipeline | Application identification |
| `PROJECT_VERSION` | `0.1.0` | Pipeline version |
| `DEFAULT_ENCODING` | `utf-8` | Default text encoding |
| `DEFAULT_CURRENCY` | `INR` | Default application currency |

### Category B — Project and Directory Paths

All paths are `pathlib.Path` objects. The paths below are expressed relative to the repository root for documentation; the actual settings contain absolute paths.

| Setting | Relative location | Purpose |
| --- | --- | --- |
| `PROJECT_ROOT` | `.` | Repository root |
| `DATA_DIR` | `data/` | Data directory |
| `RAW_DATA_DIR` | `data/raw/` | Original source datasets |
| `CLEANED_DATA_DIR` | `data/cleaned/` | Cleaned data outputs |
| `REJECTED_DATA_DIR` | `data/rejected/` | Rejected data outputs |
| `LOGS_DIR` | `logs/` | Pipeline logs |
| `SQL_DIR` | `sql/` | Database SQL scripts |
| `REPORTS_DIR` | `reports/` | Pipeline and quality reports |
| `BENCHMARKS_DIR` | `benchmarks/` | Performance measurements |
| `DOCS_DIR` | `docs/` | Technical documentation |
| `TESTS_DIR` | `tests/` | Automated tests |

The project root is derived from the location of `settings.py`:

```python
PROJECT_ROOT = Path(__file__).resolve().parents[2]
```

This avoids hardcoded machine-specific paths and makes path resolution independent of the current working directory, provided the package is importable and the repository layout is preserved.

### Category C — Dataset File Paths

| Setting | Relative location | Purpose |
| --- | --- | --- |
| `CUSTOMERS_FILE` | `data/raw/customers.csv` | Customer CSV source |
| `PRODUCTS_FILE` | `data/raw/products.json` | JSON backing dataset for the simulated product API |
| `ORDERS_FILE` | `data/raw/orders.json` | Order JSON source |
| `ORDER_ITEMS_FILE` | `data/raw/order_items.csv` | Order item CSV source |
| `PAYMENTS_FILE` | `data/raw/payments.jsonl` | Payment and refund JSON Lines source |

### Category D — Processing Configuration

| Setting | Value (records) | Purpose |
| --- | ---: | --- |
| `CSV_CHUNK_SIZE` | 50,000 | CSV records per processing chunk |
| `JSON_BATCH_SIZE` | 10,000 | JSON records per processing batch |
| `JSONL_BATCH_SIZE` | 10,000 | JSON Lines records per processing batch |
| `DB_BATCH_SIZE` | 10,000 | Records per database loading batch |

These are initial configuration values, not benchmarked optimums. Processing chunks and database loading batches are independently configurable.

### Category E — API Configuration

| Setting | Value | Purpose |
| --- | ---: | --- |
| `API_PAGE_SIZE` | 1,000 records | Default requested page size |
| `API_MAX_PAGE_SIZE` | 1,000 records | Maximum configured page size |
| `API_TIMEOUT` | 30 seconds | Default timeout setting for future API requests |

The simulated source API supports a maximum of 1,000 records per page. The timeout setting is not itself a guarantee of a total request deadline.

## 4. Usage Examples

Run examples from the repository root using the project virtual environment.

### Import a configuration setting

```python
from src.config.settings import CSV_CHUNK_SIZE

print(CSV_CHUNK_SIZE)
```

### Access a dataset path

```python
from src.config import settings

print(settings.CUSTOMERS_FILE)
```

### Validate configuration before pipeline execution

```python
from src.config.validators import validate_configuration


def main():
    validate_configuration()
    # Future pipeline processing starts here.


if __name__ == "__main__":
    main()
```

Importing the module does not automatically execute validation. A successful validation returns `None`; an invalid configuration raises an exception.

## 5. Configuration Validation Rules

| Function | Responsibility |
| --- | --- |
| `validate_string_setting(name, value)` | Reject non-string, empty and whitespace-only values |
| `validate_directory(name, path)` | Require an existing absolute directory represented by a Path object |
| `validate_file(name, path)` | Require an existing, non-empty absolute regular file represented by a Path object |
| `validate_positive_integer(name, value)` | Require an exact positive integer; reject booleans, floats and strings |
| `validate_api_settings(page_size, max_page_size, timeout)` | Validate positive integers and page-size limits |
| `validate_configuration()` | Coordinate validation of all 27 settings in category order |

The coordinator validates categories in the following order:

1. **A — Identification and defaults:** all four values must be non-empty strings; encoding must equal `utf-8` and currency must equal `INR`.
2. **B — Directory paths:** all eleven paths must be absolute, existing directories.
3. **C — Dataset paths:** all five paths must be absolute, existing, non-empty regular files.
4. **D — Processing:** all four batch and chunk sizes must be exact positive integers.
5. **E — API:** all three values must be exact positive integers; page size must not exceed the configured maximum, and the maximum must not exceed 1,000.

Validation does not modify settings, apply fallback values or automatically create missing directories or files.

## 6. Error Handling

The module follows a fail-fast approach: validation stops at the first encountered invalid setting and raises an exception containing the setting name.

| Exception | Example cause |
| --- | --- |
| `TypeError` | A path is supplied as a string or a batch size is a boolean |
| `ValueError` | Relative path, empty file, non-positive batch size or invalid API limit |
| `FileNotFoundError` | Required directory or dataset is missing |
| `NotADirectoryError` | A directory setting points to a file |
| `IsADirectoryError` | A dataset setting points to a directory |

Example error:

```text
ValueError: CSV_CHUNK_SIZE must be greater than zero.
```

The caller is responsible for handling exceptions and deciding how to stop or report a failed pipeline run. Custom exceptions and logging are planned for subsequent exercises.

## 7. Environment and Dependencies

- Python: **3.10.11**
- Development environment: project-local `.venv`
- Dependency manifest: `requirements.txt` (readable as UTF-8)
- Dependency versions: pinned using `package==version`

Selected project dependencies:

| Package | Verified version | Purpose |
| --- | --- | --- |
| pandas | 2.3.3 | Tabular data processing |
| numpy | 2.2.6 | Numerical processing |
| psycopg2-binary | 2.9.13 | PostgreSQL connectivity |
| Faker | 40.69.0 | Synthetic dataset generation |
| fastapi | 0.162.5 | Simulated REST API |
| uvicorn | 0.54.0 | API server |
| requests | 2.34.2 | HTTP extraction |
| python-dotenv | 1.2.4 | Environment variable management |
| ijson | 3.6.0 | Streaming JSON processing |
| pytest | 9.2.0 | Automated testing |
| pydantic | 2.14.4 | API data validation |

For a new Windows development environment, the intended setup commands are:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

Use Python 3.10.11 to create the environment. These setup commands are for new environments, not a requirement to reinstall packages in an existing verified environment. The complete dependency reference remains `requirements.txt`.

## 8. Verification Results

The following results summarize the completed DE-038 practical checks reported during development.

| Verification area | Result |
| --- | --- |
| Package imports and dynamic root resolution | Passed |
| Directory paths | 11 verified |
| Dataset paths | 5 verified |
| Processing settings | 4 verified |
| API settings | 3 verified |
| Directory validator | 5/5 tests passed |
| File validator | 6/6 tests passed |
| Positive integer validator | 8/8 tests passed |
| API validator | 8/8 tests passed |
| Configuration coordinator | 6/6 tests passed |
| Functional integration | 7/7 tests passed |
| Import and explicit execution behaviour | 5/5 checks passed after follow-up verification |
| Documented dependency versions | 36/36 matched |
| Dependency compatibility | No broken requirements reported by `pip check` |

**Configuration validation total:** 40/40 tests passed.

An initial configuration restoration check failed unexpectedly; subsequent diagnostics and explicit validation after restoration passed. The original cause was not established. An initial dependency verification also encountered a text encoding error; the final UTF-8 read and dependency comparison succeeded.

These results are from development-time verification commands, not a committed automated test suite. Formal automated testing is planned for later project exercises.

## 9. Security Considerations

- Keep only non-sensitive settings in `settings.py`.
- Store database passwords, API keys and other secrets outside source code, using environment variables or an untracked `.env` file.
- Use `.env.example` for safe placeholders, never real credentials.
- Keep raw datasets, baseline datasets, hidden quality manifests and the issue-injection script excluded from version control during blind data quality assessment.
- Review staged changes before committing to prevent accidental disclosure.

Environment variable management is implemented in DE-039. Its final Git protection review and commit are pending. See [Environment Variable Contract](environment_contract.md).

## 10. Known Limitations

- File validation checks filesystem metadata, not file contents, schema, record counts, readability or data quality.
- The default encoding and currency do not guarantee that source records conform to those defaults.
- Batch and chunk sizes have not yet been performance-tuned.
- API configuration validation does not test connectivity, authentication or actual timeout behaviour.
- Database connectivity, transaction management, logging and custom exceptions are not implemented by this configuration module.
- The full validation coordinator requires the configured directories and source files to exist; a fresh repository checkout may need dataset preparation before validation succeeds.
- Dependency checks establish consistency in the current environment, not successful installation on every operating system or the absence of all undocumented packages.
- Import checks cover the tested local environment; they do not establish universal portability.

These limitations define the current component scope and will be addressed where applicable in subsequent engineering exercises.


## 11. Environment Variable Configuration

DE-039 extends the static configuration foundation with runtime settings. The modules remain separate:

| Module | Responsibility |
|---|---|
| `settings.py` | Static project constants, paths, batch sizes and API processing defaults |
| `validators.py` | Shared validation helpers and explicit static configuration validation |
| `environment.py` | Explicit environment loading, runtime retrieval, conversion, validation and credential masking |

Runtime configuration uses `python-dotenv` and resolves `.env` through `PROJECT_ROOT`. Existing process variables take precedence over file values; optional defaults apply only to absent settings. Importing the modules does not automatically load configuration or initiate pipeline operations.

### Startup integration

```python
from src.config.validators import validate_configuration
from src.config.environment import (
    get_environment_config,
    sanitize_environment_config,
)


def main():
    validate_configuration()
    config = get_environment_config()
    safe_config = sanitize_environment_config(config)
    # Future pipeline modules consume validated settings.
    # Only approved reporting code may consume safe_config.


if __name__ == "__main__":
    main()
```

This is an illustrative future startup pattern, not an implemented pipeline entry point. Static validation and runtime validation are explicit and separate. The internal configuration preserves credentials; the reporting copy masks DB_USER and DB_PASSWORD without modifying the original. Neither dictionary should be published indiscriminately, and the reporting copy must never be used for authentication.

| Future integration | Configuration interface |
|---|---|
| PostgreSQL connection (40) | Original validated runtime database settings |
| Logging (41) | APP_ENV, LOG_LEVEL, LOGS_DIR and approved sanitized summaries |
| REST API extraction (49) | API_BASE_URL and static API_TIMEOUT |
| API pagination (50) | Static page-size settings |
| Pipeline orchestration (135) | Explicit static and runtime validation before execution |

DE-039 final targeted verification: 7/7 environment integration checks and 2/2 import checks passed, as reported during development. Database and API connectivity are not tested by these checks. See [Environment Variable Contract](environment_contract.md) for the complete variable reference, function interfaces, security policy and verification limitations.
