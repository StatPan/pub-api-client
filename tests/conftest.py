"""공통 테스트 응답 팩토리."""

from __future__ import annotations

from typing import Any


def make_success_response(
    items: list[dict[str, Any]],
    total_count: int | None = None,
    page_no: int = 1,
    num_of_rows: int | None = None,
) -> dict:
    """표준 data.go.kr 성공 응답 body를 생성."""
    if total_count is None:
        total_count = len(items)
    if num_of_rows is None:
        num_of_rows = len(items)
    return {
        "response": {
            "header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."},
            "body": {
                "items": {"item": items},
                "totalCount": total_count,
                "pageNo": page_no,
                "numOfRows": num_of_rows,
            },
        }
    }


def make_error_response(code: str, message: str) -> dict:
    """표준 data.go.kr 에러 응답 body를 생성."""
    return {
        "response": {
            "header": {"resultCode": code, "resultMsg": message},
            "body": {},
        }
    }


def make_xml_error(code: str, message: str) -> str:
    """게이트웨이 XML 에러 응답을 생성."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<OpenAPI_ServiceResponse>
    <cmmMsgHeader>
        <errMsg>{message}</errMsg>
        <returnAuthMsg>{message}</returnAuthMsg>
        <returnReasonCode>{code}</returnReasonCode>
    </cmmMsgHeader>
</OpenAPI_ServiceResponse>"""
