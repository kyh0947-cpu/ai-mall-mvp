"""AI Mall MVP — 유입·MCP 호출 통계 (개인 식별 정보 저장 없음).

- 저장: logs/requests.jsonl (한 줄 = 이벤트 1건). IP·User-Agent 원문은 저장하지 않고
  봇/에이전트 그룹(분류값)·경로 그룹·상태코드·응답시간·MCP 툴 이름만 기록한다.
- Render 무료 플랜은 파일시스템이 임시(ephemeral)라 재배포 시 초기화될 수 있다.
  → data/stats_seed.json (누적 시드)을 읽어 /data/stats.json·/stats 에
    '이번 배포 세션(session)' vs '누적 기준(cumulative = 시드 + 이번 세션)'을 함께 표기한다.
    (시드는 scripts/metrics_snapshot.py --update-seed 로 갱신)
"""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from config import DATA_DIR, LOGS_DIR

KST = timezone(timedelta(hours=9))
DEFAULT_SEED_PATH = DATA_DIR / "stats_seed.json"
_COUNTER_KEYS = ("total_requests", "mcp_calls", "mcp_errors", "affiliate_clicks")
_MAP_KEYS = (
    "by_group", "by_agent", "by_status", "by_day", "mcp_tools",
    "affiliate_clicks_by_day", "affiliate_clicks_by_target", "affiliate_clicks_by_scope",
    "affiliate_clicks_by_category", "affiliate_clicks_by_source", "affiliate_clicks_by_agent",
)

_BOT_PATTERNS: list[tuple[str, str]] = [
    ("GPTBot", r"gptbot"),
    ("OAI-SearchBot", r"oai-searchbot"),
    ("ChatGPT-User", r"chatgpt-user"),
    ("ClaudeBot", r"claudebot"),
    ("Claude-User", r"claude-user"),
    ("PerplexityBot", r"perplexitybot"),
    ("Perplexity-User", r"perplexity-user"),
    ("Gemini", r"gemini|google-extended|googleother"),
    ("Googlebot", r"googlebot"),
    ("bingbot", r"bingbot|bingpreview"),
    ("Naver", r"naverbot|yeti|naver"),
    ("Daum", r"daum|kakao"),
    ("CCBot", r"ccbot"),
    ("Bytespider", r"bytespider"),
    ("Amazonbot", r"amazonbot"),
    ("Applebot", r"applebot"),
    ("MCP-client", r"mcp|modelcontextprotocol|claude-desktop|cursor|cline|windsurf"),
    ("python-httpx", r"python-httpx|httpx/|python-requests|aiohttp|urllib"),
    ("curl", r"^curl/"),
    ("node", r"node-fetch|undici|axios|node"),
]

_UA_BROWSERS: list[tuple[str, str]] = [
    ("Chrome", r"chrome/"), ("Safari", r"safari/"), ("Firefox", r"firefox/"), ("Edg", r"edg/"),
]


def classify_agent(user_agent: str) -> str:
    ua = (user_agent or "").lower()
    for name, pat in _BOT_PATTERNS:
        if re.search(pat, ua):
            return name
    for name, pat in _UA_BROWSERS:
        if re.search(pat, ua):
            return name
    return "other"


def path_group(path: str) -> str:
    p = path or "/"
    if p == "/":
        return "home"
    if p in ("/mcp", "/.well-known/mcp.json"):
        return "mcp"
    if p.startswith("/go/"):
        return "go_redirect"
    if p == "/llms.txt":
        return "llms"
    if p.startswith("/p/"):
        return "product_md" if p.endswith(".md") else "product_html"
    if p.startswith("/c/"):
        return "category_md" if p.endswith(".md") else "category_html"
    if p.startswith("/for") or p.startswith("/vs") or p.startswith("/chain"):
        if p.startswith("/chain"):
            return "chain_md" if p.endswith(".md") else "chain_html"
        return "for_vs_html"
    if p.startswith("/guides"):
        return "guides"
    if p.startswith("/compare") or p.startswith("/recommend") or p.startswith("/verify") or p.startswith("/compatibility"):
        return "engine_ui"
    if p.startswith("/stats"):
        return "stats"
    if p.startswith("/data/") or p.startswith("/sitemap") or p.startswith("/robots") or p.startswith("/ads.txt"):
        return "machine_files"
    if p.startswith("/about") or p.startswith("/privacy") or p.startswith("/search"):
        return "static_pages"
    if p in ("/health",):
        return "health"
    return "other"


