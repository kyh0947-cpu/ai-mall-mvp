"""AI Mall — MCP 응답 English mirror (Day 7, v0.7.0).

모든 MCP 툴 응답(JSON-RPC `tools/call` 의 structuredContent·text)에 대해
한국어 문자열마다 같은 객체 안에 `*_en` 형제 필드(문자열은 `<key>_en`,
문자열 배열은 `<key>_en` 배열)를 붙인다.

- 한국어 원본 필드·enum·숫자 필드는 그대로 둔다(기존 클라이언트·테스트 호환).
- 해외 AI 클라이언트는 `*_en` 필드만 읽어도 응답을 100% 영어로 이해할 수 있다.
- 상품명은 카탈로그의 영문 표시명(en_product_label), 브랜드는 brand_en,
  기기 프로파일·카테고리·시나리오는 i18n_en 의 영문 표를 재사용한다.
- 문구 번역은 mcp_en_phrases.EXACT(고정 문구) + RULES(수치·패턴) + 이 파일의
  동적 문장 규칙(_DYNAMIC_RULES) 순으로 시도한다. 번역을 못 찾은 한국어
  문자열은 그대로 두고 `UNTRANSLATED` 에 기록한다(진단·테스트용).
"""

from __future__ import annotations

import re
from typing import Any

import mcp_en_phrases as P
from mcp_en_phrases import EXACT, KO_RE
from mcp_en_extra import EXTRA_EXACT, KW_EN

# 제약조건·용도·체크·체인 보충 사전을 합친다(같은 키가 있으면 보충 사전이 우선)
EXACT.update(EXTRA_EXACT)

_RETAILER_EN = {"컴퓨존": "Compuzone", "쿠팡": "Coupang", "네이버": "Naver", "11번가": "11st",
                 "G마켓": "Gmarket", "옥션": "Auction", "다나와": "Danawa", "에누리": "Enuri"}


def _retailer(name: str) -> str:
    return _RETAILER_EN.get((name or "").strip(), (name or "").strip())

UNTRANSLATED: list[str] = []

# mcp_en_phrases.RULES 의 정규식 문자열을 미리 컴파일
_RULES_COMPILED: list[tuple[re.Pattern, Any]] = [(re.compile(p) if isinstance(p, str) else p, r) for p, r in P.RULES]


# ---------------------------------------------------------------------------
# 컨텍스트 맵 (카탈로그·i18n_en 재사용)
# ---------------------------------------------------------------------------
_MAPS: dict[str, Any] = {}


def _maps(catalog: Any = None) -> dict[str, Any]:
    if _MAPS:
        return _MAPS
    try:
        from i18n_en import BRAND_EN, CATEGORY_EN, PRODUCT_EN, PROFILE_EN, SCENARIO_EN, brand_en, en_product_label
    except Exception:  # pragma: no cover
        BRAND_EN, CATEGORY_EN, PRODUCT_EN, PROFILE_EN, SCENARIO_EN = {}, {}, {}, {}, {}
        brand_en = lambda b: str(b or "")  # noqa: E731
        en_product_label = lambda p: str(p.get("name_ko") or "")  # noqa: E731
    prod_name: dict[str, str] = {}
    brand_all: set[str] = set()
    cat_name: dict[str, str] = {}
    try:
        if catalog is None:
            from schema import load_catalog
            catalog = load_catalog()
        for p in catalog.products:
            prod_name[p["name_ko"]] = en_product_label(p)
            if p.get("brand"):
                brand_all.add(p["brand"])
    except Exception:
        pass
    try:
        from charging import DEVICE_PROFILES
        prof_name = {d["name_ko"]: PROFILE_EN[d["id"]]["name"] for d in DEVICE_PROFILES if d["id"] in PROFILE_EN}
        prof_note = {d["note"]: PROFILE_EN[d["id"]]["note"] for d in DEVICE_PROFILES if d["id"] in PROFILE_EN}
    except Exception:
        prof_name, prof_note = {}, {}
    try:
        from taxonomy import CATEGORIES
        for slug, meta in CATEGORIES.items():
            if slug in CATEGORY_EN:
                cat_name[meta["name_ko"]] = CATEGORY_EN[slug]["name"]
    except Exception:
        pass
    _MAPS.update({
        "PRODUCT_EN_RAW": PRODUCT_EN, "SCENARIO_EN": SCENARIO_EN, "CATEGORY_EN": CATEGORY_EN,
        "PROFILE_EN": PROFILE_EN, "brand_en": brand_en, "en_product_label": en_product_label,
        "prod_name": prod_name, "brand_all": brand_all, "cat_name": cat_name,
        "prof_name": prof_name, "prof_note": prof_note,
        "scen_name": {}, "scen_hook": {}, "scen_role": {}, "scen_role_key": {},
    })
    # 시나리오 목록 행(name·hook·components[].role) 매핑 — i18n_en.SCENARIO_EN 재사용
    try:
        from scenarios import list_scenarios
        for sc in list_scenarios(catalog):
            en = SCENARIO_EN.get(sc.get("slug"))
            if not en:
                continue
            if sc.get("name"):
                _MAPS["scen_name"][sc["name"]] = en.get("name") or sc["name"]
            if sc.get("hook"):
                _MAPS["scen_hook"][sc["hook"]] = en.get("hook") or sc["hook"]
            en_comps = en.get("components") or {}
            for c in sc.get("components") or []:
                e = en_comps.get(c.get("url_id")) or {}
                if c.get("role") and e.get("role"):
                    _MAPS["scen_role"][c["role"]] = e["role"]
                if c.get("role_key") and e.get("role"):
                    _MAPS["scen_role_key"][c["role_key"]] = e["role"]
    except Exception:
        pass
    return _MAPS


def reset_maps() -> None:
    _MAPS.clear()


# ---------------------------------------------------------------------------
# 동적 문장 규칙 (상세·이유·점수 설명 등)
# ---------------------------------------------------------------------------
def _sub(pattern: str, repl: Any) -> tuple[re.Pattern, Any]:
    return re.compile(pattern), repl


def _m(match: re.Match, group: int) -> str:
    return match.group(group)


