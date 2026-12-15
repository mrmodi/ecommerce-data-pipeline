# Environment Variable Contract

**Project:** E-commerce Data Engineering Pipeline  
**Exercise:** 39 — Environment Variable Management  
**Status:** Implemented; final repository review pending

## 1. Overview

Environment configuration separates deployment-specific settings and credentials from reusable Python code. The same pipeline must support development, testing and production without hardcoding credentials or changing source code between deployments.

## 2. Environment variable reference

| Variable | Description | Required | Python type | Default | Sensitive | Validation |
|---|---|---|---|---|---|---|
| `DB_HOST` | PostgreSQL server hostname | Yes | str | None | Usually no | Non-empty, not whitespace-only |
| `DB_PORT` | PostgreSQL server port | No | int | 5432 | No | Integer from 1 to 65535 |
| `DB_NAME` | Target database name | Yes | str | None | Usually no | Non-empty, not whitespace-only |
| `DB_USER` | Database account | Yes | str | None | Potentially | Non-empty, not whitespace-only |
| `DB_PASSWORD` | Database authentication credential | Yes | str | None | Yes | Non-empty, not whitespace-only; preserve original value |
| `APP_ENV` | Application execution environment | No | str | development | No | development, testing or production |
| `API_BASE_URL` | Source REST API base URL | Yes | str | None | Usually no | Valid HTTP/HTTPS structure; restrictions below |
| `LOG_LEVEL` | Application logging threshold | No | str | INFO | No | DEBUG, INFO, WARNING, ERROR or CRITICAL |

There are five required variables and three optional variables. None means no default is supplied, not the literal string `None`.

## 3. Validation rules

### Database configuration

- Required strings must be present and must not be empty or whitespace-only.
- Convert `DB_PORT` from a string to an integer and validate the inclusive range 1–65535. Reject invalid values rather than silently applying the default.
- Validate `DB_PASSWORD` without trimming or otherwise modifying the actual password. Never supply a default password.

### Application configuration

`APP_ENV` accepts exactly `development`, `testing` or `production`. `LOG_LEVEL` accepts exactly `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. Both use case-sensitive validation.

### API configuration

`API_BASE_URL` must use HTTP or HTTPS, contain a non-empty hostname, and have a valid port from 1 to 65535 if explicitly supplied. Reject malformed URL structures detected by the parser and project checks, empty explicit ports, whitespace, embedded usernames or passwords, query parameters and fragments. Paths such as `/v1` are permitted. These restrictions are project-specific.

| Example URL | Result |
|---|---|
| `http://127.0.0.1:8000` | Accept |
| `https://api.example.com/v1` | Accept |
| `ftp://localhost:8000` | Reject: unsupported scheme |
| `localhost:8000` | Reject: missing HTTP/HTTPS scheme |
| `http://` | Reject: missing hostname |
| `http://localhost:99999` | Reject: invalid port |
| `http://localhost:abc` | Reject: invalid port |
| `http://user:placeholder@localhost` | Reject: embedded credentials |
| `https://example.com?token=placeholder` | Reject: query parameters |

Structural validation does not establish API availability, database existence or credential correctness.

## 4. Required and optional behaviour

| Condition | Required variable | Optional variable |
|---|---|---|
| Missing | Raise configuration error | Apply documented default |
| Empty | Raise error | Raise error |
| Whitespace-only | Raise error | Raise error |
| Conversion failure | Raise error | Raise error |
| Invalid value | Raise error | Raise error |
| Valid value | Accept | Accept |

For example, a missing DB_PORT uses 5432, but an empty DB_PORT or DB_PORT=abc is rejected. A missing DB_PASSWORD always fails. Configuration validation must fail fast before affected pipeline operations begin. Errors must identify the variable and rule without exposing sensitive values.

## 5. Configuration precedence and lifecycle

Priority, highest to lowest:

1. Existing process environment variables.
2. Values loaded from the local `.env` file.
3. Documented Python defaults for optional variables only.

Use `python-dotenv` with `override=False` and derive the `.env` path from the existing `PROJECT_ROOT`. A missing `.env` file is acceptable if required configuration is supplied externally. Existing empty variables are not overwritten or replaced by defaults; validation rejects them.

Loading must be explicit, not an import side effect. Retrieve, convert and validate configuration before returning it to consuming modules. Configuration loading and validation must not establish database connections or make API requests.

## 6. Security requirements

- Never hardcode actual credentials in Python source code.
- Keep `.env` excluded from Git and untracked.
- Keep `.env.example` limited to placeholders and safe example values.
- Never print passwords, access tokens or the entire process environment.
- Never include credentials in exception messages or application logs.
- Mask `DB_USER` and `DB_PASSWORD` in configuration reports using the fixed `PASSWORD_MASK` constant (eight asterisks).
- Preserve the original password during validation.
- Preserve existing deployment environment variables using `override=False`.
- Reject embedded credentials and query parameters in API base URLs.
- Treat exposed credentials as compromised: revoke or rotate them, update authorized applications and investigate exposure, including Git history.

Local `.env` files are plaintext, not encrypted secret stores. Production credentials should be supplied securely through authorized deployment mechanisms or secret management services. Use least-privilege service accounts in production.

## 7. Integration with existing and future modules

