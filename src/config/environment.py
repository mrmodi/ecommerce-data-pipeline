
"""Environment configuration for the e-commerce data pipeline.

This module loads and validates environment variables before they are
used by pipeline components. It builds on settings.py for project paths
and validators.py for reusable validation helpers.

Credentials such as database usernames and passwords are supplied through
environment variables or an untracked local .env file. They are never
hardcoded in this module and are masked when using the secure reporting
functions.

Environment loading is explicit and does not occur during module import.
The module does not establish database connections or make API requests.
"""


import os
from urllib.parse import urlparse 
from dotenv import load_dotenv

from src.config.settings import PROJECT_ROOT
from src.config.validators import validate_string_setting, validate_positive_integer

# Environment file path
ENV_FILE = PROJECT_ROOT / ".env"

# Default configuration values
DEFAULT_DB_PORT = 5432
DEFAULT_APP_ENV = "development"
DEFAULT_LOG_LEVEL = "INFO"

# Allowed configuration values
ALLOWED_APP_ENVS = ("development", "testing", "production")
ALLOWED_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

# Security constants
PASSWORD_MASK = "********"

def load_environment():
    """Load variables from the project's .env file into the process environment.

    Reads ENV_FILE explicitly and never overwrites variables that already
    exist in the process, so values supplied by a deployment environment take
    priority over local .env values. A missing .env file is allowed and is not
    an error. This function does not explicitly print or log configuration values.
    Required variables are not checked here. Returns None. and required variables are not
    checked here. Returns None.
    """
    load_dotenv(dotenv_path=ENV_FILE, override=False)

def get_required_env(name):
    """Return the value of a mandatory environment variable.

Raises ValueError if the variable is missing, empty or whitespace-only.
Exception messages identify the variable name and validation failure
without including its value.

The value is returned exactly as stored, without stripping or applying
a default. The caller should load the .env file first if local
configuration is needed.
    """
    value = os.getenv(name)
    if value is None:
        raise ValueError(f"{name} is required but is missing.")
    validate_string_setting(name, value) 
    return value    

def get_optional_env(name, default):
    """Return the value of an optional environment variable.

    A missing variable returns the supplied default unchanged. A variable
    that is present must be a non-empty, non-whitespace string, otherwise
    ValueError is raised, because an empty value usually means a
    misconfiguration and should not silently fall back to the default.
    A valid value is returned exactly as stored, without stripping or type conversion. 
    Error messages contain the variable name and validation failure, but not its value. 
    The caller should load the .env file first if local configuration is needed.
    """
    value = os.getenv(name)
    if value is None:
        return default
    validate_string_setting(name, value)
    return value

def validate_port(value):
    """Convert and validate the database port.

    Accepts a string or an exact integer. Rejects unsupported
    data types, invalid integer strings and ports outside
    the range of 1 to 65535.

    Returns the validated port as an integer.
    Error messages do not expose the supplied value.
    """
    name = "DB_PORT"

    if isinstance(value, str):
        try:
            port = int(value)
        except ValueError:
            raise ValueError(f"{name} must be a valid integer.") from None

    elif type(value) is int:
        port = value

    else:
        raise TypeError(f"{name} must be a string or an integer.")

    validate_positive_integer(name, port)

    if port > 65535:
        raise ValueError(f"{name} must not exceed 65535.")

    return port

def validate_allowed_value(name, value, allowed_values):
    """Validate that a string setting is one of the approved values.

    Reuses validate_string_setting() for type and empty checks. The match is
    case-sensitive and the value is never stripped or normalized. Returns the
    original string. Error messages identify the setting name and validation failure
    without exposing the supplied value.
    """
    validate_string_setting(name, value)
    if value not in allowed_values:
        raise ValueError(f"{name} must be one of the allowed values.")
    return value