_DYNAMIC_RULES: list[tuple[re.Pattern, Any]] = [
    # --- 점수·이유 (reasons[], why[], notes) ---
    _sub(r"^가격 대비 (\d+)점 — 카테고리 가격 범위 ([\d,]+)원~([\d,]+)원 내 위치$",
         lambda m: f"Value {m.group(1)} — within the category price range ₩{m.group(2)}–₩{m.group(3)}"),
    _sub(r"^가격 대비 (\d+)점 — 카테고리 최저가 수준$", lambda m: f"Value {m.group(1)} — among the cheapest in this category"),
    _sub(r"^(.+?) (\d+)점 — (.+)$", lambda m: f"{_metric_name(m.group(1))} {m.group(2)} — {_score_detail(m.group(3))}"),
    _sub(r"^출력 (\d+)W < 필요 (\d+)W$", r"Output \1 W < required \2 W"),
    _sub(r"^최대 속도 미달 \((\d+)W < (\d+)W\)$", r"Below max speed (\1 W < \2 W)"),
    _sub(r"^실총액 ([\d,]+)원 > 예산 ([\d,]+)원$", r"True total ₩\1 > budget ₩\2"),
    _sub(r"^필요 최대 (\d+)W 대비 출력 (\d+)W$", r"Output \1->\2 W measured".replace("Output \\1->\\2 W measured", "Output \\2 W vs required max \\1 W")),
    _sub(r"^필요 최대 (\d+)W 대비 출력 (\d+)W \(최대 속도 충전 가능\)$",
         lambda m: f"Output {m.group(2)} W vs required max {m.group(1)} W (max-speed charging possible)"),
    _sub(r"^확인 불가: (.+)$", lambda m: f"Unverified: {_score_detail(m.group(1))}"),
    _sub(r"^출력 과잉 가능$", "Possibly more power than needed"),
    _sub(r"^출력 충족$", "Output sufficient"),

    # --- verify_option_trap : 판매가/혜택가/숨김 가격 ---
    _sub(r"^판매가 ([\d,]+)원과 별개로 표시된 혜택가 ([\d,]+)원는 즉시 할인·회원 쿠폰·카드/앱 할인 등을 모두 적용해야 나오는 예상 금액입니다\. 조건: (.+)$",
         lambda m: f"The benefit price of ₩{m.group(2)} shown separately from the ₩{m.group(1)} sale price is an estimate that requires all instant discounts, member coupons and card/app discounts. Conditions: {_cond(m.group(3))}"),
    _sub(r"^표시된 혜택가 ([\d,]+)원는 회원·쿠폰·카드 조건부 가격입니다\. 실총액은 조건 없는 판매가 기준입니다\.$",
         lambda m: f"The shown benefit price of ₩{m.group(1)} is conditional (membership/coupons/card). The true total uses the unconditional sale price."),
    _sub(r"^HTML 에 표시되지 않는 값 ([\d,]+)원가 있으나 어떤 결제 조건인지 라벨이 없어 계산에서 제외했습니다\.$",
         lambda m: f"A price of ₩{m.group(1)} exists only as a hidden HTML value with no label for its payment condition, so it is excluded from the calculation."),
    _sub(r"^배송비 ([\d,]+)원 포함으로 계산했습니다\.$", lambda m: f"Calculated including ₩{m.group(1)} shipping."),
    _sub(r"^배송비 ([\d,]+)원\. *$", lambda m: f"Shipping ₩{m.group(1)}."),
    _sub(r"^기본 SKU는 FreeDOS 입니다\. 윈도우 포함 최저 옵션은 '(.+)' ([\d,]+)원 \(기본 대비 (-?[\d,]+)원\)\.$",
         lambda m: f"The base SKU is FreeDOS. The cheapest option with Windows is '{_opt_name(m.group(1))}' at ₩{m.group(2)} (vs base {m.group(3)} KRW)."),
    _sub(r"^현재 페이지 기본 SKU는 ([\d,]+)원이지만, 옵션 '(.+)'은 ([\d,]+)원 \(차이 ([\d,]+)원\)\. 구매 전 옵션 구성을 확인하세요\.$",
         lambda m: f"The page's base SKU is ₩{m.group(1)}, but option '{_opt_name(m.group(2))}' is ₩{m.group(3)} (difference ₩{m.group(4)}). Check the option configuration before buying."),
    _sub(r"^실제 결제 비용이 표시가와 크게 달라질 수 있는 함정 (\d+)건이 있습니다\.$",
         lambda m: f"{m.group(1)} trap(s) can make the actual payment differ significantly from the listed price."),
    _sub(r"^주의할 함정 (\d+)건이 있습니다\. 아래 실총액·옵션 구성을 확인하세요\.$",
         lambda m: f"{m.group(1)} caution trap(s) found. Check the true total and option configuration below."),
    _sub(r"^표시가와 실총액 구조에 특별한 함정이 발견되지 않았습니다\.$",
         "No special traps found in the listed price / true-total structure."),
    _sub(r"^'추가'는 기존 저장장치에 더하는 것, '교체'는 기존 저장장치를 없애고 바꾸는 것입니다\. 이름이 비슷해도 최종 용량이 다릅니다\. 예: (.+) vs (.+)\.$",
         lambda m: f"'Add' increases existing storage; 'replace' removes the existing drive and swaps it. Similar names can end at different capacities. Example: {_opt_name(m.group(1))} vs {_opt_name(m.group(2))}."),
    _sub(r"^옵션 중 '품절' 표시가 있는 것\((.+)\)은 고를 수 없습니다\.$",
         lambda m: f"Options marked 'sold out' ({_opt_name(m.group(1))}) cannot be selected."),
    _sub(r"^요건을 충족하는 옵션/구성이 없음$", "No option/configuration meets the requirements"),
    _sub(r"^미충족: (.+)$", lambda m: f"Not met: {_opt_name(m.group(1))}"),

    # --- 충전 솔버 checks ---
    _sub(r"^USB-C 포트 (\d+)개 \(총 (\d+)포트\)$", r"\1 USB-C port(s) (of \2 total)"),
    _sub(r"^USB-C 포트 (\d+)개$", r"\1 USB-C port(s)"),
    _sub(r"^충전기 PD/최대 출력 (\d+)W ≥ 필요 최대 (\d+)W — (.+)$",
         lambda m: f"Charger PD/max output {m.group(1)} W ≥ required max {m.group(2)} W — {_dev_list(m.group(3))}"),
    _sub(r"^충전기 총 최대 출력은 (\d+)W이지만 PD 출력은 (\d+)W로 표기되어 있습니다\. PD 기기 기준 필요 최대 (\d+)W — 한 포트에서 최대 출력이 나오지 않거나 부족할 수 있습니다\.$",
         lambda m: f"Total max output is {m.group(1)} W but PD output is {m.group(2)} W. For PD devices the required max is {m.group(3)} W — a single port may not deliver full output."),
    _sub(r"^충전기 출력 (\d+)W < 필요 최대 (\d+)W — 충전은 되지만 느리거나 전원 유지가 어려울 수 있습니다\.$",
         lambda m: f"Charger output {m.group(1)} W < required max {m.group(2)} W — charges, but slowly or may not sustain power."),
    _sub(r"^충전기 (\d+)W ≥ 기기 표기 최대 (\d+)W — 최대 속도 충전이 가능합니다\(케이블이 충분한 전류를 지원할 때\)\.$",
         lambda m: f"Charger {m.group(1)} W ≥ device-rated max {m.group(2)} W — max-speed charging possible (when the cable supports the current)."),
    _sub(r"^충전기 (\d+)W로 정상 충전은 가능하지만, 기기 표기 최대 (\d+)W보다 낮아 최대 속도는 나오지 않습니다\.$",
         lambda m: f"Charger {m.group(1)} W charges normally, but is below the device-rated max {m.group(2)} W, so it will not reach top speed."),
    _sub(r"^충전기 (\d+)W < 기기 표기 최대 (\d+)W\.$", r"Charger \1 W < device-rated max \2 W."),
    _sub(r"^기기 (\d+)대를 동시에 충전하려는데 충전기 총 포트 수가 표기되지 않았습니다\.$",
         lambda m: f"Charging {m.group(1)} devices at once but the charger's total port count is not stated."),
    _sub(r"^기기 (\d+)대, 총 (\d+)포트 — 포트 수는 충분합니다\.$", r"\1 devices, \2 ports total — enough ports."),
    _sub(r"^기기 (\d+)대인데 총 (\d+)포트로 부족합니다\.$", r"\1 devices but only \2 ports — not enough ports."),
    _sub(r"^케이블 정격 ([\d.]+)W가 충전기 (\d+)W보다 낮아 케이블이 병목이 됩니다\. 100W 충전에는 5A·20V\(또는 240W EPR\) 케이블이 필요합니다\.$",
         lambda m: f"Cable rating {m.group(1)} W is below charger {m.group(2)} W — the cable is the bottleneck. 100 W charging needs a 5 A · 20 V (or 240 W EPR) cable."),
    _sub(r"^케이블 정격\(([\d.]+)W\)이 충전기 출력\((\d+)W\)을 지원합니다\.$",
         lambda m: f"Cable rating ({m.group(1)} W) supports the charger output ({m.group(2)} W)."),
    _sub(r"^충전기 출력 표기가 없어 케이블 정격과의 관계를 확정할 수 없습니다\.$",
         "Charger output is not stated, so the relation to the cable rating cannot be confirmed."),
    _sub(r"^충전기에 케이블이 포함된 구성입니다\((.+)\)\.$", lambda m: f"The charger includes a cable ({_cable_incl(m.group(1))})."),
    _sub(r"^충전기 최대 출력이 (\d+)W인데 판매 페이지 표기는 '(.+)'입니다\. 100W 이상을 내리려면 5A 케이블을 별도로 준비해야 합니다\.$",
         lambda m: f"Charger max output is {m.group(1)} W but the seller page says '{_cable_incl(m.group(2))}'. To deliver 100 W+ you need a separate 5 A cable."),
    _sub(r"^케이블 구성: (.+)\. 별도 케이블이 필요할 수 있습니다\.$", lambda m: f"Cable configuration: {_cable_incl(m.group(1))}. A separate cable may be needed."),
    _sub(r"^약 ([\d.]+)Wh \(37V 기준\) — (.+)$", r"Approx. \1 Wh (at 3.7 V) — \2"),
    _sub(r"^(충전에 충분|조건부 충전\(아래 주의 확인\)|충전 곤란) — (.+) ↔ (.+)$",
         lambda m: f"{_overall_short(m.group(1))} — {_product_or_ko(m.group(2))} ↔ {_dev_names(m.group(3))}"),

    # --- 체인 ---
    _sub(r"^(.+) 완전체 조합$", lambda m: f"{_prof_or_ko(m.group(1))} — Complete kit"),
    _sub(r"^(.+) 최소 필수 조합$", lambda m: f"{_prof_or_ko(m.group(1))} — Essential kit"),
    _sub(r"^(.+) 최고 사양 조합$", lambda m: f"{_prof_or_ko(m.group(1))} — Premium kit"),
    _sub(r"^(.+) 조합$", lambda m: f"{_prof_or_ko(m.group(1))} kit"),

    # --- 체인 Negative Proof / 경고 ---
    _sub(r"^동시 충전 시 출력 분배 미확인$", "Per-port output split under simultaneous charging unverified"),
    _sub(r"^허브 HDMI는 기기 지원에 의존$", "Hub HDMI depends on device support"),
    _sub(r"^동봉 케이블의 정격은 별도 확인$", "Check the bundled cable rating separately"),
    _sub(r"^노트북 본체의 프리도스·옵션 함정$", "Laptop base FreeDOS / option trap"),
    _sub(r"^노트북·태블릿·폰 본체는 포함되지 않은 금액$", "Excludes the laptop/tablet/phone itself"),
    _sub(r"^단일 포트 충전기$", "Single-port charger"),
    _sub(r"^짧은 케이블 \(([\d.]+m)\)$", r"Short cable (\1)"),
    _sub(r"^15V 2\.6A PD가 필요$", "Needs 15 V 2.6 A PD"),
    _sub(r"^45W PD 기준$", "Based on 45 W PD"),
    _sub(r"^USB-C 충전은 보조·유지 전원$", "USB-C charging is secondary/maintenance power only"),
    _sub(r"^보조배터리를 '충전하는' 조합$", "A kit to recharge the power bank itself"),
    _sub(r"^소전력\(5W\) 충전$", "Low-power (5 W) charging"),
    _sub(r"^케이블 데이터 속도 미표기$", "Cable data rate not stated"),

    # --- 번들 optimizer why[] · warnings[] ---
    _sub(r"^PPS 지원$", "PPS supported"),
    _sub(r"^일체형\(케이블 포함\)$", "Built-in cable"),
    _sub(r"^보조배터리 ([\d.]+)Wh — (.+)$", lambda m: f"Power bank {m.group(1)} Wh — {m.group(2)}"),
    _sub(r"^보조배터리 요건$", "Power bank requirement"),
    _sub(r"^실총액 ([\d,]+)원 > 예산 ([\d,]+)원$", r"True total ₩\1 > budget ₩\2"),

    # --- 연결/영상 호환성 (check_compatibility) ---
    _sub(r"^노트북의 단자 정보가 판매 페이지에 표기되지 않아 연결 가능 여부를 확정할 수 없습니다\.$",
         "The laptop's port list is not printed on the seller page, so compatibility cannot be confirmed."),
    _sub(r"^모니터의 입력 단자 정보가 표기되지 않았습니다\.$", "The monitor's input ports are not stated."),
    _sub(r"^연결 가능한 공통 영상 단자가 없습니다\. 노트북 단자 (.+) vs 모니터 입력 (.+)\.$",
         lambda m: f"No common video port. Laptop ports {m.group(1)} vs monitor inputs {m.group(2)}."),
    _sub(r"^공통 사용 가능 단자: (.+) · 모니터 입력 (.+)$",
         lambda m: f"Common usable ports: {m.group(1)} · monitor inputs {m.group(2)}"),
    _sub(r"^모니터가 (\d+)Hz지만 노트북은 내장그래픽입니다\. 데스크톱·영상에는 충분하나 고프레임 게임에서는 주사율을 충분히 활용하기 어렵습니다\.$",
         lambda m: f"The monitor is {m.group(1)} Hz but the laptop has integrated graphics. Fine for desktop and video, but high-frame gaming cannot fully use the refresh rate."),
    _sub(r"^모니터 USB-C는 최대 (\d+)W PD 출력이 표기되어 있으나, (.+)가 USB-C PD 충전을 지원하는지 표기가 없습니다\.$",
         lambda m: f"The monitor USB-C lists up to {m.group(1)} W PD output, but there is no statement whether {m.group(2)} supports USB-C PD charging."),
    _sub(r"^모니터 USB-C가 최대 (\d+)W를 공급합니다 — (.+)의 USB-C PD 충전과 함께 쓰면 케이블 1개로 영상\+충전이 가능합니다\.$",
         lambda m: f"Monitor USB-C supplies up to {m.group(1)} W — with {m.group(2)} USB-C PD charging, one cable carries video + power."),
    _sub(r"^모니터 USB-C PD 출력은 최대 (\d+)W입니다\. 소형 (.+)에는 충전되지만 고성능/게이밍 노트북에는 상시 충전이 부족할 수 있습니다\.$",
         lambda m: f"Monitor USB-C PD output is up to {m.group(1)} W. Enough for a compact {m.group(2)}, but may not sustain high-performance/gaming laptops."),
    _sub(r"^모니터 USB-C의 PD 충전 출력\(W\)이 표기되지 않았고 (.+)의 USB-C PD 지원 여부도 표기되지 않아, 충전 가능 여부를 확정할 수 없습니다\.$",
         lambda m: f"The monitor's USB-C PD output (W) and {m.group(1)}'s USB-C PD support are not stated, so charging cannot be confirmed."),
    _sub(r"^(.+)는 USB-C PD 전원 입력을 지원하지 않는 것으로 표기되어 있어, 모니터 USB-C로는 전원 공급이 안 되고 영상/데이터만 가능합니다\.$",
         lambda m: f"{m.group(1)} is listed as not supporting USB-C PD power input; monitor USB-C gives video/data only, no power."),
    _sub(r"^모니터에 USB-C 단자가 있으나 충전 출력\(PD W\) 표기가 없습니다\. 영상/데이터 전용일 수 있어 충전은 보조 USB-C 어댑터로 확인하세요\.$",
         "The monitor has a USB-C port but no PD W output rating. It may be data/video only — confirm charging with a separate USB-C adapter."),
    _sub(r"^미니PC가 베어본\(RAM·저장장치·OS 미포함\)입니다\. 모니터와 연결해도 RAM·SSD·OS를 별도로 구매해야 동작합니다\.$",
         "The mini PC is barebone (no RAM, storage or OS). Even connected to a monitor, you must buy RAM, SSD and OS separately."),
    _sub(r"^노트북 외장그래픽\((.+)\)과 모니터 (\d+)Hz 조합으로 고주사율 출력이 가능합니다\.$",
         lambda m: f"Laptop dedicated graphics ({m.group(1)}) with a {m.group(2)} Hz monitor can drive high refresh rate output."),
    _sub(r"^노트북이 외장그래픽 모델\((.+)\)인데 충전기는 최대 (\d+)W입니다\. 고부하 게임·작업 시 출력이 부족해 별도 전용 어댑터가 필요할 수 있습니다\.$",
         lambda m: f"The laptop is a dedicated-graphics model ({m.group(1)}) but the charger is max {m.group(2)} W. Under heavy gaming/workloads it may be short — a dedicated adapter may be needed."),
    _sub(r"^충전기 최대 (\d+)W ≥ 태블릿 표기 고속충전 (\d+)W — 고속충전 가능합니다\.$",
         lambda m: f"Charger max {m.group(1)} W ≥ tablet-rated fast charge {m.group(2)} W — fast charging possible."),
    _sub(r"^충전기 최대 (\d+)W < 태블릿 표기 고속충전 (\d+)W — 충전은 되지만 최대 속도보다 느립니다\.$",
         lambda m: f"Charger max {m.group(1)} W < tablet-rated fast charge {m.group(2)} W — charges, but slower than max speed."),
    _sub(r"^충전기 최대 (\d+)W — USB-C PD 노트북 충전에 충분한 출력입니다\(45W 이상\)\.$",
         lambda m: f"Charger max {m.group(1)} W — enough for USB-C PD laptop charging (45 W or more)."),
    _sub(r"^충전기 최대 (\d+)W — 45W 미만이라 대부분의 노트북 상시 충전에는 부족합니다\.$",
         lambda m: f"Charger max {m.group(1)} W — below 45 W, not enough to sustain most laptops."),
    _sub(r"^충전기 최대 (\d+)W\. 태블릿의 고속충전 요구 출력이 판매 페이지에 표기되지 않아 충족 여부는 확인 불가입니다\.$",
         lambda m: f"Charger max {m.group(1)} W. The tablet's fast-charge requirement is not stated, so it cannot be confirmed."),
    _sub(r"^충전기의 출력\(PD W\)이 표기되지 않았습니다\.$", "The charger's output (PD W) is not stated."),
    _sub(r"^충전기의 출력\(PD W\)이 표기되지 않아 태블릿의 고속충전 충족 여부를 확인할 수 없습니다\.$",
         "The charger's output (PD W) is not stated, so tablet fast-charge compliance cannot be verified."),
    _sub(r"^(.+)는 USB-C PD 충전 미지원으로 표기되어 이 충전기로 충전할 수 없습니다\.$",
         lambda m: f"{m.group(1)} is listed as not supporting USB-C PD charging, so this charger cannot charge it."),
    _sub(r"^(.+)의 USB-C PD 충전 지원 여부가 판매 페이지에 표기되지 않아 확정할 수 없습니다\. 충전기 최대 (\d+)W입니다\.$",
         lambda m: f"{m.group(1)}'s USB-C PD support is not stated, so it cannot be confirmed. Charger max {m.group(2)} W."),
    _sub(r"^(.+)의 USB-A/C 포트에 꽂아 사용합니다\. 2\.4GHz 무선 수신용 USB 동글은 (.+)의 USB 포트\((.+)\)에 연결합니다\.$",
         lambda m: f"Plug it into {m.group(1)}'s USB-A/C port. The 2.4 GHz receiver dongle goes into {m.group(2)}'s USB port ({m.group(3)})."),
    _sub(r"^(.+)의 USB 포트\((.+)\)에 연결합니다\.$", lambda m: f"Connect to {m.group(1)}'s USB port ({m.group(2)})."),
    _sub(r"^2\.4GHz 무선 수신용 USB 동글은 (.+)의 USB-A/C 포트에 꽂아 사용합니다\.$",
         lambda m: f"The 2.4 GHz USB receiver dongle plugs into {m.group(1)}'s USB-A/C port."),
    _sub(r"^노트북/미니PC 페이지에 블루투스 표기가 확인됩니다\.$", "The laptop/mini PC page states Bluetooth support."),
    _sub(r"^노트북/미니PC의 블루투스 지원 표기가 확인되지 않습니다 — USB 동글/유선 연결을 사용하세요\.$",
         "No Bluetooth support statement on the laptop/mini PC page — use a USB dongle or wired connection."),
    _sub(r"^호스트 블루투스 표기 확인됨\.$", "Host Bluetooth support confirmed."),
    _sub(r"^호스트의 블루투스 지원 표기가 확인되지 않음\.$", "Host Bluetooth support not confirmed."),
    _sub(r"^3\.5mm 유선 헤드셋입니다\. 노트북/미니PC의 3\.5mm 오디오 단자 유무는 판매 페이지 키워드에 표기되지 않아 호스트 측 단자를 확인해야 합니다\.$",
         "This is a 3.5 mm wired headset. Whether the laptop/mini PC has a 3.5 mm audio jack is not stated — check the host's ports."),
    _sub(r"^공유기 (.+)는 노트북의 Wi-Fi 5/6/6E 어댑터와 하위 호환이 됩니다\. 노트북 Wi-Fi 규격 자체는 판매 페이지 정규 스펙에 없어 최고 속도 보장은 확인 불가입니다\.$",
         lambda m: f"Router {m.group(1)} is backward compatible with laptop Wi-Fi 5/6/6E adapters. The laptop's own Wi-Fi spec is not in the seller's spec table, so top speed cannot be guaranteed."),
    _sub(r"^(.+)와 (.+) 조합은 직접적인 전기·단자 호환 제약이 없는 품목입니다\. 개별 스펙과 요구사항을 확인하세요\.$",
         lambda m: f"{m.group(1)} and {m.group(2)} have no direct electrical/port compatibility constraints. Check individual specs and requirements."),
    _sub(r"^공유기 유선 최대 속도가 표기되지 않았습니다\.$", "The router's max wired speed is not stated."),
    _sub(r"^공유기 유선 최대 (\d+)Mbps ≥ 회선 (\d+)Mbps — 유선 구간 병목 없음\.$",
         lambda m: f"Router max wired {m.group(1)} Mbps ≥ line {m.group(2)} Mbps — no wired bottleneck."),
    _sub(r"^공유기 유선 최대 (\d+)Mbps < 회선 (\d+)Mbps — 회선 속도를 다 쓰지 못합니다\. 2\.5G WAN/LAN 모델을 고려하세요\.$",
         lambda m: f"Router max wired {m.group(1)} Mbps < line {m.group(2)} Mbps — you cannot use the full line speed. Consider a 2.5 G WAN/LAN model."),
    _sub(r"^LAN 포트 수가 표기되지 않았습니다\.$", "The LAN port count is not stated."),
    _sub(r"^(\d+)포트 ≥ 유선 기기 (\d+)대\.$", lambda m: f"{m.group(1)} ports ≥ {m.group(2)} wired devices."),
    _sub(r"^(\d+)포트 < 유선 기기 (\d+)대 — 스위칭 허브가 필요합니다\.$",
         lambda m: f"{m.group(1)} ports < {m.group(2)} wired devices — a switching hub is needed."),
    _sub(r"^인터넷 속도\(internet_speed_mbps\)·유선 기기 수\(wired_devices\)를 함께 주면 회선 대응 여부와 LAN 포트 충분성을 판정합니다\. 현재 스펙: (.+), 유선 (.+)포트\.$",
         lambda m: f"Pass internet_speed_mbps and wired_devices to check line compatibility and LAN port sufficiency. Current specs: {m.group(1)}, {m.group(2)} wired ports."),
    _sub(r"^(.+) 단독 품목입니다\. 함께 쓰는 품목\(노트북·모니터·충전기 등\)이나 requirements를 함께 넘기면 호환성·요건을 판정합니다\.$",
         lambda m: f"{m.group(1)} is a standalone item. Pass companion items (laptop, monitor, charger etc.) or requirements to check compatibility and constraints."),
    _sub(r"^단일 상품에 requirements 제약조건을 적용한 평가입니다\.$",
         "Evaluation of a single product against the requirements constraints."),

    # --- 체인/시나리오 부가 문구 ---
    _sub(r"^(\d+)W 이상 어댑터로 일반 충전, (\d+)~(\d+)W로 더 빠른 충전$", r"\1 W+ adapter charges normally; \2–\3 W for faster charging"),
    _sub(r"^(.+) 완전체 조합 합계 ([\d,]+)원은 어떻게 계산한 건가요\?$", lambda m: f"How is the {m.group(1)} complete-kit total (₩{m.group(2)}) calculated?"),
    _sub(r"^(.+) 최소 필수 조합 합계 ([\d,]+)원은 어떻게 계산한 건가요\?$", lambda m: f"How is the {m.group(1)} essential-kit total (₩{m.group(2)}) calculated?"),

    # --- 체인·시나리오 요약/설명/FAQ ---
    _sub(r"^(.+?) 요구 최소 (\d+)W·최대 (\d+)W 기준 (.+?) 조합: (.+?) — 실총액 합계 ([\d,]+)원\. 호환성 판정과 빠진 부품 함정 경고 포함\.$",
         lambda m: f"{_prof_or_ko(m.group(1))} — {_kit_name(m.group(4))} (required min {m.group(2)} W · max {m.group(3)} W): {_parts(m.group(5))} — true total ₩{m.group(6)}. Includes compatibility verdict and missing-part trap warnings."),
    _sub(r"^(.+?) — (.+?) 조합 합계 ([\d,]+)원 \| AI 몰$",
         lambda m: f"{_prof_or_ko(m.group(1))} — {_parts(m.group(2))} kit total ₩{m.group(3)} | AI Mall"),
    _sub(r"^(.+?) (?:완전체 조합|최소 필수 조합|최고 사양 조합) 합계 ([\d,]+)원은 어떻게 계산한 건가요\?$",
         lambda m: f"How is the {_prof_or_ko(m.group(1))} kit total (₩{m.group(2)}) calculated?"),
    _sub(r"^(.+)\. 각 구성품의 조건 없는 판매가\(부가세 포함\)\+배송비\(실총액\)를 합산했고, 조건부 '혜택가'는 제외했습니다\. 가격은 (.+) 수집 시점 기준입니다\.$",
         lambda m: f"{_price_parts(m.group(1))}. Summed each component's unconditional sale price (VAT incl.) + shipping (true total); conditional benefit prices excluded. Prices as observed at {m.group(2)}."),
    _sub(r"^보조배터리 ([\d.]+)Wh — 항공사 승인 필요$", r"Power bank \1 Wh — airline approval required"),
    _sub(r"^보조배터리 ([\d.]+)Wh — 기내 반입 가능$", r"Power bank \1 Wh — carry-on allowed"),
    _sub(r"^([\d.]+)Wh\(3\.7V 환산\) — (.+)$", lambda m: f"{m.group(1)} Wh (at 3.7 V) — {m.group(2)}"),
    _sub(r"^PD 입력 ([\d.]+)W 표기 — 노트북에 실제 공급되는 W는 표기·분배표가 없어 추정하지 않습니다\.$",
         lambda m: f"PD input rated {m.group(1)} W — actual W delivered to the laptop is not stated and not estimated."),
    _sub(r"^표기: (.+) — 기기가 USB-C DP Alt Mode를 지원할 때 HDMI로 출력됩니다\.$",
         lambda m: f"Rated: {m.group(1)} — outputs HDMI when the device supports USB-C DP Alt Mode."),
    _sub(r"^해상도·주사율 표기가 없습니다\(추정하지 않음\)\.$", "No resolution/refresh-rate rating (not estimated)."),
    _sub(r"^PD 입력/패스스루 출력 표기가 없습니다\(추정하지 않음\)\.$", "No PD input/passthrough rating (not estimated)."),
    _sub(r"^([\d.]+)m — 모니터 받침대·암 바로 옆에 두는 경우에만 여유가 있습니다\. 책상 뒤로 돌리려면 1\.5m 케이블\((.+), ([\d,]+)원\)을 고르세요\.$",
         lambda m: f"{m.group(1)} m — enough only if placed right next to the monitor stand/arm. To route behind the desk, choose a 1.5 m cable ({m.group(2)}, ₩{m.group(3)})."),
]

