"""AI Mall MVP — 충전·확장 호환성 솔버 + 기내 보조배터리 Wh 계산기 (G-17 반영).

- 기기 프로파일 15종(제조사 공개 사양·일반 통용 기준을 정리한 '참고용' 프로파일; reference_only=True)
- 충전기/보조배터리 실측 카탈로그 스펙(PD 출력·최대 출력·PPS·포트·용량·무게)과 비교해
  (1) 출력 충족 여부, (2) PPS 필요 여부, (3) 포트 수, (4) 동시 충전 시 포트 분배표 미확인(추정 금지),
  (5) 보조배터리 Wh 및 기내 반입 기준(ICAO/IATA 일반 원칙)을 판정한다.
- 예산 최적화(optimize_gear_bundle): 요구 전력·포트·PPS·예산을 만족하는 충전기를 CSP 방식 전수 평가로 고른다.
"""

from __future__ import annotations

from typing import Any

from config import COUPANG_DISCLOSURE_AI, settings
from engine import (_price_summary, _value_bounds, _value_score, abs_url, affiliate_target_for_category,
                    clamp, go_category_path, go_url, purchase_links_for, score_product)
from schema import Catalog
from ssot import (AIRLINE, airline_verdict as _ssot_airline_verdict,
                  powerbank_wh as _ssot_powerbank_wh)
from taxonomy import category_label

# ---------------------------------------------------------------------------
# 기기 프로파일 15종 (참고용)
# ---------------------------------------------------------------------------
# required_w: 정상 동작/권장 최소 충전 전력, max_w: 표기 최대 충전 전력(참고),
# pd: USB-C PD 필요, pps: PPS 지원 시 고속충전(갤럭시 등)
DEVICE_PROFILES: list[dict[str, Any]] = [
    {"id": "iphone-usbc", "name_ko": "아이폰 15·16 (USB-C)", "required_w": 20, "max_w": 27, "pd": True, "pps": False,
     "connector": "USB-C", "note": "USB-C PD 20W 이상 권장"},
    {"id": "galaxy-s", "name_ko": "갤럭시 S24·S25", "required_w": 25, "max_w": 45, "pd": True, "pps": True,
     "connector": "USB-C", "note": "25W 초고속 충전(PD PPS 기준)"},
    {"id": "galaxy-tab", "name_ko": "갤럭시 탭 S10·S11", "required_w": 45, "max_w": 45, "pd": True, "pps": False,
     "connector": "USB-C", "note": "45W 고속 충전 표기 모델 기준"},
    {"id": "ipad-usbc", "name_ko": "아이패드 (USB-C)", "required_w": 20, "max_w": 30, "pd": True, "pps": False,
     "connector": "USB-C", "note": "USB-C PD 20W 이상 권장"},
    {"id": "macbook-air", "name_ko": "맥북 에어 (M2·M3)", "required_w": 35, "max_w": 70, "pd": True, "pps": False,
     "connector": "USB-C", "note": "35W 이상 어댑터로 일반 충전, 67~70W로 더 빠른 충전"},
    {"id": "macbook-pro-14", "name_ko": "맥북 프로 14", "required_w": 96, "max_w": 96, "pd": True, "pps": False,
     "connector": "USB-C", "note": "96W 전원 어댑터 기준"},
    {"id": "ultrabook", "name_ko": "사무용 초소형 노트북 (USB-C PD)", "required_w": 45, "max_w": 65, "pd": True, "pps": False,
     "connector": "USB-C", "note": "45W 이상 PD 충전이 일반적"},
    {"id": "galaxybook", "name_ko": "갤럭시북 (USB-C PD)", "required_w": 65, "max_w": 65, "pd": True, "pps": False,
     "connector": "USB-C", "note": "65W PD 충전 기준(모델별 상이)"},
    {"id": "gaming-laptop", "name_ko": "게이밍 노트북 (PD 보조충전)", "required_w": 100, "max_w": 140, "pd": True, "pps": False,
     "connector": "USB-C", "note": "전용 DC 어댑터(180W+)가 별도로 필요하며 USB-C는 보조·유지 전원 기준"},
    {"id": "steam-deck", "name_ko": "스팀 덱", "required_w": 45, "max_w": 45, "pd": True, "pps": False,
     "connector": "USB-C", "note": "45W USB-C PD"},
    {"id": "switch", "name_ko": "닌텐도 스위치", "required_w": 39, "max_w": 39, "pd": True, "pps": False,
     "connector": "USB-C", "note": "USB-C PD 15V 2.6A(약 39W)"},
    {"id": "powerbank-self", "name_ko": "보조배터리 자체 충전", "required_w": 45, "max_w": 100, "pd": True, "pps": False,
     "connector": "USB-C", "note": "보조배터리 입력(자가 충전) 전력 기준"},
    {"id": "earbuds", "name_ko": "무선 이어폰·헤드셋", "required_w": 5, "max_w": 10, "pd": False, "pps": False,
     "connector": "USB-C", "note": "소전력 충전(일반 5W)"},
    {"id": "smartwatch", "name_ko": "스마트워치", "required_w": 5, "max_w": 10, "pd": False, "pps": False,
     "connector": "무선(자기)", "note": "전용 무선 충전기가 필요한 경우가 많음"},
    {"id": "tablet-android", "name_ko": "안드로이드 태블릿 (USB-C PD)", "required_w": 30, "max_w": 45, "pd": True, "pps": False,
     "connector": "USB-C", "note": "30~45W PD 기준(제품별 상이)"},
]
PROFILE_BY_ID = {d["id"]: d for d in DEVICE_PROFILES}
PROFILE_REFERENCE_NOTE = (
    "기기 프로파일은 제조사 공개 사양·일반 통용 기준을 정리한 참고값입니다. 같은 기종도 연식·모델에 따라 다를 수 있으니 "
    "정확한 충전 전력은 기기 설명서·제조사 문서를 확인하세요."
)


