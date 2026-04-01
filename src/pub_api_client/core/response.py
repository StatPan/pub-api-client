"""공공데이터포털 API 응답 파싱.

표준 JSON 응답 구조:
    response > header (resultCode, resultMsg)
             > body   (items > item, totalCount, pageNo, numOfRows)

게이트웨이가 JSON 요청에 XML 에러를 반환하는 경우도 처리한다.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from collections.abc import Mapping
from typing import Any, Protocol

from pub_api_client.core.errors import ResponseParseError


@dataclass
class ApiResponse:
    """파싱된 API 응답."""

    success: bool
    result_code: str
    result_message: str
    items: list[dict[str, Any]] = field(default_factory=list)
    total_count: int = 0
    page_no: int = 1
    num_of_rows: int = 10
    raw: dict[str, Any] | str | None = None


class ResponseLike(Protocol):
    headers: Mapping[str, str]
    text: str

    def json(self) -> Any: ...


def parse_response(response: ResponseLike) -> ApiResponse:
    """HTTP 응답을 ApiResponse로 변환. JSON 우선, XML fallback."""
    content_type = response.headers.get("Content-Type", "")
    text = response.text.strip()

    if not text:
        return ApiResponse(
            success=False,
            result_code="",
            result_message="Empty response body",
        )

    # JSON 시도
    if "xml" not in content_type.lower():
        try:
            data = response.json()
            return _parse_json(data)
        except (ValueError, KeyError):
            pass

    # XML fallback
    try:
        return _parse_xml(text)
    except (ET.ParseError, ResponseParseError):
        pass

    # JSON 재시도 (Content-Type이 xml이지만 실제 JSON인 경우)
    try:
        data = response.json()
        return _parse_json(data)
    except (ValueError, KeyError):
        pass

    raise ResponseParseError(f"Could not parse response: {text[:200]}")


def _parse_json(data: dict[str, Any]) -> ApiResponse:
    """표준 공공데이터포털 JSON envelope 파싱."""
    # 다양한 루트 구조 대응
    res_root = data.get("response", data)
    header = res_root.get("header", data.get("header", {}))
    body = res_root.get("body", res_root)

    result_code = str(header.get("resultCode", "")).strip()
    result_message = str(header.get("resultMsg", "")).strip()

    success = result_code in ("00", "0", "0000", "")

    # body에서 페이지네이션 메타데이터 추출
    total_count = _int_or(body.get("totalCount"), 0)
    page_no = _int_or(body.get("pageNo"), 1)
    num_of_rows = _int_or(body.get("numOfRows"), 10)

    # items 추출
    items = _extract_items(body)

    return ApiResponse(
        success=success,
        result_code=result_code,
        result_message=result_message,
        items=items,
        total_count=total_count,
        page_no=page_no,
        num_of_rows=num_of_rows,
        raw=data,
    )


def _extract_items(body: dict[str, Any]) -> list[dict[str, Any]]:
    """body에서 아이템 리스트를 추출한다.

    여러 응답 구조를 처리:
    - body.items.item (표준)
    - body.items (리스트 직접)
    - body.item (items 래퍼 없음)
    """
    items_wrapper = body.get("items")

    if items_wrapper is None:
        # items 키가 없는 경우
        item = body.get("item")
        if item is not None:
            return [item] if isinstance(item, dict) else (item if isinstance(item, list) else [])
        return []

    if isinstance(items_wrapper, list):
        return items_wrapper

    if isinstance(items_wrapper, dict):
        item = items_wrapper.get("item", [])
        if isinstance(item, dict):
            return [item]
        if isinstance(item, list):
            return item
        return []

    # items가 빈 문자열인 경우 (데이터 없음)
    return []


def _parse_xml(text: str) -> ApiResponse:
    """XML 에러 응답 파싱.

    게이트웨이 에러 형식:
        <OpenAPI_ServiceResponse>
          <cmmMsgHeader>
            <errMsg>...</errMsg>
            <returnAuthMsg>...</returnAuthMsg>
            <returnReasonCode>30</returnReasonCode>
          </cmmMsgHeader>
        </OpenAPI_ServiceResponse>

    또는 표준 응답:
        <response>
          <header><resultCode>00</resultCode>...</header>
          <body>...</body>
        </response>
    """
    root = ET.fromstring(text)

    # 게이트웨이 에러 구조
    cmm_header = root.find(".//cmmMsgHeader")
    if cmm_header is not None:
        code = (cmm_header.findtext("returnReasonCode") or "").strip()
        msg = (
            cmm_header.findtext("errMsg")
            or cmm_header.findtext("returnAuthMsg")
            or "Unknown XML error"
        ).strip()
        return ApiResponse(
            success=False,
            result_code=code,
            result_message=msg,
            raw=text,
        )

    # 표준 XML 응답 구조
    header = root.find(".//header")
    if header is not None:
        code = (header.findtext("resultCode") or "").strip()
        msg = (header.findtext("resultMsg") or "").strip()
        success = code in ("00", "0", "0000")
        return ApiResponse(
            success=success,
            result_code=code,
            result_message=msg,
            raw=text,
        )

    raise ResponseParseError(f"Unrecognized XML structure: {text[:200]}")


def _int_or(value: Any, default: int) -> int:
    """값을 int로 변환. 실패 시 default 반환."""
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default