_KIT_TYPES = {"완전체 조합": "Complete kit", "최소 필수 조합": "Essential kit", "최고 사양 조합": "Premium kit"}

# --- 2차 보충 규칙 (잔여 스펙 note·시나리오 문장·체인 예시) ---
_DYNAMIC_RULES.extend([
    _sub(r"^약 ([\d.]+)Wh \(3\.7V 기준\) — (.+?)\. (.+)$",
         lambda m: f"Approx. {m.group(1)} Wh (at 3.7 V) — {_t(m.group(2))}. {_t(m.group(3))}"),
    _sub(r"^약 ([\d.]+)Wh\(3\.7V 환산\) — (.+?)\.$",
         lambda m: f"Approx. {m.group(1)} Wh (at 3.7 V) — {_t(m.group(2))}."),
    _sub(r"^카테고리 가격 범위 ([\d,]+)원~([\d,]+)원 내 위치$", r"Within the category price range ₩\1–₩\2"),
    _sub(r"^카테고리 최저가 수준$", "At the category lowest price"),
    _sub(r"^최대 (\d+)DPI · 센서 (광학\(Optical\)|다크필드\(Darkfield\))$",
         lambda m: f"Max {m.group(1)} DPI · {_sensor_en(m.group(2))} sensor"),
    _sub(r"^이 충전기는 '(.+)' 구성입니다\. 동봉 케이블은 5A·E-Marker 정격 표기가 판매 페이지에 없는 경우가 많아, 100W 이상 출력에서는 정격이 확인된 5A 케이블을 함께 준비하세요\.$",
         lambda m: f"This charger includes a cable ('{_cable_incl(m.group(1))}'). Bundled cables often lack a 5 A · E-Marker rating on the seller page, so for 100 W+ output prepare a cable with a verified 5 A rating as well."),
    _sub(r"^CPU (.+) · RAM (\d+GB) · 저장장치 (.+) · (.+)$",
         lambda m: f"CPU {m.group(1)} · RAM {m.group(2)} · storage {m.group(3)} · {_graphics_en(m.group(4))}"),
    _sub(r"^RAM (\d+GB) · 저장장치 (.+)$", r"RAM \1 · storage \2"),
    _sub(r"^GaN (.+) (미포함|케이블 동봉)\(분리형\)$",
         lambda m: f"GaN {m.group(1)} " + ("not included" if m.group(2) == "미포함" else "cable included") + " (detachable)"),
    _sub(r"^정상 충전은 가능하지만 기기 표기 최대 (\d+)W보다 낮아 최대 속도 충전은 되지 않습니다\.$",
         lambda m: f"Charges normally, but below the device-rated max {m.group(1)} W, so top speed is not reached."),
    _sub(r"^(.+?) · ([\d.]+m)$", lambda m: f"{_t(m.group(1))} · {m.group(2)}"),
    _sub(r"^보조배터리 ([\d.]+)Wh — (.+)$", lambda m: f"Power bank {m.group(1)} Wh — {_t(m.group(2))}"),
    _sub(r"^실총액\(판매가\+배송비\) 최저: (.+) \(([\d,]+)원\)$",
         lambda m: f"Lowest true total (sale price + shipping): {_prof_or_ko(m.group(1))} (₩{m.group(2)})"),
    _sub(r"^'(.+)' 기준 추천 1순위: (.+) \((\d+(?:\.\d+)?)점\)$",
         lambda m: f"Top pick for '{_t(m.group(1))}': {_prof_or_ko(m.group(2))} ({m.group(3)} pts)"),
    _sub(r"^공통 사용 가능 단자: (.+?) \(노트북 단자 (.+) · 모니터 입력 (.+)\)\.$",
         lambda m: f"Common usable ports: {m.group(1)} (laptop ports {m.group(2)} · monitor inputs {m.group(3)})."),
    _sub(r"^LAN (\d+)포트 ≥ 유선 기기 (\d+)대\.$", r"\1 LAN ports ≥ \2 wired devices."),
    _sub(r"^LAN (\d+)포트 < 유선 기기 (\d+)대 — 스위칭 허브가 필요합니다\.$",
         r"\1 LAN ports < \2 wired devices — a switching hub is needed."),
    # --- 스펙 chip(칩) 문구 ---
    _sub(r"^(\d+)포트$", r"\1 ports"),
    _sub(r"^총 (\d+)포트$", r"\1 ports total"),
    _sub(r"^(\d+)밴드$", r"\1 bands"),
    _sub(r"^(\d+)인치$", r"\1 in"),
    _sub(r"^HDMI (\d+)개$", r"\1 HDMI"),
    _sub(r"^LAN (\d+)포트$", r"\1 LAN ports"),
    _sub(r"^PD/최대 (\d+)W$", r"PD/max \1 W"),
    _sub(r"^최대 (\d+)W$", r"Max \1 W"),
    _sub(r"^무선 ([\d,]+)Mbps$", r"Wireless \1 Mbps"),
    _sub(r"^유선 ([\d.]+G)$", r"Wired \1"),
    _sub(r"^약 ([\d.]+)Wh$", r"Approx. \1 Wh"),
    _sub(r"^듀얼 4K@60Hz$", "Dual 4K@60 Hz"),
    _sub(r"^(.+) 미표기$", lambda m: f"{_t(m.group(1))} not stated"),
    _sub(r"^(.+) 없음$", lambda m: f"No {_t(m.group(1))}"),
    _sub(r"^CPU (?:제조사|계열|모델) (.+)$",
         lambda m: {"제조사": "CPU maker", "계열": "CPU family", "모델": "CPU model"}[m.group(0).split()[1]] + f" {m.group(1)}"),
    _sub(r"^충전 (.+)$", r"Charging \1"),
    # --- 체인 loss_avoidance 문장(체인 상세) ---
    _sub(r"^조건부 '혜택가'를 빼고 조건 없는 판매가\+배송비\(실총액\)로 합산했습니다 — 결제 단계에서 금액이 오르는 함정을 미리 반영한 숫자입니다\.$",
         "Summed at unconditional sale price + shipping (true total), excluding conditional 'benefit prices' — reflects the checkout-price trap in advance."),
    _sub(r"^충전기만 사고 케이블을 빼먹으면 충전 자체가 안 됩니다 — 정격이 확인된 케이블\(([\d,]+)원\)까지 함께 담았습니다\.$",
         r"Buying only a charger and forgetting the cable means no charging at all — a cable with a verified rating (₩\1) is included."),
    _sub(r"^최저가만 좇다 출력이 부족한 충전기를 사면 기기 표기 최대 (\d+)W 대신 (\d+)W로 느려집니다 — '최소 (\d+)W 이상'을 확인하고 골랐습니다\.$",
         lambda m: f"Chasing the lowest price can get a charger short on output: {m.group(2)} W instead of the device-rated max {m.group(1)} W — we checked 'at least {m.group(3)} W' and picked accordingly."),
    _sub(r"^허브 하나로 HDMI·유선 LAN·USB 확장을 한 번에 — 노트북 포트가 부족해 어댑터를 따로 사는 지출을 막습니다\(([\d,]+)원\)\.$",
         r"One hub adds HDMI, Ethernet and USB expansion at once — avoids buying extra adapters for limited laptop ports (₩\1)."),
    _sub(r"^보조배터리를 빼고 나갔다가 현장에서 급하게 사면 비슷한 값을 내고 용량·출력은 더 낮을 수 있습니다\(([\d,]+)원\)\.$",
         r"Leaving the power bank behind and buying one on the spot can cost about the same for lower capacity/output (₩\1)."),
    _sub(r"^이 조합은 구성품 (\d+)종 합계 ([\d,]+)원 — 따로따로 최저가를 찾아 헤매는 시간과 배송비 중복을 줄이는 구성입니다\.$",
         r"This build totals ₩\2 for \1 components — saves the time of hunting lowest prices separately and avoids duplicate shipping."),
    _sub(r"^충전기에 케이블이 동봉된 구성이라 케이블을 따로 사는 지출을 없앴습니다\.$",
         "The charger includes a cable, so there is no separate cable cost."),
    _sub(r"^케이블 (.+?)를 아끼려다 3A·낮은 정격 케이블을 물리면 (\d+)W 충전기가 60W로 묶입니다 — 케이블 한 개로 충전기 출력을 끝까지 쓰는 구성입니다\.$",
         lambda m: f"Cheaping out on the cable ({m.group(1)}) with a 3 A/low-rated cable caps a {m.group(2)} W charger at 60 W — this build uses one cable to reach the charger's full output."),
    _sub(r"^기기 요구 최소 (\d+)W·표기 최대 (\d+)W를 기준으로 확인했으니, 출력 부족으로 다시 사는 일을 막습니다\.$",
         r"Checked against the device's required min \1 W and rated max \2 W — avoids buying again for lack of output."),
    _sub(r"^보조배터리 출력 (\d+)W < 기기 최대 (\d+)W\.$", r"Power bank output \1 W < device max \2 W."),
    _sub(r"^예산의 (\d+)%를 사용합니다\.$", r"Uses \1% of the budget."),
    _sub(r"^무게 ([\d.]+)g$", r"Weight \1 g"),
    _sub(r"^스위치 (mechanical|membrane)(?: · (.+))?$",
         lambda m: f"Switch {m.group(1)}" + (f" · {_t(m.group(2))}" if m.group(2) else "")),
    _sub(r"^(.+?) (완전체 조합|최소 필수 조합|최고 사양 조합) — (.+?) 조합 합계 ([\d,]+)원 \| AI 몰$",
         lambda m: f"{_prof_or_ko(m.group(1))} — {_KIT_TYPES[m.group(2)]}: {_parts(m.group(3))} total ₩{m.group(4)} | AI Mall"),
    _sub(r"^(.+?) \| AI 몰$", lambda m: f"{_t(m.group(1))} | AI Mall"),
    _sub(r"^(.+?) 요구 최소 (\d+)W·최대 (\d+)W 기준 (.+? 조합): (.+?) — 실총액 합계 ([\d,]+)원\. 호환성 판정과 빠진 부품 함정 경고 포함\.$",
         lambda m: f"{_prof_or_ko(m.group(1))} — {_kit_name(m.group(4))} (required min {m.group(2)} W · max {m.group(3)} W): {_parts(m.group(5))} — true total ₩{m.group(6)}. Includes compatibility verdict and missing-part trap warnings."),
    _sub(r"^(.+?) (완전체 조합|최소 필수 조합|최고 사양 조합) 합계 ([\d,]+)원은 어떻게 계산한 건가요\?$",
         lambda m: f"How is the {_prof_or_ko(m.group(1))} {_KIT_TYPES[m.group(2)].lower()} total (₩{m.group(3)}) calculated?"),
    _sub(r"^'추가'는 기존 저장장치에 더하는 것, '교체'는 기존 저장장치를 없애고 바꾸는 것입니다\. 이름이 비슷해도 최종 용량이 다릅니다\. 예: (.+) vs (.+)\.$",
         lambda m: f"'Add' increases existing storage; 'replace' removes the existing drive and swaps it. Similar names can end at different capacities. Example: {_opt_example(m.group(1))} vs {_opt_example(m.group(2))}."),
    _sub(r"^(.+?)\. (.+)$", lambda m: _composed_any(m.group(0))),
    _sub(r"^\[.+?\] .+$", lambda m: _bracket_text(m.group(0))),
])


