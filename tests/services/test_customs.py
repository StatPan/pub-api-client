"""CustomsClient 테스트."""

from __future__ import annotations

import asyncio

import httpx

from pub_api_client.services.customs import AsyncCustomsClient, CustomsClient
from tests.conftest import make_success_response


BASE = "http://apis.data.go.kr/1220000/Itemtrade"


class _TestCustomsClient(CustomsClient):
    def __init__(self, service_key: str, handler):
        self._handler = handler
        super().__init__(service_key)

    def _build_session(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handler))


class _AsyncTestCustomsClient(AsyncCustomsClient):
    def __init__(self, service_key: str, handler):
        self._handler = handler
        super().__init__(service_key)

    def _build_session(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self._handler))


class TestCustomsClient:
    def test_get_item_trade_normalizes_columns(self):
        items = [
            {
                "balPayments": "1000",
                "expDlr": "500",
                "expWgt": "200",
                "hsCode": "8542",
                "impDlr": "300",
                "impWgt": "100",
                "statKor": "한국",
                "year": "202401",
            }
        ]
        client = _TestCustomsClient(
            "test_key",
            lambda request: httpx.Response(200, json=make_success_response(items), request=request),
        )

        result = client.get_item_trade(start_yymm=202401, end_yymm=202401)
        assert len(result) == 1
        item = result[0]
        assert item["bal_payments"] == "1000"
        assert item["hs_code"] == "8542"
        assert item["period"] == "202401"
        assert "balPayments" not in item
        assert "year" not in item
        client.close()

    def test_get_item_trade_raw(self):
        items = [{"balPayments": "1000", "hsCode": "8542"}]
        client = _TestCustomsClient(
            "test_key",
            lambda request: httpx.Response(200, json=make_success_response(items), request=request),
        )

        result = client.get_item_trade_raw(start_yymm=202401, end_yymm=202401)
        assert result[0]["balPayments"] == "1000"
        client.close()

    def test_get_item_trade_with_hs_code(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            return httpx.Response(200, json=make_success_response([]), request=request)

        client = _TestCustomsClient("test_key", handler)
        client.get_item_trade(start_yymm=202401, end_yymm=202412, hs_code=8542)

        assert "hsSgn=8542" in seen["url"]
        client.close()

    def test_async_get_item_trade(self):
        async def run():
            items = [{"balPayments": "1000", "hsCode": "8542", "year": "202401"}]
            client = _AsyncTestCustomsClient(
                "test_key",
                lambda request: httpx.Response(200, json=make_success_response(items), request=request),
            )
            try:
                result = await client.get_item_trade(start_yymm=202401, end_yymm=202401)
                assert result[0]["bal_payments"] == "1000"
            finally:
                await client.aclose()

        asyncio.run(run())
