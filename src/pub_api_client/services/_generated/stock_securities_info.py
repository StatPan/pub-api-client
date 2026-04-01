"""금융위원회_주식시세정보 API 클라이언트.

API ID: 15094808
Base URL: https://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService
오퍼레이션: 4개
- 주식시세 (getStockPriceInfo)
- 신주인수권증서시세 (getPreemptiveRightCertificatePriceInfo)
- 수익증권시세 (getSecuritiesPriceInfo)
- 신주인수권증권시세 (getPreemptiveRightSecuritiesPriceInfo)

자동 생성됨 — 직접 수정하지 마세요. tools/codegen.py로 재생성하세요.
"""

from __future__ import annotations

from typing import Any, Iterator

from pub_api_client.core.base import AsyncBaseClient, BaseClient


def _compact(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v is not None}


class StockSecuritiesInfoClient(BaseClient):
    """금융위원회_주식시세정보"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="https://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService",
            **kwargs,
        )

    # --- 주식시세 (getStockPriceInfo) ---

    def get_stock_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_cls: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_lstg_st_cnt: str | None = None,
        end_lstg_st_cnt: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """주식시세
        KRX에 상장된 주식의 시세 정보를 제공
"""
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCls=mrkt_cls,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginLstgStCnt=begin_lstg_st_cnt,
            endLstgStCnt=end_lstg_st_cnt,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return self.get_items("getStockPriceInfo", params)

    def iter_stock_price_info(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """주식시세 — 전체 페이지 순회"""
        return self.iter_all("getStockPriceInfo", _compact(**kwargs))

    # --- 신주인수권증서시세 (getPreemptiveRightCertificatePriceInfo) ---

    def get_preemptive_right_certificate_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_ctg: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        like_pur_rgt_scrt_itms_cd: str | None = None,
        pur_rgt_scrt_itms_nm: str | None = None,
        like_pur_rgt_scrt_itms_nm: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """신주인수권증서시세
        KRX에 상장된 신주인수권증서시세 정보를 제공
"""
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCtg=mrkt_ctg,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            likePurRgtScrtItmsCd=like_pur_rgt_scrt_itms_cd,
            purRgtScrtItmsNm=pur_rgt_scrt_itms_nm,
            likePurRgtScrtItmsNm=like_pur_rgt_scrt_itms_nm,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return self.get_items("getPreemptiveRightCertificatePriceInfo", params)

    def iter_preemptive_right_certificate_price_info(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """신주인수권증서시세 — 전체 페이지 순회"""
        return self.iter_all("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))

    # --- 수익증권시세 (getSecuritiesPriceInfo) ---

    def get_securities_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_st_lstg_cnt: str | None = None,
        end_st_lstg_cnt: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """수익증권시세
        KRX에 상장된 수익증권의 시세 정보를 제공
"""
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginStLstgCnt=begin_st_lstg_cnt,
            endStLstgCnt=end_st_lstg_cnt,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return self.get_items("getSecuritiesPriceInfo", params)

    def iter_securities_price_info(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """수익증권시세 — 전체 페이지 순회"""
        return self.iter_all("getSecuritiesPriceInfo", _compact(**kwargs))

    # --- 신주인수권증권시세 (getPreemptiveRightSecuritiesPriceInfo) ---

    def get_preemptive_right_securities_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_ctg: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        begin_lstg_scrt_cnt: str | None = None,
        end_lstg_scrt_cnt: str | None = None,
        like_pur_rgt_scrt_itms_cd: str | None = None,
        pur_rgt_scrt_itms_nm: str | None = None,
        like_pur_rgt_scrt_itms_nm: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """신주인수권증권시세
        KRX에 상장된 신주인수권증권시세 정보를 제공
