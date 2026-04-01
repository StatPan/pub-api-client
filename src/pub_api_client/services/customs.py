"""관세청 품목별 수출입실적 API 클라이언트.

API ID: 15100475
Host: apis.data.go.kr/1220000/Itemtrade
"""

from __future__ import annotations

from typing import Any, Iterator

from pub_api_client.core.base import AsyncBaseClient, BaseClient


# DB 스키마와 일치시키기 위한 컬럼명 매핑
_COLUMN_MAP = {
    "balPayments": "bal_payments",
    "expDlr": "exp_dlr",
    "expWgt": "exp_wgt",
    "hsCode": "hs_code",
    "impDlr": "imp_dlr",
    "impWgt": "imp_wgt",
    "statKor": "stat_kor",
    "year": "period",
}


def _normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    """API 응답 필드명을 snake_case로 변환."""
    return {_COLUMN_MAP.get(k, k): v for k, v in item.items()}


class CustomsClient(BaseClient):
    """관세청 품목별 수출입실적 (Itemtrade)"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="http://apis.data.go.kr/1220000/Itemtrade",
            **kwargs,
        )

    def get_item_trade(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
    ) -> list[dict[str, Any]]:
        """품목별 수출입실적 조회 (단일 페이지, 컬럼명 정규화)."""
        params: dict[str, Any] = {
            "strtYymm": start_yymm,
            "endYymm": end_yymm,
            "numOfRows": num_of_rows,
            "pageNo": page_no,
        }
        if hs_code is not None:
            params["hsSgn"] = hs_code

        items = self.get_items("getItemtradeList", params)
        return [_normalize_item(item) for item in items]

    def get_item_trade_raw(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """품목별 수출입실적 조회 (원본 필드명 그대로)."""
        params: dict[str, Any] = {"strtYymm": start_yymm, "endYymm": end_yymm, **kwargs}
        if hs_code is not None:
            params["hsSgn"] = hs_code
        return self.get_items("getItemtradeList", params)

    def iter_item_trade(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        **kwargs: Any,
    ) -> Iterator[dict[str, Any]]:
        """품목별 수출입실적 전체 페이지 순회 (컬럼명 정규화)."""
        params: dict[str, Any] = {"strtYymm": start_yymm, "endYymm": end_yymm, **kwargs}
        if hs_code is not None:
            params["hsSgn"] = hs_code
        for item in self.iter_all("getItemtradeList", params):
            yield _normalize_item(item)


class AsyncCustomsClient(AsyncBaseClient):
    """관세청 품목별 수출입실적 비동기 클라이언트."""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="http://apis.data.go.kr/1220000/Itemtrade",
            **kwargs,
        )

    async def get_item_trade(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "strtYymm": start_yymm,
            "endYymm": end_yymm,
            "numOfRows": num_of_rows,
            "pageNo": page_no,
        }
        if hs_code is not None:
            params["hsSgn"] = hs_code

        items = await self.get_items("getItemtradeList", params)
        return [_normalize_item(item) for item in items]

    async def get_item_trade_raw(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"strtYymm": start_yymm, "endYymm": end_yymm, **kwargs}
        if hs_code is not None:
            params["hsSgn"] = hs_code
        return await self.get_items("getItemtradeList", params)

    async def iter_item_trade(
        self,
        start_yymm: int,
        end_yymm: int,
        hs_code: int | None = None,
        **kwargs: Any,
    ):
        params: dict[str, Any] = {"strtYymm": start_yymm, "endYymm": end_yymm, **kwargs}
        if hs_code is not None:
            params["hsSgn"] = hs_code
        async for item in self.iter_all("getItemtradeList", params):
            yield _normalize_item(item)