def _t(s: str) -> str:
    """내부 조각 번역(EXACT·규칙) — 실패하면 원래 값."""
    s = s.strip()
    if s in EXACT:
        return EXACT[s]
    o = out_en(s)
    if o:
        return o
    o = _apply_dynamic(s)
    return o or s


def _graphics_en(s: str) -> str:
    m = re.match(r"^내장그래픽 (.+)$", s)
    if m:
        return f"integrated graphics {m.group(1)}"
    if s == "그래픽 정보 미표기(중립 45)":
        return "graphics not stated (neutral 45)"
    return _t(s)


def _opt_example(s: str) -> str:
    """'16GB RAM 추가(총 32GB)=2,053,000원' 같은 옵션 예시 조각."""
    if "=" not in s:
        return s
    name, price = s.rsplit("=", 1)
    en = translate_option_name(name.strip()) or name.strip()
    price_en = price.strip()
    if price_en.endswith("원"):
        price_en = "₩" + price_en[:-1]
    return f"{en}={price_en}"


def _sensor_en(v: str) -> str:
    return {"광학(Optical)": "Optical", "다크필드(Darkfield)": "Darkfield"}.get(v, v)


def _composed_any(s: str) -> str | None:
    """'<내용>. <고정 문구>' — 오른쪽부터 '. ' 경계를 찾아 꼬리가 EXACT 인 경우를 영문화."""
    idx = s.rfind(". ")
    while idx > 0:
        tail = s[idx + 2:]
        if tail in EXACT:
            head_en = _product_spans(s[:idx])
            if head_en:
                return f"{head_en}. {EXACT[tail]}"
        idx = s.rfind(". ", 0, idx)
    return None


