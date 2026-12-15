"""pub-api-client: Python client for Korea's 공공데이터포털 (data.go.kr)"""

from pub_api_client.core.base import AsyncBaseClient, BaseClient
from pub_api_client.core.errors import (
    ApiError,
    AuthError,
    HealthDegradedError,
    NoDataError,
    PublicDataError,
    RateLimitError,
    ResponseParseError,
    SourceRightsBlockedError,
    SpecBrokenError,
    SpecNotFoundError,
    is_retryable_error,
)
from pub_api_client.datapan import (
    AsyncDatapanClient,
    DatapanCallResult,
    DatapanClient,
    DatapanResolver,
    DatasetSpec,
    ExecutionProvenance,
    HealthGate,
    HealthStatus,
    OperationSpec,
    ResolvedOperation,
)

__all__ = [
    "AsyncBaseClient",
    "AsyncDatapanClient",
    "BaseClient",
    "DatapanCallResult",
    "DatapanClient",
    "DatapanResolver",
    "DatasetSpec",
    "ExecutionProvenance",
    "HealthGate",
    "HealthStatus",
    "OperationSpec",
    "ResolvedOperation",
    "PublicDataError",
    "ApiError",
    "AuthError",
    "RateLimitError",
    "NoDataError",
    "ResponseParseError",
    "SpecNotFoundError",
    "SpecBrokenError",
    "HealthDegradedError",
    "SourceRightsBlockedError",
    "is_retryable_error",
]
