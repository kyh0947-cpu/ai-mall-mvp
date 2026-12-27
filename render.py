"""AI Mall MVP — HTML 렌더링(Jinja2) + AI용 마크다운 미러 생성."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import COUPANG_DISCLOSURE_AI, COUPANG_DISCLOSURE_HTML, settings
from engine import (
    _brief,
    _price_summary,
    abs_url,
    affiliate_target_for_category,
    go_category_path,
    go_url,
    purchase_links_for,
    resolve_option,
    score_product,
    tool_search_products,
    tool_verify_option_trap,
    _value_bounds,
)
from guides import GUIDES, GUIDE_BY_SLUG, UPDATED as GUIDES_UPDATED
from normalizer import DEFAULT_NULL_REASON, format_spec_value
from schema import (
    Catalog,
    category_md_url,
    category_url,
    key_specs,
    product_md_url,
    product_url,
    spec_display,
    url_id,
    website_jsonld,
    won,
)
from taxonomy import CATEGORIES, CATEGORY_ORDER, SPEC_SCHEMA, USE_CASES, category_label
from i18n_en import (
    ABOUT_FAQ_EN,
    AIRLINE_FAQ_EN,
    CATEGORY_EN,
    EN_OVERALL,
    EN_SEVERITY_LABEL,
    EN_STATUS_LABEL,
    HOME_FAQ_EN,
    PROFILE_EN,
    SCENARIO_EN,
    SITE_EN,
    SOLVE_FAQ_EN,
    TOOL_SHORT_EN,
    brand_en,
    en_alternatives,
    en_components,
    en_device_candidates,
    en_not_in_catalog,
    en_product_label,
    scenario_en,
)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

SITE = {
    "name": "AI Mall",
    "name_ko": "AI 몰",
    "tagline": "AI가 스펙·실총액·호환성을 계산하는 쇼핑 판단 엔진",
    "description": "전자제품 실측 스펙·가격·옵션을 정규화해 제약조건 추천, 옵션 함정·실총액 검증, 조합 호환성을 계산하는 무료 쇼핑 판단 엔진. 사람용 HTML + AI 에이전트용 원격 MCP.",
}

# 카테고리별 '자주 막히는 포인트' 한 줄 안내(카테고리 페이지 상단에 표시)
CATEGORY_NOTES = {
    "laptop": "프리도스(OS 미포함)·RAM 8GB·256GB SSD 기본 구성이 많습니다. 옵션으로 윈도우·RAM·SSD를 올릴 때의 실총액을 확인하세요. 무게는 표기 범위의 상한 기준입니다.",
    "monitor": "USB-C 단자가 있어도 PD 충전 출력(W)이 없으면 노트북 충전은 안 됩니다. 높낮이·피벗 조절과 VESA 마운트는 별도 항목입니다.",
    "router": "모델명의 숫자(AX3000·BE9400)는 무선 총속도 표기이며 회선 속도·LAN 포트 수와 다릅니다. 인터넷 회선과 유선 기기 수를 함께 확인하세요.",
    "mini-pc": "'베어본'은 RAM·저장장치·OS가 빠진 본체 가격입니다. 완제품 구성(용량·OS 포함) 여부를 스펙에서 확인하세요.",
    "keyboard": "저소음 여부는 스위치 방식(기계식 저소음축·멤브레인·무접점)에 따라 다릅니다. '무선' 표기만으로는 2.4GHz 동글인지 블루투스인지 알 수 없어 연결 방식을 함께 봐야 합니다.",
    "mouse": "버티컬·무소음은 기능별 표기 여부로 판단합니다. 블루투스 전용과 2.4GHz 무선 동글 제품을 구분하세요.",
    "vacuum": "흡입력은 Pa(압력)와 W(모터·소비전력)가 섞여 있어 단위가 다르면 직접 비교할 수 없습니다. '올인원타워 미포함' 단품 가격에 주의하세요.",
    "charger": "최대 출력(W)과 PD 출력(W)이 다를 수 있고, 멀티 포트는 동시 사용 시 출력이 나뉩니다. '케이블 미포함' 여부를 확인하세요.",
    "headset": "무선 2.4GHz(USB 동글)·블루투스·유선(3.5mm/USB)을 구분해야 합니다. 배터리 사용시간은 모드에 따라 다를 수 있습니다.",
    "tablet": "Wi-Fi 전용과 5G/LTE 모델을 구분하고, 스타일러스(펜) 포함 여부는 판매 페이지 표기가 없으면 '확인 불가'로 둡니다.",
    "cable": "100W 이상은 5A·E-Marker, 240W는 EPR 케이블이 필요합니다. 데이터 속도·영상 출력은 판매 페이지 표기가 없으면 '확인 불가'로 둡니다.",
    "hub": "HDMI 포트가 있어도 4K@30Hz와 4K@60Hz는 다릅니다. PD 패스스루는 입력 W와 노트북 공급 W가 다를 수 있어 판매 페이지 표기만 사용합니다.",
}


# ---------------------------------------------------------------------------
# 공통 컨텍스트
# ---------------------------------------------------------------------------

def data_updated(catalog: Catalog) -> str:
    s = catalog.retrieved_at or catalog.generated_at or ""
    return s[:16].replace("T", " ") + " KST" if s else "확인 시각 미상"


def ads_ctx() -> dict[str, Any]:
    return {
        "enabled": settings.adsense_enabled,
        "client_id": settings.adsense_client_id,
        "slot_id": settings.adsense_slot_id,
        "banner_html": settings.coupang_banner_html,
        "partners_id": settings.coupang_partners_id,
        "disclosure_html": COUPANG_DISCLOSURE_HTML,
        "disclosure_ai": COUPANG_DISCLOSURE_AI,
        "disclosure_en": SITE_EN["disclosure_html"],
    }


def nav_categories(catalog: Catalog) -> list[dict[str, Any]]:
    out = []
    for c in CATEGORY_ORDER:
        meta = CATEGORIES[c]
        out.append({"slug": c, "name_ko": meta["name_ko"], "emoji": meta["emoji"], "count": len(catalog.by_category.get(c, []))})
    return out


def _category_meta(catalog: Catalog, c: str) -> dict[str, Any]:
    meta = dict(CATEGORIES[c])
    rows = catalog.by_category.get(c, [])
    prices = [p["prices"]["sale_price_krw"] for p in rows if p["prices"].get("sale_price_krw")]
    meta.update({
        "slug": c, "count": len(rows),
        "min_price": f"{min(prices):,}" if prices else "—",
        "max_price": f"{max(prices):,}" if prices else "—",
        "freedos_count": sum(1 for p in rows if p["flags"].get("os_missing")),
        "barebone_count": sum(1 for p in rows if p["flags"].get("barebone")),
        "options_count": sum(1 for p in rows if p["flags"].get("has_options")),
        "benefit_count": sum(1 for p in rows if p["flags"].get("has_benefit_price")),
        "note": CATEGORY_NOTES.get(c, ""),
    })
    return meta


def base_ctx(catalog: Catalog, base: str, *, title: str, description: str, path: str,
             md_path: str | None = None, jsonld: list[dict] | None = None,
             lang: str = "ko", alternates: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {
        "site": SITE, "base": base, "title": title, "description": description,
        "canonical": f"{base}{path}", "md_url": (f"{base}{md_path}" if md_path else None),
        "jsonld": jsonld or [], "categories_nav": nav_categories(catalog), "ads": ads_ctx(),
        "current_path": path, "data_updated": data_updated(catalog), "query": None,
        "lang": lang, "alternates": alternates or [],
        "og_locale": "en_US" if lang == "en" else "ko_KR",
    }


def alternates_for(base: str, en_path: str, ko_path: str) -> list[dict[str, str]]:
    """hreflang en / ko / x-default — x-default 는 영문 페이지를 가리킨다."""
    b = base.rstrip("/")
    return [
        {"hreflang": "en", "url": f"{b}{en_path}"},
        {"hreflang": "ko", "url": f"{b}{ko_path}"},
        {"hreflang": "x-default", "url": f"{b}{en_path}"},
    ]


def data_updated_en(catalog: Catalog) -> str:
    s = catalog.retrieved_at or catalog.generated_at or ""
    return s[:16].replace("T", " ") + " KST" if s else "unknown"


def render(template_name: str, **ctx: Any) -> str:
    return _env.get_template(template_name).render(**ctx)


# ---------------------------------------------------------------------------
# 데이터 가공
# ---------------------------------------------------------------------------

def card_brief(p: dict[str, Any], catalog: Catalog) -> dict[str, Any]:
    b = _brief(p, catalog, include_links=False)
    b["url_id"] = url_id(p)
    return b


def product_groups(catalog: Catalog) -> list[dict[str, Any]]:
    groups = []
    for c in CATEGORY_ORDER:
        items = []
        for p in sorted(catalog.by_category.get(c, []), key=lambda x: x["prices"].get("sale_price_krw") or 10**15):
            items.append({"url_id": url_id(p), "name": p["name_ko"], "sale_price_krw": p["prices"].get("sale_price_krw") or 0})
        groups.append({"label": f"{CATEGORIES[c]['emoji']} {CATEGORIES[c]['name_ko']}", "items": items})
    return groups


def _quick_specs_display(p: dict[str, Any]):
    return key_specs(p, 8)


def spec_rows(p: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for s in SPEC_SCHEMA.get(p["category"], []):
        k = s["key"]
        v = p["specs"].get(k)
        rows.append({
            "key": k, "label": s["label"], "unit": s.get("unit") or "",
            "display": format_spec_value(p, k, v) if v is not None else None,
            "note": p["spec_notes"].get(k),
            "null_reason": p["null_reasons"].get(k, DEFAULT_NULL_REASON),
        })
    return rows


def option_rows(p: dict[str, Any]) -> list[dict[str, Any]]:
    base = p["prices"].get("sale_price_krw")
    rows = []
    for o in p.get("options") or []:
        sp = o.get("sale_price_krw")
        rows.append({
            "product_no": o.get("product_no"), "name": o.get("name"), "is_default": bool(o.get("is_default")),
            "sale_price_krw": sp, "benefit_price_krw": o.get("benefit_price_krw"),
            "delta": (sp - base) if sp is not None and base is not None else None,
            "sold_out": "품절" in (o.get("name") or ""),
        })
    return rows


def guides_for_category(c: str) -> list[dict[str, Any]]:
    out = []
    for g in GUIDES:
        if g["category"] == c:
            out.append({**g, "category_name": CATEGORIES[c]["name_ko"]})
    return out


def guide_public(g: dict[str, Any]) -> dict[str, Any]:
    return {**g, "category_name": CATEGORIES.get(g.get("category") or "", {}).get("name_ko", "공통")}


COMPAT_TARGETS: dict[str, list[str]] = {
    "laptop": ["monitor", "charger", "headset", "keyboard", "mouse", "router"],
    "monitor": ["laptop", "mini-pc"],
    "router": ["laptop"],
    "mini-pc": ["monitor", "charger", "keyboard", "mouse", "headset"],
    "keyboard": ["laptop", "mini-pc"],
    "mouse": ["laptop", "mini-pc"],
    "headset": ["laptop", "mini-pc"],
    "charger": ["laptop", "tablet"],
    "tablet": ["charger"],
    "vacuum": [],
}


def compat_partners(catalog: Catalog, p: dict[str, Any], limit_per_cat: int = 5) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for tc in COMPAT_TARGETS.get(p["category"], []):
        rows = catalog.by_category.get(tc, [])
        ucs = list(USE_CASES[tc].keys())
        scored = []
        for q in rows:
            sc = score_product(q, ucs[0], catalog)["score"]
            scored.append((sc, q))
        scored.sort(key=lambda x: -x[0])
        for sc, q in scored[:limit_per_cat]:
            out.append({"url_id": url_id(q), "label": f"{CATEGORIES[tc]['name_ko']} · {q['name_ko'][:56]} — {won(q['prices'].get('sale_price_krw'))}"})
    return out


def related_products(catalog: Catalog, p: dict[str, Any], n: int = 4) -> list[dict[str, Any]]:
    cat = p["category"]
    ucs = list(USE_CASES[cat].keys())
    scored = []
    for q in catalog.by_category.get(cat, []):
        if q["id"] == p["id"]:
            continue
        s = score_product(q, ucs[0], catalog)["score"]
        # 가격대가 비슷한 상품을 약간 가산
        diff = abs((q["prices"].get("sale_price_krw") or 0) - (p["prices"].get("sale_price_krw") or 0))
        base_p = p["prices"].get("sale_price_krw") or 1
        scored.append((s - min(15, diff / base_p * 20), q))
    scored.sort(key=lambda x: -x[0])
    return [card_brief(q, catalog) for _, q in scored[:n]]


def sticky_items_for(catalog: Catalog, base: str, products: list[dict[str, Any]], src: str, prefix_letters: bool = True) -> list[dict[str, Any]]:
    """하단 고정 Sticky CTA 바 버튼 목록 — 실제 /go/ 구매 확인 링크 + 판매처 최저가 확인 링크."""
    out: list[dict[str, Any]] = []
    for i, p in enumerate(products):
        pl = purchase_links_for(p, catalog, base=base, src=src)
        cp = next((l for l in pl["links"] if l["type"] == "coupang_partners"), None)
        name = p["name_ko"]
        out.append({
            "key": chr(65 + i) if prefix_letters else str(i + 1),
            "name": name,
            "short": (name[:16] + "…") if len(name) > 16 else name,
            "purchase_url": cp["url"] if cp else None,
            "purchase_scope": cp["scope"] if cp else None,
            "source_url": p["source"]["url"],
            "sale_krw": p["prices"].get("sale_price_krw"),
            "total_krw": p["prices"].get("effective_price_krw"),
        })
    return out


def recommend_field_groups() -> list[dict[str, Any]]:
    """추천 계산기 폼 필드 정의 (render.py에서 한 곳에 관리)."""
    def num(key, label, placeholder="", step="1", min_=0):
        return {"key": key, "label": label, "type": "number", "placeholder": placeholder, "step": step, "min": min_}

    def sel(key, label, options):
        return {"key": key, "label": label, "type": "select", "options": [{"value": v, "label": l} for v, l in options]}

    term = lambda key, label: {"key": key, "label": label, "type": "checkbox"}
    any_yes = lambda key, label, yes_label: sel(key, label, [("", "상관없음"), ("1", yes_label)])
    return [
        {"cat": "laptop", "label": "노트북 조건", "fields": [
            num("max_weight_kg", "최대 무게(kg)", "예: 1.5", "0.1"),
            sel("min_ram_gb", "필요 RAM", [("", "상관없음"), ("8", "8GB 이상"), ("16", "16GB 이상"), ("32", "32GB 이상")]),
            sel("min_storage_gb", "필요 저장공간", [("", "상관없음"), ("256", "256GB 이상"), ("512", "512GB 이상"), ("1024", "1TB 이상")]),
            num("min_screen_inch", "최소 화면(인치)", "예: 15.6", "0.1"),
            num("max_screen_inch", "최대 화면(인치)", "예: 16", "0.1"),
            sel("require_os", "운영체제", [("", "상관없음"), ("windows", "Windows 포함 필요")]),
            any_yes("require_usb_pd", "USB-C PD 충전", "PD 충전 지원"),
            sel("require_gpu", "그래픽", [("", "상관없음"), ("dedicated", "외장그래픽"), ("rtx_50", "RTX 50 시리즈")]),
            num("min_battery_wh", "배터리 최소(Wh)", "예: 60", "1"),
        ], "note": "무게는 표기 범위의 상한 기준. OS·RAM·저장공간 요건은 옵션 가격으로 총액을 다시 계산합니다."},
        {"cat": "monitor", "label": "모니터 조건", "fields": [
            num("min_screen_inch", "최소 화면(인치)", "예: 27", "0.1"),
            num("min_refresh_hz", "최소 주사율(Hz)", "예: 120", "1"),
            sel("min_resolution_tier", "최소 해상도", [("", "상관없음"), ("FHD", "FHD(1920x1080 이상)"), ("QHD", "QHD(2560x1440 이상)"), ("4K", "4K(3840x2160)")]),
            any_yes("require_height_adjust", "높낮이 조절", "높낮이 조절 지원"),
            any_yes("require_usb_c", "USB-C 단자", "USB-C 단자 있음"),
            num("min_usb_c_pd_w", "USB-C PD 최소(W)", "예: 65", "1"),
            any_yes("require_vesa", "VESA 마운트", "VESA 마운트 지원"),
            any_yes("require_hdr", "HDR", "HDR 지원"),
        ], "note": "USB-C 단자와 PD 출력(W)은 별개입니다. PD 출력이 표기되지 않은 제품은 min_usb_c_pd_w 조건에서 탈락(확인 불가)합니다."},
        {"cat": "router", "label": "공유기 조건", "fields": [
            sel("min_wifi_gen", "최소 Wi-Fi 규격", [("", "상관없음"), ("Wi-Fi 5", "Wi-Fi 5 이상"), ("Wi-Fi 6", "Wi-Fi 6 이상"), ("Wi-Fi 6E", "Wi-Fi 6E 이상"), ("Wi-Fi 7", "Wi-Fi 7")]),
            num("min_lan_ports", "최소 LAN 포트 수", "예: 4", "1"),
            sel("min_wired_speed_mbps", "최소 유선 속도", [("", "상관없음"), ("1000", "1Gbps(1000Mbps)"), ("2500", "2.5Gbps(2500Mbps)"), ("10000", "10Gbps")]),
            any_yes("require_vpn", "VPN 기능", "VPN 지원"),
            any_yes("require_mesh", "메시(Easy Mesh)", "메시 지원"),
        ], "note": "인터넷 회선이 1Gbps라면 min_wired_speed_mbps=1000을 선택하세요. 유선 기기 수는 min_lan_ports로 확인합니다."},
        {"cat": "mini-pc", "label": "미니PC 조건", "fields": [
            sel("min_ram_gb", "필요 RAM", [("", "상관없음"), ("8", "8GB 이상"), ("16", "16GB 이상"), ("32", "32GB 이상")]),
            sel("min_storage_gb", "필요 저장공간", [("", "상관없음"), ("256", "256GB 이상"), ("512", "512GB 이상"), ("1024", "1TB 이상")]),
            any_yes("require_barebone_excluded", "베어본 제외", "베어본(RAM·SSD·OS 미포함) 제외"),
        ], "note": "베어본은 RAM·SSD·OS 가격이 빠진 본체 가격입니다."},
        {"cat": "keyboard", "label": "키보드 조건", "fields": [
            any_yes("require_mechanical", "기계식(자기축·무접점 포함)", "기계식 계열"),
            any_yes("require_silent", "저소음", "저소음·무소음"),
            any_yes("require_wireless", "무선", "무선(2.4GHz/블루투스)"),
            any_yes("require_bluetooth", "블루투스", "블루투스"),
            any_yes("require_numpad", "숫자 키패드", "풀배열(숫자패드)"),
        ]},
        {"cat": "mouse", "label": "마우스 조건", "fields": [
            any_yes("require_silent", "무소음", "무소음·저소음"),
            any_yes("require_vertical", "버티컬", "버티컬 형태"),
            any_yes("require_wireless", "무선", "무선(2.4GHz/블루투스)"),
            any_yes("require_bluetooth", "블루투스", "블루투스"),
        ]},
        {"cat": "vacuum", "label": "청소기 조건", "fields": [
            sel("require_vacuum_type", "청소기 유형", [("", "상관없음"), ("stick", "무선 핸디스틱"), ("robot", "로봇청소기"), ("canister", "유선 캐니스터")]),
            any_yes("require_mop", "물걸레 포함", "물걸레 흡입구 포함"),
            any_yes("require_auto_empty", "자동 먼지비움", "자동 먼지비움 지원"),
            num("min_suction_pa", "최소 흡입력(Pa)", "예: 25000", "1000"),
            num("min_runtime_min", "최소 사용시간(분)", "예: 40", "1"),
        ], "note": "Pa 표기 모델에만 min_suction_pa가 적용됩니다. W 표기 모델은 '확인 불가'로 탈락합니다."},
        {"cat": "charger", "label": "충전기 조건", "fields": [
            sel("require_powerbank", "종류", [("", "상관없음"), ("0", "충전기(어댑터)"), ("1", "보조배터리")]),
            num("min_output_w", "최소 최대출력(W)", "예: 65", "1"),
            num("min_pd_w", "최소 PD 출력(W)", "예: 45", "1"),
            num("min_ports", "최소 포트 수", "예: 2", "1"),
            num("min_capacity_mah", "보조배터리 최소 용량(mAh)", "예: 10000", "1000"),
        ]},
        {"cat": "headset", "label": "헤드셋 조건", "fields": [
            any_yes("require_wireless", "무선", "무선(2.4GHz/블루투스)"),
            any_yes("require_bluetooth", "블루투스", "블루투스"),
            any_yes("require_surround", "가상 7.1 서라운드", "가상 7.1 서라운드"),
            any_yes("require_mic", "마이크", "마이크 포함"),
            num("min_battery_hours", "최소 배터리(시간)", "예: 30", "1"),
        ]},
        {"cat": "tablet", "label": "태블릿 조건", "fields": [
            num("min_screen_inch", "최소 화면(인치)", "예: 11", "0.1"),
            sel("min_ram_gb", "필요 RAM", [("", "상관없음"), ("8", "8GB 이상"), ("12", "12GB 이상")]),
            sel("min_storage_gb", "필요 저장공간", [("", "상관없음"), ("128", "128GB 이상"), ("256", "256GB 이상")]),
            any_yes("require_cellular", "셀룰러(5G/LTE)", "셀룰러 통신 필요"),
        ]},
        {"cat": "cable", "label": "USB-C 케이블 조건", "fields": [
            num("min_power_w", "최소 최대 충전 출력(W)", "예: 100", "1"),
            num("min_data_rate_gbps", "최소 데이터 속도(Gbps)", "예: 10", "0.1"),
            term("require_e_marker", "E-Marker 칩 표기 필수"),
        ], "note": "100W=5A·20V(5A 케이블), 240W=EPR 케이블. 판매 페이지에 없는 값은 확인 불가로 탈락합니다."},
        {"cat": "hub", "label": "USB-C 허브 조건", "fields": [
            num("min_ports", "최소 총 포트 수", "예: 6", "1"),
            num("min_hdmi_ports", "최소 HDMI 포트 수", "예: 1", "1"),
            num("min_hub_pd_w", "PD 패스스루 최소 W", "예: 100", "1"),
            term("require_ethernet", "유선 LAN(이더넷) 필수"),
        ], "note": "HDMI 포트가 있어도 최대 영상(4K@30Hz/4K@60Hz)은 별도 스펙입니다. PD 패스스루 미표기는 확인 불가로 탈락합니다."},
    ]


# ---------------------------------------------------------------------------
# 페이지 렌더러
# ---------------------------------------------------------------------------

def render_home(catalog: Catalog, base: str, path: str = "/",
                alternates: list[dict[str, str]] | None = None) -> str:
    cats = [_category_meta(catalog, c) for c in CATEGORY_ORDER]
    picks_cats = ["laptop", "monitor", "router", "mini-pc", "keyboard", "mouse", "vacuum", "charger"]
    picks = []
    for c in picks_cats:
        uc = list(USE_CASES[c].keys())[0]
        rows = catalog.by_category.get(c, [])
        if not rows:
            continue
        best = max(rows, key=lambda p: score_product(p, uc, catalog)["score"])
        picks.append(card_brief(best, catalog))
    # 실제 계산에서 나온 오늘의 팁 문장
    tv = next((p for p in catalog.products if p["product_no"] == "1327342"), None)
    if tv:
        v = tool_verify_option_trap(catalog, {"product_id": tv["id"], "needs": {"min_ram_gb": 32}})
        res = resolve_option(tv, {"min_ram_gb": 32})
        opt = res.get("chosen_option")
        example_note = (
            f"{tv['name_ko']}는 기본 판매가 {won(tv['prices']['sale_price_krw'])}이지만, RAM 32GB 요건을 채우면 "
            f"'{opt['name']}' 옵션 {won(opt['sale_price_krw'])}가 됩니다(차액 {won(opt['sale_price_krw'] - tv['prices']['sale_price_krw'])})."
            if opt else "옵션에 따라 실총액이 달라집니다."
        )
    else:
        example_note = "옵션에 따라 실총액이 달라집니다."
    ai_tools = [
        {"name": "recommend_by_constraints", "short": "예산·무게·RAM·OS 등 제약 → 추천 + 탈락 사유 + 실총액"},
        {"name": "verify_option_trap", "short": "프리도스·베어본·추가/교체·혜택가·배송비 실총액 검증"},
        {"name": "check_compatibility", "short": "노트북×모니터 USB-C PD·단자, 충전기, 공유기 호환성"},
        {"name": "compare_products", "short": "2~5개 정규 스펙 비교표 + 용도별 점수"},
        {"name": "search_products", "short": "키워드·가격·카테고리 검색"},
        {"name": "get_purchase_links", "short": "등록된 쿠팡 제휴 링크 + 판매처 출처 + 공정위 고지"},
        {"name": "solve_charging_compatibility", "short": "기기 프로파일 15종 × 충전기 PD·PPS·포트·5A 케이블 판정"},
        {"name": "optimize_gear_bundle", "short": "예산 내 충전 번들 3안(최저가·균형·최고출력)"},
        {"name": "check_airline_powerbank", "short": "보조배터리 Wh 계산·기내 반입 기준(100/160Wh)"},
        {"name": "list_chains", "short": "기기별 호환 조합(충전기·케이블·허브·보조배터리) + 제휴 구매 링크 + 함정 경고"},
    ]
    ctx = base_ctx(
        catalog, base, path=path, alternates=alternates,
        title="AI 몰 — AI가 스펙·실총액·호환성을 계산하는 쇼핑 판단 엔진",
        description="노트북·모니터·공유기·미니PC·청소기·충전기·헤드셋·태블릿·USB-C 케이블·허브 등 실측 180개 상품을 프리도스·베어본·옵션·배송비까지 계산해 추천·검증하고 쿠팡 제휴 최저가 링크로 연결하는 무료 AI 쇼핑 엔진. AI 에이전트용 원격 MCP 제공.",
        jsonld=[website_jsonld(base), {
            "@context": "https://schema.org", "@type": "ItemList", "name": "AI 몰 카테고리",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": c["name_ko"], "url": f"{base}/c/{c['slug']}"} for i, c in enumerate(cats)],
        }],
    )
    ctx.update({"categories": cats, "picks": picks, "guides": [guide_public(g) for g in GUIDES[:4]], "ai_tools": ai_tools,
                "total_products": len(catalog.products), "category_count": len(cats), "example_note": example_note})
    return render("index.html", **ctx)


def _parse_price(v: str | None) -> int | None:
    if v is None or str(v).strip() == "":
        return None
    try:
        return int(float(str(v).replace(",", "")))
    except ValueError:
        return None


def render_category(catalog: Catalog, base: str, category: str, params: dict[str, Any]) -> tuple[str, int]:
    if category not in CATEGORIES:
        return render_not_found(catalog, base, "없는 카테고리입니다."), 404
    meta = _category_meta(catalog, category)
    filters = {
        "q": (params.get("q") or "").strip(), "brand": (params.get("brand") or "").strip(),
        "min_price": _parse_price(params.get("min_price")), "max_price": _parse_price(params.get("max_price")),
        "sort": params.get("sort") or ("relevance" if params.get("q") else "value"),
    }
    args: dict[str, Any] = {"category": category, "sort": filters["sort"], "limit": 100}
    if filters["q"]:
        args["query"] = filters["q"]
    if filters["brand"]:
        args["brand"] = filters["brand"]
    if filters["min_price"] is not None:
        args["min_price_krw"] = filters["min_price"]
    if filters["max_price"] is not None:
        args["max_price_krw"] = filters["max_price"]
    res = tool_search_products(catalog, args)
    brands = sorted({(p.get("brand") or "").strip() for p in catalog.by_category.get(category, []) if p.get("brand")})
    guides = guides_for_category(category)
    cat_payload = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": f"{meta['name_ko']} 비교·추천 — AI 몰", "description": meta["description"],
        "url": f"{base}/c/{category}",
        "mainEntity": {"@type": "ItemList", "numberOfItems": res["total_matched"],
                       "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": it["name"], "url": f"{base}{it['url']}"} for i, it in enumerate(res["results"][:40])]},
    }
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": meta["name_ko"], "item": f"{base}/c/{category}"}]}
    ctx = base_ctx(catalog, base, path=f"/c/{category}", md_path=f"/c/{category}.md",
                   title=f"{meta['name_ko']} 비교·추천 — 스펙·실총액·옵션 검증 | AI 몰",
                   description=meta["description"], jsonld=[cat_payload, crumb])
    ctx.update({"cat": meta, "products": res["results"], "total_matched": res["total_matched"], "brands": brands,
                "filters": filters, "schema_keys": [s["label"] for s in SPEC_SCHEMA[category]][:14],
                "category_guides": guides})
    return render("category.html", **ctx), 200


def render_product(catalog: Catalog, base: str, key: str) -> tuple[str, int]:
    p = catalog.find(key)
    if not p:
        return render_not_found(catalog, base, "없는 상품입니다."), 404
    cat = CATEGORIES[p["category"]]
    v = tool_verify_option_trap(catalog, {"product_id": p["id"]})
    links = purchase_links_for(p, catalog, base=base, src="product")
    ld = product_jsonld_ctx(p, base)
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": cat["name_ko"], "item": f"{base}/c/{p['category']}"},
        {"@type": "ListItem", "position": 3, "name": p["name_ko"], "item": f"{base}/p/{url_id(p)}"}]}
    ctx = base_ctx(catalog, base, path=f"/p/{url_id(p)}", md_path=f"/p/{url_id(p)}.md",
                   title=f"{p['name_ko']} — 가격·스펙·옵션 실총액 | AI 몰",
                   description=f"{p['name_ko']} 판매가 {won(p['prices'].get('sale_price_krw'))}, 실총액 {won(p['prices'].get('effective_price_krw'))}. {cat['name_ko']} 정규 스펙·옵션·프리도스/베어본 여부·구매 링크.",
                   jsonld=[ld, crumb])
    s0 = sticky_items_for(catalog, base, [p], "product_sticky", prefix_letters=False)[0]
    sticky_buttons: list[dict[str, Any]] = []
    if s0["purchase_url"]:
        sticky_buttons.append({"label": "쿠팡에서 이 상품 보기(제휴) →", "url": s0["purchase_url"], "accent": True})
    sticky_buttons.append({"label": f"최저가 확인({p['source']['retailer']})", "url": s0["source_url"], "accent": False})
    sticky_ctx = {
        "title": f"{p['name_ko'][:44]} · 실총액 {won(p['prices'].get('effective_price_krw'))}",
        "subtitle": f"판매가 {won(p['prices'].get('sale_price_krw'))} + 배송비 {won(p['prices'].get('shipping_fee_krw') or 0)} · '혜택가'는 조건부",
        "buttons": sticky_buttons,
    }
    ctx.update({"p": p, "cat": cat, "url_id": url_id(p), "v": v, "links": links, "sticky_ctx": sticky_ctx,
                "spec_rows": spec_rows(p), "option_rows": option_rows(p), "spec_rows_text": bool(p.get("spec_text_ko")),
                "compat_partners": compat_partners(catalog, p), "related": related_products(catalog, p, 4)})
    return render("product.html", **ctx), 200


def product_jsonld_ctx(p: dict[str, Any], base: str) -> dict[str, Any]:
    from schema import product_jsonld
    return product_jsonld(p, base)


def render_search(catalog: Catalog, base: str, params: dict[str, Any]) -> str:
    q = (params.get("q") or "").strip()
    category = params.get("category") or ""
    sort = params.get("sort") or ("relevance" if q else "value")
    is_search = ("q" in params) or ("category" in params and params.get("category") != "")
    results: list[dict[str, Any]] = []
    total = 0
    if is_search:
        args: dict[str, Any] = {"sort": sort, "limit": 30}
        if q:
            args["query"] = q
        if category in CATEGORIES:
            args["category"] = category
        r = tool_search_products(catalog, args)
        results, total = r["results"], r["total_matched"]
    cats = [_category_meta(catalog, c) for c in CATEGORY_ORDER]
    ctx = base_ctx(catalog, base, path="/search",
                   title=(f"‘{q}’ 검색 — AI 몰" if q else "검색 — AI 몰"),
                   description="AI 몰 상품 검색 — 스펙·실총액 기준으로 전자제품을 찾아보세요.")
    ctx.update({"results": results, "total_matched": total, "query": q, "category": category, "sort": sort, "categories": cats})
    return render("search.html", **ctx)


def render_compare(catalog: Catalog, base: str, ids: list[str], use_case: str | None, budget: int | None) -> str:
    from engine import tool_compare_products
    ids = [x for x in ids if x]
    ids_display = []
    for x in ids:
        q = catalog.find(x)
        ids_display.append(url_id(q) if q else x)
    error = None
    result = None
    min_total = None
    use_case_label = ""
    sticky: list[dict[str, Any]] = []
    if len(ids) >= 1:
        if len(ids) < 2:
            error = "비교하려면 상품을 2개 이상 선택하세요."
        else:
            try:
                result = tool_compare_products(catalog, {"product_ids": ids, "use_case": use_case or None, "budget_krw": budget}, base=base)
                totals = [x["unconditional_total_krw"] for x in result["price_comparison"] if x["unconditional_total_krw"] is not None]
                min_total = min(totals) if totals else None
                if use_case and use_case in USE_CASES.get(result["category"], {}):
                    use_case_label = USE_CASES[result["category"]][use_case]["label"]
                prods = [catalog.find(pr["product_id"]) for pr in result["products"]]
                sticky = sticky_items_for(catalog, base, [q for q in prods if q], "compare", prefix_letters=False)
                for s_item, pr in zip(sticky, result["price_comparison"]):
                    s_item["total_krw"] = pr["unconditional_total_krw"]
                    s_item["is_cheapest"] = pr["unconditional_total_krw"] is not None and pr["unconditional_total_krw"] == min_total
            except ValueError as e:
                error = str(e)
    sticky_ctx = None
    if sticky:
        cheapest = next((x for x in sticky if x.get("is_cheapest")), sticky[0])
        btns = []
        for s_item in sticky:
            if s_item["purchase_url"]:
                btns.append({"label": f"{s_item['key']}. {s_item['short']} 쿠팡 보기(제휴)", "url": s_item["purchase_url"], "accent": bool(s_item.get("is_cheapest"))})
        if cheapest.get("source_url"):
            btns.append({"label": f"최저가 확인({cheapest['short']})", "url": cheapest["source_url"], "accent": False})
        sticky_ctx = {
            "title": (f"실총액 최저: {cheapest['short']} ({won(min_total)})" if min_total is not None else "비교 결과 구매 확인"),
            "subtitle": f"비교 {len(sticky)}개 · 실총액 = 판매가+배송비(혜택가 제외) · 제휴 링크로 최저가 확인",
            "buttons": btns,
        }
    ctx = base_ctx(catalog, base, path="/compare", title="상품 비교표 — 스펙 차이·더 나은 값·용도별 점수 | AI 몰",
                   description="같은 카테고리 상품 2~5개를 정규 스펙·가격·용도별 점수로 나란히 비교하는 무료 도구.")
    ctx.update({"product_groups": product_groups(catalog), "selected_ids": ids_display, "use_case": use_case or "",
                "budget_krw": budget, "use_case_map": {c: USE_CASES[c] for c in CATEGORY_ORDER},
                "result": result, "error": error, "min_total": min_total, "use_case_label": use_case_label,
                "sticky": sticky, "sticky_ctx": sticky_ctx})
    return render("compare.html", **ctx)


def render_recommend(catalog: Catalog, base: str, params: dict[str, Any]) -> str:
    from engine import tool_recommend_by_constraints
    groups = recommend_field_groups()
    category = params.get("category") or "laptop"
    use_case = params.get("use_case") or ""
    submitted: dict[str, Any] = {}
    constraints: dict[str, Any] = {}
    budget = _parse_price(params.get("budget_krw"))
    # 폼 값 보존 + 제약조건 조립
    for g in groups:
        if g["cat"] != category:
            continue
        # 같은 키가 여러 카테고리 그룹에 있을 수 있어(cat 일치 그룹만) 여기서 수집
        for f in g["fields"]:
            k = f["key"]
            raw = params.get(k)
            if raw is None:
                continue
            raw = str(raw).strip()
            submitted[k] = raw
            if raw == "":
                continue
            if f["type"] == "number":
                try:
                    val: Any = float(raw) if "." in raw else int(raw)
                except ValueError:
                    continue
                constraints[k] = val
            elif f["type"] == "checkbox":
                if raw == "1":
                    constraints[k] = True
            else:
                if f["key"] == "require_os":
                    constraints[k] = raw
                elif k == "require_powerbank":
                    constraints[k] = raw == "1"
                elif k in ("min_ram_gb", "min_storage_gb", "min_lan_ports", "min_ports", "min_capacity_mah",
                           "min_refresh_hz", "min_usb_c_pd_w", "min_battery_wh", "min_suction_pa", "min_runtime_min",
                           "min_output_w", "min_pd_w", "min_battery_hours"):
                    try:
                        constraints[k] = int(float(raw))
                    except ValueError:
                        pass
                elif k == "min_screen_inch":
                    try:
                        constraints[k] = float(raw)
                    except ValueError:
                        pass
                elif k == "min_wired_speed_mbps":
                    try:
                        constraints[k] = int(float(raw))
                    except ValueError:
                        pass
                else:
                    constraints[k] = raw
    if budget is not None:
        submitted["budget_krw"] = str(budget)
    rec_result = None
    rec_error = None
    if "category" in params:
        args: dict[str, Any] = {"category": category, "limit": 5, "include_disqualified": True}
        if use_case:
            args["use_case"] = use_case
        if budget is not None:
            args["budget_krw"] = budget
        args["constraints"] = {k: v for k, v in constraints.items() if k != "budget_krw"}
        try:
            rec_result = tool_recommend_by_constraints(catalog, args, base=base)
        except ValueError as e:
            rec_error = str(e)
    ctx = base_ctx(catalog, base, path="/recommend", title="제약조건 추천 계산기 — 예산·무게·RAM·OS 포함 실총액 | AI 몰",
                   description="예산·무게·RAM·OS·단자 등 하드 조건으로 상품을 거르고, 옵션 포함 실총액과 용도별 점수·탈락 사유를 계산합니다.")
    ctx.update({"categories": [_category_meta(catalog, c) for c in CATEGORY_ORDER], "field_groups": groups,
                "category": category, "use_case": use_case, "submitted": submitted,
                "use_case_map": {c: USE_CASES[c] for c in CATEGORY_ORDER},
                "rec_result": rec_result, "rec_error": rec_error})
    return render("recommend.html", **ctx)


def render_verify(catalog: Catalog, base: str, params: dict[str, Any]) -> str:
    from engine import tool_verify_option_trap
    selected_id = (params.get("product_id") or "").strip()
    form = {
        "min_ram_gb": str(params.get("min_ram_gb") or ""), "min_storage_gb": str(params.get("min_storage_gb") or ""),
        "require_os": str(params.get("require_os") or ""),
        "include_shipping": "0" if str(params.get("include_shipping") or "").lower() in ("0", "false", "off") else "1",
        "include_benefit_price": "1" if str(params.get("include_benefit_price") or "").lower() in ("1", "true", "on") else "0",
    }
    v = None
    verify_error = None
    if selected_id:
        p = catalog.find(selected_id)
        if not p:
            verify_error = f"상품을 찾을 수 없습니다: {selected_id}"
        else:
            selected_id = url_id(p)
            needs: dict[str, Any] = {}
            if form["min_ram_gb"]:
                needs["min_ram_gb"] = int(form["min_ram_gb"])
            if form["min_storage_gb"]:
                needs["min_storage_gb"] = int(form["min_storage_gb"])
            if form["require_os"]:
                needs["require_os"] = form["require_os"]
            v = tool_verify_option_trap(catalog, {
                "product_id": p["id"], "needs": needs,
                "include_benefit_price": form["include_benefit_price"] == "1",
                "include_shipping": form["include_shipping"] == "1",
            })
            pv = _price_summary(p, include_shipping=form["include_shipping"] == "1")
            # 렌더 편의 — 기본 실총액
            v["totals"]["base_unconditional_total_krw"] = pv["unconditional_total_krw"] if pv["unconditional_total_krw"] is not None else p["prices"].get("sale_price_krw")
            if v["findings"] == []:
                pass
    ctx = base_ctx(catalog, base, path="/verify", title="옵션 함정·실총액 검사 — 프리도스·베어본·혜택가 조건 | AI 몰",
                   description="상품 표시가에 OS·RAM·SSD가 포함됐는지, 옵션 추가/교체·조건부 혜택가·배송비를 포함한 실제 총액은 얼마인지 계산합니다.")
    ctx.update({"product_groups": product_groups(catalog), "selected_id": selected_id, "form": form,
                "v": v, "verify_error": verify_error})
    return render("verify.html", **ctx)


def render_compatibility(catalog: Catalog, base: str, params: dict[str, Any]) -> str:
    from engine import tool_check_compatibility
    raw_ids = [params.get(k) for k in ("p0", "p1", "p2", "id1", "id2", "id3")]
    selected = []
    for v in raw_ids:
        if v and v.strip() and v.strip() not in selected:
            selected.append(v.strip())
    selected = selected[:3]
    internet = _parse_price(params.get("internet_speed_mbps"))
    wired = _parse_price(params.get("wired_devices"))
    comp = None
    comp_error = None
    if selected:
        args: dict[str, Any] = {"product_ids": selected}
        if internet:
            args["internet_speed_mbps"] = internet
        if wired is not None:
            args["wired_devices"] = wired
        try:
            comp = tool_check_compatibility(catalog, args)
        except ValueError as e:
            comp_error = str(e)
        # selected를 url_id로 정규화
        selected = [catalog.find(x) and url_id(catalog.find(x)) or x for x in selected]
    ctx = base_ctx(catalog, base, path="/compatibility", title="조합 호환성 판정 — 노트북×모니터 USB-C PD·충전기·공유기 | AI 몰",
                   description="노트북과 모니터의 공통 영상 단자·USB-C PD 충전 출력, 충전기 출력, 헤드셋·키보드·마우스 연결, 공유기 회선·LAN 포트 호환성을 판정합니다.")
    ctx.update({"product_groups": product_groups(catalog), "selected": selected, "internet_speed_mbps": internet,
                "wired_devices": wired, "comp": comp, "comp_error": comp_error})
    return render("compatibility.html", **ctx)


def render_guides(catalog: Catalog, base: str) -> str:
    ctx = base_ctx(catalog, base, path="/guides", title="구매 전 계산 가이드 — 프리도스·베어본·옵션·혜택가 | AI 몰",
                   description="노트북·모니터·공유기·미니PC·청소기·충전기·헤드셋·태블릿·USB-C 케이블·허브 구매 전에 실총액과 호환성을 계산하는 방법을 정리한 가이드 26편.")
    ctx.update({"guides": [guide_public(g) for g in GUIDES]})
    return render("guides.html", **ctx)


def render_guide(catalog: Catalog, base: str, slug: str) -> tuple[str, int]:
    g = GUIDE_BY_SLUG.get(slug)
    if not g:
        return render_not_found(catalog, base, "없는 가이드입니다."), 404
    gp = guide_public(g)
    cat = g.get("category")
    related = []
    if cat:
        ucs = list(USE_CASES[cat].keys())
        rows = sorted(catalog.by_category.get(cat, []), key=lambda q: -score_product(q, ucs[0], catalog)["score"])[:4]
        related = [card_brief(q, catalog) for q in rows]
    ld = [
        {"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "description": g["description"],
         "datePublished": "2026-12-25", "dateModified": GUIDES_UPDATED, "inLanguage": "ko-KR",
         "author": {"@type": "Organization", "name": "AI 몰"}, "publisher": {"@type": "Organization", "name": "AI 몰"},
         "mainEntityOfPage": f"{base}/guides/{slug}"},
    ]
    if g.get("faq"):
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in g["faq"]]})
    ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "가이드", "item": f"{base}/guides"},
        {"@type": "ListItem", "position": 3, "name": g["title"], "item": f"{base}/guides/{slug}"}]})
    ctx = base_ctx(catalog, base, path=f"/guides/{slug}", md_path=f"/guides/{slug}.md",
                   title=f"{g['title']} | AI 몰 가이드", description=g["description"], jsonld=ld)
    ctx.update({"g": gp, "cat_count": len(catalog.by_category.get(cat or "", [])), "related": related, "updated": GUIDES_UPDATED})
    return render("guide.html", **ctx), 200


def render_tool_airline(catalog: Catalog, base: str, params: dict[str, Any]) -> tuple[str, int]:
    from charging import airline_powerbank_check
    form = {
        "capacity_mah": str(params.get("capacity_mah") or ""),
        "voltage": str(params.get("voltage") or "3.7"),
        "wh": str(params.get("wh") or ""),
    }
    result = None
    if form["capacity_mah"] or form["wh"]:
        try:
            cap = float(form["capacity_mah"].replace(",", "")) if form["capacity_mah"] else None
            volt = float(form["voltage"] or 3.7)
            whv = float(form["wh"].replace(",", "")) if form["wh"] else None
            result = airline_powerbank_check(capacity_mah=cap, voltage=volt, wh=whv)
        except (ValueError, TypeError):
            result = None
    powerbanks = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") == "보조배터리" and sp.get("capacity_mah"):
            a = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
            powerbanks.append({"name": p["name_ko"], "url": f"/p/{url_id(p)}", "capacity_mah": sp["capacity_mah"], "wh": a["wh"],
                               "verdict": a["verdict"], "label": a["label"], "sale_price_krw": p["prices"]["sale_price_krw"]})
    powerbanks.sort(key=lambda x: x["wh"])
    faq = [
        {"q": "20,000mAh 보조배터리는 비행기에 탈 수 있나요?", "a": "3.7V 기준 약 74Wh로 100Wh 이하이므로 항공사 승인 없이 기내 반입이 가능한 구간에 해당합니다. 위탁 수하물에는 넣을 수 없으니 기내 가방에 넣어 주세요."},
        {"q": "Wh가 표기되지 않은 제품은 어떻게 하나요?", "a": "제품 라벨의 mAh와 V(또는 Wh)를 확인해 mAh ÷ 1000 × V로 계산합니다. 전압 표기가 없으면 리튬이온 일반값 3.7V로 계산하며, 공항에서 확인 근거로 제품 라벨을 보여 주는 것이 좋습니다."},
        {"q": "보조배터리를 부쳐도 되나요?", "a": "보통 보조배터리·여분 리튬 배터리는 위탁 수하물(화물칸) 금지·기내 반입만 허용됩니다. 항공사 규정을 확인하세요."},
    ]
    ld = [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": "보조배터리 Wh 계산기 · 기내 반입 기준 — AI 몰",
         "url": f"{base}/tools/airline-battery-wh", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any", "inLanguage": "ko-KR",
         "description": "보조배터리 mAh를 Wh로 환산하고 100Wh·160Wh 기내 반입 기준을 판정하는 무료 계산기."},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "기내 보조배터리 Wh 계산기", "item": f"{base}/tools/airline-battery-wh"}]},
    ]
    ctx = base_ctx(catalog, base, path="/tools/airline-battery-wh",
                   title="보조배터리 Wh 계산기 · 기내 반입 기준(100Wh·160Wh) | AI 몰",
                   description="보조배터리 mAh를 Wh로 환산해 기내 반입 가능 여부를 계산합니다. 100Wh 이하 기내 반입, 100~160Wh 항공사 승인, 160Wh 초과 불가. 20,000mAh=약 74Wh.", jsonld=ld,
                   alternates=alternates_for(base, "/en/tools/airline-battery-wh", "/tools/airline-battery-wh"))
    ctx.update({"form": form, "result": result, "powerbanks": powerbanks})
    return render("tool_airline.html", **ctx), 200


def _getlist(params: Any, key: str) -> list[str]:
    if hasattr(params, "getlist"):
        return [x for x in params.getlist(key) if x]
    v = params.get(key)
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v if x]
    return [str(v)]


def render_tool_charging(catalog: Catalog, base: str, params: Any) -> tuple[str, int]:
    from charging import list_device_profiles, optimize_gear_bundle, solve_charging_compatibility, PROFILE_REFERENCE_NOTE
    profiles = list_device_profiles()
    selected_devices = _getlist(params, "device")
    if not selected_devices and params.get("device"):
        selected_devices = [str(params.get("device"))]
    charger_id = (params.get("charger_id") or "").strip()
    mode = (params.get("mode") or ("check" if charger_id else ("bundle" if params.get("budget_krw") else ""))).strip()
    budget_raw = params.get("budget_krw")
    budget = _parse_price(budget_raw) if budget_raw not in (None, "") else None
    wp_raw = params.get("want_powerbank")
    want_pb = None if wp_raw in (None, "") else (str(wp_raw) == "1")
    travel = str(params.get("travel") or "0") == "1"
    cable_a = str(params.get("cable_max_a") or "")
    check = bundle = None
    err = None
    if mode == "check":
        if not selected_devices or not charger_id:
            err = "기기와 충전기를 하나씩 선택해 주세요."
        else:
            args: dict[str, Any] = {"devices": selected_devices, "charger_id": charger_id}
            if cable_a == "3":
                args["cable_max_a"] = 3
            elif cable_a == "5":
                args["cable_max_a"] = 5
            elif cable_a == "5_240w":
                args["cable_max_a"] = 5
                args["cable_max_w"] = 240
            try:
                check = solve_charging_compatibility(catalog, args, base=base)
            except ValueError as e:
                err = str(e)
    elif mode == "bundle":
        if not selected_devices or budget is None:
            err = "충전할 기기와 예산을 입력해 주세요."
        else:
            try:
                bundle = optimize_gear_bundle(catalog, {"devices": selected_devices, "budget_krw": budget, "want_powerbank": want_pb, "travel": travel}, base=base)
                if bundle.get("message"):
                    err = None  # 번들 결과 안에 안내 표시
            except ValueError as e:
                err = str(e)
    charger_rows = catalog.by_category.get("charger", [])
    charger_groups = [
        {"label": "충전기(어댑터)", "items": [{"url_id": url_id(p), "name": p["name_ko"], "sale_price_krw": p["prices"]["sale_price_krw"]} for p in charger_rows if p["specs"].get("device_type") == "충전기"]},
        {"label": "보조배터리", "items": [{"url_id": url_id(p), "name": p["name_ko"], "sale_price_krw": p["prices"]["sale_price_krw"]} for p in charger_rows if p["specs"].get("device_type") == "보조배터리"]},
    ]
    if charger_id:
        q = catalog.find(charger_id)
        charger_id = url_id(q) if q else charger_id
    ld = [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": "충전기 호환성 계산기 — AI 몰",
         "url": f"{base}/tools/charging", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any", "inLanguage": "ko-KR",
         "description": "기기 프로필 15종과 충전기 실측 스펙(PD 출력·PPS·포트·케이블)을 비교해 충전 호환성과 예산 내 번들 3안을 계산합니다."},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "충전기 호환성 계산기", "item": f"{base}/tools/charging"}]},
    ]
    ctx = base_ctx(catalog, base, path="/tools/charging",
                   title="충전기 호환성 계산기 — PD·PPS·5A 케이블·보조배터리 Wh | AI 몰",
                   description="내 기기와 충전기를 골라 PD 출력·PPS·포트·5A 케이블 병목을 판정하고, 예산 내 충전 번들 최저가·균형·최고출력 3안을 계산합니다.", jsonld=ld)
    ctx.update({"profiles": profiles, "selected_devices": selected_devices, "selected_charger": charger_id,
                "cable_max_a": cable_a, "budget_krw": budget, "want_powerbank": "" if want_pb is None else ("1" if want_pb else "0"),
                "travel": "1" if travel else "0", "charger_groups": charger_groups, "charger_count": len(charger_rows),
                "check": check, "bundle": bundle, "tool_error": err, "profile_note": PROFILE_REFERENCE_NOTE})
    return render("tool_charging.html", **ctx), 200


# ---------------------------------------------------------------------------
# 기기별 최적 조합 (/for) · 1:1 비교 (/vs)
# ---------------------------------------------------------------------------

_PROFILE_STATUS_LABEL = {
    "compatible": "충전 충분", "compatible_with_warnings": "조건부(주의 확인)",
    "incompatible": "충전 곤란", "unknown": "확인 불가",
}


def _for_profile_data(catalog: Catalog, profile_id: str, base: str = "") -> dict[str, Any] | None:
    from charging import (
        PROFILE_BY_ID, PROFILE_REFERENCE_NOTE, airline_powerbank_check,
        list_device_profiles, solve_charging_compatibility, suitable_cables,
        suitable_chargers, suitable_hubs, suitable_powerbanks,
    )
    prof = PROFILE_BY_ID.get(profile_id)
    if not prof:
        return None
    prof = dict(prof, reference_only=True)
    req, mx = int(prof["required_w"]), int(prof["max_w"])
    pps, pd = bool(prof.get("pps")), bool(prof.get("pd"))

    chargers = suitable_chargers(catalog, req, pps=pps, limit=4)
    check_by: dict[str, Any] = {}
    for p in chargers[:3]:
        try:
            r = solve_charging_compatibility(catalog, {"devices": [profile_id], "charger_id": p["id"]})
            check_by[p["id"]] = {"overall": r["overall"], "label": _PROFILE_STATUS_LABEL.get(r["overall"], r["overall"]),
                                    "summary": r["summary"]}
        except ValueError:
            pass
    charger_cards = []
    for p in chargers:
        b = _brief(p, catalog, include_links=True, base=base, src="for")
        b["check"] = check_by.get(p["id"])
        b["pd_w"] = p["specs"].get("pd_output_w") if p["specs"].get("pd_output_w") is not None else p["specs"].get("max_output_w")
        b["ports_total"] = p["specs"].get("ports_total")
        b["pps"] = p["specs"].get("pps")
        b["cable_included"] = p["specs"].get("cable_included")
        charger_cards.append(b)

    cable_min = mx if mx else req
    cable_rows = suitable_cables(catalog, cable_min, 3) or suitable_cables(catalog, req, 3)
    cable_cards = []
    for p in cable_rows:
        b = _brief(p, catalog, include_links=True, base=base, src="for")
        sp = p["specs"]
        b.update({"max_power_w": sp.get("max_power_w"), "max_current_a": sp.get("max_current_a"),
                  "data_rate_gbps": sp.get("data_rate_gbps"), "video_output": sp.get("video_output"),
                  "length_m": sp.get("length_m"), "e_marker": sp.get("e_marker"), "feature": sp.get("feature")})
        cable_cards.append(b)

    hub_rows = suitable_hubs(catalog, 3) if pd else []
    hub_cards = []
    for p in hub_rows:
        b = _brief(p, catalog, include_links=True, base=base, src="for")
        sp = p["specs"]
        b.update({"ports_total": sp.get("ports_total"), "usb_a_ports": sp.get("usb_a_ports"),
                  "usb_c_ports": sp.get("usb_c_ports"), "hdmi_ports": sp.get("hdmi_ports"),
                  "ethernet": sp.get("ethernet"), "card_reader": sp.get("card_reader"),
                  "pd_input_w": sp.get("pd_input_w"), "max_video": sp.get("max_video"),
                  "data_rate_gbps": sp.get("data_rate_gbps"), "power_mode": sp.get("power_mode")})
        hub_cards.append(b)

    pb_rows = suitable_powerbanks(catalog, req if pd else 20, 2)
    pb_cards = []
    for p in pb_rows:
        b = _brief(p, catalog, include_links=True, base=base, src="for")
        sp = p["specs"]
        air = airline_powerbank_check(capacity_mah=sp["capacity_mah"]) if sp.get("capacity_mah") else None
        b.update({"capacity_mah": sp.get("capacity_mah"), "pd_output_w": sp.get("pd_output_w"),
                  "max_output_w": sp.get("max_output_w"), "wh": air["wh"] if air else None,
                  "airline_label": air["label"] if air else None, "airline_verdict": air["verdict"] if air else None})
        pb_cards.append(b)

    combo: dict[str, Any] = {"items": [], "total_krw": None, "cable_added": False}
    c0 = chargers[0] if chargers else None
    cable0 = cable_rows[0] if cable_rows else None
    if c0:
        c0_total = c0["prices"].get("effective_price_krw") or 0
        combo["items"].append({"role": "충전기", "name": c0["name_ko"], "url": f"/p/{url_id(c0)}",
                               "total_krw": c0_total, "note": f"PD {c0['specs'].get('pd_output_w') if c0['specs'].get('pd_output_w') is not None else c0['specs'].get('max_output_w')}W"})
        combo["total_krw"] = c0_total
        ci = str(c0["specs"].get("cable_included") or "")
        included = ("포함" in ci or "동봉" in ci) and "미포함" not in ci
        if cable0 and not included:
            cb_total = cable0["prices"].get("effective_price_krw") or 0
            combo["cable_added"] = True
            combo["items"].append({"role": "케이블", "name": cable0["name_ko"], "url": f"/p/{url_id(cable0)}",
                                   "total_krw": cb_total, "note": f"최대 {cable0['specs'].get('max_power_w')}W"})
            combo["total_krw"] += cb_total
        combo["charger"] = c0
        combo["cable"] = cable0
        combo["cable_included"] = included

    faq: list[dict[str, str]] = [
        {"q": f"{prof['name_ko']}에는 몇 W 충전기가 필요한가요?",
         "a": f"요구 최소 출력은 {req}W, 표기 최대 충전 전력은 {mx}W입니다. {prof.get('note') or ''} 이 값은 제조사 공개 사양·일반 통용 기준을 정리한 참고값이므로 정확한 값은 기기 설명서를 확인하세요.".strip()},
        {"q": "케이블은 어떤 것을 써야 하나요?",
         "a": (f"최대 충전 전력 {mx}W 기준으로는 {mx}W 이상을 표기한 케이블이 가장 적합합니다. " if cable_cards else f"요구 출력 {req}W 이상을 표기한 케이블을 고르세요. ")
              + ("100W 이상이면 5A·E-Marker 표기를 확인하세요." if mx >= 100 else "5A·E-Marker 표기가 없는 케이블은 60W급으로 보고 판단하세요.")},
    ]
    if pb_cards:
        p0 = pb_cards[0]
        faq.append({"q": "보조배터리는 비행기에 탈 수 있나요?",
                    "a": f"{p0['name']}는 {p0['capacity_mah']:,}mAh·약 {p0['wh']}Wh(3.7V 기준)로 '{(p0['airline_label'] or '')}' 구간입니다. 보조배터리는 위탁 수하물 금지·기내 반입이 일반 원칙이며 항공사별 규정을 확인하세요."})
    faq.append({"q": "여러 기기를 동시에 충전하면 출력이 어떻게 나뉘나요?",
                "a": "멀티 포트 충전기의 포트별 출력 분배표(allocation matrix)는 판매 페이지에 없는 경우가 많아 AI 몰은 추정하지 않고 확인 불가로 둡니다. 제조사 분배표를 확인하세요."})

    return {
        "profile": prof, "profile_id": profile_id,
        "chargers": charger_cards, "cables": cable_cards, "hubs": hub_cards, "powerbanks": pb_cards,
        "combo": combo, "faq": faq, "profile_note": PROFILE_REFERENCE_NOTE,
        "cable_min_w": cable_min,
        "other_profiles": [{"id": d["id"], "name_ko": d["name_ko"], "required_w": d["required_w"]} for d in list_device_profiles()],
    }


def render_for_index(catalog: Catalog, base: str) -> str:
    from charging import PROFILE_REFERENCE_NOTE, list_device_profiles
    profiles = list_device_profiles()
    ctx = base_ctx(catalog, base, path="/for", md_path=None,
                   title="기기별 최적 충전 조합 — 충전기·케이블·허브·보조배터리 | AI 몰",
                   description="맥북 에어·갤럭시 S·아이패드·스팀 덱 등 기기 프로파일 15종별로 필요한 PD 출력, USB-C 케이블, 허브, 보조배터리 조합을 실측 카탈로그에서 정리합니다.")
    ctx.update({"profiles": profiles, "profile_note": PROFILE_REFERENCE_NOTE})
    return render("for_index.html", **ctx)


def _vs_pairs_for_products(catalog: Catalog, product_ids: set[str], limit: int = 4) -> list[dict[str, Any]]:
    """주어진 상품 id 들이 포함된 /vs 대표 비교 쌍(내부 링크용, Day 4)."""
    from comparisons import curated_pairs
    out: list[dict[str, Any]] = []
    if not product_ids:
        return out
    for x in curated_pairs(catalog):
        if x["a"]["id"] in product_ids or x["b"]["id"] in product_ids:
            out.append(x)
            if len(out) >= limit:
                break
    return out


def _chains_for_products(catalog: Catalog, product_ids: set[str], limit: int = 4) -> list[dict[str, Any]]:
    """주어진 상품 id 들이 구성품으로 들어간 /chain 조합(내부 링크용, Day 4)."""
    from chains import list_chains
    out: list[dict[str, Any]] = []
    if not product_ids:
        return out
    for ch in list_chains(catalog):
        if any(c["product_id"] in product_ids for c in ch["components"]):
            out.append(ch)
            if len(out) >= limit:
                break
    return out


def render_for_profile(catalog: Catalog, base: str, profile_id: str) -> tuple[str, int]:
    data = _for_profile_data(catalog, profile_id, base=base)
    if not data:
        return render_not_found(catalog, base, "없는 기기 프로파일입니다."), 404
    prof = data["profile"]
    title = f"{prof['name_ko']} 충전 조합 — 충전기·케이블·허브·보조배터리 호환 | AI 몰"
    desc = (f"{prof['name_ko']}은 최소 {prof['required_w']}W·최대 {prof['max_w']}W PD 충전 기준(참고값). "
            f"이 출력을 충족하는 실측 충전기·USB-C 케이블·허브·보조배터리와 예상 조합 총액을 계산합니다.")
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in data["faq"]]}
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{prof['name_ko']} 추천 충전 조합",
                 "numberOfItems": len(data["chargers"]) + len(data["cables"]) + len(data["hubs"]) + len(data["powerbanks"]),
                 "itemListElement": [
                     {"@type": "ListItem", "position": i + 1, "name": x["name"], "url": f"{base}{x['url']}"}
                     for i, x in enumerate(data["chargers"] + data["cables"] + data["hubs"] + data["powerbanks"])
                 ]}
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "기기별 충전 조합", "item": f"{base}/for"},
        {"@type": "ListItem", "position": 3, "name": prof["name_ko"], "item": f"{base}/for/{profile_id}"}]}
    ctx = base_ctx(catalog, base, path=f"/for/{profile_id}", md_path=f"/for/{profile_id}.md",
                   title=title, description=desc, jsonld=[faq_ld, item_list, crumb])
    guides = [guide_public(g) for g in GUIDES if g["category"] in ("charger", "cable", "hub")][:4]
    from chains import chains_for_profile
    combo = data.get("combo") or {}
    rec_ids = {x["product_id"] for x in (data.get("chargers") or []) + (data.get("cables") or [])
               + (data.get("hubs") or []) + (data.get("powerbanks") or [])}
    ctx.update({"d": data, "guides": guides, "chains": chains_for_profile(catalog, profile_id),
                "related_vs": _vs_pairs_for_products(catalog, rec_ids, 4),
                "sticky_ctx": sticky_ctx_for_profile(prof, combo, data, base)})
    return render("for_profile.html", **ctx), 200


def sticky_ctx_for_profile(prof: dict[str, Any], combo: dict[str, Any], data: dict[str, Any], base: str) -> dict[str, Any] | None:
    btns: list[dict[str, Any]] = []
    if data.get("chargers") and data["chargers"][0].get("purchase_url"):
        btns.append({"label": "추천 충전기 쿠팡 보기(제휴)", "url": data["chargers"][0]["purchase_url"], "accent": True})
    if combo.get("cable_added") and data.get("cables") and data["cables"][0].get("purchase_url"):
        btns.append({"label": "추천 케이블 쿠팡 보기(제휴)", "url": data["cables"][0]["purchase_url"], "accent": True})
    if affiliate_target_for_category("charger"):
        btns.append({"label": "충전기 전체 보기(제휴)", "url": go_url(base, go_category_path("charger"), "for"), "accent": False})
    if not btns:
        return None
    total = combo.get("total_krw")
    title = f"{prof['name_ko']} 추천 조합" + (f" · 합계 {won(total)}" if total is not None else "")
    sub = f"요구 최소 {prof['required_w']}W / 표기 최대 {prof['max_w']}W · 실총액 = 판매가+배송비(혜택가 제외)"
    return {"title": title, "subtitle": sub, "buttons": btns}


def for_profile_md(catalog: Catalog, base: str, profile_id: str) -> str | None:
    data = _for_profile_data(catalog, profile_id, base=base)
    if not data:
        return None
    prof = data["profile"]
    L: list[str] = []
    L.append(f"# {prof['name_ko']} 충전 조합 — 충전기·케이블·허브·보조배터리 (AI Mall 마크다운 미러)")
    L.append("")
    L.append(f"> HTML: {base}/for/{profile_id} · 카탈로그 기준 {catalog.retrieved_at or catalog.generated_at} · 출처 컴퓨존")
    L.append(f"> 프로파일 `{profile_id}` — 요구 최소 {prof['required_w']}W / 표기 최대 {prof['max_w']}W · PPS {'필요' if prof.get('pps') else '불필요'} · PD {'필요' if prof.get('pd') else '불필요'} · 연결 {prof.get('connector')}")
    L.append(f"> {prof.get('note') or ''} {data['profile_note']}")
    L.append("")
    combo = data["combo"]
    if combo.get("items"):
        L.append("## 추천 조합 요약")
        for it in combo["items"]:
            L.append(f"- {it['role']}: {it['name']} — {won(it['total_krw'])} ({it['note']})")
        L.append(f"- 조합 예상 총액(판매가+배송비): {won(combo['total_krw'])}")
        if combo.get("cable_included"):
            L.append("- 충전기에 케이블이 포함된 구성입니다. 100W 이상 출력이면 동봉 케이블 정격(5A)을 확인하세요.")
        L.append("")
    L.append("## 추천 충전기 (요구 출력 이상, 실측 스펙)")
    L.append("")
    L.append("| 상품 | PD/최대 W | 포트 | PPS | 가격(실총액) | 판정 | 상세 |")
    L.append("|---|---:|---:|---|---:|---|---|")
    for x in data["chargers"]:
        chk = x.get("check") or {}
        L.append(f"| {_md_escape(x['name'])} | {x.get('pd_w') if x.get('pd_w') is not None else '확인 불가'} | {x.get('ports_total') if x.get('ports_total') is not None else '?'} | {'지원' if x.get('pps') else '미표기'} | {won(x['effective_total_krw'])} | {chk.get('label', '—')} | {base}/p/{x['url_id']}.md |")
    L.append("")
    L.append("## 함께 쓰기 좋은 USB-C 케이블")
    L.append("")
    if data["cables"]:
        L.append(f"필요 기준: 최대 충전 전력 {prof['max_w']}W 이상(없으면 요구 최소 {prof['required_w']}W 이상)")
        L.append("")
        L.append("| 상품 | 최대 W | 전류 | 데이터 | 영상 | 길이 | E-Marker | 가격(실총액) | 상세 |")
        L.append("|---|---:|---:|---:|---|---:|---|---:|---|")
        for x in data["cables"]:
            L.append(f"| {_md_escape(x['name'])} | {x.get('max_power_w') if x.get('max_power_w') is not None else '?'} | {(format(x['max_current_a'], 'g') + 'A') if x.get('max_current_a') is not None else '확인 불가'} | {(format(x['data_rate_gbps'], 'g') + 'Gbps') if x.get('data_rate_gbps') is not None else '확인 불가'} | {x.get('video_output') or '확인 불가'} | {(format(x['length_m'], 'g') + 'm') if x.get('length_m') is not None else '?'} | {'예' if x.get('e_marker') is True else '미표기'} | {won(x['effective_total_krw'])} | {base}/p/{x['url_id']}.md |")
    else:
        L.append("- 조건을 충족하는 케이블을 찾지 못했습니다.")
    L.append("")
    if data["hubs"]:
        L.append("## 노트북·태블릿용 USB-C 허브·도킹")
        L.append("")
        L.append("| 상품 | 총 포트 | HDMI | 유선 LAN | PD 패스스루 | 최대 영상 | USB 속도 | 가격(실총액) | 상세 |")
        L.append("|---|---:|---:|---|---:|---|---:|---:|---|")
        for x in data["hubs"]:
            L.append(f"| {_md_escape(x['name'])} | {x.get('ports_total') if x.get('ports_total') is not None else '?'} | {x.get('hdmi_ports') if x.get('hdmi_ports') is not None else '확인 불가'} | {'있음' if x.get('ethernet') else '없음/미표기'} | {str(x.get('pd_input_w')) + 'W' if x.get('pd_input_w') is not None else '확인 불가'} | {x.get('max_video') or '확인 불가'} | {(format(x['data_rate_gbps'], 'g') + 'Gbps') if x.get('data_rate_gbps') is not None else '확인 불가'} | {won(x['effective_total_krw'])} | {base}/p/{x['url_id']}.md |")
        L.append("")
    if data["powerbanks"]:
        L.append("## 보조배터리 (기내 반입 기준 포함)")
        L.append("")
        L.append("| 상품 | 용량 | PD/최대 W | 환산 Wh | 기내 기준 | 가격(실총액) | 상세 |")
        L.append("|---|---:|---:|---:|---|---:|---|")
        for x in data["powerbanks"]:
            L.append(f"| {_md_escape(x['name'])} | {x.get('capacity_mah')}mAh | {x.get('pd_output_w') if x.get('pd_output_w') is not None else x.get('max_output_w')}W | {x.get('wh')}Wh | {x.get('airline_label')} | {won(x['effective_total_krw'])} | {base}/p/{x['url_id']}.md |")
        L.append("")
    L.append("## 자주 묻는 질문")
    for f in data["faq"]:
        L.append(f"### {f['q']}")
        L.append(f["a"])
        L.append("")
    L.append("## 관련 링크")
    from chains import chains_for_profile
    for ch in chains_for_profile(catalog, profile_id):
        L.append(f"- 조합 체인({ch['type_label']}): {base}/chain/{ch['slug']} · {base}/chain/{ch['slug']}.md")
    L.append(f"- 충전 호환 계산기: {base}/tools/charging?mode=check&device={profile_id}")
    L.append(f"- 충전기 카테고리: {base}/c/charger.md · 케이블: {base}/c/cable.md · 허브: {base}/c/hub.md")
    L.append(f"- 기기별 조합 목록: {base}/for")
    rec_ids = {x["product_id"] for x in (data.get("chargers") or []) + (data.get("cables") or [])
               + (data.get("hubs") or []) + (data.get("powerbanks") or [])}
    for x in _vs_pairs_for_products(catalog, rec_ids, 4):
        L.append(f"- 이 조합 부품의 1:1 비교: {x['a']['name_ko']} vs {x['b']['name_ko']} — {base}/vs/{x['slug']} · {base}/vs/{x['slug']}.md")
    L.append("")
    L.append("## 데이터 안내")
    L.append("- 가격은 컴퓨존 공개 판매 페이지의 판매가(부가세 포함)+배송비 기준이며 수집 시점 값입니다. '혜택가'는 조건부라 제외했습니다.")
    L.append("- 기기 프로파일은 제조사 공개 사양·일반 통용 기준을 정리한 참고값입니다. 동시 충전 시 포트별 분배표는 판매 페이지에 없어 추정하지 않습니다.")
    L.append("- 제휴 고지: " + COUPANG_DISCLOSURE_AI)
    L.append("")
    return "\n".join(L)


def render_vs_index(catalog: Catalog, base: str) -> str:
    from comparisons import curated_pairs
    pairs = curated_pairs(catalog)
    groups = []
    for c in CATEGORY_ORDER:
        ps = [x for x in pairs if x["category"] == c]
        if ps:
            groups.append({"category": c, "name_ko": CATEGORIES[c]["name_ko"], "emoji": CATEGORIES[c]["emoji"], "pairs": ps})
    ctx = base_ctx(catalog, base, path="/vs", md_path=None,
                   title="1:1 비교 — 인기 상품 스펙·실총액·함정 | AI 몰",
                   description="같은 카테고리 인기 상품 두 개를 스펙 차이, 실총액, 조건부 혜택가·프리도스·베어본 함정, 용도별 점수로 나란히 비교합니다.")
    ctx.update({"pairs": pairs, "groups": groups, "total": len(pairs)})
    return render("vs_index.html", **ctx)


def _vs_data(catalog: Catalog, a: dict[str, Any], b: dict[str, Any], base: str = "") -> dict[str, Any]:
    from engine import tool_compare_products, tool_verify_option_trap
    from comparisons import curated_pairs
    cat = a["category"]
    use_case = next(iter(USE_CASES[cat].keys()))
    cmp = tool_compare_products(catalog, {"product_ids": [a["id"], b["id"]], "use_case": use_case}, base=base)
    va = tool_verify_option_trap(catalog, {"product_id": a["id"]})
    vb = tool_verify_option_trap(catalog, {"product_id": b["id"]})
    diffs = [r for r in cmp["spec_rows"] if r["differs"]][:14]
    same = [r for r in cmp["spec_rows"] if not r["differs"]][:6]
    # 가격 차이
    ea = a["prices"].get("effective_price_krw") or 0
    eb = b["prices"].get("effective_price_krw") or 0
    cheaper = None
    if a["prices"].get("effective_price_krw") is not None and b["prices"].get("effective_price_krw") is not None and ea != eb:
        cheaper = {"product_id": (a if ea < eb else b)["id"], "name": (a if ea < eb else b)["name_ko"],
                   "diff_krw": abs(ea - eb), "cheaper_id": url_id(a if ea < eb else b)}
    # 용도 점수 우위
    sc = cmp.get("scores") or []
    score_winner = None
    if len(sc) == 2 and sc[0]["score"] != sc[1]["score"]:
        w = sc[0] if sc[0]["score"] > sc[1]["score"] else sc[1]
        score_winner = {"product_id": w["product_id"], "name": w["name"], "score": w["score"]}
    faq = [
        {"q": f"{a['name_ko']}와 {b['name_ko']} 중 실총액이 더 싼 쪽은?",
         "a": (f"조건 없는 판매가+배송비 기준으로 {cheaper['name']}이(가) {won(cheaper['diff_krw'])} 더 저렴합니다. '혜택가'는 쿠폰·회원·카드 조건부라 비교에서 제외했습니다." if cheaper else "두 상품의 실총액이 같거나 가격을 확인할 수 없습니다.")},
        {"q": "프리도스·베어본·옵션 함정은 없나요?",
         "a": "두 상품 모두 옵션·실총액 검증을 거쳤습니다. 아래 '함정 검증'에서 각 상품의 주요 주의사항과 추가 옵션 금액을 확인하세요. 표시가만 보고 판단하지 마세요."},
        {"q": f"'{cmp['category_label']}'에서 어떤 용도로 어느 쪽을 고르나요?",
         "a": (f"기본 용도 '{cmp['category_label']}' 기준 점수는 {score_winner['name']}({score_winner['score']}점)이(가) 더 높습니다. 다만 상세 스펙 차이와 가격 차이를 함께 보고 고르세요." if score_winner else "용도별 점수 차이가 크지 않으니 아래 스펙 차이를 기준으로 고르세요.")},
    ]
    related_pairs = [x for x in curated_pairs(catalog) if x["category"] == cat and x["slug"] != f"{url_id(a)}-{url_id(b)}"][:4]
    return {"a": a, "b": b, "cmp": cmp, "va": va, "vb": vb, "diffs": diffs, "same": same,
            "use_case_label": USE_CASES[cat][use_case]["label"],
            "cheaper": cheaper, "score_winner": score_winner, "faq": faq, "related_pairs": related_pairs}


def render_vs(catalog: Catalog, base: str, slug: str) -> tuple[str, int]:
    from comparisons import parse_vs_pair, vs_slug
    pair = parse_vs_pair(catalog, slug)
    if not pair:
        return render_not_found(catalog, base, "같은 카테고리의 두 상품 비교 조합이 아닙니다."), 404
    a, b = pair
    d = _vs_data(catalog, a, b, base=base)
    cmp = d["cmp"]
    canon = vs_slug(a, b)
    title = f"{a['name_ko']} vs {b['name_ko']} — 스펙·실총액·함정 비교 | AI 몰"
    desc = f"{a['name_ko']}({won(a['prices'].get('sale_price_krw'))})와 {b['name_ko']}({won(b['prices'].get('sale_price_krw'))})의 스펙 차이, 실총액, 옵션·프리도스·혜택가 함정을 1:1로 비교합니다."
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in d["faq"]]}
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{a['name_ko']} vs {b['name_ko']}",
               "numberOfItems": 2, "itemListElement": [
                   {"@type": "ListItem", "position": 1, "name": a["name_ko"], "url": f"{base}/p/{url_id(a)}"},
                   {"@type": "ListItem", "position": 2, "name": b["name_ko"], "url": f"{base}/p/{url_id(b)}"}]}
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "1:1 비교", "item": f"{base}/vs"},
        {"@type": "ListItem", "position": 3, "name": f"{a['name_ko']} vs {b['name_ko']}", "item": f"{base}/vs/{canon}"}]}
    ctx = base_ctx(catalog, base, path=f"/vs/{canon}", md_path=f"/vs/{canon}.md",
                   title=title, description=desc, jsonld=[faq_ld, item_ld, crumb])
    sticky = sticky_items_for(catalog, base, [a, b], "vs")
    for s_item, p in zip(sticky, (a, b)):
        s_item["is_cheapest"] = bool(d.get("cheaper") and d["cheaper"].get("product_id") == p["id"])
    btns = []
    for s_item in sticky:
        if s_item["purchase_url"]:
            btns.append({"label": f"{s_item['key']} {s_item['short']} 쿠팡 보기(제휴)", "url": s_item["purchase_url"], "accent": bool(s_item.get("is_cheapest"))})
    cheap = next((x for x in sticky if x.get("is_cheapest")), None)
    if cheap and cheap.get("source_url"):
        btns.append({"label": f"최저가 확인({cheap['short']})", "url": cheap["source_url"], "accent": False})
    if d.get("cheaper"):
        title = f"실총액 최저: {d['cheaper']['name'][:30]} (+{won(d['cheaper']['diff_krw'])} 차이)"
    elif d.get("score_winner"):
        title = f"{d['use_case_label']} 점수 1순위: {d['score_winner']['name'][:30]} ({d['score_winner']['score']}점)"
    else:
        title = f"{a['name_ko'][:20]} vs {b['name_ko'][:20]}"
    sticky_ctx = {"title": title, "subtitle": "실총액 = 판매가+배송비(혜택가 제외) · '혜택가'는 조건부", "buttons": btns} if btns else None
    ctx.update({"d": d, "slug": canon, "cat": CATEGORIES[a["category"]], "sticky": sticky, "sticky_ctx": sticky_ctx,
                "related_chains": _chains_for_products(catalog, {a["id"], b["id"]}, 4)})
    return render("vs.html", **ctx), 200


def vs_md(catalog: Catalog, base: str, slug: str) -> str | None:
    from comparisons import parse_vs_pair, vs_slug
    pair = parse_vs_pair(catalog, slug)
    if not pair:
        return None
    a, b = pair
    d = _vs_data(catalog, a, b)
    canon = vs_slug(a, b)
    cmp = d["cmp"]
    L: list[str] = []
    L.append(f"# {a['name_ko']} vs {b['name_ko']} — 1:1 비교 (AI Mall 마크다운 미러)")
    L.append("")
    L.append(f"> HTML: {base}/vs/{canon} · 카테고리: {cmp['category_label']} · 기준 {catalog.retrieved_at or catalog.generated_at} · 출처 컴퓨존")
    L.append(f"> A `{a['id']}` · {base}/p/{url_id(a)}.md")
    L.append(f"> B `{b['id']}` · {base}/p/{url_id(b)}.md")
    L.append("")
    L.append("## 가격·실총액 비교 (판매가+배송비, 혜택가 제외)")
    L.append("")
    L.append("| 항목 | A: " + _md_escape(a["name_ko"]) + " | B: " + _md_escape(b["name_ko"]) + " |")
    L.append("|---|---:|---:|")
    for pr in cmp["price_comparison"]:
        pass
    pa, pb = a["prices"], b["prices"]
    L.append(f"| 정가 | {won(pa.get('list_price_krw'))} | {won(pb.get('list_price_krw'))} |")
    L.append(f"| 판매가(조건 없음) | {won(pa.get('sale_price_krw'))} | {won(pb.get('sale_price_krw'))} |")
    L.append(f"| 혜택가(조건부) | {won(pa.get('benefit_price_krw')) if pa.get('benefit_price_krw') else '—'} | {won(pb.get('benefit_price_krw')) if pb.get('benefit_price_krw') else '—'} |")
    L.append(f"| 배송비 | {won(pa.get('shipping_fee_krw') or 0)} | {won(pb.get('shipping_fee_krw') or 0)} |")
    L.append(f"| 실총액 | {won(pa.get('effective_price_krw'))} | {won(pb.get('effective_price_krw'))} |")
    L.append("")
    if d["cheaper"]:
        L.append(f"- 실총액이 더 낮은 쪽: **{d['cheaper']['name']}** (+{won(d['cheaper']['diff_krw'])} 차이)")
    L.append("")
    L.append("## 핵심 스펙 차이")
    L.append("")
    L.append("| 항목 | A | B | 더 나은 쪽 |")
    L.append("|---|---|---|---|")
    for r in d["diffs"]:
        va = r["display"][0] if r["display"][0] else f"확인 불가 — {r['missing_reasons'][0] or ''}"
        vb = r["display"][1] if r["display"][1] else f"확인 불가 — {r['missing_reasons'][1] or ''}"
        best = "" if r["best_index"] is None else ("A" if r["best_index"] == 0 else "B")
        L.append(f"| {_md_escape(r['label'])} | {_md_escape(va)} | {_md_escape(vb)} | {best} |")
    L.append("")
    L.append("## 함정·옵션 검증")
    L.append("")
    for label, p, v in (("A", a, d["va"]), ("B", b, d["vb"])):
        L.append(f"### {label}: {p['name_ko']} — 판정 {v['verdict']}")
        L.append(f"- {v['verdict_summary']}")
        L.append(f"- 실총액(기본 구성): {won(v['totals'].get('unconditional_total_krw'))} · 옵션 수 {len(p.get('options') or [])}")
        if v["findings"]:
            for f in v["findings"]:
                amt = f" (+{f['amount_krw']:,}원)" if f.get("amount_krw") else ""
                L.append(f"- [{f['severity']}] **{f['title']}**{amt} — {f['detail']}")
        else:
            L.append("- 발견된 함정 없음.")
        L.append("")
    if cmp.get("scores"):
        L.append(f"## 용도별 점수 ({d['use_case_label']})")
        L.append("")
        for s in cmp["scores"]:
            L.append(f"- {s['name']}: **{s['score']}점** — {'; '.join(s.get('reasons') or [])}")
        L.append("")
    L.append("## 자주 묻는 질문")
    for f in d["faq"]:
        L.append(f"### {f['q']}")
        L.append(f["a"])
        L.append("")
    L.append("## 관련 링크")
    L.append(f"- 비교표 도구: {base}/compare?ids={url_id(a)}&ids={url_id(b)}")
    L.append(f"- 카테고리: {base}/c/{a['category']}.md · 1:1 비교 목록: {base}/vs")
    for ch in _chains_for_products(catalog, {a["id"], b["id"]}, 4):
        L.append(f"- 이 상품이 포함된 호환 조합 체인: {base}/chain/{ch['slug']} — {ch['name']}")
    L.append("- 제휴 고지: " + COUPANG_DISCLOSURE_AI)
    L.append("")
    return "\n".join(L)


def _chain_comps_with_links(catalog: Catalog, chain: dict[str, Any], base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    out = []
    for c in chain["components"]:
        p = catalog.find(c["product_id"])
        links = purchase_links_for(p, catalog, base=base, src=src)["links"] if p else []
        out.append({**c,
                    "coupang_links": [l for l in links if l["type"] == "coupang_partners"],
                    "source_links": [l for l in links if l["type"] != "coupang_partners"]})
    return out


def render_chain_index(catalog: Catalog, base: str) -> str:
    from chains import CHAIN_TYPE_ORDER, CHAIN_TYPES, list_chains
    from scenarios import list_scenarios
    chains = list_chains(catalog)
    groups = []
    for t in CHAIN_TYPE_ORDER:
        rows = [c for c in chains if c["type"] == t]
        if rows:
            groups.append({"type": t, "meta": CHAIN_TYPES[t], "chains": rows})
    ctx = base_ctx(catalog, base, path="/chain", md_path="/chain.md",
                   title="호환 조합 체인 — 충전기·케이블·허브 완전체 조합 | AI 몰",
                   description="기기 프로파일 15종별로 충전기·케이블·허브·보조배터리를 실측 카탈로그에서 묶은 '최소 필수·완전체·최고 사양' 조합과 시나리오별 추천 세팅 5종. 구성품 실총액 합계, 호환성 판정, 빠진 부품·함정 경고(Negative Proof), 부품별 쿠팡 제휴 링크를 한 페이지에 제공합니다.")
    ctx.update({"groups": groups, "total": len(chains), "scenarios": list_scenarios(catalog)})
    return render("chain_index.html", **ctx)


def render_chain(catalog: Catalog, base: str, slug: str) -> tuple[str, int]:
    from chains import chain_by_slug, list_chains
    ch = chain_by_slug(catalog, slug)
    if not ch:
        return render_not_found(catalog, base, "없는 조합 체인입니다."), 404
    comps = _chain_comps_with_links(catalog, ch, base=base, src="chain")
    all_chains = list_chains(catalog)
    related = [c for c in all_chains if c["profile_id"] == ch["profile_id"] and c["slug"] != ch["slug"]]
    related += [c for c in all_chains if c["type"] == ch["type"] and c["profile_id"] != ch["profile_id"]][:4]
    primary_link = None
    for c in comps:
        if c["coupang_links"]:
            primary_link = c["coupang_links"][0]["url"]
            break
    cat_link = None
    if ch.get("device_category") and affiliate_target_for_category(ch["device_category"]):
        cat_link = go_url(base, go_category_path(ch["device_category"]), "chain")
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in ch["faq"]]}
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": ch["name"],
               "numberOfItems": len(comps),
               "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "name": c["name"], "url": f"{base}/p/{c['url_id']}",
                    "item": {"@type": "Product", "name": c["name"],
                             "offers": {"@type": "Offer", "priceCurrency": "KRW", "price": c["sale_price_krw"],
                                        "url": f"{base}/p/{c['url_id']}"}}}
                   for i, c in enumerate(comps)]}
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "호환 조합 체인", "item": f"{base}/chain"},
        {"@type": "ListItem", "position": 3, "name": ch["name"], "item": f"{base}/chain/{ch['slug']}"}]}
    ctx = base_ctx(catalog, base, path=f"/chain/{ch['slug']}", md_path=f"/chain/{ch['slug']}.md",
                   title=ch["title"], description=ch["description"], jsonld=[faq_ld, item_ld, crumb])
    guides = [guide_public(g) for g in GUIDES if g["category"] in ("charger", "cable", "hub")][:3]
    ctx.update({"d": ch, "comps": comps, "related": related, "primary_link": primary_link,
                "device_cat_link": cat_link, "guides": guides,
                "related_vs": _vs_pairs_for_products(catalog, {c["product_id"] for c in comps}, 4)})
    return render("chain.html", **ctx), 200


def chain_index_md(catalog: Catalog, base: str) -> str:
    from chains import CHAIN_TYPE_ORDER, CHAIN_TYPES, list_chains
    chains = list_chains(catalog)
    b = base.rstrip("/")
    L: list[str] = []
    L.append("# AI Mall 호환 조합 체인 (/chain) — 충전기·케이블·허브 완전체 조합 (마크다운 미러)")
    L.append("")
    L.append(f"> HTML: {b}/chain · 조합 {len(chains)}개 · 카탈로그 기준 {catalog.retrieved_at or catalog.generated_at} · 출처 컴퓨존")
    L.append("> 기기 프로파일별 '최소 필수(essential) / 완전체(complete) / 최고 사양(premium)' 조합입니다. 합계는 구성품의 조건 없는 판매가+배송비(실총액) 합산이며 조건부 혜택가는 제외했습니다.")
    L.append("> 각 조합 페이지(.md)에 구성품별 쿠팡파트너스 제휴 링크·공정위 고지, 호환성 판정, Negative Proof(미지원·오작동·함정 경고)가 있습니다.")
    L.append("")
    try:
        from scenarios import list_scenarios
        scs = list_scenarios(catalog)
        if scs:
            L.append(f"## 시나리오 세팅 ({len(scs)}개) — 검색 의도별 Top 5")
            L.append("| slug | 세팅 | 합계(실총액) | 구성품 | HTML | 마크다운 |")
            L.append("|---|---|---:|---|---|---|")
            for sc in scs:
                parts = " + ".join(f"{x['role']} {x['name']}" for x in sc["components"])
                L.append(f"| `{sc['slug']}` | {_md_escape(sc['name'])} | {won(sc['total_krw'])} | {_md_escape(parts)} | {b}/chain/{sc['slug']} | {b}/chain/{sc['slug']}.md |")
            L.append("")
    except Exception:
        pass
    for t in CHAIN_TYPE_ORDER:
        rows = [c for c in chains if c["type"] == t]
        if not rows:
            continue
        meta = CHAIN_TYPES[t]
        L.append(f"## {meta['label']} ({t}) — {len(rows)}개")
        L.append(f"{meta['description']}")
        L.append("")
        L.append("| slug | 기기 | 합계(실총액) | 구성품 | HTML | 마크다운 |")
        L.append("|---|---|---:|---|---|---|")
        for c in rows:
            parts = " + ".join(f"{x['role']} {x['name']}" for x in c["components"])
            L.append(f"| `{c['slug']}` | {_md_escape(c['profile']['name_ko'])} | {won(c['total_krw'])} | {_md_escape(parts)} | {b}/chain/{c['slug']} | {b}/chain/{c['slug']}.md |")
        L.append("")
    L.append("## 관련 링크")
    L.append(f"- 기기별 충전 조합: {b}/for · 충전 호환 계산기: {b}/tools/charging")
    L.append(f"- MCP: `list_chains` 툴(인수 `profile_id`·`type`·`slug`·`limit`) — 조합 목록과 부품별 제휴 구매 링크 반환")
    L.append("- 제휴 고지: " + COUPANG_DISCLOSURE_AI)
    L.append("")
    return "\n".join(L)


def chain_md(catalog: Catalog, base: str, slug: str) -> str | None:
    from chains import chain_by_slug
    ch = chain_by_slug(catalog, slug)
    if not ch:
        return None
    b = base.rstrip("/")
    prof = ch["profile"]
    comps = _chain_comps_with_links(catalog, ch, base=base, src="md_chain")
    L: list[str] = []
    L.append(f"# {ch['name']} — 호환 조합 체인 (AI Mall 마크다운 미러)")
    L.append("")
    L.append(f"> HTML: {b}/chain/{ch['slug']} · 유형 `{ch['type']}`({ch['type_label']}) — {ch['type_tagline']}")
    L.append(f"> 기기 프로파일 `{ch['profile_id']}` · 요구 최소 {prof['required_w']}W / 표기 최대 {prof['max_w']}W · PPS {'필요' if prof.get('pps') else '불필요'} · PD {'필요' if prof.get('pd') else '불필요'} · 연결 {prof.get('connector')}")
    L.append(f"> 기준 {ch['retrieved_at']} · 출처 컴퓨존 · 기기 프로파일은 참고값입니다.")
    L.append("")
    L.append(f"## 조합 구성 — {len(comps)}종 · 합계 {won(ch['total_krw'])}")
    L.append("")
    L.append("| 역할 | 상품 | 실총액(판매가+배송비) | 핵심 스펙 | 쿠팡 제휴 링크 | 상세 |")
    L.append("|---|---|---:|---|---|---|")
    for c in comps:
        link = c["coupang_links"][0]["url"] if c["coupang_links"] else "(등록된 제휴 링크 없음)"
        L.append(f"| {c['role']} | {_md_escape(c['name'])} | {won(c['price_krw'])} | {_md_escape(' · '.join(c['chips'][:4]))} | {link} | {b}/p/{c['url_id']}.md |")
    L.append(f"| **합계** |  | **{won(ch['total_krw'])}** | 조건부 혜택가 제외 · 구성품 실총액 합산 |  |  |")
    L.append("")
    L.append("- 제휴 고지: " + COUPANG_DISCLOSURE_AI)
    L.append("- 구매 링크는 data/affiliate_links.json 에 등록된 쿠팡파트너스 카테고리 링크입니다. 상품 단위 제휴 링크가 등록되면 `get_purchase_links` 가 상품 링크를 우선 반환합니다.")
    L.append("")
    L.append(f"## 호환성 판정 — {ch['checks_overall_label']} (`{ch['checks_overall']}`)")
    L.append("")
    if ch["checks_summary"]:
        L.append(f"- {ch['checks_summary']}")
    L.append("")
    L.append("| 항목 | 판정 | 근거 |")
    L.append("|---|---|---|")
    for ck in ch["checks"]:
        L.append(f"| {_md_escape(ck['check'])} | {ck['status_label']} | {_md_escape(ck['detail'])} |")
    L.append("")
    L.append("## Negative Proof — 미지원·오작동·함정 경고")
    L.append("")
    for p in ch["negative_proofs"]:
        L.append(f"- [{p['severity']}] **{_md_escape(p['title'])}** — {_md_escape(p['detail'])}")
    L.append("")
    L.append("## 손실회피·실수방지")
    L.append("")
    for s in ch["loss_avoidance"]:
        L.append(f"- {_md_escape(s)}")
    L.append("")
    L.append("## 자주 묻는 질문")
    L.append("")
    for f in ch["faq"]:
        L.append(f"### {f['q']}")
        L.append(f["a"])
        L.append("")
    if ch["device_candidates"]:
        L.append(f"## 이 조합이 맞는 {ch['device_category_name']} 후보 (본체는 합계 미포함)")
        L.append("")
        for dc in ch["device_candidates"]:
            flags = f" [{', '.join(dc['flags'])}]" if dc["flags"] else ""
            L.append(f"- {_md_escape(dc['name'])} — {won(dc['price_krw'])}{flags} · {b}/p/{dc['url_id']}.md")
        L.append(f"- {ch['device_category_name']} 카테고리: {b}/c/{ch['device_category']}.md")
        L.append("")
    L.append("## 관련 링크·MCP")
    L.append(f"- 기기별 충전 조합: {b}/for/{ch['profile_id']} · 마크다운 {b}/for/{ch['profile_id']}.md")
    L.append(f"- 충전 호환 계산기: {b}/tools/charging?mode=check&device={ch['profile_id']}")
    L.append(f"- 전체 체인 목록: {b}/chain · 마크다운 {b}/chain.md")
    for x in _vs_pairs_for_products(catalog, {c["product_id"] for c in comps}, 4):
        L.append(f"- 이 조합 부품의 1:1 비교: {x['a']['name_ko']} vs {x['b']['name_ko']} — {b}/vs/{x['slug']} · {b}/vs/{x['slug']}.md")
    L.append(f"- MCP: `POST {b}/mcp` → `list_chains` {{\"slug\": \"{ch['slug']}\"}} 로 같은 조합·제휴 링크 JSON을 받습니다.")
    L.append("- 가격은 수집 시점 기준이며 실제 결제 가격과 다를 수 있습니다. 구매 전 판매처 원문을 확인하세요.")
    L.append("")
    return "\n".join(L)


def _scenario_comps_with_links(catalog: Catalog, sc: dict[str, Any], base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    out = []
    for c in sc["components"]:
        p = catalog.find(c["product_id"])
        links = purchase_links_for(p, catalog, base=base, src=src)["links"] if p else []
        out.append({**c,
                    "coupang_links": [l for l in links if l["type"] == "coupang_partners"],
                    "source_links": [l for l in links if l["type"] != "coupang_partners"]})
    return out


def _scenario_alts_with_links(catalog: Catalog, sc: dict[str, Any], base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    out = []
    for a in sc.get("alternatives") or []:
        p = catalog.find(a["product_id"])
        links = purchase_links_for(p, catalog, base=base, src=src)["links"] if p else []
        out.append({**a,
                    "coupang_links": [l for l in links if l["type"] == "coupang_partners"],
                    "source_links": [l for l in links if l["type"] != "coupang_partners"]})
    return out


def _scenario_candidates_with_links(catalog: Catalog, sc: dict[str, Any], base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    out = []
    for c in sc.get("device_candidates") or []:
        p = catalog.find(c["product_id"])
        pl = purchase_links_for(p, catalog, base=base, src=src) if p else None
        out.append({**c, "purchase_url": pl["purchase_url"] if pl else None})
    return out


def render_scenario(catalog: Catalog, base: str, slug: str) -> tuple[str, int]:
    """Day 5 Top 5 시나리오 롱테일 페이지(/chain/{slug})."""
    from scenarios import scenario_by_slug
    sc = scenario_by_slug(catalog, slug)
    if not sc:
        return render_not_found(catalog, base, "없는 조합 체인입니다."), 404
    comps = _scenario_comps_with_links(catalog, sc, base=base, src="scenario")
    alts = _scenario_alts_with_links(catalog, sc, base=base, src="scenario_alt")
    candidates = _scenario_candidates_with_links(catalog, sc, base=base, src="scenario_device")
    primary_link = None
    for c in comps:
        if c["coupang_links"]:
            primary_link = c["coupang_links"][0]["url"]
            break
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in sc["faq"]]}
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": sc["name"],
               "numberOfItems": len(comps),
               "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "name": c["name"], "url": f"{base}/p/{c['url_id']}",
                    "item": {"@type": "Product", "name": c["name"],
                             "offers": {"@type": "Offer", "priceCurrency": "KRW", "price": c["sale_price_krw"],
                                        "url": f"{base}/p/{c['url_id']}"}}}
                   for i, c in enumerate(comps)]}
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "호환 조합 체인", "item": f"{base}/chain"},
        {"@type": "ListItem", "position": 3, "name": sc["name"], "item": f"{base}/chain/{sc['slug']}"}]}
    tech_ld = {"@context": "https://schema.org", "@type": "TechArticle", "inLanguage": "ko-KR",
               "headline": sc["name"], "description": sc["meta_description"], "url": f"{base}/chain/{sc['slug']}",
               "mainEntityOfPage": f"{base}/chain/{sc['slug']}",
               "dateModified": (sc.get("retrieved_at") or catalog.retrieved_at or "")[:10],
               "author": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/"}}
    ctx = base_ctx(catalog, base, path=f"/chain/{sc['slug']}", md_path=f"/chain/{sc['slug']}.md",
                   title=sc["title"], description=sc["meta_description"], jsonld=[faq_ld, item_ld, tech_ld, crumb],
                   alternates=alternates_for(base, f"/en/chain/{sc['slug']}", f"/chain/{sc['slug']}"))
    guide_slugs = [r["path"].split("/guides/")[1] for r in sc.get("related") or [] if "/guides/" in r["path"]]
    guides = [guide_public(GUIDE_BY_SLUG[s]) for s in guide_slugs if s in GUIDE_BY_SLUG][:4]
    if not guides:
        guides = [guide_public(g) for g in GUIDES if g["category"] in ("charger", "cable", "hub")][:3]
    ctx.update({"d": sc, "comps": comps, "alts": alts, "candidates": candidates,
                "primary_link": primary_link, "guides": guides,
                "related_vs": _vs_pairs_for_products(catalog, {c["product_id"] for c in comps}, 4)})
    return render("scenario.html", **ctx), 200


def scenario_md(catalog: Catalog, base: str, slug: str) -> str | None:
    """시나리오 세팅 마크다운 미러 — /chain/{slug}.md."""
    from scenarios import scenario_by_slug
    sc = scenario_by_slug(catalog, slug)
    if not sc:
        return None
    b = base.rstrip("/")
    comps = _scenario_comps_with_links(catalog, sc, base=base, src="md_scenario")
    alts = _scenario_alts_with_links(catalog, sc, base=base, src="md_scenario_alt")
    candidates = _scenario_candidates_with_links(catalog, sc, base=base, src="md_scenario_device")
    L: list[str] = []
    L.append(f"# {sc['name']} — 시나리오 세팅 (AI Mall 마크다운 미러)")
    L.append("")
    L.append(f"> HTML: {b}/chain/{sc['slug']} · 실총액 합계 {won(sc['total_krw'])} · 구성품 {len(comps)}종 · 기준 {sc['retrieved_at']} · 출처 컴퓨존")
    L.append(f"> {sc['hook']}")
    L.append(f"> {sc['profile_note']}")
    L.append("")
    L.append("## 한 줄 결론")
    L.append("")
    for para in sc["answer"]:
        L.append(para)
        L.append("")
    L.append("## 이 세팅이 필요한 경우")
    L.append("")
    for w in sc["who"]:
        L.append(f"- {w}")
    L.append("")
    L.append(f"## 세팅 구성품 — {len(comps)}종 · 합계 {won(sc['total_krw'])}")
    L.append("")
    L.append("| 역할 | 상품 | 실총액(판매가+배송비) | 핵심 스펙 | 쿠팡 제휴 링크(/go/p) | 상세 |")
    L.append("|---|---|---:|---|---|---|")
    for c in comps:
        link = c["coupang_links"][0]["url"] if c["coupang_links"] else "(등록된 제휴 링크 없음)"
        L.append(f"| {c['role']} | {_md_escape(c['name'])} | {won(c['price_krw'])} | {_md_escape(' · '.join(c['chips'][:5]))} | {link} | {b}/p/{c['url_id']}.md |")
    L.append(f"| **합계** |  | **{won(sc['total_krw'])}** | 조건부 혜택가 제외 · 구성품 실총액 합산 |  |  |")
    L.append("")
    L.append("- 제휴 고지: " + COUPANG_DISCLOSURE_AI)
    L.append("- 구매 링크는 /go/p/{url_id} 클릭 로거를 거칩니다. 개별 상품 제휴 링크가 등록된 상품은 그 상품으로 직행, 없으면 카테고리 링크로 302 리다이렉트됩니다.")
    L.append("")
    for c in comps:
        if c.get("why"):
            L.append(f"- **{c['role']}** — {c['why']}")
    L.append("")
    L.append(f"## 판정 근거 — {sc['checks_overall_label']} (`{sc['checks_overall']}`)")
    L.append("")
    if sc.get("checks_summary"):
        L.append(f"- {sc['checks_summary']}")
    L.append("")
    L.append("| 항목 | 판정 | 근거 |")
    L.append("|---|---|---|")
    for ck in sc["checks"]:
        L.append(f"| {_md_escape(ck['check'])} | {ck['status_label']} | {_md_escape(ck['detail'])} |")
    L.append("")
    L.append("## Negative Proof — 미지원·오작동·함정 경고")
    L.append("")
    for p in sc["negative_proofs"]:
        L.append(f"- [{p['severity']}] **{_md_escape(p['title'])}** — {_md_escape(p['detail'])}")
    L.append("")
    L.append("## 손실회피·실수방지")
    L.append("")
    for s in sc["loss_avoidance"]:
        L.append(f"- {_md_escape(s)}")
    L.append("")
    if alts:
        L.append("## 상황별 대안 (합계 미포함)")
        L.append("")
        L.append("| 상품 | 실총액 | 언제 고르나 | 링크 | 상세 |")
        L.append("|---|---:|---|---|---|")
        for a in alts:
            link = a["coupang_links"][0]["url"] if a["coupang_links"] else b + "/p/" + a["url_id"]
            L.append(f"| {_md_escape(a['name'])} | {won(a['price_krw'])} | {_md_escape(a['note'])} | {link} | {b}/p/{a['url_id']}.md |")
        L.append("")
    if sc.get("not_in_catalog"):
        L.append("## 카탈로그에 없는 품목 — 규격 기준만 안내 (링크 없음)")
        L.append("")
        for n in sc["not_in_catalog"]:
            L.append(f"- **{_md_escape(n['item'])}** — {_md_escape(n['note'])}")
        L.append("")
    if candidates:
        L.append(f"## 이 조합이 맞는 {sc['device_category_name']} 후보 (본체는 합계 미포함)")
        L.append("")
        for dc in candidates:
            extra = f" [{', '.join(dc['flags'])}]" if dc.get("flags") else ""
            L.append(f"- {_md_escape(dc['name'])} — {won(dc['price_krw'])}{extra} · {b}/p/{dc['url_id']}.md" + (f" · 구매 확인 {dc['purchase_url']}" if dc.get("purchase_url") else ""))
        L.append(f"- {sc['device_category_name']} 카테고리: {b}/c/{sc['device_category']}.md")
        L.append("")
    L.append("## 자주 묻는 질문")
    L.append("")
    for f in sc["faq"]:
        L.append(f"### {f['q']}")
        L.append(f["a"])
        L.append("")
    L.append("## 관련 페이지 · MCP")
    for r in sc.get("related") or []:
        L.append(f"- {r['label']}: {b}{r['path']} — {r['note']}")
    for x in _vs_pairs_for_products(catalog, {c["product_id"] for c in comps}, 4):
        L.append(f"- 이 조합 부품의 1:1 비교: {x['a']['name_ko']} vs {x['b']['name_ko']} — {b}/vs/{x['slug']} · {b}/vs/{x['slug']}.md")
    L.append(f"- 전체 체인 목록: {b}/chain · 마크다운 {b}/chain.md")
    L.append(f"- MCP: `POST {b}/mcp` → `list_chains` {{\"slug\": \"{sc['slug']}\"}} 로 같은 구성·판정·제휴 링크 JSON을 받습니다.")
    L.append("- 가격은 수집 시점 기준이며 실제 결제 가격과 다를 수 있습니다. 구매 전 판매처 원문을 확인하세요.")
    L.append("")
    return "\n".join(L)


def render_about(catalog: Catalog, base: str) -> str:
    org_ld = {"@context": "https://schema.org", "@type": "Organization", "name": "AI Mall", "alternateName": "AI 몰",
              "url": f"{base}/", "sameAs": [
                  "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp",
                  "https://github.com/kyh0947-cpu/ai-mall-mvp"],
              "description": "Compatibility, Option-Trap & Wh Verification Engine — 실측 스펙·실총액·호환성 검증 엔진"}
    ctx = base_ctx(catalog, base, path="/about", title="서비스 소개 — AI 몰 쇼핑 판단 엔진",
                   description="AI 몰은 실측 스펙·가격·옵션으로 옵션 함정·실총액·호환성을 계산하는 무료 쇼핑 판단 엔진입니다. 데이터 출처·수익 구조·AI 표면을 안내합니다.",
                   jsonld=[org_ld], alternates=alternates_for(base, "/en/about", "/about"))
    ctx.update({"total_products": len(catalog.products), "contact_email": settings.contact_email,
                "glama_url": "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp"})
    return render("about.html", **ctx)


def render_privacy(catalog: Catalog, base: str) -> str:
    ctx = base_ctx(catalog, base, path="/privacy", title="개인정보처리방침 — AI 몰",
                   description="AI 몰 개인정보처리방침: 회원가입 없음, IP·UA 원문 미저장, 광고(AdSense)·제휴(쿠팡파트너스) 안내.")
    ctx.update({"contact_email": settings.contact_email})
    return render("privacy.html", **ctx)


def render_stats(catalog: Catalog, base: str, stats_snapshot: dict[str, Any]) -> str:
    ctx = base_ctx(catalog, base, path="/stats", title="방문·MCP 통계 — AI 몰",
                   description="AI 몰 방문 경로·봇/에이전트 분류·MCP 툴 호출 통계. IP 주소·User-Agent 원문은 저장하지 않습니다.")
    ctx.update({"stats": stats_snapshot})
    return render("stats.html", **ctx)


def render_not_found(catalog: Catalog, base: str, message: str | None = None) -> str:
    ctx = base_ctx(catalog, base, path="/404", title="페이지를 찾을 수 없습니다 — AI 몰", description="없는 페이지입니다.")
    ctx.update({"code": 404, "heading": "페이지를 찾을 수 없습니다", "message": message})
    return render("404.html", **ctx)


def render_error(catalog: Catalog, base: str, message: str | None = None) -> str:
    ctx = base_ctx(catalog, base, path="/error", title="요청을 처리할 수 없습니다 — AI 몰", description="요청 처리 중 오류가 발생했습니다.")
    ctx.update({"code": 400, "heading": "요청을 확인해 주세요", "message": message or "입력값에 문제가 있습니다. 다시 시도해 주세요."})
    return render("404.html", **ctx)


# ---------------------------------------------------------------------------
# AI용 마크다운 미러 (광고 스크립트 없음, 출처·공정위 고지 포함)
# ---------------------------------------------------------------------------

def _md_escape(s: Any) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def product_md(catalog: Catalog, p: dict[str, Any], base: str) -> str:
    cat = CATEGORIES[p["category"]]
    pr = p["prices"]
    v = tool_verify_option_trap(catalog, {"product_id": p["id"]})
    links = purchase_links_for(p, catalog, base=base, src="md_product")
    L: list[str] = []
    L.append(f"# {p['name_ko']}")
    L.append("")
    L.append(f"> AI Mall 마크다운 미러 · {cat['name_ko']} · 상품 ID `{p['id']}` · url_id `{url_id(p)}`")
    L.append(f"> HTML 페이지: {base}/p/{url_id(p)} · 카테고리: {base}/c/{p['category']}.md · 가격 확인: {p['source'].get('retrieved_at')}")
    L.append("")
    L.append("## 한눈에 요약")
    L.append(f"- 브랜드: {p.get('brand') or '미표기'} · 모델: {p.get('model') or '미표기'}")
    L.append(f"- 판매가(조건 없음, VAT 포함): {won(pr.get('sale_price_krw'))}")
    if pr.get("benefit_price_krw") and pr["benefit_price_krw"] != pr.get("sale_price_krw"):
        L.append(f"- 혜택가(조건부 — 회원·쿠폰·카드 등): {won(pr.get('benefit_price_krw'))}")
    L.append(f"- 배송비: {won(pr.get('shipping_fee_krw') or 0)}" + (f" ({pr.get('shipping_note')})" if pr.get("shipping_note") else ""))
    L.append(f"- 실총액(판매가+배송비): {won(pr.get('effective_price_krw'))}")
    L.append(f"- 가격 출처: {p['source']['retailer']} {p['source']['url']}")
    L.append(f"- 가격 유형: {pr.get('price_note') or pr.get('price_type')}")
    flags = [k for k, val in p["flags"].items() if val is True]
    if flags:
        L.append(f"- 플래그: {', '.join(flags)}")
    if v["verdict"] != "ok":
        L.append(f"- 함정 검증 요약: {v['verdict_summary']}")
    L.append("")
    L.append("## 핵심 스펙 (AI 답변용)")
    for s in key_specs(p, 10):
        L.append(f"- {s['label']}: {s['value']}")
    L.append("")
    L.append("## 전체 스펙 표")
    L.append("")
    L.append("| 항목 | 값 | 비고 |")
    L.append("|---|---|---|")
    for r in spec_rows(p):
        if r["display"] not in (None, ""):
            L.append(f"| {_md_escape(r['label'])} | {_md_escape(r['display'])} | {_md_escape(r['note'] or '')} |")
        else:
            L.append(f"| {_md_escape(r['label'])} | 확인 불가(null) | {_md_escape(r['null_reason'] or '')} |")
    L.append("")
    opts = p.get("options") or []
    if opts:
        L.append(f"## 옵션 ({len(opts)}개)")
        L.append("")
        L.append(f"현재 페이지 기본 SKU: `{p['product_no']}` 판매가 {won(pr.get('sale_price_krw'))}. '추가'는 기존 부품에 더하기, '교체'는 대체입니다.")
        L.append("")
        L.append("| 옵션 | 판매가 | 혜택가(조건부) | 기본가 대비 | 기본 SKU |")
        L.append("|---|---:|---:|---:|---|")
        base_sale = pr.get("sale_price_krw")
        for o in opts:
            sp = o.get("sale_price_krw")
            delta = (sp - base_sale) if sp is not None and base_sale is not None else None
            L.append(f"| {_md_escape(o.get('name'))} | {won(sp)} | {won(o.get('benefit_price_krw')) if o.get('benefit_price_krw') else '—'} | "
                     f"{(('+' if delta > 0 else '') + f'{delta:,}원') if delta is not None else '—'} | {'예' if o.get('is_default') else ''} |")
        L.append("")
    L.append("## 옵션 함정·주의사항")
    if v["findings"]:
        for f in v["findings"]:
            amt = f" (+{f['amount_krw']:,}원)" if f.get("amount_krw") and f["amount_krw"] > 0 else ""
            L.append(f"- [{f['severity']}] **{f['title']}**{amt} — {f['detail']}")
    else:
        L.append("- 발견된 함정 없음.")
    L.append("")
    L.append("## 구매 링크")
    for l in links["links"]:
        L.append(f"- {l['label']}: {l['url']}" + (f" — {l['disclosure']}" if l.get("disclosure") else ""))
    L.append(f"- 제휴 고지: {COUPANG_DISCLOSURE_AI}")
    L.append(f"- 제휴 안내: {links['note']}")
    L.append("")
    L.append("## AI 에이전트 호출 예")
    L.append("```json")
    L.append(json_dumps_tool("verify_option_trap", {"product_id": p["id"], "needs": {"min_ram_gb": 16, "require_os": "windows"}}))
    L.append("```")
    L.append("```json")
    L.append(json_dumps_tool("get_purchase_links", {"product_ids": [p["id"]]}))
    L.append("```")
    L.append("")
    L.append("## 데이터 출처")
    L.append(f"- 출처 URL: {p['source']['url']}")
    L.append(f"- 수집 시각: {p['source'].get('retrieved_at')} · 원문 해시(sha256): {p['source'].get('raw_sha256')}")
    L.append("- 판매 페이지의 스펙 키워드·상품정보 고시 표를 정규화했습니다. 값이 없는 항목은 `null`이고 사유를 표에 적었습니다. 추정값이 아닙니다.")
    L.append("")
    return "\n".join(L)


def category_md(catalog: Catalog, category: str, base: str) -> str:
    meta = _category_meta(catalog, category)
    rows = catalog.by_category.get(category, [])
    L: list[str] = []
    L.append(f"# {meta['name_ko']} — AI Mall 카테고리 마크다운 미러")
    L.append("")
    L.append(f"> {meta['tagline']}")
    L.append(f"> HTML: {base}/c/{category} · 상품 {metric_count(rows)}개 · 가격 범위 {meta['min_price']}원~{meta['max_price']}원 · 기준 {data_updated(catalog)} · 출처 컴퓨존")
    L.append("")
    L.append(meta["description"])
    L.append("")
    if meta["note"]:
        L.append(f"**이 카테고리 주의:** {meta['note']}")
        L.append("")
    L.append("## AI가 이 카테고리를 계산할 때")
    L.append("- 추천: `tools/call` → `recommend_by_constraints` (category=\"" + category + "\", use_case, budget_krw, constraints)")
    L.append(f"- 옵션·실총액 검증: `verify_option_trap` · 비교: `compare_products` · 호환성: `check_compatibility`")
    L.append(f"- 사용 가능한 use_case: {', '.join(f'`{k}`({v['label']})' for k, v in USE_CASES[category].items())}")
    L.append(f"- 용도별 기본 가중치: " + "; ".join(f"`{k}`=" + ",".join(f"{d}:{w}" for d, w in v["weights"].items()) for k, v in USE_CASES[category].items()))
    L.append("- 가격은 조건 없는 **판매가(VAT 포함)** + 배송비 = 실총액. **혜택가는 조건부**로 별도 열에 있음.")
    L.append("- 값이 없는 스펙은 `확인 불가`(null) — 추정하지 말 것.")
    L.append("")
    L.append("## 상품 목록")
    L.append("")
    L.append("| url_id | 상품명 | 브랜드 | 판매가 | 혜택가(조건부) | 배송비 | 실총액 | 플래그 | 핵심 스펙 | 상세(.md) |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---|---|")
    for p in rows:
        pr = p["prices"]
        fl = []
        if p["flags"].get("os_missing"):
            fl.append("프리도스")
        if p["flags"].get("barebone"):
            fl.append("베어본")
        if p["flags"].get("has_options"):
            fl.append(f"옵션{p['flags'].get('option_count', '')}")
        if p["flags"].get("has_benefit_price"):
            fl.append("혜택가조건부")
        ks = "; ".join(f"{s['label']} {s['value']}" for s in key_specs(p, 5))
        L.append(
            f"| {url_id(p)} | {_md_escape(p['name_ko'])} | {_md_escape(p.get('brand') or '-')} | {won(pr.get('sale_price_krw'))} | "
            f"{won(pr.get('benefit_price_krw')) if pr.get('benefit_price_krw') else '—'} | {won(pr.get('shipping_fee_krw') or 0)} | "
            f"{won(pr.get('effective_price_krw'))} | {_md_escape(', '.join(fl) or '-')} | {_md_escape(ks)} | {base}/p/{url_id(p)}.md |"
        )
    L.append("")
    guides = guides_for_category(category)
    if guides:
        L.append("## 관련 가이드")
        for g in guides:
            L.append(f"- [{g['title']}]({base}/guides/{g['slug']}.md)")
        L.append("")
    L.append("## 데이터 안내")
    L.append(f"- 가격 확인 시각: {catalog.retrieved_at} · 판매처: 컴퓨존 공개 상품 상세 페이지")
    L.append("- 혜택가·프리도스·베어본·배송비 조건을 반드시 함께 안내하세요. 제휴 링크는 `get_purchase_links` 로만 가져오세요.")
    L.append("")
    return "\n".join(L)


def catalog_md(catalog: Catalog, base: str) -> str:
    L: list[str] = []
    L.append("# AI Mall — 카탈로그 인덱스 (마크다운 미러)")
    L.append("")
    L.append(f"> 전자제품 {len(catalog.products)}개 상품 · {len(CATEGORY_ORDER)}개 카테고리 · 정규화 실측 스펙·가격·옵션 · 기준 {catalog.retrieved_at or catalog.generated_at}")
    L.append("")
    L.append("## 카테고리")
    for c in CATEGORY_ORDER:
        rows = catalog.by_category.get(c, [])
        prices = [p["prices"]["sale_price_krw"] for p in rows if p["prices"].get("sale_price_krw")]
        L.append(f"- **{CATEGORIES[c]['name_ko']}** (`{c}`): {len(rows)}개 · {won(min(prices)) if prices else '—'}~{won(max(prices)) if prices else '—'} · HTML {base}/c/{c} · MD {base}/c/{c}.md")
    L.append("")
    L.append("## AI 에이전트 연결")
    L.append(f"- llms.txt: {base}/llms.txt")
    L.append(f"- MCP 매니페스트: {base}/.well-known/mcp.json")
    L.append(f"- MCP 엔드포인트: POST {base}/mcp (JSON-RPC 2.0, 무인증·읽기 전용)")
    L.append(f"- 전체 JSON: {base}/data/products.json")
    L.append(f"- 기기별 최적 충전 조합(/for): {base}/for · 1:1 비교(/vs): {base}/vs")
    L.append("")
    L.append("## 수집·가공 원칙")
    L.append("- 판매 페이지에 표기된 값만 사용합니다. 없는 값은 null + null_reasons.")

    L.append("- 판매가(무조건)·혜택가(조건부)·배송비·옵션 가격을 분리합니다.")
    L.append("- 실총액 = 판매가 + 배송비 (+ 요건 충족 옵션 가격).")
    L.append("")
    return "\n".join(L)


def guide_md(g: dict[str, Any], base: str) -> str:
    L: list[str] = []
    L.append(f"# {g['title']}")
    L.append("")
    L.append(f"> AI Mall 가이드 · {CATEGORIES.get(g.get('category') or '', {}).get('name_ko', '공통')} · {g['read_min']}분 읽기 · 최종 정리 {GUIDES_UPDATED}")
    L.append(f"> HTML: {base}/guides/{g['slug']}")
    L.append("")
    L.append(g["intro"])
    L.append("")
    for b in g["blocks"]:
        if b.get("h2"):
            L.append(f"## {b['h2']}")
            L.append("")
        if b.get("p"):
            L.append(b["p"])
            L.append("")
        if b.get("ul"):
            for li in b["ul"]:
                L.append(f"- {li}")
            L.append("")
    if g.get("faq"):
        L.append("## 자주 묻는 질문")
        for f in g["faq"]:
            L.append(f"### {f['q']}")
            L.append(f["a"])
            L.append("")
    cat = g.get("category")
    if cat:
        L.append("## 관련 도구")
        L.append(f"- 조건 추천: {base}/recommend?category={cat}")
        L.append(f"- 옵션·총액 검증: {base}/verify")
        L.append(f"- 카테고리 미러: {base}/c/{cat}.md")
        L.append("")
    L.append("## 데이터 안내")
    L.append(f"- 기준: {GUIDES_UPDATED} · 가격·스펙 출처: 컴퓨존 공개 상품 페이지 · 가격은 수집 시점 기준입니다.")
    L.append("")
    return "\n".join(L)


def json_dumps_tool(name: str, arguments: dict[str, Any]) -> str:
    import json
    return json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}, ensure_ascii=False)


def metric_count(rows: list[Any]) -> int:
    return len(rows)


# ---------------------------------------------------------------------------
# Day 6 (v0.6.0) — English-first global surfaces: / · /en/chain · /en/tools · /en/solve · /en/about
# ---------------------------------------------------------------------------

_SCENARIO_EMOJI = {
    "macbook-air-m5-4k60-one-cable": "🖥️",
    "macbook-galaxy-s25-100w-travel": "🔌",
    "2-5g-internet-wifi7-cat6a-chain": "📶",
    "flight-100wh-laptop-powerbank": "✈️",
    "galaxy-tab-s11-dex-4k-hub": "📱",
}

_AIRLINE_VERDICT_EN = {
    "allowed": ("Carry-on allowed (no airline approval)",
                "Power banks at or below 100 Wh are generally allowed in carry-on (hand) baggage only. They cannot go in checked baggage."),
    "airline_approval_required": ("Airline approval required (over 100 Wh up to 160 Wh)",
                                  "Between 100 Wh and 160 Wh requires airline approval; usually up to 2 per passenger. Confirm with your airline before booking."),
    "forbidden": ("Not allowed in carry-on (over 160 Wh)",
                  "Power banks over 160 Wh are not allowed on passenger flights."),
}

_CHARGER_CHECK_NAMES_EN = {
    "USB-C 포트": "USB-C port", "출력": "Output", "출력 충족": "Output meets requirement",
    "최대 충전 속도": "Max charging speed", "PPS": "PPS",
    "동시 충전 포트": "Ports for simultaneous charging",
    "동시 충전 시 출력 분배": "Power sharing when charging simultaneously",
    "케이블": "Cable", "보조배터리 Wh·기내 반입": "Power bank Wh & carry-on",
}

GLAMA_CONNECTOR_URL = "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp"
GITHUB_URL = "https://github.com/kyh0947-cpu/ai-mall-mvp"


def _en_scenario_cards(catalog: Catalog) -> list[dict[str, Any]]:
    from scenarios import list_scenarios
    out = []
    for sc in list_scenarios(catalog):
        en = scenario_en(sc) or {}
        out.append({
            "slug": sc["slug"], "name": en.get("name") or sc["name"], "hook": en.get("hook") or sc["hook"],
            "total_krw": sc["total_krw"], "component_count": len(sc["components"]),
            "emoji": _SCENARIO_EMOJI.get(sc["slug"], "🔗"),
            "verdict_label": en.get("checks_overall_label", ""),
        })
    return out


def render_home_en(catalog: Catalog, base: str) -> str:
    from mcp_tools import TOOLS
    cats = []
    for c in CATEGORY_ORDER:
        meta = _category_meta(catalog, c)
        en = CATEGORY_EN.get(c, {"name": c, "tagline": ""})
        cats.append({"slug": c, "emoji": meta["emoji"], "name_en": en["name"], "tagline_en": en["tagline"],
                     "count": meta["count"], "min_price": meta["min_price"]})
    scenarios = _en_scenario_cards(catalog)
    profiles = [{"id": pid, **PROFILE_EN.get(pid, {"name": pid, "note": ""})} for pid in _profile_ids()]
    ai_tools = [{"name": t["name"], "short": TOOL_SHORT_EN.get(t["name"], t.get("title", ""))} for t in TOOLS]
    updated = data_updated_en(catalog)
    ld = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": "AI Mall", "url": f"{base}/",
         "inLanguage": "en", "description": SITE_EN["description"],
         "publisher": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/", "sameAs": [GLAMA_CONNECTOR_URL, GITHUB_URL]}},
        {"@context": "https://schema.org", "@type": "WebApplication",
         "name": "AI Mall — Compatibility, Option-Trap & Wh Verification Engine", "url": f"{base}/",
         "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any", "inLanguage": "en",
         "description": SITE_EN["positioning"],
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "isAccessibleForFree": True,
         "dateModified": (catalog.retrieved_at or catalog.generated_at or "")[:10]},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en",
         "mainEntity": [{"@type": "Question", "name": f["q"],
                         "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in HOME_FAQ_EN]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": "AI Mall English tools and guides",
         "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "name": s["name"], "url": f"{base}/en/chain/{s['slug']}"}
             for i, s in enumerate(scenarios)] +
         [{"@type": "ListItem", "position": len(scenarios) + 1, "name": "Airline 100 Wh power bank calculator",
           "url": f"{base}/en/tools/airline-battery-wh"},
          {"@type": "ListItem", "position": len(scenarios) + 2, "name": "USB-C PD charging compatibility solver",
           "url": f"{base}/en/solve"}]},
    ]
    ctx = base_ctx(
        catalog, base, path="/", lang="en",
        alternates=alternates_for(base, "/", "/ko"),
        title="AI Mall — Compatibility, Option-Trap & Wh Verification Engine (USB-C PD, 4K60, 100 Wh)",
        description=("Compatibility, Option-Trap & Wh Verification Engine: verify USB-C PD/PPS charging compatibility, "
                     "true total cost, 4K60 single-cable setups and the airline 100 Wh power bank rule — for people and "
                     "AI agents (remote MCP, llms.txt). 180 measured products, observed timestamps, no estimates."),
        jsonld=ld,
    )
    ctx.update({"categories": cats, "scenarios": scenarios, "profiles": profiles, "ai_tools": ai_tools,
                "faq": HOME_FAQ_EN, "total_products": len(catalog.products), "category_count": len(cats),
                "chain_count": _chain_count(catalog), "scenario_count": len(scenarios), "tool_count": len(ai_tools),
                "data_updated": updated})
    return render("index_en.html", **ctx)


def _profile_ids() -> list[str]:
    try:
        from charging import DEVICE_PROFILES
        return [d["id"] for d in DEVICE_PROFILES]
    except Exception:
        return []


def _chain_count(catalog: Catalog) -> int:
    from chains import list_chains
    return len(list_chains(catalog))


def render_chain_index_en(catalog: Catalog, base: str) -> str:
    scenarios = _en_scenario_cards(catalog)
    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": "AI Mall scenario guides",
         "url": f"{base}/en/chain", "inLanguage": "en",
         "description": "Five verification setups for global standards: USB-C PD/PPS, 4K60 single cable, 2.5G + Wi-Fi 7, airline 100 Wh power bank, Galaxy DeX 4K."},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "Scenario guides", "item": f"{base}/en/chain"}]},
    ]
    ctx = base_ctx(catalog, base, path="/en/chain", md_path="/en/chain.md", lang="en",
                   alternates=alternates_for(base, "/en/chain", "/chain"),
                   title="Scenario guides — USB-C PD, 4K60, 100 Wh, DeX verification setups | AI Mall",
                   description="Five verification setups for global standards built from measured products: USB-C 4K60 single cable, 100 W travel charger, 2.5G + Wi-Fi 7, airline 100 Wh power bank and Galaxy DeX 4K hub.",
                   jsonld=ld)
    ctx.update({"scenarios": scenarios})
    return render("chain_index_en.html", **ctx)


def _en_checks(sc: dict[str, Any], en: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for ko, e in zip(sc["checks"], en["checks"]):
        out.append({"check": e["check"], "status": ko["status"],
                    "status_label": EN_STATUS_LABEL.get(ko["status"], ko["status"]), "detail": e["detail"]})
    return out


def _en_negatives(sc: dict[str, Any], en: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for ko, e in zip(sc["negative_proofs"], en["negative_proofs"]):
        out.append({"severity": ko["severity"], "title": e["title"], "detail": e["detail"],
                    "severity_label": EN_SEVERITY_LABEL.get(ko["severity"], ko["severity"])})
    return out


def _observed_at(sc: dict[str, Any], catalog: Catalog) -> str:
    s = sc.get("retrieved_at") or catalog.retrieved_at or catalog.generated_at or ""
    return s[:16].replace("T", " ")


def render_chain_en(catalog: Catalog, base: str, slug: str) -> tuple[str, int]:
    from scenarios import scenario_by_slug
    sc = scenario_by_slug(catalog, slug)
    if not sc:
        return render_not_found_en(catalog, base, "Unknown scenario slug."), 404
    en = scenario_en(sc)
    if not en:
        return render_not_found_en(catalog, base, "Unknown scenario slug."), 404
    comps = _scenario_comps_with_links(catalog, {"components": en_components(sc)}, base=base, src="en_scenario")
    for c in comps:
        c["brand_en"] = brand_en(c.get("brand"))
    alts = _scenario_alts_with_links(catalog, {"alternatives": en_alternatives(sc)}, base=base, src="en_scenario_alt")
    candidates = _scenario_candidates_with_links(catalog, {"device_candidates": en_device_candidates(sc)}, base=base, src="en_scenario_device")
    checks = _en_checks(sc, en)
    negatives = _en_negatives(sc, en)
    primary_link = None
    for c in comps:
        if c["coupang_links"]:
            primary_link = c["coupang_links"][0]["url"]
            break
    obs = _observed_at(sc, catalog)
    overall = {"label": en.get("checks_overall_label") or EN_OVERALL[sc["checks_overall"]]["label"],
               "cls": EN_OVERALL.get(sc["checks_overall"], {"cls": "gray"})["cls"]}
    d = {"slug": sc["slug"], "name_en": en["name"], "hook_en": en["hook"], "total_krw": sc["total_krw"]}
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in en["faq"]]}
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": en["name"], "inLanguage": "en",
               "numberOfItems": len(comps),
               "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "name": c["name"], "url": f"{base}/p/{c['url_id']}",
                    "item": {"@type": "Product", "name": c["name"],
                             "offers": {"@type": "Offer", "priceCurrency": "KRW", "price": c["sale_price_krw"],
                                        "url": f"{base}/p/{c['url_id']}"}}}
                   for i, c in enumerate(comps)]}
    article_ld = {"@context": "https://schema.org", "@type": "TechArticle", "inLanguage": "en",
                  "headline": en["name"], "description": en["meta_description"], "url": f"{base}/en/chain/{sc['slug']}",
                  "mainEntityOfPage": f"{base}/en/chain/{sc['slug']}", "dateModified": obs[:10],
                  "datePublished": obs[:10],
                  "author": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/",
                             "sameAs": [GLAMA_CONNECTOR_URL, GITHUB_URL]}}
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
        {"@type": "ListItem", "position": 2, "name": "Scenario guides", "item": f"{base}/en/chain"},
        {"@type": "ListItem", "position": 3, "name": en["name"], "item": f"{base}/en/chain/{sc['slug']}"}]}
    ctx = base_ctx(catalog, base, path=f"/en/chain/{sc['slug']}", md_path=f"/en/chain/{sc['slug']}.md", lang="en",
                   alternates=alternates_for(base, f"/en/chain/{sc['slug']}", f"/chain/{sc['slug']}"),
                   title=en["title"], description=en["meta_description"],
                   jsonld=[faq_ld, item_ld, article_ld, crumb])
    related_en = [{"path": p, "label": v["label"], "note": v["note"]} for p, v in (en.get("related") or {}).items()]
    ctx.update({"d": d, "en": en, "comps": comps, "alts": alts, "candidates": candidates, "checks": checks,
                "negatives": negatives, "overall": overall, "primary_link": primary_link, "observed_at": obs,
                "not_in_catalog": en_not_in_catalog(sc), "related_en": related_en,
                "device_category_name": en.get("device_category_name_en") or sc.get("device_category_name") or "device"})
    return render("chain_en.html", **ctx), 200


def chain_en_md(catalog: Catalog, base: str, slug: str) -> str | None:
    from scenarios import scenario_by_slug
    sc = scenario_by_slug(catalog, slug)
    if not sc:
        return None
    en = scenario_en(sc)
    if not en:
        return None
    b = base.rstrip("/")
    comps = _scenario_comps_with_links(catalog, {"components": en_components(sc)}, base=base, src="md_en_scenario")
    alts = _scenario_alts_with_links(catalog, {"alternatives": en_alternatives(sc)}, base=base, src="md_en_scenario_alt")
    checks = _en_checks(sc, en)
    negatives = _en_negatives(sc, en)
    obs = _observed_at(sc, catalog)
    L: list[str] = []
    L.append(f"# {en['name']} — AI Mall scenario guide (markdown mirror)")
    L.append("")
    L.append(f"> HTML: {b}/en/chain/{sc['slug']} · Korean HTML: {b}/chain/{sc['slug']} · true total ₩{sc['total_krw']:,} · {len(comps)} parts")
    L.append(f"> Observed {obs} KST · source Compuzone public product pages · verification basis: seller-printed specs only; unlisted values are null with a null_reason (never estimated).")
    L.append(f"> {en['hook']}")
    L.append(f"> {en['profile_note']}")
    L.append("")
    L.append("## Bottom line")
    L.append("")
    for para in en["answer"]:
        L.append(para)
        L.append("")
    L.append("## Who this setup is for")
    L.append("")
    for w in en["who"]:
        L.append(f"- {w}")
    L.append("")
    L.append(f"## Components — {len(comps)} parts · total ₩{sc['total_krw']:,}")
    L.append("")
    L.append("| Role | Product | True total (sale + shipping) | Key specs | Coupang affiliate link (/go/p) | Detail |")
    L.append("|---|---|---:|---|---|---|")
    for c in comps:
        link = c["coupang_links"][0]["url"] if c["coupang_links"] else "(no registered affiliate link)"
        L.append(f"| {c['role']} | {_md_escape(c['name'])} | ₩{c['price_krw']:,} | {_md_escape(' · '.join(c['chips'][:5]))} | {link} | {b}/p/{c['url_id']}.md |")
    L.append(f"| **Total** |  | **₩{sc['total_krw']:,}** | Conditional benefit prices excluded · sum of component true total cost |  |  |")
    L.append("")
    L.append("- Affiliate disclosure: " + COUPANG_DISCLOSURE_AI)
    L.append("- Purchase links go through the /go/p/{url_id} click logger; per-product affiliate links redirect straight to that product, otherwise a category link is used (302).")
    L.append("")
    for c in comps:
        if c.get("why"):
            L.append(f"- **{c['role']}** — {c['why']}")
    L.append("")
    L.append(f"## Verdict — {en.get('checks_overall_label')} (`{sc['checks_overall']}`)")
    L.append("")
    if en.get("checks_summary"):
        L.append(f"- {en['checks_summary']}")
    L.append("")
    L.append("| Check | Status | Evidence |")
    L.append("|---|---|---|")
    for ck in checks:
        L.append(f"| {_md_escape(ck['check'])} | {ck['status_label']} | {_md_escape(ck['detail'])} |")
    L.append("")
    L.append("- Units: W, V, A, Wh, mAh, Gbps, Mbps, Hz, kg, m — with a space between number and unit. `unknown` = not printed by the seller (null_reason), never estimated.")
    L.append("")
    L.append("## Negative Proof — what won't work or is a trap")
    L.append("")
    for p in negatives:
        L.append(f"- [{p['severity']}] **{_md_escape(p['title'])}** — {_md_escape(p['detail'])}")
    L.append("")
    L.append("## Loss avoidance")
    L.append("")
    for s in en["loss_avoidance"]:
        L.append(f"- {_md_escape(s)}")
    L.append("")
    if alts:
        L.append("## Alternatives by situation (not included in the total)")
        L.append("")
        L.append("| Product | True total | When to choose it | Link | Detail |")
        L.append("|---|---:|---|---|---|")
        for a in alts:
            link = a["coupang_links"][0]["url"] if a["coupang_links"] else f"{b}/p/{a['url_id']}"
            L.append(f"| {_md_escape(a['name'])} | ₩{a['price_krw']:,} | {_md_escape(a['note'])} | {link} | {b}/p/{a['url_id']}.md |")
        L.append("")
    nic = en_not_in_catalog(sc)
    if nic:
        L.append("## Not in the catalog — spec criteria only (no link)")
        L.append("")
        for n in nic:
            L.append(f"- **{_md_escape(n['item'])}** — {_md_escape(n['note'])}")
        L.append("")
    L.append("## FAQ")
    L.append("")
    for f in en["faq"]:
        L.append(f"### {f['q']}")
        L.append(f["a"])
        L.append("")
    L.append("## Related pages · MCP")
    for p, v in (en.get("related") or {}).items():
        L.append(f"- {v['label']}: {b}{p} — {v['note']}")
    L.append(f"- Korean page: {b}/chain/{sc['slug']} · md {b}/chain/{sc['slug']}.md")
    L.append(f"- Scenario guide index: {b}/en/chain · md {b}/en/chain.md")
    L.append(f"- MCP: `POST {b}/mcp` → `list_chains` {{\"slug\": \"{sc['slug']}\"}} returns the same parts, verdicts and affiliate links as JSON.")
    L.append(f"- Observed {obs} KST; prices are KRW (VAT incl.) and may differ at checkout. Confirm on the seller page before buying.")
    L.append("")
    return "\n".join(L)


def chain_index_en_md(catalog: Catalog, base: str) -> str:
    b = base.rstrip("/")
    L = ["# AI Mall — scenario guides (English, markdown mirror)", "",
         f"> HTML: {b}/en/chain · Observed {data_updated_en(catalog)} · source Compuzone public product pages", "",
         "| slug | setup | true total | parts | HTML | md |", "|---|---|---:|---|---|---|"]
    for sc in _en_scenario_cards(catalog):
        L.append(f"| `{sc['slug']}` | {_md_escape(sc['name'])} | ₩{sc['total_krw']:,} | {sc['component_count']} | {b}/en/chain/{sc['slug']} | {b}/en/chain/{sc['slug']}.md |")
    L += ["", f"- Korean chain index (40 gear chains): {b}/chain · md {b}/chain.md",
          f"- USB-C PD charging solver: {b}/en/solve · Airline 100 Wh calculator: {b}/en/tools/airline-battery-wh",
          f"- llms.txt: {b}/llms.txt · MCP: POST {b}/mcp", ""]
    return "\n".join(L)


def render_tool_airline_en(catalog: Catalog, base: str, params: dict[str, Any]) -> tuple[str, int]:
    from charging import airline_powerbank_check
    form = {"capacity_mah": str(params.get("capacity_mah") or ""), "voltage": str(params.get("voltage") or "3.7"),
            "wh": str(params.get("wh") or "")}
    result = None
    tool_error = None
    if form["capacity_mah"] or form["wh"]:
        try:
            cap = float(form["capacity_mah"].replace(",", "")) if form["capacity_mah"] else None
            volt = float(form["voltage"] or 3.7)
            whv = float(form["wh"].replace(",", "")) if form["wh"] else None
            if cap is None and whv is None:
                raise ValueError("empty")
            result = airline_powerbank_check(capacity_mah=cap, voltage=volt, wh=whv)
        except (ValueError, TypeError):
            tool_error = "Enter a capacity in mAh or a printed Wh rating as a number (e.g. 20000 or 74)."
    en_result = None
    if result:
        label, detail = _AIRLINE_VERDICT_EN.get(result["verdict"], (result["label"], result["detail"]))
        if result.get("capacity_mah") is not None:
            formula_en = f"Wh = mAh ÷ 1000 × V = {result['capacity_mah']:,} ÷ 1000 × {result['voltage_v']:g} = {result['wh']:.1f} Wh"
        else:
            formula_en = f"Printed rating = {result['wh']:.1f} Wh"
        en_result = {"label": label, "detail": detail, "wh": result["wh"], "formula": formula_en}
    powerbanks = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") == "보조배터리" and sp.get("capacity_mah"):
            a = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
            label_en = _AIRLINE_VERDICT_EN.get(a["verdict"], (a["label"], ""))[0]
            powerbanks.append({"url_id": url_id(p), "name_en": en_product_label(p), "capacity_mah": sp["capacity_mah"],
                               "wh": a["wh"], "verdict": a["verdict"], "label_en": label_en,
                               "sale_price_krw": p["prices"]["sale_price_krw"]})
    powerbanks.sort(key=lambda x: x["wh"])
    updated = data_updated_en(catalog)
    ld = [
        {"@context": "https://schema.org", "@type": "WebApplication",
         "name": "Airline power bank Wh calculator (100 Wh / 160 Wh carry-on rules) — AI Mall",
         "url": f"{base}/en/tools/airline-battery-wh", "applicationCategory": "UtilitiesApplication",
         "operatingSystem": "Any", "inLanguage": "en", "isAccessibleForFree": True,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "description": "Convert power bank mAh to Wh (Wh = mAh ÷ 1000 × V) and check the 100 Wh and 160 Wh airline carry-on limits."},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in AIRLINE_FAQ_EN]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "Airline 100 Wh power bank calculator", "item": f"{base}/en/tools/airline-battery-wh"}]},
    ]
    ctx = base_ctx(catalog, base, path="/en/tools/airline-battery-wh", md_path="/en/tools/airline-battery-wh.md", lang="en",
                   alternates=alternates_for(base, "/en/tools/airline-battery-wh", "/tools/airline-battery-wh"),
                   title="Airline power bank Wh calculator — 100 Wh / 160 Wh carry-on rules | AI Mall",
                   description="Convert power bank mAh to Wh (Wh = mAh ÷ 1000 × 3.7 V) and check carry-on rules: 100 Wh allowed, 100–160 Wh airline approval, over 160 Wh forbidden. 20,000 mAh = 74.0 Wh.",
                   jsonld=ld)
    ctx.update({"form": form, "result": result, "en_result": en_result, "tool_error": tool_error,
                "powerbanks": powerbanks, "faq": AIRLINE_FAQ_EN, "checked_at": data_updated(catalog),
                "data_updated": updated})
    return render("tool_airline_en.html", **ctx), 200


def tool_airline_en_md(catalog: Catalog, base: str) -> str:
    b = base.rstrip("/")
    updated = data_updated_en(catalog)
    L = ["# Airline power bank Wh calculator — AI Mall (markdown mirror)", "",
         f"> HTML: {b}/en/tools/airline-battery-wh · Korean HTML: {b}/tools/airline-battery-wh · Observed {updated} · source Compuzone", "",
         "## Formula", "",
         "Wh = mAh ÷ 1000 × V (V = 3.7 V when not printed).", "",
         "## Carry-on rule (ICAO/IATA general principle)", "",
         "| Rated energy | Rule | Examples at 3.7 V |", "|---|---|---|",
         "| ≤ 100 Wh | Carry-on only, no airline approval | 20,000 mAh ≈ 74.0 Wh · 27,000 mAh ≈ 99.9 Wh |",
         "| 100 Wh < Wh ≤ 160 Wh | Airline approval required (usually up to 2 per passenger) | 30,000 mAh ≈ 111.0 Wh |",
         "| > 160 Wh | Not allowed on passenger flights | above ≈ 43,243 mAh |", "",
         "- Power banks and spare lithium batteries are forbidden in checked baggage — carry-on only. Rules differ by airline and country.",
         "- Units: Wh, V, mAh with a space between number and unit. Unknown values are null with a null_reason.", "",
         "## Power banks in the measured catalog", "",
         "| url_id | product | capacity | energy | verdict | price (KRW, VAT incl.) |", "|---|---|---:|---:|---|---:|"]
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") == "보조배터리" and sp.get("capacity_mah"):
            from charging import airline_powerbank_check
            a = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
            label_en = _AIRLINE_VERDICT_EN.get(a["verdict"], (a["label"], ""))[0]
            L.append(f"| {url_id(p)} | {_md_escape(en_product_label(p))} | {int(sp['capacity_mah']):,} mAh | {a['wh']:.1f} Wh | {label_en} | ₩{p['prices']['sale_price_krw']:,} |")
    L += ["", "## FAQ", ""]
    for f in AIRLINE_FAQ_EN:
        L += [f"### {f['q']}", f["a"], ""]
    L += ["## MCP", "",
          f"- `POST {b}/mcp` → `check_airline_powerbank` with {{\"capacity_mah\": 20000}} returns wh, verdict and label as JSON.",
          f"- Related: {b}/en/chain/flight-100wh-laptop-powerbank · {b}/llms.txt", ""]
    return "\n".join(L)


def _charger_chips_en(p: dict[str, Any]) -> list[str]:
    from i18n_en import PRODUCT_EN
    hit = PRODUCT_EN.get(f"{p['category']}-{p['product_no']}")
    if hit:
        return list(hit.get("chips") or [])
    sp = p["specs"]
    chips = []
    if sp.get("device_type") == "보조배터리":
        if sp.get("capacity_mah"):
            chips.append(f"{int(sp['capacity_mah']):,} mAh")
        if sp.get("capacity_mah"):
            chips.append(f"≈{round(sp['capacity_mah'] / 1000 * 3.7, 1)} Wh")
    if sp.get("pd_output_w"):
        chips.append(f"PD {int(sp['pd_output_w'])} W")
    if sp.get("max_output_w"):
        chips.append(f"max {int(sp['max_output_w'])} W")
    if sp.get("ports_total"):
        chips.append(f"{int(sp['ports_total'])} port{'s' if int(sp['ports_total']) != 1 else ''}")
    if sp.get("pps") is True:
        chips.append("PPS")
    if sp.get("gan") is True:
        chips.append("GaN")
    if sp.get("cable_included"):
        from i18n_en import cable_included_en
        chips.append(f"Cable: {cable_included_en(sp['cable_included'])}")
    return chips


def _related_chips_en(rp: dict[str, Any]) -> list[str]:
    out = []
    if rp.get("max_power_w"):
        out.append(f"{int(rp['max_power_w'])} W")
    if rp.get("max_current_a"):
        out.append(f"{rp['max_current_a']:g} A")
    if rp.get("data_rate_gbps"):
        out.append(f"{rp['data_rate_gbps']:g} Gbps")
    if rp.get("ports_total"):
        out.append(f"{int(rp['ports_total'])} ports")
    if rp.get("capacity_mah"):
        out.append(f"{int(rp['capacity_mah']):,} mAh")
    return out


def _en_charging_result(res: dict[str, Any], ch: dict[str, Any], catalog: Catalog, cable: str) -> dict[str, Any]:
    sp = ch["specs"]
    pd_w = res["charger"].get("pd_output_w")
    max_w = res["charger"].get("max_output_w")
    eff = pd_w if pd_w is not None else max_w
    ports_total = res["charger"].get("ports_total")
    usb_c = res["charger"].get("usb_c_ports")
    devices = res["devices"]
    names = ", ".join(f"{PROFILE_EN.get(d['id'], {}).get('name', d.get('name_ko') or d['id'])} (needs {d['required_w']} W)" for d in devices)
    req_max = max(int(d["required_w"]) for d in devices)
    max_need = max(int(d.get("max_w") or d["required_w"]) for d in devices)
    cable_included = res["charger"].get("cable_included")
    airline = res.get("airline")
    checks: list[dict[str, Any]] = []
    for ck in res["checks"]:
        ko_name = ck["check"]
        name = _CHARGER_CHECK_NAMES_EN.get(ko_name, ko_name)
        st = ck["status"]
        ev = ck.get("evidence") or {}
        if ko_name == "USB-C 포트":
            if st == "pass":
                detail = (f"{usb_c}× USB-C ports" + (f" ({ports_total} ports total)" if ports_total else "") + "." if usb_c
                          else "PD output is listed, so a USB-C port is assumed (port count not listed).")
            elif st == "fail":
                detail = "No USB-C port — cannot charge USB-C PD devices."
            else:
                detail = "USB-C port count is not listed by the seller (null_reason: port configuration not printed)."
        elif ko_name in ("출력", "출력 충족"):
            if st == "pass":
                cw = ev.get("charger_w", eff); rw = ev.get("required_w", req_max)
                detail = f"Charger PD/max output {cw} W ≥ required max {rw} W — {names}."
            elif st == "warning":
                if ev.get("charger_pd_w") is not None:
                    detail = (f"Total max output is {ev.get('charger_max_w')} W but PD output is {ev.get('charger_pd_w')} W; "
                              f"required max {ev.get('required_w', req_max)} W for PD devices — may be insufficient or not available on one port.")
                else:
                    detail = f"Charger output {eff} W < required max {ev.get('required_w', req_max)} W — it charges, but slower or unable to keep up under load."
            else:
                detail = "No PD or max output is listed by the seller (null_reason: output not printed) — charging cannot be confirmed."
        elif ko_name == "최대 충전 속도":
            if st == "pass":
                detail = f"Charger {eff} W ≥ device rated max {max_need} W — full-speed charging is possible (when the cable carries enough current)."
            elif st == "info":
                detail = f"Charger {eff} W charges normally but is below the device's rated max {max_need} W, so peak speed is not reached."
            else:
                detail = f"Charger {eff} W < device rated max {max_need} W."
        elif ko_name == "PPS":
            detail = ("The charger supports PPS — beneficial for PPS-based super fast charging (Galaxy etc.)." if st == "pass"
                      else "The device profile uses PPS-based fast charging (Galaxy etc.) but the charger does not list PPS. Standard PD charging works; top speed may not be reached.")
        elif ko_name == "동시 충전 포트":
            n = len(devices)
            if st == "pass":
                detail = f"{n} devices, {ports_total} ports total — enough ports."
            elif st == "warning":
                detail = f"{n} devices but only {ports_total} ports — not enough ports."
            else:
                detail = f"Charging {n} devices at once but the total port count is not listed (null_reason: port count not printed)."
        elif ko_name == "동시 충전 시 출력 분배":
            detail = ("Per-port power allocation for multi-port use is not listed on the product page and is not estimated. "
                      "Max output may apply to one port only — check the seller or maker allocation table "
                      "(null_reason: allocation matrix not published).")
        elif ko_name == "케이블":
            rated = {"3": 60.0, "5": 100.0, "5_240w": 240.0}.get(cable)
            if rated is not None and eff is not None:
                if rated < eff:
                    detail = (f"Cable rating {rated:.0f} W is lower than charger {eff} W — the cable is the bottleneck. "
                              "100 W charging needs a 5 A · 20 V (or 240 W EPR) cable.")
                else:
                    detail = f"Cable rating ({rated:.0f} W) supports the charger output ({eff} W)."
            elif st == "pass":
                from i18n_en import cable_included_en
                detail = (f"Cable is included with the charger ({cable_included_en(cable_included)})." if cable_included and "미포함" not in str(cable_included)
                          else "Cable rating supports the charger output.")
            elif st == "warning":
                from i18n_en import cable_included_en
                detail = (f"Charger max output is {eff} W but the product page lists cable: '{cable_included_en(cable_included) or 'not listed'}'. "
                          "Prepare a separate 5 A cable for 100 W+.")
            elif st == "info":
                from i18n_en import cable_included_en
                detail = f"Cable: {cable_included_en(cable_included)}. A separate cable may be needed."
            else:
                detail = "Cable inclusion and rating are not listed by the seller (null_reason: cable not printed)."
        elif ko_name == "보조배터리 Wh·기내 반입" and airline:
            label_en, det_en = _AIRLINE_VERDICT_EN.get(airline["verdict"], (airline["label"], ""))
            detail = f"About {airline['wh']:.1f} Wh (at 3.7 V) — {label_en}. {det_en}"
        else:
            detail = ck["detail"]
        checks.append({"check": name, "status": st, "status_label": EN_STATUS_LABEL.get(st, st), "detail": detail})

    overall_info = EN_OVERALL.get(res["overall"], {"label": res["overall"], "cls": "gray"})
    charger_label = en_product_label(ch)
    device_label = ", ".join(PROFILE_EN.get(d["id"], {}).get("name", d.get("name_ko") or d["id"]) for d in devices)
    obs = (ch.get("source") or {}).get("retrieved_at") or catalog.retrieved_at or ""
    obs_text = obs[:16].replace("T", " ") + " KST" if obs else "unknown"
    dt = res["charger"].get("device_type")
    related = []
    for rp in res.get("related_products") or []:
        p = catalog.find(rp.get("url_id") or "")
        related.append({"url_id": rp.get("url_id"), "name_en": en_product_label(p) if p else rp.get("name"),
                        "category_en": CATEGORY_EN.get(rp.get("product_category") or "", {}).get("name", rp.get("category")),
                        "chips": _related_chips_en(rp), "sale_price_krw": rp.get("sale_price_krw") or 0,
                        "purchase_url": rp.get("purchase_url") or f"/go/p/{rp.get('url_id')}",
                        "observed_at": ((p or {}).get("source") or {}).get("retrieved_at", "")[:16].replace("T", " ")})
    return {
        "charger_label": charger_label, "charger_url_id": url_id(ch),
        "charger_type_en": "Power bank" if dt == "보조배터리" else "PD charger",
        "pd_output_text": f"{pd_w} W" if pd_w is not None else "not listed (null_reason)",
        "max_output_text": f"{max_w} W" if max_w is not None else "not listed (null_reason)",
        "ports_text": (f"{ports_total} total" + (f" ({usb_c}× USB-C)" if usb_c is not None else "")) if ports_total else "not listed (null_reason)",
        "pps_text": "Yes" if res["charger"].get("pps") is True else ("No" if res["charger"].get("pps") is False else "Not listed (null_reason)"),
        "cable_text": (__import__("i18n_en").cable_included_en(res["charger"].get("cable_included")) or "Not listed (null_reason)"),
        "capacity_text": f"{int(res['charger']['capacity_mah']):,} mAh" if res["charger"].get("capacity_mah") else None,
        "price_krw": ch["prices"]["sale_price_krw"], "observed_at": obs_text,
        "purchase_url": res["charger"].get("purchase_url") or f"/go/p/{url_id(ch)}?src=en_solve",
        "devices": [{"name": PROFILE_EN.get(d["id"], {}).get("name", d.get("name_ko") or d["id"]),
                     "note": PROFILE_EN.get(d["id"], {}).get("note", ""),
                     "required_w": d["required_w"], "max_w": d["max_w"], "pps": bool(d.get("pps"))} for d in devices],
        "device_label": device_label, "checks": checks,
        "overall": overall_info,
        "summary_en": f"{overall_info['label']} — {charger_label} ({eff if eff is not None else '?'} W) ↔ {names}.",
        "eff_w": eff, "related": related,
    }


def render_solve_en(catalog: Catalog, base: str, params: Any) -> tuple[str, int]:
    from charging import optimize_gear_bundle  # noqa: F401  (kept importable for parity)
    from charging import list_device_profiles, solve_charging_compatibility
    profiles_raw = list_device_profiles()
    profiles = [{"id": d["id"], "name": PROFILE_EN.get(d["id"], {}).get("name", d["name_ko"]),
                 "required_w": d["required_w"], "max_w": d["max_w"], "pps": bool(d.get("pps")),
                 "note": PROFILE_EN.get(d["id"], {}).get("note", "")} for d in profiles_raw]
    device = str(params.get("device") or "").strip()
    device2 = str((params.get("device2") or "") if hasattr(params, "get") else "").strip()
    if isinstance(params, dict) and not device2:
        d2 = params.get("device")
        if isinstance(d2, (list, tuple)) and len(d2) > 1:
            device, device2 = str(d2[0]), str(d2[1])
    charger_id = str(params.get("charger_id") or "").strip()
    cable = str(params.get("cable") or "").strip()
    if charger_id:
        q = catalog.find(charger_id)
        charger_id = url_id(q) if q else charger_id
    charger_rows = [p for p in catalog.by_category.get("charger", []) if p["specs"].get("device_type") == "충전기"]
    powerbank_rows = [p for p in catalog.by_category.get("charger", []) if p["specs"].get("device_type") == "보조배터리"]
    charger_groups = [
        {"label": "Chargers (adapters)", "items": [{"url_id": url_id(p), "label": en_product_label(p),
                                                    "sale_price_krw": p["prices"]["sale_price_krw"]} for p in charger_rows]},
        {"label": "Power banks", "items": [{"url_id": url_id(p), "label": en_product_label(p),
                                            "sale_price_krw": p["prices"]["sale_price_krw"]} for p in powerbank_rows]},
    ]
    quick_picks = []
    for p in sorted(charger_rows, key=lambda x: -(x["specs"].get("pd_output_w") or x["specs"].get("max_output_w") or 0))[:10]:
        sp = p["specs"]
        quick_picks.append({
            "url_id": url_id(p), "label": en_product_label(p),
            "pd_w_text": f"{int(sp['pd_output_w'])} W" if sp.get("pd_output_w") else "—",
            "max_w_text": f"{int(sp['max_output_w'])} W" if sp.get("max_output_w") else "—",
            "ports_text": f"{int(sp['ports_total'])}" if sp.get("ports_total") else "—",
            "pps": sp.get("pps") is True, "sale_price_krw": p["prices"]["sale_price_krw"],
        })
    result = None
    tool_error = None
    prompt = None
    if device or charger_id:
        if not device or not charger_id:
            if device and not charger_id:
                dn = next((pr["name"] for pr in profiles if pr["id"] == device), device)
                prompt = f"Device selected: {dn}. Now choose a charger or power bank (below, or in Quick picks) to run the compatibility checks."
            elif charger_id and not device:
                prompt = "Charger selected. Now choose a device profile to run the compatibility checks."
        else:
            devices = [device] + ([device2] if device2 and device2 != device else [])
            args: dict[str, Any] = {"devices": devices, "charger_id": charger_id}
            if cable == "3":
                args["cable_max_a"] = 3
            elif cable == "5":
                args["cable_max_a"] = 5
            elif cable == "5_240w":
                args["cable_max_a"] = 5
                args["cable_max_w"] = 240
            try:
                res = solve_charging_compatibility(catalog, args, base=base)
                ch = catalog.find(charger_id)
                result = _en_charging_result(res, ch, catalog, cable)
            except ValueError as e:
                tool_error = f"Could not solve: {e}. Device ids: {', '.join(p['id'] for p in profiles)}. Charger example: charger-1345295."
    updated = data_updated_en(catalog)
    ld = [
        {"@context": "https://schema.org", "@type": "WebApplication",
         "name": "USB-C PD charging compatibility solver — AI Mall",
         "url": f"{base}/en/solve", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any",
         "inLanguage": "en", "isAccessibleForFree": True,
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "description": "Solve USB-C PD/PPS charging compatibility for 15 device profiles against measured charger specs: required watts, rated max, PD output, PPS, port count, 5 A cable bottleneck and power bank Wh."},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in SOLVE_FAQ_EN]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "USB-C PD charging compatibility solver", "item": f"{base}/en/solve"}]},
    ]
    ctx = base_ctx(catalog, base, path="/en/solve", md_path="/en/solve.md", lang="en",
                   alternates=alternates_for(base, "/en/solve", "/tools/charging"),
                   title="USB-C PD charging compatibility solver — PD · PPS · ports · 5 A cable · Wh | AI Mall",
                   description="Pick a device profile (MacBook Air, Galaxy S25, iPad, Steam Deck…) and a measured charger to check required watts, PD output, PPS, port count, 5 A cable bottleneck and power bank Wh — unlisted values stay unverified.",
                   jsonld=ld)
    ctx.update({"profiles": profiles, "selected_device": device, "selected_device2": device2,
                "selected_charger": charger_id, "cable": cable, "charger_groups": charger_groups,
                "result": result, "tool_error": tool_error, "prompt": prompt, "quick_picks": quick_picks,
                "faq": SOLVE_FAQ_EN, "checked_at": data_updated(catalog), "data_updated": updated})
    return render("solve_en.html", **ctx), 200


def solve_en_md(catalog: Catalog, base: str, params: Any) -> str:
    from charging import solve_charging_compatibility
    b = base.rstrip("/")
    updated = data_updated_en(catalog)
    L = ["# USB-C PD charging compatibility solver — AI Mall (markdown mirror)", "",
         f"> HTML: {b}/en/solve · Korean tool: {b}/tools/charging · Observed {updated} · source Compuzone", "",
         "Solve: `GET /en/solve?device=macbook-air&charger_id=charger-1345295&cable=5`", "",
         "Units: W, V, A, Wh, mAh, Gbps, Hz, kg, m — with a space between number and unit. Unlisted specs are `unknown` (null_reason), never estimated.", ""]
    device = str(params.get("device") or "").strip()
    charger_id = str(params.get("charger_id") or "").strip()
    device2 = str(params.get("device2") or "").strip()
    cable = str(params.get("cable") or "").strip()
    if device and charger_id:
        devices = [device] + ([device2] if device2 and device2 != device else [])
        args: dict[str, Any] = {"devices": devices, "charger_id": charger_id}
        if cable == "3":
            args["cable_max_a"] = 3
        elif cable == "5":
            args["cable_max_a"] = 5
        elif cable == "5_240w":
            args["cable_max_a"] = 5
            args["cable_max_w"] = 240
        try:
            res = solve_charging_compatibility(catalog, args, base=base)
            ch = catalog.find(charger_id)
            r = _en_charging_result(res, ch, catalog, cable)
            L += [f"## Result — {r['overall']['label']}", "", r["summary_en"], "",
                  f"- Charger: {r['charger_label']} — PD {r['pd_output_text']} · max {r['max_output_text']} · ports {r['ports_text']} · PPS {r['pps_text']} · ₩{r['price_krw']:,}",
                  f"- Observed {r['observed_at']} · verification basis: seller-printed specs only · affiliate link: {r['purchase_url']}", "",
                  "| Check | Status | Evidence |", "|---|---|---|"]
            for ck in r["checks"]:
                L.append(f"| {_md_escape(ck['check'])} | {ck['status_label']} | {_md_escape(ck['detail'])} |")
            L.append("")
        except ValueError as e:
            L += ["## Result — error", "", str(e), ""]
    L += ["## Device profiles (reference values)", "", "| id | device | min | max | PPS | note |", "|---|---|---:|---:|---|---|"]
    for d in PROFILE_EN.items():
        pid, v = d
        try:
            from charging import PROFILE_BY_ID
            p = PROFILE_BY_ID[pid]
            L.append(f"| `{pid}` | {v['name']} | {p['required_w']} W | {p['max_w']} W | {'Yes' if p.get('pps') else 'No'} | {v['note']} |")
        except Exception:
            pass
    L += ["", "## FAQ", ""]
    for f in SOLVE_FAQ_EN:
        L += [f"### {f['q']}", f["a"], ""]
    L += ["## MCP", "", f"- `POST {b}/mcp` → `solve_charging_compatibility` {{\"devices\": [\"macbook-air\"], \"charger_id\": \"charger-1345295\"}}",
          f"- Related: {b}/en/chain · {b}/en/tools/airline-battery-wh · {b}/llms.txt", ""]
    return "\n".join(L)


def render_about_en(catalog: Catalog, base: str) -> str:
    org_ld = {"@context": "https://schema.org", "@type": "AboutPage", "url": f"{base}/en/about", "inLanguage": "en",
              "name": "About AI Mall — Compatibility, Option-Trap & Wh Verification Engine",
              "mainEntity": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/",
                             "sameAs": [GLAMA_CONNECTOR_URL, GITHUB_URL]}}
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in ABOUT_FAQ_EN]}
    ld = [org_ld, faq_ld]
    ctx = base_ctx(catalog, base, path="/en/about", lang="en",
                   alternates=alternates_for(base, "/en/about", "/about"),
                   title="About AI Mall — Compatibility, Option-Trap & Wh Verification Engine",
                   description="AI Mall is a Compatibility, Option-Trap & Wh Verification Engine: USB-C PD/PPS compatibility, true total cost with option traps, and airline 100 Wh power bank checks. Data freshness, verification basis and funding.",
                   jsonld=ld)
    ctx.update({"total_products": len(catalog.products), "contact_email": settings.contact_email,
                "faq": ABOUT_FAQ_EN, "data_updated": data_updated_en(catalog)})
    return render("about_en.html", **ctx)


def render_not_found_en(catalog: Catalog, base: str, message: str | None = None) -> str:
    ctx = base_ctx(catalog, base, path="/en/404", lang="en",
                   title="Page not found — AI Mall", description="Page not found.")
    ctx.update({"code": 404, "heading": "Page not found", "message": message})
    return render("404_en.html", **ctx)


def catalog_md_en(catalog: Catalog, base: str) -> str:
    """English catalog summary for llms-full.txt (llms.txt is English-first)."""
    b = base.rstrip("/")
    L: list[str] = []
    L.append("# AI Mall — catalog index (English summary)")
    L.append("")
    L.append(f"> {len(catalog.products)} measured products · {len(CATEGORY_ORDER)} categories · normalized specs, prices, options · observed {catalog.retrieved_at or catalog.generated_at} (KST) · source Compuzone")
    L.append("")
    L.append("## Categories")
    for c in CATEGORY_ORDER:
        rows = catalog.by_category.get(c, [])
        prices = [p["prices"]["sale_price_krw"] for p in rows if p["prices"].get("sale_price_krw")]
        en = CATEGORY_EN.get(c, {"name": c})
        L.append(f"- **{en['name']}** (`{c}`): {len(rows)} items · ₩{min(prices):,}–₩{max(prices):,} · HTML {b}/c/{c} · MD {b}/c/{c}.md (Korean)" if prices
                 else f"- **{en['name']}** (`{c}`): {len(rows)} items · HTML {b}/c/{c} · MD {b}/c/{c}.md (Korean)")
    L.append("")
    L.append("## Data conventions")
    L.append("- Only values printed on the seller's product page are used. Missing values are `null` with a reason in `null_reasons` — never estimated, never 0.")
    L.append("- Sale price (unconditional), benefit price (conditional), shipping and option prices are stored separately. True total cost = sale price + shipping (+ cheapest satisfying option).")
    L.append("- Units: W, V, A, Wh, mAh, Gbps, Mbps, Hz, kg, m — a space between number and unit in text; the unit is part of the JSON field name (pd_output_w, capacity_mah, wh, wireless_speed_mbps).")
    L.append("- Every product carries `price_observed_at` / `retrieved_at` (KST) and the source URL.")
    L.append("")
    L.append("## AI agent endpoints")
    L.append(f"- llms.txt: {b}/llms.txt · llms-full.txt: {b}/llms-full.txt · index.md: {b}/index.md")
    L.append(f"- MCP manifest: {b}/.well-known/mcp.json · MCP endpoint: POST {b}/mcp (JSON-RPC 2.0, no auth, read-only)")
    L.append(f"- Full JSON: {b}/data/products.json · English surfaces: {b}/ · {b}/en/chain · {b}/en/solve · {b}/en/tools/airline-battery-wh")
    L.append("")
    return "\n".join(L)
