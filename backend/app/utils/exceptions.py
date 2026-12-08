from typing import Any, Dict, List, Optional


class RAGEvaluationError(Exception):
    """Base exception for the RAG Evaluation Framework."""

    def __init__(
        self,
        message: str,
        error_code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Optional[List[Dict[str, Any]] | Dict[str, Any]] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or []
        super().__init__(self.message)


class DatasetValidationError(RAGEvaluationError):
    """Raised when uploaded dataset parsing or validation fails."""

    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=400,
            details=details,
        )


class ResourceNotFoundError(RAGEvaluationError):
    """Raised when a requested dataset, config, or evaluation run does not exist."""

    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="RESOURCE_NOT_FOUND",
            status_code=404,
            details=details,
        )


class LLMProviderError(RAGEvaluationError):
    """Raised when an LLM provider call fails (auth, rate limit, timeout, model missing)."""

    def __init__(
        self,
        message: str,
        error_code: str = "LLM_PROVIDER_ERROR",
        status_code: int = 503,
        details: Optional[Any] = None,
    ):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status_code,
            details=details,
        )


class MetricIncompatibleError(RAGEvaluationError):
    """Raised when selected metrics are incompatible with mapped fields or LLM configs."""

    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="INCOMPATIBLE_METRICS",
            status_code=400,
            details=details,
        )


class EvaluationExecutionError(RAGEvaluationError):
    """Raised when an evaluation run encounters an unrecoverable execution error."""

    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            error_code="EVALUATION_EXECUTION_ERROR",
            status_code=500,
            details=details,
        )
from typing import Any


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class InvalidFileFormatError(AppException):
    """Raised when an uploaded dataset file, format, or mapping is invalid."""

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message=message, status_code=400, details=details)


class ResourceNotFoundError(AppException):
    """Raised when a requested dataset, config, or evaluation does not exist."""

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message=message, status_code=404, details=details)


class LLMProviderError(AppException):
    """Raised when an LLM configuration or provider call is invalid or fails."""

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message=message, status_code=400, details=details)