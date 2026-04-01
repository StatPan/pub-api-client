"""공공데이터포털 범용 API 클라이언트.

BaseClient는 data.go.kr의 어떤 API든 호출할 수 있는 범용 클라이언트이다.
서비스별 클라이언트는 이를 상속하여 base_url과 편의 메서드를 제공한다.

사용 예시 (범용):
    client = BaseClient("your_service_key")
    items = client.get_items(
        "http://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService/getStockPriceInfo",
        {"basDt": "20260213"},
    )

사용 예시 (전체 페이지 수집):
    all_items = client.get_all(
        "http://apis.data.go.kr/.../getStockPriceInfo",
        {"basDt": "20260213"},
        num_of_rows=100,
    )
"""

from __future__ import annotations

import logging
from typing import Any, Iterator

import httpx

from pub_api_client.core.auth import ServiceKey
from pub_api_client.core.errors import (
    ERROR_CODE_MAP,
    NoDataError,
    raise_for_code,
)
from pub_api_client.core.pagination import apaginate, paginate
from pub_api_client.core.response import ApiResponse, parse_response


class BaseClient:
    """공공데이터포털 범용 API 클라이언트."""

    DEFAULT_TIMEOUT = 30
    DEFAULT_PAGE_SIZE = 100

    def __init__(
        self,
        service_key: str,
        base_url: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        result_type: str = "json",
    ):
        self._key = ServiceKey(service_key)
        self.base_url = base_url
        self.timeout = timeout
        self.result_type = result_type
        self.logger = logging.getLogger(self.__class__.__name__)
        self._session = self._build_session()

    def _build_session(self) -> httpx.Client:
        transport = httpx.HTTPTransport(retries=3)
        return httpx.Client(
            transport=transport,
            timeout=httpx.Timeout(self.timeout),
        )

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> BaseClient:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        suppress_no_data: bool = True,
    ) -> ApiResponse:
        """단일 페이지 GET 요청. ApiResponse를 반환한다.

        Args:
            endpoint: 전체 URL 또는 base_url에 대한 상대 경로.
            params: 요청 파라미터 (원본을 변경하지 않는다).
            suppress_no_data: True면 코드 03(데이터 없음)에서 예외 대신 빈 ApiResponse 반환.
        """
        url = self._resolve_url(endpoint)
        merged = {
            **(params or {}),
            "serviceKey": self._key.decoded,
            "resultType": self.result_type,
        }

        response = self._session.get(url, params=merged)
        response.raise_for_status()

        result = parse_response(response)

        if not result.success:
            exc_class = ERROR_CODE_MAP.get(result.result_code)
            if suppress_no_data and exc_class is NoDataError:
                return result
            raise_for_code(result.result_code, result.result_message)

        return result

    def get_items(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """단일 페이지 GET, 아이템 리스트만 반환."""
        return self.get(endpoint, params, **kwargs).items

    def get_all(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        num_of_rows: int = DEFAULT_PAGE_SIZE,
        max_items: int | None = None,
        max_pages: int | None = None,
    ) -> list[dict[str, Any]]:
        """모든 페이지의 아이템을 수집하여 리스트로 반환."""
        return list(
            self.iter_all(
                endpoint,
                params,
                num_of_rows=num_of_rows,
                max_items=max_items,
                max_pages=max_pages,
            )
        )

    def iter_all(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        num_of_rows: int = DEFAULT_PAGE_SIZE,
        max_items: int | None = None,
        max_pages: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        """모든 페이지의 아이템을 lazy하게 순회."""

        def fetch_fn(p: dict[str, Any]) -> ApiResponse:
            return self.get(endpoint, p)

        yield from paginate(
            fetch_fn,
            params or {},
            num_of_rows=num_of_rows,
            max_items=max_items,
            max_pages=max_pages,
        )

    def _resolve_url(self, endpoint: str) -> str:
        if endpoint.startswith(("http://", "https://")):
            return endpoint
        if self.base_url:
            return f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        raise ValueError(
            "endpoint must be a full URL, or base_url must be set on the client"
        )


class AsyncBaseClient:
    """공공데이터포털 범용 비동기 API 클라이언트."""

    DEFAULT_TIMEOUT = BaseClient.DEFAULT_TIMEOUT
    DEFAULT_PAGE_SIZE = BaseClient.DEFAULT_PAGE_SIZE

    def __init__(
        self,
        service_key: str,
        base_url: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        result_type: str = "json",
    ):
        self._key = ServiceKey(service_key)
        self.base_url = base_url
        self.timeout = timeout
        self.result_type = result_type
        self.logger = logging.getLogger(self.__class__.__name__)
        self._session = self._build_session()

    def _build_session(self) -> httpx.AsyncClient:
        transport = httpx.AsyncHTTPTransport(retries=3)
        return httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(self.timeout),
        )

    async def aclose(self) -> None:
        await self._session.aclose()

    async def __aenter__(self) -> AsyncBaseClient:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.aclose()

    async def get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        suppress_no_data: bool = True,
    ) -> ApiResponse:
        """단일 페이지 GET 요청. ApiResponse를 반환한다."""
        url = self._resolve_url(endpoint)
        merged = {
            **(params or {}),
            "serviceKey": self._key.decoded,
            "resultType": self.result_type,
        }

        response = await self._session.get(url, params=merged)
        response.raise_for_status()

        result = parse_response(response)

        if not result.success:
            exc_class = ERROR_CODE_MAP.get(result.result_code)
            if suppress_no_data and exc_class is NoDataError:
                return result
            raise_for_code(result.result_code, result.result_message)

        return result

    async def get_items(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """단일 페이지 GET, 아이템 리스트만 반환."""
        return (await self.get(endpoint, params, **kwargs)).items

    async def get_all(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        num_of_rows: int = DEFAULT_PAGE_SIZE,
        max_items: int | None = None,
        max_pages: int | None = None,
    ) -> list[dict[str, Any]]:
        """모든 페이지의 아이템을 수집하여 리스트로 반환."""
        items = []
        async for item in self.iter_all(
            endpoint,
            params,
            num_of_rows=num_of_rows,
            max_items=max_items,
            max_pages=max_pages,
        ):
            items.append(item)
        return items

    async def iter_all(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        num_of_rows: int = DEFAULT_PAGE_SIZE,
        max_items: int | None = None,
        max_pages: int | None = None,
    ):
        """모든 페이지의 아이템을 lazy하게 비동기 순회."""

        async def fetch_fn(p: dict[str, Any]) -> ApiResponse:
            return await self.get(endpoint, p)

        async for item in apaginate(
            fetch_fn,
            params or {},
            num_of_rows=num_of_rows,
            max_items=max_items,
            max_pages=max_pages,
        ):
            yield item

    def _resolve_url(self, endpoint: str) -> str:
        if endpoint.startswith(("http://", "https://")):
            return endpoint
        if self.base_url:
            return f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        raise ValueError(
            "endpoint must be a full URL, or base_url must be set on the client"
        )