def _product_spans(head: str) -> str | None:
    """문장 안의 카탈로그 상품명(한국어)을 영문 표시명으로 치환. 한글이 남으면 None."""
    maps = _maps()
    out = head
    for ko in sorted(maps["prod_name"], key=len, reverse=True):
        if len(ko) >= 8 and ko in out:
            out = out.replace(ko, maps["prod_name"][ko])
    if KO_RE.search(out):
        # 남은 조각(예: '10000mAh' 같은 수치는 한글 없음)이 한글이면 실패
        return None
    return out


def _composed(head: str, tail: str) -> str | None:
    """'<상품 목록>. <고정 문구>' 꼴을 영문화(예: 체인 FAQ 답변)."""
    if tail not in EXACT:
        return None
    h = head.strip()
    if ", " in h:
        items = [_product_or_ko(x.strip().split(". ")[0]) if False else _prod_list_item(x.strip()) for x in h.split(", ")]
        if any(KO_RE.search(x) for x in items):
            return None
        return f"{', '.join(items)}. {EXACT[tail]}"
    return None


def _prod_list_item(s: str) -> str:
    maps = _maps()
    if s in maps["prod_name"]:
        return maps["prod_name"][s]
    # '[+ C to C 케이블 포함]' 같은 꼬리표가 붙은 상품명 → 카탈로그 이름 긴 접두어로 매칭
    for ko, en in maps["prod_name"].items():
        if s.startswith(ko):
            return en + s[len(ko):].replace("케이블", "cable").replace("포함", "included")
    out = out_en(s) or _apply_dynamic(s)
    if out and not KO_RE.search(out):
        return out
    return _prof_or_ko(s)