def validate_api_url(value):
    """Validate the API_BASE_URL setting without any network access.

    Requires an http or https URL with a hostname. An explicit port must be
    1-65535. Credentials, query parameters, fragments and whitespace are
    rejected, and a path is allowed. Returns the original URL unchanged.
    Error messages never contain the URL itself.
    """
    name = "API_BASE_URL"

    validate_string_setting(name, value)

    if any(ch.isspace() for ch in value):
        raise ValueError(f"{name} must not contain whitespace.")

    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
    except ValueError:
        raise ValueError(f"{name} must be a valid URL.") from None

    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"{name} must use http or https.")

    if not hostname:
        raise ValueError(f"{name} must contain a hostname.")

    # Reject embedded credentials, including empty credentials.
    if "@" in parsed.netloc:
        raise ValueError(f"{name} must not contain credentials.")

    # Identify the explicit port while supporting IPv6 addresses.
    hostinfo = parsed.netloc

    if hostinfo.startswith("["):
        rest = hostinfo.split("]", 1)[1]
        has_port = rest.startswith(":")
        port_text = rest[1:]

        if rest and not has_port:
            raise ValueError(f"{name} must contain a valid port.")

    else:
        _, sep, port_text = hostinfo.partition(":")
        has_port = bool(sep)

    # Validate the explicit port.
    if has_port:
        try:
            if not (port_text.isascii() and port_text.isdigit()):
                raise ValueError

            port = int(port_text)

            if not 1 <= port <= 65535:
                raise ValueError

        except ValueError:
            raise ValueError(f"{name} must contain a valid port.") from None

    # Reject query parameters, including empty query delimiters.
    if "?" in value:
        raise ValueError(f"{name} must not contain query parameters.")

    # Reject fragments, including empty fragment delimiters.
    if "#" in value:
        raise ValueError(f"{name} must not contain a fragment.")

    return value

def get_environment_config():
    """Load, retrieve and validate all eight environment settings.

    Calls load_environment() once, then reads each setting in a fixed
    fail-fast order, validating it before moving to the next. Returns a new
    dictionary with DB_PORT as an int and the other seven settings as
    strings. Validation exceptions propagate unchanged. Nothing is printed,
    logged or connected, and the password is returned as-is, not masked.
    """
    load_environment()

    db_host = get_required_env("DB_HOST")
    db_port = validate_port(get_optional_env("DB_PORT", DEFAULT_DB_PORT))
    db_name = get_required_env("DB_NAME")
    db_user = get_required_env("DB_USER")
    db_password = get_required_env("DB_PASSWORD")
    app_env = validate_allowed_value(
        "APP_ENV", get_optional_env("APP_ENV", DEFAULT_APP_ENV), ALLOWED_APP_ENVS
    )
    log_level = validate_allowed_value(
        "LOG_LEVEL", get_optional_env("LOG_LEVEL", DEFAULT_LOG_LEVEL), ALLOWED_LOG_LEVELS
    )
    api_base_url = validate_api_url(get_required_env("API_BASE_URL"))

    return {
        "DB_HOST": db_host,
        "DB_PORT": db_port,
        "DB_NAME": db_name,
        "DB_USER": db_user,
        "DB_PASSWORD": db_password,
        "APP_ENV": app_env,
        "LOG_LEVEL": log_level,
        "API_BASE_URL": api_base_url,
    }
def sanitize_environment_config(config):
    """Return a masked copy of a validated environment configuration.

    DB_USER and DB_PASSWORD are replaced with PASSWORD_MASK. The other six
    values are copied with their original types. The supplied dictionary is
    not modified, and nothing is printed, logged or read from the environment.
    Masking hides values in reports; it is not encryption.
    """
    safe_config = dict(config)
    safe_config["DB_USER"] = PASSWORD_MASK
    safe_config["DB_PASSWORD"] = PASSWORD_MASK
    return safe_config

def get_safe_environment_config():
    """Return the validated environment configuration with credentials masked.

    Calls get_environment_config() once and passes the result to
    sanitize_environment_config(). Validation exceptions propagate unchanged.
    Use this for startup summaries and logging, never for database connections.
    """
    return sanitize_environment_config(get_environment_config())