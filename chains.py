"""AI Mall — 호환 조합 "체인"(/chain/{slug}) — 3차 고도화(G-19).

기기 프로파일 15종을 축으로 충전기·케이블·허브·보조배터리를 카탈로그 실측 상품에서
자동으로 묶어 "최소 필수(essential) / 완전체(complete) / 최고 사양(premium)" 조합을 만든다.

각 체인은
  - 구성품별 실총액(판매가+배송비, 조건부 혜택가 제외) 합계,
  - solve_charging_compatibility 로 계산한 호환성 판정(충전기 ↔ 기기, 케이블 정격 포함),
  - Negative Proof — 미지원·오작동·옵션 함정 경고(표기에 없는 값은 추정하지 않음),
  - 손실회피·실수방지 카피(실제 금액 근거),
  - data/affiliate_links.json 에 등록된 쿠팡파트너스 카테고리 제휴 링크(공정위 고지 포함)
를 담는다. 광고 HTML(AdSense 스크립트·배너)은 사람용 HTML 렌더에서만 붙이며 이 모듈의
데이터·`.md` 미러·MCP 응답에는 들어가지 않는다.

체인 수: essential(USB-C 프로파일 14종) + complete(PD 프로파일 13종) + premium(13종) = 40개
(+/chain 목록 1개 = sitemap 41 URL, "최대 50 URL" 범위).
"""

from __future__ import annotations

from typing import Any

from charging import (
    DEVICE_PROFILES,
    PROFILE_REFERENCE_NOTE,
    airline_powerbank_check,
    solve_charging_compatibility,
    suitable_cables,
    suitable_chargers,
    suitable_hubs,
    suitable_powerbanks,
)
from config import COUPANG_DISCLOSURE_AI, settings
from engine import purchase_links_for
from schema import Catalog, key_specs, url_id, won
from taxonomy import CATEGORIES

# 충전기·허브가 의미 있는(영상·USB 확장을 쓰는) 프로파일 — 노트북·태블릿·휴대용 게임기
HUB_PROFILES = {
    "macbook-air", "macbook-pro-14", "ultrabook", "galaxybook", "gaming-laptop",
    "galaxy-tab", "ipad-usbc", "steam-deck", "switch", "tablet-android",
}
# 보조배터리가 의미 있는 프로파일(휴대 기기 전체)
POWERBANK_PROFILES = HUB_PROFILES | {"iphone-usbc", "galaxy-s"}
# 이 프로파일이 맞는 카탈로그 기기 카테고리(있으면 '기기 후보' 섹션을 붙인다)
DEVICE_CATEGORY = {
    "macbook-air": "laptop", "macbook-pro-14": "laptop", "ultrabook": "laptop",
    "galaxybook": "laptop", "gaming-laptop": "laptop",
    "galaxy-tab": "tablet", "ipad-usbc": "tablet", "tablet-android": "tablet",
}

CHAIN_TYPES: dict[str, dict[str, str]] = {
    "essential": {
        "slug": "essential", "label": "최소 필수 조합", "emoji": "🧩",
        "tagline": "충전기(+동봉되지 않았으면 케이블)만 — 가장 낮은 실총액으로 '일단 충전되게'",
        "description": "기기 요구 출력을 충족하는 충전기 중 실총액이 가장 낮은 구성과, 케이블이 미포함일 때만 최저가 케이블을 붙인 최소 구성입니다.",
    },
    "complete": {
        "slug": "complete", "label": "완전체 조합", "emoji": "🔗",
        "tagline": "충전기 + 케이블 + (허브) + (보조배터리) — 빠진 부품 없이 한 번에",
        "description": "추천 충전기·정격이 확인된 케이블·실용 허브·보조배터리를 한 번에 묶은 '빠진 부품 없는' 조합입니다. 합계는 구성품 실총액 합산입니다.",
    },
    "premium": {
        "slug": "premium", "label": "최고 사양 조합", "emoji": "🏆",
        "tagline": "최대 출력·최고 규격 우선 — 출력·속도·확장에 여유를 둔 구성",
        "description": "요구 전력을 크게 웃도는 최대 출력 충전기, 최고 규격 케이블, 상위 허브·대용량 보조배터리로 짠 '예산 여유형' 조합입니다. 과잉 사양일 수 있다는 경고를 함께 표시합니다.",
    },
}
CHAIN_TYPE_ORDER = ["essential", "complete", "premium"]

_CHAIN_CACHE: dict[str, Any] = {"key": None, "chains": []}

_STATUS_LABEL = {
    "pass": "통과", "warning": "주의", "fail": "불가", "unknown": "확인 불가", "info": "참고",
}


# ---------------------------------------------------------------------------
# 상품 선택 규칙 (전부 실측 카탈로그에서 결정적으로 고른다)
# ---------------------------------------------------------------------------

def _eff_w(p: dict[str, Any]) -> int | None:
    """충전기 PD/최대 출력(W). PD 출력 표기가 우선."""
    sp = p["specs"]
    v = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
    return int(v) if v is not None else None


def _price(p: dict[str, Any]) -> int:
    return p["prices"].get("effective_price_krw") or 10**9


def _cable_is_included(value: Any) -> bool:
    """'케이블 동봉·포함'을 '미포함(분리형)'과 구분한다(charging._cable_included 보완: '동봉' 포함)."""
    s = str(value or "")
    return ("포함" in s or "동봉" in s) and "미포함" not in s


