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
  python3 scripts/metrics_snapshot.py --weekly-report      # 스냅샷 + 주간 결산 리포트(work/metrics/week1-summary.md) 생성
  python3 scripts/metrics_snapshot.py --weekly-report --official-report work/metrics/coupang_partners_report.json

주간 결산 리포트 (Day 7, G-29):
- `--weekly-report` 는 out-dir 의 모든 스냅샷(*.json 중 snapshots 를 가진 파일)을 읽어
  AI Mall · K-SpecHub 의 주간/일별 요약과 Gate A/B/C 판정, MCP 툴·니치 지표, `/go` 클릭 대비
  쿠팡 파트너스 공식 리포트 비교표를 Markdown 으로 만든다(기본: <out-dir>/week1-summary.md).
- 공식 리포트(선택) JSON 형식:
  {"period": "2026-12-25 ~ 2026-12-27", "as_of": "...", "source": "Coupang Partners",
   "clicks": 0, "orders": 0, "sales_krw": 0, "commission_krw": 0,
   "by_day": {"2026-12-27": {"clicks": 0, "orders": 0, "sales_krw": 0}}}
  파일이 없거나 값이 null 이면 "공식 리포트 미입력"으로 표시하고, /go 집계만 보여 준다.
- Gate 판정(G-29): A = 쿠팡 누적 판매 150,000원 이상 또는 /go 클릭 150 이상,
  B = 방문 100 이상·클릭 30 미만 또는 CTR 8% 미만, C = 그 외.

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


WEEKLY_REPORT_NAME = "week1-summary.md"
# MCP 툴을 G-29 니치(충전·호환·옵션 함정·Wh·체인)별로 묶는다.
NICHE_TOOL_GROUPS: dict[str, list[str]] = {
    "charging": ["solve_charging_compatibility", "optimize_gear_bundle"],
    "compatibility": ["check_compatibility"],
    "option_trap": ["verify_option_trap", "recommend_by_constraints"],
    "wh_airline": ["check_airline_powerbank"],
    "chains": ["list_chains"],
    "search_compare": ["search_products", "compare_products", "get_purchase_links", "list_categories"],
}
# 유입 지표에서 제외할 요청 그룹(헬스체크·기계 파일 등 사람·AI 유입이 아닌 것)
_NON_VISIT_GROUPS = {"health", "machine_files", "go_redirect", "stats"}


def _pct(n: Any, d: Any) -> str:
    try:
        n_i, d_i = float(n), float(d)
    except (TypeError, ValueError):
        return "—"
    if d_i <= 0:
        return "—"
    return f"{100.0 * n_i / d_i:.1f}%"


