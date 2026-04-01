"""StockClient 테스트."""

from __future__ import annotations

import asyncio

import httpx

from pub_api_client.services.stock import AsyncStockClient, StockClient
from tests.conftest import make_success_response


BASE = "http://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService"


class _TestStockClient(StockClient):
    def __init__(self, service_key: str, handler):
        self._handler = handler
        super().__init__(service_key)

    def _build_session(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handler))


class _AsyncTestStockClient(AsyncStockClient):
    def __init__(self, service_key: str, handler):
        self._handler = handler
        super().__init__(service_key)

    def _build_session(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self._handler))


class TestStockClient:
    def test_get_stock_prices(self):
        items = [{"basDt": "20260213", "itmsNm": "삼성전자", "clpr": "85000"}]
        client = _TestStockClient(
            "test_key",
            lambda request: httpx.Response(200, json=make_success_response(items), request=request),
        )

        result = client.get_stock_prices(bas_dt="20260213")
        assert len(result) == 1
        assert result[0]["itmsNm"] == "삼성전자"
        client.close()

    def test_get_securities_prices(self):
        items = [{"basDt": "20260213", "itmsNm": "테스트수익증권"}]
        client = _TestStockClient(
            "test_key",
            lambda request: httpx.Response(200, json=make_success_response(items), request=request),
        )

        result = client.get_securities_prices(basDt="20260213")
        assert len(result) == 1
        client.close()

    def test_iter_stock_prices(self):
        items = [{"basDt": "20260213", "itmsNm": f"종목{i}"} for i in range(3)]
        client = _TestStockClient(
            "test_key",
            lambda request: httpx.Response(
                200,
                json=make_success_response(items, total_count=3),
                request=request,
            ),
        )

        result = list(client.iter_stock_prices(basDt="20260213"))
        assert len(result) == 3
        client.close()

    def test_async_get_stock_prices(self):
        async def run():
            items = [{"basDt": "20260213", "itmsNm": "삼성전자", "clpr": "85000"}]
            client = _AsyncTestStockClient(
                "test_key",
                lambda request: httpx.Response(200, json=make_success_response(items), request=request),
            )
            try:
                result = await client.get_stock_prices(bas_dt="20260213")
                assert len(result) == 1
                assert result[0]["itmsNm"] == "삼성전자"
            finally:
                await client.aclose()

        asyncio.run(run())