def _bracket_text(s: str) -> str | None:
    """'[제목] 본문 [제목2] 본문2' 꼴 체인 Negative Proof 문장."""
    out = []
    rest = s.strip()
    while rest.startswith("["):
        end = rest.find("] ")
        if end < 0:
            return None
        title, rest = rest[1:end], rest[end + 2:]
        nxt = rest.find(" [")
        if nxt >= 0:
            detail, rest = rest[:nxt].strip(), rest[nxt + 1:].strip()
        else:
            detail, rest = rest.strip(), ""
        te = _t(title)
        de = _t(detail)
        if KO_RE.search(te) or KO_RE.search(de):
            return None
        out.append(f"[{te}] {de}")
    if rest:
        re_ = _t(rest)
        if KO_RE.search(re_):
            return None
        out.append(re_)
    return " ".join(out)


def _prof_or_ko_dummy() -> None:  # pragma: no cover
    pass
_PART_WORDS = {"충전기": "charger", "케이블": "cable", "허브": "hub", "보조배터리": "power bank",
               "·": " · "}


def _kit_name(s: str) -> str:
    s = s.strip()
    if s in _KIT_TYPES:
        return _KIT_TYPES[s]
    out = out_en(s)
    return out or s


def _parts(s: str) -> str:
    out = s
    for ko, en in _PART_WORDS.items():
        out = out.replace(ko, en)
    return out.strip()