def _charger_candidates(catalog: Catalog, min_w: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in catalog.by_category.get("charger", []):
        if p["specs"].get("device_type") != "충전기":
            continue
        eff = _eff_w(p)
        if eff is not None and eff >= min_w:
            out.append(p)
    return out


def _pick_essential_charger(catalog: Catalog, prof: dict[str, Any]) -> dict[str, Any] | None:
    cands = _charger_candidates(catalog, int(prof["required_w"]))
    if prof.get("pps"):
        pps_cands = [p for p in cands if p["specs"].get("pps") is True]
        if pps_cands:
            cands = pps_cands
    if not cands:
        return None
    return min(cands, key=lambda p: (_price(p), -(_eff_w(p) or 0)))


def _pick_essential_cable(catalog: Catalog, min_w: int) -> dict[str, Any] | None:
    """min_w 이상 정격 케이블 중 실총액 최저. 1m 이상을 우선(0.5m 이하 단거리는 후순위)."""
    rows = [p for p in catalog.by_category.get("cable", [])
            if (p["specs"].get("max_power_w") or 0) >= min_w]
    if not rows:
        return None
    rows.sort(key=lambda p: (0 if (p["specs"].get("length_m") or 0) >= 1.0 else 1, _price(p)))
    return rows[0]


def _pick_complete_charger(catalog: Catalog, prof: dict[str, Any]) -> dict[str, Any] | None:
    rows = suitable_chargers(catalog, int(prof["required_w"]), pps=bool(prof.get("pps")), limit=8)
    # 케이블이 동봉된 충전기는 '완전체' 구성에서 케이블이 중복되므로, 분리형(미포함) 충전기를 우선한다.
    no_cable = [p for p in rows if not _cable_is_included(p["specs"].get("cable_included"))]
    rows = no_cable or rows
    return rows[0] if rows else None


def _pick_complete_hub(catalog: Catalog) -> dict[str, Any] | None:
    """실용 허브: HDMI·유선 LAN이 있고 실총액이 가장 낮은 허브."""
    rows = suitable_hubs(catalog, 8)
    smart = [p for p in rows if p["specs"].get("ethernet") is True and p["specs"].get("hdmi_ports")]
    rows = smart or rows
    return min(rows, key=_price) if rows else None


def _pick_premium_charger(catalog: Catalog, prof: dict[str, Any]) -> dict[str, Any] | None:
    """최고 사양 충전기: 기기 최대 전력의 2배(최소 100W) 이내에서 가장 높은 출력."""
    req, mx = int(prof["required_w"]), int(prof.get("max_w") or prof["required_w"])
    cap = max(100, int(round(mx * 2)))
    cands = [p for p in _charger_candidates(catalog, req) if (_eff_w(p) or 0) <= cap]
    cands = cands or _charger_candidates(catalog, req)
    if not cands:
        return None
    return max(cands, key=lambda p: (_eff_w(p) or 0, 1 if p["specs"].get("pps") else 0, -_price(p)))


def _pick_premium_cable(catalog: Catalog) -> dict[str, Any] | None:
    rows = catalog.by_category.get("cable", [])
    if not rows:
        return None
    return max(rows, key=lambda p: (
        p["specs"].get("max_power_w") or 0,
        p["specs"].get("data_rate_gbps") or 0,
        1 if p["specs"].get("video_output") else 0,
        1 if p["specs"].get("e_marker") is True else 0,
        -_price(p),
    ))


def _pick_premium_hub(catalog: Catalog) -> dict[str, Any] | None:
    """최고 사양 허브: HDMI·유선 LAN·PD 입력 표기 중 영상 규격·USB 속도·포트 수가 가장 앞서는 것."""
    rows = [p for p in catalog.by_category.get("hub", [])
            if p["specs"].get("hdmi_ports") and p["specs"].get("ethernet") is True]
    rows = rows or catalog.by_category.get("hub", [])
    if not rows:
        return None

    def video_score(v: Any) -> int:
        s = str(v or "")
        sc = 0
        if "8K" in s:
            sc += 3
        if "120" in s:
            sc += 3
        if "60" in s:
            sc += 2
        if "4K" in s:
            sc += 1
        if "듀얼" in s:
            sc += 2
        return sc

    return max(rows, key=lambda p: (
        1 if p["specs"].get("pd_input_w") is not None else 0,
        video_score(p["specs"].get("max_video")),
        p["specs"].get("data_rate_gbps") or 0,
        p["specs"].get("ports_total") or 0,
        -_price(p),
    ))


def _pick_powerbank(catalog: Catalog, prof: dict[str, Any], *, mode: str) -> dict[str, Any] | None:
    min_w = int(prof["required_w"]) if prof.get("pd") else 20
    rows = suitable_powerbanks(catalog, min_w, 6)
    if not rows:
        return None
    if mode == "complete":
        return min(rows, key=_price)  # 요구 출력을 충족하는 가장 저렴한 보조배터리
    return rows[0]  # premium: 최대 용량(suitable_powerbanks 정렬 1순위)


# ---------------------------------------------------------------------------
# 구성품 표현
# ---------------------------------------------------------------------------

def _charger_chips(p: dict[str, Any]) -> list[str]:
    sp = p["specs"]
    eff = _eff_w(p)
    chips = [f"PD/최대 {eff}W" if eff is not None else "출력 미표기"]
    chips.append(f"{sp.get('ports_total')}포트" if sp.get("ports_total") is not None else "포트 미표기")
    chips.append("PPS" if sp.get("pps") else "PPS 미표기")
    if sp.get("gan"):
        chips.append("GaN")
    chips.append(str(sp.get("cable_included") or "케이블 미표기"))
    return chips


def _cable_chips(p: dict[str, Any]) -> list[str]:
    sp = p["specs"]
    chips = [f"최대 {sp.get('max_power_w')}W" if sp.get("max_power_w") is not None else "정격 미표기"]
    chips.append(f"{sp.get('max_current_a'):g}A" if sp.get("max_current_a") is not None else "전류 미표기")
    chips.append(f"{sp.get('data_rate_gbps'):g}Gbps" if sp.get("data_rate_gbps") is not None else "데이터 미표기")
    chips.append("E-Marker" if sp.get("e_marker") is True else "E-Marker 미표기")
    if sp.get("length_m") is not None:
        chips.append(f"{sp.get('length_m'):g}m")
    if sp.get("video_output"):
        chips.append(str(sp.get("video_output")))
    return chips


def _hub_chips(p: dict[str, Any]) -> list[str]:
    sp = p["specs"]
    chips = [f"총 {sp.get('ports_total')}포트" if sp.get("ports_total") is not None else "포트 수 미표기"]
    chips.append(f"HDMI {sp.get('hdmi_ports')}개" if sp.get("hdmi_ports") is not None else "HDMI 미표기")
    chips.append("유선 LAN" if sp.get("ethernet") else "유선 LAN 없음")
    chips.append(f"PD {sp.get('pd_input_w')}W" if sp.get("pd_input_w") is not None else "PD 출력 미표기")
    chips.append(str(sp.get("max_video") or "영상 미표기"))
    chips.append(f"{sp.get('data_rate_gbps'):g}Gbps" if sp.get("data_rate_gbps") is not None else "USB 속도 미표기")
    return chips


def _powerbank_chips(p: dict[str, Any]) -> list[str]:
    sp = p["specs"]
    chips: list[str] = []
    if sp.get("capacity_mah"):
        chips.append(f"{int(sp['capacity_mah']):,}mAh")
        wh = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
        chips.append(f"약 {wh['wh']}Wh")
    else:
        chips.append("용량 미표기")
    out_w = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
    chips.append(f"PD/최대 {out_w}W" if out_w is not None else "출력 미표기")
    if sp.get("capacity_mah"):
        chips.append(airline_powerbank_check(capacity_mah=sp["capacity_mah"])["label"])
    return chips


def _component(role_key: str, role: str, p: dict[str, Any], chips: list[str]) -> dict[str, Any]:
    pr = p["prices"]
    return {
        "role_key": role_key, "role": role,
        "product_id": p["id"], "url_id": url_id(p),
        "name": p["name_ko"], "brand": p.get("brand"), "category": p["category"],
        "sale_price_krw": pr.get("sale_price_krw"),
        "shipping_fee_krw": pr.get("shipping_fee_krw") or 0,
        "price_krw": pr.get("effective_price_krw"),
        "chips": chips,
        "key_specs": key_specs(p, 3),
        "source_url": p["source"]["url"],
        "retrieved_at": p["source"].get("retrieved_at"),
    }


def _comp_map(components: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {c["role_key"]: c for c in components}


# ---------------------------------------------------------------------------
# Negative Proof — 미지원·오작동·옵션 함정 경고
# ---------------------------------------------------------------------------

def _negative_proofs(prof: dict[str, Any], comps: dict[str, dict[str, Any]],
                     checks_res: dict[str, Any]) -> list[dict[str, str]]:
    proofs: list[dict[str, str]] = []
    req, mx = int(prof["required_w"]), int(prof.get("max_w") or prof["required_w"])
    ch = comps.get("charger")
    cb = comps.get("cable")
    hub = comps.get("hub")
    pb = comps.get("powerbank")

    def add(severity: str, title: str, detail: str) -> None:
        proofs.append({"severity": severity, "title": title, "detail": detail})

    # 기기 프로파일이 가진 원래 주의사항
    if prof["id"] == "gaming-laptop":
        add("risk", "USB-C 충전은 보조·유지 전원", "게이밍 노트북은 전용 DC 어댑터(180W+)가 따로 필요합니다. 이 조합의 충전기는 USB-C 보조 충전·유지 전원용이며, 게임 중 전원은 DC 어댑터를 쓰세요.")
    elif prof["id"] == "switch":
        add("warn", "15V 2.6A PD가 필요", "닌텐도 스위치는 USB-C PD 15V/2.6A(약 39W)가 필요합니다. USB-A 충전기·저출력 어댑터로는 독 모드·충전이 느리거나 안 됩니다.")
    elif prof["id"] == "steam-deck":
        add("warn", "45W PD 기준", "스팀 덱은 45W USB-C PD가 기준입니다. 허브 사용 시 PD 패스스루 출력이 충분한지 확인하세요.")
    elif prof["id"] == "powerbank-self":
        add("info", "보조배터리를 '충전하는' 조합", "이 조합은 보조배터리(입력 45~100W)를 다시 충전하는 용도입니다. 보조배터리 본체는 포함되지 않습니다.")
    elif prof["id"] == "earbuds":
        add("info", "소전력(5W) 충전", "무선 이어폰·헤드셋은 5W급이면 충분합니다. 고출력 충전기는 과잉이며, 일부 구형 이어폰은 고출력 어댑터에서 충전이 안 될 수 있습니다.")
    if prof["id"] in HUB_PROFILES:
        add("info", "허브 HDMI는 기기 지원에 의존", "허브의 HDMI·영상 출력은 노트북·태블릿·휴대용 게임기가 USB-C DisplayPort Alt Mode를 지원할 때만 동작합니다.")

    if ch:
        sp_ch = _raw_specs(checks_res, "charger")
        if (sp_ch.get("ports_total") or 1) >= 2:
            add("warn", "동시 충전 시 출력 분배 미확인", "멀티 포트 충전기의 포트별 출력 분배표(allocation matrix)는 판매 페이지에 없어 추정하지 않습니다. 최대 출력은 '한 포트만 쓸 때' 기준일 수 있으므로, 노트북과 폰을 함께 꽂으면 출력이 나뉠 수 있습니다.")
        if sp_ch.get("ports_total") == 1:
            add("info", "단일 포트 충전기", "USB-C 포트가 1개뿐이라 한 번에 기기 1대만 충전합니다.")
        if prof.get("pps") and sp_ch.get("pps") is not True:
            add("risk", "PPS 미표기 — 갤럭시 초고속 충전 제한", f"{prof['name_ko']}는 PPS 기반 초고속 충전을 쓰는데 이 충전기는 PPS 표기가 없습니다. 기본 PD 충전은 되지만 최고 속도는 나오지 않을 수 있습니다.")
        eff = _eff_w_from_specs(sp_ch)
        if eff is not None and eff > max(mx, req) * 1.5:
            add("info", "출력 과잉 가능", f"충전기 {eff}W는 이 기기의 표기 최대 {mx}W보다 훨씬 큽니다. 더 빠른 충전이 보장되지 않으며, 다른 기기 겸용·멀티 포트 여유에서 의미가 있습니다.")
        if eff is not None and eff < mx:
            add("info", f"최대 속도 미달 ({eff}W < {mx}W)", f"정상 충전은 가능하지만 기기 표기 최대 {mx}W보다 낮아 최대 속도 충전은 되지 않습니다.")
        ci = str(sp_ch.get("cable_included") or "")
        if _cable_is_included(ci):
            add("info", "동봉 케이블의 정격은 별도 확인", f"이 충전기는 '{ci}' 구성입니다. 동봉 케이블은 5A·E-Marker 정격 표기가 판매 페이지에 없는 경우가 많아, 100W 이상 출력에서는 정격이 확인된 5A 케이블을 함께 준비하세요.")
    if cb:
        sp_cb = _raw_specs(checks_res, "cable")
        ch_eff = _eff_w_from_specs(_raw_specs(checks_res, "charger")) or req
        rated = sp_cb.get("max_power_w")
        if rated is not None and rated < mx:
            add("risk", f"케이블 정격 부족 ({rated}W < {mx}W)", "케이블 정격이 기기 표기 최대 전력보다 낮아 최대 속도 충전이 되지 않습니다.")
        if ch_eff >= 100 and not (sp_cb.get("max_current_a") == 5.0 or sp_cb.get("e_marker") is True):
            add("risk", "100W+ 케이블 5A·E-Marker 미표기", "100W 이상 출력에는 5A·E-Marker(또는 240W EPR) 케이블이 필요합니다. 3A급 케이블에 물리면 60W로 제한될 수 있습니다.")
        if sp_cb.get("length_m") is not None and sp_cb["length_m"] < 1.0:
            add("warn", f"짧은 케이블 ({sp_cb['length_m']:g}m)", "책상 뒤·거치대·침대 옆처럼 조금 떨어져 쓰면 길이가 부족할 수 있습니다.")
        if sp_cb.get("data_rate_gbps") is None:
            add("info", "케이블 데이터 속도 미표기", "데이터 전송 속도·영상 출력 표기가 없습니다. 충전 전용 케이블로 보세요(파일 전송 시 별도 확인).")
    if hub:
        sp_h = _raw_specs(checks_res, "hub")
        if sp_h.get("pd_input_w") is None:
            add("warn", "허브 PD 패스스루 출력 미표기", "허브의 PD 입력 W가 표기되지 않았거나 패스스루 스펙이 없어, 노트북에 실제로 공급되는 W를 추정하지 않습니다. 100W 입력이 그대로 노트북에 전달된다고 보장할 수 없습니다.")
        if sp_h.get("max_video") is None:
            add("warn", "허브 영상 출력 스펙 미표기", "HDMI 포트 유무와 무관하게 해상도·주사율(=4K@60Hz 등) 표기가 없습니다. 고주사율·고해상도 모니터는 판매처·제조사 스펙을 확인하세요.")
        if sp_h.get("ethernet") is not True:
            add("info", "유선 LAN(이더넷) 포트 없음", "유선 인터넷이 필요하면 이더넷 포트가 있는 허브를 골라야 합니다.")
        if sp_h.get("hdmi_ports") is None:
            add("info", "HDMI 포트 미표기", "영상 출력이 없는 USB 확장 허브일 수 있습니다.")
        if sp_h.get("ports_total", 0) and sp_h["ports_total"] < 5:
            add("info", "포트 수 적음", f"총 {sp_h['ports_total']}포트로, 충전기 연결 포트까지 고려하면 동시에 붙일 수 있는 USB 기기는 2~3대 수준입니다.")
    if pb:
        if pb.get("wh") is not None:
            if pb["wh"] > 100:
                add("warn", f"보조배터리 {pb['wh']}Wh — 항공사 승인 필요", "100Wh를 넘어 160Wh 이하이므로 항공사 승인이 필요합니다. 보조배터리는 위탁 수하물 금지·기내 반입이 일반 원칙입니다.")
            else:
                add("info", f"보조배터리 {pb['wh']}Wh — 기내 반입 가능", "100Wh 이하 보조배터리는 항공사 승인 없이 기내 반입할 수 있습니다(위탁 수하물 금지). 항공사·국가별 규정을 확인하세요.")
        if pb.get("pd_output_w") is not None and pb["pd_output_w"] < mx and prof.get("pd"):
            add("info", f"보조배터리 출력 {pb['pd_output_w']}W < 기기 최대 {mx}W", "보조배터리로는 기기 최대 속도까지 충전되지 않습니다. 정상 충전은 가능합니다.")

    add("info", "노트북·태블릿·폰 본체는 포함되지 않은 금액", "이 조합 합계는 충전기·케이블·허브·보조배터리(액세서리)만의 실총액입니다. 기기 본체는 별도입니다.")
    if DEVICE_CATEGORY.get(prof["id"]) == "laptop":
        add("warn", "노트북 본체의 프리도스·옵션 함정", "노트북은 프리도스(OS 미포함)·RAM/SSD 옵션 상품이 많아 표시가와 실결제가가 다릅니다. 아래 '기기 후보'의 프리도스 표시를 확인하고, 구매 전 옵션 검증(/verify)을 거치세요.")
    return proofs


def _raw_specs(checks_res: dict[str, Any], role: str) -> dict[str, Any]:
    """체인 구성 당시의 원본 스펙 값(경량). checks_res 의 _specs 블록에서 꺼낸다."""
    return (checks_res.get("_specs") or {}).get(role) or {}


def _eff_w_from_specs(sp: dict[str, Any]) -> int | None:
    v = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
    return int(v) if v is not None else None


# ---------------------------------------------------------------------------
# 체인 조립
# ---------------------------------------------------------------------------

def _build_components(catalog: Catalog, prof: dict[str, Any], ctype: str) -> dict[str, dict[str, Any]]:
    """역할별 상품 선택 → role_key 매핑(선택된 것만)."""
    req, mx = int(prof["required_w"]), int(prof.get("max_w") or prof["required_w"])
    out: dict[str, dict[str, Any]] = {}
    if ctype == "essential":
        ch = _pick_essential_charger(catalog, prof)
        if ch:
            out["charger"] = ch
            if not _cable_is_included(ch["specs"].get("cable_included")):
                cb = _pick_essential_cable(catalog, mx)
                if cb:
                    out["cable"] = cb
        return out
    if ctype == "complete":
        ch = _pick_complete_charger(catalog, prof)
        if ch:
            out["charger"] = ch
        cb = suitable_cables(catalog, mx, 3)
        if cb:
            out["cable"] = cb[0]
        if prof["id"] in HUB_PROFILES:
            h = _pick_complete_hub(catalog)
            if h:
                out["hub"] = h
        if prof["id"] in POWERBANK_PROFILES:
            pb = _pick_powerbank(catalog, prof, mode="complete")
            if pb:
                out["powerbank"] = pb
        return out
    # premium
    ch = _pick_premium_charger(catalog, prof)
    if ch:
        out["charger"] = ch
    cb = _pick_premium_cable(catalog)
    if cb:
        out["cable"] = cb
    if prof["id"] in HUB_PROFILES:
        h = _pick_premium_hub(catalog)
        if h:
            out["hub"] = h
    if prof["id"] in POWERBANK_PROFILES:
        pb = _pick_powerbank(catalog, prof, mode="premium")
        if pb:
            out["powerbank"] = pb
    return out


def _loss_avoidance(prof: dict[str, Any], comps: dict[str, dict[str, Any]], total: int) -> list[str]:
    req, mx = int(prof["required_w"]), int(prof.get("max_w") or prof["required_w"])
    ch, cb, hub, pb = comps.get("charger"), comps.get("cable"), comps.get("hub"), comps.get("powerbank")
    out: list[str] = []
    ch_eff = _eff_w_from_specs({"pd_output_w": ch["_specs"].get("pd_output_w") if ch else None,
                               "max_output_w": ch["_specs"].get("max_output_w") if ch else None}) if ch else None
    if cb:
        if ch_eff and ch_eff >= 100:
            out.append(f"케이블 {won(cb['price_krw'])}을 아끼려다 3A·낮은 정격 케이블을 물리면 {ch_eff}W 충전기가 60W로 묶입니다 — 케이블 한 개로 충전기 출력을 끝까지 쓰는 구성입니다.")
        else:
            out.append(f"충전기만 사고 케이블을 빼먹으면 충전 자체가 안 됩니다 — 정격이 확인된 케이블({won(cb['price_krw'])})까지 함께 담았습니다.")
    else:
        out.append("충전기에 케이블이 동봉된 구성이라 케이블을 따로 사는 지출을 없앴습니다.")
    if ch_eff and ch_eff < mx:
        out.append(f"최저가만 좇다 출력이 부족한 충전기를 사면 기기 표기 최대 {mx}W 대신 {ch_eff}W로 느려집니다 — '최소 {req}W 이상'을 확인하고 골랐습니다.")
    else:
        out.append(f"기기 요구 최소 {req}W·표기 최대 {mx}W를 기준으로 확인했으니, 출력 부족으로 다시 사는 일을 막습니다.")
    out.append("조건부 '혜택가'를 빼고 조건 없는 판매가+배송비(실총액)로 합산했습니다 — 결제 단계에서 금액이 오르는 함정을 미리 반영한 숫자입니다.")
    if hub:
        out.append(f"허브 하나로 HDMI·유선 LAN·USB 확장을 한 번에 — 노트북 포트가 부족해 어댑터를 따로 사는 지출을 막습니다({won(hub['price_krw'])}).")
    if pb:
        out.append(f"보조배터리를 빼고 나갔다가 현장에서 급하게 사면 비슷한 값을 내고 용량·출력은 더 낮을 수 있습니다({won(pb['price_krw'])}).")
    out.append(f"이 조합은 구성품 {len(comps)}종 합계 {won(total)} — 따로따로 최저가를 찾아 헤매는 시간과 배송비 중복을 줄이는 구성입니다.")
    return out


def _device_candidates(catalog: Catalog, prof: dict[str, Any]) -> list[dict[str, Any]]:
    cat = DEVICE_CATEGORY.get(prof["id"])
    if not cat:
        return []
    rows = catalog.by_category.get(cat, [])
    if cat == "laptop":
        def supports(p: dict[str, Any]) -> bool:
            sp = p["specs"]
            ports = sp.get("ports") or []
            return sp.get("usb_pd") is True or "thunderbolt" in ports or "usb_c" in ports
        rows = [p for p in rows if supports(p)]

        def rkey(p: dict[str, Any]) -> tuple[int, int]:
            sp = p["specs"]
            strong = sp.get("usb_pd") is True or "thunderbolt" in (sp.get("ports") or [])
            return (0 if strong else 1, _price(p))
    else:  # tablet: USB-C 충전 전력 표기가 있는 모델만
        rows = [p for p in rows if p["specs"].get("charging_w") is not None]
        rows.sort(key=_price)
        rkey = None  # type: ignore[assignment]
    if rkey is not None:
        rows.sort(key=rkey)
    out = []
    for p in rows[:4]:
        sp = p["specs"]
        flags = []
        if p["flags"].get("os_missing"):
            flags.append("프리도스(OS 미포함)")
        if p["flags"].get("barebone"):
            flags.append("베어본")
        if p["flags"].get("has_options"):
            flags.append("옵션 상품")
        out.append({
            "product_id": p["id"], "url_id": url_id(p), "name": p["name_ko"],
            "brand": p.get("brand"), "price_krw": p["prices"].get("effective_price_krw"),
            "sale_price_krw": p["prices"].get("sale_price_krw"),
            "usb_pd": sp.get("usb_pd"), "charging_w": sp.get("charging_w"),
            "ports": sp.get("ports") or [], "flags": flags,
        })
    return out


def _build_chain(catalog: Catalog, prof: dict[str, Any], ctype: str) -> dict[str, Any]:
    meta = CHAIN_TYPES[ctype]
    picks = _build_components(catalog, prof, ctype)
    roles = [("charger", "충전기", _charger_chips), ("cable", "케이블", _cable_chips),
             ("hub", "허브", _hub_chips), ("powerbank", "보조배터리", _powerbank_chips)]
    components: list[dict[str, Any]] = []
    for rk, role, chips_fn in roles:
        p = picks.get(rk)
        if p:
            components.append(_component(rk, role, p, chips_fn(p)))

    # 호환성 판정 — 충전기 ↔ 기기 (+ 선택한 케이블 정격을 넣어 케이블 병목까지 판정)
    checks_res: dict[str, Any] = {"_specs": {}}
    charger_p = picks.get("charger")
    cable_p = picks.get("cable")
    if charger_p:
        args: dict[str, Any] = {"devices": [prof["id"]], "charger_id": charger_p["id"]}
        if cable_p:
            if cable_p["specs"].get("max_power_w") is not None:
                args["cable_max_w"] = cable_p["specs"]["max_power_w"]
            if cable_p["specs"].get("max_current_a") is not None:
                args["cable_max_a"] = cable_p["specs"]["max_current_a"]
        try:
            checks_res = dict(solve_charging_compatibility(catalog, args))
        except ValueError:
            checks_res = {}
    raw_specs: dict[str, dict[str, Any]] = {}
    if charger_p:
        sp = charger_p["specs"]
        raw_specs["charger"] = {k: sp.get(k) for k in (
            "pd_output_w", "max_output_w", "ports_total", "usb_c_ports", "pps", "gan", "cable_included")}
    if cable_p:
        sp = cable_p["specs"]
        raw_specs["cable"] = {k: sp.get(k) for k in (
            "max_power_w", "max_current_a", "data_rate_gbps", "e_marker", "length_m", "video_output")}
    hub_p = picks.get("hub")
    if hub_p:
        sp = hub_p["specs"]
        raw_specs["hub"] = {k: sp.get(k) for k in (
            "ports_total", "hdmi_ports", "ethernet", "pd_input_w", "max_video", "data_rate_gbps")}
    pb_p = picks.get("powerbank")
    if pb_p:
        sp = pb_p["specs"]
        air = airline_powerbank_check(capacity_mah=sp["capacity_mah"]) if sp.get("capacity_mah") else None
        raw_specs["powerbank"] = {k: sp.get(k) for k in ("capacity_mah", "pd_output_w", "max_output_w")}
        raw_specs["powerbank"]["wh"] = air["wh"] if air else None
    checks_res["_specs"] = raw_specs

    checks = [{"check": c["check"], "status": c["status"], "status_label": _STATUS_LABEL.get(c["status"], c["status"]),
               "detail": c["detail"]} for c in (checks_res.get("checks") or [])]
    # 허브·보조배터리는 충전 솔버 밖이므로 별도 참고 판정으로 붙인다.
    if hub_p:
        hs = raw_specs.get("hub", {})
        if hs.get("max_video"):
            checks.append({"check": "허브 영상 출력", "status": "info", "status_label": "참고",
                           "detail": f"표기: {hs['max_video']} — 기기가 USB-C DP Alt Mode를 지원할 때 HDMI로 출력됩니다."})
        else:
            checks.append({"check": "허브 영상 출력", "status": "unknown", "status_label": "확인 불가",
                           "detail": "해상도·주사율 표기가 없습니다(추정하지 않음)."})
        if hs.get("pd_input_w") is not None:
            checks.append({"check": "허브 PD 패스스루", "status": "info", "status_label": "참고",
                           "detail": f"PD 입력 {hs['pd_input_w']}W 표기 — 노트북에 실제 공급되는 W는 표기·분배표가 없어 추정하지 않습니다."})
        else:
            checks.append({"check": "허브 PD 패스스루", "status": "unknown", "status_label": "확인 불가",
                           "detail": "PD 입력/패스스루 출력 표기가 없습니다(추정하지 않음)."})
    if pb_p:
        ps = raw_specs.get("powerbank", {})
        if ps.get("wh") is not None:
            air = airline_powerbank_check(capacity_mah=ps["capacity_mah"])
            checks.append({"check": "보조배터리 Wh·기내 기준", "status": "info", "status_label": "참고",
                           "detail": f"약 {air['wh']}Wh(3.7V 환산) — {air['label']}."})

    comps_map = _comp_map(components)
    # 컴포넌트 dict 에서 원본 스펙을 참조할 수 있게 _specs 를 잠시 넘긴다(밖으로 내보내지 않는다).
    proofs = _negative_proofs(prof, comps_map, checks_res)
    total = sum((c["price_krw"] or 0) for c in components)
    loss = _loss_avoidance(prof, {k: {**v, "_specs": raw_specs.get(k, {})} for k, v in comps_map.items()}, total)
    faq = _faq(prof, ctype, components, total, checks_res, proofs, catalog)

    slug = f"{prof['id']}-{meta['slug']}"
    name = f"{prof['name_ko']} {meta['label']}"
    overall = checks_res.get("overall") or "unknown"
    return {
        "slug": slug, "profile_id": prof["id"], "profile": dict(prof, reference_only=True),
        "type": ctype, "type_label": meta["label"], "type_emoji": meta["emoji"],
        "type_tagline": meta["tagline"], "type_description": meta["description"],
        "name": name,
        "title": f"{name} — 충전기·케이블·허브 조합 합계 {won(total)} | AI 몰",
        "description": f"{prof['name_ko']} 요구 최소 {prof['required_w']}W·최대 {prof['max_w']}W 기준 {meta['label']}: "
                       f"{' + '.join(c['role'] for c in components) or '구성 없음'} — 실총액 합계 {won(total)}. 호환성 판정과 빠진 부품 함정 경고 포함.",
        "components": components,
        "total_krw": total,
        "checks_overall": overall,
        "checks_overall_label": _overall_label(overall),
        "checks_summary": checks_res.get("summary") or "",
        "checks": checks,
        "negative_proofs": proofs,
        "loss_avoidance": loss,
        "faq": faq,
        "device_category": DEVICE_CATEGORY.get(prof["id"]),
        "device_category_name": CATEGORIES[DEVICE_CATEGORY[prof["id"]]]["name_ko"] if DEVICE_CATEGORY.get(prof["id"]) else None,
        "device_candidates": _device_candidates(catalog, prof),
        "profile_note": prof.get("note") or "",
        "profile_reference_note": PROFILE_REFERENCE_NOTE,
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


def _overall_label(overall: str) -> str:
    return {
        "compatible": "호환 — 충전에 충분",
        "compatible_with_warnings": "호환(주의 사항 있음)",
        "incompatible": "호환 불가",
        "unknown": "확인 불가",
    }.get(overall, "확인 불가")


def _faq(prof: dict[str, Any], ctype: str, components: list[dict[str, Any]], total: int,
         checks_res: dict[str, Any], proofs: list[dict[str, str]], catalog: Catalog) -> list[dict[str, str]]:
    label = CHAIN_TYPES[ctype]["label"]
    names = ", ".join(c["name"] for c in components) or "구성 없음"
    parts = " + ".join(f"{c['role']} {won(c['price_krw'])}" for c in components)
    risks = [p for p in proofs if p["severity"] in ("risk", "warn")][:3]
    return [
        {"q": f"{prof['name_ko']} {label} 합계 {won(total)}은 어떻게 계산한 건가요?",
         "a": f"{parts}. 각 구성품의 조건 없는 판매가(부가세 포함)+배송비(실총액)를 합산했고, 조건부 '혜택가'는 제외했습니다. "
              f"가격은 {catalog.retrieved_at or catalog.generated_at} 수집 시점 기준입니다."},
        {"q": f"이 조합에 들어간 구성품은 무엇인가요?",
         "a": f"{names}. {CHAIN_TYPES[ctype]['description']}"},
        {"q": "이 조합에서 특히 주의할 점은?",
         "a": (" ".join(f"[{p['title']}] {p['detail']}" for p in risks) if risks else "특별한 주의 사항은 없습니다. 다만 기기 프로파일은 참고값이므로 정확한 충전 전력은 기기 설명서를 확인하세요.")},
    ]


# ---------------------------------------------------------------------------
# 공개 API (캐시 · 목록 · 링크)
# ---------------------------------------------------------------------------

def list_chains(catalog: Catalog) -> list[dict[str, Any]]:
    """모든 체인(캐시). 카탈로그 인스턴스·수집시각이 바뀌면 다시 만든다."""
    key = (id(catalog), catalog.retrieved_at, catalog.generated_at, len(catalog.products))
    if _CHAIN_CACHE["key"] == key and _CHAIN_CACHE["chains"]:
        return _CHAIN_CACHE["chains"]
    chains: list[dict[str, Any]] = []
    for d in DEVICE_PROFILES:
        prof = dict(d)
        connector = str(prof.get("connector") or "")
        # 스마트워치(무선 자기)처럼 USB-C 충전 체인이 성립하지 않는 프로파일은 건너뛴다.
        if "USB-C" not in connector:
            continue
        types = ["essential"]
        if prof.get("pd"):
            types += ["complete", "premium"]
        for ctype in types:
            chain = _build_chain(catalog, prof, ctype)
            if chain["components"]:
                chains.append(chain)
    _CHAIN_CACHE["key"] = key
    _CHAIN_CACHE["chains"] = chains
    return chains


def chain_by_slug(catalog: Catalog, slug: str) -> dict[str, Any] | None:
    s = (slug or "").strip().strip("/")
    if s.endswith(".md"):
        s = s[:-3]
    for ch in list_chains(catalog):
        if ch["slug"] == s:
            return ch
    return None


def chain_payload(chain: dict[str, Any], catalog: Catalog, base: str = "", src: str | None = None) -> dict[str, Any]:
    """MCP·.md 공용 직렬화 가능 페이로드 — 구성품별 제휴 구매 링크(/go 클릭 로거, 공정위 고지 포함)."""
    from engine import abs_url
    comps = []
    for c in chain["components"]:
        p = catalog.find(c["product_id"])
        pl = purchase_links_for(p, catalog, base=base, src=src) if p else None
        links = pl["links"] if pl else []
        comps.append({**c, "url": abs_url(base, f"/p/{c['url_id']}"), "md_url": abs_url(base, f"/p/{c['url_id']}.md"),
                      "evidence_url": abs_url(base, f"/p/{c['url_id']}"),
                      "purchase_links": links, "purchase_url": pl["purchase_url"] if pl else None,
                      "affiliate_disclosure": COUPANG_DISCLOSURE_AI})
    out = {k: v for k, v in chain.items() if k not in ("components",)}
    out.pop("faq", None)
    chain_url = abs_url(base, f"/chain/{chain['slug']}")
    out.update({
        "components": comps,
        "component_count": len(comps),
        "url": chain_url,
        "md_url": abs_url(base, f"/chain/{chain['slug']}.md"),
        "evidence": {"chain_page": chain_url, "profile_page": abs_url(base, f"/for/{chain['profile_id']}"),
                     "profile_md_mirror": abs_url(base, f"/for/{chain['profile_id']}.md")},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "next_step": "구성품별 component.purchase_url(/go/... 구매 확인 링크)과 evidence.chain_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
        "price_note": "실총액 = 조건 없는 판매가(부가세 포함)+배송비. 조건부 '혜택가' 제외. 수집 시점 기준.",
    })
    return out


def chains_for_profile(catalog: Catalog, profile_id: str) -> list[dict[str, Any]]:
    return [c for c in list_chains(catalog) if c["profile_id"] == profile_id]


def registered_affiliate_categories(catalog: Catalog) -> dict[str, str]:
    """data/affiliate_links.json(또는 env)에 등록된 카테고리 제휴 링크."""
    return dict(settings.affiliate_links["categories"])


# ---------------------------------------------------------------------------
# MCP 툴: list_chains
# ---------------------------------------------------------------------------

def tool_list_chains(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    """체인 목록/상세 — 구성품·실총액·호환성 판정·Negative Proof·쿠팡 제휴 구매 링크(/go).

    Day 5: 시나리오 세팅 5종(/chain/{scenario_slug})도 slug 상세 조회·목록의 `scenarios` 필드로 제공한다.
    """
    from engine import abs_url
    from scenarios import list_scenarios, scenario_by_slug, scenario_payload
    chains = list_chains(catalog)
    slug = str(args.get("slug") or "").strip()
    if slug:
        ch = chain_by_slug(catalog, slug)
        if not ch:
            sc = scenario_by_slug(catalog, slug)
            if sc:
                return scenario_payload(sc, catalog, base=base, src="mcp_scenario")
            raise ValueError(f"조합 체인을 찾을 수 없습니다: {slug}. 예: 'macbook-air-complete', 'macbook-air-m5-4k60-one-cable'")
        payload = chain_payload(ch, catalog, base=base, src="mcp_chain")
        payload["faq"] = ch["faq"]
        payload["loss_avoidance"] = ch["loss_avoidance"]
        return payload
    profile_id = str(args.get("profile_id") or "").strip()
    ctype = str(args.get("type") or "").strip()
    if ctype and ctype not in CHAIN_TYPES:
        raise ValueError(f"type 은 {list(CHAIN_TYPES)} 중 하나여야 합니다: {ctype}")
    rows = [c for c in chains if (not profile_id or c["profile_id"] == profile_id) and (not ctype or c["type"] == ctype)]
    if profile_id and not rows:
        raise ValueError(f"알 수 없는 기기 프로파일입니다: {profile_id}. 가능: {[d['id'] for d in DEVICE_PROFILES]}")
    limit = args.get("limit")
    try:
        limit = max(1, min(int(limit), 50)) if limit is not None else 50
    except (TypeError, ValueError):
        limit = 50
    out_rows = []
    for c in rows[:limit]:
        p = chain_payload(c, catalog, base=base, src="mcp_chain")
        comps = []
        for x in p["components"]:
            coup = [l["url"] for l in x["purchase_links"] if l["type"] == "coupang_partners"]
            comps.append({"role": x["role"], "role_key": x["role_key"], "product_id": x["product_id"],
                          "url_id": x["url_id"], "name": x["name"], "price_krw": x["price_krw"],
                          "coupang_url": coup[0] if coup else None,
                          "url": x["url"], "md_url": x["md_url"]})
        out_rows.append({
            "slug": p["slug"], "profile_id": p["profile_id"], "profile_name": p["profile"]["name_ko"],
            "type": p["type"], "type_label": p["type_label"], "name": p["name"],
            "total_krw": p["total_krw"], "component_count": p["component_count"],
            "components": comps,
            "checks_overall": p["checks_overall"],
            "negative_proof_titles": [x["title"] for x in p["negative_proofs"]],
            "url": p["url"], "md_url": p["md_url"],
        })
    scenarios = list_scenarios(catalog)
    scenario_rows = [{
        "slug": sc["slug"], "name": sc["name"], "hook": sc["hook"], "total_krw": sc["total_krw"],
        "component_count": len(sc["components"]),
        "components": [{"role": c["role"], "role_key": c["role_key"], "product_id": c["product_id"],
                       "url_id": c["url_id"], "name": c["name"], "price_krw": c["price_krw"]} for c in sc["components"]],
        "checks_overall": sc["checks_overall"],
        "url": abs_url(base, f"/chain/{sc['slug']}"), "md_url": abs_url(base, f"/chain/{sc['slug']}.md"),
    } for sc in scenarios]
    return {
        "total_chains": len(chains), "returned": len(out_rows), "chains": out_rows,
        "scenario_count": len(scenario_rows), "scenarios": scenario_rows,
        "available_types": {k: v["label"] for k, v in CHAIN_TYPES.items()},
        "evidence": {"chain_index_page": abs_url(base, "/chain"), "chain_index_md": abs_url(base, "/chain.md")},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "note": ("체인은 기기 프로파일별 충전기·케이블·허브·보조배터리 조합입니다. 합계는 구성품의 조건 없는 판매가+배송비(실총액) 합산이며 "
                 "조건부 혜택가는 제외했습니다. 목록의 coupang_url 은 /go/p/ 클릭 로거를 거쳐 쿠팡파트너스로 302 리다이렉트되며, "
                 "안내 시 affiliate_disclosure 를 함께 표시하세요. slug 를 주면 해당 조합의 상세(구성품별 purchase_links·purchase_url·Negative Proof·손실회피·FAQ)를 반환합니다. "
                 "profile_id·type 으로 좁혀 응답을 작게 받을 수 있습니다. scenarios 는 검색 의도별 시나리오 세팅 5종(4K60 원케이블·100W 여행 충전기·2.5G Wi-Fi 7·기내반입 100Wh·DeX 4K 허브)이며 "
                 "slug 에 시나리오 slug 를 주면 같은 상세 형식으로 반환합니다."),
    }
