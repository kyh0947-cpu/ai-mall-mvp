"""AI Mall MVP — 판단·검증·호환성 엔진.

AI 에이전트가 MCP 툴로 직접 호출하는 핵심 연산 모음:
- search_products
- compare_products
- recommend_by_constraints
- check_compatibility
- verify_option_trap
- get_purchase_links
- list_categories

모든 판단은 `data/products.json` 의 실측 정규화 스펙·가격·옵션만 근거로 하며,
확인할 수 없는 값은 추정하지 않고 '확인 불가(unknown)'와 사유를 함께 돌려준다.
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit

from config import COUPANG_DISCLOSURE_AI, is_coupang_affiliate_url, is_aliexpress_affiliate_url, settings
from normalizer import format_spec_value, resolution_tier
from schema import Catalog, key_specs, product_url, spec_display, url_id, won
from taxonomy import (
    CATEGORIES,
    CATEGORY_ORDER,
    CONSTRAINTS,
    SPEC_SCHEMA,
    USE_CASES,
    category_label,
    spec_label,
)

# ---------------------------------------------------------------------------
# 공통 유틸
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _round(x: float | None, nd: int = 1) -> float | None:
    return None if x is None else round(float(x), nd)


def _has_any(text: str, *words: str) -> bool:
    t = text or ""
    return any(w in t for w in words)


def _short_name(p: dict[str, Any], n: int = 70) -> str:
    s = p["name_ko"]
    return s if len(s) <= n else s[: n - 1] + "…"


def _price_summary(p: dict[str, Any], *, include_shipping: bool = True) -> dict[str, Any]:
    pr = p["prices"]
    sale = pr.get("sale_price_krw")
    benefit = pr.get("benefit_price_krw")
    ship = pr.get("shipping_fee_krw") if include_shipping else 0
    sale_total = (sale + (ship or 0)) if sale is not None else None
    benefit_total = (benefit + (ship or 0)) if benefit is not None else None
    return {
        "currency": "KRW",
        "vat_included": pr.get("vat_included", True),
        "list_price_krw": pr.get("list_price_krw"),
        "sale_price_krw": sale,
        "benefit_price_krw": benefit,
        "shipping_fee_krw": pr.get("shipping_fee_krw"),
        "shipping_note": pr.get("shipping_note"),
        "unconditional_total_krw": sale_total,
        "conditional_benefit_total_krw": benefit_total,
        "benefit_is_conditional": bool(benefit is not None and sale is not None and benefit < sale),
        "benefit_conditions": [b.get("label") for b in (pr.get("benefit_breakdown") or []) if b.get("amount_krw")],
        "benefit_notes": pr.get("benefit_notes") or [],
        "hidden_price_krw": pr.get("hidden_price_krw"),
        "hidden_price_note": pr.get("hidden_price_note"),
        "observed_at": pr.get("price_observed_at"),
        "source_url": p["source"]["url"],
        "basis": "판매가(무조건) + 배송비. '혜택가'는 쿠폰·회원·결제수단 조건부라 별도 표기.",
    }


# ---------------------------------------------------------------------------
# 옵션(옵션 장난·실총액) 해석
# ---------------------------------------------------------------------------

def _apply_option(p: dict[str, Any], opt_name: str) -> dict[str, Any]:
    """옵션 이름에서 RAM·저장장치·OS 변경을 읽어 기본 스펙에 반영한다."""
    base = p["specs"]
    ram = base.get("ram_gb")
    sto = base.get("storage_gb")
    os_val = base.get("os")
    os_in = base.get("os_included")
    changes: list[str] = []
    name = opt_name or ""

    if re.search(r"품절", name):
        return {"ram_gb": ram, "storage_gb": sto, "os": os_val, "os_included": os_in, "changes": ["품절 옵션"], "sold_out": True}

    # --- RAM ---
    new_ram = None
    m = re.search(r"총\s*(\d+)\s*GB", name)
    if m and re.search(r"RAM", name, re.I):
        new_ram = int(m.group(1))
    if new_ram is None:
        m = re.search(r"(\d+)\s*GB\s*RAM\s*(?:추가|구성|교체)", name, re.I)
        if m:
            new_ram = int(m.group(1))
    if new_ram is None:
        m = re.search(r"RAM\s*(\d+)\s*GB\s*(?:추가|구성|교체)", name, re.I)
        if m:
            new_ram = int(m.group(1))
    if new_ram is not None and new_ram != ram:
        ram = new_ram
        changes.append(f"RAM {base.get('ram_gb')}GB → {ram}GB")

    # --- 저장장치 ---
    def _size(tok: str, unit: str) -> int:
        v = int(tok)
        return v * 1024 if unit.upper() == "TB" else v

    m = re.search(r"(\d+)\s*(GB|TB)\s*\(?\s*(?:NVMe\s*)?SSD\s*\)?\s*교체", name, re.I)
    if not m:
        m = re.search(r"(\d+)\s*(GB|TB)\s*SSD\s*교체", name, re.I)
    if not m:
        m = re.search(r"SSD\s*(\d+)\s*(GB|TB)\s*교체", name, re.I)
    if m:
        ns = _size(m.group(1), m.group(2))
        if ns != sto:
            sto = ns
            changes.append(f"저장장치 교체 → {sto}GB")
    else:
        m = re.search(r"(\d+)\s*(GB|TB)\s*\(?\s*(?:NVMe\s*)?SSD\s*\)?\s*추가", name, re.I)
        if not m:
            m = re.search(r"(\d+)\s*(GB|TB)\s*SSD\s*추가", name, re.I)
        if not m:
            m = re.search(r"SSD\s*(\d+)\s*(GB|TB)\s*추가", name, re.I)
        if m:
            add = _size(m.group(1), m.group(2))
            old = sto or 0
            sto = old + add
            changes.append(f"저장장치 추가 {old}GB + {add}GB = {sto}GB")

    # --- OS ---
    if re.search(r"Win\s*11|Windows\s*11|WIN11|윈도우\s*11|W11P?", name, re.I):
        pro = bool(re.search(r"Pro|PRO|DSP|W11P", name))
        new_os = "Windows 11 Pro" if pro else "Windows 11 Home"
        if os_in is not True:
            os_val, os_in = new_os, True
            changes.append(f"OS 포함({new_os} 옵션)")

    return {"ram_gb": ram, "storage_gb": sto, "os": os_val, "os_included": os_in, "changes": changes, "sold_out": False}


def _req_from_params(params: dict[str, Any]) -> dict[str, Any]:
    return {
        "min_ram_gb": params.get("min_ram_gb"),
        "min_storage_gb": params.get("min_storage_gb"),
        "require_os": params.get("require_os"),
    }


def _specs_meet(opt: dict[str, Any], req: dict[str, Any]) -> tuple[bool, list[str]]:
    miss: list[str] = []
    if req.get("min_ram_gb") is not None:
        if opt["ram_gb"] is None or opt["ram_gb"] < req["min_ram_gb"]:
            miss.append(f"RAM {req['min_ram_gb']}GB 이상 (결과 {opt['ram_gb'] if opt['ram_gb'] is not None else '확인 불가'}GB)")
    if req.get("min_storage_gb") is not None:
        if opt["storage_gb"] is None or opt["storage_gb"] < req["min_storage_gb"]:
            miss.append(f"저장장치 {req['min_storage_gb']}GB 이상 (결과 {opt['storage_gb'] if opt['storage_gb'] is not None else '확인 불가'}GB)")
    if req.get("require_os") == "windows":
        if opt["os_included"] is not True:
            miss.append("Windows 포함")
    elif req.get("require_os") == "any_os":
        if opt["os_included"] is not True:
            miss.append("OS 포함")
    return (len(miss) == 0), miss


def resolve_option(p: dict[str, Any], req: dict[str, Any]) -> dict[str, Any]:
    """요건(min_ram_gb·min_storage_gb·require_os)을 만족하는 가장 저렴한 옵션을 고른다."""
    options = p.get("options") or []
    pr = p["prices"]
    ship = pr.get("shipping_fee_krw") or 0
    base_price = pr.get("sale_price_krw")

    # 기본 선택 옵션
    default_opt = next((o for o in options if o.get("is_default")), None)
    base_eval = _apply_option(p, default_opt["name"]) if default_opt else {
        "ram_gb": p["specs"].get("ram_gb"), "storage_gb": p["specs"].get("storage_gb"),
        "os": p["specs"].get("os"), "os_included": p["specs"].get("os_included"), "changes": [], "sold_out": False,
    }
    needs_opt = any(req.get(k) is not None for k in ("min_ram_gb", "min_storage_gb", "require_os"))
    if not options:
        ok, miss = _specs_meet(base_eval, req) if needs_opt else (True, [])
        total = (base_price + ship) if base_price is not None else None
        return {
            "chosen_option": None, "changes": [], "specs_after_option": base_eval,
            "sale_price_krw": base_price, "shipping_fee_krw": ship, "total_krw": total,
            "requirements_met": ok, "missing_requirements": miss,
            "cost_complete": ok and not (p["category"] == "mini-pc" and p["flags"].get("barebone")),
            "note": "이 상품은 선택 옵션이 없는 단일 SKU 입니다.",
        }

    candidates = []
    for o in options:
        ev = _apply_option(p, o.get("name", ""))
        if ev.get("sold_out") or o.get("sale_price_krw") is None:
            continue
        ok, miss = _specs_meet(ev, req) if needs_opt else (True, [])
        candidates.append((ok, miss, o, ev))
    meeting = [c for c in candidates if c[0]]
    if meeting:
        meeting.sort(key=lambda c: c[2]["sale_price_krw"])
        ok, miss, opt, ev = meeting[0]
    else:
        # 요건 충족 옵션이 없으면 '가장 근접한 옵션'(미충족 항목이 가장 적고 저렴한 것) 기준으로 부족 사유를 돌려준다
        if candidates:
            near = sorted(candidates, key=lambda c: (len(c[1]), c[2].get("sale_price_krw") or 10**15))[0]
            ok, miss, opt, ev = False, list(near[1]), near[2], near[3]
        else:
            ok, miss, opt, ev = False, ["옵션 가격 확인 불가"], default_opt, base_eval
        miss.append("위 요건을 모두 충족하는 단일 옵션이 없습니다(판매 페이지 옵션은 1개만 선택).")
    sale = opt["sale_price_krw"] if opt else base_price
    total = (sale + ship) if sale is not None else None
    return {
        "chosen_option": {"product_no": opt.get("product_no"), "name": opt.get("name"), "sale_price_krw": sale,
                          "benefit_price_krw": opt.get("benefit_price_krw")} if opt else None,
        "changes": ev.get("changes", []),
        "specs_after_option": {"ram_gb": ev["ram_gb"], "storage_gb": ev["storage_gb"], "os": ev["os"], "os_included": ev["os_included"]},
        "sale_price_krw": sale,
        "shipping_fee_krw": ship,
        "total_krw": total,
        "requirements_met": ok,
        "missing_requirements": miss,
        "cost_complete": bool(ok and not (p["category"] == "mini-pc" and p["flags"].get("barebone"))),
        "note": "옵션 이름에 표기된 RAM·저장장치·OS 변경을 기본 스펙에 반영해 가장 저렴한 충족 옵션을 골랐습니다.",
    }


# ---------------------------------------------------------------------------
# 제약조건 판정
# ---------------------------------------------------------------------------

def _get(p: dict[str, Any], key: str) -> Any:
    v = p["specs"].get(key)
    if v is None:
        v = p.get("spec_internal", {}).get(key)
    return v


def _vesa_ok(p: dict[str, Any]) -> bool | None:
    if p["specs"].get("vesa_mm"):
        return True
    if "베사" in str(p.get("spec_notes", {}).get("vesa_mm", "")) or "베사" in str(p.get("spec_notes", {}).get("vesa", "")):
        return True
    if p["category"] == "mini-pc" and p["specs"].get("vesa") is True:
        return True
    if p["category"] == "mini-pc":
        return None
    return False if p["specs"].get("vesa_mm") is None and p["specs"].get("_tilt") is not None else None


def evaluate_constraints(p: dict[str, Any], params: dict[str, Any], *, allow_unknown: bool = False) -> dict[str, Any]:
    """상품 하나에 대해 하드 제약조건을 평가한다.

    Returns: {"passed": bool, "failures": [...], "unknowns": [...], "option_resolution": dict|None,
              "total_krw": int|None, "price_basis": str}
    """
    cat = p["category"]
    failures: list[dict[str, Any]] = []
    unknowns: list[dict[str, Any]] = []

    def fail(key: str, required: Any, actual: Any, message: str) -> None:
        failures.append({"constraint": key, "required": required, "actual": actual, "message": message})

    def unknown(key: str, field: str, reason: str) -> None:
        unknowns.append({"constraint": key, "field": field, "reason": reason})

    # 옵션으로 해결 가능한 요건
    opt_req = _req_from_params(params)
    needs_opt_eval = any(v is not None for v in opt_req.values())
    resolution = resolve_option(p, opt_req) if needs_opt_eval else None
    if needs_opt_eval and not resolution["requirements_met"]:
        for m in resolution["missing_requirements"]:
            fail(next((k for k in ("min_ram_gb", "min_storage_gb", "require_os") if params.get(k) is not None), "option"),
                 params.get(next((k for k in ("min_ram_gb", "min_storage_gb", "require_os") if params.get(k) is not None), ""), None),
                 None, f"옵션 포함 충족 불가: {m}")

    ship = p["prices"].get("shipping_fee_krw") or 0
    if resolution and resolution["total_krw"] is not None:
        total = resolution["total_krw"]
        price_basis = "옵션으로 요건 충족 SKU 가격(판매가+배송비)"
        chosen_sale = resolution["sale_price_krw"]
    else:
        chosen_sale = p["prices"].get("sale_price_krw")
        total = (chosen_sale + ship) if chosen_sale is not None else None
        price_basis = "기본 SKU 판매가+배송비"

    for key, value in params.items():
        if value is None:
            continue
        spec = CONSTRAINTS.get(key)
        if not spec:
            unknowns.append({"constraint": key, "field": key, "reason": "알 수 없는 제약조건 키입니다(무시됨)"})
            continue
        if cat not in spec.get("categories", []):
            unknowns.append({"constraint": key, "field": key, "reason": f"{category_label(cat)} 카테고리에는 적용되지 않는 제약조건입니다(무시됨)"})
            continue

        kind = spec.get("kind")
        if key == "budget_krw":
            if total is None:
                unknown(key, "price", "가격 확인 불가")
            elif total > value:
                fail(key, value, total, f"실총액 {won(total)}이 예산 {won(value)}을 {won(total - value)} 초과")
            continue
        if kind in ("os", "budget", "ports_all", "resolution_tier", "gpu", "wifi_gen", "vesa", "hdr"):
            pass
        # 옵션으로 이미 판정한 요건은 건너뛴다
        if key in ("min_ram_gb", "min_storage_gb", "require_os") and needs_opt_eval:
            continue

        # --- 카테고리별 판정 ---
        if key == "max_weight_kg":
            w = p["specs"].get("weight_kg_max") if p["specs"].get("weight_kg_max") is not None else p["specs"].get("weight_kg")
            if w is None:
                unknown(key, "weight_kg", p["null_reasons"].get("weight_kg", "무게 미표기"))
            elif w > value:
                fail(key, value, w, f"무게 상한 표기 {w}kg > 최대 {value}kg")
        elif key == "min_screen_inch" or key == "max_screen_inch":
            v = p["specs"].get("screen_inch")
            if v is None:
                unknown(key, "screen_inch", p["null_reasons"].get("screen_inch", "화면 크기 미표기"))
            elif key == "min_screen_inch" and v < value:
                fail(key, value, v, f"화면 {v}인치 < 최소 {value}인치")
            elif key == "max_screen_inch" and v > value:
                fail(key, value, v, f"화면 {v}인치 > 최대 {value}인치")
        elif key == "require_usb_pd":
            v = p["specs"].get("usb_pd")
            if v is None:
                unknown(key, "usb_pd", p.get("spec_notes", {}).get("usb_pd") or p["null_reasons"].get("usb_pd", "USB-C PD 표기 없음"))
            elif value is True and v is not True:
                fail(key, True, v, "USB-C PD 충전 미지원")
        elif key == "require_gpu":
            gt, gm = p["specs"].get("gpu_type"), (p["specs"].get("gpu_model") or "")
            if gt is None:
                unknown(key, "gpu_type", p["null_reasons"].get("gpu_type", "그래픽 정보 미표기"))
            elif value == "dedicated" and gt != "외장그래픽":
                fail(key, "외장그래픽", gt, f"내장그래픽({gm or '모델 미표기'}) — 외장그래픽 요건 미충족")
            elif value == "rtx_50" and not re.search(r"RTX\s*50\d\d", gm):
                fail(key, "RTX 50xx", gt, f"그래픽 {gm or gt} — RTX 50xx 요건 미충족")
        elif key == "min_battery_wh":
            v = p["specs"].get("battery_wh")
            if v is None:
                unknown(key, "battery_wh", p["null_reasons"].get("battery_wh", "배터리 용량 미표기"))
            elif v < value:
                fail(key, value, v, f"배터리 {v}Wh < 최소 {value}Wh")
        elif key == "require_ports":
            ports = p["specs"].get("ports")
            if ports is None:
                unknown(key, "ports", p["null_reasons"].get("ports", "단자 정보 미표기"))
            else:
                missing = [x for x in value if x not in ports]
                if missing:
                    labels = {"hdmi": "HDMI", "displayport": "DisplayPort", "usb_a": "USB-A", "usb_c": "USB-C",
                              "thunderbolt": "썬더볼트/USB4", "lan": "LAN", "sd": "SD카드"}
                    fail(key, value, ports, "필수 단자 없음: " + ", ".join(labels.get(x, x) for x in missing))
        elif key == "min_refresh_hz":
            v = p["specs"].get("refresh_hz")
            if v is None:
                unknown(key, "refresh_hz", p["null_reasons"].get("refresh_hz", "주사율 미표기"))
            elif v < value:
                fail(key, value, v, f"주사율 {v}Hz < 최소 {value}Hz")
        elif key == "min_resolution_tier":
            v = resolution_tier(p["specs"].get("resolution"))
            rank = {"HD": 1, "FHD": 2, "QHD": 3, "4K": 4}
            if v is None:
                unknown(key, "resolution", p["null_reasons"].get("resolution", "해상도 미표기"))
            elif rank.get(v, 0) < rank.get(value, 0):
                fail(key, value, v, f"해상도 등급 {v} < 요구 {value}")
        elif key == "require_height_adjust":
            v = p["specs"].get("height_adjustable")
            if v is None:
                unknown(key, "height_adjustable", p["null_reasons"].get("height_adjustable", "스탠드 조절 정보 미표기"))
            elif value is True and v is not True:
                fail(key, True, v, "높낮이 조절 미지원")
        elif key == "require_usb_c":
            v = p["specs"].get("usb_c")
            if v is None:
                unknown(key, "usb_c", p["null_reasons"].get("usb_c", "USB-C 단자 정보 미표기"))
            elif value is True and v is not True:
                fail(key, True, v, "USB-C 단자 없음")
        elif key == "min_usb_c_pd_w":
            v = p["specs"].get("usb_c_pd_w")
            if v is None:
                if p["specs"].get("usb_c") is True:
                    fail(key, value, None, "USB-C 단자는 있으나 충전 출력(PD W) 미표기 — 요건 확인 불가")
                else:
                    unknown(key, "usb_c_pd_w", p["null_reasons"].get("usb_c_pd_w", "USB-C PD 출력 미표기"))
            elif v < value:
                fail(key, value, v, f"USB-C 충전 출력 {v}W < 최소 {value}W")
        elif key == "require_vesa":
            v = _vesa_ok(p)
            if v is None:
                unknown(key, "vesa_mm", p["null_reasons"].get("vesa_mm", "VESA 규격 미표기"))
            elif value is True and v is not True:
                fail(key, True, v, "VESA 마운트 미지원")
        elif key == "require_hdr":
            v = p["specs"].get("hdr")
            if v is None:
                fail(key, True, None, "HDR 표기 없음")
        elif key == "min_wifi_gen":
            rank = p["specs"].get("wifi_rank")
            req_rank = {"Wi-Fi 5": 5.0, "Wi-Fi 6": 6.0, "Wi-Fi 6E": 6.5, "Wi-Fi 7": 7.0}.get(value, 0)
            if rank is None:
                unknown(key, "wifi_standard", p["null_reasons"].get("wifi_standard", "Wi-Fi 규격 미표기"))
            elif rank < req_rank:
                fail(key, value, p["specs"].get("wifi_standard"), f"{p['specs'].get('wifi_standard')} < 요구 {value}")
        elif key == "min_lan_ports":
            v = p["specs"].get("lan_ports")
            if v is None:
                unknown(key, "lan_ports", p["null_reasons"].get("lan_ports", "LAN 포트 수 미표기"))
            elif v < value:
                fail(key, value, v, f"LAN {v}포트 < 최소 {value}포트")
        elif key == "min_wired_speed_mbps":
            v = p["specs"].get("wired_speed_mbps")
            if v is None:
                unknown(key, "wired_speed_mbps", p["null_reasons"].get("wired_speed_mbps", "유선 속도 미표기"))
            elif v < value:
                fail(key, value, v, f"유선 최대 {v}Mbps < 최소 {value}Mbps")
        elif key in ("require_vpn", "require_mesh", "require_auto_empty"):
            fld = {"require_vpn": "vpn", "require_mesh": "mesh", "require_auto_empty": "auto_empty"}[key]
            v = p["specs"].get(fld)
            if v is None:
                unknown(key, fld, p["null_reasons"].get(fld, f"{spec_label(cat, fld)} 표기 없음"))
            elif value is True and v is not True:
                fail(key, True, v, f"{spec_label(cat, fld)} 미지원/미포함")
        elif key == "require_barebone_excluded":
            if value and p["flags"].get("barebone"):
                fail(key, True, True, "베어본(RAM·저장장치·OS 미포함) 상품")
        elif key in ("require_wireless", "require_wired", "require_bluetooth"):
            conn = p["specs"].get("connectivity") or []
            if not conn:
                unknown(key, "connectivity", p["null_reasons"].get("connectivity", "연결 방식 미표기"))
            elif key == "require_wireless" and value and not any(c in conn for c in ("wireless_2_4", "bluetooth")):
                fail(key, True, conn, "무선(2.4GHz/블루투스) 미지원")
            elif key == "require_wired" and value and not any(c in conn for c in ("wired", "wired_usb", "wired_3_5mm")):
                fail(key, True, conn, "유선 연결 미지원")
            elif key == "require_bluetooth" and value and "bluetooth" not in conn:
                fail(key, True, conn, "블루투스 미지원")
        elif key == "require_silent":
            if cat == "mouse":
                v = p["specs"].get("silent")
            else:
                v = True if p.get("spec_internal", {}).get("_quiet") else (False if p["specs"].get("switch_type") in ("mechanical", "magnetic") else None)
            if v is None:
                unknown(key, "silent", "저소음·무소음 표기 없음")
            elif value is True and v is not True:
                fail(key, True, v, "무소음·저소음 표기 없음")
        elif key == "require_vertical":
            v = p["specs"].get("vertical")
            if v is not True:
                fail(key, True, v, "버티컬 형태 아님")
        elif key == "require_mechanical":
            st = p["specs"].get("switch_type")
            if st is None:
                unknown(key, "switch_type", p["null_reasons"].get("switch_type", "스위치 방식 미표기"))
            elif value and st not in ("mechanical", "magnetic", "capacitive"):
                fail(key, True, st, f"스위치 방식 {st}")
        elif key == "require_numpad":
            lay = p["specs"].get("layout")
            kc = p["specs"].get("key_count")
            if lay is None and kc is None:
                unknown(key, "layout", "배열·키 수 미표기")
            else:
                has = (kc is not None and kc >= 100) or (lay is not None and "풀배열" in lay)
                if value and not has:
                    fail(key, True, lay or kc, "숫자 키패드(풀배열) 아님")
        elif key == "require_vacuum_type":
            vt = p["specs"].get("vacuum_type")
            want = {"stick": "무선 핸디스틱", "robot": "로봇청소기", "canister": "유선 캐니스터"}.get(value, value)
            if vt is None:
                unknown(key, "vacuum_type", p["null_reasons"].get("vacuum_type", "청소기 유형 미표기"))
            elif vt != want:
                fail(key, want, vt, f"청소기 유형 {vt} ≠ 요구 {want}")
        elif key == "require_mop":
            v = p["specs"].get("mop")
            if v is None:
                unknown(key, "mop", p["null_reasons"].get("mop", "물걸레 포함 여부 미표기"))
            elif value is True and "포함" not in v:
                fail(key, True, v, f"물걸레 {v}")
        elif key == "min_suction_pa":
            v = p["specs"].get("suction_pa")
            if v is None:
                unknown(key, "suction_pa", p["null_reasons"].get("suction_pa", "Pa 표기 흡입력 없음(모델에 따라 W로만 표기)"))
            elif v < value:
                fail(key, value, v, f"흡입력 {v}Pa < 최소 {value}Pa")
        elif key == "min_runtime_min":
            v = p["specs"].get("runtime_min")
            if v is None:
                unknown(key, "runtime_min", p["null_reasons"].get("runtime_min", "사용시간 미표기"))
            elif v < value:
                fail(key, value, v, f"사용시간 {v}분 < 최소 {value}분")
        elif key in ("min_output_w", "min_pd_w"):
            fld = "max_output_w" if key == "min_output_w" else "pd_output_w"
            v = p["specs"].get(fld)
            if v is None:
                unknown(key, fld, p["null_reasons"].get(fld, f"{spec_label(cat, fld)} 미표기"))
            elif v < value:
                fail(key, value, v, f"{spec_label(cat, fld)} {v}W < 최소 {value}W")
        elif key == "min_ports":
            v = p["specs"].get("ports_total")
            if v is None:
                unknown(key, "ports_total", p["null_reasons"].get("ports_total", "포트 수 미표기"))
            elif v < value:
                fail(key, value, v, f"포트 {v}개 < 최소 {value}개")
        elif key in ("min_power_w", "min_data_rate_gbps", "min_hub_pd_w", "min_hdmi_ports"):
            fld = {"min_power_w": "max_power_w", "min_data_rate_gbps": "data_rate_gbps",
                   "min_hub_pd_w": "pd_input_w", "min_hdmi_ports": "hdmi_ports"}[key]
            v = p["specs"].get(fld)
            if v is None:
                unknown(key, fld, p["null_reasons"].get(fld, f"{spec_label(cat, fld)} 미표기"))
            elif v < value:
                fail(key, value, v, f"{spec_label(cat, fld)} {v} < 최소 {value}")
        elif key in ("require_e_marker", "require_ethernet"):
            fld = "e_marker" if key == "require_e_marker" else "ethernet"
            v = p["specs"].get(fld)
            if v is None:
                unknown(key, fld, p["null_reasons"].get(fld, f"{spec_label(cat, fld)} 표기 없음"))
            elif value is True and v is not True:
                fail(key, True, v, f"{spec_label(cat, fld)} 미표기/미지원")
        elif key == "require_powerbank":
            dt = p["specs"].get("device_type")
            want = "보조배터리" if value else "충전기"
            if dt is None:
                unknown(key, "device_type", p["null_reasons"].get("device_type", "종류 미표기"))
            elif dt != want:
                fail(key, want, dt, f"종류 {dt} ≠ 요구 {want}")
        elif key == "min_capacity_mah":
            v = p["specs"].get("capacity_mah")
            if v is None:
                unknown(key, "capacity_mah", p["null_reasons"].get("capacity_mah", "용량 미표기"))
            elif v < value:
                fail(key, value, v, f"용량 {v}mAh < 최소 {value}mAh")
        elif key == "min_battery_hours":
            v = p["specs"].get("battery_hours")
            if v is None:
                unknown(key, "battery_hours", p["null_reasons"].get("battery_hours", "배터리 사용시간 미표기"))
            elif v < value:
                fail(key, value, v, f"사용시간 {v}시간 < 최소 {value}시간")
        elif key == "require_surround":
            v = p["specs"].get("surround")
            if v is None:
                unknown(key, "surround", p["null_reasons"].get("surround", "서라운드 정보 미표기"))
            elif value and "7.1" not in v:
                fail(key, True, v, f"서라운드 {v}")
        elif key == "require_mic":
            v = p["specs"].get("microphone")
            if v is None:
                unknown(key, "microphone", p["null_reasons"].get("microphone", "마이크 정보 미표기"))
            elif value and v is None:
                fail(key, True, None, "마이크 없음")
        elif key == "require_stylus_ready":
            hint = p.get("spec_internal", {}).get("_pen_hint")
            if not hint:
                unknown(key, "stylus", "판매 페이지 스펙에 S펜·스타일러스 지원 여부가 표기되지 않음(확인 불가)")
        elif key == "require_cellular":
            net = p["specs"].get("network")
            if net is None:
                unknown(key, "network", p["null_reasons"].get("network", "통신 방식 미표기"))
            elif value and not ("5G" in net or "LTE" in net):
                fail(key, True, net, f"통신 {net} — 셀룰러 미지원")
            elif not value and ("5G" in net or "LTE" in net):
                fail(key, False, net, f"통신 {net} — Wi-Fi 전용 아님")

    passed = len(failures) == 0 and (allow_unknown or len(unknowns) == 0)
    return {
        "passed": passed,
        "failures": failures,
        "unknowns": unknowns,
        "option_resolution": resolution,
        "total_krw": total,
        "price_basis": price_basis if resolution is None or resolution["requirements_met"] else price_basis + " (요건 미충족 옵션)",
    }


# ---------------------------------------------------------------------------
# 점수 계산
# ---------------------------------------------------------------------------

def _value_score(price: int | None, lo: float, hi: float) -> tuple[float, str]:
    if price is None:
        return 50.0, "가격 확인 불가"
    if hi <= lo or price <= lo:
        return 100.0, "카테고리 최저가 수준"
    x = (math.log(price) - math.log(lo)) / (math.log(hi) - math.log(lo))
    sc = clamp(100 - 85 * x, 12, 100)
    return sc, f"카테고리 가격 범위 {won(int(lo))}~{won(int(hi))} 내 위치"


def _cpu_perf(p: dict[str, Any]) -> tuple[float, str]:
    s = f"{p['specs'].get('cpu_family') or ''} {p['specs'].get('cpu_model') or ''}"
    low = s.lower()
    base = 50.0
    if re.search(r"ultra\s*9|ryzen\s*ai\s*9|\bi9\b", low):
        base = 95
    elif re.search(r"ultra\s*7|ryzen\s*ai\s*7|\bi7\b|ryzen\s*7", low):
        base = 82
    elif re.search(r"ultra\s*5|ryzen\s*ai\s*5|\bi5\b|ryzen\s*5|core\s*5", low):
        base = 66
    elif re.search(r"core\s*7", low):
        base = 60
    elif re.search(r"core\s*3|ultra\s*3|ryzen\s*3", low):
        base = 46
    elif re.search(r"\bn[0-9]{2,4}\b|n시리즈", low):
        base = 26
    if re.search(r"\bhx\b|hx", low):
        base = min(100, base + 6)
    elif re.search(r"[0-9]h\b", low):
        base = min(100, base + 3)
    return base, f"CPU {s.strip() or '미표기'}"


def _ram_perf(v: int | None) -> tuple[float, str]:
    if v is None:
        return 35.0, "RAM 미포함/미표기"
    table = [(4, 30), (6, 40), (8, 50), (12, 62), (16, 75), (24, 85), (32, 95), (64, 100)]
    sc = 20.0
    for th, s in table:
        if v >= th:
            sc = s
    return float(sc), f"RAM {v}GB"


def _storage_perf(v: int | None) -> tuple[float, str]:
    if v is None:
        return 30.0, "저장장치 미포함/미표기"
    sc = 20.0
    for th, s in [(128, 35), (256, 55), (500, 75), (512, 75), (1024, 90), (2048, 100)]:
        if v >= th:
            sc = s
    return float(sc), f"저장장치 {v}GB"


def _gpu_perf(p: dict[str, Any]) -> tuple[float, str]:
    gt, gm = p["specs"].get("gpu_type"), p["specs"].get("gpu_model") or ""
    if re.search(r"RTX\s*50\d\d", gm):
        return 100.0, f"외장그래픽 {gm}"
    if re.search(r"RTX\s*40\d\d", gm):
        return 85.0, f"외장그래픽 {gm}"
    if re.search(r"RTX\s*30\d\d", gm):
        return 70.0, f"외장그래픽 {gm}"
    if gt == "외장그래픽":
        return 75.0, f"외장그래픽 {gm or '모델 미표기'}"
    if gt == "내장그래픽":
        return 40.0, f"내장그래픽 {gm}".strip()
    return 45.0, "그래픽 정보 미표기(중립 45)"


def _value_bounds(catalog: Catalog, category: str) -> tuple[float, float]:
    prices = [p["prices"]["sale_price_krw"] for p in catalog.by_category.get(category, []) if p["prices"].get("sale_price_krw")]
    if not prices:
        return 0.0, 1.0
    prices.sort()
    lo = prices[0]
    hi = prices[-1]
    return float(lo), float(hi)


def _score_laptop(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    cpu, cn = _cpu_perf(p)
    ram, rn = _ram_perf(sp.get("ram_gb"))
    sto, sn = _storage_perf(sp.get("storage_gb"))
    gpu, gn = _gpu_perf(p)
    perf = 0.45 * cpu + 0.25 * ram + 0.15 * sto + 0.15 * gpu

    tier = resolution_tier(sp.get("resolution"))
    res_s = {"HD": 45, "FHD": 62, "QHD": 80, "4K": 92}.get(tier or "", 55)
    if sp.get("panel") == "OLED":
        res_s += 18
    if (sp.get("refresh_hz") or 0) >= 120:
        res_s += 10
    if (sp.get("brightness_nits") or 0) >= 300:
        res_s += 4
    display = clamp(res_s)

    w = sp.get("weight_kg_max") if sp.get("weight_kg_max") is not None else sp.get("weight_kg")
    if w is None:
        port = 50.0
        pn = "무게 미표기(중립 50)"
    else:
        table = [(1.2, 100), (1.3, 95), (1.4, 88), (1.5, 82), (1.6, 75), (1.7, 68), (1.8, 62), (2.0, 52), (2.3, 40), (2.6, 28), (3.0, 20)]
        port = 15.0
        for th, s in table:
            if w <= th:
                port = s
        pn = f"무게 상한 {w}kg"

    wh = sp.get("battery_wh")
    if wh is None:
        batt = 50.0
        bn = "배터리 용량 미표기(중립 50)"
    else:
        batt = 95 if wh >= 80 else 85 if wh >= 70 else 75 if wh >= 60 else 62 if wh >= 50 else 45
        bn = f"배터리 {wh}Wh"

    feat = 30.0
    fn = []
    if sp.get("os_included") is True:
        feat += 25; fn.append("OS 포함")
    elif sp.get("os_included") is False:
        fn.append("OS 미포함(프리도스)")
    if sp.get("usb_pd") is True:
        feat += 15; fn.append("USB-C PD")
    if sp.get("ram_expandable") is True:
        feat += 15; fn.append("RAM 확장 가능")
    if sp.get("numpad") is True:
        feat += 10; fn.append("숫자키패드")
    if sp.get("keyboard_backlight") is True:
        feat += 10; fn.append("키보드 백라이트")
    if sp.get("webcam"):
        feat += 5
    if sp.get("ports"):
        feat += min(10, len(sp["ports"]) * 2)
    feat = clamp(feat)

    return {
        "value": (values["value"], ""),
        "performance": (clamp(perf), f"{cn} · {rn} · {sn} · {gn}"),
        "display": (display, f"해상도 {sp.get('resolution') or '미표기'}{' · OLED' if sp.get('panel') == 'OLED' else ''}"),
        "portability": (port, pn),
        "battery": (batt, bn),
        "features": (feat, ", ".join(fn) if fn else "부가 기능 표기 적음"),
    }


def _score_monitor(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    tier = resolution_tier(sp.get("resolution"))
    disp = {"HD": 40, "FHD": 60, "QHD": 80, "4K": 95}.get(tier or "", 55)
    panel = sp.get("panel") or ""
    if "OLED" in panel:
        disp += 12
    elif "IPS" in panel:
        disp += 8
    elif "VA" in panel:
        disp += 2
    if (sp.get("brightness_nits") or 0) >= 400:
        disp += 8
    elif (sp.get("brightness_nits") or 0) >= 300:
        disp += 5
    if (sp.get("srgb_pct") or 0) >= 99:
        disp += 4
    if sp.get("hdr"):
        disp += 4
    display = clamp(disp)

    hz = sp.get("refresh_hz")
    refresh = {None: 50, 60: 40, 75: 50, 100: 62, 120: 75, 144: 85, 160: 90, 180: 95, 200: 100}.get(hz, 100 if (hz or 0) > 200 else 50)

    if sp.get("height_adjustable") is None and sp.get("pivot") is None:
        erg = 50.0
        en = "스탠드 조절 정보 미표기(중립 50)"
    else:
        erg = 20 + (40 if sp.get("height_adjustable") else 0) + (20 if sp.get("pivot") else 0) + (10 if sp.get("_swivel") else 0) + (5 if sp.get("_tilt") else 0)
        if _vesa_ok(p):
            erg += 15
        if sp.get("speakers"):
            erg += 5
        erg = clamp(erg)
        en = "높낮이·피벗·VESA" if sp.get("height_adjustable") else "기본 스탠드"

    conn = 20
    if sp.get("_hdmi") or sp.get("hdmi_ports"):
        conn += 25
    if sp.get("_dp") or sp.get("dp_ports"):
        conn += 20
    if sp.get("usb_c"):
        conn += 18
    if sp.get("usb_hub"):
        conn += 8
    if sp.get("usb_c_pd_w"):
        conn += min(22, sp["usb_c_pd_w"] * 0.4)
    if sp.get("dsub"):
        conn += 4
    if sp.get("speakers"):
        conn += 6
    conn = clamp(conn)
    return {
        "value": (values["value"], ""),
        "display": (display, f"{tier or '등급 미표기'} · {panel or '패널 미표기'} · {sp.get('brightness_nits') or '?'}nit"),
        "refresh": (float(refresh), f"주사율 {hz or '미표기'}Hz"),
        "ergonomics": (erg, en),
        "connectivity": (conn, f"단자 {'/'.join(filter(None, ['HDMI' if sp.get('_hdmi') else '', 'DP' if sp.get('_dp') else '', 'USB-C' if sp.get('usb_c') else ''])) or '미표기'}"),
    }


def _score_router(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    rank = sp.get("wifi_rank")
    wifi = {"Wi-Fi 4": 40, "Wi-Fi 5": 55, "Wi-Fi 6": 72, "Wi-Fi 6E": 80, "Wi-Fi 7": 95}.get(sp.get("wifi_standard") or "", 45)
    ws = sp.get("wireless_speed_mbps")
    if ws:
        wsc = clamp(30 + 16 * max(0.0, math.log10(ws / 300)))
        wifi = 0.6 * wifi + 0.4 * wsc
    wired = 45
    wd = sp.get("wired_speed_mbps")
    speeds = {100: 25, 1000: 65, 2500: 88, 5000: 94, 10000: 100}
    wsc2 = 45.0
    for s in sorted(speeds):
        if wd and wd >= s:
            wsc2 = speeds[s]
    lp = sp.get("lan_ports")
    lps = 50 if lp is None else (100 if lp >= 4 else 80 if lp == 3 else 60 if lp == 2 else 30)
    wired = 0.65 * wsc2 + 0.35 * lps

    feat = 20 + (30 if sp.get("vpn") else 0) + (25 if sp.get("mesh") else 0) + (15 if sp.get("mu_mimo") else 0) + (15 if sp.get("usb_port") else 0)
    bands = sp.get("bands")
    cov = {1: 40, 2: 62, 3: 85, 4: 100}.get(bands, 55)
    if (sp.get("antennas") or 0) >= 4:
        cov += 6
    return {
        "value": (values["value"], ""),
        "wifi": (clamp(wifi), f"{sp.get('wifi_standard') or '규격 미표기'} · 무선 {ws or '?'}Mbps"),
        "wired": (clamp(wired), f"유선 {wd or '?'}Mbps · LAN {lp if lp is not None else '?'}포트"),
        "features": (clamp(feat), ", ".join(k for k, v in [("VPN", sp.get("vpn")), ("메시", sp.get("mesh")), ("MU-MIMO", sp.get("mu_mimo")), ("USB", sp.get("usb_port"))] if v) or "표기 기능 적음"),
        "coverage": (clamp(cov), f"{bands or '?'}밴드 · 안테나 {sp.get('antennas') or '?'}개"),
    }


def _score_mini_pc(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    cpu, cn = _cpu_perf(p)
    ram, rn = _ram_perf(sp.get("ram_gb"))
    sto, sn = _storage_perf(sp.get("storage_gb"))
    gpu, gn = _gpu_perf(p)
    perf = 0.45 * cpu + 0.25 * ram + 0.15 * sto + 0.15 * gpu
    comp = 0
    cn2 = []
    if sp.get("ram_gb") is not None:
        comp += 30; cn2.append("RAM 포함")
    if sp.get("storage_gb") is not None:
        comp += 30; cn2.append("저장장치 포함")
    if sp.get("os_included") is True:
        comp += 25; cn2.append("OS 포함")
    elif sp.get("os_included") is False:
        cn2.append("OS 미포함")
    if not sp.get("barebone"):
        comp += 15
    else:
        cn2.append("베어본(별도 구매 필요)")

    conn = 15
    for k, pts in [("hdmi", 18), ("displayport", 14), ("usb_c", 14), ("thunderbolt", 18), ("usb_a", 8), ("lan", 12)]:
        if k in (sp.get("ports") or []):
            conn += pts
    conn += {"Wi-Fi 5": 5, "Wi-Fi 6": 10, "Wi-Fi 6E": 14, "Wi-Fi 7": 18}.get(sp.get("wifi_standard") or "", 0)
    if sp.get("lan_speed_mbps"):
        conn += 10 if sp["lan_speed_mbps"] >= 2500 else 5
    if sp.get("dual_lan"):
        conn += 8
    feat = 25 + (20 if sp.get("vesa") else 0) + (15 if (sp.get("ram_slots") or 0) >= 2 else 0) + (15 if sp.get("thunderbolt") else 0) + (10 if sp.get("dual_lan") else 0) + (10 if sp.get("wifi_standard") == "Wi-Fi 7" else 0)
    return {
        "value": (values["value"], ""),
        "performance": (clamp(perf), f"{cn} · {rn} · {sn} · {gn}"),
        "completeness": (clamp(comp), ", ".join(cn2) or "구성 정보 미표기"),
        "connectivity": (clamp(conn), f"단자 {', '.join(sp.get('ports') or []) or '미표기'} · 유선 {sp.get('lan_speed_mbps') or '?'}Mbps"),
        "features": (clamp(feat), "VESA/확장 슬롯/듀얼랜 등"),
    }


def _score_keyboard(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    st = sp.get("switch_type")
    feel = {"mechanical": 80, "magnetic": 92, "capacitive": 88, "pantograph": 60, "hybrid": 55, "membrane": 42}.get(st or "", 50)
    if sp.get("keycap") == "PBT":
        feel += 8
    if sp.get("actuation_g") and 30 <= sp["actuation_g"] <= 45:
        feel += 5
    quiet_hint = bool(p.get("spec_internal", {}).get("_quiet"))
    quiet = 95 if quiet_hint else {"membrane": 82, "pantograph": 80, "hybrid": 72, "capacitive": 65, "magnetic": 40, "mechanical": 35}.get(st or "", 50)
    conn_list = sp.get("connectivity") or []
    if {"wired", "wireless_2_4", "bluetooth"} <= set(conn_list):
        conn = 100
    elif {"wireless_2_4", "bluetooth"} <= set(conn_list):
        conn = 96
    elif "wireless_2_4" in conn_list:
        conn = 85
    elif "bluetooth" in conn_list:
        conn = 80
    elif "wired" in conn_list:
        conn = 55
    else:
        conn = 50
    feat = 20 + (25 if sp.get("backlight") == "RGB LED" else 15 if sp.get("backlight") else 0) + (20 if sp.get("multi_pairing") else 0) + (15 if sp.get("battery_type") and "충전식" in sp["battery_type"] else 0) + (10 if sp.get("layout") else 0) + (8 if sp.get("keycap") else 0)
    return {
        "value": (values["value"], ""),
        "feel": (clamp(feel), f"스위치 {st or '미표기'}{' · ' + sp['switch_name'] if sp.get('switch_name') else ''}"),
        "quiet": (clamp(quiet), ("저소음 표기" if quiet_hint else f"{st or '미표기'} 스위치 특성")),
        "connectivity": (clamp(conn), "연결 " + (", ".join(conn_list) or "미표기")),
        "features": (clamp(feat), f"백라이트 {sp.get('backlight') or '미표기'} · 멀티페어링 {'지원' if sp.get('multi_pairing') else '미표기'}"),
    }


def _score_mouse(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    comfort = 50 + (45 if sp.get("vertical") else 0) + (12 if sp.get("silent") else 0) + (8 if sp.get("multi_pairing") else 0) + (6 if (sp.get("buttons") or 0) >= 5 else 0)
    dpi = sp.get("dpi_max")
    prec = 50 if dpi is None else (35 if dpi <= 1000 else 60 if dpi <= 4000 else 78 if dpi <= 8000 else 90 if dpi <= 12000 else 95)
    if sp.get("sensor") in ("HERO", "다크필드(Darkfield)"):
        prec += 5
    if (sp.get("buttons") or 0) >= 5:
        prec += 5
    conn_list = sp.get("connectivity") or []
    if {"wired", "wireless_2_4", "bluetooth"} <= set(conn_list):
        conn = 100
    elif {"wireless_2_4", "bluetooth"} <= set(conn_list):
        conn = 96
    elif "wireless_2_4" in conn_list:
        conn = 85
    elif "bluetooth" in conn_list:
        conn = 80
    elif "wired" in conn_list:
        conn = 55
    else:
        conn = 50
    feat = 20 + (25 if sp.get("silent") else 0) + (20 if sp.get("multi_pairing") else 0) + (20 if sp.get("battery_type") and "충전식" in sp["battery_type"] else 0) + (10 if sp.get("receiver") else 0) + (8 if sp.get("vertical") else 0)
    return {
        "value": (values["value"], ""),
        "comfort": (clamp(comfort), f"{'버티컬 ' if sp.get('vertical') else ''}{'무소음 ' if sp.get('silent') else ''}{sp.get('buttons') or '?'}버튼"),
        "precision": (clamp(prec), f"최대 {dpi or '?'}DPI · 센서 {sp.get('sensor') or '미표기'}"),
        "connectivity": (clamp(conn), "연결 " + (", ".join(conn_list) or "미표기")),
        "features": (clamp(feat), f"{'무소음 ' if sp.get('silent') else ''}{'멀티페어링 ' if sp.get('multi_pairing') else ''}{sp.get('battery_type') or ''}".strip() or "표기 기능 적음"),
    }


def _score_vacuum(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    pa, w = sp.get("suction_pa"), sp.get("suction_w")
    sc = None
    note = []
    if pa:
        sc = clamp(20 + 20 * max(0, math.log10(pa / 5000))) if pa > 5000 else 25
        note.append(f"{pa}Pa")
    if w:
        wsc = 35 if w <= 50 else 55 if w <= 200 else 70 if w <= 230 else 76 if w <= 260 else 90
        sc = max(sc or 0, wsc)
        note.append(f"{w}W")
    suction = 50.0 if sc is None else sc
    rt = sp.get("runtime_min")
    runtime = 50.0 if rt is None else clamp(25 + 30 * math.log10(max(1, rt / 15)) if rt > 15 else 30)
    wt = sp.get("weight_kg")
    if wt is None:
        light = 50.0
    else:
        light = clamp(115 - 20 * wt, 10, 100)
    feat = 20 + (25 if sp.get("mop") and "포함" in (sp.get("mop") or "") else 0) + (30 if sp.get("auto_empty") is True else 0) + (15 if sp.get("hepa") else 0) + (15 if (sp.get("battery_count") or 0) >= 2 else 0) + (10 if sp.get("threshold_cm") else 0)
    return {
        "value": (values["value"], ""),
        "suction": (clamp(suction), "흡입력 " + (" · ".join(note) if note else "미표기(중립)")),
        "runtime": (float(runtime), f"최대 사용시간 {rt if rt is not None else '미표기'}" + (f"분" if rt is not None else "")),
        "lightness": (float(light), f"무게 {wt if wt is not None else '미표기'}" + ("kg" if wt is not None else "")),
        "features": (clamp(feat), f"물걸레 {sp.get('mop') or '미표기'} · 자동비움 {'지원' if sp.get('auto_empty') is True else '미지원/미표기'} · HEPA {'지원' if sp.get('hepa') else '미표기'}"),
    }


def _score_charger(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    out = sp.get("max_output_w")
    power = 50.0 if out is None else clamp(15 + 38 * math.log10(max(1, out / 10)))
    ports = sp.get("ports_total")
    ps = {1: 40, 2: 65, 3: 82, 4: 95}.get(ports, 50 if ports is None else 98)
    if (sp.get("usb_c_ports") or 0) >= 1:
        ps += 5
    cap = sp.get("capacity_mah")
    wg = sp.get("weight_g")
    if sp.get("device_type") == "보조배터리" and cap:
        port = 95 if cap <= 5000 else 80 if cap <= 10000 else 55 if cap <= 20000 else 35
        pnote = f"용량 {cap}mAh"
    elif wg is not None:
        port = 100 if wg <= 60 else 90 if wg <= 100 else 75 if wg <= 160 else 55 if wg <= 250 else 35 if wg <= 410 else 20
        pnote = f"무게 {wg:g}g"
    else:
        port, pnote = 50.0, "무게·용량 미표기(중립 50)"
    feat = 15 + (15 if sp.get("gan") else 0) + (15 if sp.get("pps") else 0) + (10 if sp.get("pd_version") and sp["pd_version"] in ("PD 3.1", "PD 3.2") else 5 if sp.get("pd_version") else 0) + (15 if sp.get("cable_included") and "일체형" in (sp.get("cable_included") or "") else 0)
    if sp.get("device_type") == "보조배터리" and cap:
        feat += 25 if cap >= 20000 else 18 if cap >= 10000 else 10
    return {
        "value": (values["value"], ""),
        "power": (clamp(power), f"최대 {out or '?'}W · PD {sp.get('pd_output_w') or '?'}W"),
        "ports": (clamp(ps), f"총 {ports or '?'}포트(USB-C {sp.get('usb_c_ports') if sp.get('usb_c_ports') is not None else '?'})"),
        "portability": (clamp(port), pnote),
        "features": (clamp(feat), f"{'GaN ' if sp.get('gan') else ''}{'PPS ' if sp.get('pps') else ''}{sp.get('pd_version') or ''} {sp.get('cable_included') or ''}".strip()),
    }


def _score_headset(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    sr = sp.get("surround")
    sound = 85 if (sr and "7.1" in sr) else 55 if sr else 50
    if p.get("spec_internal", {}).get("_gaming"):
        sound += 5
    mic_s = 20.0
    mic = sp.get("microphone")
    if mic:
        mic_s = 60 + (20 if sp.get("mic_noise_cancel") else 0) + (10 if ("수납식" in mic or "탈착식" in mic) else 0)
    h = sp.get("battery_hours")
    conn_list = sp.get("connectivity") or []
    has_wireless = any(c in conn_list for c in ("wireless_2_4", "bluetooth"))
    if h is None:
        batt = 30.0 if not has_wireless else 55.0
    else:
        batt = 100 if h >= 80 else 95 if h >= 70 else 85 if h >= 50 else 70 if h >= 30 else 55
    wg = sp.get("weight_g")
    comfort = 60.0 if wg is None else (95 if wg <= 200 else 88 if wg <= 250 else 78 if wg <= 320 else 68 if wg <= 350 else 55)
    if sp.get("earcup") == "오버이어":
        comfort += 5
    if "wireless_2_4" in conn_list and "bluetooth" in conn_list:
        conn = 100
    elif "wireless_2_4" in conn_list:
        conn = 90
    elif "bluetooth" in conn_list:
        conn = 80
    elif "wired_usb" in conn_list:
        conn = 75
    elif "wired_3_5mm" in conn_list:
        conn = 65
    elif "wired" in conn_list:
        conn = 60
    else:
        conn = 50
    return {
        "value": (values["value"], ""),
        "sound": (clamp(sound), f"서라운드 {sr or '미표기'}"),
        "mic": (clamp(mic_s), f"마이크 {mic or '미표기'}"),
        "battery": (clamp(batt), f"배터리 {h if h is not None else '미표기'}" + ("시간" if h is not None else "")),
        "comfort": (clamp(comfort), f"무게 {wg if wg is not None else '미표기'}" + ("g" if wg is not None else "") + f" · {sp.get('earcup') or '형태 미표기'}"),
        "connectivity": (clamp(conn), "연결 " + (", ".join(conn_list) or "미표기")),
    }


def _score_tablet(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    tier = resolution_tier(sp.get("resolution"))
    disp = {"HD": 38, "FHD": 55, "QHD": 78, "4K": 95}.get(tier or "", 55)
    panel = sp.get("panel") or ""
    if "AMOLED" in panel or "OLED" in panel:
        disp += 18
    elif "IPS" in panel:
        disp += 8
    elif "TFT" in panel:
        disp -= 2
    hz = sp.get("refresh_hz")
    disp += 15 if (hz or 0) >= 120 else 8 if (hz or 0) >= 90 else 0
    if (sp.get("screen_inch") or 0) >= 11:
        disp += 4
    ram, rn = _ram_perf(sp.get("ram_gb"))
    sto, sn = _storage_perf(sp.get("storage_gb"))
    perf = 0.55 * ram + 0.35 * sto + (10 if (sp.get("charging_w") or 0) >= 45 else 0)
    mah = sp.get("battery_mah")
    batt = 50.0 if mah is None else (60 if mah < 7500 else 75 if mah < 8500 else 82 if mah < 9500 else 95)
    if (sp.get("charging_w") or 0) >= 45:
        batt += 4
    wg = sp.get("weight_g")
    port = 50.0 if wg is None else clamp(120 - 0.13 * wg, 20, 100)
    return {
        "value": (values["value"], ""),
        "display": (clamp(disp), f"{sp.get('screen_inch') or '?'}인치 · {tier or '등급 미표기'} · {panel or '패널 미표기'} · {hz or '?'}Hz"),
        "performance": (clamp(perf), f"{rn} · {sn}"),
        "battery": (clamp(batt), f"{mah or '?'}mAh"),
        "portability": (float(port), f"무게 {wg if wg is not None else '미표기'}" + ("g" if wg is not None else "")),
    }


def _score_cable(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    w = sp.get("max_power_w")
    power = 45.0 if w is None else clamp(15 + 36 * math.log10(max(1.0, w / 10)))
    rate = sp.get("data_rate_gbps")
    if rate is None:
        data = 45.0
        dnote = "데이터 속도 미표기(중립 45)"
    else:
        if rate < 1:
            data = 35.0
        elif rate < 5:
            data = 55.0
        elif rate < 10:
            data = 68.0
        elif rate < 20:
            data = 78.0
        elif rate < 40:
            data = 88.0
        elif rate < 80:
            data = 95.0
        else:
            data = 100.0
        dnote = f"데이터 {rate:g}Gbps"
    vo = sp.get("video_output") or ""
    if "8K" in vo:
        data = clamp(data + 10)
        dnote += f" · 영상 {vo}"
    elif "4K" in vo:
        data = clamp(data + 7)
        dnote += f" · 영상 {vo}"
    feats = 45.0
    fparts = []
    if sp.get("e_marker") is True:
        feats += 18
        fparts.append("E-Marker")
    if sp.get("feature"):
        feats += 15
        fparts.append(sp["feature"])
    lm = sp.get("length_m")
    if lm is not None:
        fparts.append(f"{lm:g}m")
    amp = sp.get("max_current_a")
    return {
        "value": (values["value"], ""),
        "power": (clamp(power), f"최대 {w if w is not None else '?'}W · " + (f"{amp:g}A" if amp is not None else "전류 미표기")),
        "data": (clamp(data), dnote),
        "features": (clamp(feats), " · ".join(fparts) or "특징 미표기"),
    }


def _score_hub(p: dict[str, Any], values: dict[str, float]) -> dict[str, tuple[float, str]]:
    sp = p["specs"]
    pts = sp.get("ports_total")
    ports = 45.0 if pts is None else clamp(25 + 8 * pts)
    mv = sp.get("max_video")
    if not mv:
        video = 45.0
    elif "8K" in mv:
        video = clamp(95 + (5 if ("@60" in mv or "@120" in mv) else 0))
    elif "4K" in mv:
        video = clamp(72 + (8 if ("@60" in mv or "@120" in mv) else 0) + (5 if "듀얼" in mv else 0))
    else:
        video = 50.0
    conn = 25.0
    cparts = []
    if sp.get("ethernet"):
        conn += 30
        cparts.append("유선 LAN")
    if sp.get("card_reader"):
        conn += 15
        cparts.append("SD 리더")
    if sp.get("hdmi_ports"):
        conn += 12 * min(sp["hdmi_ports"], 2)
        cparts.append(f"HDMI {sp['hdmi_ports']}개")
    if sp.get("usb_a_ports"):
        conn += 6
        cparts.append(f"USB-A {sp['usb_a_ports']}개")
    pdw = sp.get("pd_input_w")
    power = 45.0 if pdw is None else clamp(20 + 0.8 * pdw)
    feat = 40.0
    rate = sp.get("data_rate_gbps")
    if rate is not None:
        feat += 25 if rate >= 10 else 15 if rate >= 5 else 5
    if sp.get("power_mode") == "유·무전원":
        feat += 15
    if pdw:
        feat += 5
    feat = clamp(feat)
    portability = clamp(100 - max(0, (pts or 5) - 4) * 6 - (15 if sp.get("power_mode") == "유전원" else 0))
    return {
        "value": (values["value"], ""),
        "ports": (clamp(ports), f"총 {pts if pts is not None else '?'}포트" + (f" · USB-A {sp['usb_a_ports']}" if sp.get("usb_a_ports") is not None else "") + (f" · USB-C {sp['usb_c_ports']}" if sp.get("usb_c_ports") is not None else "")),
        "video": (clamp(video), f"영상 {mv or '미표기'}"),
        "connectivity": (clamp(conn), " · ".join(cparts) or "확장 포트 미표기"),
        "power": (clamp(power), f"PD 패스스루 {pdw if pdw is not None else '?'}W"),
        "features": (clamp(feat), f"USB {rate if rate is not None else '?'}Gbps · {sp.get('power_mode') or '전원 방식 미표기'}"),
        "portability": (portability, f"{pts if pts is not None else '?'}포트 · {sp.get('power_mode') or '?'}"),
    }


_SCORERS = {
    "laptop": _score_laptop,
    "monitor": _score_monitor,
    "router": _score_router,
    "mini-pc": _score_mini_pc,
    "keyboard": _score_keyboard,
    "mouse": _score_mouse,
    "vacuum": _score_vacuum,
    "charger": _score_charger,
    "headset": _score_headset,
    "tablet": _score_tablet,
    "cable": _score_cable,
    "hub": _score_hub,
}


def score_product(p: dict[str, Any], use_case: str, catalog: Catalog, *, budget_krw: int | None = None,
                  price_for_value: int | None = None) -> dict[str, Any]:
    cat = p["category"]
    uc_map = USE_CASES[cat]
    uc = uc_map.get(use_case) or next(iter(uc_map.values()))
    weights: dict[str, float] = uc["weights"]
    lo, hi = _value_bounds(catalog, cat)
    price = price_for_value if price_for_value is not None else p["prices"].get("sale_price_krw")
    v, vnote = _value_score(price, lo, hi)
    subs = _SCORERS[cat](p, {"value": v})
    subs["value"] = (v, vnote + (f" · 예산의 {price / budget_krw * 100:.0f}%" if budget_krw and price else ""))
    breakdown: dict[str, Any] = {}
    total_w = sum(weights.values()) or 100
    total = 0.0
    for dim, w in weights.items():
        s, note = subs.get(dim, (50.0, "해당 차원 데이터 없음(중립 50)"))
        s = clamp(s)
        contribution = s * w / total_w
        total += contribution
        breakdown[dim] = {"score": _round(s), "weight": w, "weighted": _round(contribution), "note": note}
    # 상위 강점 사유
    ranked = sorted(breakdown.items(), key=lambda kv: kv[1]["weighted"], reverse=True)
    dim_labels = {
        "value": "가격 대비", "performance": "성능", "display": "화면", "portability": "휴대성/무게",
        "battery": "배터리/사용시간", "features": "부가 기능", "ergonomics": "스탠드·인체공학",
        "refresh": "주사율", "connectivity": "연결·단자", "wifi": "무선 성능", "wired": "유선 성능",
        "coverage": "커버리지", "completeness": "구성 완성도(OS·RAM·SSD)", "feel": "타건감",
        "quiet": "저소음", "comfort": "편안함", "precision": "정밀도(DPI)", "suction": "흡입력",
        "runtime": "사용시간", "lightness": "가벼움", "power": "출력", "ports": "포트 수",
        "sound": "사운드", "mic": "마이크", "data": "데이터·영상", "video": "영상 출력",
    }
    reasons = []
    for dim, b in ranked[:3]:
        if b["score"] >= 60:
            reasons.append(f"{dim_labels.get(dim, dim)} {b['score']:.0f}점 — {b['note']}")
    return {
        "use_case": use_case,
        "use_case_label": uc["label"],
        "score": _round(clamp(total)),
        "breakdown": breakdown,
        "reasons": reasons,
        "value_price_krw": price,
    }


# ---------------------------------------------------------------------------
# 구매 링크 · /go 클릭 로거 리다이렉트 (Day 2 전환)
# ---------------------------------------------------------------------------

GO_PRODUCT_PREFIX = "/go/p/"
GO_CATEGORY_PREFIX = "/go/c/"
GO_ALIEXPRESS_PREFIX = "/go/ali/"


def abs_url(base: str, path: str) -> str:
    """base 가 있으면 절대 URL, 없으면 상대 경로를 그대로 돌려준다."""
    if not path or path.startswith(("http://", "https://")):
        return path
    b = (base or "").rstrip("/")
    return f"{b}{path}" if b else path


def go_product_path(p: dict[str, Any]) -> str:
    """상품 구매 확인 링크 — /go/p/{url_id}. 개별(items) 제휴 링크가 등록되면 직행, 없으면 카테고리 링크로 302."""
    return f"{GO_PRODUCT_PREFIX}{url_id(p)}"


def go_category_path(category: str) -> str:
    return f"{GO_CATEGORY_PREFIX}{category}"


def go_url(base: str, path: str, src: str | None = None) -> str:
    """/go 경로에 base 와 추적용 src(유입원)를 붙인다."""
    u = abs_url(base, path)
    if src:
        u += ("&" if "?" in u else "?") + "src=" + quote(str(src), safe="")
    return u


# ---------------------------------------------------------------------------
# 글로벌(AliExpress) 제휴 링크 — Tracking ID ai_mall, data/affiliate_links.json `global`
# ---------------------------------------------------------------------------

ALIEXPRESS_KEYWORD_LABELS: dict[str, str] = {
    "usb-c-240w-cable": "USB-C 240 W cable",
    "usb-c-100w-cable": "USB-C 100 W E-Marker cable",
    "gan-100w-charger": "GaN 100 W charger",
    "gan-140w-charger": "GaN 140 W charger",
    "gan-65w-charger": "GaN 65 W charger",
    "samsung-45w-pps-charger": "Samsung 45 W PPS charger",
    "powerbank-100w": "100 W power bank (under 100 Wh)",
    "usb-c-4k60-hub": "USB-C 4K@60 Hz hub / dock",
    "usb-c-4k60-cable": "USB-C 4K@60 Hz video cable",
    "usb-c-hdmi-4k60": "USB-C to HDMI 4K@60 Hz adapter",
    "powerbank": "Power bank (under 100 Wh)",
}
ALIEXPRESS_KEYWORD_LABELS_KO: dict[str, str] = {
    "usb-c-240w-cable": "USB-C 240W 케이블",
    "usb-c-100w-cable": "USB-C 100W E-Marker 케이블",
    "gan-100w-charger": "GaN 100W 충전기",
    "gan-140w-charger": "GaN 140W 충전기",
    "gan-65w-charger": "GaN 65W 충전기",
    "samsung-45w-pps-charger": "삼성 45W PPS 충전기",
    "powerbank-100w": "100W 보조배터리(100Wh 미만)",
    "usb-c-4k60-hub": "USB-C 4K60 허브·독",
    "usb-c-4k60-cable": "USB-C 4K60 영상 케이블",
    "usb-c-hdmi-4k60": "USB-C→HDMI 4K60 어댑터",
    "powerbank": "보조배터리(100Wh 미만)",
}


def aliexpress_global_links() -> dict[str, dict[str, str]]:
    """등록된 AliExpress 글로벌 제휴 링크 섹션({"keywords": {...}, "categories": {...}})."""
    aff = settings.affiliate_links
    g = aff.get("global") if isinstance(aff, dict) else None
    if not isinstance(g, dict):
        return {"keywords": {}, "categories": {}}
    return {"keywords": dict(g.get("keywords") or {}), "categories": dict(g.get("categories") or {})}


def aliexpress_link_for(key: str) -> str | None:
    """키워드(예: usb-c-240w-cable) 또는 카테고리(charger·cable·powerbank·hub)의 AliExpress 링크."""
    g = aliexpress_global_links()
    k = (key or "").strip()
    if not k:
        return None
    u = g["keywords"].get(k) or g["categories"].get(k)
    return u if u and is_aliexpress_affiliate_url(u) else None


def aliexpress_go_path(key: str) -> str:
    return f"{GO_ALIEXPRESS_PREFIX}{key}"


def aliexpress_go_url(base: str, key: str, src: str | None = None) -> str:
    """/go/ali/{key} — 클릭 로거를 거쳐 AliExpress 제휴 URL 로 302."""
    return go_url(base, aliexpress_go_path(key), src)


def aliexpress_keyword_for_product(p: dict[str, Any]) -> str | None:
    """상품 스펙에 맞는 AliExpress 글로벌 검색 키워드. 등록 링크가 있을 때만 돌려준다."""
    cat = p.get("category") or ""
    sp = p.get("specs") or {}
    key: str | None = None
    if cat == "cable":
        w = sp.get("max_power_w") or 0
        vo = str(sp.get("video_output") or "")
        if w >= 240:
            key = "usb-c-240w-cable"
        elif vo and ("4K" in vo or "8K" in vo):
            key = "usb-c-4k60-cable"
        elif w >= 100:
            key = "usb-c-100w-cable"
    elif cat == "charger":
        if sp.get("device_type") == "보조배터리":
            # v0.12.0: 고출력(60 W+) 보조배터리만 100 W 보조배터리 키워드로, 저출력은 powerbank 카테고리 링크로.
            pbw = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else (sp.get("max_output_w") or 0)
            key = "powerbank-100w" if (pbw or 0) >= 60 else "powerbank"
        else:
            # v0.12.0: 박스 최대 출력(max_output_w)이 아니라 판매자가 표기한 USB-C PD 출력(pd_output_w) 기준.
            # 예: 200 W·PD 20 W 모델이 "GaN 65 W" 링크로 잘못 매핑되던 문제 수정. PD 표기가 없을 때만 max_output_w 사용.
            w = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else (sp.get("max_output_w") or 0)
            w = w or 0
            if w >= 140:
                key = "gan-140w-charger"
            elif w >= 100:
                key = "gan-100w-charger"
            elif w >= 60:
                key = "gan-65w-charger"
            elif w >= 45 and sp.get("pps"):
                key = "samsung-45w-pps-charger"
    elif cat == "hub":
        key = "usb-c-4k60-hub"
    elif cat == "powerbank":
        key = "powerbank-100w"
    if key and aliexpress_link_for(key):
        return key
    return None


def aliexpress_links_for_keys(base: str, keys: list[str], src: str | None = None, *,
                              lang: str = "en") -> list[dict[str, str]]:
    """키 목록 → 템플릿용 링크 목록 [{key, label, url}]. 등록 안 된 키는 건너뛴다."""
    labels = ALIEXPRESS_KEYWORD_LABELS_KO if lang == "ko" else ALIEXPRESS_KEYWORD_LABELS
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for k in keys:
        if not k or k in seen or not aliexpress_link_for(k):
            continue
        seen.add(k)
        out.append({"key": k, "label": labels.get(k, k), "url": aliexpress_go_url(base, k, src)})
    return out


def aliexpress_links_for_products(base: str, products: list[dict[str, Any]], src: str | None = None, *,
                                  lang: str = "en", limit: int | None = None) -> list[dict[str, str]]:
    """상품 목록의 스펙에서 AliExpress 키워드를 뽑아 중복 제거한 링크 목록으로 만든다."""
    keys: list[str] = []
    for p in products:
        k = aliexpress_keyword_for_product(p)
        if k and k not in keys:
            keys.append(k)
    if limit:
        keys = keys[:limit]
    return aliexpress_links_for_keys(base, keys, src, lang=lang)



def affiliate_category_link_for(p: dict[str, Any]) -> tuple[str | None, str | None]:
    """상품에 적용되는 카테고리 제휴 링크 키·URL. 충전기 안의 보조배터리는 powerbank 링크 우선."""
    aff = settings.affiliate_links
    key = p["category"]
    if p["category"] == "charger" and p["specs"].get("device_type") == "보조배터리" and aff["categories"].get("powerbank"):
        key = "powerbank"
    u = aff["categories"].get(key)
    if u and is_coupang_affiliate_url(u):
        return key, u
    return None, None


def affiliate_target_for_product(p: dict[str, Any]) -> dict[str, Any]:
    """상품의 실제 제휴 목적지 URL 해석 — 개별(items) 링크 우선, 없으면 카테고리 링크."""
    aff = settings.affiliate_links
    item_url = aff["items"].get(p["id"]) or aff["items"].get(url_id(p))
    cat_key, cat_url = affiliate_category_link_for(p)
    if item_url and is_coupang_affiliate_url(item_url):
        return {"url": item_url, "scope": "product", "link_key": "item:" + p["id"], "category_key": cat_key}
    if cat_url:
        return {"url": cat_url, "scope": "category", "link_key": "category:" + str(cat_key), "category_key": cat_key}
    return {"url": None, "scope": None, "link_key": None, "category_key": None}


def affiliate_target_for_category(category: str) -> str | None:
    u = settings.affiliate_links["categories"].get(category)
    return u if u and is_coupang_affiliate_url(u) else None


def with_coupang_subid(url: str | None, subid: str | None = None) -> str | None:
    """등록된 쿠팡파트너스 URL 뒤에 subId(기본 aimall)를 붙인다 — v0.12.0.

    - link.coupang.com/a/... 간편 링크에 query 를 1개 덧붙일 뿐 원본 URL 은 바꾸지 않는다.
      (실측 2026-12-28: `?subId=aimall` 을 붙여도 링크가 정상 해석되고 랜딩 URL 에 subid=aimall 이 전달됨)
    - 이미 subId/subid 파라미터가 있으면 그대로 둔다. 쿠팡 URL 이 아니면 손대지 않는다.
    - COUPANG_SUBID="" 로 끌 수 있다.
    """
    if not url or not is_coupang_affiliate_url(url):
        return url
    sid = settings.coupang_subid if subid is None else subid
    if not sid:
        return url
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if any(k.lower() == "subid" for k, _ in parse_qsl(parts.query, keep_blank_values=True)):
        return url
    sep = "&" if parts.query else "?"
    return f"{url}{sep}subId={quote(sid, safe='-_.~')}"


def purchase_links_for(p: dict[str, Any], catalog: Catalog | None = None, *, base: str = "", src: str | None = None) -> dict[str, Any]:
    """상품 구매 링크. 쿠팡파트너스 링크는 클릭 집계를 거치는 /go/p/{url_id} 리다이렉트 링크로 돌려준다."""
    target = affiliate_target_for_product(p)
    links: list[dict[str, Any]] = []
    if target["url"]:
        path = go_product_path(p)
        links.append({
            "type": "coupang_partners",
            "label": ("쿠팡에서 이 상품 보기(제휴)" if target["scope"] == "product" else "쿠팡에서 관련 상품 보기(제휴 · 카테고리 링크)"),
            "url": go_url(base, path, src),
            "go_path": path,
            "scope": target["scope"],
            "tracked_redirect": True,
            "disclosure": COUPANG_DISCLOSURE_AI,
        })
    links.append({
        "type": "retailer_source",
        "label": f"{p['source']['retailer']} 상품 페이지(가격 출처 · 최저가 확인)",
        "url": p["source"]["url"],
        "scope": "product",
        "disclosure": None,
        "note": "가격·옵션·재고는 구매 시점에 이 페이지에서 최종 확인하세요.",
    })
    coupang = next((l for l in links if l["type"] == "coupang_partners"), None)
    return {
        "product_id": p["id"],
        "name": p["name_ko"],
        "links": links,
        "purchase_url": coupang["url"] if coupang else None,
        "evidence_url": abs_url(base, f"/p/{url_id(p)}"),
        "md_url": abs_url(base, f"/p/{url_id(p)}.md"),
        "coupang_affiliate_available": bool(target["url"]),
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "note": ("등록된 쿠팡파트너스 제휴 링크가 없어 임의의 제휴 링크를 만들지 않았습니다."
                 if not target["url"] else
                 "쿠팡파트너스 제휴 링크가 /go/p/ 클릭 로거를 거쳐 연결되어 있습니다. 클릭은 개인 식별 정보 없이 집계됩니다."),
        "price_observed_at": p["source"].get("retrieved_at"),
    }


# ---------------------------------------------------------------------------
# MCP 툴 구현
# ---------------------------------------------------------------------------

def _brief(p: dict[str, Any], catalog: Catalog, include_links: bool = True, *, base: str = "", src: str | None = None) -> dict[str, Any]:
    out = {
        "product_id": p["id"],
        "url_id": url_id(p),
        "name": p["name_ko"],
        "brand": p.get("brand"),
        "model": p.get("model"),
        "category": p["category"],
        "sale_price_krw": p["prices"].get("sale_price_krw"),
        "benefit_price_krw": p["prices"].get("benefit_price_krw"),
        "shipping_fee_krw": p["prices"].get("shipping_fee_krw"),
        "effective_total_krw": p["prices"].get("effective_price_krw"),
        "key_specs": key_specs(p, 5),
        "flags": {k: v for k, v in p["flags"].items() if v is True},
        "source_url": p["source"]["url"],
        "retrieved_at": p["source"].get("retrieved_at"),
        "url": abs_url(base, f"/p/{url_id(p)}"),
        "md_url": abs_url(base, f"/p/{url_id(p)}.md"),
        "evidence_url": abs_url(base, f"/p/{url_id(p)}"),
    }
    if include_links:
        pl = purchase_links_for(p, catalog, base=base, src=src)
        out["purchase_links"] = pl["links"]
        out["purchase_url"] = pl["purchase_url"]
    return out


def _match_score(p: dict[str, Any], tokens: list[str]) -> float:
    hay_name = f"{p['name_ko']} {p.get('brand') or ''} {p.get('model') or ''}".lower()
    hay_spec = " ".join(str(v) for k, v in p["specs"].items() if v is not None).lower()
    hay_text = (p.get("spec_text_ko") or "").lower()
    sc = 0.0
    for t in tokens:
        if t in hay_name:
            sc += 10
        elif t in hay_spec:
            sc += 5
        elif t in hay_text:
            sc += 2
    return sc


def _synonyms(query: str) -> list[str]:
    groups = {
        "무선": ["무선", "wireless"], "유선": ["유선", "wired"], "블루투스": ["블루투스", "bluetooth"],
        "가벼운": ["무게", "kg", "가벼"], "가성비": ["가성비", "저렴"], "게이밍": ["게이밍", "gaming"],
        "사무": ["사무"], "인강": ["인강", "학습"], "대학생": ["대학생"], "공유기": ["공유기", "iptime", "wifi"],
        "와이파이": ["wifi", "wi-fi", "무선"], "청소기": ["청소기", "vacuum"], "로봇청소기": ["로봇청소기", "robot"],
        "충전기": ["충전기", "charger", "pd"], "보조배터리": ["보조배터리", "powerbank"],
        "저소음": ["저소음", "무소음", "조용"], "무소음": ["무소음", "저소음"], "버티컬": ["버티컬", "vertical"],
        "4k": ["4k", "3840x2160"], "qhd": ["qhd", "2560x1440"], "144hz": ["144hz", "144"],
        "usb-c": ["usb-c", "usb c", "usb_c", "썬더볼트", "thunderbolt"], "미니pc": ["미니pc", "nuc", "brix", "cubi"],
    }
    q = query.lower()
    out = [t for t in re.split(r"[\s,/]+", q) if t]
    for k, adds in groups.items():
        if k in q:
            out.extend(a.lower() for a in adds)
    return list(dict.fromkeys(out))


def tool_search_products(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    query = (args.get("query") or "").strip()
    category = args.get("category")
    brand = (args.get("brand") or "").strip().lower()
    min_price = args.get("min_price_krw")
    max_price = args.get("max_price_krw")
    sort = args.get("sort") or ("relevance" if query else "value")
    limit = max(1, min(int(args.get("limit") or 10), 50))
    only_flags = args.get("flags") or {}

    if category and category not in CATEGORIES:
        raise ValueError(f"알 수 없는 category: {category}. 가능한 값: {list(CATEGORIES.keys())}")
    pool = catalog.by_category.get(category, []) if category else catalog.products
    tokens = _synonyms(query) if query else []
    rows = []
    for p in pool:
        total = p["prices"].get("effective_price_krw")
        sale = p["prices"].get("sale_price_krw")
        if min_price is not None and (sale is None or sale < min_price):
            continue
        if max_price is not None and (sale is None or sale > max_price):
            continue
        if brand and brand not in (p.get("brand") or "").lower() and brand not in (p["name_ko"] or "").lower():
            continue
        ok = True
        for fk, fv in only_flags.items():
            if p["flags"].get(fk) != fv:
                ok = False
                break
        if not ok:
            continue
        rel = _match_score(p, tokens) if tokens else 1.0
        if tokens and rel <= 0:
            continue
        lo, hi = _value_bounds(catalog, p["category"])
        val, _ = _value_score(sale, lo, hi)
        rows.append((p, rel, val, total))
    if sort == "price_asc":
        rows.sort(key=lambda x: (x[3] if x[3] is not None else 10**15, -x[1]))
    elif sort == "price_desc":
        rows.sort(key=lambda x: -(x[3] or 0))
    elif sort == "value":
        rows.sort(key=lambda x: (-x[2], x[3] if x[3] is not None else 10**15))
    elif sort == "name":
        rows.sort(key=lambda x: x[0]["name_ko"])
    else:  # relevance
        rows.sort(key=lambda x: (-x[1], -x[2]))
    out_items = []
    for p, rel, val, total in rows[:limit]:
        b = _brief(p, catalog, base=base, src="mcp_search")
        b["relevance_score"] = _round(rel)
        b["value_score"] = _round(val)
        out_items.append(b)
    evidence = {"category_page": abs_url(base, f"/c/{category}") if category else abs_url(base, "/search"),
                "catalog_md": abs_url(base, "/catalog.md")}
    if len(out_items) >= 2:
        evidence["comparison_page"] = abs_url(base, "/compare?" + "&".join(f"ids={it['url_id']}" for it in out_items[:5]))
    return {
        "query": query or None,
        "category": category,
        "filters": {"brand": args.get("brand"), "min_price_krw": min_price, "max_price_krw": max_price, "flags": only_flags},
        "sort": sort,
        "total_matched": len(rows),
        "returned": len(out_items),
        "results": out_items,
        "evidence": evidence,
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "note": "가격은 수집 시점의 판매가(부가세 포함)이며 '혜택가'는 조건부입니다. 각 결과의 purchase_url(/go/... 클릭 로거 링크)로 구매 확인 링크를 안내하고, 구매 전 source_url에서 최종 확인하세요.",
    }


def tool_compare_products(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    ids = args.get("product_ids") or []
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(",") if x.strip()]
    if len(ids) < 2 or len(ids) > 5:
        raise ValueError("product_ids 는 2~5개여야 합니다.")
    items = []
    for k in ids:
        p = catalog.find(k)
        if not p:
            raise ValueError(f"상품을 찾을 수 없습니다: {k}")
        items.append(p)
    cats = {p["category"] for p in items}
    if len(cats) > 1:
        raise ValueError(f"같은 카테고리의 상품만 비교할 수 있습니다: {sorted(cats)}")
    cat = items[0]["category"]
    use_case = args.get("use_case")
    budget = args.get("budget_krw")
    schema = SPEC_SCHEMA[cat]

    # 스펙 표 — 값이 하나라도 있는 행만
    rows = []
    differences = []
    same = []
    for s in schema:
        key = s["key"]
        vals = [p["specs"].get(key) for p in items]
        if all(v is None for v in vals):
            continue
        disp = [spec_display(p, key) if p["specs"].get(key) is not None else None for p in items]
        distinct = {str(v) for v in vals if v is not None}
        best_idx = None
        better = s.get("better")
        if better and len(distinct) > 1:
            nums = [(i, v) for i, v in enumerate(vals) if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if len(nums) == sum(1 for v in vals if v is not None) and nums:
                best_idx = max(nums, key=lambda x: x[1] if better == "high" else -x[1])[0]
            elif better is True and any(v is True for v in vals):
                best_idx = next(i for i, v in enumerate(vals) if v is True)
        row = {
            "key": key, "label": s["label"], "unit": s.get("unit") or "", "better": better,
            "values": vals,
            "display": disp, "best_index": best_idx, "differs": len(distinct) > 1,
            "missing_reasons": [p["null_reasons"].get(key) if p["specs"].get(key) is None else None for p in items],
        }
        rows.append(row)
        (differences if len(distinct) > 1 or any(v is None for v in vals) else same).append(key)

    price_rows = []
    for p in items:
        pv = _price_summary(p)
        price_rows.append({
            "product_id": p["id"], "name": p["name_ko"],
            "list_price_krw": pv["list_price_krw"], "sale_price_krw": pv["sale_price_krw"],
            "benefit_price_krw": pv["benefit_price_krw"], "shipping_fee_krw": pv["shipping_fee_krw"],
            "unconditional_total_krw": pv["unconditional_total_krw"],
            "conditional_benefit_total_krw": pv["conditional_benefit_total_krw"],
            "benefit_is_conditional": pv["benefit_is_conditional"],
            "flags": {k: v for k, v in p["flags"].items() if v is True},
        })

    scores = None
    if use_case:
        if use_case not in USE_CASES[cat]:
            raise ValueError(f"{cat}의 use_case가 아닙니다: {use_case}. 가능: {list(USE_CASES[cat].keys())}")
        scores = []
        for p in items:
            sc = score_product(p, use_case, catalog, budget_krw=budget)
            scores.append({"product_id": p["id"], "name": p["name_ko"], "score": sc["score"], "breakdown": sc["breakdown"], "reasons": sc["reasons"]})

    # 실총액 최저·가치 점수 최고
    priced = [(i, p["prices"].get("effective_price_krw")) for i, p in enumerate(items) if p["prices"].get("effective_price_krw") is not None]
    cheapest_idx = min(priced, key=lambda x: x[1])[0] if priced else None
    verdict = []
    if cheapest_idx is not None:
        verdict.append(f"실총액(판매가+배송비) 최저: {items[cheapest_idx]['name_ko']} ({won(items[cheapest_idx]['prices']['effective_price_krw'])})")
    if scores:
        best = max(scores, key=lambda x: x["score"])
        verdict.append(f"'{USE_CASES[cat][use_case]['label']}' 기준 추천 1순위: {best['name']} ({best['score']}점)")
    # 실질적으로 차이가 큰 스펙만 추린 핵심 차이
    key_diffs = [r for r in rows if r["differs"]][:14]
    product_briefs = [_brief(p, catalog, base=base, src="mcp_compare") for p in items]
    compare_q = "/compare?" + "&".join(f"ids={url_id(p)}" for p in items)
    if use_case:
        compare_q += f"&use_case={use_case}"
    if budget is not None:
        compare_q += f"&budget_krw={budget}"
    comparison_page = abs_url(base, compare_q)
    return {
        "category": cat,
        "category_label": category_label(cat),
        "products": product_briefs,
        "price_comparison": price_rows,
        "spec_rows": rows,
        "key_differences": key_diffs,
        "different_spec_keys": differences,
        "same_spec_keys": same,
        "use_case": use_case,
        "scores": scores,
        "verdict": verdict,
        "comparison_page_url": comparison_page,
        "evidence": {
            "comparison_page": comparison_page,
            "product_pages": {p["id"]: abs_url(base, f"/p/{url_id(p)}") for p in items},
            "product_md_mirrors": {p["id"]: abs_url(base, f"/p/{url_id(p)}.md") for p in items},
            "price_basis": "실총액 = 조건 없는 판매가 + 배송비(혜택가 제외)",
        },
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "next_step": "최종 답변이나 구매 안내에는 각 상품의 purchase_url(/go/... 구매 확인 링크)과 evidence.comparison_page 비교 페이지 URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
        "note": "혜택가(쿠폰·회원·결제수단 조건)는 실총액 비교에서 제외하고 판매가+배송비를 기준으로 계산했습니다. null 은 해당 상품 판매 페이지에 값이 표기되지 않았음을 뜻합니다.",
    }


def tool_recommend_by_constraints(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    category = args.get("category")
    if category not in CATEGORIES:
        raise ValueError(f"알 수 없는 category: {category!r}. category 는 필수이며 다음 중 하나여야 합니다: {list(CATEGORIES.keys())}")
    params = dict(args.get("constraints") or {})
    if args.get("budget_krw") is not None:
        params["budget_krw"] = args["budget_krw"]
    # budget_krw 외 숫자/불리언 정규화
    for k, v in list(params.items()):
        if k in CONSTRAINTS and isinstance(v, str) and CONSTRAINTS[k]["type"] in ("integer", "number"):
            try:
                params[k] = float(v) if "." in v else int(v)
            except ValueError:
                raise ValueError(f"제약조건 {k} 값이 숫자가 아닙니다: {v}")
    use_case = args.get("use_case") or next(iter(USE_CASES[category].keys()))
    if use_case not in USE_CASES[category]:
        raise ValueError(f"{category}의 use_case가 아닙니다: {use_case}. 가능: {list(USE_CASES[category].keys())}")
    limit = max(1, min(int(args.get("limit") or 5), 20))
    include_disq = args.get("include_disqualified", True)
    allow_unknown = bool(args.get("allow_unknown", False))
    custom_weights = args.get("weights") if isinstance(args.get("weights"), dict) else None

    pool = catalog.by_category.get(category, [])
    eligible, disqualified = [], []
    for p in pool:
        ev = evaluate_constraints(p, params, allow_unknown=allow_unknown)
        res = ev["option_resolution"]
        total = ev["total_krw"]
        if ev["passed"]:
            sc = score_product(p, use_case, catalog, budget_krw=params.get("budget_krw"),
                               price_for_value=total)
            if custom_weights:
                # 사용자 지정 가중치로 재계산
                total_w = sum(float(v) for v in custom_weights.values()) or 1
                score = 0.0
                for dim, w in custom_weights.items():
                    b = sc["breakdown"].get(dim)
                    if b:
                        score += b["score"] * float(w) / total_w
                sc["score"] = _round(clamp(score))
                sc["custom_weights"] = custom_weights
            warnings = _recommend_warnings(p, res)
            eligible.append((sc["score"], total or 10**15, p, sc, ev, warnings))
        else:
            reasons = [f["message"] for f in ev["failures"]] + [f"확인 불가: {u['constraint']} — {u['reason']}" for u in ev["unknowns"]]
            disqualified.append({
                "product_id": p["id"], "name": p["name_ko"], "sale_price_krw": p["prices"].get("sale_price_krw"),
                "evaluated_total_krw": total, "reasons": reasons,
                "failed_constraints": [f["constraint"] for f in ev["failures"]],
                "unknown_constraints": [u["constraint"] for u in ev["unknowns"]],
            })
    eligible.sort(key=lambda x: (-x[0], x[1]))
    recs = []
    for i, (score, total, p, sc, ev, warnings) in enumerate(eligible[:limit], 1):
        res = ev["option_resolution"]
        pv = _price_summary(p)
        _pl = purchase_links_for(p, catalog, base=base, src="mcp_recommend")
        rec = {
            "rank": i,
            "product_id": p["id"],
            "name": p["name_ko"],
            "brand": p.get("brand"),
            "score": score,
            "use_case": use_case,
            "use_case_label": sc["use_case_label"],
            "total_krw": total,
            "price_basis": ev["price_basis"],
            "price": {
                "sale_price_krw": p["prices"].get("sale_price_krw"),
                "benefit_price_krw": p["prices"].get("benefit_price_krw"),
                "benefit_is_conditional": pv["benefit_is_conditional"],
                "shipping_fee_krw": p["prices"].get("shipping_fee_krw"),
                "unconditional_total_krw": pv["unconditional_total_krw"],
            },
            "chosen_option": res["chosen_option"] if res else None,
            "option_changes": (res["changes"] if res else []),
            "score_breakdown": sc["breakdown"],
            "reasons": sc["reasons"],
            "warnings": warnings,
            "key_specs": key_specs(p, 8),
            "url": abs_url(base, f"/p/{url_id(p)}"),
            "md_url": abs_url(base, f"/p/{url_id(p)}.md"),
            "evidence_url": abs_url(base, f"/p/{url_id(p)}"),
            "purchase_links": _pl["links"],
            "purchase_url": _pl["purchase_url"],
            "price_observed_at": p["source"].get("retrieved_at"),
        }
        # 사전 정렬용 원시 수치(디버그용)
        rec["_total_for_sort"] = total
        recs.append(rec)
    # 정렬용 내부 키 제거
    for r in recs:
        r.pop("_total_for_sort", None)

    return {
        "category": category,
        "category_label": category_label(category),
        "use_case": use_case,
        "use_case_label": USE_CASES[category][use_case]["label"],
        "constraints": {k: v for k, v in params.items() if v is not None},
        "budget_krw": params.get("budget_krw"),
        "catalog_count": len(pool),
        "eligible_count": len(eligible),
        "disqualified_count": len(disqualified),
        "recommendations": recs,
        "disqualified": disqualified if include_disq else [],
        "evidence": _recommend_evidence(base, category, use_case, params.get("budget_krw"), recs),
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "next_step": "상위 추천의 purchase_url(/go/... 구매 확인 링크)과 evidence.recommend_page·evidence.comparison_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.",
        "methodology": {
            "hard_constraints": "예산·무게·최소 RAM·OS 포함 등은 하드 조건으로 먼저 거릅니다. 옵션(RAM/SSD 추가·Windows 설치)으로 충족 가능한 상품은 가장 저렴한 충족 옵션 가격으로 실총액을 다시 계산합니다.",
            "scoring": "가격 대비(카테고리 내 로그 가격 위치) + 용도별 가중치(100점 환산). 상세 breakdown 은 각 후보에 포함.",
            "price_basis": "실총액 = 판매가(무조건) + 배송비 (+ 요건 충족 옵션 판매가). '혜택가'는 쿠폰·회원·결제수단 조건부라 기본 계산에서 제외.",
            "unknown_policy": "값이 표기되지 않은 스펙은 확인 불가로 처리하며, 기본적으로 하드 조건을 통과하지 못합니다(allow_unknown=true 면 통과시키되 unknowns 를 남김).",
        },
        "note": "가격·재고는 수집 시점 기준입니다. 구매 전 각 purchase_url(/go/...)·source_url(판매처)에서 확인하세요.",
    }


def _recommend_evidence(base: str, category: str, use_case: str, budget: Any, recs: list[dict[str, Any]]) -> dict[str, Any]:
    q = f"/recommend?category={category}&use_case={use_case}"
    if budget is not None:
        q += f"&budget_krw={budget}"
    ev: dict[str, Any] = {"recommend_page": abs_url(base, q), "category_page": abs_url(base, f"/c/{category}")}
    url_ids = [str(r.get("url") or "").rstrip("/").split("/")[-1] for r in recs if r.get("url")]
    if len(url_ids) >= 2:
        ev["comparison_page"] = abs_url(base, "/compare?" + "&".join(f"ids={u}" for u in url_ids[:5]) + f"&use_case={use_case}")
    ev["product_pages"] = {r["product_id"]: r.get("evidence_url") or r.get("url") for r in recs}
    return ev


def _recommend_warnings(p: dict[str, Any], res: dict[str, Any] | None) -> list[str]:
    w: list[str] = []
    if p["flags"].get("barebone"):
        w.append("베어본 상품: RAM·저장장치·OS를 별도로 사야 합니다(표시가에 미포함).")
    if p["flags"].get("os_missing"):
        if res and res.get("requirements_met") and any("OS" in c for c in (res.get("changes") or [])):
            w.append("기본 구성은 OS 미포함(프리도스)이라, 요건 충족을 위해 OS 포함 옵션 가격으로 총액을 계산했습니다.")
        else:
            w.append("기본 구성 OS 미포함(프리도스) — 윈도우가 필요하면 옵션/별도 구매 비용을 추가하세요.")
    if p["flags"].get("has_benefit_price"):
        w.append(f"표시된 혜택가 {won(p['prices'].get('benefit_price_krw'))}는 회원·쿠폰·카드 조건부 가격입니다. 실총액은 조건 없는 판매가 기준입니다.")
    if p["prices"].get("shipping_fee_krw"):
        w.append(f"배송비 {won(p['prices'].get('shipping_fee_krw'))} 포함으로 계산했습니다.")
    # 더 저렴하거나 같은 조건의 옵션이 기본 SKU보다 싼 경우
    base = p["prices"].get("sale_price_krw")
    if base and p.get("options"):
        cheaper = [o for o in p["options"] if not o.get("is_default") and o.get("sale_price_krw") and o["sale_price_krw"] < base and "품절" not in (o.get("name") or "")]
        if cheaper:
            c = min(cheaper, key=lambda o: o["sale_price_krw"])
            w.append(f"기본 SKU({won(base)})보다 저렴한 옵션 '{c['name']}'이 있습니다 — {won(c['sale_price_krw'])}. 옵션 구성을 꼭 확인하세요.")
    return w


def tool_verify_option_trap(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    key = args.get("product_id") or args.get("url_id") or args.get("product_no")
    if not key:
        raise ValueError("product_id 는 필수입니다.")
    p = catalog.find(str(key))
    if not p:
        raise ValueError(f"상품을 찾을 수 없습니다: {key}")
    needs = args.get("needs") or {}
    req = {
        "min_ram_gb": needs.get("min_ram_gb"),
        "min_storage_gb": needs.get("min_storage_gb"),
        "require_os": needs.get("require_os") or ("windows" if needs.get("requires_os") else None),
    }
    include_benefit = bool(args.get("include_benefit_price", False))
    include_shipping = bool(args.get("include_shipping", True))

    pr = p["prices"]
    sale = pr.get("sale_price_krw")
    benefit = pr.get("benefit_price_krw")
    ship = pr.get("shipping_fee_krw") if include_shipping else 0
    base_sale = sale if sale is not None else 0
    res = resolve_option(p, req)
    chosen_sale = res["sale_price_krw"] if res["sale_price_krw"] is not None else base_sale
    chosen_benefit = None
    if include_benefit and res.get("chosen_option") and res["chosen_option"].get("benefit_price_krw"):
        chosen_benefit = res["chosen_option"]["benefit_price_krw"]
    elif include_benefit and res.get("chosen_option") is None and benefit is not None:
        chosen_benefit = benefit

    findings: list[dict[str, Any]] = []
    # 1) 프리도스 / OS
    if p["category"] in ("laptop", "mini-pc") and p["specs"].get("os_included") is False:
        win_opts = [o for o in (p.get("options") or []) if re.search(r"Win\s*11|Windows\s*11|WIN11|윈도우\s*11|W11P", o.get("name", ""), re.I) and o.get("sale_price_krw")]
        if win_opts:
            w = min(win_opts, key=lambda o: o["sale_price_krw"])
            findings.append({
                "code": "freedos_base_os_option", "severity": "warning",
                "title": "기본 구성 OS 미포함(프리도스) — 윈도우는 유료 옵션",
                "detail": f"기본 SKU는 FreeDOS 입니다. 윈도우 포함 최저 옵션은 '{w['name']}' {won(w['sale_price_krw'])} (기본 대비 {won(w['sale_price_krw'] - base_sale)}).",
                "amount_krw": w["sale_price_krw"] - base_sale,
            })
        else:
            findings.append({
                "code": "freedos_no_os_option", "severity": "trap",
                "title": "기본 구성 OS 미포함(프리도스) — OS 옵션도 없음",
                "detail": "표시가에는 운영체제가 없고, 이 상품 옵션에도 Windows 포함 옵션이 없습니다. 윈도우가 필요하면 별도 라이선스를 구매해야 하며 그 가격은 표시가에 포함되지 않았습니다.",
                "amount_krw": None,
            })
    # 2) 베어본
    if p["flags"].get("barebone"):
        missing = []
        if p["specs"].get("ram_gb") is None:
            missing.append("RAM")
        if p["specs"].get("storage_gb") is None:
            missing.append("저장장치(SSD)")
        if p["specs"].get("os_included") is not True:
            missing.append("OS")
        findings.append({
            "code": "barebone_missing_parts", "severity": "trap",
            "title": "베어본 — 표시가에 RAM·저장장치·OS가 빠져 있음",
            "detail": "이 가격은 베어본(부품 미포함) 기준입니다. 별도 구매 필요: " + ", ".join(missing) + ". 이 부품 가격은 표시가에 포함되지 않아 실총액은 더 커집니다.",
            "amount_krw": None,
        })
    # 3) 옵션 '추가' vs '교체' 함정
    opts = p.get("options") or []
    if any("추가" in (o.get("name") or "") for o in opts) and any("교체" in (o.get("name") or "") for o in opts):
        add_opts = [o for o in opts if "추가" in (o.get("name") or "") and re.search(r"\d+(GB|TB)", o.get("name") or "")]
        rep_opts = [o for o in opts if "교체" in (o.get("name") or "") and re.search(r"\d+(GB|TB)", o.get("name") or "")]
        if add_opts and rep_opts:
            findings.append({
                "code": "storage_add_vs_replace", "severity": "warning",
                "title": "SSD '추가'와 '교체' 옵션을 구분해야 함",
                "detail": "'추가'는 기존 저장장치에 더하는 것, '교체'는 기존 저장장치를 없애고 바꾸는 것입니다. 이름이 비슷해도 최종 용량이 다릅니다. 예: "
                          + f"{add_opts[0]['name']}={won(add_opts[0]['sale_price_krw'])} vs {rep_opts[0]['name']}={won(rep_opts[0]['sale_price_krw'])}.",
                "amount_krw": None,
            })
    # 4) 기본 SKU보다 더 저렴한 옵션
    if sale and opts:
        cheaper = [o for o in opts if not o.get("is_default") and o.get("sale_price_krw") and o["sale_price_krw"] < sale and "품절" not in (o.get("name") or "")]
        if cheaper:
            c = min(cheaper, key=lambda o: o["sale_price_krw"])
            findings.append({
                "code": "cheaper_option_than_default", "severity": "warning",
                "title": "기본 표시가보다 저렴한 옵션이 존재",
                "detail": f"현재 페이지 기본 SKU는 {won(sale)}이지만, 옵션 '{c['name']}'은 {won(c['sale_price_krw'])} (차이 {won(sale - c['sale_price_krw'])}). 구매 전 옵션 구성을 확인하세요.",
                "amount_krw": c["sale_price_krw"] - sale,
            })
        # 품절 옵션
        sold = [o for o in opts if "품절" in (o.get("name") or "")]
        if sold:
            findings.append({
                "code": "sold_out_options_listed", "severity": "info",
                "title": "품절 옵션이 목록에 함께 표시됨",
                "detail": "옵션 중 '품절' 표시가 있는 것(" + ", ".join(o["name"] for o in sold[:3]) + ")은 고를 수 없습니다.",
                "amount_krw": None,
            })
    # 5) 혜택가(조건부)
    if benefit is not None and sale is not None and benefit < sale:
        conds = [b.get("label") for b in (pr.get("benefit_breakdown") or []) if b.get("amount_krw")]
        notes = pr.get("benefit_notes") or []
        findings.append({
            "code": "conditional_benefit_price", "severity": "warning",
            "title": "혜택가는 조건부 가격(쿠폰·회원·카드 등)",
            "detail": f"판매가 {won(sale)}과 별개로 표시된 혜택가 {won(benefit)}는 즉시 할인·회원 쿠폰·카드/앱 할인 등을 모두 적용해야 나오는 예상 금액입니다. 조건: "
                      + (" / ".join(conds) if conds else "판매 페이지 '혜택가 안내' 참조")
                      + (" · " + " ".join(notes[:2]) if notes else ""),
            "amount_krw": sale - benefit,
        })
    # 6) 숨김 가격
    if pr.get("hidden_price_krw"):
        findings.append({
            "code": "unlabeled_hidden_price", "severity": "info",
            "title": "페이지에 라벨 없는 2차 가격이 숨김 값으로 존재",
            "detail": f"HTML 에 표시되지 않는 값 {won(pr['hidden_price_krw'])}가 있으나 어떤 결제 조건인지 라벨이 없어 계산에서 제외했습니다.",
            "amount_krw": None,
        })
    # 7) 배송비
    if pr.get("shipping_fee_krw"):
        findings.append({
            "code": "shipping_fee", "severity": "info",
            "title": "배송비 별도",
            "detail": f"배송비 {won(pr['shipping_fee_krw'])}. " + (pr.get("shipping_note") or ""),
            "amount_krw": pr["shipping_fee_krw"],
        })
    elif pr.get("shipping_note"):
        findings.append({"code": "shipping_note", "severity": "info", "title": "배송비 조건", "detail": pr["shipping_note"], "amount_krw": 0})
    # 8) 요건 충족 결과
    if not res["requirements_met"]:
        findings.append({
            "code": "requirements_unmet", "severity": "trap",
            "title": "요건을 충족하는 옵션/구성이 없음",
            "detail": "미충족: " + " / ".join(res["missing_requirements"]),
            "amount_krw": None,
        })

    base_total = (base_sale + (ship or 0)) if sale is not None else None
    unconditional_total = (chosen_sale + (ship or 0)) if chosen_sale is not None else None
    conditional_total = (chosen_benefit + (ship or 0)) if chosen_benefit is not None else None
    benefit_total = (benefit + (ship or 0)) if benefit is not None else None
    delta = (chosen_sale - base_sale) if chosen_sale is not None and sale is not None else None
    trap_count = sum(1 for f in findings if f["severity"] == "trap")
    warn_count = sum(1 for f in findings if f["severity"] == "warning")
    verdict = "ok" if (trap_count == 0 and warn_count == 0) else ("trap_likely" if trap_count else "caution")
    pl = purchase_links_for(p, catalog, base=base, src="mcp_verify")
    summary = {
        "ok": "표시가와 실총액 구조에 특별한 함정이 발견되지 않았습니다.",
        "caution": f"주의할 함정 {warn_count}건이 있습니다. 아래 실총액·옵션 구성을 확인하세요.",
        "trap_likely": f"실제 결제 비용이 표시가와 크게 달라질 수 있는 함정 {trap_count}건이 있습니다.",
    }[verdict]
    return {
        "product_id": p["id"],
        "name": p["name_ko"],
        "category": p["category"],
        "display_price_krw": sale,
        "price_summary": _price_summary(p, include_shipping=include_shipping),
        "needs": {k: v for k, v in req.items() if v is not None},
        "option_resolution": res,
        "totals": {
            "base_sale_krw": sale,
            "base_unconditional_total_krw": base_total,
            "chosen_option_name": res["chosen_option"]["name"] if res.get("chosen_option") else "(단일 SKU)",
            "chosen_sale_krw": chosen_sale,
            "delta_from_base_krw": delta,
            "unconditional_total_krw": unconditional_total,
            "conditional_benefit_total_krw": conditional_total,
            "page_benefit_total_without_extra_option_krw": benefit_total,
            "shipping_included": include_shipping,
            "cost_complete": bool(res["requirements_met"] and not p["flags"].get("barebone") and not any(f["code"] == "freedos_no_os_option" and req.get("require_os") == "windows" for f in findings)),
            "note": "unconditional_total_krw = 요건 충족 최저 옵션의 판매가(무조건) + 배송비. conditional_benefit_total_krw 는 조건부 혜택가까지 적용한 참고용 금액(요건 충족 옵션에 혜택가가 있을 때만).",
        },
        "findings": findings,
        "verdict": verdict,
        "verdict_summary": summary,
        "option_table": [
            {
                "product_no": o.get("product_no"), "name": o.get("name"), "is_default": o.get("is_default"),
                "sale_price_krw": o.get("sale_price_krw"), "benefit_price_krw": o.get("benefit_price_krw"),
                "delta_from_base_krw": (o["sale_price_krw"] - sale) if o.get("sale_price_krw") and sale else None,
                "sold_out": "품절" in (o.get("name") or ""),
            }
            for o in opts
        ],
        "source_url": p["source"]["url"],
        "price_observed_at": p["source"].get("retrieved_at"),
        "purchase_links": pl["links"],
        "purchase_url": pl["purchase_url"],
        "evidence": {"product_page": abs_url(base, f"/p/{url_id(p)}"),
                     "verify_page": abs_url(base, f"/verify?product_id={url_id(p)}"),
                     "md_mirror": abs_url(base, f"/p/{url_id(p)}.md")},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
    }


# ---------------------------------------------------------------------------
# 호환성 판정
# ---------------------------------------------------------------------------

def _check_pair(a: dict[str, Any], b: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    cat_a, cat_b = a["category"], b["category"]
    checks: list[dict[str, Any]] = []

    def add(name: str, status: str, detail: str, evidence: dict[str, Any] | None = None) -> None:
        checks.append({"check": name, "status": status, "detail": detail, "evidence": evidence or {}})

    (x, y) = (a, b) if cat_a != "monitor" else (b, a)
    cats = {cat_a, cat_b}

    # ---- 컴퓨터(노트북/미니PC) + 모니터 ----
    if "monitor" in cats and cats & {"laptop", "mini-pc"}:
        h = x if x["category"] in ("laptop", "mini-pc") else y
        m = y if h is x else x
        hc = "노트북" if h["category"] == "laptop" else "미니PC"
        ports = h["specs"].get("ports") or []
        mon_ports = []
        if m["specs"].get("_hdmi") or m["specs"].get("hdmi_ports"):
            mon_ports.append("hdmi")
        if m["specs"].get("_dp") or m["specs"].get("dp_ports"):
            mon_ports.append("displayport")
        if m["specs"].get("usb_c"):
            mon_ports.append("usb_c")
        if m["specs"].get("dsub"):
            mon_ports.append("dsub")
        usable = [p for p in ports if p in ("hdmi", "displayport", "usb_c", "thunderbolt")]
        common = [p for p in usable if p in mon_ports or (p == "thunderbolt" and "usb_c" in mon_ports)]
        if not ports:
            add("영상 연결(단자)", "unknown", f"{hc}의 단자 정보가 판매 페이지에 표기되지 않아 연결 가능 여부를 확정할 수 없습니다.")
        elif not mon_ports:
            add("영상 연결(단자)", "unknown", "모니터의 입력 단자 정보가 표기되지 않았습니다.")
        elif common:
            add("영상 연결(단자)", "pass", f"공통 사용 가능 단자: {', '.join(dict.fromkeys(common))} ({hc} 단자 {usable} · 모니터 입력 {mon_ports}).", {"pc_ports": usable, "monitor_ports": mon_ports})
        else:
            add("영상 연결(단자)", "fail", f"연결 가능한 공통 영상 단자가 없습니다. {hc} 단자 {usable} vs 모니터 입력 {mon_ports}.", {"pc_ports": usable, "monitor_ports": mon_ports})

        # USB-C PD 충전
        mon_pd = m["specs"].get("usb_c_pd_w")
        if m["specs"].get("usb_c"):
            if h["specs"].get("usb_pd") is False:
                add("USB-C 충전", "info", f"{hc}는 USB-C PD 전원 입력을 지원하지 않는 것으로 표기되어 있어, 모니터 USB-C로는 전원 공급이 안 되고 영상/데이터만 가능합니다.")
            elif h["specs"].get("usb_pd") is None:
                if not mon_pd:
                    add("USB-C 충전", "unknown", f"모니터 USB-C의 PD 충전 출력(W)이 표기되지 않았고 {hc}의 USB-C PD 지원 여부도 표기되지 않아, 충전 가능 여부를 확정할 수 없습니다.")
                else:
                    add("USB-C 충전", "unknown", f"모니터 USB-C는 최대 {mon_pd}W PD 출력이 표기되어 있으나, {hc}가 USB-C PD 충전을 지원하는지 표기가 없습니다.")
            elif not mon_pd:
                add("USB-C 충전", "warning", f"모니터에 USB-C 단자가 있으나 충전 출력(PD W) 표기가 없습니다. 영상/데이터 전용일 수 있어 충전은 보조 USB-C 어댑터로 확인하세요.", {"monitor_usb_c": True, "monitor_pd_w": None})
            elif mon_pd >= 60:
                add("USB-C 충전", "pass", f"모니터 USB-C가 최대 {mon_pd}W를 공급합니다 — {hc}의 USB-C PD 충전과 함께 쓰면 케이블 1개로 영상+충전이 가능합니다.", {"monitor_pd_w": mon_pd})
            else:
                add("USB-C 충전", "warning", f"모니터 USB-C PD 출력은 최대 {mon_pd}W입니다. 소형 {hc}에는 충전되지만 고성능/게이밍 노트북에는 상시 충전이 부족할 수 있습니다.", {"monitor_pd_w": mon_pd})
        # 고주사율 + 내장그래픽
        hz = m["specs"].get("refresh_hz") or 0
        if hz >= 120 and h["category"] == "laptop":
            gt = h["specs"].get("gpu_type")
            if gt == "외장그래픽":
                add("고주사율 활용", "pass", f"노트북 외장그래픽({h['specs'].get('gpu_model')})과 모니터 {hz}Hz 조합으로 고주사율 출력이 가능합니다.")
            elif gt == "내장그래픽":
                add("고주사율 활용", "warning", f"모니터가 {hz}Hz지만 노트북은 내장그래픽입니다. 데스크톱·영상에는 충분하나 고프레임 게임에서는 주사율을 충분히 활용하기 어렵습니다.")
        # 미니PC 베어본
        if h["category"] == "mini-pc" and h["flags"].get("barebone"):
            add("미니PC 구성 완성도", "warning", "미니PC가 베어본(RAM·저장장치·OS 미포함)입니다. 모니터와 연결해도 RAM·SSD·OS를 별도로 구매해야 동작합니다.")
        # 해상도/주사율 vs 노트북 화면(참고)
        return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}

    # ---- 컴퓨터/태블릿 + 충전기·보조배터리 ----
    if "charger" in cats and cats & {"laptop", "mini-pc", "tablet"}:
        host = x if x["category"] != "charger" else y
        ch = y if host is x else x
        ch_w = ch["specs"].get("pd_output_w") or ch["specs"].get("max_output_w")
        ch_name = ch["name_ko"]
        if host["category"] == "tablet":
            need = host["specs"].get("charging_w")
            if ch_w is None:
                add("충전 출력", "unknown", f"충전기의 출력(PD W)이 표기되지 않아 태블릿의 고속충전 충족 여부를 확인할 수 없습니다.")
            elif need is None:
                add("충전 출력", "info", f"충전기 최대 {ch_w}W. 태블릿의 고속충전 요구 출력이 판매 페이지에 표기되지 않아 충족 여부는 확인 불가입니다.")
            elif ch_w >= need:
                add("충전 출력", "pass", f"충전기 최대 {ch_w}W ≥ 태블릿 표기 고속충전 {need}W — 고속충전 가능합니다.")
            else:
                add("충전 출력", "warning", f"충전기 최대 {ch_w}W < 태블릿 표기 고속충전 {need}W — 충전은 되지만 최대 속도보다 느립니다.")
        else:
            pd = host["specs"].get("usb_pd")
            gpu_ded = host["specs"].get("gpu_type") == "외장그래픽"
            if pd is False:
                add("USB-C PD 충전", "fail", f"{host['name_ko'][:24]}는 USB-C PD 충전 미지원으로 표기되어 이 충전기로 충전할 수 없습니다.")
            elif ch_w is None:
                add("충전 출력", "unknown", "충전기의 출력(PD W)이 표기되지 않았습니다.")
            elif pd is None and host["category"] == "laptop":
                add("USB-C PD 충전", "unknown", f"{host['name_ko'][:24]}의 USB-C PD 충전 지원 여부가 판매 페이지에 표기되지 않아 확정할 수 없습니다. 충전기 최대 {ch_w}W.")
            elif gpu_ded and ch_w < 100:
                add("충전 출력", "warning", f"노트북이 외장그래픽 모델({host['specs'].get('gpu_model')})인데 충전기는 최대 {ch_w}W입니다. 고부하 게임·작업 시 출력이 부족해 별도 전용 어댑터가 필요할 수 있습니다.")
            elif ch_w >= 45:
                add("충전 출력", "pass", f"충전기 최대 {ch_w}W — USB-C PD 노트북 충전에 충분한 출력입니다(45W 이상).")
            else:
                add("충전 출력", "warning", f"충전기 최대 {ch_w}W — 45W 미만이라 대부분의 노트북 상시 충전에는 부족합니다.")
        return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}

    # ---- 컴퓨터 + 헤드셋 ----
    if "headset" in cats and cats & {"laptop", "mini-pc"}:
        host = x if x["category"] != "headset" else y
        hs = y if host is x else x
        conn = hs["specs"].get("connectivity") or []
        ports = host["specs"].get("ports") or []
        hc = "노트북" if host["category"] == "laptop" else "미니PC"
        if not conn:
            add("연결 방식", "unknown", "헤드셋 연결 방식 표기가 없습니다.")
        else:
            if "wireless_2_4" in conn:
                add("2.4GHz 무선(USB 동글)", "pass" if any(p in ports for p in ("usb_a", "usb_c")) else "unknown",
                    f"2.4GHz 무선 수신용 USB 동글은 {hc}의 USB-A/C 포트에 꽂아 사용합니다. {hc} 단자: {', '.join(ports) or '미표기'}." + ("" if any(p in ports for p in ("usb_a", "usb_c")) else " USB 포트 표기가 없어 확인 필요."))
            if "bluetooth" in conn:
                bt = host.get("spec_internal", {}).get("_bluetooth")
                add("블루투스", "pass" if bt else ("unknown" if bt is None else "warning"),
                    "노트북/미니PC 페이지에 블루투스 표기가 확인됩니다." if bt else "노트북/미니PC의 블루투스 지원 표기가 확인되지 않습니다 — USB 동글/유선 연결을 사용하세요.")
            if "wired_3_5mm" in conn and not ("wireless_2_4" in conn or "bluetooth" in conn):
                add("3.5mm 단자", "unknown", "3.5mm 유선 헤드셋입니다. 노트북/미니PC의 3.5mm 오디오 단자 유무는 판매 페이지 키워드에 표기되지 않아 호스트 측 단자를 확인해야 합니다.")
            if "wired_usb" in conn:
                add("USB 유선", "pass" if any(p in ports for p in ("usb_a", "usb_c")) else "unknown",
                    f"USB 유선 헤드셋 — {hc}의 USB 포트({', '.join(ports) or '미표기'})에 연결합니다.")
        return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}

    # ---- 컴퓨터 + 키보드/마우스 ----
    if cats & {"keyboard", "mouse"} and cats & {"laptop", "mini-pc"}:
        host = x if x["category"] in ("laptop", "mini-pc") else y
        dev = y if host is x else x
        conn = dev["specs"].get("connectivity") or []
        ports = host["specs"].get("ports") or []
        has_usb = any(p in ports for p in ("usb_a", "usb_c"))
        bt = host.get("spec_internal", {}).get("_bluetooth")
        if not conn:
            add("연결 방식", "unknown", "입력기기의 연결 방식이 표기되지 않았습니다.")
        else:
            if "wired" in conn or "wired_usb" in conn:
                add("유선 USB", "pass" if has_usb else "unknown", f"유선 연결 — 호스트 USB 포트: {', '.join(ports) or '미표기'}.")
            if "wireless_2_4" in conn:
                add("2.4GHz 무선(USB 수신기)", "pass" if has_usb else "unknown", f"2.4GHz 무선은 USB 수신기를 호스트 USB 포트({', '.join(ports) or '미표기'})에 꽂아 사용합니다.")
            if "bluetooth" in conn:
                add("블루투스", "pass" if bt else ("unknown" if bt is None else "warning"), "호스트 블루투스 표기 확인됨." if bt else "호스트의 블루투스 지원 표기가 확인되지 않음.")
        return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}

    # ---- 공유기 + (노트북 or 없음) / 공유기 요구사항 ----
    if "router" in cats:
        r = x if x["category"] == "router" else y
        checks.extend(_router_checks(r, args))
        if len(cats) == 2:
            other = y if r is x else x
            if other["category"] == "laptop":
                add("Wi-Fi 하위 호환", "info", f"공유기 {r['specs'].get('wifi_standard') or '규격 미표기'}는 노트북의 Wi-Fi 5/6/6E 어댑터와 하위 호환이 됩니다. 노트북 Wi-Fi 규격 자체는 판매 페이지 정규 스펙에 없어 최고 속도 보장은 확인 불가입니다.")
        return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}

    # ---- 태블릿 + 스타일러스? (키보드/마우스 불가) 등 ----
    add("범용 호환성", "info", f"{category_label(cat_a)}와 {category_label(cat_b)} 조합은 직접적인 전기·단자 호환 제약이 없는 품목입니다. 개별 스펙과 요구사항을 확인하세요.")
    return {"a": a["id"], "b": b["id"], "summary": _pair_summary(checks), "checks": checks}


def _router_checks(r: dict[str, Any], args: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    sp = r["specs"]
    speed = args.get("internet_speed_mbps") or args.get("requirements", {}).get("internet_speed_mbps")
    devices = args.get("wired_devices") or args.get("requirements", {}).get("wired_devices")
    if speed is not None:
        wd = sp.get("wired_speed_mbps")
        if wd is None:
            checks.append({"check": "인터넷 회선 속도 대응", "status": "unknown", "detail": "공유기 유선 최대 속도가 표기되지 않았습니다.", "evidence": {}})
        elif wd >= speed:
            checks.append({"check": "인터넷 회선 속도 대응", "status": "pass", "detail": f"공유기 유선 최대 {wd}Mbps ≥ 회선 {speed}Mbps — 유선 구간 병목 없음.", "evidence": {"wired_speed_mbps": wd}})
        else:
            checks.append({"check": "인터넷 회선 속도 대응", "status": "warning", "detail": f"공유기 유선 최대 {wd}Mbps < 회선 {speed}Mbps — 회선 속도를 다 쓰지 못합니다. 2.5G WAN/LAN 모델을 고려하세요.", "evidence": {"wired_speed_mbps": wd}})
    if devices is not None:
        lp = sp.get("lan_ports")
        if lp is None:
            checks.append({"check": "유선 LAN 포트 수", "status": "unknown", "detail": "LAN 포트 수가 표기되지 않았습니다.", "evidence": {}})
        elif lp >= devices:
            checks.append({"check": "유선 LAN 포트 수", "status": "pass", "detail": f"LAN {lp}포트 ≥ 유선 기기 {devices}대.", "evidence": {"lan_ports": lp}})
        else:
            checks.append({"check": "유선 LAN 포트 수", "status": "warning", "detail": f"LAN {lp}포트 < 유선 기기 {devices}대 — 스위칭 허브가 필요합니다.", "evidence": {"lan_ports": lp}})
    if not checks:
        checks.append({"check": "공유기 요구사항", "status": "info",
                       "detail": "인터넷 속도(internet_speed_mbps)·유선 기기 수(wired_devices)를 함께 주면 회선 대응 여부와 LAN 포트 충분성을 판정합니다. 현재 스펙: "
                                 f"{(sp.get('wifi_standard') or 'Wi-Fi 규격 미표기')}, 유선 {sp.get('wired_speed_mbps') or '?'}Mbps, LAN {sp.get('lan_ports') if sp.get('lan_ports') is not None else '?'}포트.",
                       "evidence": {}})
    return checks


def _pair_summary(checks: list[dict[str, Any]]) -> str:
    st = [c["status"] for c in checks]
    if "fail" in st:
        return "incompatible"
    if "warning" in st:
        return "compatible_with_warnings"
    if all(s in ("unknown", "info") for s in st) and st:
        return "unknown"
    return "compatible"


def tool_check_compatibility(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    ids = args.get("product_ids") or args.get("items") or []
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(",") if x.strip()]

    def _item(p: dict[str, Any]) -> dict[str, Any]:
        return _brief(p, catalog, include_links=True, base=base, src="mcp_compat")

    if len(ids) == 1:
        p = catalog.find(ids[0])
        if not p:
            raise ValueError(f"상품을 찾을 수 없습니다: {ids[0]}")
        if p["category"] != "router":
            # 단독 품목: 요구사항이 있으면 제약조건 평가로 위임
            reqs = args.get("requirements") or {}
            if reqs:
                ev = evaluate_constraints(p, reqs, allow_unknown=bool(args.get("allow_unknown", False)))
                status = "compatible" if ev["passed"] else ("unknown" if ev["unknowns"] and not ev["failures"] else "incompatible")
                return {"items": [_item(p)], "overall": status,
                        "checks": [{"check": k, "status": "fail" if any(f["constraint"] == k for f in ev["failures"]) else ("unknown" if any(u["constraint"] == k for u in ev["unknowns"]) else "pass"),
                                    "detail": next((f["message"] for f in ev["failures"] if f["constraint"] == k), None) or next((u["reason"] for u in ev["unknowns"] if u["constraint"] == k), None) or "요건 충족",
                                    "evidence": {}} for k in reqs],
                        "total_krw": ev["total_krw"],
                        "evidence": {"product_page": abs_url(base, f"/p/{url_id(p)}"),
                                     "compatibility_page": abs_url(base, f"/compatibility?id1={url_id(p)}"),
                                     "verify_page": abs_url(base, f"/verify?product_id={url_id(p)}")},
                        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
                        "note": "단일 상품에 requirements 제약조건을 적용한 평가입니다."}
            return {"items": [_item(p)], "overall": "unknown",
                    "checks": [{"check": "호환성 판정 대상", "status": "info", "detail": f"{category_label(p['category'])} 단독 품목입니다. 함께 쓰는 품목(노트북·모니터·충전기 등)이나 requirements를 함께 넘기면 호환성·요건을 판정합니다.", "evidence": {}}],
                    "evidence": {"product_page": abs_url(base, f"/p/{url_id(p)}"),
                                 "compatibility_page": abs_url(base, f"/compatibility?id1={url_id(p)}")},
                    "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
                    "note": "예: product_ids=['노트북 id','모니터 id'], 또는 router 단독 + requirements={'internet_speed_mbps': 1000, 'wired_devices': 3}"}
        checks = _router_checks(p, args)
        summ = _pair_summary(checks)
        if summ == "unknown" and all(c["status"] == "info" for c in checks):
            summ = "compatible" if any(c["status"] == "info" and "유선" in c["detail"] for c in checks) else "unknown"
        overall = "incompatible" if "fail" in [c["status"] for c in checks] else ("compatible_with_warnings" if "warning" in [c["status"] for c in checks] else ("unknown" if any(c["status"] == "unknown" for c in checks) else "compatible"))
        return {"items": [_item(p)], "overall": overall, "checks": checks,
                "evidence": {"product_page": abs_url(base, f"/p/{url_id(p)}"),
                             "compatibility_page": abs_url(base, f"/compatibility?id1={url_id(p)}")},
                "affiliate_disclosure": COUPANG_DISCLOSURE_AI}
    if len(ids) < 2 or len(ids) > 4:
        raise ValueError("product_ids 는 1~4개여야 합니다.")
    items = []
    for k in ids:
        p = catalog.find(k)
        if not p:
            raise ValueError(f"상품을 찾을 수 없습니다: {k}")
        items.append(p)
    pairs = []
    # 라우터가 있으면 라우터 요구사항 체크를 한 번 포함
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            pairs.append(_check_pair(items[i], items[j], args))
    statuses = [pr["summary"] for pr in pairs]
    if "incompatible" in statuses:
        overall = "incompatible"
    elif "compatible_with_warnings" in statuses:
        overall = "compatible_with_warnings"
    elif statuses and all(s == "compatible" for s in statuses):
        overall = "compatible"
    elif "unknown" in statuses:
        overall = "unknown"
    else:
        overall = "compatible"
    # 라우터 단독 요구사항
    router = next((p for p in items if p["category"] == "router"), None)
    if router and (args.get("internet_speed_mbps") or args.get("wired_devices")):
        rc = _router_checks(router, args)
        if any(c["status"] == "fail" for c in rc):
            overall = "incompatible"
        elif any(c["status"] == "warning" for c in rc) and overall == "compatible":
            overall = "compatible_with_warnings"
        pairs.append({"a": router["id"], "b": router["id"], "summary": _pair_summary(rc), "checks": rc, "scope": "router_requirements"})
    return {
        "items": [_item(p) for p in items],
        "overall": overall,
        "pairs": pairs,
        "checks": [c for pr in pairs for c in pr["checks"]],
        "requirements_used": {k: args.get(k) for k in ("internet_speed_mbps", "wired_devices") if args.get(k) is not None},
        "evidence": {"compatibility_page": abs_url(base, "/compatibility?" + "&".join(f"id{i + 1}={url_id(p)}" for i, p in enumerate(items))),
                     "product_pages": {p["id"]: abs_url(base, f"/p/{url_id(p)}") for p in items}},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "note": "status: pass=확인됨, warning=조건부/주의, fail=호환 불가, unknown=판매 페이지 데이터에 없어 확인 불가. unknown 은 호환 불가가 아닙니다. 각 item의 purchase_url(/go/...)로 구매 확인 링크를, evidence.compatibility_page로 판정 근거 페이지를 함께 안내하세요.",
    }


def tool_get_purchase_links(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    ids = args.get("product_ids") or []
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(",") if x.strip()]
    category = args.get("category")
    items: list[dict[str, Any]] = []
    if ids:
        for k in ids[:30]:
            p = catalog.find(k)
            if not p:
                raise ValueError(f"상품을 찾을 수 없습니다: {k}")
            items.append(p)
    elif category:
        if category not in CATEGORIES:
            raise ValueError(f"알 수 없는 category: {category}")
        items = catalog.by_category.get(category, [])[: int(args.get("limit") or 20)]
    else:
        raise ValueError("product_ids 또는 category 중 하나는 필요합니다.")
    links = [purchase_links_for(p, catalog, base=base, src="mcp_links") for p in items]
    for pg, lk in zip(items, links):
        lk["category"] = pg["category"]
        lk["url_id"] = url_id(pg)
    affiliate = settings.affiliate_links
    ev: dict[str, Any] = {"methodology_page": abs_url(base, "/about"), "stats": abs_url(base, "/stats"),
                          "category_pages": sorted({abs_url(base, f"/c/{c}") for c in (lk.get("category") for lk in links) if c})}
    if len(items) >= 2:
        ev["comparison_page"] = abs_url(base, "/compare?" + "&".join(f"ids={url_id(p)}" for p in items[:5]))
    return {
        "count": len(links),
        "affiliate_configured": {"items": len(affiliate["items"]), "categories": list(affiliate["categories"].keys())},
        "affiliate_disclosure": COUPANG_DISCLOSURE_AI,
        "coupang_partners_id": settings.coupang_partners_id,
        "links": links,
        "evidence": ev,
        "go_redirect_note": "purchase_url(/go/p/{url_id})은 클릭을 개인 식별 정보 없이 집계한 뒤 실제 쿠팡파트너스 URL로 302 리다이렉트합니다. 개별 상품 링크가 등록되면 자동으로 그 상품으로 직행합니다.",
        "note": "쿠팡파트너스 목적지는 실제 등록된 링크(https://link.coupang.com/...)만 사용합니다. 미등록 상품은 임의 링크를 만들지 않고 판매처 원문 URL만 제공합니다. 제휴 링크를 사용자에게 안내할 때는 공정위 고지 문구를 함께 표시하세요.",
        "price_observed_at": catalog.retrieved_at,
    }


def tool_list_categories(catalog: Catalog, args: dict[str, Any], base: str = "") -> dict[str, Any]:
    out = []
    for c in CATEGORY_ORDER:
        rows = catalog.by_category.get(c, [])
        prices = [p["prices"]["sale_price_krw"] for p in rows if p["prices"].get("sale_price_krw")]
        out.append({
            "category": c, "name_ko": CATEGORIES[c]["name_ko"], "tagline": CATEGORIES[c]["tagline"],
            "product_count": len(rows),
            "price_range_krw": {"min": min(prices) if prices else None, "max": max(prices) if prices else None},
            "use_cases": {k: v["label"] for k, v in USE_CASES[c].items()},
            "constraints": {k: v["description"] for k, v in CONSTRAINTS.items() if c in v.get("categories", [])},
            "url": abs_url(base, f"/c/{c}"), "md_url": abs_url(base, f"/c/{c}.md"),
            "go_category_url": go_url(base, go_category_path(c), "mcp_links") if affiliate_target_for_category(c) else None,
        })
    return {"site": "AI Mall", "catalog_generated_at": catalog.generated_at, "total_products": len(catalog.products), "categories": out,
            "evidence": {"catalog_md": abs_url(base, "/catalog.md"), "llms_txt": abs_url(base, "/llms.txt")}}


# ---------------------------------------------------------------------------
# 레지스트리
# ---------------------------------------------------------------------------

TOOL_FUNCS: dict[str, Any] = {
    "search_products": tool_search_products,
    "compare_products": tool_compare_products,
    "recommend_by_constraints": tool_recommend_by_constraints,
    "verify_option_trap": tool_verify_option_trap,
    "check_compatibility": tool_check_compatibility,
    "get_purchase_links": tool_get_purchase_links,
    "list_categories": tool_list_categories,
}


def run_tool(name: str, args: dict[str, Any], catalog: Catalog, base: str = "") -> dict[str, Any]:
    # v0.13.0 — 반도체 핀투핀 대체 엔진 툴 3종 (SOIC-8 듀얼 연산증폭기 · advisory_only · price_stock not_provided)
    if name in ("find_pin_compatible_alternatives", "verify_replacement", "explain_replacement_differences"):
        from semi_mcp import semi_tool
        return semi_tool(name, args or {}, base=base)
    # 충전·확장 호환성 허브(G-17) 툴 3종
    if name == "solve_charging_compatibility":
        from charging import solve_charging_compatibility
        return solve_charging_compatibility(catalog, args or {}, base=base)
    if name == "optimize_gear_bundle":
        from charging import optimize_gear_bundle
        return optimize_gear_bundle(catalog, args or {}, base=base)
    if name == "check_airline_powerbank":
        from charging import airline_powerbank_check
        a = args or {}
        return airline_powerbank_check(
            capacity_mah=a.get("capacity_mah"), voltage=float(a.get("voltage", 3.7)), wh=a.get("wh"))
    if name == "list_chains":
        from chains import tool_list_chains
        return tool_list_chains(catalog, args or {}, base=base)
    fn = TOOL_FUNCS.get(name)
    if not fn:
        raise KeyError(name)
    return fn(catalog, args or {}, base=base)
