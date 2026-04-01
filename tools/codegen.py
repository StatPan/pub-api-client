"""공공데이터포털 API 스펙으로부터 Python 서비스 클라이언트를 생성.

specs/*.json → src/pub_api_client/services/_generated/*.py

사용법:
    python tools/codegen.py specs/15094808.json
    python tools/codegen.py specs/*.json
    python tools/codegen.py --all          # specs/ 디렉토리 전체
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from jinja2 import Environment, FileSystemLoader
except ImportError:
    print("jinja2 required: pip install jinja2", file=sys.stderr)
    sys.exit(1)

TOOLS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TOOLS_DIR.parent
SPECS_DIR = PROJECT_ROOT / "specs"
GENERATED_DIR = PROJECT_ROOT / "src" / "pub_api_client" / "services" / "_generated"
TEMPLATES_DIR = TOOLS_DIR / "templates"


# ---------------------------------------------------------------------------
# Naming utilities
# ---------------------------------------------------------------------------

def _camel_to_snake(name: str) -> str:
    """camelCase → snake_case 변환."""
    # 연속 대문자 처리 (e.g., HTMLParser → html_parser)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower()


def _to_class_name(title: str, base_url: str = "") -> str:
    """API 제목/base_url로부터 클래스명 생성.

    base_url 'apis.data.go.kr/.../GetStockSecuritiesInfoService'
        → 'StockSecuritiesInfoClient'
    """
    # base_url에서 서비스명 추출 시도 (가장 신뢰성 높음)
    if base_url:
        last_segment = base_url.rstrip("/").rsplit("/", 1)[-1]
        sanitized = _sanitize_class_name(last_segment)
        if sanitized and not sanitized.startswith("Api"):
            return sanitized + "Client"

    return _sanitize_class_name(title) + "Client"


def _sanitize_class_name(title: str) -> str:
    """제목에서 PascalCase 클래스명 추출."""
    # 영문만 남기기
    ascii_parts = re.findall(r"[A-Za-z]+", title)
    if ascii_parts:
        combined = "".join(ascii_parts)
        # Get/Service 등 접두사/접미사 제거
        combined = re.sub(r"^Get", "", combined)
        combined = re.sub(r"Service$", "", combined)
        if combined:
            return combined[0].upper() + combined[1:]

    # 한글 제목 기반 (마지막 언더스코어 이후 부분 사용)
    if "_" in title:
        suffix = title.rsplit("_", 1)[-1]
    else:
        suffix = title
    # 한글을 영문으로 변환할 수 없으므로 해시 기반
    return f"Api{abs(hash(suffix)) % 100000}"


def _to_module_name(spec: dict[str, Any]) -> str:
    """스펙으로부터 모듈 파일명 생성."""
    # base_url에서 서비스명 추출
    base_url = spec.get("base_url", "")
    if base_url:
        last_segment = base_url.rstrip("/").rsplit("/", 1)[-1]
        snake = _camel_to_snake(last_segment)
        # Get 접두사, Service 접미사 제거
        snake = re.sub(r"^get_", "", snake)
        snake = re.sub(r"_service$", "", snake)
        if snake:
            return snake

    # fallback: api_id
    return f"api_{spec['api_id']}"


def _operation_method_name(operation_id: str) -> str:
    """오퍼레이션 ID로부터 메서드명 생성.

    'getStockPriceInfo' → 'stock_price_info'
    'getMsrstnAcctoRltmMesureDnsty' → 'msrstn_accto_rltm_mesure_dnsty'
    """
    snake = _camel_to_snake(operation_id)
    # get_ 접두사 제거
    snake = re.sub(r"^get_", "", snake)
    return snake


def _param_py_type(param: dict[str, Any]) -> str:
    """파라미터의 Python 타입 힌트."""
    t = param.get("type", "string")
    if t == "integer":
        return "int | None"
    return "str | None"


# ---------------------------------------------------------------------------
# Spec preprocessing
# ---------------------------------------------------------------------------

# 공통 파라미터 (코드젠에서 제외 — BaseClient가 처리)
COMMON_PARAMS = {"serviceKey", "resultType", "returnType", "numOfRows", "pageNo"}


def _preprocess_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """코드젠을 위해 스펙을 전처리."""
    processed_ops = []
    for op in spec.get("operations", []):
        params_filtered = [
            {
                **p,
                "snake": _camel_to_snake(p["name"]),
                "py_type": _param_py_type(p),
            }
            for p in op.get("parameters", [])
            if p["name"] not in COMMON_PARAMS
        ]

        processed_ops.append({
            **op,
            "method_name": _operation_method_name(op.get("operation_id", "")),
            "params_filtered": params_filtered,
        })

    return {**spec, "operations": processed_ops}


# ---------------------------------------------------------------------------
# Code generation
# ---------------------------------------------------------------------------

def generate_client(spec_path: Path, output_dir: Path | None = None) -> Path:
    """스펙 JSON으로부터 Python 서비스 클라이언트를 생성."""
    with open(spec_path, encoding="utf-8") as f:
        raw_spec = json.load(f)

    spec = _preprocess_spec(raw_spec)
    class_name = _to_class_name(
        raw_spec.get("title", ""),
        raw_spec.get("base_url", ""),
    )
    module_name = _to_module_name(raw_spec)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("service_client.py.j2")

    code = template.render(spec=spec, class_name=class_name)

    out_dir = output_dir or GENERATED_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = out_dir / f"{module_name}.py"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(code)

    op_count = len(spec["operations"])
    print(f"Generated: {out_path} ({class_name}, {op_count} operations)")
    return out_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate Python clients from API specs")
    parser.add_argument("spec_files", nargs="*", help="Spec JSON files")
    parser.add_argument("--all", action="store_true", help="Process all specs in specs/")
    parser.add_argument("--output", "-o", default=None, help="Output directory")
    args = parser.parse_args()

    spec_files = [Path(f) for f in args.spec_files]
    if args.all:
        spec_files.extend(SPECS_DIR.glob("*.json"))

    if not spec_files:
        parser.error("No spec files provided")

    output_dir = Path(args.output) if args.output else None

    for spec_file in spec_files:
        try:
            generate_client(spec_file, output_dir=output_dir)
        except Exception as e:
            print(f"[ERROR] {spec_file}: {e}", file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
