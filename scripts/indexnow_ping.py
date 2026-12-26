#!/usr/bin/env python3
"""IndexNow 제출 스크립트 — AI Mall (Bing + Naver + IndexNow 공용).

IndexNow 규격(https://www.indexnow.org/documentation):
  POST https://<endpoint>/indexnow
  Content-Type: application/json; charset=utf-8
  { "host": "...", "key": "...", "keyLocation": "https://<host>/<key>.txt", "urlList": ["https://<host>/...", ...] }
  - urlList 최대 10,000개, host 와 같은 호스트만, key 는 8~128자 [a-zA-Z0-9-],
    keyLocation 파일에 key 값이 그대로 서빙돼야 한다(서버: GET /{key}.txt).
  - Google 은 IndexNow 미참여(사이트맵·GSC 별도). Bing·Naver·Yandex 등 참여.

URL 목록은 서버의 `/sitemap.xml` 과 같은 생성기(`server.sitemap_urls`)에서 가져온다.
`--from-live-sitemap` 을 주면 실제 배포된 `https://{host}/sitemap.xml` 을 내려받아
그 <loc> 목록을 그대로 제출한다(로컬 목록과 개수 차이도 함께 보고).

사용법:
  python3 scripts/indexnow_ping.py                 # DRY-RUN(기본): 페이로드 생성·검증만, 전송 없음
  python3 scripts/indexnow_ping.py --live          # Bing + Naver + 공용 IndexNow 로 실제 제출
  python3 scripts/indexnow_ping.py --live --check-key   # 제출 전 keyLocation 서빙 확인
  python3 scripts/indexnow_ping.py --from-live-sitemap  # 배포된 sitemap.xml 의 <loc> 을 사용
  python3 scripts/indexnow_ping.py --include-md    # .md 미러 URL 도 함께 포함
  python3 scripts/indexnow_ping.py --self-test     # 검증기 자체 테스트(네트워크 없음)

환경변수 INDEXNOW_KEY 가 있으면 indexnow.json 의 key 를 덮어쓴다(서버의 GET /{key}.txt 도 같은 규칙).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONFIG_FILE = ROOT / "indexnow.json"
PREVIEW_FILE = ROOT / "data" / "indexnow_payload_preview.json"
KEY_RE = re.compile(r"^[A-Za-z0-9-]{8,128}$")
MAX_URLS = 10_000
MD_PREFIXES = ("/p/", "/c/", "/guides/", "/for/", "/vs/", "/chain/")


def load_config(path: Path = CONFIG_FILE) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"indexnow.json 이 없습니다: {path}")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    env_key = os.environ.get("INDEXNOW_KEY", "").strip()
    if env_key:
        cfg["key"] = env_key
        host = str(cfg.get("host") or "").strip().rstrip("/")
        if host:
            cfg["key_location"] = f"https://{host}/{env_key}.txt"
    cfg.setdefault("key_location", f"https://{cfg.get('host', '').strip().rstrip('/')}/{cfg.get('key', '')}.txt")
    return cfg


def local_sitemap_paths() -> list[str]:
    """로컬 sitemap.xml 과 같은 경로 목록(서버 생성기 공유)."""
    from server import sitemap_urls
    from schema import load_catalog
    catalog = load_catalog()
    return [p for p, _prio, _freq in sitemap_urls(catalog)]


def fetch_live_sitemap(host: str, timeout: float = 30.0) -> list[str]:
    """배포된 https://{host}/sitemap.xml 의 <loc> 목록."""
    import httpx

    url = f"https://{host.strip().rstrip('/')}/sitemap.xml"
    r = httpx.get(url, timeout=timeout, follow_redirects=True)
    r.raise_for_status()
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r.text)
    return [u.strip() for u in locs]


def _with_md(paths: list[str]) -> list[str]:
    out: list[str] = []
    for p in paths:
        out.append(p)
        if p != "/" and not p.endswith(".md") and p.startswith(MD_PREFIXES):
            out.append(p + ".md")
    return out