| Module | Responsibility |
|---|---|
| `src/config/settings.py` | Existing shared non-sensitive constants, paths and processing settings |
| `src/config/validators.py` | Existing reusable validation helpers |
| `src/config/environment.py` | Implemented explicit environment loading, retrieval, conversion, validation and masking |
| PostgreSQL connection module (Exercise 40) | Consume validated DB_HOST, DB_PORT, DB_NAME, DB_USER and DB_PASSWORD |
| Logging module (Exercise 41) | Consume APP_ENV, LOG_LEVEL and existing LOGS_DIR |
| REST API extraction (Exercise 49) | Consume API_BASE_URL and existing API_TIMEOUT |
| API pagination (Exercise 50) | Reuse API_PAGE_SIZE and API_MAX_PAGE_SIZE |
| Pipeline orchestration (Exercise 135) | Coordinate configuration validation before pipeline execution |

Reuse `PROJECT_ROOT` rather than calculating it again. Keep existing processing constants in `settings.py`. Maintain separation of concerns and avoid import-time environment loading, connections and extraction.

## 8. Implementation reference

Module: `src/config/environment.py`. The module reuses `PROJECT_ROOT`, `validate_string_setting()` and `validate_positive_integer()` from the existing configuration package. Importing it does not initiate environment loading.

| Function | Input | Return / responsibility |
|---|---|---|
| `load_environment()` | None | None; load `ENV_FILE` with `override=False` |
| `get_required_env(name)` | Variable name | Original non-empty string; reject missing or blank values |
| `get_optional_env(name, default)` | Name and default | Original string or default when absent |
| `validate_port(value)` | String or exact integer | Validated integer in range 1–65535 |
| `validate_allowed_value(name, value, allowed_values)` | Name, string and allowed collection | Original approved string |
| `validate_api_url(value)` | URL string | Original structurally validated URL |
| `get_environment_config()` | None | Fresh validated eight-key dictionary |
| `sanitize_environment_config(config)` | Validated eight-key dictionary | Independent dictionary with credentials masked |
| `get_safe_environment_config()` | None | Retrieve and sanitize configuration |

### Constants

| Constant | Value |
|---|---|
| `ENV_FILE` | `PROJECT_ROOT / ".env"` |
| `DEFAULT_DB_PORT` | 5432 |
| `DEFAULT_APP_ENV` | development |
| `DEFAULT_LOG_LEVEL` | INFO |
| `ALLOWED_APP_ENVS` | development, testing, production (tuple) |
| `ALLOWED_LOG_LEVELS` | DEBUG, INFO, WARNING, ERROR, CRITICAL (tuple) |
| `PASSWORD_MASK` | `********` |

The coordinator loads the environment once per call and retrieves and validates settings in this order: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, APP_ENV, LOG_LEVEL, API_BASE_URL. It returns only after all checks succeed. DB_PORT is an integer; the other seven values are strings. Each call returns a new snapshot, not a live view or cached dictionary. Loading may populate the current process environment; previously loaded values retain priority on subsequent calls.

## 9. Developer usage

Run from the repository root with the project virtual environment activated. For a new local setup, copy `.env.example` to `.env` only if `.env` does not already exist, then privately configure the database account and password. Do not overwrite an existing local configuration.

### Internal configuration

```python
from src.config.environment import get_environment_config

config = get_environment_config()
```

Use the original configuration for future database authentication. Never print or log the full dictionary.

### Reporting configuration

```python
from src.config.environment import get_safe_environment_config

safe_config = get_safe_environment_config()
```

When a validated snapshot already exists, avoid reloading it:

```python
from src.config.environment import sanitize_environment_config

safe_config = sanitize_environment_config(config)
```

The sanitizer creates a shallow dictionary copy and masks both credential fields. All six other values and their types remain unchanged. A shallow copy is sufficient because the contract contains only strings and integers. Never use the masked dictionary for database authentication. The sanitizer assumes a complete validated configuration; it is not a general-purpose secret scanner. Infrastructure details may require further redaction under a deployment-specific reporting policy.

## 10. Error handling

Validation exceptions propagate to the caller; no partial configuration is returned. Example messages (no actual values):

```text
ValueError: DB_PASSWORD is required but is missing.
ValueError: DB_PASSWORD must not be empty.
ValueError: DB_PORT must be a valid integer.
ValueError: APP_ENV must be one of the allowed values.
```

Missing and empty values are distinct: `os.getenv()` returns None for an absent variable and an empty string for a present empty variable. Only absence permits an optional default. Unsupported input types to validators may raise TypeError. The caller is responsible for stopping affected operations and reporting failures safely.

## 11. Development verification

Reported final integration results (15 December 2026):

| Check | Result |
|---|---|
| Actual temporary .env loading | Passed |
| External environment priority | Passed |
| Optional defaults | Passed |
| Secure reporting | Passed |
| Empty external password rejected | Passed |
| External-only configuration without .env | Passed |
| Missing required variable rejected | Passed |
| No automatic .env loading on import | Passed |
| Process environment unchanged on import | Passed |

**Final targeted integration and import checks: 9/9 passed.** Task 11 masking and reporting checks: 18/18 passed. During Task 10, an empty password was incorrectly classified as missing; targeted follow-up checks for both cases passed after correction, and final integration checks confirmed both behaviours. The entire earlier test suite was not rerun. These are reported development-time checks, not a committed automated test suite or independent security audit.

## 12. Scope and acceptance

Implementation and targeted integration verification are complete. Final documentation, template checks, Git security review and repository commit remain closure activities. No database or API connectivity, exhaustive URL standards validation, encrypted storage, production secret-manager integration or deployment testing is claimed. No raw datasets or quality manifests are modified by this module. Formal automated tests are planned for later exercises.
