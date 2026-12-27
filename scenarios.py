"""AI Mall — Day 5 Top 5 시나리오 롱테일 페이지(/chain/{slug}) — G-28-세부.

검색 의도가 뚜렷한 5개 '세팅'을 실측 카탈로그 상품으로 묶어 /chain/{slug} 로 신설한다.
(기존 기기 프로파일 체인 40개: /chain/{profile_id}-{essential|complete|premium})

 1. macbook-air-m5-4k60-one-cable   — 맥북 에어 M5 4K 60Hz 원케이블 세팅
 2. macbook-galaxy-s25-100w-travel   — 맥북 + 갤럭시 S25 100W 출장·여행 1충전기 세팅
 3. 2-5g-internet-wifi7-cat6a-chain  — 2.5G 인터넷 + Wi-Fi 7 공유기 + Cat6a 유선 체인
 4. flight-100wh-laptop-powerbank    — 기내반입 100Wh 미만 노트북 보조배터리 + 케이블 조합
 5. galaxy-tab-s11-dex-4k-hub        — 갤럭시탭 S11 DeX 4K 출력 허브·케이블 조합

각 시나리오는
  - 실제 카탈로그 상품(구성품: 실총액 = 조건 없는 판매가+배송비),
  - 호환성·충족 판정(checks)과 Negative Proof(함정·미지원 경고),
  - 구매 링크(/go/p/{url_id} 클릭 로거 — 개별 상품 제휴가 등록되면 자동 직행),
  - 상황별 대안(alternatives)·카탈로그에 없는 품목(not_in_catalog)의 규격 기준
을 담는다. 광고 스크립트는 사람용 HTML 렌더에서만 붙고 데이터·.md 미러에는 들어가지 않는다.
"""

from __future__ import annotations

from typing import Any

from chains import (
    _cable_chips,
    _charger_chips,
    _hub_chips,
    _overall_label,
    _powerbank_chips,
)
from charging import PROFILE_REFERENCE_NOTE, airline_powerbank_check, solve_charging_compatibility
from config import COUPANG_DISCLOSURE_AI
from schema import Catalog, key_specs, url_id, won

_SCENARIO_CACHE: dict[str, Any] = {"key": None, "items": []}

_STATUS_LABEL = {"pass": "통과", "warning": "주의", "fail": "불가", "unknown": "확인 불가", "info": "참고"}


# ---------------------------------------------------------------------------
# 공통 헬퍼
# ---------------------------------------------------------------------------

def _chk(check: str, status: str, detail: str) -> dict[str, str]:
    return {"check": check, "status": status, "status_label": _STATUS_LABEL.get(status, status), "detail": detail}


def _overall(checks: list[dict[str, str]]) -> str:
    st = [c["status"] for c in checks]
    if "fail" in st:
        return "incompatible"
    if "warning" in st:
        return "compatible_with_warnings"
    if "unknown" in st and not any(s == "pass" for s in st):
        return "unknown"
    if "unknown" in st:
        return "compatible_with_warnings"
    return "compatible"


def _need(catalog: Catalog, key: str) -> dict[str, Any]:
    p = catalog.find(key)
    if not p:
        raise KeyError(f"시나리오 구성 상품을 찾을 수 없습니다: {key}")
    return p


def _chips_for(p: dict[str, Any]) -> list[str]:
    cat, sp = p["category"], p["specs"]
    if cat == "charger":
        return _powerbank_chips(p) if sp.get("device_type") == "보조배터리" else _charger_chips(p)
    if cat == "cable":
        return _cable_chips(p)
    if cat == "hub":
        return _hub_chips(p)
    if cat == "router":
        chips = [str(sp.get("wifi_standard") or "Wi-Fi 미표기")]
        if sp.get("wireless_speed_mbps") is not None:
            chips.append(f"무선 {int(sp['wireless_speed_mbps']):,}Mbps")
        if sp.get("wired_speed_mbps") is not None:
            chips.append(f"유선 {sp['wired_speed_mbps'] / 1000:g}G")
        if sp.get("bands") is not None:
            chips.append(f"{sp['bands']}밴드")
        if sp.get("lan_ports") is not None:
            chips.append(f"LAN {sp['lan_ports']}포트")
        return chips
    if cat == "monitor":
        chips = [f"{sp.get('screen_inch'):g}인치" if sp.get("screen_inch") is not None else "인치 미표기"]
        res = str(sp.get("resolution") or "")
        if res == "3840x2160":
            chips.append("4K UHD")
        elif res:
            chips.append(res)
        if sp.get("refresh_hz") is not None:
            chips.append(f"{int(sp['refresh_hz'])}Hz")
        chips.append("USB-C" if sp.get("usb_c") else "USB-C 없음")
        if sp.get("usb_c_pd_w") is not None:
            chips.append(f"USB-C PD {int(sp['usb_c_pd_w'])}W")
        else:
            chips.append("USB-C PD 출력 미표기")
        if sp.get("hdmi_ports") is not None:
            chips.append(f"HDMI {sp['hdmi_ports']}")
        return chips
    if cat == "tablet":
        chips = []
        if sp.get("screen_inch") is not None:
            chips.append(f"{sp['screen_inch']:g}인치")
        if sp.get("ram_gb") is not None:
            chips.append(f"RAM {sp['ram_gb']}GB")
        if sp.get("storage_gb") is not None:
            chips.append(f"{sp['storage_gb']}GB")
        if sp.get("battery_mah") is not None:
            chips.append(f"{int(sp['battery_mah']):,}mAh")
        if sp.get("charging_w") is not None:
            chips.append(f"충전 {sp['charging_w']}W")
        return chips
    return [f"{k['label']} {k['value']}" for k in key_specs(p, 3)]


def _component(role_key: str, role: str, p: dict[str, Any], why: str) -> dict[str, Any]:
    pr = p["prices"]
    return {
        "role_key": role_key, "role": role,
        "product_id": p["id"], "url_id": url_id(p),
        "name": p["name_ko"], "brand": p.get("brand"), "category": p["category"],
        "sale_price_krw": pr.get("sale_price_krw"),
        "shipping_fee_krw": pr.get("shipping_fee_krw") or 0,
        "price_krw": pr.get("effective_price_krw"),
        "chips": _chips_for(p),
        "why": why,
        "key_specs": key_specs(p, 3),
        "source_url": p["source"]["url"],
        "retrieved_at": p["source"].get("retrieved_at"),
    }


def _alt(catalog: Catalog, url_key: str, note: str) -> dict[str, Any]:
    p = _need(catalog, url_key)
    pr = p["prices"]
    return {
        "product_id": p["id"], "url_id": url_id(p), "name": p["name_ko"], "category": p["category"],
        "price_krw": pr.get("effective_price_krw"), "chips": _chips_for(p)[:4], "note": note,
    }


def _candidate(p: dict[str, Any], note: str = "") -> dict[str, Any]:
    pr = p["prices"]
    sp = p["specs"]
    return {
        "product_id": p["id"], "url_id": url_id(p), "name": p["name_ko"], "brand": p.get("brand"),
        "price_krw": pr.get("effective_price_krw"), "sale_price_krw": pr.get("sale_price_krw"),
        "chips": _chips_for(p), "note": note,
        "flags": [k for k, v in p["flags"].items() if v is True and k in ("os_missing", "barebone")],
        "specs": {"screen_inch": sp.get("screen_inch"), "ram_gb": sp.get("ram_gb"),
                  "storage_gb": sp.get("storage_gb"), "charging_w": sp.get("charging_w"),
                  "weight_g": sp.get("weight_g")},
    }


def _charging_checks(catalog: Catalog, *, devices: list[str], charger_key: str,
                     cable_w: float | None = None, cable_a: float | None = None) -> tuple[list[dict[str, str]], dict[str, Any]]:
    args: dict[str, Any] = {"devices": devices, "charger_id": charger_key}
    if cable_w is not None:
        args["cable_max_w"] = cable_w
    if cable_a is not None:
        args["cable_max_a"] = cable_a
    res = dict(solve_charging_compatibility(catalog, args))
    checks = [{"check": c["check"], "status": c["status"], "status_label": _STATUS_LABEL.get(c["status"], c["status"]),
               "detail": c["detail"]} for c in (res.get("checks") or [])]
    return checks, res


# ---------------------------------------------------------------------------
# 시나리오 1 — 맥북 에어 M5 4K 60Hz 원케이블
# ---------------------------------------------------------------------------

