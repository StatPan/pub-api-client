"""공공데이터포털 API 예외 계층 및 에러코드 매핑."""

from __future__ import annotations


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
    """일일 요청 한도 초과."""


class NoDataError(ApiError):
    """조회 결과 없음 (코드 03). 정상적인 빈 결과일 수 있음."""


class ResponseParseError(PublicDataError):
    """API 응답을 JSON/XML로 파싱할 수 없는 경우."""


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
    "30": AuthError,        # SERVICE_KEY_IS_NOT_REGISTERED_ERROR
    "31": AuthError,        # DEADLINE_HAS_EXPIRED_ERROR
    "32": AuthError,        # UNREGISTERED_IP_ERROR
}


def raise_for_code(code: str, message: str) -> None:
    """에러코드에 해당하는 예외를 발생시킨다."""
    exc_class = ERROR_CODE_MAP.get(code, ApiError)
    raise exc_class(code, message)
