"""response 모듈 테스트."""

from __future__ import annotations

import json

import httpx
import pytest

from pub_api_client.core.errors import ResponseParseError
from pub_api_client.core.response import parse_response
from tests.conftest import make_error_response, make_success_response, make_xml_error


def _make_http_response(body: dict | str, content_type: str = "application/json") -> httpx.Response:
    if isinstance(body, dict):
        return httpx.Response(
            200,
            text=json.dumps(body),
            headers={"Content-Type": content_type},
        )
    return httpx.Response(200, text=body, headers={"Content-Type": content_type})


class TestParseJsonResponse:
    def test_standard_success(self):
        items = [{"basDt": "20260213", "itmsNm": "삼성전자", "clpr": "85000"}]
        body = make_success_response(items, total_count=1)
        resp = _make_http_response(body)

        result = parse_response(resp)
        assert result.success is True
        assert result.result_code == "00"
        assert len(result.items) == 1
        assert result.items[0]["itmsNm"] == "삼성전자"
        assert result.total_count == 1

    def test_multiple_items(self):
        items = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
        body = make_success_response(items, total_count=100, page_no=1, num_of_rows=3)
        resp = _make_http_response(body)

        result = parse_response(resp)
        assert len(result.items) == 3
        assert result.total_count == 100
        assert result.page_no == 1
        assert result.num_of_rows == 3

    def test_single_item_as_dict(self):
        body = {
            "response": {
                "header": {"resultCode": "00", "resultMsg": "OK"},
                "body": {
                    "items": {"item": {"basDt": "20260213", "itmsNm": "삼성전자"}},
                    "totalCount": 1,
                },
            }
        }
        resp = _make_http_response(body)
        result = parse_response(resp)
        assert len(result.items) == 1
        assert result.items[0]["itmsNm"] == "삼성전자"

    def test_empty_items(self):
        body = make_success_response([], total_count=0)
        resp = _make_http_response(body)
        result = parse_response(resp)
        assert result.success is True
        assert result.items == []

    def test_error_response(self):
        body = make_error_response("30", "SERVICE_KEY_IS_NOT_REGISTERED_ERROR")
        resp = _make_http_response(body)
        result = parse_response(resp)
        assert result.success is False
        assert result.result_code == "30"

    def test_result_code_0000(self):
        body = {
            "response": {
                "header": {"resultCode": "0000", "resultMsg": "OK"},
                "body": {"items": {"item": []}, "totalCount": 0},
            }
        }
        resp = _make_http_response(body)
        result = parse_response(resp)
        assert result.success is True


class TestParseXmlResponse:
    def test_gateway_xml_error(self):
        xml = make_xml_error("30", "SERVICE_KEY_IS_NOT_REGISTERED_ERROR")
        resp = _make_http_response(xml, content_type="text/xml")
        result = parse_response(resp)
        assert result.success is False
        assert result.result_code == "30"
        assert "NOT_REGISTERED" in result.result_message

    def test_standard_xml_response(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <response>
            <header>
                <resultCode>00</resultCode>
                <resultMsg>NORMAL SERVICE.</resultMsg>
            </header>
        </response>"""
        resp = _make_http_response(xml, content_type="text/xml")
        result = parse_response(resp)
        assert result.success is True
        assert result.result_code == "00"


class TestEdgeCases:
    def test_empty_body(self):
        resp = _make_http_response("", content_type="application/json")
        result = parse_response(resp)
        assert result.success is False

    def test_unparseable_response(self):
        resp = _make_http_response("this is not json or xml", content_type="text/plain")
        with pytest.raises(ResponseParseError):
            parse_response(resp)