def build_url_list(host: str, paths: list[str], *, include_md: bool = False, limit: int | None = None) -> list[str]:
    base = f"https://{host.strip().rstrip('/')}"
    ps = _with_md(paths) if include_md else list(paths)
    urls: list[str] = []
    seen: set[str] = set()
    for p in ps:
        u = p if p.startswith("https://") else f"{base}{p if p.startswith('/') else '/' + p}"
        if u not in seen:
            seen.add(u)
            urls.append(u)
    if limit is not None:
        urls = urls[:limit]
    return urls


def build_payload(cfg: dict[str, Any], url_list: list[str]) -> dict[str, Any]:
    key = cfg["key"]
    host = str(cfg["host"]).strip().rstrip("/")
    key_location = cfg.get("key_location") or f"https://{host}/{key}.txt"
    return {"host": host, "key": key, "keyLocation": key_location, "urlList": url_list}


def validate_payload(payload: dict[str, Any]) -> list[str]:
    """IndexNow 페이로드 형식 검증. 문제 목록(빈 리스트 = 통과)."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["payload must be a JSON object"]
    for required in ("host", "key", "keyLocation", "urlList"):
        if required not in payload:
            errors.append(f"missing required field: {required}")
    if errors:
        return errors
    host, key, key_location, url_list = payload["host"], payload["key"], payload["keyLocation"], payload["urlList"]
    if not isinstance(host, str) or not host or "/" in host or ":" in host:
        errors.append("host must be a bare hostname (no scheme, no path, no port)")
    if not isinstance(key, str) or not KEY_RE.match(key):
        errors.append("key must match ^[A-Za-z0-9-]{8,128}$")
    if not isinstance(key_location, str) or not key_location.startswith("https://"):
        errors.append("keyLocation must be an https URL")
    else:
        kl_host = key_location.split("://", 1)[1].split("/", 1)[0]
        if kl_host != host:
            errors.append(f"keyLocation host ({kl_host}) must equal host ({host})")
        if not key_location.endswith(f"/{key}.txt"):
            errors.append("keyLocation must end with /{key}.txt")
    if not isinstance(url_list, list) or not url_list:
        errors.append("urlList must be a non-empty array")
        return errors
    if len(url_list) > MAX_URLS:
        errors.append(f"urlList exceeds {MAX_URLS} URLs ({len(url_list)})")
    if len(set(url_list)) != len(url_list):
        errors.append("urlList contains duplicate URLs")
    for u in url_list:
        if not isinstance(u, str) or not u.startswith("https://"):
            errors.append(f"URL must be https: {u!r}")
            continue
        u_host = u.split("://", 1)[1].split("/", 1)[0]
        if u_host != host:
            errors.append(f"URL host mismatch: {u}")
        if " " in u or "?" in u or "#" in u:
            errors.append(f"URL should not contain spaces/query/fragment: {u}")
    return errors


def run_self_test(cfg: dict[str, Any]) -> int:
    urls = build_url_list(str(cfg["host"]), local_sitemap_paths(), limit=20)
    payload = build_payload(cfg, urls)
    host = cfg["host"]
    cases: list[tuple[str, dict[str, Any], bool]] = [
        ("정상 페이로드", payload, True),
        ("host 불일치 URL", {**payload, "urlList": payload["urlList"] + ["https://evil.example/x"]}, False),
        ("빈 urlList", {**payload, "urlList": []}, False),
        ("잘못된 key(짧음)", {**payload, "key": "abc"}, False),
        ("http URL", {**payload, "urlList": [f"http://{host}/a"]}, False),
        ("중복 URL", {**payload, "urlList": [payload["urlList"][0], payload["urlList"][0]]}, False),
        ("query 포함 URL", {**payload, "urlList": [f"https://{host}/a?x=1"]}, False),
        ("keyLocation 불일치", {**payload, "keyLocation": f"https://{host}/other.txt"}, False),
        ("필드 누락", {k: v for k, v in payload.items() if k != "urlList"}, False),
    ]
    failed = 0
    for name, p, expect_ok in cases:
        errs = validate_payload(p)
        ok = (len(errs) == 0) == expect_ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: errors={len(errs)}" + (f" → {errs[0]}" if errs else ""))
        if not ok:
            failed += 1
    print(f"\nself-test: {len(cases) - failed}/{len(cases)} passed")
    return 0 if failed == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="IndexNow 제출 (Bing + Naver) — AI Mall")
    ap.add_argument("--live", action="store_true", help="실제로 엔드포인트에 POST (미지정 시 dry-run)")
    ap.add_argument("--limit", type=int, default=None, help="제출 URL 수 제한")
    ap.add_argument("--include-md", action="store_true", help=".md 미러 URL 도 함께 제출")
    ap.add_argument("--from-live-sitemap", action="store_true", help="배포된 https://{host}/sitemap.xml 의 <loc> 사용")
    ap.add_argument("--check-key", action="store_true", help="keyLocation 파일 서빙 확인(GET)")
    ap.add_argument("--self-test", action="store_true", help="검증기 자체 테스트만 실행")
    ap.add_argument("--config", default=str(CONFIG_FILE))
    args = ap.parse_args(argv)

    cfg = load_config(Path(args.config))
    if args.self_test:
        return run_self_test(cfg)

    host = str(cfg.get("host") or "").strip().rstrip("/")
    local_paths = local_sitemap_paths()
    if args.from_live_sitemap:
        try:
            locs = fetch_live_sitemap(host)
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR] 배포된 sitemap.xml 을 가져오지 못했습니다: {e!r}")
            return 2
        url_list = build_url_list(host, locs, include_md=args.include_md, limit=args.limit)
        print(f"live sitemap: {len(locs)}개 <loc> (로컬 생성 목록 {len(local_paths)}개)")
    else:
        url_list = build_url_list(host, local_paths, include_md=args.include_md, limit=args.limit)
        print(f"local sitemap: {len(local_paths)}개 경로 → URL {len(url_list)}개")

    payload = build_payload(cfg, url_list)
    errors = validate_payload(payload)

    print("== AI Mall IndexNow ==")
    print(f"host       : {payload['host']}")
    print(f"key        : {payload['key'][:6]}…({len(payload['key'])}자)")
    print(f"keyLocation: {payload['keyLocation']}")
    print(f"urlList    : {len(payload['urlList'])}개 (최대 {MAX_URLS})")
    print("샘플 URL   :", payload["urlList"][:3], "...")
    print("형식 검증  :", "통과" if not errors else f"실패 {len(errors)}건")
    for e in errors[:10]:
        print("   -", e)

    if args.live:
        if errors:
            print("검증 실패로 전송하지 않음.")
            return 1
        import httpx

        endpoints: dict[str, str] = cfg.get("endpoints") or {
            "bing": "https://www.bing.com/indexnow",
            "naver": "https://searchadvisor.naver.com/indexnow",
            "indexnow_shared": "https://api.indexnow.org/indexnow",
        }
        all_ok = True
        if args.check_key:
            try:
                kr = httpx.get(payload["keyLocation"], timeout=20.0, follow_redirects=True)
                ok = kr.status_code == 200 and kr.text.strip() == payload["key"]
                print(f"[{'OK' if ok else 'FAIL'}] key 파일 서빙 확인: HTTP {kr.status_code} {payload['keyLocation']}")
                all_ok = all_ok and ok
                if not ok:
                    print("key 파일이 서빙되지 않아 IndexNow 제출을 중단합니다.")
                    return 2
            except Exception as e:  # noqa: BLE001
                print(f"[ERROR] key 파일 확인: {e!r}")
                return 2
        for name, ep in endpoints.items():
            try:
                r = httpx.post(ep, json=payload, headers={"Content-Type": "application/json; charset=utf-8"}, timeout=30.0)
                accepted = r.status_code in (200, 202)
                all_ok = all_ok and accepted
                print(f"[{'ACCEPTED' if accepted else 'FAILED'}] {name}: HTTP {r.status_code} {r.text[:120]}")
            except Exception as e:  # noqa: BLE001
                all_ok = False
                print(f"[ERROR] {name}: {e!r}")
        return 0 if all_ok else 2

    PREVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"DRY-RUN — 전송하지 않았습니다. 페이로드 미리보기 저장: {PREVIEW_FILE}")
    print("엔드포인트:", ", ".join(f"{k}={v}" for k, v in (cfg.get("endpoints") or {}).items()))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