class Stats:
    def __init__(self, log_path: Path | None = None, seed_path: Path | str | None = None):
        self.log_path = Path(log_path) if log_path is not None else (LOGS_DIR / "requests.jsonl")
        self.seed_path = Path(seed_path) if seed_path is not None else DEFAULT_SEED_PATH
        self.session_started_at = datetime.now(KST).isoformat(timespec="seconds")
        self._lock = threading.Lock()
        self.data: dict[str, Any] = {
            "total_requests": 0,
            "by_group": {},
            "by_agent": {},
            "by_status": {},
            "by_day": {},
            "mcp_tools": {},
            "mcp_calls": 0,
            "mcp_errors": 0,
            "affiliate_clicks": 0,
            "affiliate_clicks_by_day": {},
            "affiliate_clicks_by_target": {},
            "affiliate_clicks_by_scope": {},
            "affiliate_clicks_by_category": {},
            "affiliate_clicks_by_source": {},
            "affiliate_clicks_by_agent": {},
            "response_ms_sum": 0.0,
            "early_observation": None,
        }
        self.seed: dict[str, Any] | None = self._load_seed()
        self._load_existing()

    def _load_seed(self) -> dict[str, Any] | None:
        """data/stats_seed.json — 재배포로 logs/requests.jsonl 이 초기화되기 전 누적 스냅샷."""
        try:
            if self.seed_path and self.seed_path.exists():
                raw = json.loads(self.seed_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
        except (OSError, json.JSONDecodeError):
            pass
        return None

    def _cumulative(self, d: dict[str, Any]) -> dict[str, Any]:
        seed = self.seed or {}
        base = seed.get("cumulative") if isinstance(seed.get("cumulative"), dict) else {}
        out: dict[str, Any] = {"seed_loaded": bool(base), "seed_as_of": seed.get("as_of"),
                               "seed_sources": seed.get("sources") or []}
        for k in _COUNTER_KEYS:
            try:
                out[k] = int(base.get(k) or 0) + int(d.get(k) or 0)
            except (TypeError, ValueError):
                out[k] = int(d.get(k) or 0)
        for k in _MAP_KEYS:
            m: dict[str, int] = {}
            for src in (base.get(k) or {}, d.get(k) or {}):
                if not isinstance(src, dict):
                    continue
                for kk, vv in src.items():
                    try:
                        m[str(kk)] = m.get(str(kk), 0) + int(vv or 0)
                    except (TypeError, ValueError):
                        continue
            out[k] = m
        return out

    def _empty(self) -> dict[str, Any]:
        return {
            "total_requests": 0, "by_group": {}, "by_agent": {}, "by_status": {}, "by_day": {},
            "mcp_tools": {}, "mcp_calls": 0, "mcp_errors": 0, "response_ms_sum": 0.0,
            "affiliate_clicks": 0, "affiliate_clicks_by_day": {}, "affiliate_clicks_by_target": {},
            "affiliate_clicks_by_scope": {}, "affiliate_clicks_by_category": {},
            "affiliate_clicks_by_source": {}, "affiliate_clicks_by_agent": {},
        }

    def _load_existing(self) -> None:
        if not self.log_path.exists():
            return
        try:
            with self.log_path.open(encoding="utf-8") as f:
                for line in f:
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    self._apply(ev)
        except OSError:
            pass

    def _apply(self, ev: dict[str, Any]) -> None:
        t = ev.get("type")
        if t == "request":
            self.data["total_requests"] += 1
            for k, field in (("by_group", "group"), ("by_agent", "agent"), ("by_status", "status"), ("by_day", "day")):
                key = str(ev.get(field) or "unknown")
                self.data[k][key] = self.data[k].get(key, 0) + 1
            self.data["response_ms_sum"] += float(ev.get("ms") or 0)
        elif t == "mcp_tool":
            name = ev.get("tool") or "unknown"
            self.data["mcp_calls"] += 1
            self.data["mcp_tools"][name] = self.data["mcp_tools"].get(name, 0) + 1
            if not ev.get("ok", True):
                self.data["mcp_errors"] += 1
        elif t == "affiliate_click":
            self.data["affiliate_clicks"] += 1
            for k, field in (("affiliate_clicks_by_day", "day"), ("affiliate_clicks_by_target", "target"),
                             ("affiliate_clicks_by_scope", "scope"), ("affiliate_clicks_by_category", "category"),
                             ("affiliate_clicks_by_source", "src"), ("affiliate_clicks_by_agent", "agent")):
                key = str(ev.get(field) or "unknown")
                self.data[k][key] = self.data[k].get(key, 0) + 1

    def _append(self, ev: dict[str, Any]) -> None:
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def record_request(self, path: str, status: int, user_agent: str, ms: float) -> None:
        ev = {
            "type": "request", "ts": datetime.now(KST).isoformat(timespec="seconds"),
            "group": path_group(path), "agent": classify_agent(user_agent), "status": int(status),
            "ms": round(ms, 1), "day": datetime.now(KST).strftime("%Y-%m-%d"),
        }
        with self._lock:
            self._apply(ev)
            self._append(ev)

    def record_mcp_tool(self, tool: str, ok: bool, seconds: float) -> None:
        ev = {"type": "mcp_tool", "ts": datetime.now(KST).isoformat(timespec="seconds"),
              "tool": tool, "ok": bool(ok), "ms": round(seconds * 1000, 1)}
        with self._lock:
            self._apply(ev)
            self._append(ev)

    def record_affiliate_click(self, *, target: str, target_type: str, scope: str | None, category: str | None,
                               src: str | None = None, user_agent: str = "", referer_path: str = "",
                               has_product_link: bool = False) -> None:
        """ /go/ 리다이렉트 클릭 1건 기록 — IP·UA 원문은 저장하지 않는다. """
        now = datetime.now(KST)
        ev = {
            "type": "affiliate_click", "ts": now.isoformat(timespec="seconds"), "day": now.strftime("%Y-%m-%d"),
            "target": target, "target_type": target_type, "scope": scope or "unknown",
            "category": category or "unknown", "src": (src or "direct")[:32],
            "agent": classify_agent(user_agent), "referer_group": path_group(referer_path) if referer_path else "direct",
            "product_link_registered": bool(has_product_link),
        }
        with self._lock:
            self._apply(ev)
            self._append(ev)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            d = json.loads(json.dumps(self.data))
        avg = round(d["response_ms_sum"] / d["total_requests"], 1) if d["total_requests"] else None
        d["avg_response_ms"] = avg
        d["by_day"] = dict(sorted(d["by_day"].items())[-14:])
        d["by_group"] = dict(sorted(d["by_group"].items(), key=lambda kv: -kv[1]))
        d["by_agent"] = dict(sorted(d["by_agent"].items(), key=lambda kv: -kv[1]))
        d["affiliate_clicks_by_target"] = dict(sorted(d["affiliate_clicks_by_target"].items(), key=lambda kv: -kv[1])[:30])
        d["affiliate_clicks_by_day"] = dict(sorted(d["affiliate_clicks_by_day"].items())[-14:])
        d.pop("response_ms_sum", None)
        # 이번 배포 세션(프로세스 시작 이후) vs 누적 기준(시드 + 이번 세션)
        session = {"started_at": self.session_started_at, "total_requests": d["total_requests"],
                   "mcp_calls": d["mcp_calls"], "mcp_errors": d["mcp_errors"],
                   "affiliate_clicks": d["affiliate_clicks"], "avg_response_ms": avg}
        cum = self._cumulative(d)
        cum["by_day"] = dict(sorted(cum["by_day"].items())[-14:])
        cum["by_group"] = dict(sorted(cum["by_group"].items(), key=lambda kv: -kv[1]))
        cum["by_agent"] = dict(sorted(cum["by_agent"].items(), key=lambda kv: -kv[1]))
        cum["affiliate_clicks_by_target"] = dict(sorted(cum["affiliate_clicks_by_target"].items(), key=lambda kv: -kv[1])[:30])
        d["session"] = session
        d["cumulative"] = cum
        d["session_started_at"] = self.session_started_at
        d["stats_basis"] = ("최상위 합계(total_requests·mcp_calls·affiliate_clicks 등)는 '이번 배포 세션'(프로세스 시작 이후), "
                            "cumulative 는 '누적 기준'(data/stats_seed.json 시드 + 이번 세션)입니다. "
                            "Render 무료 플랜 재배포 시 logs/requests.jsonl(세션 파일)은 초기화되고, 재배포 사이 구간은 시드에 없으면 빠집니다.")
        d["note"] = "IP 주소·User-Agent 원문은 저장하지 않습니다. 봇/에이전트 분류·경로 그룹·상태코드·MCP 툴 이름·제휴 클릭 대상만 집계합니다."
        d["persistence"] = ("logs/requests.jsonl(이번 세션) + data/stats_seed.json(누적 시드). "
                            "Render 무료 플랜은 재배포·재시작 시 세션 파일이 초기화됩니다 — 시드로 누적 기준을 이어갑니다.")
        d["generated_at"] = datetime.now(KST).isoformat(timespec="seconds")
        d.pop("early_observation", None)
        return d