def list_device_profiles() -> list[dict[str, Any]]:
    return [dict(d, reference_only=True) for d in DEVICE_PROFILES]


def _resolve_profile(device: Any) -> dict[str, Any]:
    if isinstance(device, dict):
        p = dict(device)
        p.setdefault("name_ko", p.get("name") or "사용자 정의 기기")
        p.setdefault("required_w", p.get("max_w") or 0)
        p.setdefault("max_w", p.get("required_w"))
        p.setdefault("pd", True)
        p.setdefault("pps", False)
        p["reference_only"] = True
        return p
    if isinstance(device, str):
        d = PROFILE_BY_ID.get(device)
        if d:
            return dict(d, reference_only=True)
        # 이름 부분 일치
        for x in DEVICE_PROFILES:
            if device in x["name_ko"]:
                return dict(x, reference_only=True)
        raise ValueError(f"알 수 없는 기기 프로파일: {device}. 가능: {[d['id'] for d in DEVICE_PROFILES]}")
    raise ValueError("device 또는 devices 는 프로파일 id(문자열) 또는 {name, required_w, max_w, pps} 객체여야 합니다.")


# ---------------------------------------------------------------------------
# 기내 보조배터리 Wh 계산
# ---------------------------------------------------------------------------

def powerbank_wh(capacity_mah: float, voltage: float = AIRLINE["default_voltage_v"]) -> float:
    """SSOT: ``ssot.powerbank_wh`` — Wh = mAh ÷ 1000 × V."""
    return _ssot_powerbank_wh(capacity_mah, voltage)


def airline_powerbank_check(*, capacity_mah: float | None = None, voltage: float | None = None, wh: float | None = None) -> dict[str, Any]:
    voltage = AIRLINE["default_voltage_v"] if voltage is None else voltage
    if wh is None:
        if capacity_mah is None:
            raise ValueError("capacity_mah 또는 wh 중 하나는 필요합니다.")
        wh = powerbank_wh(capacity_mah, voltage)
    wh = round(float(wh), 1)
    # SSOT thresholds (ssot.AIRLINE): 100 Wh / 160 Wh · 3.7 V default.
    verdict = _ssot_airline_verdict(wh)
    if verdict == "allowed":
        label = "기내 반입 가능(항공사 승인 없이)"
        detail = "100Wh 이하 보조배터리는 일반적으로 기내 반입(휴대)만 허용됩니다. 위탁 수하물(화물칸)에는 넣을 수 없습니다."
    elif verdict == "airline_approval_required":
        label = "항공사 승인 필요(100Wh 초과 ~ 160Wh 이하)"
        detail = "100Wh를 넘고 160Wh 이하이면 항공사 승인이 필요하며, 보통 1인당 2개까지 여유 물량으로 반입할 수 있습니다. 예약 전 항공사에 승인 여부를 확인하세요."
    else:
        label = "기내 반입 불가(160Wh 초과)"
        detail = "160Wh를 넘는 보조배터리는 일반 여객기 기내 반입이 허용되지 않습니다."
    from_2027 = _ssot_airline_verdict(wh, post_2027=True)
    note_2027 = None
    if verdict == "airline_approval_required":
        note_2027 = ("2027-01-01부터 시행되는 IATA DGR 68판에서는 100Wh를 초과하는 보조배터리가 여객·승무원 휴대 자체가 금지됩니다 "
                     "(100Wh 상한). 100~160Wh 승인 제도는 2026-12-31까지의 한시 규정입니다.")
    return {
        "capacity_mah": int(capacity_mah) if capacity_mah is not None else None,
        "voltage_v": float(voltage),
        "wh": wh,
        "formula": "Wh = mAh ÷ 1000 × V" + (f" = {int(capacity_mah)} ÷ 1000 × {voltage} = {wh}Wh" if capacity_mah is not None else ""),
        "verdict": verdict,
        "label": label,
        "detail": detail,
        "from_2027_verdict": from_2027,
        "note_2027": note_2027,
        "rules_reference": {
            "basis": "ICAO/IATA 리튬이온 배터리 일반 원칙(보조배터리·여분 배터리)",
            "thresholds_wh": {
                "allowed_without_approval_max": AIRLINE["no_approval_max_wh"],
                "with_airline_approval_max": AIRLINE["approval_max_wh"],
                "forbidden_above": AIRLINE["approval_max_wh"],
            },
            "note": "항공사·국가별 규정이 다를 수 있고, 보조배터리는 위탁 수하물 금지·기내 반입만 허용이 일반 원칙입니다. 최종 판단은 이용 항공사 규정을 확인하세요.",
            "rule_observed_at": AIRLINE["rule_observed_at"],
            "iata_dgr68_effective": AIRLINE["iata_dgr68_effective"],
        },
    }


# ---------------------------------------------------------------------------
# 충전 호환성 솔버
# ---------------------------------------------------------------------------