def _s1(catalog: Catalog) -> dict[str, Any]:
    cable = _need(catalog, "cable-1087760")
    monitor = _need(catalog, "monitor-1223883")
    charger = _need(catalog, "charger-988497")
    comps = [
        _component("cable", "4K60 원케이블", cable,
                   "썬더볼트4 240W·40Gbps·8K@60Hz 표기 USB-C 케이블. 영상(DP Alt Mode)과 240W 전력·40Gbps 데이터를 한 가닥으로 보냅니다."),
        _component("monitor", "4K USB-C 모니터", monitor,
                   "27인치 4K UHD IPS 100Hz·USB-C 단자·USB 허브 내장. USB-C 한 케이블로 영상·데이터를 받는 모니터."),
        _component("charger", "65W PD 충전기", charger,
                   "65W PD·PPS·3포트(USB-C 2 + USB-A 1). 모니터 USB-C PD 출력이 표기되지 않았으므로 노트북 충전은 이 충전기로 보장합니다."),
    ]
    total = sum(c["price_krw"] for c in comps)
    ch_checks, _ = _charging_checks(catalog, devices=["macbook-air"], charger_key="charger-988497",
                                    cable_w=240, cable_a=5.0)
    checks = [
        _chk("케이블 영상 출력", "pass",
             "케이블 표기 8K@60Hz · 40Gbps(썬더볼트4) — 4K@60Hz 출력에 충분합니다. (USB 2.0 충전 전용 케이블은 영상 신호를 못 보낼 수 있음)"),
        _chk("모니터 해상도·주사율", "pass",
             f"3840×2160(4K UHD) · {int(monitor['specs']['refresh_hz'])}Hz · IPS — 4K 60Hz 출력이 가능한 패널입니다."),
        _chk("모니터 USB-C 단자", "pass", "USB-C 단자 있음 · USB 허브 내장 — USB-C 케이블 1개로 영상·데이터 연결."),
        _chk("모니터 USB-C PD 출력", "unknown",
             "판매 페이지에 USB-C PD 출력(W) 표기가 없어 충전 전력을 확정할 수 없습니다(추정하지 않음). 모니터가 노트북을 충전한다고 가정하지 말고 별도 65W 충전기를 쓰세요."),
        _chk("케이블 길이", "warning",
             f"{cable['specs']['length_m']:g}m — 모니터 받침대·암 바로 옆에 두는 경우에만 여유가 있습니다. 책상 뒤로 돌리려면 1.5m 케이블(베스프로드 BP-UC240W40G, 12,900원)을 고르세요."),
    ] + ch_checks
    overall = _overall(checks)
    return {
        "slug": "macbook-air-m5-4k60-one-cable",
        "name": "맥북 에어 M5 4K 60Hz 원케이블 세팅",
        "title": "맥북 에어 M5 4K 60Hz 원케이블 세팅 — 썬더볼트4 케이블·4K 모니터·65W 충전기 | AI 몰",
        "meta_description": "맥북 에어(M5)를 4K 60Hz 모니터에 USB-C 케이블 1개로 연결하는 세팅. 8K@60Hz·240W 썬더볼트4 케이블, USB-C 4K 모니터, 65W PD 충전기를 실측 스펙·실총액으로 검증합니다.",
        "hook": "USB-C 케이블 1개로 4K 60Hz 영상·데이터. 충전은 모니터 PD 출력이 표기되지 않아 65W 충전기로 따로 보장합니다.",
        "answer": [
            "맥북 에어를 4K 60Hz 모니터에 '케이블 한 개'로 붙이려면 ① 4K@60Hz(DP Alt Mode)를 표기한 USB-C 케이블, ② USB-C 단자가 있는 4K 모니터 두 가지가 핵심입니다. "
            "이 세팅은 8K@60Hz·40Gbps·240W를 표기한 썬더볼트4 케이블(11,400원)과 27인치 4K 100Hz USB-C 모니터 Dell P2725QE(579,000원)를 묶었습니다.",
            "모니터의 USB-C PD 출력(W)은 판매 페이지에 표기돼 있지 않아 '확인 불가'로 둡니다. 노트북 충전을 모니터에 맡기지 않도록 65W PD 충전기(44,900원)를 함께 담아 총 635,300원(실총액, 본체 제외)입니다.",
        ],
        "who": [
            "맥북 에어(M2·M3·M4·M5)를 27인치 4K 모니터에 케이블 하나로 연결하고 싶은 경우",
            "USB-C 충전 케이블과 영상 케이블을 따로 사지 않고 한 가닥으로 끝내려는 경우",
            "4K 30Hz로 떨어지는 허브·케이블을 피하고 싶은 경우",
        ],
        "keywords": ["맥북 에어 4K 60Hz", "맥북 에어 원케이블", "썬더볼트4 케이블 4K60", "USB-C 4K 모니터", "맥북 에어 외장 모니터"],
        "components": comps, "total_krw": total,
        "checks": checks, "checks_overall": overall, "checks_overall_label": _overall_label(overall),
        "checks_summary": "케이블 영상 출력·모니터 4K 60Hz·USB-C 단자·충전기 출력은 충족. 케이블 길이(0.4m)와 모니터 USB-C PD 출력 미표기는 주의.",
        "negative_proofs": [
            {"severity": "risk", "title": "충전 전용 C to C 케이블(USB 2.0)은 4K 60Hz가 안 될 수 있음",
             "detail": "데이터 0.48Gbps급 충전 케이블은 DisplayPort Alt Mode 영상 신호를 지원하지 않는 경우가 있습니다. 데이터 10Gbps 이상·영상 출력 표기(4K@60Hz·8K@60Hz)가 있는 케이블을 고르세요."},
            {"severity": "warn", "title": "4K 60Hz 모니터라도 USB-C 단자가 없으면 원케이블 불가",
             "detail": "삼성 뷰피니티 S7 S27H710 4K(329,000원)은 HDMI·DP만 있어 USB-C 한 가닥으로 연결할 수 없습니다. USB-C가 없는 모니터는 HDMI 케이블·허브가 추가로 필요합니다."},
            {"severity": "warn", "title": "0.4m 케이블 — 책상 배치에 따라 부족",
             "detail": "0.4m는 모니터 받침대·암 바로 옆에 놓았을 때만 여유가 있습니다. 케이블을 책상 뒤로 돌리거나 모니터를 멀리 두면 1.5m(베스프로드 12,900원)로 올리세요."},
            {"severity": "warn", "title": "모니터 USB-C PD 출력 미표기 — 노트북 충전 보장 안 됨",
             "detail": "이 모니터의 판매 페이지 스펙에는 USB-C PD 출력(W)이 없습니다. 모니터가 맥북 에어를 충전한다고 가정하지 말고 65W 충전기로 별도 충전하세요."},
            {"severity": "info", "title": "맥북 에어의 외장 디스플레이 지원 수는 기종·상태에 따라 다름",
             "detail": "맥북 에어 계열은 디스플레이를 연 상태·덮개를 닫은 상태에 따라 외장 디스플레이 지원이 다릅니다. M5의 정확한 사양은 애플 공식 문서를 확인하세요(충전 프로파일은 참고값)."},
            {"severity": "info", "title": "맥북 에어 본체는 합계에 포함되지 않음",
             "detail": "이 합계는 케이블·모니터·충전기만의 실총액입니다. 노트북 본체 가격은 별도입니다."},
        ],
        "loss_avoidance": [
            "4K@30Hz 허브·케이블을 사면 60Hz 모니터도 30Hz로 떨어져 마우스가 뚝뚝 끊깁니다 — 이 조합은 4K@60Hz 이상 표기 케이블만 고릅니다.",
            "충전 전용(USB 2.0) 케이블은 모니터에 '신호 없음'이 뜹니다 — 40Gbps·8K@60Hz 케이블 한 가닥으로 영상·데이터·전력을 같이 해결합니다.",
            "USB-C 모니터라도 PD 출력 표기가 없는 모델이 많아, 충전기까지 한 번에 맞춰야 노트북 전원 걱정이 없습니다.",
            "0.4m(11,400원)은 최저가지만 배치에 따라 1.5m(12,900원)가 필요합니다 — 책상 구조를 먼저 확인하세요.",
        ],
        "faq": [
            {"q": "맥북 에어 M5를 4K 60Hz 모니터에 케이블 1개로 연결할 수 있나요?",
             "a": "가능합니다. 단 ① 모니터에 USB-C(DP Alt Mode) 입력이 있어야 하고 ② 케이블이 4K@60Hz 영상 출력을 표기해야 합니다. 이 세팅은 8K@60Hz·40Gbps 썬더볼트4 케이블과 USB-C 4K 모니터를 묶었습니다."},
            {"q": "모니터에 꽂은 케이블 하나로 맥북 충전도 되나요?",
             "a": "모니터의 USB-C PD 출력(W)이 판매 페이지에 표기돼 있지 않아 확인 불가로 둡니다. 확실하게 하려면 65W PD 충전기를 함께 연결하세요. 이 조합에 포함된 65W 충전기(44,900원)로 맥북 에어 요구 최소 35W를 충족합니다."},
            {"q": "4K 60Hz가 안 나오고 30Hz로만 나올 때 원인은?",
             "a": "가장 흔한 원인은 ① 4K@30Hz급 허브, ② 영상 출력을 지원하지 않는 충전 전용 케이블, ③ 모니터 HDMI 단자가 1.4(4K@30Hz)인 경우입니다. 케이블 영상 표기(4K@60Hz·8K@60Hz)와 허브 max_video를 4K@60Hz로 맞추세요."},
            {"q": "0.4m 케이블은 너무 짧지 않나요?",
             "a": "모니터 바로 옆이면 충분하지만 책상 뒤로 돌리기엔 짧습니다. 1.5m 240W·40Gbps 케이블(베스프로드 BP-UC240W40G, 12,900원)이 1,500원 차이로 있으니 배치에 맞게 고르세요."},
        ],
        "alternatives": [
            _alt(catalog, "cable-1371940", "1.5m가 필요하면 — 240W·40Gbps·8K@60Hz, 12,900원"),
            _alt(catalog, "monitor-1364783", "USB-C 없는 4K 60Hz 최저가(329,000원) — HDMI·DP만이라 허브·HDMI 케이블이 필요"),
            _alt(catalog, "charger-1215877", "65W 3포트 + C to C 케이블 포함 15,190원 — 가성비 대안(동봉 케이블 정격 확인 필요)"),
            _alt(catalog, "cable-1228561", "썬더볼트5 0.8m 240W·120Gbps·8K@120Hz, 52,400원 — 차세대 상위 케이블"),
        ],
        "not_in_catalog": [],
        "device_candidates": [], "device_category": None, "device_category_name": None,
        "related": [
            {"label": "맥북 에어 충전 조합(/for)", "path": "/for/macbook-air", "note": "충전기·케이블·허브·보조배터리 조합"},
            {"label": "맥북 에어 완전체 체인", "path": "/chain/macbook-air-complete", "note": "충전기+케이블+허브+보조배터리 합계"},
            {"label": "모니터 USB-C 충전 가이드", "path": "/guides/monitor-usb-c-charging", "note": "PD 출력(W) 읽는 법"},
            {"label": "썬더볼트·USB4·USB-C 차이", "path": "/guides/thunderbolt-usb4-usbc-difference", "note": "40Gbps·120Gbps·240W 표기"},
            {"label": "USB-C 케이블 100W·240W 구별법", "path": "/guides/usb-c-cable-100w-240w", "note": "5A·E-Marker·60W 병목"},
        ],
        "profile_note": "맥북 에어 프로파일(참고값): 최소 35W·표기 최대 70W · USB-C PD · PPS 불필요.",
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


# ---------------------------------------------------------------------------
# 시나리오 2 — 맥북 + 갤럭시 S25 100W 출장·여행 1충전기
# ---------------------------------------------------------------------------

def _s2(catalog: Catalog) -> dict[str, Any]:
    charger = _need(catalog, "charger-1236260")
    cable = _need(catalog, "cable-1184476")
    comps = [
        _component("charger", "100W 멀티 충전기", charger,
                   "PD 100W·PPS·GaN·4포트(USB-C 3 + USB-A 1). 맥북 에어와 갤럭시 S25를 한 충전기로 동시에 충전하는 출장·여행용."),
        _component("cable", "5A 100W 케이블", cable,
                   "5A·100W·E-Marker·10Gbps 1m USB-C 케이블. 100W 출력을 60W로 제한하지 않도록 5A 케이블을 세트로."),
    ]
    total = sum(c["price_krw"] for c in comps)
    ch_checks, _ = _charging_checks(catalog, devices=["macbook-air", "galaxy-s"], charger_key="charger-1236260",
                                    cable_w=100, cable_a=5.0)
    checks = [
        _chk("케이블 5A·E-Marker", "pass",
             f"5A·최대 100W·E-Marker 표기 · {cable['specs']['length_m']:g}m · {cable['specs']['data_rate_gbps']:g}Gbps — 100W 충전기 출력을 병목 없이 그대로 보냅니다."),
        _chk("갤럭시 S25 PPS 초고속 충전", "pass",
             "충전기 PPS 지원 · 갤럭시 프로파일은 PPS 기반 초고속 충전(최소 25W·최대 45W) — PPS를 지원하지 않는 충전기로 바꾸면 최고 속도가 나오지 않습니다."),
        _chk("충전기 무게(여행)", "info",
             f"{charger['specs']['weight_g']:g}g — 100W 4포트 기준 무난한 무게입니다. 더 가벼운 3포트(벨킨 부스트차지 프로 100W, 185g, 79,900원)도 대안입니다."),
        _chk("접지형 플러그(해외)", "warning",
             "접지형(3핀) 충전기입니다 — 해외 출장·여행지에서는 국가별 변환 플러그(돼지코)가 필요합니다."),
    ] + ch_checks
    overall = _overall(checks)
    return {
        "slug": "macbook-galaxy-s25-100w-travel",
        "name": "맥북 + 갤럭시 S25 100W 출장·여행 1충전기 세팅",
        "title": "맥북 + 갤럭시 S25 100W 출장·여행 1충전기 세팅 — 100W PPS 4포트 충전기·5A 케이블 | AI 몰",
        "meta_description": "맥북 에어(35~70W)와 갤럭시 S25(25~45W PPS)를 충전기 1개로 함께 충전하는 출장·여행 세팅. PD 100W·PPS·4포트 충전기와 5A·E-Marker 100W 케이블을 실측 스펙으로 검증합니다.",
        "hook": "PD 100W·PPS·4포트 충전기 하나 + 5A 100W 케이블 = 맥북 에어와 갤럭시 S25를 출장·여행지에서 같이 충전.",
        "answer": [
            "맥북 에어(최소 35W·최대 70W)와 갤럭시 S25(최소 25W·최대 45W, PPS)를 충전기 한 개로 함께 충전하려면 ① PD 100W 이상, ② PPS 지원, ③ 포트 2개 이상이 조건입니다. "
            "이 세팅은 오피디 GaN PD 100W 4포트 충전기(39,900원)와 넷메이트 5A·100W 케이블(10,510원)로 총 50,410원입니다.",
            "100W 멀티 충전기의 포트별 출력 분배표는 판매 페이지에 없어 '확인 불가'로 둡니다. 맥북과 폰을 동시에 꽂으면 출력이 나뉠 수 있다는 점은 Negative Proof에 적었습니다.",
        ],
        "who": [
            "출장·여행에 맥북 에어와 갤럭시 S25를 함께 챙기는데 충전기를 하나로 줄이려는 경우",
            "100W 충전기를 샀는데 케이블 때문에 60W로 제한되는 상황을 피하려는 경우",
            "갤럭시 S25의 PPS 초고속 충전이 안 나와서 답답했던 경우",
        ],
        "keywords": ["맥북 갤럭시 100W 충전기", "출장 충전기 하나", "100W PPS 4포트 충전기", "5A 케이블 100W", "갤럭시 S25 초고속 충전기"],
        "components": comps, "total_krw": total,
        "checks": checks, "checks_overall": overall, "checks_overall_label": _overall_label(overall),
        "checks_summary": "출력(100W ≥ 35W)·최대 속도·PPS·동시 충전 포트(4 ≥ 2)·케이블(100W 5A)은 충족. 동시 충전 시 출력 분배와 해외 접지 플러그는 주의.",
        "negative_proofs": [
            {"severity": "warn", "title": "동시 충전 시 출력 분배 미확인 — 100W는 '한 포트만 쓸 때' 기준일 수 있음",
             "detail": "멀티 포트 충전기의 포트별 출력 분배표(allocation matrix)는 판매 페이지에 없어 추정하지 않습니다. 맥북+갤럭시를 함께 꽂으면 출력이 나뉠 수 있습니다(예: 맥북 65W·폰 25W 등은 제조사 분배표 확인)."},
            {"severity": "risk", "title": "3A 케이블을 물리면 100W가 60W로 제한",
             "detail": "100W 송출에는 5A·E-Marker(100W) 또는 240W EPR 케이블이 필요합니다. 집에 있는 아무 C to C 케이블이 3A(60W)급이면 맥북이 60W로 묶입니다."},
            {"severity": "warn", "title": "PPS가 없는 100W 충전기를 사면 갤럭시 S25가 느려짐",
             "detail": "갤럭시 S25는 PPS 기반 초고속 충전(프로파일 최대 45W)을 씁니다. 100W라도 PPS 표기가 없는 충전기는 기본 PD 속도로만 충전됩니다."},
            {"severity": "warn", "title": "접지형 플러그 — 해외에서 변환 플러그 필요",
             "detail": "이 충전기는 접지형(3핀) 한국형 플러그입니다. 출장·여행 국가의 콘센트에 맞는 변환 플러그를 함께 챙기세요."},
            {"severity": "info", "title": "1m 케이블 — 침대·콘센트 거리가 멀면 부족",
             "detail": "호텔·출장지 콘센트가 멀면 2m 케이블(하이퍼 100W 2m, 7,400원)을 하나 더 챙기는 편이 편합니다."},
            {"severity": "info", "title": "충전기·케이블만의 금액(노트북·폰 본체 미포함)",
             "detail": "이 합계는 충전기와 케이블만의 실총액입니다."},
        ],
        "loss_avoidance": [
            "100W 충전기에 3A(60W) 케이블을 물리면 맥북이 60W로 묶입니다 — 5A·E-Marker 케이블(10,510원)까지 세트로 담아 100W를 끝까지 씁니다.",
            "PPS 표기가 없는 100W 충전기를 사면 갤럭시 S25가 25W/45W 초고속 충전을 못 합니다 — PPS를 확인하고 골랐습니다.",
            "출장지에서 충전기를 두 개 챙기면 무게·콘센트 모두 부담 — 4포트 충전기 하나로 맥북·폰·이어폰·워치를 한 번에.",
            "동시 충전 시 출력이 나뉠 수 있어, 맥북을 빠르게 채워야 할 때는 100W를 한 포트에 몰아 쓰는 편이 좋습니다.",
        ],
        "faq": [
            {"q": "맥북 에어와 갤럭시 S25를 충전기 한 개로 같이 충전할 수 있나요?",
             "a": "네. PD 100W·PPS·4포트 충전기(오피디 GaN 100W, 39,900원)로 두 기기를 동시에 꽂을 수 있습니다. 다만 포트별 출력 분배표는 판매 페이지에 없어 '한 포트 100W' 기준이며, 동시 사용 시 출력이 나뉠 수 있습니다."},
            {"q": "100W 충전기면 갤럭시 S25도 45W로 충전되나요?",
             "a": "갤럭시 S25의 충전 속도는 충전기 출력이 아니라 PPS 지원과 기기 자체 상한(프로파일 최대 45W, 모델에 따라 25W)에 따릅니다. 이 충전기는 PPS를 지원하므로 조건을 충족합니다."},
            {"q": "5A 케이블이 꼭 필요한가요?",
             "a": "100W를 쓰려면 5A·E-Marker 케이블이 필요합니다. 3A 케이블은 60W로 제한됩니다. 이 세팅의 넷메이트 케이블은 5A·100W·E-Marker 표기(10,510원)입니다."},
            {"q": "출장·여행에서 충전기 무게는 얼마나 되나요?",
             "a": "오피디 100W 4포트는 246g입니다. 더 가벼운 벨킨 부스트차지 프로 100W 3포트(185g, 79,900원)도 있으니 무게를 우선하면 그쪽을 고르세요."},
        ],
        "alternatives": [
            _alt(catalog, "charger-1287204", "벨킨 100W 3포트 PD 3.1, 185g, 79,900원 — 경량 대안"),
            _alt(catalog, "charger-918886", "Goda 100W 3포트(USB-C 2 + USB-A 1) PPS, 41,400원"),
            _alt(catalog, "cable-1228527", "하이퍼 100W 2m, 7,400원 — 긴 케이블이 필요할 때"),
            _alt(catalog, "charger-1125683", "20000mAh 45W 보조배터리(약 74Wh, 기내 반입 가능) 42,300원 — 비행기·장거리용"),
        ],
        "not_in_catalog": [],
        "device_candidates": [], "device_category": None, "device_category_name": None,
        "related": [
            {"label": "갤럭시 S24·S25 충전 조합(/for)", "path": "/for/galaxy-s", "note": "25W PPS 기준 충전 조합"},
            {"label": "맥북 에어 충전 조합(/for)", "path": "/for/macbook-air", "note": "35~70W PD 기준"},
            {"label": "PPS와 갤럭시 초고속 충전", "path": "/guides/pps-galaxy-fast-charging", "note": "25W·45W 충전기와 5A 케이블"},
            {"label": "GaN 멀티 충전기 포트 분배", "path": "/guides/gan-multiport-charger-ports", "note": "65W·100W를 나눠 쓸 때"},
            {"label": "충전기 W만 보면 안 되는 이유", "path": "/guides/charging-hub-compatibility", "note": "PD·PPS·5A·Wh 정리"},
        ],
        "profile_note": "충전 프로파일(참고값): 맥북 에어 최소 35W·최대 70W / 갤럭시 S25 최소 25W·최대 45W·PPS.",
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


# ---------------------------------------------------------------------------
# 시나리오 3 — 2.5G 인터넷 + Wi-Fi 7 공유기 + Cat6a 유선 체인
# ---------------------------------------------------------------------------

def _s3(catalog: Catalog) -> dict[str, Any]:
    router = _need(catalog, "router-1397094")
    hub = _need(catalog, "hub-1385864")
    comps = [
        _component("router", "Wi-Fi 7 공유기(2.5G 유선)", router,
                   "Wi-Fi 7·유선 최대 2.5Gbps·LAN 4포트·USB·VPN. 2.5G 회선을 받는 Wi-Fi 7 공유기 중 최저가(103,600원)."),
        _component("hub", "USB-C 유선 허브", hub,
                   "7포트 멀티허브(HDMI 2개·듀얼 4K@60Hz·유선 LAN·USB 3.2 10Gbps). 노트북·태블릿을 유선으로 붙일 때. ※ 유선 LAN 속도 표기는 없어 2.5G를 보장하지 않습니다."),
    ]
    total = sum(c["price_krw"] for c in comps)
    mini_pcs = [p for p in catalog.by_category.get("mini-pc", [])
                if (p["specs"].get("lan_speed_mbps") or 0) >= 2500]
    mini_pcs.sort(key=lambda p: (p["prices"].get("effective_price_krw") or 10**9))
    candidates = [_candidate(p, "2.5G 유선 LAN" + (" · Wi-Fi 7" if p["specs"].get("wifi_standard") == "Wi-Fi 7" else ""))
                  for p in mini_pcs[:4]]
    checks = [
        _chk("공유기 Wi-Fi 세대", "pass",
             "Wi-Fi 7(802.11be) · 2.4+5GHz 2밴드 · 무선 최대 4,800Mbps 표기."),
        _chk("공유기 유선 포트 속도", "pass",
             "유선 최대 2.5Gbps 표기 · LAN 4포트 · WAN 1포트 — 2.5G 인터넷 회선을 그대로 받을 수 있습니다."),
        _chk("6GHz 밴드(Wi-Fi 7 트라이밴드)", "info",
             "이 모델은 2밴드(2.4·5GHz)입니다. 6GHz 밴드가 필요하면 BE9400QCA(239,000원, 트라이밴드·2.5G)를 고르세요."),
        _chk("Cat6a 랜케이블", "unknown",
             "컴퓨존 수집 카탈로그 180종에 랜케이블·스위치가 없어 상품 링크를 만들지 않았습니다. 2.5GBASE-T는 Cat5e 이상에서 100m까지 동작하고, 10G까지 볼 때 Cat6a(500MHz)를 권장합니다."),
        _chk("2.5G 스위치(허브)", "unknown",
             "2.5G 스위치도 카탈로그에 없습니다. 유선 기기가 3대 이상이면 2.5G 스위치를 별도로 확인하세요."),
        _chk("USB-C 허브 유선 LAN 속도", "unknown",
             "NX-UC71MH는 유선 LAN 포트가 있지만 속도(1G/2.5G) 표기가 없어 2.5G를 보장하지 않습니다(1Gbps인 경우가 많음)."),
    ]
    overall = _overall(checks)
    return {
        "slug": "2-5g-internet-wifi7-cat6a-chain",
        "name": "2.5G 인터넷 + Wi-Fi 7 공유기 + Cat6a 유선 체인",
        "title": "2.5G 인터넷 + Wi-Fi 7 공유기 + Cat6a 체인 — 2.5G 유선 공유기와 랜케이블 기준 | AI 몰",
        "meta_description": "2.5Gbps 인터넷 회선을 살리는 Wi-Fi 7 공유기(유선 2.5G 포트)와 Cat6a 랜케이블·2.5G 유선 기기 구성. 공유기 실측 가격·유선 포트 속도·밴드 차이를 비교합니다.",
        "hook": "2.5G 회선을 살리려면 공유기의 '유선 포트 2.5G' 표기부터. Wi-Fi 7 2.5G 공유기 최저가와 Cat6a·스위치 기준을 정리했습니다.",
        "answer": [
            "2.5G 인터넷을 제대로 쓰려면 ① 공유기의 유선 포트(WAN/LAN)가 2.5G 이상, ② 랜케이블은 Cat5e 이상(10G 대비는 Cat6a), ③ 유선으로 붙이는 기기의 LAN도 2.5G여야 합니다. "
            "이 세팅은 유선 2.5Gbps·Wi-Fi 7·LAN 4포트인 ipTIME BE5100 PLUS(103,600원)와 유선 LAN이 있는 USB-C 허브 NX-UC71MH(32,800원)로 총 136,400원입니다.",
            "컴퓨존 수집 카탈로그(180종)에는 랜케이블·2.5G 스위치가 없어 상품 링크를 만들지 않고 규격 기준만 안내합니다. Wi-Fi 7 6GHz 밴드와 2.5G 유선은 별개이므로 아래 대안 목록에서 트라이밴드 모델과 비교하세요.",
        ],
        "who": [
            "2.5G 인터넷(또는 2.5G 모뎀) 회선을 신청했는데 공유기·랜선이 1G로 묶여 있는 경우",
            "Wi-Fi 7 공유기 중 유선 포트가 2.5G인 모델을 찾는 경우",
            "NAS·데스크톱·미니PC를 2.5G 유선으로 연결하려는 경우",
        ],
        "keywords": ["2.5G 공유기", "Wi-Fi 7 공유기 2.5G", "Cat6a 랜선", "2.5G 인터넷 공유기 추천", "ipTIME BE5100 PLUS"],
        "components": comps, "total_krw": total,
        "checks": checks, "checks_overall": overall, "checks_overall_label": _overall_label(overall),
        "checks_summary": "Wi-Fi 7·유선 2.5Gbps·LAN 4포트는 충족. Cat6a 랜케이블·2.5G 스위치·USB-C 허브의 유선 LAN 속도는 확인 불가.",
        "negative_proofs": [
            {"severity": "risk", "title": "모델명의 무선 속도(BE5100)와 유선 2.5G는 별개",
             "detail": "이 모델의 무선 속도 표기는 4,800Mbps, 유선 포트 최대는 2.5Gbps입니다. 인터넷 회선이 1G라면 2.5G 유선의 이점은 내부망(NAS·PC 간)에서만 나옵니다."},
            {"severity": "warn", "title": "Wi-Fi 7이라도 6GHz 밴드가 없는 2밴드 모델이 있음",
             "detail": "BE5100 PLUS는 2.4·5GHz 2밴드입니다. 6GHz(Wi-Fi 7 트라이밴드)가 필요하면 BE9400QCA(239,000원)나 TUF BE9400(299,000원)을 고르세요."},
            {"severity": "warn", "title": "Cat6a 랜케이블·2.5G 스위치는 카탈로그에 없음 — 링크 없음",
             "detail": "이 카탈로그(컴퓨존 180종)에는 랜케이블·스위치가 없습니다. 2.5GBASE-T는 Cat5e 이상에서 100m까지 동작하고, 10G까지 고려하면 Cat6a(500MHz·10Gbps)를 고르세요."},
            {"severity": "warn", "title": "2.5G 랜을 쓰려면 상대 기기의 유선 포트도 2.5G여야",
             "detail": "노트북의 유선 LAN이 1G면 2.5G 공유기에 꽂아도 1G로 연결됩니다. USB-C 허브의 유선 LAN도 1G인 경우가 많아 속도 표기를 확인해야 합니다(아래 기기 후보는 2.5G LAN 미니PC)."},
            {"severity": "info", "title": "Cat5(100Mbps) 케이블만 피하세요",
             "detail": "벽·책상 뒤에 오래된 Cat5 랜선 하나가 섞이면 그 구간이 100Mbps로 떨어집니다. Cat5e 이상인지 케이블 피복 표기를 확인하세요."},
            {"severity": "info", "title": "공유기·허브만의 금액(유선 기기 본체 미포함)",
             "detail": "2.5G 유선을 받는 미니PC·데스크톱 본체는 합계에 포함되지 않습니다."},
        ],
        "loss_avoidance": [
            "Wi-Fi 7 공유기라도 유선 포트가 1G인 모델이 있습니다 — 2.5G 회선을 들였다면 유선 최대 2.5G 표기를 반드시 확인.",
            "2.5G LAN이 1G인 노트북을 유선으로 붙이면 1G로 떨어집니다 — 2.5G LAN 미니PC(아래 기기 후보)나 2.5G 랜카드를 함께.",
            "Cat5(100Mbps) 랜선 하나가 섞이면 전체 구간이 100Mbps로 떨어질 수 있습니다 — Cat5e 이상, 10G 대비는 Cat6a.",
            "트라이밴드(6GHz)가 필요하면 BE5100 PLUS(103,600원)가 아니라 BE9400QCA(239,000원) — 무선 기기 수·거리를 먼저 보세요.",
        ],
        "faq": [
            {"q": "2.5G 인터넷인데 왜 1G만 나오나요?",
             "a": "공유기 유선 포트(WAN/LAN), 랜케이블(Cat5e 이상), 연결 기기의 LAN(2.5G) 세 구간이 모두 2.5G를 지원해야 합니다. 하나라도 1G면 1G로 협상됩니다."},
            {"q": "Cat6a 랜선이 꼭 필요한가요?",
             "a": "2.5Gbps(2.5GBASE-T)는 Cat5e 이상에서 100m까지 동작하므로 Cat6a가 필수는 아닙니다. 다만 10Gbps까지 고려하거나 길이가 길다면 Cat6a(500MHz)를 권장합니다. Cat5(100Mbps) 케이블만 피하세요."},
            {"q": "Wi-Fi 7 공유기 중 2.5G 유선 포트가 있는 모델은?",
             "a": "이 카탈로그 기준 ipTIME BE5100 PLUS(103,600원)·BE9400QCA(239,000원)·TUF Gaming BE9400(299,000원)이 유선 2.5G, ROG GS-BE7200X(279,000원)·BE19000QCA(479,000원)는 유선 10G를 표기합니다."},
            {"q": "USB-C 허브로 2.5G 유선을 쓸 수 있나요?",
             "a": "이 카탈로그의 USB-C 허브들은 유선 LAN 속도(1G/2.5G)를 표기하지 않아 2.5G를 보장할 수 없습니다. 2.5G 유선은 2.5G LAN이 있는 기기(미니PC 등)나 별도 2.5G 스위치·어댑터로 연결하세요."},
        ],
        "alternatives": [
            _alt(catalog, "router-1302707", "트라이밴드(2.4·5·6GHz)·2.5G 유선, 239,000원"),
            _alt(catalog, "router-1295722", "TUF Gaming BE9400 — 트라이밴드·2.5G 유선·LAN 3포트, 299,000원"),
            _alt(catalog, "router-1295721", "ROG GS-BE7200X — 2밴드·유선 10G·LAN 5포트, 279,000원"),
            _alt(catalog, "router-1347297", "ipTIME BE19000QCA — 4밴드·유선 10G, 479,000원"),
            _alt(catalog, "router-1023285", "티피링크 Omada ER707-M2 — 2.5G·6 WAN VPN 라우터(무선 없음), 272,000원"),
        ],
        "not_in_catalog": [
            {"item": "Cat6a 랜케이블", "note": "카탈로그(컴퓨존 수집 180종)에 랜케이블이 없어 링크하지 않습니다. 구매 기준: Cat6a(500MHz·10Gbps·최대 100m) 또는 2.5G만 필요하면 Cat5e 이상."},
            {"item": "2.5G 스위치(허브)", "note": "카탈로그에 2.5G 스위치가 없습니다. 유선 기기가 3대 이상이면 2.5G 스위치(포트 수·전원 어댑터·팬 유무 확인)를 별도로 고르세요."},
        ],
        "device_candidates": candidates, "device_category": "mini-pc", "device_category_name": "2.5G LAN 미니PC",
        "related": [
            {"label": "공유기 카테고리", "path": "/c/router", "note": "실측 공유기 12종"},
            {"label": "Wi-Fi 7·2.5G WAN 공유기 가이드", "path": "/guides/router-wifi7-25g-setup", "note": "회선 속도부터 확인"},
            {"label": "미니PC 홈서버·NAS 가이드", "path": "/guides/minipc-home-server-nas", "note": "2.5G LAN·NVMe 슬롯"},
            {"label": "미니PC 카테고리", "path": "/c/mini-pc", "note": "2.5G LAN 미니PC 포함 15종"},
        ],
        "profile_note": "2.5Gbps 유선(2.5GBASE-T)은 Cat5e 이상에서 100m까지 동작합니다(IEEE 802.3bz). 10GBASE-T는 Cat6a(500MHz)를 권장합니다.",
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


# ---------------------------------------------------------------------------
# 시나리오 4 — 기내반입 100Wh 미만 노트북 보조배터리 + 케이블
# ---------------------------------------------------------------------------

def _s4(catalog: Catalog) -> dict[str, Any]:
    pb = _need(catalog, "charger-1125683")
    cable = _need(catalog, "cable-1184476")
    air = airline_powerbank_check(capacity_mah=pb["specs"]["capacity_mah"])
    comps = [
        _component("powerbank", "노트북 보조배터리", pb,
                   f"20,000mAh → 약 {air['wh']}Wh(3.7V 환산) · PD 45W · PPS · USB-C 3포트 · 402g. 100Wh 이하라 항공사 승인 없이 기내 반입."),
        _component("cable", "5A 100W 케이블", cable,
                   "5A·100W·E-Marker·10Gbps 1m USB-C 케이블. 45W 보조배터리 출력을 병목 없이 보내고, 나중에 100W 충전기와도 씁니다."),
    ]
    total = sum(c["price_krw"] for c in comps)
    ch_checks, _ = _charging_checks(catalog, devices=["macbook-air"], charger_key="charger-1125683",
                                    cable_w=100, cable_a=5.0)
    checks = [
        _chk("보조배터리 용량·Wh", "pass",
             f"20,000mAh ÷ 1000 × 3.7V = 약 {air['wh']}Wh — {air['label']}."),
        _chk("기내 반입 기준(100Wh)", "pass",
             "100Wh 이하 보조배터리는 항공사 승인 없이 기내 반입(휴대)만 허용됩니다. 위탁 수하물(화물칸)에는 넣을 수 없습니다."),
        _chk("보조배터리 무게", "info",
             f"{pb['specs']['weight_g']:g}g — 배낭 무게에 더해집니다. 더 가벼운 10,000mAh(37Wh) 모델은 노트북 1회 충전이 빠듯합니다."),
    ] + ch_checks
    overall = _overall(checks)
    return {
        "slug": "flight-100wh-laptop-powerbank",
        "name": "기내반입 100Wh 미만 노트북 보조배터리 + 케이블 조합",
        "title": "기내반입 100Wh 미만 노트북 보조배터리 + 케이블 조합 — 20,000mAh(74Wh)·45W | AI 몰",
        "meta_description": "비행기에서 노트북을 충전할 보조배터리. 20,000mAh=약 74Wh(100Wh 이하 기내 반입 가능), PD 45W 출력, 5A·E-Marker 케이블 조합을 Wh 계산과 함께 검증합니다.",
        "hook": "20,000mAh = 약 74Wh → 100Wh 이하 기내 반입 가능. PD 45W로 맥북 에어 충전, 5A 케이블까지 세트로.",
        "answer": [
            "보조배터리의 기내 반입 기준은 mAh가 아니라 Wh입니다. Wh = mAh ÷ 1000 × 3.7V로 계산하면 20,000mAh는 약 74.0Wh로 100Wh 이하 — 항공사 승인 없이 기내 반입(휴대)만 허용됩니다. "
            "이 세팅은 20,000mAh·PD 45W·PPS 보조배터리(42,300원)와 넷메이트 5A·100W 케이블(10,510원), 총 52,810원입니다.",
            "45W 출력은 맥북 에어의 요구 최소 35W를 충족하지만 표기 최대 70W에는 못 미쳐 '정상 충전, 최대 속도 아님'입니다. 최대 속도를 원하면 165W·20,000mAh(74Wh, 89,900원) 대안을 보세요.",
        ],
        "who": [
            "장거리 비행·출장에서 노트북을 보조배터리로 충전하려는 경우",
            "20000mAh·27000mAh 같은 mAh 표기를 Wh로 바꿔 기내 반입 가능 여부를 확인하려는 경우",
            "보조배터리 출력(45W)과 케이블 정격이 맞는지 헷갈리는 경우",
        ],
        "keywords": ["기내 반입 보조배터리 100Wh", "20000mAh Wh", "노트북 보조배터리 비행기", "45W 보조배터리 맥북", "보조배터리 기내 반입 기준"],
        "components": comps, "total_krw": total,
        "checks": checks, "checks_overall": overall, "checks_overall_label": _overall_label(overall),
        "checks_summary": f"{air['wh']}Wh(100Wh 이하)·기내 반입 가능·45W ≥ 35W·케이블 100W 5A 충족. 45W < 표기 최대 70W(최대 속도 아님)와 402g 무게는 참고.",
        "negative_proofs": [
            {"severity": "risk", "title": "100Wh 초과는 항공사 승인, 160Wh 초과는 반입 불가",
             "detail": "Wh = mAh ÷ 1000 × 3.7V. 20,000mAh=74.0Wh · 27,000mAh≈99.9Wh · 30,000mAh≈111.0Wh(승인 필요) · 160Wh 초과(약 43,243mAh 이상)는 반입 불가가 일반 원칙입니다."},
            {"severity": "risk", "title": "보조배터리는 위탁 수하물 금지 — 기내 휴대만",
             "detail": "체크인 수하물(화물칸)에 넣을 수 없습니다. 기내 반입(휴대)만 허용되는 것이 일반 원칙입니다."},
            {"severity": "warn", "title": "45W 출력은 맥북 에어 최대 70W에 못 미침",
             "detail": "맥북 에어 요구 최소 35W는 충족해 정상 충전되지만, 표기 최대 70W보다 낮아 최대 속도 충전은 되지 않습니다. 최대 속도를 원하면 165W·20,000mAh(74Wh, 89,900원) 모델을 보세요."},
            {"severity": "warn", "title": "'PD 45W'와 '최대 45W' 표기는 다름 — PD 출력(W) 표기 확인",
             "detail": "보조배터리 스펙은 '최대 출력'만 표기하고 PD 출력은 따로 없는 경우가 있습니다(예: 20100mAh 220W 모델은 PD 출력 표기 없음). 노트북 충전은 PD 출력 표기를 기준으로 고르세요."},
            {"severity": "info", "title": "45W에는 3A 케이블도 되지만 5A를 권장",
             "detail": "45W(20V)는 3A 케이블로도 충전됩니다. 다만 나중에 100W 충전기를 쓰면 5A·E-Marker 케이블이 필요하고 가격 차이가 작아 5A(10,510원)를 세트로 담았습니다."},
            {"severity": "info", "title": "항공사·국가별 규정이 다를 수 있음",
             "detail": "ICAO/IATA 일반 원칙 기준이며, 항공사별로 개수 제한·승인 절차가 다를 수 있습니다. 최종 판단은 이용 항공사 규정을 확인하세요."},
            {"severity": "info", "title": "보조배터리·케이블만의 금액(노트북 본체 미포함)",
             "detail": "이 합계는 보조배터리와 케이블만의 실총액입니다."},
        ],
        "loss_avoidance": [
            "30,000mAh(약 111Wh) 이상은 100Wh를 넘어 항공사 승인이 필요합니다 — 20,000mAh(74Wh)가 '승인 없는 기내 반입' 구간의 표준입니다.",
            "PD 출력이 25W·20W뿐인 보조배터리는 맥북 에어가 '충전 중' 표시는 떠도 배터리가 천천히 줄 수 있습니다 — PD 45W 이상을 고르세요.",
            "케이블을 따로 안 챙기면 기내·호텔에서 못 씁니다 — 5A 100W 케이블(10,510원)을 세트로 담았습니다.",
            "20,000mAh·45W는 402g — 무게를 줄이려면 10,000mAh(37Wh) 모델이지만 노트북은 한 번 충전하기 빠듯합니다.",
        ],
        "faq": [
            {"q": "20,000mAh 보조배터리는 비행기 기내 반입이 되나요?",
             "a": "됩니다. 20,000mAh는 약 74.0Wh(3.7V 환산)로 100Wh 이하입니다. 항공사 승인 없이 기내 반입(휴대)만 가능하며 위탁 수하물에는 넣을 수 없습니다."},
            {"q": "100Wh를 넘는 보조배터리는 몇 mAh부터인가요?",
             "a": "Wh = mAh ÷ 1000 × 3.7V 기준으로 100Wh는 약 27,028mAh입니다. 27,000mAh(99.9Wh)까지는 승인 없이 반입 가능하고, 100Wh 초과~160Wh 이하는 항공사 승인이 필요하며 160Wh(약 43,243mAh) 초과는 반입 불가가 일반 원칙입니다."},
            {"q": "45W 보조배터리로 맥북 에어를 충전할 수 있나요?",
             "a": "네. 맥북 에어 요구 최소 35W 이상이므로 정상 충전됩니다. 다만 표기 최대 70W보다 낮아 최대 속도 충전은 아닙니다. 165W·20,000mAh(89,900원) 모델이면 최대 속도에 가깝게 충전합니다."},
            {"q": "보조배터리 케이블은 아무거나 써도 되나요?",
             "a": "45W 충전에는 3A 케이블도 충분하지만, 100W 충전기와 함께 쓰거나 PD 입력 100W를 쓰려면 5A·E-Marker 케이블이 필요합니다. 가격 차이가 작아 5A 케이블을 권장합니다."},
        ],
        "alternatives": [
            _alt(catalog, "charger-1312148", "넥소드 165W·20,000mAh(74Wh)·PPS, 89,900원 — 맥북 최대 속도 대안"),
            _alt(catalog, "charger-1312147", "넥소드 45W·20,000mAh(74Wh)·일체형 케이블, 46,900원"),
            _alt(catalog, "charger-1405359", "프라임 파워뱅크 20100mAh(74.4Wh)·220W, 140,900원 — PD 출력 표기 없음(확인 필요)"),
            _alt(catalog, "charger-1337873", "10,000mAh(37Wh)·25W, 33,550원 — 가벼운 휴대용(노트북은 느림)"),
            _alt(catalog, "cable-1228527", "하이퍼 100W 2m, 7,400원 — 긴 케이블"),
        ],
        "not_in_catalog": [],
        "device_candidates": [], "device_category": None, "device_category_name": None,
        "related": [
            {"label": "기내 보조배터리 Wh 계산기", "path": "/tools/airline-battery-wh", "note": "mAh·Wh 즉시 환산"},
            {"label": "기내 보조배터리 Wh 가이드", "path": "/guides/airline-powerbank-wh", "note": "100Wh·160Wh 기준"},
            {"label": "맥북 에어 충전 조합(/for)", "path": "/for/macbook-air", "note": "35~70W PD 기준"},
            {"label": "맥북 에어 완전체 체인", "path": "/chain/macbook-air-complete", "note": "충전기+케이블+허브+보조배터리"},
            {"label": "충전기 W만 보면 안 되는 이유", "path": "/guides/charging-hub-compatibility", "note": "PD·PPS·5A·Wh 정리"},
        ],
        "profile_note": "Wh = mAh ÷ 1000 × V(3.7V 환산). 항공사·국가별 규정이 다를 수 있고, 보조배터리는 위탁 수하물 금지·기내 반입만 허용이 일반 원칙입니다.",
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


# ---------------------------------------------------------------------------
# 시나리오 5 — 갤럭시탭 S11 DeX 4K 출력 허브·케이블
# ---------------------------------------------------------------------------

def _s5(catalog: Catalog) -> dict[str, Any]:
    hub = _need(catalog, "hub-1224164")
    charger = _need(catalog, "charger-1221060")
    cable = _need(catalog, "cable-1184476")
    comps = [
        _component("hub", "4K@60Hz HDMI 허브", hub,
                   "Ugreen U-35999 6in1 멀티허브 — HDMI 1개(4K@60Hz)·PD 입력 100W·USB 3.2 10Gbps·USB-C 2 + USB-A 2. DeX 화면을 4K 60Hz로 뽑으면서 충전까지."),
        _component("charger", "45W PD 충전기", charger,
                   "45W PD·PPS·단일 USB-C. 갤럭시 탭 S11 프로파일(요구 45W)을 그대로 충족하는 최저가 45W 충전기(29,880원)."),
        _component("cable", "5A 100W 케이블", cable,
                   "5A·100W·E-Marker·10Gbps 1m USB-C 케이블. 허브 PD 입력 100W와 충전기 45W 구간에서 병목을 막습니다."),
    ]
    total = sum(c["price_krw"] for c in comps)
    ch_checks, _ = _charging_checks(catalog, devices=["galaxy-tab"], charger_key="charger-1221060",
                                    cable_w=100, cable_a=5.0)
    checks = [
        _chk("허브 영상 출력(HDMI)", "pass",
             "HDMI 1포트 · 4K@60Hz 표기 — DeX 데스크톱 모드를 4K 60Hz 모니터로 출력할 수 있는 사양입니다."),
        _chk("허브 PD 패스스루 입력", "pass",
             "PD 입력 100W 표기 — 충전기(45W)를 허브에 꽂아 태블릿 충전과 HDMI 출력을 동시에. 다만 태블릿에 실제 공급되는 W는 표기·분배표가 없어 추정하지 않습니다."),
        _chk("허브 USB 속도", "pass", "USB 3.2 · 10Gbps 표기 · 총 6포트(USB-C 2 · USB-A 2 · HDMI 1 · PD 입력)."),
        _chk("허브 유선 LAN", "info", "이 허브는 유선 LAN(이더넷) 포트가 없습니다. 유선이 필요하면 NX-UC71MH 7in1(32,800원, 이더넷·듀얼 4K@60Hz)을 고르세요."),
        _chk("DeX 외장 디스플레이 해상도", "info",
             "DeX 외장 디스플레이 출력은 태블릿의 USB-C(DisplayPort Alt Mode) 지원에 의존하며, 해상도·주사율은 태블릿·모니터·케이블 조합에 따라 달라집니다. 판매 페이지 스펙에 표기가 없어 참고값으로 둡니다."),
    ] + ch_checks
    overall = _overall(checks)
    tabs = [_need(catalog, "tablet-1272832"), _need(catalog, "tablet-1228119"), _need(catalog, "tablet-1228107")]
    candidates = [_candidate(t, "갤럭시탭 S11" if t["product_no"] == "1272832" else "45W 충전 표기 태블릿") for t in tabs]
    return {
        "slug": "galaxy-tab-s11-dex-4k-hub",
        "name": "갤럭시탭 S11 DeX 4K 출력 허브·케이블 조합",
        "title": "갤럭시탭 S11 DeX 4K 출력 허브·케이블 조합 — 4K@60Hz HDMI 허브·45W 충전기·5A 케이블 | AI 몰",
        "meta_description": "갤럭시탭 S11을 DeX 데스크톱 모드로 4K 모니터에 연결하는 4K@60Hz HDMI 허브·45W PD 충전기·5A 케이블 조합. PD 패스스루와 USB 3.2 10Gbps를 실측 스펙으로 검증합니다.",
        "hook": "DeX 4K 60Hz는 4K@60Hz 표기 허브 + PD 패스스루 + 45W 충전기. 4K@30Hz 허브(14,000원)와 헷갈리지 마세요.",
        "answer": [
            "갤럭시탭 S11을 DeX 데스크톱 모드로 4K 60Hz 모니터에 붙이려면 ① HDMI 4K@60Hz를 표기한 USB-C 허브, ② PD 패스스루(허브에 충전기 연결)가 필요합니다. "
            "이 세팅은 4K@60Hz·PD 입력 100W·USB 3.2 10Gbps 허브(Ugreen U-35999 6in1, 39,900원), 갤럭시탭 요구 45W를 충족하는 45W PD 충전기(29,880원), 5A·100W 케이블(10,510원)로 총 80,290원입니다.",
            "4K@30Hz 허브(예: CM-C5IN1 14,000원)를 사면 DeX가 30Hz로 떨어져 마우스가 끊깁니다. 허브 PD 입력 100W는 '입력' 표기이며 태블릿에 공급되는 W는 표기가 없어 추정하지 않습니다.",
        ],
        "who": [
            "갤럭시탭 S11을 DeX 데스크톱 모드로 4K 모니터·키보드·마우스에 붙이려는 경우",
            "4K@30Hz 허브를 샀다가 60Hz가 안 나와 답답했던 경우",
            "DeX 쓰는 동안 태블릿이 충전되지 않아 배터리가 줄어드는 경우",
        ],
        "keywords": ["갤럭시탭 S11 DeX", "DeX 4K 60Hz 허브", "갤럭시탭 허브 추천", "4K@60Hz HDMI 허브 PD", "갤럭시탭 45W 충전기"],
        "components": comps, "total_krw": total,
        "checks": checks, "checks_overall": overall, "checks_overall_label": _overall_label(overall),
        "checks_summary": "허브 4K@60Hz·PD 입력 100W·USB 3.2 10Gbps와 45W 충전기(요구 45W 충족)는 통과. 유선 LAN 없음·DeX 해상도는 참고.",
        "negative_proofs": [
            {"severity": "risk", "title": "4K@30Hz 허브를 사면 DeX가 30Hz로 떨어짐",
             "detail": "카탈로그 USB-C 허브 17종 중 HDMI max_video가 4K@60Hz 이상으로 표기된 모델은 일부뿐입니다. 4K@30Hz(케이블메이트 CM-C5IN1 14,000원 등)와 반드시 구분하세요."},
            {"severity": "warn", "title": "허브 PD '입력 100W' ≠ 태블릿에 공급되는 100W",
             "detail": "허브 표기는 PD 입력 W이고, 실제 태블릿·노트북에 전달되는 W는 표기·분배표가 없어 추정하지 않습니다. 이 조합은 45W 충전기로 태블릿 요구 45W를 맞추도록 구성했습니다."},
            {"severity": "warn", "title": "PD 입력 표기가 없는 허브 주의",
             "detail": "넥시 NX-UC71MH 7in1(32,800원)은 HDMI 2개·유선 LAN·듀얼 4K@60Hz가 좋지만 PD 입력(W) 표기가 없어, 충전하면서 쓰기엔 불리할 수 있습니다(확인 불가)."},
            {"severity": "warn", "title": "갤럭시탭 S11은 45W 충전 — 25W 충전기로는 절반 수준",
             "detail": "태블릿 프로파일(참고값) 기준 요구 45W·최대 45W입니다. 25W 충전기를 쓰면 정상 충전은 되지만 최대 속도는 나오지 않습니다."},
            {"severity": "info", "title": "4K 60Hz를 우선하려면 모니터도 4K 60Hz 이상·HDMI 2.0",
             "detail": "허브가 4K@60Hz여도 모니터 HDMI 입력이 1.4(4K@30Hz)면 30Hz로 떨어집니다. 모니터 스펙의 최대 주사율을 확인하세요."},
            {"severity": "info", "title": "허브·충전기·케이블만의 금액(태블릿 본체 미포함)",
             "detail": "갤럭시탭 S11 본체는 아래 '이 조합이 맞는 태블릿' 후보에 있으며 합계와 별도입니다."},
        ],
        "loss_avoidance": [
            "4K@30Hz 허브(14,000원)와 4K@60Hz 허브(39,900원) 차이 — 30Hz면 마우스·스크롤이 뚝뚝 끊깁니다.",
            "PD 패스스루가 없는 허브를 사면 DeX 쓰는 동안 태블릿이 충전되지 않아 배터리가 계속 줄어듭니다 — PD 입력 100W 표기 허브.",
            "45W 충전기(29,880원)를 맞추지 않으면 25W 충전기로는 갤럭시탭 S11의 45W 충전이 나오지 않습니다.",
            "5A 케이블(10,510원)이 아니면 충전기 45W·허브 PD 입력 100W 구간에서 병목이 생길 수 있습니다.",
        ],
        "faq": [
            {"q": "갤럭시탭 S11을 DeX로 4K 60Hz 모니터에 연결할 수 있나요?",
             "a": "허브가 HDMI 4K@60Hz를 표기하고, 태블릿이 USB-C DisplayPort Alt Mode 출력을 지원하면 연결됩니다. 이 세팅의 허브는 4K@60Hz·PD 입력 100W 표기 모델입니다. 해상도·주사율은 태블릿·모니터 조합에 따라 달라질 수 있습니다."},
            {"q": "DeX를 쓰면서 태블릿을 충전할 수 있나요?",
             "a": "네. PD 패스스루가 있는 허브에 45W 충전기를 꽂으면 HDMI 출력과 충전을 동시에 합니다. 단 허브 PD 입력 100W는 입력 표기이며 태블릿에 전달되는 W는 표기 없어 추정하지 않습니다."},
            {"q": "4K@60Hz 허브가 4K@30Hz 허브와 뭐가 다른가요?",
             "a": "HDMI 출력의 최대 주사율입니다. 4K@30Hz 허브(예: CM-C5IN1 14,000원)는 4K에서 초당 30프레임만 보내 마우스 움직임이 끊겨 보입니다. DeX 데스크톱 용도라면 4K@60Hz 표기 허브를 고르세요."},
            {"q": "유선 인터넷을 쓰고 싶은데 어떤 허브를 골라야 하나요?",
             "a": "이 조합의 허브(U-35999)는 유선 LAN 포트가 없습니다. 유선이 필요하면 넥시 NX-UC71MH 7in1(32,800원, 이더넷·듀얼 4K@60Hz)을 고르세요. 단 PD 입력 W 표기는 없습니다."},
        ],
        "alternatives": [
            _alt(catalog, "hub-1209300", "UNO U-35998 6in1 4K@60Hz·PD 100W, 35,900원 — 저렴한 대안"),
            _alt(catalog, "hub-1385864", "넥시 NX-UC71MH 7in1 — 듀얼 4K@60Hz·유선 LAN, 32,800원(PD 입력 표기 없음)"),
            _alt(catalog, "hub-1389187", "넥시 NX-6IN1DOCK — 4K@120Hz·PD 100W·유선 LAN, 42,800원"),
            _alt(catalog, "hub-1154048", "NEXTU 도크존 2297TCH-8K — 10포트·8K@30Hz·유선 LAN, 40,600원"),
            _alt(catalog, "hub-1192601", "케이블메이트 CM-C5IN1 5in1 — 4K@30Hz·PD 100W, 14,000원(DeX 4K 60Hz엔 부적합)"),
        ],
        "not_in_catalog": [],
        "device_candidates": candidates, "device_category": "tablet", "device_category_name": "갤럭시탭",
        "related": [
            {"label": "갤럭시 탭 충전 조합(/for)", "path": "/for/galaxy-tab", "note": "45W PD 기준 조합"},
            {"label": "갤럭시 탭 완전체 체인", "path": "/chain/galaxy-tab-complete", "note": "충전기+케이블+허브+보조배터리"},
            {"label": "USB-C 허브·도킹 가이드", "path": "/guides/usb-c-hub-docking-guide", "note": "HDMI·유선 LAN·PD 패스스루"},
            {"label": "대학생 태블릿 가이드", "path": "/guides/tablet-for-students", "note": "화면·RAM·배터리·무게"},
            {"label": "충전기 65W vs 100W", "path": "/guides/charger-pd-wattage", "note": "PD 출력 맞추기"},
        ],
        "profile_note": "태블릿 프로파일(참고값): 갤럭시 탭 S10·S11 요구 최소 45W·최대 45W · USB-C PD.",
        "retrieved_at": catalog.retrieved_at or catalog.generated_at,
    }


_BUILDERS = [_s1, _s2, _s3, _s4, _s5]
SCENARIO_SLUGS = [
    "macbook-air-m5-4k60-one-cable",
    "macbook-galaxy-s25-100w-travel",
    "2-5g-internet-wifi7-cat6a-chain",
    "flight-100wh-laptop-powerbank",
    "galaxy-tab-s11-dex-4k-hub",
]


# ---------------------------------------------------------------------------
# 공개 API
# ---------------------------------------------------------------------------

def list_scenarios(catalog: Catalog) -> list[dict[str, Any]]:
    key = (id(catalog), catalog.retrieved_at, catalog.generated_at, len(catalog.products))
    if _SCENARIO_CACHE["key"] == key and _SCENARIO_CACHE["items"]:
        return _SCENARIO_CACHE["items"]
    items = [b(catalog) for b in _BUILDERS]
    _SCENARIO_CACHE["key"] = key
    _SCENARIO_CACHE["items"] = items
    return items


def scenario_by_slug(catalog: Catalog, slug: str) -> dict[str, Any] | None:
    s = (slug or "").strip().strip("/")
    if s.endswith(".md"):
        s = s[:-3]
    for sc in list_scenarios(catalog):
        if sc["slug"] == s:
            return sc
    return None


def scenario_payload(sc: dict[str, Any], catalog: Catalog, base: str = "", src: str | None = None) -> dict[str, Any]:
    """MCP·.md 공용 직렬화 — 구성품별 /go/p 구매 링크·공정위 고지 포함."""
    from engine import abs_url
    from engine import purchase_links_for
    comps = []
    for c in sc["components"]:
        p = catalog.find(c["product_id"])
        pl = purchase_links_for(p, catalog, base=base, src=src) if p else None
        links = pl["links"] if pl else []
        comps.append({**c, "url": abs_url(base, f"/p/{c['url_id']}"), "md_url": abs_url(base, f"/p/{c['url_id']}.md"),
                      "evidence_url": abs_url(base, f"/p/{c['url_id']}"),
                      "purchase_links": links, "purchase_url": pl["purchase_url"] if pl else None,
                      "affiliate_disclosure": COUPANG_DISCLOSURE_AI})
    alts = []
    for a in sc.get("alternatives") or []:
        p = catalog.find(a["product_id"])
        pl = purchase_links_for(p, catalog, base=base, src=src) if p else None
        alts.append({**a, "url": abs_url(base, f"/p/{a['url_id']}"), "md_url": abs_url(base, f"/p/{a['url_id']}.md"),
                     "purchase_links": (pl["links"] if pl else []), "purchase_url": pl["purchase_url"] if pl else None})
    cands = []
    for c in sc.get("device_candidates") or []:
        p = catalog.find(c["product_id"])
        pl = purchase_links_for(p, catalog, base=base, src=src) if p else None
        cands.append({**c, "url": abs_url(base, f"/p/{c['url_id']}"),
                      "purchase_url": pl["purchase_url"] if pl else None})
    page = abs_url(base, f"/chain/{sc['slug']}")
    out = {k: v for k, v in sc.items() if k not in ("components", "alternatives", "device_candidates", "related")}
    out.update({
        "components": comps, "component_count": len(comps),
        "alternatives": alts, "device_candidates": cands,
        "related": [{**r, "url": abs_url(base, r["path"])} for r in sc.get("related") or []],
        "url": page, "md_url": abs_url(base, f"/chain/{sc['slug']}.md"),
        "evidence": {"scenario_page": page, "md_mirror": abs_url(base, f"/chain/{sc['slug']}.md")},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "price_note": "실총액 = 조건 없는 판매가(부가세 포함)+배송비. 조건부 '혜택가' 제외. 수집 시점 기준.",
        "device_profile_reference_note": PROFILE_REFERENCE_NOTE,
        "next_step": "구성품별 component.purchase_url(/go/... 구매 확인 링크)과 url(시나리오 페이지)을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
    })
    return out
