"""분류 결과 병합 및 커버리지 리포트 생성.

10개 청크 분류 결과를 병합하고, 커버리지 리포트를 JSON + Markdown으로 출력한다.

사용법:
    python tools/merge_and_report.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATALOG_DIR = PROJECT_ROOT / "catalog"
SPECS_DIR = PROJECT_ROOT / "specs"
GENERATED_DIR = PROJECT_ROOT / "src" / "pub_api_client" / "services" / "_generated"


def merge_chunks() -> dict[str, dict]:
    """10개 청크 파일을 병합한다."""
    merged = {}
    for i in range(10):
        path = Path(f"/tmp/classified_{i}.json")
        if path.exists():
            with open(path, encoding="utf-8") as f:
                chunk = json.load(f)
            if isinstance(chunk, dict):
                merged.update(chunk)
            elif isinstance(chunk, list):
                for entry in chunk:
                    if isinstance(entry, dict) and "api_id" in entry:
                        merged[entry["api_id"]] = entry
            print(f"  Chunk {i}: {len(chunk)} entries")
        else:
            print(f"  Chunk {i}: NOT FOUND")
    return merged


def compute_stats(classified: dict[str, dict]) -> dict:
    """분류 결과에서 통계를 계산한다."""
    total = len(classified)

    # Asset type 분포
    type_counts: dict[str, int] = {}
    type_ops: dict[str, int] = {}
    for r in classified.values():
        t = r.get("asset_type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1
        type_ops[t] = type_ops.get(t, 0) + (r.get("ops", 0) or 0)

    # Spec 추출 완료
    spec_ids = {p.stem for p in SPECS_DIR.glob("*.json")} if SPECS_DIR.exists() else set()

    # 코드 생성 완료
    gen_files = set()
    if GENERATED_DIR.exists():
        for p in GENERATED_DIR.glob("*.py"):
            if p.name != "__init__.py":
                gen_files.add(p.stem)

    # 자동화 단계별 집계
    scrapable = (
        type_counts.get("openapi_swagger", 0) + type_counts.get("openapi_ajax", 0)
        + type_counts.get("rest_swagger", 0) + type_counts.get("rest_ajax", 0)
    )
    spec_extracted = len(spec_ids)
    code_generated = len(gen_files)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_cataloged": total,
        "total_portal": 12062,
        "asset_types": {
            t: {"count": type_counts[t], "pct": round(type_counts[t] / total * 100, 1), "total_ops": type_ops[t]}
            for t in sorted(type_counts, key=lambda x: -type_counts[x])
        },
        "automation": {
            "scrapable": scrapable,
            "scrapable_pct": round(scrapable / total * 100, 1) if total else 0,
            "spec_extracted": spec_extracted,
            "code_generated": code_generated,
            "spec_coverage_pct": round(spec_extracted / scrapable * 100, 2) if scrapable else 0,
        },
    }


def generate_markdown(stats: dict) -> str:
    """Markdown 커버리지 리포트를 생성한다."""
    lines = []
    lines.append("# 공공데이터포털 커버리지 리포트")
    lines.append("")
    lines.append(f"> Generated: {stats['timestamp']}")
    lines.append("")
    lines.append("## 전체 현황")
    lines.append("")
    lines.append(f"| 항목 | 값 |")
    lines.append(f"|------|---:|")
    lines.append(f"| 포털 전체 API | {stats['total_portal']:,} |")
    lines.append(f"| 분류 완료 | {stats['total_cataloged']:,} |")
    lines.append(f"| 스크래핑 가능 | {stats['automation']['scrapable']:,} ({stats['automation']['scrapable_pct']}%) |")
    lines.append(f"| 스펙 추출 완료 | {stats['automation']['spec_extracted']:,} |")
    lines.append(f"| 코드 생성 완료 | {stats['automation']['code_generated']:,} |")
    lines.append("")
    lines.append("## Asset Type 분포")
    lines.append("")
    lines.append(f"| Type | Count | % | Total Ops |")
    lines.append(f"|------|------:|---:|----------:|")
    for t, info in stats["asset_types"].items():
        lines.append(f"| `{t}` | {info['count']:,} | {info['pct']}% | {info['total_ops']:,} |")
    lines.append("")
    lines.append("## 자동화 파이프라인 달성률")
    lines.append("")
    auto = stats["automation"]
    if auto["scrapable"] > 0:
        bar_len = 30
        filled = int(auto["spec_coverage_pct"] / 100 * bar_len)
        bar = "█" * filled + "░" * (bar_len - filled)
        lines.append(f"```")
        lines.append(f"스크래핑 가능 → 스펙 추출: [{bar}] {auto['spec_coverage_pct']}%")
        lines.append(f"  {auto['spec_extracted']} / {auto['scrapable']}")
        lines.append(f"```")
    lines.append("")
    lines.append("## 분류 기준")
    lines.append("")
    lines.append("| Type | 설명 |")
    lines.append("|------|------|")
    lines.append("| `openapi_swagger` | Swagger JSON 내장 — json.loads()로 즉시 파싱 |")
    lines.append("| `openapi_ajax` | AJAX 기반 오퍼레이션 상세 — POST 요청 필요 |")
    lines.append("| `openapi_empty` | OpenAPI 페이지이나 스펙이 비어있음 |")
    lines.append("| `unreachable` | 페이지 접근 불가 |")
    lines.append("")
    return "\n".join(lines)


def main():
    print("Merging classification chunks...")
    classified = merge_chunks()
    print(f"\nTotal merged: {len(classified)}")

    if not classified:
        print("No classification results found.")
        return

    # 저장
    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    classified_path = CATALOG_DIR / "classified.json"
    with open(classified_path, "w", encoding="utf-8") as f:
        json.dump(classified, f, indent=2, ensure_ascii=False)
    print(f"Saved: {classified_path}")

    # 통계
    stats = compute_stats(classified)
    stats_path = CATALOG_DIR / "coverage_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    print(f"Saved: {stats_path}")

    # Markdown 리포트
    md = generate_markdown(stats)
    report_path = CATALOG_DIR / "COVERAGE.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"Saved: {report_path}")

    # 터미널 출력
    print(md)


if __name__ == "__main__":
    main()
