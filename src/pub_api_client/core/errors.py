"""공공데이터포털 API 예외 계층, 에러코드 매핑, 재시도 분류."""

from __future__ import annotations

from typing import Any

import httpx


class PublicDataError(Exception):
    """pub-api-client의 모든 예외의 기반 클래스."""


class ApiError(PublicDataError):
    """API 응답 헤더에서 에러를 반환한 경우."""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class AuthError(ApiError):
    """서비스키 관련 에러 (미등록, 접근거부, 만료 등)."""


class RateLimitError(ApiError):
    """일일 요청 한도 또는 호출 속도 초과."""


class NoDataError(ApiError):
    """조회 결과 없음 (코드 03). 정상적인 빈 결과일 수 있음."""


class ResponseParseError(PublicDataError):
    """API 응답을 JSON/XML로 파싱할 수 없는 경우."""


class SpecNotFoundError(PublicDataError):
    """레지스트리/리졸버에서 데이터셋 또는 오퍼레이션 스펙을 찾을 수 없는 경우."""


class SpecBrokenError(PublicDataError):
    """Datapan Health 상 스펙 오류(경로 드리프트·폐기 등)로 즉시 중단해야 하는 경우."""

    def __init__(
        self,
        dataset_id: str,
        reason: str,
        health_entry: dict[str, Any] | None = None,
    ):
        self.dataset_id = dataset_id
        self.reason = reason
        self.health_entry = health_entry
        super().__init__(f"Dataset {dataset_id} health is spec_broken: {reason}")


class HealthDegradedError(PublicDataError):
    """Datapan Health 상 장애 또는 성능 저하 상태인 경우."""

    def __init__(
        self,
        dataset_id: str,
        status: str,
        reason: str,
        health_entry: dict[str, Any] | None = None,
    ):
        self.dataset_id = dataset_id
        self.status = status
        self.reason = reason
        self.health_entry = health_entry
        super().__init__(f"Dataset {dataset_id} health is {status}: {reason}")


class SourceRightsBlockedError(PublicDataError):
    """Zone B 상업적 재배포/팩 적재가 허용되지 않는 원천인 경우."""

    def __init__(self, dataset_id: str, distribution_policy: str):
        self.dataset_id = dataset_id
        self.distribution_policy = distribution_policy
        super().__init__(
            f"Dataset {dataset_id} has distribution_policy={distribution_policy!r} "
            "and is blocked from hosted/commercial Zone B workflows"
        )


# data.go.kr 표준 에러코드 → 예외 클래스 매핑
ERROR_CODE_MAP: dict[str, type[ApiError]] = {
    "01": ApiError,         # APPLICATION_ERROR
    "02": ApiError,         # DB_ERROR
    "03": NoDataError,      # NODATA_ERROR
    "04": ApiError,         # HTTP_ERROR
    "05": ApiError,         # SERVICE_TIME_OUT
    "10": ApiError,         # INVALID_REQUEST_PARAMETER_ERROR
    "11": ApiError,         # NO_REQUIRED_REQUEST_PARAMETERS_ERROR
    "12": ApiError,         # NO_OPENAPI_SERVICE_ERROR
    "20": AuthError,        # SERVICE_ACCESS_DENIED_ERROR
    "22": RateLimitError,   # LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR
    "23": RateLimitError,   # RATE_LIMIT_EXCEEDED_ERROR
    "30": AuthError,        # SERVICE_KEY_IS_NOT_REGISTERED_ERROR
    "31": AuthError,        # DEADLINE_HAS_EXPIRED_ERROR
    "32": AuthError,        # UNREGISTERED_IP_ERROR
}

TRANSIENT_API_CODES = frozenset({"01", "02", "04", "05"})
NON_RETRYABLE_HTTP_STATUSES = frozenset({400, 401, 403, 404, 422, 429})


def raise_for_code(code: str, message: str) -> None:
    """에러코드에 해당하는 예외를 발생시킨다."""
    exc_class = ERROR_CODE_MAP.get(code, ApiError)
    raise exc_class(code, message)


def is_retryable_error(exc: BaseException) -> bool:
    """Prefect/오케스트레이터가 재시도할 일시 장애인지 판별한다."""
    if isinstance(
        exc,
        (
            SpecBrokenError,
            SourceRightsBlockedError,
            SpecNotFoundError,
            AuthError,
            RateLimitError,
            NoDataError,
            ValueError,
        ),
    ):
        return False
    if isinstance(exc, HealthDegradedError):
        return True
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in NON_RETRYABLE_HTTP_STATUSES:
            return False
        return 500 <= code < 600
    if isinstance(exc, ApiError):
        return exc.code in TRANSIENT_API_CODES
    return False
