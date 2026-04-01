"""공공데이터포털 API 카탈로그 분류기.

각 API ID의 상세 페이지를 확인하여 asset type과 extraction method를 분류한다.

Asset Types:
  - openapi_swagger: Swagger JSON 내장 (패턴 A)
  - openapi_ajax:    AJAX 기반 오퍼레이션 상세 (패턴 B)
  - openapi_empty:   OpenAPI 페이지이나 스펙이 비어있음
  - file_data:       파일 데이터 (openapi.do가 아닌 다른 유형)
  - unreachable:     페이지 접근 불가

사용법:
    python tools/classifier.py --sample 500     # 랜덤 500개 샘플 분류
    python tools/classifier.py --all            # 전체 분류 (시간 오래 걸림)
    python tools/classifier.py --resume         # 이전 결과 이어서 진행
    python tools/classifier.py --report         # 현재 결과로 리포트만 출력
"""

from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog"
ALL_IDS_PATH = CATALOG_DIR / "all_api_ids.json"
CLASSIFIED_PATH = CATALOG_DIR / "classified.json"
SPECS_DIR = Path(__file__).resolve().parent.parent / "specs"


def _fetch_page(api_id: str, timeout: int = 15) -> str:
    """curl로 API 상세 페이지를 가져온다."""
    result = subprocess.run(
        [
            "curl", "-s", "-L", "--max-time", str(timeout),
            "-A", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            f"https://www.data.go.kr/data/{api_id}/openapi.do",
        ],
        capture_output=True, text=True, timeout=timeout + 5,
    )
    return result.stdout


def classify_one(api_id: str, html: str) -> dict:
    """단일 API 페이지를 분류한다."""
    if not html or len(html) < 1000:
        return {"api_id": api_id, "asset_type": "unreachable", "ops": 0}

    # 제목 추출
    title = ""
    title_match = re.search(r'property="og:title"\s+content="([^"]*)"', html)
    if title_match:
        title = title_match.group(1).strip()

    # Swagger JSON 확인
    has_swagger_var = "swaggerJson" in html
    swagger_filled = False
    swagger_ops = 0

    if has_swagger_var:
        marker = 'swaggerJson = `'
        start = html.find(marker)
        if start >= 0:
            start += len(marker)
            end = html.find('`;', start)
            raw = html[start:end].strip() if end > start else ""
            if raw and raw.startswith("{"):
                try:
                    spec = json.loads(raw)
                    swagger_ops = len(spec.get("paths", {}))
                    swagger_filled = swagger_ops > 0
                except json.JSONDecodeError:
                    pass

    # AJAX select 드롭다운 확인
    select_match = re.search(
        r'<select\s+id="open_api_detail_select"[^>]*>(.*?)</select>',
        html, re.DOTALL,
    )
    ajax_ops = 0
    if select_match:
        options = re.findall(r'<option\s+value="\d+"', select_match.group(1))
        ajax_ops = len(options)

    # 상세기능 탭 존재 여부
    has_detail = "상세기능" in html

    # 분류
    if swagger_filled:
        asset_type = "openapi_swagger"
        ops = swagger_ops
    elif ajax_ops > 0:
        asset_type = "openapi_ajax"
        ops = ajax_ops
    elif has_swagger_var and has_detail:
        asset_type = "openapi_empty"
        ops = 0
    elif has_detail:
        asset_type = "openapi_empty"
        ops = 0
    else:
        asset_type = "openapi_empty"
        ops = 0

    return {
        "api_id": api_id,
        "asset_type": asset_type,
        "ops": ops,
        "title": title,
    }


def classify_batch(
    api_ids: list[str],
    existing: dict[str, dict] | None = None,
    delay: float = 0.2,
    progress_every: int = 50,
) -> dict[str, dict]:
    """여러 API ID를 분류한다."""
    results = dict(existing or {})
    todo = [aid for aid in api_ids if aid not in results]

    print(f"Classifying {len(todo)} APIs (skipping {len(results)} already done)...")

    for i, api_id in enumerate(todo):
        try:
            html = _fetch_page(api_id)
            entry = classify_one(api_id, html)
            results[api_id] = entry
        except Exception as e:
            results[api_id] = {"api_id": api_id, "asset_type": "unreachable", "ops": 0}

        if (i + 1) % progress_every == 0:
            _print_progress(i + 1, len(todo), results)
            # 중간 저장
            _save(results)

        time.sleep(delay)

    _save(results)
    return results


