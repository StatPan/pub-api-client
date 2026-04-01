"""BaseClient / AsyncBaseClient 테스트."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from pub_api_client import AsyncBaseClient, BaseClient, AuthError, NoDataError
from tests.conftest import make_error_response, make_success_response, make_xml_error


TEST_URL = "http://apis.data.go.kr/test/service/getData"


class _TestClient(BaseClient):
    def __init__(self, service_key: str, handler, **kwargs):
        self._handler = handler
        super().__init__(service_key, **kwargs)

    def _build_session(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handler))


class _AsyncTestClient(AsyncBaseClient):
    def __init__(self, service_key: str, handler, **kwargs):
        self._handler = handler
        super().__init__(service_key, **kwargs)

    def _build_session(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self._handler))


def _json_response(request: httpx.Request, body: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(status_code, json=body, request=request)


def _xml_response(request: httpx.Request, body: str, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code,
        text=body,
        headers={"Content-Type": "text/xml"},
        request=request,
    )


class TestBaseClientGet:
    def test_successful_request(self):
        items = [{"name": "test", "value": "123"}]
        client = _TestClient(
            "test_key",
            lambda request: _json_response(request, make_success_response(items)),
        )

        result = client.get(TEST_URL, {"param1": "value1"})
        assert result.success is True
        assert len(result.items) == 1
        assert result.items[0]["name"] == "test"
        client.close()

    def test_service_key_in_params(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            return _json_response(request, make_success_response([]))

        client = _TestClient("my_secret_key", handler)
        client.get(TEST_URL)

        assert "serviceKey=my_secret_key" in seen["url"]
        client.close()

    def test_result_type_in_params(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            return _json_response(request, make_success_response([]))

        client = _TestClient("key", handler)
        client.get(TEST_URL)

        assert "resultType=json" in seen["url"]
        client.close()

    def test_auth_error_raises(self):
        client = _TestClient(
            "bad_key",
            lambda request: _json_response(
                request,
                make_error_response("30", "SERVICE_KEY_IS_NOT_REGISTERED_ERROR")
            ),
        )
        with pytest.raises(AuthError) as exc_info:
            client.get(TEST_URL)
        assert exc_info.value.code == "30"
        client.close()

    def test_no_data_suppressed_by_default(self):
        client = _TestClient(
            "key",
            lambda request: _json_response(request, make_error_response("03", "NODATA_ERROR")),
        )

        result = client.get(TEST_URL)
        assert result.success is False
        assert result.items == []
        client.close()

    def test_no_data_raises_when_not_suppressed(self):
        client = _TestClient(
            "key",
            lambda request: _json_response(request, make_error_response("03", "NODATA_ERROR")),
        )
        with pytest.raises(NoDataError):
            client.get(TEST_URL, suppress_no_data=False)
        client.close()

    def test_xml_error_raises(self):
        client = _TestClient(
            "key",
            lambda request: _xml_response(
                request,
                make_xml_error("30", "SERVICE_KEY_IS_NOT_REGISTERED_ERROR")
            ),
        )
        with pytest.raises(AuthError):
            client.get(TEST_URL)
        client.close()

    def test_params_not_mutated(self):
        original = {"basDt": "20260213"}
        original_copy = original.copy()

        client = _TestClient("key", lambda request: _json_response(request, make_success_response([])))
        client.get(TEST_URL, original)

        assert original == original_copy
        client.close()


class TestBaseClientGetItems:
    def test_returns_items_list(self):
        items = [{"a": 1}, {"a": 2}]
        client = _TestClient("key", lambda request: _json_response(request, make_success_response(items)))

        result = client.get_items(TEST_URL)
        assert result == items
        client.close()


class TestBaseClientGetAll:
    def test_multi_page_collection(self):
        def handler(request: httpx.Request) -> httpx.Response:
            qs = parse_qs(urlparse(str(request.url)).query)
            page = int(qs.get("pageNo", ["1"])[0])

            if page <= 3:
                items = [{"id": (page - 1) * 2 + i} for i in range(2)]
                body = make_success_response(items, total_count=6, page_no=page, num_of_rows=2)
            else:
                body = make_success_response([], total_count=6)
            return httpx.Response(200, text=json.dumps(body), request=request)

        client = _TestClient("key", handler)
        result = client.get_all(TEST_URL, num_of_rows=2)
        assert len(result) == 6
        client.close()


class TestBaseClientResolveUrl:
    def test_absolute_url(self):
        client = _TestClient("key", lambda request: _json_response(request, make_success_response([])))
        assert client._resolve_url("http://example.com/api") == "http://example.com/api"
        client.close()

    def test_relative_with_base_url(self):
        client = _TestClient(
            "key",
            lambda request: _json_response(request, make_success_response([])),
            base_url="http://example.com/svc",
        )
        assert client._resolve_url("getData") == "http://example.com/svc/getData"
        client.close()

    def test_relative_without_base_url_raises(self):
        client = _TestClient("key", lambda request: _json_response(request, make_success_response([])))
        with pytest.raises(ValueError):
            client._resolve_url("getData")
        client.close()


class TestAsyncBaseClient:
    def test_get_items(self):
        async def run():
            client = _AsyncTestClient(
                "key",
                lambda request: _json_response(request, make_success_response([{"id": 1}])),
            )
            try:
                result = await client.get_items(TEST_URL)
                assert result == [{"id": 1}]
            finally:
                await client.aclose()

        asyncio.run(run())

    def test_iter_all(self):
        async def run():
            def handler(request: httpx.Request) -> httpx.Response:
                qs = parse_qs(urlparse(str(request.url)).query)
                page = int(qs.get("pageNo", ["1"])[0])
                items = [{"id": page}] if page <= 2 else []
                return _json_response(
                    request,
                    make_success_response(items, total_count=2, page_no=page, num_of_rows=1),
                )

            client = _AsyncTestClient("key", handler)
            try:
                result = [item async for item in client.iter_all(TEST_URL, num_of_rows=1)]
                assert result == [{"id": 1}, {"id": 2}]
            finally:
                await client.aclose()

        asyncio.run(run())