def _price_parts(s: str) -> str:
    def repl(m: re.Match) -> str:
        return f"{_PART_WORDS.get(m.group(1), m.group(1))} ₩{m.group(2)}"
    return re.sub(r"(충전기|케이블|허브|보조배터리) ([\d,]+)원", repl, s)


def _metric_name(name: str) -> str:
    return {
        "가격 대비": "Value", "성능": "Performance", "화면": "Display", "휴대성/무게": "Portability/weight",
        "배터리/사용시간": "Battery/runtime", "부가 기능": "Extras", "스탠드·인체공학": "Stand & ergonomics",
        "무선 성능": "Wireless performance", "연결·단자": "Ports & connectivity", "유선 성능": "Wired performance",
        "주사율": "Refresh rate", "구성 완성도(OS·RAM·SSD)": "Completeness (OS/RAM/SSD)", "커버리지": "Coverage",
        "타건감": "Typing feel", "저소음": "Silence", "정밀도(DPI)": "Precision (DPI)", "편안함": "Comfort",
        "흡입력": "Suction", "가벼움": "Lightness", "사용시간": "Runtime", "출력": "Output",
        "포트 수": "Port count", "데이터·영상": "Data & video", "마이크": "Microphone", "사운드": "Sound",
        "영상 출력": "Video output",
    }.get(name, name)


def _score_detail(v: str) -> str:
    """점수 설명(스펙 요약)을 영문으로 — EXACT·RULES·패턴 순."""
    out = translate_text(v)
    return out if out else v


def _cond(v: str) -> str:
    parts = [p.strip() for p in v.split("/")]
    return " / ".join(EXACT.get(p, p) for p in parts)


def _opt_name(v: str) -> str:
    out = translate_option_name(v)
    return out if out else v


def _cable_incl(v: str) -> str:
    return {
        "일체형(케이블 포함)": "built-in cable", "미포함(분리형)": "cable not included",
        "케이블 동봉(분리형)": "cable included (detachable)",
    }.get(v, out_en(v) or v)


def _overall_short(v: str) -> str:
    return {"충전에 충분": "Charges well", "조건부 충전(아래 주의 확인)": "Conditional charging (see cautions)",
            "충전 곤란": "Charging may not work"}.get(v, out_en(v) or v)


def _dev_list(v: str) -> str:
    # "맥북 에어 (M2·M3)(35W 필요), 아이폰 15·16 (USB-C)(20W 필요)"
    parts = re.split(r",\s*(?=[^\d])", v)
    out = []
    for p in parts:
        m = re.match(r"^(.+)\((\d+)W 필요\)$", p.strip())
        if m:
            out.append(f"{_prof_or_ko(m.group(1))} (needs {m.group(2)} W)")
        else:
            out.append(_prof_or_ko(p.strip()))
    return ", ".join(out)


def _dev_names(v: str) -> str:
    parts = [p.strip() for p in v.split(",")]
    return ", ".join(_prof_or_ko(p) for p in parts)


def _prof_or_ko(v: str) -> str:
    maps = _maps()
    s = v.strip()
    if s in maps["prof_name"]:
        return maps["prof_name"][s]
    prod = _product_en_by_ko(s)
    if prod:
        return prod
    out = out_en(s)
    if out:
        return out
    out = _apply_dynamic(s)
    if out:
        return out
    # 'X 완전체 조합' 꼴
    m = re.match(r"^(.+?) (완전체|최소 필수|최고 사양) 조합$", s)
    if m:
        base = _prof_or_ko(m.group(1))
        return base + " — " + _KIT_TYPES.get(m.group(2) + " 조합", "")
    m = re.match(r"^(.+?) \((.+)\)$", s)
    if m:
        base = _prof_or_ko(m.group(1))
        if not KO_RE.search(base):
            return f"{base} ({_t(m.group(2))})"
    return s


def _product_or_ko(v: str) -> str:
    """'상품명 (45W)' 처럼 괄호가 붙은 표시명."""
    m = re.match(r"^(.+?) \(([^()]*W)\)$", v.strip())
    if m:
        base = _prof_or_ko(m.group(1))
        return f"{base} ({m.group(2)})"
    return _prof_or_ko(v)


def _product_en_by_ko(s: str) -> str | None:
    maps = _maps()
    if s in maps["prod_name"]:
        return maps["prod_name"][s]
    return None


def out_en(s: str) -> str | None:
    if not s or not KO_RE.search(s):
        return None
    if s in EXACT:
        return EXACT[s]
    for pat, repl in _RULES_COMPILED:
        if pat.search(s):
            out = _apply_rule(pat, repl, s)
            if out and not KO_RE.search(out):
                return out
    return None


def _apply_rule(pat: re.Pattern, repl: Any, s: str) -> str | None:
    m = pat.search(s)
    if not m:
        return None
    if callable(repl):
        return repl(m)
    return pat.sub(repl, s, count=1)


# 동적 규칙은 정규식 문자열이 아니라 컴파일된 패턴이므로 여기서 별도 적용
def _apply_dynamic(s: str) -> str | None:
    for pat, repl in _DYNAMIC_RULES:
        if pat.search(s):
            try:
                out = _apply_rule(pat, repl, s)
            except Exception:
                continue
            if out and not KO_RE.search(out):
                return out
    return None


def translate_option_name(v: str) -> str | None:
    """옵션 이름 — 기본제품/RAM 추가/SSD 추가·교체/Windows 설치/+ 조합."""
    if not v or not KO_RE.search(v):
        return None
    s = v.strip()
    if s in EXACT:
        return EXACT[s]
    # 쉼표·+ 로 이어진 복합 옵션 ('32GB RAM 교체+2TB SSD 교체' 등)
    if " + " in s or ("+" in s and re.search(r"(RAM|SSD|Windows|Win)", s)):
        parts = [p.strip() for p in re.split(r"\s*\+\s*", s) if p.strip()]
        outs = []
        for p in parts:
            o = translate_option_name(p)
            if o is None:
                return None
            outs.append(o)
        return " + ".join(outs)
    # RAM 추가(총 N)
    m = re.match(r"^(\d+)GB RAM 추가\(총 (\d+)GB\)$", s)
    if m:
        return f"Add {m.group(1)} GB RAM (total {m.group(2)} GB)"
    m = re.match(r"^(\d+)GB RAM 교체$", s)
    if m:
        return f"Replace RAM with {m.group(1)} GB"
    m = re.match(r"^(\d+)GB RAM 추가$", s)
    if m:
        return f"Add {m.group(1)} GB RAM"
    # SSD 추가/교체
    m = re.match(r"^(\d+\s?GB|\d+\s?TB) SSD (추가|교체)(?:(\] .+))?$", s)
    if m:
        verb = "Add" if m.group(2) == "추가" else "Replace with"
        suffix = ""
        if m.group(3):
            suffix = " — " + _seller_suffix(m.group(3))
        return f"{verb} {m.group(1)} SSD{suffix}"
    # Windows 설치 옵션
    m = re.match(r"^(Win\s?11(?:Home|Pro)\s?(?:FPP|DSP) 설치)(\] .+)?$", s)
    if m:
        base = EXACT.get(m.group(1), m.group(1).replace("Win11", "Windows 11 ").replace("설치", "install"))
        return base + (" — " + _seller_suffix(m.group(2)) if m.group(2) else "")
    # 판매자 꼬리표 (예: "] ▶ INTEL 루나레이크 탑재 ◀")
    if "]" in s:
        head, _, tail = s.partition("]")
        h = translate_option_name(head.strip())
        if h:
            return f"{h}] {_seller_suffix(tail)}"
    return None


