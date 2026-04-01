"""공공데이터포털 API 스펙 스크래퍼.

data.go.kr의 API 상세 페이지에서 스펙을 추출하여 정규화된 JSON으로 저장한다.

두 가지 패턴을 처리:
- 패턴 A: HTML 내 swaggerJson 변수에 Swagger 2.0 JSON이 내장
- 패턴 B: swaggerJson이 비어있고, AJAX로 오퍼레이션별 상세를 로드

사용법:
    python tools/scraper.py 15094808                    # 단일 API
    python tools/scraper.py 15094808 15126469 15073861  # 복수 API
    python tools/scraper.py --list apis.txt             # 파일에서 ID 목록 읽기
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PORTAL_BASE = "https://www.data.go.kr"
DETAIL_PAGE = PORTAL_BASE + "/data/{api_id}/openapi.do"
AJAX_DETAIL = PORTAL_BASE + "/tcs/dss/selectApiDetailFunction.do"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

SPECS_DIR = Path(__file__).resolve().parent.parent / "specs"


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _fetch(url: str, data: bytes | None = None, timeout: int = 20) -> str:
    headers = {**HEADERS}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        headers["X-Requested-With"] = "XMLHttpRequest"
    req = Request(url, data=data, headers=headers)
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def _fetch_page(api_id: str) -> str:
    return _fetch(DETAIL_PAGE.format(api_id=api_id))


def _post_ajax(op_seq: str, detail_pk: str, pub_pk: str) -> str:
    data = urlencode({
        "oprtinSeqNo": op_seq,
        "publicDataDetailPk": detail_pk,
        "publicDataPk": pub_pk,
    }).encode()
    return _fetch(AJAX_DETAIL, data=data)


# ---------------------------------------------------------------------------
# 패턴 A: Swagger JSON 추출
# ---------------------------------------------------------------------------

def _extract_swagger_json(html: str) -> dict[str, Any] | None:
    """HTML에서 swaggerJson backtick literal을 추출."""
    marker = "swaggerJson = `"
    start = html.find(marker)
    if start < 0:
        return None
    start += len(marker)
    end = html.find("`;", start)
    if end < 0:
        return None
    raw = html[start:end].strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _normalize_swagger(spec: dict[str, Any], api_id: str) -> dict[str, Any]:
    """Swagger 2.0 스펙을 정규화된 내부 포맷으로 변환."""
    info = spec.get("info", {})
    host = spec.get("host", "")
    schemes = spec.get("schemes", ["http"])
    base_url = f"{schemes[0]}://{host}" if host else ""

    operations = []
    for path, methods in spec.get("paths", {}).items():
        for method, details in methods.items():
            if method == "parameters":
                continue
            # parameters는 path 레벨 또는 method 레벨
            params = methods.get("parameters", details.get("parameters", []))
            if isinstance(params, list):
                pass
            else:
                params = details.get("parameters", [])

            # 응답 스키마에서 Item definition 찾기
            response_fields = _extract_response_fields(spec, details)

            operations.append({
                "path": path,
                "method": method.upper(),
                "operation_id": details.get("operationId", path.lstrip("/")),
                "summary": details.get("summary", ""),
                "description": details.get("description", ""),
                "parameters": [
                    _normalize_param_swagger(p)
                    for p in params
                    if p.get("name") not in ("serviceKey", "resultType")
                ],
                "response_fields": response_fields,
            })

    return {
        "api_id": api_id,
        "title": info.get("title", ""),
        "description": info.get("description", "").split("\n")[0],
        "base_url": base_url,
        "source": "swagger",
        "operations": operations,
    }


def _normalize_param_swagger(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": p.get("name", ""),
        "name_kr": p.get("description", ""),
        "type": p.get("type", "string"),
        "required": p.get("required", False),
        "description": p.get("description", ""),
    }


def _extract_response_fields(
    spec: dict[str, Any], operation: dict[str, Any]
) -> list[dict[str, Any]]:
    """오퍼레이션의 응답 스키마에서 Item 필드를 추출."""
    definitions = spec.get("definitions", {})
    resp_200 = operation.get("responses", {}).get("200", {})
    schema = resp_200.get("schema", {})
    props = schema.get("properties", {})

    # body -> items -> item 체인을 따라감
    body_ref = _resolve_ref(props.get("body", {}), definitions)
    items_ref = _resolve_ref(body_ref.get("properties", {}).get("items", {}), definitions)
    item_ref = _resolve_ref(items_ref.get("properties", {}).get("item", {}), definitions)

    # item의 properties가 실제 응답 필드
    fields = []
    for name, detail in item_ref.get("properties", {}).items():
        fields.append({
            "name": name,
            "type": detail.get("type", "string"),
            "description": detail.get("description", ""),
        })

    return fields


def _resolve_ref(obj: dict[str, Any], definitions: dict[str, Any]) -> dict[str, Any]:
    """$ref를 따라가서 실제 definition을 반환."""
    ref = obj.get("$ref", "")
    if ref.startswith("#/definitions/"):
        def_name = ref.split("/")[-1]
        return definitions.get(def_name, {})
    return obj


# ---------------------------------------------------------------------------
# 패턴 B: AJAX 기반 오퍼레이션 상세 수집
# ---------------------------------------------------------------------------

def _extract_operations_from_select(html: str) -> list[tuple[str, str]]:
    """<select id="open_api_detail_select">에서 오퍼레이션 목록 추출."""
    # 여러 select가 있을 수 있으므로 해당 ID의 select만 찾기
    pattern = r'<select\s+id="open_api_detail_select"[^>]*>(.*?)</select>'
    match = re.search(pattern, html, re.DOTALL)
    if not match:
        return []
    options_html = match.group(1)
    return re.findall(
        r'<option\s+value="([^"]*)"[^>]*>\s*(.*?)\s*</option>',
        options_html,
        re.DOTALL,
    )


def _extract_hidden_field(html: str, field_id: str) -> str:
    """hidden input의 value를 추출."""
    pattern = rf'id="{field_id}"[^>]*value="([^"]*)"'
    match = re.search(pattern, html)
    return match.group(1) if match else ""


def _extract_meta_info(html: str) -> dict[str, str]:
    """페이지 메타 정보에서 API 제목/설명 추출."""
    title_match = re.search(r'property="og:title"\s+content="([^"]*)"', html)
    desc_match = re.search(r'property="og:description"\s+content="([^"]*)"', html)
    if not title_match:
        title_match = re.search(r'name="title"[^>]*content="([^"]*)"', html)
    return {
        "title": title_match.group(1).strip() if title_match else "",
        "description": (desc_match.group(1).strip().split("\n")[0]
                        if desc_match else ""),
    }


def _parse_ajax_detail(detail_html: str) -> dict[str, Any]:
    """AJAX 응답 HTML에서 오퍼레이션 상세를 파싱."""
    # endpoint URL
    urls = re.findall(r"http://apis\.data\.go\.kr/[^\s<\"']+", detail_html)
    endpoint_url = urls[0] if urls else ""

    # 서비스 URL (base) — 여러 패턴 시도
    base_url = ""
    svc_match = re.search(r"서비스\s*URL.*?<td[^>]*>(.*?)</td>", detail_html, re.DOTALL)
    if svc_match:
        svc_text = re.sub(r"<[^>]+>", "", svc_match.group(1)).strip()
        if svc_text.startswith("http"):
            base_url = svc_text

    # base_url이 없으면 endpoint에서 마지막 경로 세그먼트 제거로 추론
    if not base_url and endpoint_url:
        base_url = endpoint_url.rsplit("/", 1)[0]

    path = endpoint_url.replace(base_url, "") if base_url and endpoint_url else ""

    # 요청 파라미터 (data 속성 기반)
    parameters = []
    param_rows = re.findall(
        r'data-paramtr-kor-nm="([^"]*)".*?'
        r'data-paramtr-nm="([^"]*)".*?'
        r'data-paramtr-size="([^"]*)".*?'
        r'data-paramtr-division="([^"]*)".*?'
        r'data-paramtr-bass-value="([^"]*)".*?'
        r'data-paramtr-dc="([^"]*)"',
        detail_html,
        re.DOTALL,
    )
    for kor, eng, size, division, sample, desc in param_rows:
        if eng in ("serviceKey", "resultType", "returnType"):
            continue
        parameters.append({
            "name": eng,
            "name_kr": kor,
            "type": "string",
            "required": division == "필",
            "description": desc,
            "sample": sample,
        })

    # 응답 필드 (출력결과 섹션)
    response_fields = []
    resp_start = detail_html.find("출력결과")
    if resp_start >= 0:
        resp_html = detail_html[resp_start:]
        # data 속성이 있는 경우
        resp_rows = re.findall(
            r'data-paramtr-kor-nm="([^"]*)".*?'
            r'data-paramtr-nm="([^"]*)".*?'
            r'data-paramtr-dc="([^"]*)"',
            resp_html,
            re.DOTALL,
        )
        if resp_rows:
            for kor, eng, desc in resp_rows:
                response_fields.append({
                    "name": eng, "type": "string", "description": desc,
                })
        else:
            # data 속성이 없는 경우 일반 <td> 파싱
            rows = re.findall(r"<tr[^>]*>(.*?)</tr>", resp_html, re.DOTALL)
            for row in rows:
                cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
                cells = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
                if len(cells) >= 2 and cells[1] and cells[1] != cells[0]:
                    # 항목명(국문), 항목명(영문), ... 항목설명
                    response_fields.append({
                        "name": cells[1],
                        "type": "string",
                        "description": cells[-1] if len(cells) >= 3 else "",
                    })

    # description (첫 줄)
    desc_match = re.search(r"<h4[^>]*class=\"tit\"[^>]*>(.*?)</h4>", detail_html, re.DOTALL)
    summary = ""
    if desc_match:
        summary = re.sub(r"<[^>]+>", "", desc_match.group(1)).strip()

    return {
        "endpoint_url": endpoint_url,
        "base_url": base_url,
        "path": path,
        "summary": summary,
        "parameters": parameters,
        "response_fields": response_fields,
    }


def _scrape_pattern_b(
    html: str, api_id: str, delay: float = 0.3
) -> dict[str, Any]:
    """패턴 B: AJAX 기반으로 각 오퍼레이션의 상세를 수집."""
    meta = _extract_meta_info(html)
    ops_list = _extract_operations_from_select(html)
    detail_pk = _extract_hidden_field(html, "publicDataDetailPk")
    pub_pk = _extract_hidden_field(html, "publicDataPk") or api_id

    if not ops_list:
        print(f"  [WARN] No operations found in select dropdown", file=sys.stderr)
        return {
            "api_id": api_id,
            "title": meta["title"],
            "description": meta["description"],
            "base_url": "",
            "source": "ajax",
            "operations": [],
        }

    operations = []
    base_url = ""

    for op_seq, op_name in ops_list:
        op_name = op_name.strip()
        print(f"  Fetching operation: {op_name} (seq={op_seq})")
        try:
            detail_html = _post_ajax(op_seq, detail_pk, pub_pk)
            parsed = _parse_ajax_detail(detail_html)

            if not base_url and parsed["base_url"]:
                base_url = parsed["base_url"]

            operations.append({
                "path": parsed["path"] or f"/{op_name}",
                "method": "GET",
                "operation_id": parsed["path"].lstrip("/") if parsed["path"] else op_name,
                "summary": parsed["summary"] or op_name,
                "description": parsed["summary"] or op_name,
                "parameters": parsed["parameters"],
                "response_fields": parsed["response_fields"],
            })
        except Exception as e:
            print(f"  [ERROR] Failed to fetch {op_name}: {e}", file=sys.stderr)

        if delay > 0:
            time.sleep(delay)

    return {
        "api_id": api_id,
        "title": meta["title"],
        "description": meta["description"],
        "base_url": base_url,
        "source": "ajax",
        "operations": operations,
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def scrape_api_spec(api_id: str, delay: float = 0.3) -> dict[str, Any]:
    """API ID로 스펙을 스크래핑하여 정규화된 dict를 반환."""
    print(f"Scraping API {api_id}...")
    html = _fetch_page(api_id)

    # 패턴 A 시도
    swagger = _extract_swagger_json(html)
    if swagger:
        print(f"  Pattern A: Swagger JSON found")
        return _normalize_swagger(swagger, api_id)

    # 패턴 B
    print(f"  Pattern B: AJAX-based detail loading")
    return _scrape_pattern_b(html, api_id, delay=delay)


def scrape_and_save(api_id: str, output_dir: Path | None = None, delay: float = 0.3) -> Path:
    """API 스펙을 스크래핑하고 JSON 파일로 저장."""
    spec = scrape_api_spec(api_id, delay=delay)

    out_dir = output_dir or SPECS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / f"{api_id}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)

    op_count = len(spec.get("operations", []))
    print(f"  Saved: {out_path} ({op_count} operations)")
    return out_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Scrape data.go.kr API specs")
    parser.add_argument("api_ids", nargs="*", help="API IDs to scrape")
    parser.add_argument("--list", "-l", dest="list_file", help="File with API IDs (one per line)")
    parser.add_argument("--output", "-o", default=None, help="Output directory")
    parser.add_argument("--delay", "-d", type=float, default=0.5, help="Delay between requests")
    args = parser.parse_args()

    api_ids = list(args.api_ids)
    if args.list_file:
        with open(args.list_file) as f:
            api_ids.extend(line.strip() for line in f if line.strip() and not line.startswith("#"))

    if not api_ids:
        parser.error("No API IDs provided")

    output_dir = Path(args.output) if args.output else None

    for api_id in api_ids:
        try:
            scrape_and_save(api_id, output_dir=output_dir, delay=args.delay)
        except Exception as e:
            print(f"  [FATAL] {api_id}: {e}", file=sys.stderr)

        if len(api_ids) > 1:
            time.sleep(args.delay)


if __name__ == "__main__":
    main()