def load_snapshots(out_dir: Path) -> list[dict[str, Any]]:
    """out-dir 의 스냅샷 파일들에서 스냅샷을 시간 순으로 모은다(freshness 등 다른 json 은 무시)."""
    snaps: list[dict[str, Any]] = []
    for f in sorted(Path(out_dir).glob("*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and isinstance(doc.get("snapshots"), list):
            for s in doc["snapshots"]:
                if isinstance(s, dict) and s.get("at"):
                    snaps.append(s)
    snaps.sort(key=lambda s: str(s.get("at")))
    return snaps


def niche_tool_breakdown(mcp_tools: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """MCP 툴 호출을 니치 그룹별로 집계."""
    tools = {str(k): int(v or 0) for k, v in (mcp_tools or {}).items()}
    out: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for group, names in NICHE_TOOL_GROUPS.items():
        total = sum(tools.get(n, 0) for n in names)
        out[group] = {"total": total, "tools": {n: tools.get(n, 0) for n in names if n in tools}}
        seen.update(names)
    rest = {k: v for k, v in tools.items() if k not in seen}
    if rest:
        out["other"] = {"total": sum(rest.values()), "tools": rest}
    return out


def evaluate_gates(*, sales_krw: Any, clicks: Any, visits: Any, ctr: Any) -> dict[str, Any]:
    """G-29 Gate A/B/C 판정.

    A: 쿠팡 누적 판매 150,000원 이상 또는 /go 클릭 150 이상
    B: 방문 100 이상·클릭 30 미만 또는 CTR 8% 미만
    C: 그 외.
    """
    def _num(x: Any) -> float | None:
        try:
            return float(x) if x is not None else None
        except (TypeError, ValueError):
            return None
    s, c, v, r = _num(sales_krw), _num(clicks), _num(visits), _num(ctr)
    a = (s is not None and s >= 150000) or (c is not None and c >= 150)
    b = (v is not None and v >= 100 and c is not None and c < 30) or (r is not None and r < 0.08)
    if a:
        gate, why = "A", "매출 150,000원 이상 또는 클릭 150 이상"
    elif b:
        gate, why = "B", "방문 100 이상·클릭 30 미만 또는 CTR 8% 미만"
    else:
        gate, why = "C", "A·B 어느 쪽도 아님"
    return {"gate": gate, "why": why, "a": a, "b": b,
            "sales_krw": s, "clicks": c, "visits": v, "ctr": r}


def _latest_am(snap: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    am = snap.get("ai_mall") or {}
    st = am.get("stats") or {}
    cum = st.get("cumulative") or {}
    sess = st.get("session") or {}
    return am, st, cum, sess


def _ks_metrics(snap: dict[str, Any]) -> dict[str, Any]:
    ks = snap.get("kspechub") or {}
    st = ks.get("stats") or {}
    cum = st.get("cumulative") or {}
    hits = cum.get("total_hits") if cum.get("total_hits") is not None else st.get("total_hits")
    mcp = cum.get("mcp_requests") if cum.get("mcp_requests") is not None else ((st.get("mcp") or {}).get("requests"))
    return {"hits": hits, "mcp": mcp, "stats": st, "cum": cum}


def load_official_report(path: str | Path | None) -> dict[str, Any] | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return doc if isinstance(doc, dict) else None


def build_weekly_report(snaps: list[dict[str, Any]], official: dict[str, Any] | None = None,
                        now: datetime | None = None) -> str:
    """스냅샷 목록 → 주간 결산 Markdown (AI Mall + K-SpecHub, Gate A/B/C, 공식 리포트 비교)."""
    now = now or datetime.now(KST)
    L: list[str] = []
    L.append("# Week 1 주간 결산 리포트 — AI Mall · K-SpecHub (Day 1~7)")
    L.append("")
    L.append(f"- 생성: {now.isoformat(timespec='seconds')} · 데이터 기준: 스냅샷 {len(snaps)}개")
    if not snaps:
        L.append("- **스냅샷이 없습니다.** `scripts/metrics_snapshot.py` 를 먼저 실행하세요.")
        return "\n".join(L) + "\n"
    latest = snaps[-1]
    first = snaps[0]
    L.append(f"- 첫 스냅샷: {first.get('at')} · 최신 스냅샷: {latest.get('at')}")
    L.append("- 수집원: AI Mall `https://ai-mall-mvp.onrender.com` · K-SpecHub `https://kspechub-5usd.onrender.com` (공개 지표만, IP·UA 원문 미저장)")
    L.append("")

    am, st, cum, sess = _latest_am(latest)
    hs = am.get("health") or {}
    by_group = cum.get("by_group") or {}
    by_agent = cum.get("by_agent") or {}
    by_day = cum.get("by_day") or {}
    mcp_tools = cum.get("mcp_tools") or {}
    clicks_by_day = cum.get("affiliate_clicks_by_day") or {}
    clicks_by_source = cum.get("affiliate_clicks_by_source") or {}
    clicks_by_target = cum.get("affiliate_clicks_by_target") or {}
    clicks_by_scope = cum.get("affiliate_clicks_by_scope") or {}
    clicks_by_category = cum.get("affiliate_clicks_by_category") or {}

    total_requests = cum.get("total_requests")
    clicks = cum.get("affiliate_clicks")
    mcp_calls = cum.get("mcp_calls")
    visits = None
    if isinstance(by_group, dict) and by_group:
        visits = sum(int(v or 0) for k, v in by_group.items() if k not in _NON_VISIT_GROUPS)
    elif total_requests is not None:
        visits = max(0, int(total_requests) - int(by_group.get("health", 0) or 0)) if isinstance(by_group, dict) else None
    ctr = (float(clicks) / float(visits)) if (clicks is not None and visits) else None
    off = official or {}
    sales_krw = off.get("sales_krw")
    gate = evaluate_gates(sales_krw=sales_krw, clicks=clicks, visits=visits, ctr=ctr)

    # ---------------- 1. 한눈에 보기 ----------------
    L.append("## 1. 한눈에 보기 (누적 기준 = 시드 + 세션)")
    L.append("")
    L.append("| 지표 | 값 | 비고 |")
    L.append("|---|---:|---|")
    L.append(f"| AI Mall v{hs.get('version', '?')} · 상품 {hs.get('products', '?')} · 체인 {hs.get('chains', '?')}+시나리오 {hs.get('scenario_chains', 0)} · sitemap {hs.get('sitemap_urls', '?')} | — | `/health` |")
    L.append(f"| AI Mall 전체 요청(누적) | {total_requests if total_requests is not None else '—'} | health 체크 포함 |")
    L.append(f"| 콘텐츠 방문(누적, health·기계파일 제외) | {visits if visits is not None else '—'} | 경로 그룹 합계 |")
    L.append(f"| MCP 툴 호출(누적) | {mcp_calls if mcp_calls is not None else '—'} | 오류 {cum.get('mcp_errors', '—')}건 |")
    L.append(f"| `/go` 제휴 클릭(누적) | {clicks if clicks is not None else '—'} | 이번 세션 {sess.get('affiliate_clicks', '—')}건 |")
    L.append(f"| 클릭률(CTR = 클릭 / 콘텐츠 방문) | {_pct(clicks, visits)} | 참고 지표 |")
    L.append(f"| 쿠팡 파트너스 공식 판매(누적) | {(f'{int(sales_krw):,}원' if isinstance(sales_krw, (int, float)) else '미입력')} | {off.get('source') or '공식 리포트 파일 없음'} |")
    L.append(f"| **Gate 판정** | **Gate {gate['gate']}** | {gate['why']} |")
    L.append("")
    L.append("- Gate 기준: **A** = 쿠팡 누적 판매 150,000원 이상 또는 `/go` 클릭 150 이상 · **B** = 방문 100 이상·클릭 30 미만 또는 CTR 8% 미만 · **C** = 그 외")
    if sales_krw is None:
        L.append("- ※ 공식 리포트가 입력되지 않아 매출 축은 판정에서 제외했습니다(클릭·방문 축만으로 판정). 쿠팡 파트너스 대시보드 수치를 `work/metrics/coupang_partners_report.json`에 넣고 다시 실행하면 매출 축까지 반영됩니다.")
    L.append("")

    # ---------------- 2. AI Mall 주간/일별 ----------------
    L.append("## 2. AI Mall — 일별·경로·에이전트 요약")
    L.append("")
    L.append("### 2-1. 일별 요청(누적)")
    L.append("")
    L.append("| 날짜(KST) | 요청 | /go 클릭 |")
    L.append("|---|---:|---:|")
    days = sorted(set(list(by_day.keys()) + list(clicks_by_day.keys())))
    for d in days:
        L.append(f"| {d} | {by_day.get(d, 0):,} | {clicks_by_day.get(d, 0):,} |")
    L.append("")
    L.append("### 2-2. 경로 그룹별 요청(누적 상위 15)")
    L.append("")
    L.append("| 경로 그룹 | 요청 | 비중 |")
    L.append("|---|---:|---:|")
    for k, v in sorted(by_group.items(), key=lambda kv: -int(kv[1] or 0))[:15]:
        L.append(f"| `{k}` | {int(v):,} | {_pct(v, total_requests)} |")
    L.append("")
    L.append("### 2-3. 에이전트·봇 분류별 요청(누적)")
    L.append("")
    L.append("| 분류 | 요청 | 비중 |")
    L.append("|---|---:|---:|")
    for k, v in sorted(by_agent.items(), key=lambda kv: -int(kv[1] or 0)):
        L.append(f"| {k} | {int(v):,} | {_pct(v, total_requests)} |")
    L.append("")
    L.append("### 2-4. MCP 툴 호출 — 니치 포지셔닝(충전·호환·옵션 함정·Wh·체인) 기준")
    L.append("")
    niche = niche_tool_breakdown(mcp_tools)
    L.append("| 니치 그룹 | 호출 | 비중 | 툴별 |")
    L.append("|---|---:|---:|---|")
    for g, gd in niche.items():
        detail = ", ".join(f"{k} {v}" for k, v in gd["tools"].items()) or "—"
        L.append(f"| {g} | {gd['total']:,} | {_pct(gd['total'], mcp_calls)} | {detail} |")
    L.append("")
    niche_total = sum(gd["total"] for g, gd in niche.items() if g not in ("search_compare", "other"))
    L.append(f"- 니치 툴(충전·호환·옵션함정·Wh·체인) 호출 비중: **{niche_total:,} / {int(mcp_calls or 0):,} ({_pct(niche_total, mcp_calls)})**")
    L.append("")
    L.append("### 2-5. `/go` 클릭 — 대상·유입원·범위")
    L.append("")
    L.append(f"- 누적 클릭: **{clicks if clicks is not None else '—'}** · 이번 세션: {sess.get('affiliate_clicks', '—')} · 등록 제휴 링크: {json.dumps(hs.get('affiliate_links_registered') or {}, ensure_ascii=False)}")
    if clicks_by_scope:
        L.append("- 범위별: " + ", ".join(f"{k} {v}" for k, v in clicks_by_scope.items()))
    if clicks_by_source:
        L.append("- 유입원(src)별: " + ", ".join(f"{k} {v}" for k, v in sorted(clicks_by_source.items(), key=lambda kv: -int(kv[1] or 0))))
    else:
        L.append("- 유입원(src)별: 기록 없음(시드에는 src별 집계가 없음)")
    if clicks_by_category:
        L.append("- 카테고리별: " + ", ".join(f"{k} {v}" for k, v in sorted(clicks_by_category.items(), key=lambda kv: -int(kv[1] or 0))))
    if clicks_by_target:
        L.append("- 대상별(상위 10): " + ", ".join(f"{k} {v}" for k, v in list(sorted(clicks_by_target.items(), key=lambda kv: -int(kv[1] or 0)))[:10]))
    L.append("")

    # ---------------- 3. K-SpecHub ----------------
    km = _ks_metrics(latest)
    kst = km["stats"]
    kh = (latest.get("kspechub") or {}).get("health") or {}
    L.append("## 3. K-SpecHub — 주간 요약")
    L.append("")
    L.append(f"- 상태: {kh.get('status', '?')} v{kh.get('version', '?')} · 품목 {kh.get('items', kh.get('total_items', '?'))} · 누적 히트 **{km['hits'] if km['hits'] is not None else '—'}** · 누적 MCP 요청 **{km['mcp'] if km['mcp'] is not None else '—'}** (시드 기준 {km['cum'].get('seed_as_of', '—')})")
    kb = kst.get("by_bot") or {}
    ksf = kst.get("by_surface") or {}
    if kb:
        L.append("- 이번 세션 봇 분류: " + ", ".join(f"{k} {v}" for k, v in sorted(kb.items(), key=lambda kv: -int(kv[1] or 0))))
    if ksf:
        L.append("- 이번 세션 표면: " + ", ".join(f"{k} {v}" for k, v in sorted(ksf.items(), key=lambda kv: -int(kv[1] or 0))))
    kmcp = kst.get("mcp") or {}
    if kmcp.get("tools"):
        L.append("- 이번 세션 MCP 툴: " + ", ".join(f"{k} {v}" for k, v in kmcp["tools"].items()))
    if kmcp.get("by_method"):
        L.append("- 이번 세션 MCP 메서드: " + ", ".join(f"{k} {v}" for k, v in kmcp["by_method"].items()))
    kday = kst.get("by_day") or []
    if kday:
        L.append("- 일별(세션): " + ", ".join(f"{d.get('date')} {d.get('total')}" for d in kday if isinstance(d, dict)))
    L.append("")

    # ---------------- 4. /go vs 공식 리포트 ----------------
    L.append("## 4. `/go` 클릭 vs 쿠팡 파트너스 공식 리포트")
    L.append("")
    if official:
        L.append(f"- 공식 리포트: {off.get('period') or '—'} · 기준 {off.get('as_of') or '—'} · 출처 {off.get('source') or '—'}")
        L.append("")
        L.append("| 항목 | 우리 `/go` 집계 | 공식 리포트 | 차이(공식−우리) | 일치율(공식/우리) |")
        L.append("|---|---:|---:|---:|---:|")
        oclicks, oorders = off.get("clicks"), off.get("orders")
        sales = off.get("sales_krw")
        comm = off.get("commission_krw")
        diff = (int(oclicks) - int(clicks or 0)) if isinstance(oclicks, (int, float)) else None
        match = _pct(oclicks, clicks) if (isinstance(oclicks, (int, float)) and clicks) else "—"
        L.append(f"| 클릭 | {clicks if clicks is not None else '—'} | {oclicks if oclicks is not None else '미입력'} | {diff if diff is not None else '—'} | {match} |")
        L.append(f"| 주문 | — | {oorders if oorders is not None else '미입력'} | — | — |")
        L.append(f"| 판매액 | — | {f'{int(sales):,}원' if isinstance(sales, (int, float)) else '미입력'} | — | — |")
        L.append(f"| 예상 수수료 | — | {f'{int(comm):,}원' if isinstance(comm, (int, float)) else '미입력'} | — | — |")
        L.append("")
        obd = off.get("by_day") or {}
        if obd:
            L.append("| 날짜 | 우리 `/go` 클릭 | 공식 클릭 | 공식 주문 | 공식 판매액 |")
            L.append("|---|---:|---:|---:|---:|")
            for d in sorted(set(list(clicks_by_day.keys()) + list(obd.keys()))):
                o = obd.get(d) or {}
                L.append(f"| {d} | {clicks_by_day.get(d, 0)} | {o.get('clicks', '—')} | {o.get('orders', '—')} | {o.get('sales_krw', '—')} |")
            L.append("")
        if diff not in (None, 0):
            L.append(f"- 차이 {abs(diff)}건 해석: 우리 클릭에는 ① 자체 검증(curl·테스트, src=`day5_verify` 등) ② 봇·에이전트 크롤링의 `/go` 요청 ③ 쿠팡 측 집계 지연·중복 제거·무효 클릭이 포함될 수 있고, 반대로 쿠팡 앱·직접 링크 경유는 우리 `/go`를 거치지 않습니다.")
            L.append("")
    else:
        L.append("- **공식 리포트 미입력** — 쿠팡 파트너스 대시보드에서 아래 파일을 만들어 다시 실행하면 비교표가 채워집니다.")
        L.append("  - 경로: `work/metrics/coupang_partners_report.json`")
        L.append("  - 형식: `{\"period\": \"2026-12-25 ~ 2026-12-27\", \"as_of\": \"...\", \"source\": \"Coupang Partners\", \"clicks\": 0, \"orders\": 0, \"sales_krw\": 0, \"commission_krw\": 0, \"by_day\": {\"2026-12-27\": {\"clicks\": 0, \"orders\": 0, \"sales_krw\": 0}}}`")
        L.append("  - 실행: `python3 scripts/metrics_snapshot.py --weekly-report --official-report work/metrics/coupang_partners_report.json`")
        L.append("")
    L.append(f"- 현재 우리 `/go` 누적 클릭: **{clicks if clicks is not None else '—'}** (이번 세션 {sess.get('affiliate_clicks', '—')}) · 범위별 {json.dumps(clicks_by_scope, ensure_ascii=False)} · 유입원 {json.dumps(clicks_by_source, ensure_ascii=False)}")
    L.append("- 유의: 시드의 과거 클릭 44건은 src·대상별 집계가 없고, Day 5 검증(`day5_verify` 4건)은 자체 확인용 클릭입니다.")
    L.append("")

    # ---------------- 5. 스냅샷 추이 ----------------
    L.append("## 5. 스냅샷 추이")
    L.append("")
    L.append("| 시각 | AI Mall 누적 요청 | `/go` 클릭 | MCP 호출 | K-SpecHub 누적 히트 | K-SpecHub MCP |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for s in snaps[-12:]:
        _, _, c, _ = _latest_am(s)
        k = _ks_metrics(s)
        L.append(f"| {s.get('at')} | {c.get('total_requests', '—')} | {c.get('affiliate_clicks', '—')} | {c.get('mcp_calls', '—')} | {k['hits'] if k['hits'] is not None else '—'} | {k['mcp'] if k['mcp'] is not None else '—'} |")
    L.append("")
    L.append("> Render 무료 플랜은 재배포·재시작 시 세션 로그가 초기화되어, 누적은 `data/stats_seed.json`(시드) + 이번 세션으로 계산합니다. 재배포 사이 유실 구간은 시드에 없으면 빠집니다. IP·User-Agent 원문은 저장하지 않습니다.")
    L.append("")
    return "\n".join(L)


def write_weekly_report(out_dir: Path, report_path: Path | None = None,
                        official_path: str | Path | None = None) -> tuple[Path, str]:
    snaps = load_snapshots(out_dir)
    if official_path is None:
        default_off = Path(out_dir) / "coupang_partners_report.json"
        official_path = default_off if default_off.exists() else None
    official = load_official_report(official_path)
    text = build_weekly_report(snaps, official)
    path = report_path or (Path(out_dir) / WEEKLY_REPORT_NAME)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path, text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI Mall + K-SpecHub 일일 지표 스냅샷")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="스냅샷 저장 폴더 (기본: <workspace>/work/metrics)")
    ap.add_argument("--seed-path", default=str(DEFAULT_SEED_PATH), help="AI Mall 누적 시드 경로")
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--update-seed", action="store_true", help="라이브 누적치로 data/stats_seed.json 갱신")
    ap.add_argument("--weekly-report", action="store_true", help="주간 결산 리포트(week1-summary.md) 생성")
    ap.add_argument("--weekly-path", default=None, help="주간 결산 리포트 경로 (기본: <out-dir>/week1-summary.md)")
    ap.add_argument("--official-report", default=None, help="쿠팡 파트너스 공식 리포트 JSON 경로 (선택)")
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
    if args.weekly_report:
        official_path = args.official_report
        if official_path is None:
            default_off = out_dir / "coupang_partners_report.json"
            official_path = default_off if default_off.exists() else None
        wpath, _ = write_weekly_report(out_dir, Path(args.weekly_path) if args.weekly_path else None, official_path)
        lines.append(f"  주간 결산 리포트: {wpath}")
    if not args.quiet:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
