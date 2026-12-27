#!/usr/bin/env python3
"""일일 지표 스냅샷 — AI Mall + K-SpecHub (Day 6 선행: 통계 리셋 완화).

Render 무료 플랜은 파일시스템이 임시(ephemeral)라 재배포·재시작 시 통계 파일이 초기화된다.
이 스크립트는 두 사이트의 공개 지표를 받아 워크스페이스 `work/metrics/{YYYY-MM-DD}.json`에
누적 스냅샷을 남기고, `--update-seed` 로 `data/stats_seed.json`(누적 시드)을 최신 누적치로
갱신한다(커밋하면 다음 배포에서도 /stats 의 '누적 기준'이 이어진다).

사용:
  python3 scripts/metrics_snapshot.py                      # 스냅샷 저장 + 전 스냅샷 대비 변화 출력
  python3 scripts/metrics_snapshot.py --update-seed        # 스냅샷 + data/stats_seed.json 갱신
  python3 scripts/metrics_snapshot.py --out-dir work/metrics --timeout 60

Day 6 보정: 델타는 전부 누적(cumulative = 시드 + 세션) 기준으로 계산하며, 세션 리셋으로
누적치가 직전 스냅샷보다 작아지면 음수 대신 +0(리셋 보정)으로 표시한다.
세션 값은 델타 없이 원값만 보여 준다.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]          # ai-mall-mvp/
WORKSPACE = ROOT.parent                              # workspace root
DEFAULT_OUT_DIR = WORKSPACE / "work" / "metrics"
DEFAULT_SEED_PATH = ROOT / "data" / "stats_seed.json"

AI_MALL_BASE = "https://ai-mall-mvp.onrender.com"
KSPEC_BASE = "https://kspechub-5usd.onrender.com"
UA = "aimall-metrics-snapshot/1.0 (+https://ai-mall-mvp.onrender.com/about)"


def fetch_json(url: str, timeout: float = 60.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"JSON object expected: {url}")
    return data


def _pick(d: dict[str, Any] | None, keys: list[str]) -> dict[str, Any]:
    d = d or {}
    return {k: d.get(k) for k in keys if k in d}


def collect_ai_mall(timeout: float) -> dict[str, Any]:
    out: dict[str, Any] = {"base": AI_MALL_BASE}
    try:
        h = fetch_json(f"{AI_MALL_BASE}/health", timeout)
        out["health"] = _pick(h, ["status", "version", "products", "chains", "scenario_chains", "sitemap_urls",
                                  "affiliate_clicks", "stats_session_started_at", "stats_seed_loaded",
                                  "affiliate_links_registered"])
    except Exception as e:  # noqa: BLE001
        out["health_error"] = f"{type(e).__name__}: {e}"
    try:
        s = fetch_json(f"{AI_MALL_BASE}/data/stats.json", timeout)
        out["stats"] = {
            "generated_at": s.get("generated_at"),
            "session_started_at": s.get("session_started_at"),
            "session": s.get("session") or {
                "total_requests": s.get("total_requests"), "mcp_calls": s.get("mcp_calls"),
                "mcp_errors": s.get("mcp_errors"), "affiliate_clicks": s.get("affiliate_clicks"),
            },
            "cumulative": _pick(s.get("cumulative"), [
                "seed_loaded", "seed_as_of", "total_requests", "mcp_calls", "mcp_errors", "affiliate_clicks",
                "by_group", "by_agent", "by_day", "mcp_tools",
                "affiliate_clicks_by_target", "affiliate_clicks_by_source", "affiliate_clicks_by_scope",
                "affiliate_clicks_by_category", "affiliate_clicks_by_agent", "affiliate_clicks_by_day",
            ]),
            "by_group": s.get("by_group"), "by_agent": s.get("by_agent"), "by_day": s.get("by_day"),
            "mcp_tools": s.get("mcp_tools"),
            "affiliate_clicks_by_target": s.get("affiliate_clicks_by_target"),
            "affiliate_clicks_by_source": s.get("affiliate_clicks_by_source"),
        }
    except Exception as e:  # noqa: BLE001
        out["stats_error"] = f"{type(e).__name__}: {e}"
    return out


def collect_kspec(timeout: float) -> dict[str, Any]:
    out: dict[str, Any] = {"base": KSPEC_BASE}
    try:
        h = fetch_json(f"{KSPEC_BASE}/health", timeout)
        out["health"] = _pick(h, ["status", "version", "items", "sitemap_urls", "total_items", "categories"])
    except Exception as e:  # noqa: BLE001
        out["health_error"] = f"{type(e).__name__}: {e}"
    try:
        s = fetch_json(f"{KSPEC_BASE}/stats?format=json", timeout)
        out["stats"] = {
            "generated_at": s.get("generated_at"),
            "total_hits": s.get("total_hits"),
            "by_bot": s.get("by_bot"), "by_surface": s.get("by_surface"), "by_day": s.get("by_day"),
            "mcp": s.get("mcp"), "cumulative": s.get("cumulative"),
        }
    except Exception as e:  # noqa: BLE001
        out["stats_error"] = f"{type(e).__name__}: {e}"
    return out


def build_snapshot(timeout: float) -> dict[str, Any]:
    now = datetime.now(KST)
    return {"at": now.isoformat(timespec="seconds"), "ai_mall": collect_ai_mall(timeout), "kspechub": collect_kspec(timeout)}


def _prev_totals(snap: dict[str, Any] | None) -> dict[str, Any] | None:
    """스냅샷에서 델타 비교용 누적(cumulative) 지표만 뽑는다.

    Day 6 보정: 세션 값(session.total_requests · ks total_hits)은 재배포/재시작마다
    리셋되어 음수 델타의 원인이 되므로 비교 기준으로 쓰지 않는다.
    누적(cumulative = 시드 + 세션)만 사용하고, 세션 값은 델타 없이 원값만 표시한다.
    """
    if not snap:
        return None
    am = (snap.get("ai_mall") or {}).get("stats") or {}
    cum = am.get("cumulative") or {}
    ks = (snap.get("kspechub") or {}).get("stats") or {}
    ks_cum = ks.get("cumulative") or {}
    return {
        "am_cum_requests": cum.get("total_requests"),
        "am_cum_clicks": cum.get("affiliate_clicks"),
        "am_cum_mcp": cum.get("mcp_calls"),
        "ks_hits": ks_cum.get("total_hits") if ks_cum.get("total_hits") is not None else ks.get("total_hits"),
        "ks_mcp": ks_cum.get("mcp_requests") if ks_cum.get("mcp_requests") is not None else ((ks.get("mcp") or {}).get("requests")),
    }


def _cur_totals(snap: dict[str, Any]) -> dict[str, Any]:
    return _prev_totals(snap) or {}


def non_negative_delta(cur: Any, prev: Any) -> int | None:
    """누적 지표의 전 스냅샷 대비 증감. 리셋 등으로 cur < prev 이면 음수 대신 0."""
    if cur is None or prev is None:
        return None
    try:
        return max(0, int(cur) - int(prev))
    except (TypeError, ValueError):
        return None


def _fmt_delta(cur: Any, prev: Any) -> str:
    if cur is None:
        return "—"
    if prev is None:
        return f"{cur:,}"
    try:
        cur_i, prev_i = int(cur), int(prev)
    except (TypeError, ValueError):
        return f"{cur}"
    delta = non_negative_delta(cur_i, prev_i)
    if cur_i < prev_i:
        # 세션 리셋으로 누적 시드가 반영되지 않은 경우 — 음수 표시 대신 0으로 보정
        return f"{cur_i:,} (+0, 리셋 보정: 직전 {prev_i:,} 대비 시드 누락)"
    return f"{cur_i:,} ({delta:+,})"


def _fmt_session(v: Any) -> str:
    """세션 값은 스냅샷마다 리셋될 수 있어 델타 없이 원값만 표시한다."""
    if v is None:
        return "—"
    try:
        return f"{int(v):,}"
    except (TypeError, ValueError):
        return str(v)


def _last_snapshot(out_dir: Path) -> dict[str, Any] | None:
    files = sorted(out_dir.glob("*.json"))
    for f in reversed(files):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        snaps = doc.get("snapshots") or []
        if snaps:
            return snaps[-1]
    return None


def save_snapshot(out_dir: Path, snap: dict[str, Any]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    date = snap["at"][:10]
    path = out_dir / f"{date}.json"
    doc: dict[str, Any] = {"date": date, "snapshots": []}
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("snapshots"), list):
                doc = loaded
        except (OSError, json.JSONDecodeError):
            pass
    doc["snapshots"] = (doc.get("snapshots") or [])[-99:] + [snap]
    doc["latest"] = snap
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def update_seed(seed_path: Path, snap: dict[str, Any]) -> dict[str, Any] | None:
    """AI Mall 누적 시드(data/stats_seed.json)를 라이브 누적치로 갱신한다."""
    am = (snap.get("ai_mall") or {}).get("stats") or {}
    cum = am.get("cumulative") or {}
    if not cum or not cum.get("seed_loaded", True) and not cum.get("total_requests"):
        return None
    old: dict[str, Any] = {}
    if seed_path.exists():
        try:
            old = json.loads(seed_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            old = {}
    sources = list(old.get("sources") or [])
    sources = sources[-9:] + [{"at": snap["at"], "note": "metrics_snapshot.py --update-seed 로 라이브 누적 기준 갱신"}]
    cumulative = {k: v for k, v in cum.items() if k not in ("seed_loaded", "seed_as_of", "seed_sources")}
    new = {
        "schema": "ai-mall-stats-seed/1",
        "as_of": snap["at"],
        "basis": old.get("basis") or (
            "Render 무료 플랜은 파일시스템이 임시(ephemeral)라 재배포·재시작 시 logs/requests.jsonl 이 초기화됩니다. "
            "이 파일은 초기화 전에 마지막으로 확인된 누적 스냅샷을 보관해 /stats·/data/stats.json 의 "
            "'누적 기준(시드 + 이번 세션)'을 이어가기 위한 시드입니다. 갱신: python3 scripts/metrics_snapshot.py --update-seed"),
        "sources": sources,
        "cumulative": cumulative,
    }
    seed_path.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return new


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI Mall + K-SpecHub 일일 지표 스냅샷")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="스냅샷 저장 폴더 (기본: <workspace>/work/metrics)")
    ap.add_argument("--seed-path", default=str(DEFAULT_SEED_PATH), help="AI Mall 누적 시드 경로")
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--update-seed", action="store_true", help="라이브 누적치로 data/stats_seed.json 갱신")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    prev = _last_snapshot(out_dir)
    snap = build_snapshot(args.timeout)
    path = save_snapshot(out_dir, snap)
    cur, old = _cur_totals(snap), _prev_totals(prev) or {}

    lines = [f"[metrics_snapshot] {snap['at']} → {path}"]
    am = snap["ai_mall"]
    hs = am.get("health") or {}
    st = am.get("stats") or {}
    cum = st.get("cumulative") or {}
    sess = st.get("session") or {}
    if am.get("health_error"):
        lines.append(f"  AI Mall /health 오류: {am['health_error']}")
    if am.get("stats_error"):
        lines.append(f"  AI Mall /data/stats.json 오류: {am['stats_error']}")
    lines.append(
        "  AI Mall v{} · 체인 {} + 시나리오 {} · sitemap {:,} · 누적 요청 {} · 세션 요청 {} · 누적 클릭 {} (세션 {}) · 누적 MCP {} (세션 {})".format(
            hs.get("version", "?"), hs.get("chains", "?"), hs.get("scenario_chains", "?"), hs.get("sitemap_urls") or 0,
            _fmt_delta(cur.get("am_cum_requests"), old.get("am_cum_requests")),
            _fmt_session(sess.get("total_requests")),
            _fmt_delta(cur.get("am_cum_clicks"), old.get("am_cum_clicks")), _fmt_session(sess.get("affiliate_clicks")),
            _fmt_delta(cur.get("am_cum_mcp"), old.get("am_cum_mcp")), _fmt_session(sess.get("mcp_calls")),
        )
    )
    ks = snap["kspechub"]
    kst = ks.get("stats") or {}
    ks_cum = kst.get("cumulative") or {}
    if ks_cum:
        lines.append(f"  K-SpecHub 누적 시드 기준: {ks_cum.get('seed_as_of') or '—'} · 누적 히트 {_fmt_session(ks_cum.get('total_hits'))} · 누적 MCP {_fmt_session(ks_cum.get('mcp_requests'))}")
    if ks.get("health_error"):
        lines.append(f"  K-SpecHub /health 오류: {ks['health_error']}")
    if ks.get("stats_error"):
        lines.append(f"  K-SpecHub /stats 오류: {ks['stats_error']}")
    lines.append(
        "  K-SpecHub 히트 {} · MCP 요청 {} · 표면 {}".format(
            _fmt_delta(cur.get("ks_hits"), old.get("ks_hits")),
            _fmt_delta(cur.get("ks_mcp"), old.get("ks_mcp")),
            (kst.get("by_surface") or {}),
        )
    )
    if args.update_seed:
        new = update_seed(Path(args.seed_path), snap)
        lines.append(f"  시드 갱신: {args.seed_path} (as_of {new['as_of'] if new else '—'}, 누적 요청 {(new or {}).get('cumulative', {}).get('total_requests')})"
                     if new else "  시드 갱신 실패: 라이브 누적치 없음")
    if not args.quiet:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