def _save(results: dict):
    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CLASSIFIED_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


def _print_progress(done: int, total: int, results: dict):
    counts = {}
    for r in results.values():
        t = r.get("asset_type", "unknown")
        counts[t] = counts.get(t, 0) + 1
    dist = " | ".join(f"{k}: {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1]))
    print(f"  [{done}/{total}] {dist}")


def print_report(results: dict):
    """분류 결과 리포트를 출력한다."""
    total = len(results)
    if not total:
        print("No classified APIs yet.")
        return

    # Asset type 분포
    type_counts: dict[str, int] = {}
    type_ops: dict[str, int] = {}
    for r in results.values():
        t = r.get("asset_type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1
        type_ops[t] = type_ops.get(t, 0) + r.get("ops", 0)

    # Spec 추출 완료된 것
    spec_ids = {p.stem for p in SPECS_DIR.glob("*.json")} if SPECS_DIR.exists() else set()
    specs_done = sum(1 for aid in results if aid in spec_ids)

    print(f"\n{'='*60}")
    print(f" 공공데이터포털 카탈로그 커버리지 리포트")
    print(f"{'='*60}")
    print(f"\n 전체 카탈로그:  {total:,} APIs (분류 완료)")
    print(f" 전체 포털:     ~12,062 APIs (수집된 ID)")
    print()
    print(f" {'Asset Type':<25} {'Count':>7} {'%':>7} {'Ops':>7}")
    print(f" {'-'*25} {'-'*7} {'-'*7} {'-'*7}")
    for t in sorted(type_counts, key=lambda x: -type_counts[x]):
        c = type_counts[t]
        pct = c / total * 100
        ops = type_ops[t]
        print(f" {t:<25} {c:>7,} {pct:>6.1f}% {ops:>7,}")
    print()

    # Automation stage
    scrapable = type_counts.get("openapi_swagger", 0) + type_counts.get("openapi_ajax", 0)
    print(f" 스크래핑 가능 (swagger + ajax): {scrapable:,} ({scrapable/total*100:.1f}%)")
    print(f" 스펙 추출 완료:                 {specs_done:,}")
    print(f" 스펙 미등록:                    {type_counts.get('openapi_empty', 0):,}")
    print(f" 접근 불가:                      {type_counts.get('unreachable', 0):,}")
    print()

    # 전체 달성률
    if scrapable > 0:
        print(f" 스크래핑 달성률: {specs_done}/{scrapable} ({specs_done/scrapable*100:.1f}%)")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(description="Classify data.go.kr API catalog")
    parser.add_argument("--sample", type=int, help="Classify random N APIs")
    parser.add_argument("--all", action="store_true", help="Classify all APIs")
    parser.add_argument("--resume", action="store_true", help="Resume from previous results")
    parser.add_argument("--report", action="store_true", help="Print report from existing results")
    parser.add_argument("--delay", type=float, default=0.2, help="Delay between requests")
    args = parser.parse_args()

    # 기존 결과 로드
    existing = {}
    if (args.resume or args.report) and CLASSIFIED_PATH.exists():
        with open(CLASSIFIED_PATH, encoding="utf-8") as f:
            existing = json.load(f)

    if args.report:
        print_report(existing)
        return

    # API ID 목록 로드
    if not ALL_IDS_PATH.exists():
        print(f"Run catalog collection first: {ALL_IDS_PATH} not found", file=sys.stderr)
        sys.exit(1)

    with open(ALL_IDS_PATH, encoding="utf-8") as f:
        all_ids = json.load(f)

    if args.sample:
        random.seed(42)
        target_ids = random.sample(all_ids, min(args.sample, len(all_ids)))
    elif args.all or args.resume:
        target_ids = all_ids
    else:
        parser.error("Specify --sample N, --all, --resume, or --report")

    results = classify_batch(target_ids, existing=existing, delay=args.delay)
    print_report(results)


if __name__ == "__main__":
    main()