def _seller_suffix(tail: str) -> str:
    t = tail.strip()
    t = t.replace("Intel ", "INTEL ").replace("루나레이크", "Lunar Lake").replace("탑재", "equipped")
    t = t.replace("한정수량", "limited quantity").replace("쿠폰할인", "coupon discount")
    t = t.replace("15만원", "150,000 KRW")
    return re.sub(r"\s+", " ", t).strip(" ▶◀")


# ---------------------------------------------------------------------------
# 컨텍스트별 번역
# ---------------------------------------------------------------------------
_SPEC_LABEL_KEYS = {"label"}


def translate_text(v: str, key: str | None = None, parent: dict[str, Any] | None = None,
                   tool: str | None = None) -> str | None:
    """한국어 문자열 하나 → 영문(없으면 None)."""
    if not v or not KO_RE.search(v):
        return None
    maps = _maps()
    s = v.strip()
    if s in maps["scen_name"]:
        return maps["scen_name"][s]
    if s in maps["scen_hook"]:
        return maps["scen_hook"][s]
    if key in ("role", "role_en") and s in maps["scen_role"]:
        return maps["scen_role"][s]
    if key == "role_key" and s in maps["scen_role_key"]:
        return maps["scen_role_key"][s]
    if key == "brand":
        b = maps["brand_en"](s)
        if b != s and not KO_RE.search(b):
            return b
        if s in maps["brand_all"]:
            return b
    if s in maps["prod_name"]:
        return maps["prod_name"][s]
    if key in ("name", "profile_name", "name_ko"):
        if s in maps["prof_name"]:
            return maps["prof_name"][s]
        if s in maps["cat_name"]:
            return maps["cat_name"][s]
    if key in ("note", "profile_note") and s in maps["prof_note"]:
        return maps["prof_note"][s]
    if s in maps["prof_name"] and key in ("profile_name", "name", "name_ko", "profile_note"):
        return maps["prof_name"][s]
    # 1) 정확 일치
    if s in EXACT:
        return EXACT[s]
    # 2) 패턴 (옵션 이름 포함)
    opt = translate_option_name(s)
    if opt:
        return opt
    o = out_en(s)
    if o:
        return o
    o = _apply_dynamic(s)
    if o:
        return o
    # 3) 상품명 + 수식어
    if key == "name" or key in ("option_name", "chosen_option_name"):
        m = re.match(r"^(.+?) \((.+)\)$", s)
        if m and m.group(1) in maps["prof_name"]:
            return f"{maps['prof_name'][m.group(1)]} ({m.group(2)})"
    return None


# ---------------------------------------------------------------------------
# 워커: dict 를 순회하며 *_en 형제 필드를 붙인다
# ---------------------------------------------------------------------------
def _walk(node: Any, key: str | None, parent: dict[str, Any] | None, tool: str | None) -> None:
    if isinstance(node, dict):
        _walk_dict(node, tool)
    elif isinstance(node, list):
        for x in node:
            _walk(x, key, parent, tool)


def _walk_dict(d: dict[str, Any], tool: str | None) -> None:
    for k, v in list(d.items()):
        if k.endswith("_en"):
            continue
        # name_ko 필드는 기존 name_en(있으면) 또는 name_ko_en 대신 name_en 으로 영문명을 붙인다
        tkey = "name_en" if k == "name_ko" and "name_en" not in d else f"{k}_en"
        if isinstance(v, str):
            if KO_RE.search(v):
                if tkey in d and not KO_RE.search(str(d[tkey])):
                    continue
                en = translate_text(v, k, d, tool)
                if en is not None and not KO_RE.search(en):
                    d[tkey] = en
                else:
                    UNTRANSLATED.append(v)
        elif isinstance(v, list):
            if v and all(isinstance(x, str) for x in v):
                if tkey in d and isinstance(d[tkey], list):
                    continue
                ens = []
                any_ko = False
                for x in v:
                    if KO_RE.search(x):
                        any_ko = True
                        en = translate_text(x, k, d, tool)
                        if en is not None and not KO_RE.search(en):
                            ens.append(en)
                        else:
                            UNTRANSLATED.append(x)
                            ens.append(x)
                    else:
                        ens.append(x)
                if any_ko:
                    if not any(KO_RE.search(x) for x in ens) and tkey not in d:
                        d[tkey] = ens
            else:
                for x in v:
                    _walk(x, k, d, tool)
        elif isinstance(v, dict):
            _walk(v, k, d, tool)


def _apply_scenario_en(d: dict[str, Any]) -> bool:
    """시나리오 상세 응답이면 i18n_en.SCENARIO_EN 의 영문본을 같은 구조에 맞춰 붙인다."""
    maps = _maps()
    slug = d.get("slug")
    en = maps["SCENARIO_EN"].get(slug) if isinstance(slug, str) else None
    if not en:
        return False
    for k in ("name", "title", "meta_description", "hook", "profile_note", "checks_summary", "checks_overall_label"):
        if k in d and isinstance(d.get(k), str) and isinstance(en.get(k), str):
            d[f"{k}_en"] = en[k]

    def align(ko_list: Any, en_list: Any, pairs: dict[str, str]) -> None:
        if not isinstance(ko_list, list) or not isinstance(en_list, list):
            return
        for a, b in zip(ko_list, en_list):
            if isinstance(a, dict) and isinstance(b, dict):
                for kk, ek in pairs.items():
                    if isinstance(a.get(kk), str) and isinstance(b.get(ek), str):
                        a[f"{kk}_en"] = b[ek]

    align(d.get("checks"), en.get("checks"), {"check": "check", "detail": "detail"})
    align(d.get("negative_proofs"), en.get("negative_proofs"), {"title": "title", "detail": "detail"})
    align(d.get("faq"), en.get("faq"), {"q": "q", "a": "a"})
    en_comp = en.get("components") or {}
    for c in d.get("components") or []:
        e = en_comp.get(c.get("url_id"))
        if isinstance(e, dict):
            if isinstance(c.get("role"), str) and e.get("role"):
                c["role_en"] = e["role"]
            if e.get("why"):
                c["why_en"] = e["why"]
    en_alt = en.get("alternatives") or {}
    for a in d.get("alternatives") or []:
        e = en_alt.get(a.get("url_id"))
        if isinstance(e, str) and e:
            a["note_en"] = e
    for k in ("loss_avoidance", "answer", "who"):
        if isinstance(d.get(k), list) and isinstance(en.get(k), list) and len(d[k]) == len(en[k]):
            d[f"{k}_en"] = list(en[k])
    if isinstance(d.get("keywords"), list) and KW_EN.get(slug):
        d["keywords_en"] = list(KW_EN[slug])
    rel = en.get("related") or {}
    for r in d.get("related") or []:
        e = rel.get(r.get("path")) if isinstance(r, dict) else None
        if isinstance(e, dict):
            if isinstance(r.get("label"), str) and e.get("label"):
                r["label_en"] = e["label"]
            if isinstance(r.get("note"), str) and e.get("note"):
                r["note_en"] = e["note"]
    return True


def localize_en(result: Any, catalog: Any = None, tool: str | None = None) -> Any:
    """MCP 툴 응답(result)에 English mirror 필드(*_en)를 붙여 반환한다(제자리 수정)."""
    _maps(catalog)
    if isinstance(result, dict):
        if tool is None:
            tool = result.get("tool")
        _apply_scenario_en(result)
    _walk(result, None, None, tool)
    return result
