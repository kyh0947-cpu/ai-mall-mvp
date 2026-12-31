"""AI Mall MVP — FastAPI 서버 (사람용 HTML + AI 에이전트용 표면).

실행:
  pip install -r requirements.txt
  uvicorn server:app --host 0.0.0.0 --port 8000

표면:
  사람용: /, /c/{cat}, /p/{id}, /compare, /recommend, /verify, /compatibility, /guides, /guides/{slug}, /for, /for/{profile}, /vs, /vs/{slug}, /chain, /chain/{slug}, /search, /about, /privacy, /stats
  AI용  : /llms.txt, /.well-known/mcp.json, POST /mcp, /c/{cat}.md, /p/{id}.md, /guides/{slug}.md, /for/{profile}.md, /vs/{slug}.md, /chain.md, /chain/{slug}.md, /catalog.md, /index.md,
          /data/products.json, /data/products/{id}.json, /sitemap.xml, /robots.txt, /data/stats.json, /{indexnow_key}.txt
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from config import COUPANG_DISCLOSURE_HTML, INDEXNOW_CONFIG_PATH, PRODUCTS_PATH, settings
from engine import (_brief, affiliate_target_for_category, affiliate_target_for_product, purchase_links_for, tool_verify_option_trap, with_coupang_subid,
                    aliexpress_global_links, aliexpress_keyword_for_product, aliexpress_link_for)
from guides import GUIDE_BY_SLUG, GUIDES
from mcp_tools import (
    DEFAULT_PROTOCOL,
    SERVER_NAME,
    SERVER_VERSION,
    TOOLS,
    handle_jsonrpc,
    llms_directory_txt,
    llms_txt,
    mcp_well_known,
)
from render import (
    SITE,
    ads_ctx,
    alternates_for,
    catalog_md,
    catalog_md_en,
    chain_en_md,
    chain_index_en_md,
    data_updated_en,
    category_md,
    chain_index_md,
    chain_md,
    data_updated,
    for_profile_md,
    guide_md,
    product_md,
    render_about,
    render_category,
    render_chain,
    render_chain_index,
    render_compare,
    render_compatibility,
    render_error,
    render_for_index,
    render_for_profile,
    render_guide,
    render_guides,
    render_about_en,
    render_chain_en,
    render_chain_index_en,
    render_home,
    render_home_en,
    render_not_found,
    render_not_found_en,
    render_solve_en,
    render_privacy,
    render_product,
    render_recommend,
    render_scenario,
    render_search,
    render_stats,
    render_tool_airline,
    render_tool_airline_en,
    render_tool_charging,
    render_tool_dock_en,
    render_tool_epr_en,
    render_tool_hub_power_en,
    render_tool_no_display_en,
    render_tool_ccc_en,
    render_tool_samsung_pps_en,
    render_tool_power_sharing_en,
    render_verify,
    render_vs,
    render_vs_index,
    scenario_md,
    solve_en_md,
    tool_airline_en_md,
    tool_dock_en_md,
    tool_epr_en_md,
    tool_hub_power_en_md,
    tool_no_display_en_md,
    tool_ccc_en_md,
    tool_samsung_pps_en_md,
    tool_power_sharing_en_md,
    vs_md,
    EN_ONLY_TOOL_URLS,
)
from comparisons import curated_pairs
from chains import list_chains
from guide_pages import (GUIDE_EN_PAGES, GUIDE_EN_PATHS, GUIDE_INDEX_PATH, guide_cards, guide_en_md,
                         guides_index_en_md, render_guide_en, render_guides_index_en)
import semi_mcp
import semi_mosfet
import semi_ldo
from semi_pages import (SEMI_INDEX_PATH, render_semi_compare_en, render_semi_index_en, render_semi_part_en,
                        semi_compare_md, semi_index_md, semi_part_md)
from mosfet_pages import (render_mosfet_compare_en, render_mosfet_index_en, render_mosfet_part_en,
                          mosfet_compare_md, mosfet_index_md, mosfet_part_md)
from ldo_pages import (render_ldo_compare_en, render_ldo_index_en, render_ldo_part_en,
                       ldo_compare_md, ldo_index_md, ldo_part_md)
from charging import list_device_profiles
from schema import Catalog, load_catalog, product_url, url_id
from stats import Stats
from taxonomy import CATEGORIES, CATEGORY_ORDER, USE_CASES

APP_VERSION = "0.16.0"
APP_TITLE = "AI Mall — Compatibility, Option-Trap & Wh Verification Engine"

app = FastAPI(title=APP_TITLE, version=APP_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
stats = Stats()

_catalog_cache: dict[str, Any] = {"catalog": None, "mtime": None}


def get_catalog() -> Catalog:
    try:
        mtime = PRODUCTS_PATH.stat().st_mtime
    except OSError:
        mtime = None
    if _catalog_cache["catalog"] is None or _catalog_cache["mtime"] != mtime:
        _catalog_cache["catalog"] = load_catalog(PRODUCTS_PATH)
        _catalog_cache["mtime"] = mtime
    return _catalog_cache["catalog"]


def base_url(request: Request) -> str:
    env = settings.site_base_url
    if env:
        return env
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host}".rstrip("/")


def indexnow_config() -> dict[str, Any]:
    """indexnow.json 로드(없으면 빈 dict). INDEXNOW_KEY 환경변수가 key 를 덮어쓴다."""
    cfg: dict[str, Any] = {}
    if INDEXNOW_CONFIG_PATH.exists():
        try:
            cfg = json.loads(INDEXNOW_CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cfg = {}
    key = settings.indexnow_key_env or str(cfg.get("key") or "").strip()
    host = str(cfg.get("host") or "").strip().rstrip("/")
    return {"host": host, "key": key, "key_location": str(cfg.get("key_location") or (f"https://{host}/{key}.txt" if host and key else ""))}

class TimingStatsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - t0) * 1000
        path = request.url.path
        if path not in ("/favicon.ico", "/data/stats.json") and not path.startswith("/stats"):
            try:
                stats.record_request(path, response.status_code, request.headers.get("user-agent", ""), ms)
            except Exception:  # 통계 실패가 응답을 막지 않는다
                pass
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response


app.add_middleware(TimingStatsMiddleware)


def _html(content: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(content, status_code=status, headers={"Cache-Control": "public, max-age=300"})


def _md(content: str) -> Response:
    return Response(content, media_type="text/markdown; charset=utf-8",
                    headers={"Cache-Control": "public, max-age=600", "X-Robots-Tag": "index, follow"})


# ---------------------------------------------------------------------------
# 사람용 HTML
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """English-first home (Day 6, v0.6.0). Korean home moved to /ko."""
    return _html(render_home_en(get_catalog(), base_url(request)))


@app.get("/ko", response_class=HTMLResponse)
def home_ko(request: Request):
    """Korean home (preserved from / — all Korean URLs remain intact)."""
    b = base_url(request)
    return _html(render_home(get_catalog(), b, path="/ko", alternates=alternates_for(b, "/", "/ko")))


@app.get("/en")
def en_root(request: Request):
    return RedirectResponse(f"{base_url(request)}/", status_code=302)


@app.get("/c/{category}.md")
def category_markdown(category: str, request: Request):
    catalog = get_catalog()
    if category not in CATEGORIES:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(category_md(catalog, category, base_url(request)))


@app.get("/c/{category}", response_class=HTMLResponse)
def category_page(category: str, request: Request):
    html, status = render_category(get_catalog(), base_url(request), category, dict(request.query_params))
    return _html(html, status)


@app.get("/p/{key}.md")
def product_markdown(key: str, request: Request):
    catalog = get_catalog()
    p = catalog.find(key)
    if not p:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(product_md(catalog, p, base_url(request)))


@app.get("/p/{key}", response_class=HTMLResponse)
def product_page(key: str, request: Request):
    html, status = render_product(get_catalog(), base_url(request), key)
    return _html(html, status)


@app.get("/compare", response_class=HTMLResponse)
def compare_page(request: Request):
    qp = request.query_params
    ids = qp.getlist("ids") or qp.getlist("id") or []
    if not ids and qp.get("product_ids"):
        ids = [x.strip() for x in qp["product_ids"].split(",") if x.strip()]
    use_case = qp.get("use_case") or None
    budget = None
    if qp.get("budget_krw"):
        try:
            budget = int(float(qp["budget_krw"]))
        except ValueError:
            budget = None
    return _html(render_compare(get_catalog(), base_url(request), ids, use_case, budget))


@app.get("/recommend", response_class=HTMLResponse)
def recommend_page(request: Request):
    return _html(render_recommend(get_catalog(), base_url(request), dict(request.query_params)))


@app.get("/verify", response_class=HTMLResponse)
def verify_page(request: Request):
    return _html(render_verify(get_catalog(), base_url(request), dict(request.query_params)))


@app.get("/compatibility", response_class=HTMLResponse)
def compatibility_page(request: Request):
    return _html(render_compatibility(get_catalog(), base_url(request), dict(request.query_params)))


@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request):
    return _html(render_search(get_catalog(), base_url(request), dict(request.query_params)))


@app.get("/guides", response_class=HTMLResponse)
def guides_page(request: Request):
    return _html(render_guides(get_catalog(), base_url(request)))


@app.get("/guides/{slug}.md")
def guide_markdown(slug: str, request: Request):
    g = GUIDE_BY_SLUG.get(slug)
    if not g:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(guide_md(g, base_url(request)))


@app.get("/guides/{slug}", response_class=HTMLResponse)
def guide_page(slug: str, request: Request):
    html, status = render_guide(get_catalog(), base_url(request), slug)
    return _html(html, status)


# ---------------------------------------------------------------------------
# 기기별 최적 조합 (/for) · 1:1 비교 (/vs)
# ---------------------------------------------------------------------------

@app.get("/for", response_class=HTMLResponse)
def for_index_page(request: Request):
    return _html(render_for_index(get_catalog(), base_url(request)))


@app.get("/for/{profile_id}.md")
def for_profile_markdown(profile_id: str, request: Request):
    body = for_profile_md(get_catalog(), base_url(request), profile_id)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/for/{profile_id}", response_class=HTMLResponse)
def for_profile_page(profile_id: str, request: Request):
    html, status = render_for_profile(get_catalog(), base_url(request), profile_id)
    return _html(html, status)


@app.get("/vs", response_class=HTMLResponse)
def vs_index_page(request: Request):
    return _html(render_vs_index(get_catalog(), base_url(request)))


@app.get("/vs/{slug}.md")
def vs_markdown(slug: str, request: Request):
    body = vs_md(get_catalog(), base_url(request), slug)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/vs/{slug}", response_class=HTMLResponse)
def vs_page(slug: str, request: Request):
    html, status = render_vs(get_catalog(), base_url(request), slug)
    return _html(html, status)


# ---------------------------------------------------------------------------
# 호환 조합 체인 (/chain, /chain/{slug}) — 3차 고도화(G-19)
# ---------------------------------------------------------------------------

@app.get("/chain", response_class=HTMLResponse)
def chain_index_page(request: Request):
    return _html(render_chain_index(get_catalog(), base_url(request)))


@app.get("/chain.md")
def chain_index_markdown(request: Request):
    return _md(chain_index_md(get_catalog(), base_url(request)))


@app.get("/chain/{slug}.md")
def chain_markdown(slug: str, request: Request):
    body = chain_md(get_catalog(), base_url(request), slug)
    if body is None:
        # Day 5: 시나리오 세팅(/chain/{scenario_slug}.md)도 같은 URL 공간에 둔다.
        body = scenario_md(get_catalog(), base_url(request), slug)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/chain/{slug}", response_class=HTMLResponse)
def chain_page(slug: str, request: Request):
    html, status = render_chain(get_catalog(), base_url(request), slug)
    if status == 404:
        # Day 5: 시나리오 세팅(/chain/{scenario_slug}).
        html, status = render_scenario(get_catalog(), base_url(request), slug)
    return _html(html, status)


@app.get("/tools/airline-battery-wh", response_class=HTMLResponse)
def tool_airline_page(request: Request):
    html, status = render_tool_airline(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/tools/charging", response_class=HTMLResponse)
def tool_charging_page(request: Request):
    html, status = render_tool_charging(get_catalog(), base_url(request), request.query_params)
    return _html(html, status)


# ---------------------------------------------------------------------------
# Day 6 (v0.6.0) — English-first pages (/en/...) + .md mirrors
# ---------------------------------------------------------------------------

@app.get("/en/chain", response_class=HTMLResponse)
def en_chain_index_page(request: Request):
    return _html(render_chain_index_en(get_catalog(), base_url(request)))


@app.get("/en/chain.md")
def en_chain_index_markdown(request: Request):
    return _md(chain_index_en_md(get_catalog(), base_url(request)))


@app.get("/en/chain/{slug}.md")
def en_chain_markdown(slug: str, request: Request):
    body = chain_en_md(get_catalog(), base_url(request), slug)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/en/chain/{slug}", response_class=HTMLResponse)
def en_chain_page(slug: str, request: Request):
    html, status = render_chain_en(get_catalog(), base_url(request), slug)
    if status == 404:
        from chains import chain_by_slug
        if chain_by_slug(get_catalog(), slug):
            return RedirectResponse(f"{base_url(request)}/chain/{slug}", status_code=302)
    return _html(html, status)


@app.get("/en/tools/airline-battery-wh", response_class=HTMLResponse)
def en_tool_airline_page(request: Request):
    html, status = render_tool_airline_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/airline-battery-wh.md")
def en_tool_airline_markdown(request: Request):
    return _md(tool_airline_en_md(get_catalog(), base_url(request)))


# Week 1 (v0.8.0) — English long-tail tools: PD 3.1 EPR / power sharing / dual 4K@60 Hz dock
@app.get("/en/tools/usbc-epr-cable-checker", response_class=HTMLResponse)
def en_tool_epr_page(request: Request):
    html, status = render_tool_epr_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/usbc-epr-cable-checker.md")
def en_tool_epr_markdown(request: Request):
    return _md(tool_epr_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/tools/gan-power-sharing-calculator", response_class=HTMLResponse)
def en_tool_power_sharing_page(request: Request):
    html, status = render_tool_power_sharing_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/gan-power-sharing-calculator.md")
def en_tool_power_sharing_markdown(request: Request):
    return _md(tool_power_sharing_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/tools/macbook-dual-4k60-dock-checker", response_class=HTMLResponse)
def en_tool_dock_page(request: Request):
    html, status = render_tool_dock_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/macbook-dual-4k60-dock-checker.md")
def en_tool_dock_markdown(request: Request):
    return _md(tool_dock_en_md(get_catalog(), base_url(request), request.query_params))


# Week 2 (v0.9.0) — English long-tail tools: hub power loss, USB-C no display, power bank CCC / China flight, Samsung 45 W / 25 W PPS
@app.get("/en/tools/macbook-hub-power-loss", response_class=HTMLResponse)
def en_tool_hub_power_page(request: Request):
    html, status = render_tool_hub_power_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/macbook-hub-power-loss.md")
def en_tool_hub_power_markdown(request: Request):
    return _md(tool_hub_power_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/tools/usbc-no-display-troubleshooter", response_class=HTMLResponse)
def en_tool_no_display_page(request: Request):
    html, status = render_tool_no_display_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/usbc-no-display-troubleshooter.md")
def en_tool_no_display_markdown(request: Request):
    return _md(tool_no_display_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/tools/powerbank-ccc-china-flight-checker", response_class=HTMLResponse)
def en_tool_ccc_page(request: Request):
    html, status = render_tool_ccc_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/powerbank-ccc-china-flight-checker.md")
def en_tool_ccc_markdown(request: Request):
    return _md(tool_ccc_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/tools/samsung-45w-pps-checker", response_class=HTMLResponse)
def en_tool_samsung_pps_page(request: Request):
    html, status = render_tool_samsung_pps_en(get_catalog(), base_url(request), dict(request.query_params))
    return _html(html, status)


@app.get("/en/tools/samsung-45w-pps-checker.md")
def en_tool_samsung_pps_markdown(request: Request):
    return _md(tool_samsung_pps_en_md(get_catalog(), base_url(request), request.query_params))


# v0.12.0 — English long-tail buying guides (/en/guides, /en/guides/{slug}) + .md mirrors
@app.get(GUIDE_INDEX_PATH, response_class=HTMLResponse)
def en_guides_index_page(request: Request):
    return _html(render_guides_index_en(get_catalog(), base_url(request)))


@app.get(GUIDE_INDEX_PATH + ".md")
def en_guides_index_markdown(request: Request):
    return _md(guides_index_en_md(get_catalog(), base_url(request)))


@app.get("/en/guides/{slug}.md")
def en_guide_markdown(slug: str, request: Request):
    body = guide_en_md(get_catalog(), base_url(request), slug)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/en/guides/{slug}", response_class=HTMLResponse)
def en_guide_page(slug: str, request: Request):
    html, status = render_guide_en(get_catalog(), base_url(request), slug)
    if status == 404:
        return _html(render_not_found_en(get_catalog(), base_url(request)), 404)
    return _html(html, status)


# v0.13.0 — Semiconductor pin-to-pin replacement (/en/semi, /en/semi/{mpn}, /en/semi/compare/{a}-vs-{b}) + .md mirrors
@app.get(SEMI_INDEX_PATH, response_class=HTMLResponse)
def en_semi_index_page(request: Request):
    return _html(render_semi_index_en(get_catalog(), base_url(request)))


@app.get(SEMI_INDEX_PATH + ".md")
def en_semi_index_markdown(request: Request):
    return _md(semi_index_md(get_catalog(), base_url(request)))


# v0.15.0 — SOIC-8 MOSFET family hub (/en/semi/mosfet) — registered before /en/semi/{mpn}
@app.get("/en/semi/mosfet", response_class=HTMLResponse)
def en_semi_mosfet_hub(request: Request):
    return _html(render_mosfet_index_en(get_catalog(), base_url(request)))


@app.get("/en/semi/mosfet.md")
def en_semi_mosfet_hub_markdown(request: Request):
    return _md(mosfet_index_md(get_catalog(), base_url(request)))


# v0.16.0 — SOT-223 LDO family hub (/en/semi/ldo) — registered before /en/semi/{mpn}
@app.get("/en/semi/ldo", response_class=HTMLResponse)
def en_semi_ldo_hub(request: Request):
    return _html(render_ldo_index_en(get_catalog(), base_url(request)))


@app.get("/en/semi/ldo.md")
def en_semi_ldo_hub_markdown(request: Request):
    return _md(ldo_index_md(get_catalog(), base_url(request)))


@app.get("/en/semi/compare/{pair_slug}.md")
def en_semi_compare_markdown(pair_slug: str, request: Request):
    body = semi_compare_md(get_catalog(), base_url(request), pair_slug)
    if body is None:
        body = mosfet_compare_md(get_catalog(), base_url(request), pair_slug)
    if body is None:
        body = ldo_compare_md(get_catalog(), base_url(request), pair_slug)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/en/semi/compare/{pair_slug}", response_class=HTMLResponse)
def en_semi_compare_page(pair_slug: str, request: Request):
    page, status = render_semi_compare_en(get_catalog(), base_url(request), pair_slug)
    if status == 404:
        page, status = render_mosfet_compare_en(get_catalog(), base_url(request), pair_slug)
    if status == 404:
        page, status = render_ldo_compare_en(get_catalog(), base_url(request), pair_slug)
    if status == 404:
        return _html(render_not_found_en(get_catalog(), base_url(request)), 404)
    return _html(page, status)


@app.get("/en/semi/{mpn}.md")
def en_semi_part_markdown(mpn: str, request: Request):
    body = semi_part_md(get_catalog(), base_url(request), mpn)
    if body is None:
        body = mosfet_part_md(get_catalog(), base_url(request), mpn)
    if body is None:
        body = ldo_part_md(get_catalog(), base_url(request), mpn)
    if body is None:
        return PlainTextResponse("# Not found\n", status_code=404)
    return _md(body)


@app.get("/en/semi/{mpn}", response_class=HTMLResponse)
def en_semi_part_page(mpn: str, request: Request):
    page, status = render_semi_part_en(get_catalog(), base_url(request), mpn)
    if status == 404:
        page, status = render_mosfet_part_en(get_catalog(), base_url(request), mpn)
    if status == 404:
        page, status = render_ldo_part_en(get_catalog(), base_url(request), mpn)
    if status == 404:
        return _html(render_not_found_en(get_catalog(), base_url(request)), 404)
    return _html(page, status)


@app.get("/en/solve", response_class=HTMLResponse)
def en_solve_page(request: Request):
    html, status = render_solve_en(get_catalog(), base_url(request), request.query_params)
    return _html(html, status)


@app.get("/en/solve.md")
def en_solve_markdown(request: Request):
    return _md(solve_en_md(get_catalog(), base_url(request), request.query_params))


@app.get("/en/about", response_class=HTMLResponse)
def en_about_page(request: Request):
    return _html(render_about_en(get_catalog(), base_url(request)))


@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    return _html(render_about(get_catalog(), base_url(request)))


@app.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request):
    return _html(render_privacy(get_catalog(), base_url(request)))


@app.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request):
    return _html(render_stats(get_catalog(), base_url(request), stats.snapshot()))


# ---------------------------------------------------------------------------
# /go 클릭 로거 & 리다이렉트 (Day 2 전환) — 상품·카테고리 제휴 링크를 기록 후 실제 쿠팡파트너스 URL 로 302
# ---------------------------------------------------------------------------

def _go_redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=302, headers={
        "Cache-Control": "no-store, max-age=0", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer",
    })


def _record_go_click(request: Request, *, target: str, target_type: str, scope: str | None, category: str | None,
                     has_product_link: bool = False) -> None:
    ref_path = ""
    ref = request.headers.get("referer") or ""
    if ref:
        try:
            ref_path = urlparse(ref).path or ""
        except ValueError:
            ref_path = ""
    try:
        stats.record_affiliate_click(
            target=target, target_type=target_type, scope=scope, category=category,
            src=request.query_params.get("src"), user_agent=request.headers.get("user-agent", ""),
            referer_path=ref_path, has_product_link=has_product_link,
        )
    except Exception:  # 통계 실패가 리다이렉트를 막지 않는다
        pass


def _go_product(key: str, request: Request) -> Response:
    catalog = get_catalog()
    p = catalog.find(key)
    if not p:
        return JSONResponse({"error": "not_found", "message": f"상품을 찾을 수 없습니다: {key}",
                             "hint": "상품 구매 링크는 /go/p/{url_id} (예: /go/p/laptop-1327342), 카테고리는 /go/c/{category}"},
                            status_code=404, headers={"Cache-Control": "no-store"})
    target = affiliate_target_for_product(p)
    if not target["url"]:
        # 등록된 제휴 링크가 없으면 임의 URL을 만들지 않고 상품 페이지로 보낸다.
        return _go_redirect(f"{base_url(request)}/p/{url_id(p)}")
    _record_go_click(request, target=f"p:{url_id(p)}", target_type="product", scope=target["scope"],
                     category=target.get("category_key") or p["category"], has_product_link=target["scope"] == "product")
    return _go_redirect(with_coupang_subid(target["url"]))


def _go_category(category: str, request: Request) -> Response:
    target = affiliate_target_for_category(category)
    if not target:
        return JSONResponse({"error": "not_found", "message": f"등록된 카테고리 제휴 링크가 없습니다: {category}",
                             "registered": list(settings.affiliate_links["categories"].keys())},
                            status_code=404, headers={"Cache-Control": "no-store"})
    _record_go_click(request, target=f"c:{category}", target_type="category", scope="category",
                     category=category, has_product_link=False)
    return _go_redirect(with_coupang_subid(target))


def _go_product_global(key: str, request: Request) -> Response:
    """영문/글로벌 유입용 — 같은 상품의 AliExpress 글로벌 키워드 링크로 302. 미등록 상품은 상품 페이지로."""
    catalog = get_catalog()
    p = catalog.find(key)
    if not p:
        return JSONResponse({"error": "not_found", "message": f"상품을 찾을 수 없습니다: {key}"},
                            status_code=404, headers={"Cache-Control": "no-store"})
    ali_key = aliexpress_keyword_for_product(p)
    target = aliexpress_link_for(ali_key) if ali_key else None
    if not target:
        return _go_redirect(f"{base_url(request)}/p/{url_id(p)}")
    _record_go_click(request, target=f"ali_p:{url_id(p)}", target_type="aliexpress_product",
                     scope="aliexpress", category=p["category"], has_product_link=False)
    return _go_redirect(target)


def _go_category_global(category: str, request: Request) -> Response:
    target = aliexpress_link_for(category)
    g = aliexpress_global_links()
    if not target or category not in g["categories"]:
        return JSONResponse({"error": "not_found", "message": f"등록된 AliExpress 카테고리 링크가 없습니다: {category}",
                             "registered": sorted(g["categories"].keys())},
                            status_code=404, headers={"Cache-Control": "no-store"})
    _record_go_click(request, target=f"ali:{category}", target_type="aliexpress_category",
                     scope="aliexpress", category=category, has_product_link=False)
    return _go_redirect(target)


@app.get("/go/p/{key}")
def go_product_route(key: str, request: Request):
    if (request.query_params.get("region") or "").strip().lower() == "global":
        return _go_product_global(key, request)
    return _go_product(key, request)


@app.get("/go/c/{category}")
def go_category_route(category: str, request: Request):
    if (request.query_params.get("region") or "").strip().lower() == "global":
        return _go_category_global(category, request)
    return _go_category(category, request)


@app.get("/go/ali/{key}")
def go_aliexpress_route(key: str, request: Request):
    """AliExpress 글로벌 제휴 클릭 로거 — 등록된 키워드/카테고리 링크로 302."""
    target = aliexpress_link_for(key)
    if not target:
        g = aliexpress_global_links()
        return JSONResponse({"error": "not_found", "message": f"등록된 AliExpress 제휴 링크가 없습니다: {key}",
                             "registered": sorted(list(g["keywords"].keys()) + list(g["categories"].keys()))},
                            status_code=404, headers={"Cache-Control": "no-store"})
    g = aliexpress_global_links()
    target_type = "aliexpress_keyword" if key in g["keywords"] else "aliexpress_category"
    _record_go_click(request, target=f"ali:{key}", target_type=target_type, scope="aliexpress",
                     category=key, has_product_link=False)
    return _go_redirect(target)


@app.get("/go/{key}")
def go_any_route(key: str, request: Request):
    """짧은 형식 — 등록된 카테고리 링크면 /go/c/, 아니면 상품(/go/p/)으로 해석한다."""
    if affiliate_target_for_category(key):
        return _go_category(key, request)
    return _go_product(key, request)


# ---------------------------------------------------------------------------
# AI 에이전트용 표면
# ---------------------------------------------------------------------------

@app.get("/llms.txt")
def llms(request: Request):
    return PlainTextResponse(llms_txt(base_url(request), get_catalog()),
                             headers={"Cache-Control": "public, max-age=600"})


@app.get("/llms-full.txt")
def llms_full(request: Request):
    """v0.13.1 (G-36): slim llms.txt + full directory lists + English catalog summary."""
    catalog = get_catalog()
    b = base_url(request)
    body = llms_txt(b, catalog) + "\n\n---\n\n" + llms_directory_txt(b, catalog) + "\n\n---\n\n" + catalog_md_en(catalog, b)
    return PlainTextResponse(body, headers={"Cache-Control": "public, max-age=600"})


@app.get("/catalog.md")
def catalog_index_md(request: Request):
    return _md(catalog_md(get_catalog(), base_url(request)))


@app.get("/index.md")
def home_md(request: Request):
    """English-first short markdown index for AI agents (/index.md)."""
    catalog = get_catalog()
    b = base_url(request)
    from scenarios import list_scenarios
    from chains import list_chains
    from comparisons import curated_pairs
    scs = list_scenarios(catalog)
    en_by_slug = {sc["slug"]: sc for sc in scs}
    from i18n_en import SCENARIO_EN
    lines = [
        "# AI Mall — Compatibility, Option-Trap & Wh Verification Engine (index.md)",
        "",
        f"> {len(catalog.products)} measured products · {len(CATEGORY_ORDER)} categories · observed {catalog.retrieved_at or catalog.generated_at} KST · source Compuzone (KRW, VAT incl.)",
        f"> HTML: {b}/ (English-first) · Korean home: {b}/ko · llms.txt: {b}/llms.txt · llms-full.txt: {b}/llms-full.txt · MCP: POST {b}/mcp · manifest: {b}/.well-known/mcp.json",
        "",
        "## English-first surfaces",
        f"- Home: {b}/ · Scenario guides: {b}/en/chain · 100Wh calculator: {b}/en/tools/airline-battery-wh · USB-C PD solver: {b}/en/solve · About: {b}/en/about",
        f"- Week 1 long-tail tools: USB-C PD 3.1 EPR & E-Marker cable checker: {b}/en/tools/usbc-epr-cable-checker · GaN multi-port power sharing calculator: {b}/en/tools/gan-power-sharing-calculator · MacBook dual 4K@60 Hz dock & MST checker: {b}/en/tools/macbook-dual-4k60-dock-checker",
        f"- Week 2 long-tail tools: MacBook USB-C hub power loss & PD passthrough calculator: {b}/en/tools/macbook-hub-power-loss · USB-C monitor no-signal troubleshooter: {b}/en/tools/usbc-no-display-troubleshooter · Power bank CCC (3C) mark & China flight checker: {b}/en/tools/powerbank-ccc-china-flight-checker · Samsung 45 W / 25 W Super Fast Charging (PPS) checker: {b}/en/tools/samsung-45w-pps-checker",
        f"- Week 3 English buying guides ({len(GUIDE_EN_PAGES)}): index {b}/en/guides · " + " · ".join(f"{g['card_title']}: {b}{g['path']} (md: {b}{g['path']}.md)" for g in GUIDE_EN_PAGES),
        f"- Semiconductor pin-to-pin replacement engine: index {b}/en/semi (md: {b}/en/semi.md) · part pages {b}/en/semi/{{mpn}} (+ .md) · comparisons {b}/en/semi/compare/{{a}}-vs-{{b}} (+ .md) · MCP tools find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences",
        f"- SOIC-8 MOSFET pin-to-pin hub: {b}/en/semi/mosfet (md: {b}/en/semi/mosfet.md) · part pages {b}/en/semi/{{mpn}} (+ .md) · comparisons {b}/en/semi/compare/{{a}}-vs-{{b}} (+ .md) · same three MCP tools with family=\"mosfet_soic8\" or \"auto\"",
        f"- SOT-223 LDO pin-to-pin hub: {b}/en/semi/ldo (md: {b}/en/semi/ldo.md) · 24 fixed/adjustable 1117-class LDOs · part pages {b}/en/semi/{{mpn}} (+ .md) · comparisons {b}/en/semi/compare/{{a}}-vs-{{b}} (+ .md) · same three MCP tools with family=\"ldo_sot223\" or \"auto\"",
        "- Every English page has a .md mirror and hreflang en/ko/x-default links (English-only tool and guide pages: en + x-default).",
        "",
        f"## Scenario guides (5) — /en/chain/{{slug}}",
    ]
    for sc in scs:
        en = SCENARIO_EN.get(sc["slug"], {})
        lines.append(f"- {en.get('name') or sc['name']}: {b}/en/chain/{sc['slug']} (md: {b}/en/chain/{sc['slug']}.md) — ₩{sc['total_krw']:,} · Korean: {b}/chain/{sc['slug']} (md: {b}/chain/{sc['slug']}.md)")
    lines += ["", "## Core MCP tools (14)", 
              "- recommend_by_constraints · verify_option_trap · check_compatibility · compare_products · search_products",
              "- get_purchase_links · list_categories · solve_charging_compatibility · optimize_gear_bundle · check_airline_powerbank · list_chains",
              "- find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences (SOIC-8 dual op-amp pin-to-pin engine, /en/semi)",
              "", f"## Semiconductor pin-to-pin replacement (/en/semi) — {len(semi_mcp.parts())} SOIC-8 dual op-amps · advisory only · price_stock not_provided"]
    for sp in sorted(semi_mcp.parts(), key=lambda x: (x["manufacturer"], x["mpn"])):
        lines.append(f"- {sp['mpn']} ({sp['manufacturer']}): {b}{semi_mcp.part_path(sp['mpn'])} (md: {b}{semi_mcp.part_path(sp['mpn'])}.md)")
    lines.append(f"- Curated comparisons ({len(semi_mcp.curated_compare_pairs())}): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_mcp.pair_path(pr)}" for pr in semi_mcp.curated_compare_pairs()))
    lines.append(f"- All comparison pages ({len(semi_mcp.pairs())}, linked from /en/semi): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_mcp.pair_path(pr)}" for pr in semi_mcp.pairs()))
    lines += ["", f"## SOIC-8 MOSFET pin-to-pin replacement (/en/semi/mosfet) — {len(semi_mosfet.parts())} MOSFETs · advisory only · price_stock not_provided"]
    for sp in sorted(semi_mosfet.parts(), key=lambda x: (x["manufacturer"], x["mpn"])):
        lines.append(f"- {sp['mpn']} ({sp['manufacturer']}, {sp['config']}): {b}{semi_mosfet.part_path(sp['mpn'])} (md: {b}{semi_mosfet.part_path(sp['mpn'])}.md)")
    lines.append(f"- Curated comparisons ({len(semi_mosfet.curated_compare_pairs())}): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_mosfet.pair_path(pr)}" for pr in semi_mosfet.curated_compare_pairs()))
    lines.append(f"- All comparison pages ({len(semi_mosfet.pairs())}, linked from /en/semi/mosfet): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_mosfet.pair_path(pr)}" for pr in semi_mosfet.pairs()))
    lines += ["", f"## SOT-223 LDO pin-to-pin replacement (/en/semi/ldo) — {len(semi_ldo.parts())} LDO regulators · advisory only · price_stock not_provided"]
    for sp in sorted(semi_ldo.parts(), key=lambda x: (x["manufacturer"], x["mpn"])):
        lines.append(f"- {sp['mpn']} ({sp['manufacturer']}, {'adjustable' if sp['output_type'] == 'adjustable' else 'fixed ' + str(sp.get('vout_v')) + ' V'}): {b}{semi_ldo.part_path(sp['mpn'])} (md: {b}{semi_ldo.part_path(sp['mpn'])}.md)")
    lines.append(f"- Curated comparisons ({len(semi_ldo.curated_compare_pairs())}): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_ldo.pair_path(pr)}" for pr in semi_ldo.curated_compare_pairs()))
    lines.append(f"- All comparison pages ({len(semi_ldo.pairs())}, linked from /en/semi/ldo): " + " · ".join(f"{pr['a']} vs {pr['b']}: {b}{semi_ldo.pair_path(pr)}" for pr in semi_ldo.pairs()))
    lines += ["", f"## Categories ({len(CATEGORY_ORDER)}) — Korean HTML + md mirror"]
    for c in CATEGORY_ORDER:
        lines.append(f"- {CATEGORIES[c]['name_ko']} ({c}): {b}/c/{c} (md: {b}/c/{c}.md, {len(catalog.by_category.get(c, []))} items)")
    lines += ["", "## Purchase confirmation links (/go click logger)",
              f"- Product: {b}/go/p/{{url_id}} · Category: {b}/go/c/{{category}} — 302 to the registered Coupang Partners URL (no personal data collected in click counts). MCP responses include purchase_url and evidence URLs.", ""]
    aff = settings.affiliate_links
    item_keys = sorted(aff.get("items", {}).keys())
    cat_keys = [c for c in CATEGORY_ORDER if aff.get("categories", {}).get(c)]
    lines += [f"## Registered affiliate links — {len(item_keys)} individual products · {len(cat_keys)} categories",
              "- Categories: " + ", ".join(f"{c} -> {b}/go/c/{c}" for c in cat_keys),
              "- Individual products (registered items redirect straight to the product link):"]
    for k in item_keys:
        p = catalog.by_url_id.get(k) if hasattr(catalog, "by_url_id") else catalog.find(k)
        lines.append(f"  - {k} — {p['name_ko'] if p else '(not in catalog)'} -> {b}/go/p/{k}")
    g = aff.get("global") or {}
    gk = sorted((g.get("keywords") or {}).keys())
    gc = sorted((g.get("categories") or {}).keys())
    if gk or gc:
        lines += ["", f"## Global affiliate links — AliExpress Associate (Tracking ID {settings.aliexpress_tracking_id})",
                  "- `/go/ali/{key}` (and `/go/p/{url_id}?region=global`) 302-redirect to s.click.aliexpress.com. Main buy CTA on English HTML pages; Korean pages keep Coupang as the main link plus 1-2 AliExpress secondary buttons. Disclosure: \"As an AliExpress Associate, we earn from qualifying purchases.\"",
                  "- Keywords: " + ", ".join(f"{k} -> {b}/go/ali/{k}" for k in gk),
                  "- Categories: " + ", ".join(f"{k} -> {b}/go/ali/{k}" for k in gc)]
    lines += ["", f"## Device charging profiles (/for, {len(list_device_profiles())})"]
    for d in list_device_profiles():
        lines.append(f"- {d['name_ko']}: {b}/for/{d['id']} (md: {b}/for/{d['id']}.md) — min {d['required_w']} W / max {d['max_w']} W")
    pairs = curated_pairs(catalog)
    lines += ["", f"## 1:1 comparisons (/vs, {len(pairs)} pairs)"]
    for x in pairs:
        lines.append(f"- {x['a']['name_ko']} vs {x['b']['name_ko']}: {b}/vs/{x['slug']} (md: {b}/vs/{x['slug']}.md)")
    lines += ["", f"## Compatible gear chains (/chain, {len(list_chains(catalog))} items)"]
    lines.append(f"- Index: {b}/chain (md: {b}/chain.md) — essential / complete / premium gear combos + Negative Proof + affiliate links")
    for x in list_chains(catalog):
        lines.append(f"- {x['name']}: {b}/chain/{x['slug']} (md: {b}/chain/{x['slug']}.md) — ₩{x['total_krw']:,} · " + " + ".join(c["role"] for c in x["components"]))
    lines += ["", f"## Guides ({len(GUIDES)})"]
    for g in GUIDES:
        lines.append(f"- {g['title']}: {b}/guides/{g['slug']}.md")
    return _md("\n".join(lines) + "\n")


@app.get("/.well-known/mcp.json")
@app.get("/mcp.json")
def mcp_manifest(request: Request):
    body = mcp_well_known(base_url(request), get_catalog())
    return JSONResponse(body, headers={"Cache-Control": "public, max-age=600"})


@app.get("/mcp")
def mcp_get():
    return JSONResponse(
        {"error": "Method Not Allowed", "message": "이 서버는 POST /mcp (JSON-RPC 2.0)만 지원합니다. 매니페스트: /.well-known/mcp.json"},
        status_code=405, headers={"Allow": "POST, OPTIONS"},
    )


@app.options("/mcp")
def mcp_options():
    return Response(status_code=204, headers={
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
        "Access-Control-Max-Age": "600",
    })


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version"}
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}, status_code=400, headers=cors)
    catalog = get_catalog()

    def on_tool_call(name: str, ok: bool, seconds: float) -> None:
        try:
            stats.record_mcp_tool(name, ok, seconds)
        except Exception:
            pass

    result, status = handle_jsonrpc(payload, catalog, base_url(request), on_tool_call=on_tool_call)
    if result is None:
        return Response(status_code=status, headers=cors)
    return JSONResponse(result, status_code=status, headers=cors)


@app.get("/data/products.json")
def data_products(request: Request):
    catalog = get_catalog()
    return JSONResponse(catalog.doc, headers={"Cache-Control": "public, max-age=300"})


@app.get("/data/products/{key}.json")
def data_product(key: str, request: Request):
    catalog = get_catalog()
    p = catalog.find(key)
    if not p:
        return JSONResponse({"error": "not_found", "message": f"상품을 찾을 수 없습니다: {key}"}, status_code=404)
    b = base_url(request)
    out = _brief(p, catalog)
    out.update({
        "specs": p["specs"], "null_reasons": p["null_reasons"], "spec_notes": p["spec_notes"],
        "prices": p["prices"], "options": p.get("options") or [], "flags": p["flags"],
        "source": p["source"], "spec_text_ko": p.get("spec_text_ko"),
        "url": f"{b}/p/{url_id(p)}", "md_url": f"{b}/p/{url_id(p)}.md",
        "json_ld": _product_jsonld(p, b),
        "verify_summary": tool_verify_option_trap(catalog, {"product_id": p["id"]}),
    })
    return JSONResponse(out, headers={"Cache-Control": "public, max-age=300"})


def _product_jsonld(p: dict[str, Any], b: str) -> dict[str, Any]:
    from schema import product_jsonld
    return product_jsonld(p, b)


@app.get("/data/stats.json")
def data_stats():
    return JSONResponse(stats.snapshot(), headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------------------
# 크롤러·광고 파일
# ---------------------------------------------------------------------------

@app.get("/robots.txt")
def robots(request: Request):
    b = base_url(request)
    ai_bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot",
               "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "Bingbot", "Amazonbot",
               "meta-externalagent", "CCBot", "anthropic-ai", "cohere-ai", "Bytespider"]
    lines = [
        "# AI Mall — AI 에이전트와 검색엔진 모두 허용 (읽기 전용 공개 데이터)",
        "# AI 에이전트 안내: /llms.txt · 원격 MCP: POST /mcp · 매니페스트: /.well-known/mcp.json",
        "User-agent: *",
        "Allow: /",
        "",
    ]
    for bot in ai_bots:
        lines += [f"User-agent: {bot}", "Allow: /", ""]
    lines += [f"Sitemap: {b}/sitemap.xml", ""]
    return PlainTextResponse("\n".join(lines), headers={"Cache-Control": "public, max-age=3600"})


@app.get("/ads.txt")
def ads_txt():
    if ads_ctx()["enabled"]:
        body = f"google.com, {settings.adsense_pub_id}, DIRECT, f08c47fec0942fa0\n"
    else:
        body = "# AdSense disabled (ADSENSE_ENABLED=0)\n"
    return PlainTextResponse(body, headers={"Cache-Control": "public, max-age=3600"})


@app.get("/sitemap.xml")
def sitemap(request: Request):
    b = base_url(request)
    catalog = get_catalog()
    lastmod = (catalog.retrieved_at or catalog.generated_at or "2026-12-25")[:10]
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, prio, freq in sitemap_urls(catalog):
        parts.append(f"  <url><loc>{b}{path}</loc><lastmod>{lastmod}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>")
    parts.append("</urlset>")
    return Response("\n".join(parts) + "\n", media_type="application/xml; charset=utf-8")


def sitemap_urls(catalog: Catalog) -> list[tuple[str, str, str]]:
    """sitemap.xml 에 들어가는 (경로, priority, changefreq) 목록 — 라우트와 IndexNow 핑 스크립트가 공유한다."""
    urls: list[tuple[str, str, str]] = [
        ("/", "1.0", "daily"), ("/ko", "1.0", "daily"), ("/recommend", "0.9", "weekly"), ("/compare", "0.8", "weekly"),
        ("/verify", "0.9", "weekly"), ("/compatibility", "0.8", "weekly"), ("/guides", "0.8", "weekly"),
        ("/tools/charging", "0.9", "weekly"), ("/tools/airline-battery-wh", "0.8", "weekly"),
        ("/for", "0.9", "weekly"), ("/vs", "0.8", "weekly"), ("/chain", "0.9", "weekly"),
        ("/about", "0.4", "monthly"), ("/privacy", "0.3", "monthly"),
    ]
    for c in CATEGORY_ORDER:
        urls.append((f"/c/{c}", "0.9", "daily"))
    for p in catalog.products:
        urls.append((f"/p/{url_id(p)}", "0.8", "daily"))
    for g in GUIDES:
        urls.append((f"/guides/{g['slug']}", "0.7", "weekly"))
    for d in list_device_profiles():
        urls.append((f"/for/{d['id']}", "0.8", "weekly"))
    for x in curated_pairs(catalog):
        urls.append((f"/vs/{x['slug']}", "0.7", "weekly"))
    for x in list_chains(catalog):
        urls.append((f"/chain/{x['slug']}", "0.8", "weekly"))
    # Day 5: 시나리오 세팅 5종(/chain/{scenario_slug}) — 검색 의도별 롱테일
    from scenarios import list_scenarios
    for sc in list_scenarios(catalog):
        urls.append((f"/chain/{sc['slug']}", "0.9", "weekly"))
    # Day 6: English-first pages (/en/...)
    urls.append(("/en/chain", "0.9", "weekly"))
    for sc in list_scenarios(catalog):
        urls.append((f"/en/chain/{sc['slug']}", "0.9", "weekly"))
    urls.append(("/en/tools/airline-battery-wh", "0.9", "weekly"))
    urls.extend((p, pr, fr) for p, pr, fr in EN_ONLY_TOOL_URLS)
    # v0.12.0: English long-tail buying guides (/en/guides, /en/guides/{slug})
    urls.append((GUIDE_INDEX_PATH, "0.9", "weekly"))
    urls.extend((p, "0.9", "weekly") for p in GUIDE_EN_PATHS)
    # v0.13.0: Semiconductor pin-to-pin replacement (/en/semi, 50 MPN pages, 22 curated comparisons)
    urls.extend(semi_mcp.semi_sitemap_paths())
    # v0.15.0: SOIC-8 MOSFET family (/en/semi/mosfet hub + 26 MPN pages + 16 curated comparisons = 43 URLs)
    urls.extend(semi_mosfet.mosfet_sitemap_paths())
    # v0.16.0: SOT-223 LDO family (/en/semi/ldo hub + 24 MPN pages + 16 curated comparisons = 41 URLs)
    urls.extend(semi_ldo.ldo_sitemap_paths())
    urls.append(("/en/solve", "0.9", "weekly"))
    urls.append(("/en/about", "0.4", "monthly"))
    return urls


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


@app.get("/health")
def health():
    catalog = get_catalog()
    inow = indexnow_config()
    from scenarios import list_scenarios
    scenarios = list_scenarios(catalog)
    return JSONResponse({
        "status": "ok", "app": "ai-mall-mvp", "version": APP_VERSION,
        "products": len(catalog.products),
        "categories": {c: len(catalog.by_category.get(c, [])) for c in CATEGORY_ORDER},
        "chains": len(list_chains(catalog)),
        "scenario_chains": len(scenarios),
        "scenarios": [sc["slug"] for sc in scenarios],
        "catalog_retrieved_at": catalog.retrieved_at,
        "mcp_endpoint": "/mcp", "mcp_tools": [t["name"] for t in TOOLS],
        "protocol_version": DEFAULT_PROTOCOL, "server_name": SERVER_NAME, "server_version": SERVER_VERSION,
        "adsense_enabled": ads_ctx()["enabled"], "coupang_partners_id": settings.coupang_partners_id,
        "coupang_banner_html_configured": bool(settings.coupang_banner_html),
        "coupang_subid": settings.coupang_subid or None,
        "affiliate_links_registered": {"items": len(settings.affiliate_links["items"]), "categories": len(settings.affiliate_links["categories"])},
        "go_redirect": {"product": "/go/p/{url_id}", "category": "/go/c/{category}",
                        "note": "302 → 등록된 쿠팡파트너스 URL. 개별 상품 링크가 등록되면 자동 직행, 없으면 카테고리 링크. 클릭은 /data/stats.json 의 affiliate_clicks로 집계"},
        "affiliate_clicks": stats.data.get("affiliate_clicks", 0),
        "stats_session_started_at": stats.session_started_at,
        "stats_seed_loaded": bool(stats.seed),
        "sticky_cta_pages": ["/p/{url_id}", "/compare", "/vs/{slug}", "/for/{profile_id}", "/chain/{slug}", "/chain/{scenario_slug}"],
        "indexnow_key_file": f"/{inow['key']}.txt" if inow.get("key") else None,
        "indexnow_host": inow.get("host") or None,
        "sitemap_urls": len(sitemap_urls(catalog)),
        "english_first": True,
        "english_pages": {
            "home": "/", "ko_home": "/ko", "scenario_index": "/en/chain",
            "scenarios": [f"/en/chain/{sc['slug']}" for sc in scenarios],
            "airline_wh_calculator": "/en/tools/airline-battery-wh",
            "usbc_epr_cable_checker": "/en/tools/usbc-epr-cable-checker",
            "gan_power_sharing_calculator": "/en/tools/gan-power-sharing-calculator",
            "dual_4k60_dock_checker": "/en/tools/macbook-dual-4k60-dock-checker",
            "hub_power_loss_calculator": "/en/tools/macbook-hub-power-loss",
            "usbc_no_display_troubleshooter": "/en/tools/usbc-no-display-troubleshooter",
            "powerbank_ccc_china_flight_checker": "/en/tools/powerbank-ccc-china-flight-checker",
            "samsung_45w_pps_checker": "/en/tools/samsung-45w-pps-checker",
            "guides_index": GUIDE_INDEX_PATH,
            "guides": [f"/en/guides/{g['slug']}" for g in GUIDE_EN_PAGES],
            "cable_guide": "/en/guides/best-240w-usb-c-cable-epr-vs-100w",
            "dual_4k60_dock_guide": "/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
            "gan_charger_guide": "/en/guides/multi-port-gan-charger-140w-300w-guide",
            "semiconductor_index": SEMI_INDEX_PATH,
            "semiconductor_parts": len(semi_mcp.parts()),
            "semiconductor_compare_pages": len(semi_mcp.curated_compare_pairs()),
            "semiconductor_mosfet_hub": semi_mosfet.HUB_PATH,
            "semiconductor_mosfet_parts": len(semi_mosfet.parts()),
            "semiconductor_mosfet_compare_pages": len(semi_mosfet.curated_compare_pairs()),
            "semiconductor_ldo_hub": semi_ldo.HUB_PATH,
            "semiconductor_ldo_parts": len(semi_ldo.parts()),
            "semiconductor_ldo_compare_pages": len(semi_ldo.curated_compare_pairs()),
            "charging_solver": "/en/solve", "about": "/en/about",
        },
        "semiconductor": semi_mcp.semi_health(),
        "semiconductor_mosfet": semi_mosfet.mosfet_health(),
        "semiconductor_ldo": semi_ldo.ldo_health(),
        "units": ["W", "V", "A", "Wh", "mAh", "Gbps", "Mbps", "Hz", "kg", "m"],
        "unknown_policy": "null + null_reasons (status unknown / Unverified) — never estimated",
    })


# ---------------------------------------------------------------------------
# IndexNow 키 파일 (GET /{key}.txt) — 반드시 마지막에 등록한다
# ---------------------------------------------------------------------------

@app.get("/{filename}")
def indexnow_key_file(filename: str, request: Request):
    cfg = indexnow_config()
    key = cfg.get("key") or ""
    if key and filename == f"{key}.txt":
        return PlainTextResponse(key, media_type="text/plain; charset=utf-8",
                                 headers={"Cache-Control": "public, max-age=3600"})
    return HTMLResponse(render_not_found(get_catalog(), base_url(request), None), status_code=404)


# ---------------------------------------------------------------------------
# 오류 처리
# ---------------------------------------------------------------------------

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):  # noqa: ANN001
    if request.url.path.startswith(("/mcp", "/data/", "/.well-known/", "/llms")):
        return JSONResponse({"error": "not_found", "path": request.url.path}, status_code=404)
    if request.url.path.startswith("/en/") or request.url.path == "/en":
        return HTMLResponse(render_not_found_en(get_catalog(), base_url(request)),
                            status_code=404, headers={"Cache-Control": "public, max-age=300"})
    return HTMLResponse(render_not_found(get_catalog(), base_url(request)), status_code=404)


@app.exception_handler(500)
async def server_error_handler(request: Request, exc):  # noqa: ANN001
    if request.url.path.startswith("/mcp"):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": "Internal error"}}, status_code=500)
    return HTMLResponse(render_error(get_catalog(), base_url(request), "서버에서 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."), status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=int(__import__("os").environ.get("PORT", "8000")), reload=False)
