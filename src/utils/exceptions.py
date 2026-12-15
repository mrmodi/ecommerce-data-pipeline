"""Custom exception hierarchy for the e-commerce data engineering pipeline."""

class PipelineError(Exception):
    """Base exception for pipeline-specific errors."""


class ConfigurationError(PipelineError):
    """Raised when pipeline or environment configuration is invalid or missing."""


class ExtractionError(PipelineError):
    """Raised when data extraction from files or external sources fails."""


class DataValidationError(PipelineError):
    """Raised when records or schemas fail data validation rules."""


class DatabaseError(PipelineError):
    """Raised when database operations or connectivity checks fail."""


class QualityGateError(PipelineError):
    """Raised when data fails quality gate thresholds or checks."""


class ReconciliationError(PipelineError):
    """Raised when source, staging, or target counts or totals do not match."""