def _cable_included(value: Any) -> bool:
    """'미포함(분리형)'을 '포함'으로 오인하지 않도록."""
    s = str(value or "")
    return "포함" in s and "미포함" not in s


def _charger_output(ch: dict[str, Any]) -> tuple[int | None, int | None]:
    sp = ch["specs"]
    pd = sp.get("pd_output_w")
    mx = sp.get("max_output_w")
    return pd, mx


def solve_charging_compatibility(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    devices_in = args.get("devices") or ([args.get("device")] if args.get("device") else [])
    if not devices_in:
        raise ValueError("device(기기 프로파일 id) 또는 devices 리스트가 필요합니다. 예: 'macbook-air', 'galaxy-s'")
    devices = [_resolve_profile(d) for d in devices_in]
    ch_key = args.get("charger_id") or args.get("product_id")
    if not ch_key:
        raise ValueError("charger_id(카탈로그 상품 id)가 필요합니다. 예: 'charger-1345295'")
    ch = catalog.find(str(ch_key))
    if not ch:
        raise ValueError(f"충전기 상품을 찾을 수 없습니다: {ch_key}")
    if ch["category"] != "charger":
        raise ValueError(f"충전기/보조배터리 카테고리 상품이 아닙니다: {ch['category']}")

    sp = ch["specs"]
    pd_w, max_w = _charger_output(ch)
    usb_c_ports = sp.get("usb_c_ports")
    ports_total = sp.get("ports_total")
    pps = sp.get("pps") is True
    checks: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str, evidence: dict[str, Any] | None = None) -> None:
        checks.append({"check": name, "status": status, "detail": detail, "evidence": evidence or {}})

    req_max = max(int(d["required_w"]) if isinstance(d.get("required_w"), (int, float)) else 0 for d in devices)
    wants_pps = any(bool(d.get("pps")) for d in devices)
    needs_pd = any(bool(d.get("pd")) for d in devices)

    # 1) 포트 종류
    if usb_c_ports is None and sp.get("device_type") == "충전기" and not sp.get("pd_version"):
        add("USB-C 포트", "unknown", "USB-C 포트 수 표기가 없어 연결 가능 여부를 확정할 수 없습니다.")
    elif usb_c_ports is not None and usb_c_ports < 1 and pd_w is None:
        add("USB-C 포트", "fail", "USB-C 포트가 없어 USB-C PD 기기를 충전할 수 없습니다.")
    elif usb_c_ports:
        add("USB-C 포트", "pass", f"USB-C 포트 {usb_c_ports}개" + (f" (총 {ports_total}포트)" if ports_total else ""), {"usb_c_ports": usb_c_ports, "ports_total": ports_total})
    elif pd_w is not None:
        add("USB-C 포트", "pass", "PD 출력 표기가 있어 USB-C 포트가 있는 것으로 판단됩니다(포트 수 표기 없음).")
    else:
        add("USB-C 포트", "unknown", "포트 구성이 표기되지 않았습니다.")

    # 2) 출력
    if pd_w is None and max_w is None:
        add("출력", "unknown", "PD 출력·최대 출력 표기가 없어 충전 가능 여부를 확정할 수 없습니다.")
    else:
        eff = pd_w if pd_w is not None else max_w
        names = ", ".join(f"{d['name_ko']}({d['required_w']}W 필요)" for d in devices)
        if eff >= req_max:
            add("출력 충족", "pass", f"충전기 PD/최대 출력 {eff}W ≥ 필요 최대 {req_max}W — {names}", {"charger_w": eff, "required_w": req_max})
        elif (max_w or 0) >= req_max and (pd_w or 0) < req_max:
            add("출력 충족", "warning",
                f"충전기 총 최대 출력은 {max_w}W이지만 PD 출력은 {pd_w}W로 표기되어 있습니다. PD 기기 기준 필요 최대 {req_max}W — 한 포트에서 최대 출력이 나오지 않거나 부족할 수 있습니다.",
                {"charger_pd_w": pd_w, "charger_max_w": max_w, "required_w": req_max})
        else:
            add("출력 충족", "warning",
                f"충전기 출력 {eff}W < 필요 최대 {req_max}W — 충전은 되지만 느리거나 전원 유지가 어려울 수 있습니다.", {"charger_w": eff, "required_w": req_max})

    # 3) 최대 속도 여유
    max_need = max(int(d.get("max_w") or d["required_w"]) for d in devices)
    eff = pd_w if pd_w is not None else max_w
    if eff is not None:
        if eff >= max_need:
            add("최대 충전 속도", "pass", f"충전기 {eff}W ≥ 기기 표기 최대 {max_need}W — 최대 속도 충전이 가능합니다(케이블이 충분한 전류를 지원할 때).")
        elif eff >= req_max:
            add("최대 충전 속도", "info", f"충전기 {eff}W로 정상 충전은 가능하지만, 기기 표기 최대 {max_need}W보다 낮아 최대 속도는 나오지 않습니다.")
        else:
            add("최대 충전 속도", "warning", f"충전기 {eff}W < 기기 표기 최대 {max_need}W.")

    # 4) PPS
    if wants_pps:
        if pps:
            add("PPS", "pass", "충전기가 PPS를 지원합니다 — 갤럭시 등 PPS 기반 초고속 충전에 유리합니다.")
        else:
            add("PPS", "warning", "기기 프로파일이 PPS 기반 고속 충전(갤럭시 등)을 쓰지만 충전기 스펙에 PPS 표기가 없습니다. 기본 PD 충전은 가능하며 최고 속도가 나오지 않을 수 있습니다.")

    # 5) 포트 수 / 동시 충전
    if len(devices) > 1:
        if ports_total is None:
            add("동시 충전 포트", "unknown", f"기기 {len(devices)}대를 동시에 충전하려는데 충전기 총 포트 수가 표기되지 않았습니다.")
        elif ports_total >= len(devices):
            add("동시 충전 포트", "pass", f"기기 {len(devices)}대, 총 {ports_total}포트 — 포트 수는 충분합니다.")
        else:
            add("동시 충전 포트", "warning", f"기기 {len(devices)}대인데 총 {ports_total}포트로 부족합니다.")
        add("동시 충전 시 출력 분배", "unknown",
            "여러 포트를 동시에 쓸 때의 포트별 출력 분배표(allocation matrix)는 판매 페이지 스펙에 없어 추정하지 않습니다. 최대 출력은 '한 포트만 쓸 때' 기준일 수 있으므로 판매처·제조사 분배표를 확인하세요.")

    # 6) 케이블
    cable_included = sp.get("cable_included")
    cable_arg = args.get("cable")
    cable_amps = args.get("cable_max_a") or (cable_arg.get("max_a") if isinstance(cable_arg, dict) else None)
    cable_w = args.get("cable_max_w") or (cable_arg.get("max_w") if isinstance(cable_arg, dict) else None)
    if cable_amps is not None or cable_w is not None:
        if eff is not None:
            watts = float(cable_amps) * 20.0 if cable_amps is not None else None
            rated = cable_w if cable_w is not None else watts
            if rated is not None and rated < eff:
                add("케이블", "warning", f"케이블 정격 {rated:.0f}W가 충전기 {eff}W보다 낮아 케이블이 병목이 됩니다. 100W 충전에는 5A·20V(또는 240W EPR) 케이블이 필요합니다.")
            else:
                add("케이블", "pass", f"케이블 정격({rated:.0f}W)이 충전기 출력({eff}W)을 지원합니다.")
        else:
            add("케이블", "unknown", "충전기 출력 표기가 없어 케이블 정격과의 관계를 확정할 수 없습니다.")
    else:
        if _cable_included(cable_included):
            add("케이블", "pass", f"충전기에 케이블이 포함된 구성입니다({cable_included}).")
        elif eff and eff >= 100:
            add("케이블", "warning", f"충전기 최대 출력이 {eff}W인데 판매 페이지 표기는 '{cable_included or '케이블 미표기'}'입니다. 100W 이상을 내리려면 5A 케이블을 별도로 준비해야 합니다.")
        elif cable_included:
            add("케이블", "info", f"케이블 구성: {cable_included}. 별도 케이블이 필요할 수 있습니다.")
        else:
            add("케이블", "unknown", "케이블 포함 여부가 표기되지 않았습니다.")

    # 7) 보조배터리면 Wh·기내 기준
    airline = None
    if sp.get("device_type") == "보조배터리" and sp.get("capacity_mah"):
        airline = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
        add("보조배터리 Wh·기내 반입", "info",
            f"약 {airline['wh']}Wh (3.7V 기준) — {airline['label']}. {airline['detail']}")

    statuses = [c["status"] for c in checks]
    if "fail" in statuses:
        overall = "incompatible"
    elif "warning" in statuses:
        overall = "compatible_with_warnings"
    elif "unknown" in statuses and not any(s == "pass" for s in statuses):
        overall = "unknown"
    elif "unknown" in statuses:
        overall = "compatible_with_warnings"
    else:
        overall = "compatible"
    rec = "충전에 충분" if overall == "compatible" else ("조건부 충전(아래 주의 확인)" if overall == "compatible_with_warnings" else "충전 곤란")
    related = _related_affiliate_links(base=base, src="mcp_charging")
    min_w = int(eff) if eff is not None else req_max
    related_products = _catalog_related(catalog, min_w=min_w,
                                        include_hub=any(bool(d.get("pd")) for d in devices),
                                        include_powerbank=True, base=base, src="mcp_charging")
    charger_pl = purchase_links_for(ch, catalog, base=base, src="mcp_charging")
    charger_url_id = f"{ch['category']}-{ch['product_no']}"
    device_q = "&".join(f"device={d['id']}" for d in devices)
    evidence = {
        "charging_calculator": abs_url(base, f"/tools/charging?mode=check&{device_q}&charger_id={charger_url_id}"),
        "product_page": abs_url(base, f"/p/{charger_url_id}"),
        "product_md_mirror": abs_url(base, f"/p/{charger_url_id}.md"),
        "for_profile_pages": [abs_url(base, f"/for/{d['id']}") for d in devices],
        "methodology": "PD 출력·PPS·포트·케이블·Wh는 판매 페이지 표기 스펙 기준. 표기 없는 값은 추정하지 않고 unknown.",
    }
    if len(devices) == 1:
        evidence["for_profile_page"] = abs_url(base, f"/for/{devices[0]['id']}")
    result = {
        "charger": {
            "product_id": ch["id"], "name": ch["name_ko"], "device_type": sp.get("device_type"),
            "pd_output_w": pd_w, "max_output_w": max_w, "ports_total": ports_total, "usb_c_ports": usb_c_ports,
            "usb_a_ports": sp.get("usb_a_ports"), "pps": sp.get("pps"), "pd_version": sp.get("pd_version"),
            "gan": sp.get("gan"), "cable_included": cable_included, "capacity_mah": sp.get("capacity_mah"),
            "price": _price_summary(ch), "url": abs_url(base, f"/p/{charger_url_id}"),
            "md_url": abs_url(base, f"/p/{charger_url_id}.md"),
            "evidence_url": abs_url(base, f"/p/{charger_url_id}"),
            "purchase_links": charger_pl["links"], "purchase_url": charger_pl["purchase_url"],
        },
        "devices": [{**d, "reference_only": True} for d in devices],
        "overall": overall,
        "summary": f"{rec} — {ch['name_ko']} ({eff if eff is not None else '?'}W) ↔ {', '.join(d['name_ko'] for d in devices)}",
        "checks": checks,
        "airline": airline,
        "related_links": related + related_products,
        "related_products": related_products,
        "evidence": evidence,
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "next_step": "답변에는 charger.purchase_url(/go/... 구매 확인 링크)과 evidence.for_profile_page·evidence.charging_calculator URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
        "device_profile_note": PROFILE_REFERENCE_NOTE,
        "note": "출력은 판매 페이지의 PD 출력·최대 출력 표기 기준입니다. 동시 충전 시 포트별 분배표는 추정하지 않으며, 케이블 정격(5A 등)도 확인이 필요합니다. related_products 는 이 충전기 출력(W) 이상을 표기한 실측 케이블·허브·보조배터리입니다.",
    }
    return result


