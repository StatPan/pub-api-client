"""국토교통부_아파트 매매 실거래가 자료 API 클라이언트.

API ID: 15126469
Base URL: https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade
오퍼레이션: 1개
- 아파트 매매 실거래가 공개 자료 (getRTMSDataSvcAptTrade)

자동 생성됨 — 직접 수정하지 마세요. tools/codegen.py로 재생성하세요.
"""

from __future__ import annotations

from typing import Any, Iterator

from pub_api_client.core.base import AsyncBaseClient, BaseClient


def _compact(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v is not None}


class RTMSDataSvcAptTradeClient(BaseClient):
    """국토교통부_아파트 매매 실거래가 자료"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade",
            **kwargs,
        )

    # --- 아파트 매매 실거래가 공개 자료 (getRTMSDataSvcAptTrade) ---

    def get_rtms_data_svc_apt_trade(
        self,
        lawd_cd: str | None = None,
        deal_ymd: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """아파트 매매 실거래가 공개 자료
        부동산 거래신고에 관한 법률에 따라 신고된 거래의 실거래 자료를 제공
"""
        params = _compact(
            LAWD_CD=lawd_cd,
            DEAL_YMD=deal_ymd,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return self.get_items("getRTMSDataSvcAptTrade", params)

    def iter_rtms_data_svc_apt_trade(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """아파트 매매 실거래가 공개 자료 — 전체 페이지 순회"""
        return self.iter_all("getRTMSDataSvcAptTrade", _compact(**kwargs))


class AsyncRTMSDataSvcAptTradeClient(AsyncBaseClient):
    """국토교통부_아파트 매매 실거래가 자료 비동기 클라이언트"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade",
            **kwargs,
        )

    async def get_rtms_data_svc_apt_trade(
        self,
        lawd_cd: str | None = None,
        deal_ymd: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """아파트 매매 실거래가 공개 자료
        부동산 거래신고에 관한 법률에 따라 신고된 거래의 실거래 자료를 제공
"""
        params = _compact(
            LAWD_CD=lawd_cd,
            DEAL_YMD=deal_ymd,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return await self.get_items("getRTMSDataSvcAptTrade", params)

    def iter_rtms_data_svc_apt_trade(self, **kwargs: Any):
        """아파트 매매 실거래가 공개 자료 — 전체 페이지 순회"""
        return self.iter_all("getRTMSDataSvcAptTrade", _compact(**kwargs))
