"""금융위원회 주식시세정보 API 클라이언트.

API ID: 15094808
Host: apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService
오퍼레이션: 4개 (주식시세, 수익증권시세, 신주인수권증권시세, 신주인수권증서시세)
"""

from __future__ import annotations

from typing import Any, Iterator

from pub_api_client.core.base import AsyncBaseClient, BaseClient


def _compact(**kwargs: Any) -> dict[str, Any]:
    """None이 아닌 값만 포함하는 dict를 반환."""
    return {k: v for k, v in kwargs.items() if v is not None}


class StockClient(BaseClient):
    """금융위원회 주식시세정보 (GetStockSecuritiesInfoService)"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="http://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService",
            **kwargs,
        )

    # --- 주식시세 (getStockPriceInfo) ---

    def get_stock_prices(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        srtn_cd: str | None = None,
        isin_cd: str | None = None,
        mrkt_cls: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """주식시세 조회 (단일 페이지)."""
        params = _compact(
            basDt=bas_dt, beginBasDt=begin_bas_dt, endBasDt=end_bas_dt,
            itmsNm=itms_nm, likeItmsNm=like_itms_nm, likeSrtnCd=srtn_cd,
            isinCd=isin_cd, mrktCls=mrkt_cls,
            numOfRows=num_of_rows, pageNo=page_no, **kwargs,
        )
        return self.get_items("getStockPriceInfo", params)

    def iter_stock_prices(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """주식시세 전체 페이지 순회."""
        params = _compact(**kwargs)
        return self.iter_all("getStockPriceInfo", params)

    # --- 수익증권시세 (getSecuritiesPriceInfo) ---

    def get_securities_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        """수익증권시세 조회 (단일 페이지)."""
        return self.get_items("getSecuritiesPriceInfo", _compact(**kwargs))

    def iter_securities_prices(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """수익증권시세 전체 페이지 순회."""
        return self.iter_all("getSecuritiesPriceInfo", _compact(**kwargs))

    # --- 신주인수권증권시세 (getPreemptiveRightSecuritiesPriceInfo) ---

    def get_preemptive_right_securities_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        """신주인수권증권시세 조회 (단일 페이지)."""
        return self.get_items("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))

    def iter_preemptive_right_securities_prices(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """신주인수권증권시세 전체 페이지 순회."""
        return self.iter_all("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))

    # --- 신주인수권증서시세 (getPreemptiveRightCertificatePriceInfo) ---

    def get_preemptive_right_certificate_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        """신주인수권증서시세 조회 (단일 페이지)."""
        return self.get_items("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))

    def iter_preemptive_right_certificate_prices(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """신주인수권증서시세 전체 페이지 순회."""
        return self.iter_all("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))


class AsyncStockClient(AsyncBaseClient):
    """금융위원회 주식시세정보 비동기 클라이언트."""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="http://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService",
            **kwargs,
        )

    async def get_stock_prices(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        srtn_cd: str | None = None,
        isin_cd: str | None = None,
        mrkt_cls: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params = _compact(
            basDt=bas_dt, beginBasDt=begin_bas_dt, endBasDt=end_bas_dt,
            itmsNm=itms_nm, likeItmsNm=like_itms_nm, likeSrtnCd=srtn_cd,
            isinCd=isin_cd, mrktCls=mrkt_cls,
            numOfRows=num_of_rows, pageNo=page_no, **kwargs,
        )
        return await self.get_items("getStockPriceInfo", params)

    def iter_stock_prices(self, **kwargs: Any):
        return self.iter_all("getStockPriceInfo", _compact(**kwargs))

    async def get_securities_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        return await self.get_items("getSecuritiesPriceInfo", _compact(**kwargs))

    def iter_securities_prices(self, **kwargs: Any):
        return self.iter_all("getSecuritiesPriceInfo", _compact(**kwargs))

    async def get_preemptive_right_securities_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        return await self.get_items("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))

    def iter_preemptive_right_securities_prices(self, **kwargs: Any):
        return self.iter_all("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))

    async def get_preemptive_right_certificate_prices(self, **kwargs: Any) -> list[dict[str, Any]]:
        return await self.get_items("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))

    def iter_preemptive_right_certificate_prices(self, **kwargs: Any):
        return self.iter_all("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))