"""
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCtg=mrkt_ctg,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            beginLstgScrtCnt=begin_lstg_scrt_cnt,
            endLstgScrtCnt=end_lstg_scrt_cnt,
            likePurRgtScrtItmsCd=like_pur_rgt_scrt_itms_cd,
            purRgtScrtItmsNm=pur_rgt_scrt_itms_nm,
            likePurRgtScrtItmsNm=like_pur_rgt_scrt_itms_nm,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return self.get_items("getPreemptiveRightSecuritiesPriceInfo", params)

    def iter_preemptive_right_securities_price_info(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """신주인수권증권시세 — 전체 페이지 순회"""
        return self.iter_all("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))


class AsyncStockSecuritiesInfoClient(AsyncBaseClient):
    """금융위원회_주식시세정보 비동기 클라이언트"""

    def __init__(self, service_key: str, **kwargs: Any):
        super().__init__(
            service_key,
            base_url="https://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService",
            **kwargs,
        )

    async def get_stock_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_cls: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_lstg_st_cnt: str | None = None,
        end_lstg_st_cnt: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCls=mrkt_cls,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginLstgStCnt=begin_lstg_st_cnt,
            endLstgStCnt=end_lstg_st_cnt,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return await self.get_items("getStockPriceInfo", params)

    def iter_stock_price_info(self, **kwargs: Any):
        return self.iter_all("getStockPriceInfo", _compact(**kwargs))

    async def get_preemptive_right_certificate_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_ctg: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        like_pur_rgt_scrt_itms_cd: str | None = None,
        pur_rgt_scrt_itms_nm: str | None = None,
        like_pur_rgt_scrt_itms_nm: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCtg=mrkt_ctg,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            likePurRgtScrtItmsCd=like_pur_rgt_scrt_itms_cd,
            purRgtScrtItmsNm=pur_rgt_scrt_itms_nm,
            likePurRgtScrtItmsNm=like_pur_rgt_scrt_itms_nm,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return await self.get_items("getPreemptiveRightCertificatePriceInfo", params)

    def iter_preemptive_right_certificate_price_info(self, **kwargs: Any):
        return self.iter_all("getPreemptiveRightCertificatePriceInfo", _compact(**kwargs))

    async def get_securities_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_st_lstg_cnt: str | None = None,
        end_st_lstg_cnt: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginStLstgCnt=begin_st_lstg_cnt,
            endStLstgCnt=end_st_lstg_cnt,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return await self.get_items("getSecuritiesPriceInfo", params)

    def iter_securities_price_info(self, **kwargs: Any):
        return self.iter_all("getSecuritiesPriceInfo", _compact(**kwargs))

    async def get_preemptive_right_securities_price_info(
        self,
        bas_dt: str | None = None,
        begin_bas_dt: str | None = None,
        end_bas_dt: str | None = None,
        like_bas_dt: str | None = None,
        like_srtn_cd: str | None = None,
        isin_cd: str | None = None,
        like_isin_cd: str | None = None,
        itms_nm: str | None = None,
        like_itms_nm: str | None = None,
        mrkt_ctg: str | None = None,
        begin_vs: str | None = None,
        end_vs: str | None = None,
        begin_flt_rt: str | None = None,
        end_flt_rt: str | None = None,
        begin_trqu: str | None = None,
        end_trqu: str | None = None,
        begin_tr_prc: str | None = None,
        end_tr_prc: str | None = None,
        begin_mrkt_tot_amt: str | None = None,
        end_mrkt_tot_amt: str | None = None,
        begin_lstg_scrt_cnt: str | None = None,
        end_lstg_scrt_cnt: str | None = None,
        like_pur_rgt_scrt_itms_cd: str | None = None,
        pur_rgt_scrt_itms_nm: str | None = None,
        like_pur_rgt_scrt_itms_nm: str | None = None,
        num_of_rows: int = 100,
        page_no: int = 1,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        params = _compact(
            basDt=bas_dt,
            beginBasDt=begin_bas_dt,
            endBasDt=end_bas_dt,
            likeBasDt=like_bas_dt,
            likeSrtnCd=like_srtn_cd,
            isinCd=isin_cd,
            likeIsinCd=like_isin_cd,
            itmsNm=itms_nm,
            likeItmsNm=like_itms_nm,
            mrktCtg=mrkt_ctg,
            beginVs=begin_vs,
            endVs=end_vs,
            beginFltRt=begin_flt_rt,
            endFltRt=end_flt_rt,
            beginTrqu=begin_trqu,
            endTrqu=end_trqu,
            beginTrPrc=begin_tr_prc,
            endTrPrc=end_tr_prc,
            beginMrktTotAmt=begin_mrkt_tot_amt,
            endMrktTotAmt=end_mrkt_tot_amt,
            beginLstgScrtCnt=begin_lstg_scrt_cnt,
            endLstgScrtCnt=end_lstg_scrt_cnt,
            likePurRgtScrtItmsCd=like_pur_rgt_scrt_itms_cd,
            purRgtScrtItmsNm=pur_rgt_scrt_itms_nm,
            likePurRgtScrtItmsNm=like_pur_rgt_scrt_itms_nm,
            numOfRows=num_of_rows,
            pageNo=page_no,
            **kwargs,
        )
        return await self.get_items("getPreemptiveRightSecuritiesPriceInfo", params)

    def iter_preemptive_right_securities_price_info(self, **kwargs: Any):
        return self.iter_all("getPreemptiveRightSecuritiesPriceInfo", _compact(**kwargs))
