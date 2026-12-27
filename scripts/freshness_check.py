#!/usr/bin/env python3
"""데이터 최신성(Freshness) 점검 — 가격·스펙 관측 시각 경과 보고.

Day 6 (v0.6.0) — "모든 결과/페이지에 observed_at·검증 기준 표시" 규약의 운영 점검용.
`data/products.json` 의 상품별 관측 시각(`source.retrieved_at` / `prices.price_observed_at`)을
기준일(오늘, KST)과 비교해 오래된(기본 14일 초과) 상품을 찾고, 재수집·재검증 파이프라인의
입력으로 쓸 JSON 요약을 만든다(0원 모드 — 외부 호출 없음, 읽기 전용).

사용:
  python3 scripts/freshness_check.py                       # 요약 출력 + JSON 저장
  python3 scripts/freshness_check.py --stale-days 14 --out work/metrics/freshness.json
  python3 scripts/freshness_check.py --fail-on-stale       # 오래된 상품이 있으면 exit 1 (스케줄 경보용)
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
DEFAULT_PRODUCTS = ROOT / "data" / "products.json"
DEFAULT_OUT = WORKSPACE / "work" / "metrics" / "freshness.json"


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=KST)
    except ValueError:
        return None


def observed_at(p: dict[str, Any]) -> str | None:
    """상품의 관측 시각 — 가격 관측 시각 우선, 없으면 출처 수집 시각."""
    pr = p.get("prices") or {}
    return pr.get("price_observed_at") or (p.get("source") or {}).get("retrieved_at") or p.get("retrieved_at")


def analyze(products: list[dict[str, Any]], *, now: datetime, stale_days: float = 14.0) -> dict[str, Any]:
    cutoff = now - timedelta(days=stale_days)
    rows = []
    missing = []
    for p in products:
        ts = observed_at(p)
        dt = _parse(ts)
        uid = f"{p.get('category')}-{p.get('product_no')}"
        if dt is None:
            missing.append(uid)
            continue
        age_days = round((now - dt).total_seconds() / 86400.0, 1)
        rows.append({"url_id": uid, "observed_at": ts, "age_days": age_days,
                     "stale": dt < cutoff, "sale_price_krw": (p.get("prices") or {}).get("sale_price_krw")})
    stale = [r for r in rows if r["stale"]]
    ages = [r["age_days"] for r in rows]
    return {
        "checked_at": now.isoformat(timespec="seconds"),
        "stale_after_days": stale_days,
        "verification_basis": "Seller-printed specs on public Compuzone product pages; observations older than the threshold should be re-verified before citing.",
        "total_products": len(products),
        "with_observed_at": len(rows),
        "missing_observed_at": missing,
        "stale_count": len(stale),
        "oldest_age_days": max(ages) if ages else None,
        "newest_age_days": min(ages) if ages else None,
        "stale_items": sorted(stale, key=lambda r: -r["age_days"])[:50],
        "next_step": "Re-collect stale products (collector.py) or mark them; update observed_at and refresh data/stats_seed.json via metrics_snapshot.py --update-seed.",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI Mall 데이터 최신성(관측 시각) 점검")
    ap.add_argument("--products", default=str(DEFAULT_PRODUCTS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--stale-days", type=float, default=14.0)
    ap.add_argument("--now", default="", help="기준 시각 ISO(기본: 지금 KST)")
    ap.add_argument("--fail-on-stale", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    doc = json.loads(Path(args.products).read_text(encoding="utf-8"))
    products = doc.get("products") or []
    now = _parse(args.now) or datetime.now(KST)
    summary = analyze(products, now=now, stale_days=args.stale_days)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"[freshness] {summary['checked_at']} · products {summary['total_products']} · observed_at {summary['with_observed_at']} · "
              f"stale(>{args.stale_days:g}d) {summary['stale_count']} · oldest {summary['oldest_age_days']} d → {out}")
        for r in summary["stale_items"][:10]:
            print(f"  - {r['url_id']} observed {r['observed_at']} ({r['age_days']} d)")
    if args.fail_on_stale and summary["stale_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