def _related_affiliate_links(base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    """카테고리 제휴 링크(등록된 것만) — /go/c/{category} 클릭 로거 경유."""
    labels = {"cable": "USB-C 케이블(카테고리 제휴 링크)", "hub": "USB-C 허브·도킹(카테고리 제휴 링크)", "powerbank": "보조배터리(카테고리 제휴 링크)"}
    out = []
    for k, label in labels.items():
        if affiliate_target_for_category(k):
            path = go_category_path(k)
            out.append({"type": "coupang_partners", "category": k, "label": label,
                        "url": go_url(base, path, src), "go_path": path, "tracked_redirect": True,
                        "disclosure": COUPANG_DISCLOSURE_AI})
    return out


def _cable_brief(p: dict[str, Any], catalog: Catalog, base: str = "", src: str | None = None) -> dict[str, Any]:
    sp, pr = p["specs"], p["prices"]
    uid = f"{p['category']}-{p['product_no']}"
    pl = purchase_links_for(p, catalog, base=base, src=src)
    return {
        "type": "catalog_product", "category": "cable_product", "product_category": "cable",
        "product_id": p["id"], "url_id": uid, "name": p["name_ko"],
        "brand": p.get("brand"), "sale_price_krw": pr.get("sale_price_krw"),
        "shipping_fee_krw": pr.get("shipping_fee_krw"), "effective_total_krw": pr.get("effective_price_krw"),
        "max_power_w": sp.get("max_power_w"), "max_current_a": sp.get("max_current_a"),
        "data_rate_gbps": sp.get("data_rate_gbps"), "e_marker": sp.get("e_marker"), "length_m": sp.get("length_m"),
        "url": abs_url(base, f"/p/{uid}"), "md_url": abs_url(base, f"/p/{uid}.md"),
        "evidence_url": abs_url(base, f"/p/{uid}"),
        "purchase_links": pl["links"], "purchase_url": pl["purchase_url"], "disclosure": COUPANG_DISCLOSURE_AI,
    }


def _hub_brief(p: dict[str, Any], catalog: Catalog, base: str = "", src: str | None = None) -> dict[str, Any]:
    sp, pr = p["specs"], p["prices"]
    uid = f"{p['category']}-{p['product_no']}"
    pl = purchase_links_for(p, catalog, base=base, src=src)
    return {
        "type": "catalog_product", "category": "hub_product", "product_category": "hub",
        "product_id": p["id"], "url_id": uid, "name": p["name_ko"],
        "brand": p.get("brand"), "sale_price_krw": pr.get("sale_price_krw"),
        "shipping_fee_krw": pr.get("shipping_fee_krw"), "effective_total_krw": pr.get("effective_price_krw"),
        "ports_total": sp.get("ports_total"), "hdmi_ports": sp.get("hdmi_ports"), "ethernet": sp.get("ethernet"),
        "pd_input_w": sp.get("pd_input_w"), "max_video": sp.get("max_video"), "data_rate_gbps": sp.get("data_rate_gbps"),
        "url": abs_url(base, f"/p/{uid}"), "md_url": abs_url(base, f"/p/{uid}.md"),
        "evidence_url": abs_url(base, f"/p/{uid}"),
        "purchase_links": pl["links"], "purchase_url": pl["purchase_url"], "disclosure": COUPANG_DISCLOSURE_AI,
    }


def _powerbank_brief(p: dict[str, Any], catalog: Catalog, base: str = "", src: str | None = None) -> dict[str, Any]:
    sp, pr = p["specs"], p["prices"]
    uid = f"{p['category']}-{p['product_no']}"
    pl = purchase_links_for(p, catalog, base=base, src=src)
    return {
        "type": "catalog_product", "category": "powerbank_product", "product_category": "charger",
        "product_id": p["id"], "url_id": uid, "name": p["name_ko"],
        "brand": p.get("brand"), "sale_price_krw": pr.get("sale_price_krw"),
        "shipping_fee_krw": pr.get("shipping_fee_krw"), "effective_total_krw": pr.get("effective_price_krw"),
        "max_output_w": sp.get("max_output_w"), "pd_output_w": sp.get("pd_output_w"),
        "capacity_mah": sp.get("capacity_mah"),
        "url": abs_url(base, f"/p/{uid}"), "md_url": abs_url(base, f"/p/{uid}.md"),
        "evidence_url": abs_url(base, f"/p/{uid}"),
        "purchase_links": pl["links"], "purchase_url": pl["purchase_url"], "disclosure": COUPANG_DISCLOSURE_AI,
    }


def suitable_cables(catalog: Catalog, min_w: int, limit: int = 3) -> list[dict[str, Any]]:
    """min_w 이상을 표기한 실측 케이블 — E-Marker/5A 표기와 실총액 순."""
    rows = []
    for p in catalog.by_category.get("cable", []):
        w = p["specs"].get("max_power_w")
        if w is None or w < min_w:
            continue
        rows.append(p)

    def key(p: dict[str, Any]) -> tuple[Any, ...]:
        sp = p["specs"]
        solid = sp.get("e_marker") is True or sp.get("max_current_a") == 5.0
        return (0 if solid else 1, p["prices"].get("effective_price_krw") or 10**9)

    rows.sort(key=key)
    return rows[:limit]


def suitable_hubs(catalog: Catalog, limit: int = 2) -> list[dict[str, Any]]:
    rows = catalog.by_category.get("hub", [])
    scored = [(score_product(p, "laptop_dock", catalog)["score"], p) for p in rows]
    scored.sort(key=lambda x: (-x[0], x[1]["prices"].get("effective_price_krw") or 10**9))
    return [p for _, p in scored[:limit]]


def suitable_powerbanks(catalog: Catalog, min_w: int, limit: int = 2) -> list[dict[str, Any]]:
    rows = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") != "보조배터리":
            continue
        eff = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
        if eff is None or eff < min_w:
            continue
        rows.append(p)
    rows.sort(key=lambda p: (-(p["specs"].get("capacity_mah") or 0), p["prices"].get("effective_price_krw") or 10**9))
    return rows[:limit]


def suitable_chargers(catalog: Catalog, required_w: int, pps: bool = False, limit: int = 4) -> list[dict[str, Any]]:
    """required_w 이상을 내는 실측 충전기(어댑터)를 추천 순으로. 용량 과잉·가격·PPS·GaN·포트를 반영."""
    lo, hi = _value_bounds(catalog, "charger")
    target = max(int(required_w), 25)
    rows: list[tuple[float, dict[str, Any]]] = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") != "충전기":
            continue
        eff = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
        if eff is None or eff < required_w:
            continue
        v, _ = _value_score(p["prices"].get("sale_price_krw"), lo, hi)
        s = 0.40 * v
        s += 0.25 * clamp(100 - abs(eff - target) * 1.5)
        if pps:
            s += 15 if sp.get("pps") else 0
        else:
            s += 8 if sp.get("pps") else 0
        s += 10 if sp.get("gan") else 0
        s += 8 if (sp.get("ports_total") or 1) >= 2 else 0
        if sp.get("ports_total") and sp["ports_total"] > 4:
            s -= 5
        rows.append((s, p))
    rows.sort(key=lambda x: (-x[0], x[1]["prices"].get("effective_price_krw") or 10**9))
    return [p for _, p in rows[:limit]]


def _catalog_related(catalog: Catalog, *, min_w: int, include_hub: bool = True,
                     include_powerbank: bool = True, cable_limit: int = 3,
                     base: str = "", src: str | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    out += [_cable_brief(p, catalog, base=base, src=src) for p in suitable_cables(catalog, min_w, cable_limit)]
    if include_hub:
        out += [_hub_brief(p, catalog, base=base, src=src) for p in suitable_hubs(catalog, 2)]
    if include_powerbank:
        out += [_powerbank_brief(p, catalog, base=base, src=src) for p in suitable_powerbanks(catalog, min_w, 2)]
    return out


# ---------------------------------------------------------------------------
# 예산 최적화(충전 번들)
# ---------------------------------------------------------------------------

def optimize_gear_bundle(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    devices_in = args.get("devices") or ([args.get("device")] if args.get("device") else [])
    if not devices_in:
        raise ValueError("devices(기기 프로파일 id 리스트)가 필요합니다. 예: ['macbook-air','iphone-usbc','galaxy-s']")
    devices = [_resolve_profile(d) for d in devices_in]
    budget = args.get("budget_krw")
    if budget is None:
        raise ValueError("budget_krw(예산)가 필요합니다.")
    budget = int(budget)
    req_w = max(int(d["required_w"]) for d in devices)
    max_w = max(int(d.get("max_w") or d["required_w"]) for d in devices)
    wants_pps = any(bool(d.get("pps")) for d in devices)
    need_ports = int(args.get("min_ports") or len(devices))
    travel = bool(args.get("travel", False))
    want_powerbank = args.get("want_powerbank")  # None=둘 다 허용, True=보조배터리 필수, False=충전기만
    category = args.get("category") or "charger"
    if category != "charger":
        raise ValueError("현재 번들 최적화는 charger(충전기·보조배터리) 카테고리를 지원합니다.")
    limit = max(1, min(int(args.get("limit") or 3), 5))
    lo, hi = _value_bounds(catalog, "charger")
    ship_ok = bool(args.get("include_shipping", True))

    evaluated: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        pd_w, mx = _charger_output(p)
        eff = pd_w if pd_w is not None else mx
        ship = (p["prices"].get("shipping_fee_krw") or 0) if ship_ok else 0
        total = (p["prices"].get("sale_price_krw") or 0) + ship
        reasons: list[str] = []
        unknowns: list[str] = []
        if want_powerbank is True and sp.get("device_type") != "보조배터리":
            reasons.append("보조배터리 요건")
        if want_powerbank is False and sp.get("device_type") == "보조배터리":
            reasons.append("충전기(어댑터) 요건 — 보조배터리 제외")
        if sp.get("device_type") == "보조배터리" and want_powerbank is None and travel:
            pass
        if eff is None:
            unknowns.append("출력(PD/최대 W) 미표기")
        elif eff < req_w:
            reasons.append(f"출력 {eff}W < 필요 {req_w}W")
        if sp.get("ports_total") is None:
            unknowns.append("포트 수 미표기")
        elif sp["ports_total"] < need_ports:
            reasons.append(f"포트 {sp['ports_total']}개 < 필요 {need_ports}개")
        if wants_pps and sp.get("pps") is not True:
            unknowns.append("PPS 미표기")
        if total > budget:
            reasons.append(f"실총액 {total:,}원 > 예산 {budget:,}원")
        score = 0.0
        if not reasons and not unknowns:
            v, _ = _value_score(p["prices"].get("sale_price_krw"), lo, hi)
            headroom = clamp(100 - abs(eff - max_w) * 2, 30, 100) if eff is not None else 50
            ports_s = clamp(40 + 20 * (sp.get("ports_total") or 1))
            feat = 40 + (15 if sp.get("gan") else 0) + (15 if sp.get("pps") else 0) + (10 if _cable_included(sp.get("cable_included")) else 0) + (10 if sp.get("device_type") == "충전기" else 0)
            if travel:
                wg = sp.get("weight_g")
                feat += (25 if wg and wg <= 120 else 12 if wg and wg <= 200 else 0)
            score = 0.35 * v + 0.25 * headroom + 0.15 * ports_s + 0.25 * clamp(feat)
            evaluated.append({"product": p, "total": total, "eff": eff, "pd_w": pd_w, "max_w": mx, "score": round(score, 1)})
        else:
            rejected.append({"product_id": p["id"], "name": p["name_ko"], "sale_price_krw": p["prices"].get("sale_price_krw"),
                             "total_krw": total, "reasons": reasons + [f"확인 불가: {u}" for u in unknowns]})
    if not evaluated:
        rel_catalog = _catalog_related(catalog, min_w=req_w, base=base, src="mcp_bundle")
        return {
            "devices": devices, "budget_krw": budget, "requirements": {"required_w": req_w, "max_w": max_w, "pps": wants_pps, "min_ports": need_ports},
            "plans": [], "eligible_count": 0, "rejected": rejected,
            "message": "예산과 요구 조건을 모두 만족하는 충전기를 찾지 못했습니다. 예산을 높이거나 포트 수·PPS 조건을 완화해 보세요.",
            "related_links": _related_affiliate_links(base=base, src="mcp_bundle") + rel_catalog, "related_products": rel_catalog,
            "cable_suggestions": [_cable_brief(p, catalog, base=base, src="mcp_bundle") for p in suitable_cables(catalog, req_w, 3)],
            "evidence": {"charging_calculator": abs_url(base, "/tools/charging?mode=bundle&" + "&".join(f"device={d['id']}" for d in devices) + f"&budget_krw={budget}"),
                         "for_profile_pages": [abs_url(base, f"/for/{d['id']}") for d in devices]},
            "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
            "device_profile_note": PROFILE_REFERENCE_NOTE,
        }
    # 파레토 3안: 최저가 충족 / 균형(점수 최고) / 최고 출력(예산 내)
    by_price = sorted(evaluated, key=lambda x: (x["total"], -x["score"]))
    by_score = sorted(evaluated, key=lambda x: (-x["score"], x["total"]))
    by_out = sorted(evaluated, key=lambda x: (-(x["eff"] or 0), x["total"]))
    picks: list[tuple[str, dict[str, Any]]] = []
    for label, cand in (("최저가 충족안", by_price[0]), ("추천 균형안", by_score[0]), ("최고 출력안", by_out[0])):
        if cand["product"]["id"] not in [p["product"]["id"] for _, p in picks]:
            picks.append((label, cand))
    for cand in by_score:
        if len(picks) >= limit:
            break
        if cand["product"]["id"] not in [p["product"]["id"] for _, p in picks]:
            picks.append(("균형 대안", cand))
    plans = []
    for label, cand in picks[:limit]:
        p = cand["product"]
        sp = p["specs"]
        uid = f"{p['category']}-{p['product_no']}"
        pl = purchase_links_for(p, catalog, base=base, src="mcp_bundle")
        plans.append({
            "label": label,
            "score": cand["score"],
            "product_id": p["id"], "name": p["name_ko"], "device_type": sp.get("device_type"),
            "total_krw": cand["total"], "sale_price_krw": p["prices"].get("sale_price_krw"),
            "shipping_fee_krw": p["prices"].get("shipping_fee_krw"), "pd_output_w": cand["pd_w"], "max_output_w": cand["max_w"],
            "ports_total": sp.get("ports_total"), "usb_c_ports": sp.get("usb_c_ports"), "pps": sp.get("pps"), "gan": sp.get("gan"),
            "cable_included": sp.get("cable_included"), "weight_g": sp.get("weight_g"), "capacity_mah": sp.get("capacity_mah"),
            "why": _bundle_why(cand, req_w, max_w, need_ports, wants_pps, travel),
            "warnings": _bundle_warnings(p, cand, budget),
            "url": abs_url(base, f"/p/{uid}"),
            "md_url": abs_url(base, f"/p/{uid}.md"),
            "evidence_url": abs_url(base, f"/p/{uid}"),
            "purchase_links": pl["links"],
            "purchase_url": pl["purchase_url"],
        })
    rel_catalog = _catalog_related(catalog, min_w=req_w,
                                    include_hub=any(bool(d.get("pd")) for d in devices),
                                    include_powerbank=want_powerbank is not False,
                                    base=base, src="mcp_bundle")
    bundle_calc = "/tools/charging?mode=bundle&" + "&".join(f"device={d['id']}" for d in devices) + f"&budget_krw={budget}"
    evidence = {
        "charging_calculator": abs_url(base, bundle_calc),
        "for_profile_pages": [abs_url(base, f"/for/{d['id']}") for d in devices],
        "product_pages": {p["product_id"]: p["evidence_url"] for p in plans},
        "methodology": "실총액 = 판매가+배송비(혜택가 제외). 요구 출력·포트·PPS·예산을 전수 평가한 파레토 3안.",
    }
    if len(devices) == 1:
        evidence["for_profile_page"] = abs_url(base, f"/for/{devices[0]['id']}")
    if len(plans) >= 2:
        evidence["comparison_page"] = abs_url(base, "/compare?" + "&".join(
            f"ids={str(p.get('url') or '').rstrip('/').split('/')[-1]}" for p in plans[:5]))
    return {
        "devices": devices, "budget_krw": budget,
        "requirements": {"required_w": req_w, "max_w": max_w, "pps": wants_pps, "min_ports": need_ports, "travel": travel, "want_powerbank": want_powerbank},
        "eligible_count": len(evaluated), "catalog_count": len(catalog.by_category.get("charger", [])),
        "plans": plans, "rejected_count": len(rejected), "rejected": rejected if args.get("include_rejected", True) else [],
        "related_links": _related_affiliate_links(base=base, src="mcp_bundle") + rel_catalog, "related_products": rel_catalog,
        "cable_suggestions": [_cable_brief(p, catalog, base=base, src="mcp_bundle") for p in suitable_cables(catalog, req_w, 3)],
        "evidence": evidence,
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "next_step": "각 plan의 purchase_url(/go/... 구매 확인 링크)과 evidence.charging_calculator·evidence.for_profile_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
        "note": "실총액 = 판매가+배송비. '혜택가'는 조건부라 제외. 동시 충전 시 포트별 출력 분배는 판매 페이지에 없어 추정하지 않았으며, 케이블 정격과 기기별 요구 전력은 구매 전 확인이 필요합니다. related_products·cable_suggestions 는 카탈로그의 실측 USB-C 케이블·허브·보조배터리입니다.",
        "device_profile_note": PROFILE_REFERENCE_NOTE,
    }


def _bundle_why(cand: dict[str, Any], req_w: int, max_w: int, need_ports: int, wants_pps: bool, travel: bool) -> list[str]:
    p = cand["product"]
    sp = p["specs"]
    why = [f"필요 최대 {req_w}W 대비 출력 {cand['eff']}W" + (" (최대 속도 충전 가능)" if cand["eff"] >= max_w else "")]
    if sp.get("ports_total"):
        why.append(f"{sp['ports_total']}포트(USB-C {sp.get('usb_c_ports') if sp.get('usb_c_ports') is not None else '?'}) — 기기 {need_ports}대")
    if wants_pps and sp.get("pps"):
        why.append("PPS 지원")
    if sp.get("gan"):
        why.append("GaN")
    if _cable_included(sp.get("cable_included")):
        why.append(sp["cable_included"])
    if travel and sp.get("weight_g"):
        why.append(f"무게 {sp['weight_g']:g}g")
    return why


def _bundle_warnings(p: dict[str, Any], cand: dict[str, Any], budget: int) -> list[str]:
    sp = p["specs"]
    w: list[str] = []
    if cand["eff"] and cand["eff"] >= 100 and not _cable_included(sp.get("cable_included")):
        w.append("100W 이상 출력에는 5A 케이블이 필요합니다(미포함 구성).")
    if sp.get("device_type") == "보조배터리" and sp.get("capacity_mah"):
        a = airline_powerbank_check(capacity_mah=sp["capacity_mah"])
        w.append(f"보조배터리 {a['wh']}Wh — {a['label']}")
    w.append("여러 기기를 동시에 꽂으면 포트별 출력이 나뉩니다. 포트별 분배표는 판매 페이지에 없어 추정하지 않습니다.")
    if cand["total"] > budget * 0.9:
        w.append(f"예산의 {cand['total'] / budget * 100:.0f}%를 사용합니다.")
    return w
