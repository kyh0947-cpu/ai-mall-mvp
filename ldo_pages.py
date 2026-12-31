"""v0.16.0 — SOT-223-3 LDO pin-to-pin replacement pages on AI Mall (/en/semi/ldo...).

Routes (English-only, hreflang en + x-default, each with a .md mirror):

  /en/semi/ldo                   — hub: 24 SOT-223 LDO MPNs (fixed / adjustable), 36 pairs
  /en/semi/{mpn}                 — LDO part page (dispatched from the shared /en/semi/{mpn} route)
  /en/semi/compare/{a}-vs-{b}    — side-by-side comparison of a pair (both directions)

Data comes from `semi_ldo` (24 MPNs · 36 pairs = 72 directed verdicts · 9 manufacturer datasheets,
verified 2026-12-31). Prices and stock are NOT stored (`price_stock: "not_provided"`), every verdict
is advisory only, and a datasheet verification older than 90 days is flagged stale. HTML pages carry
AdSense (ca-pub-4753942266685279), the "We do not sell ICs" notice, the Trust Strip and the
Bench-test AliExpress Associate box; .md mirrors carry no ads and keep the associate links.
"""

from __future__ import annotations

import html
import json
from typing import Any

import semi_ldo as sl
from engine import aliexpress_link_for
from semi_pages import (
    BENCH_KEYS,
    WE_DO_NOT_SELL_ICS_HTML,
    WE_DO_NOT_SELL_ICS_MD,
    _DIR_LABEL,
    _article_ld,
    _crumb_ld,
    _e,
    _faq_ld,
    _fmt_bool,
    _fmt_num,
    _fmt_unit,
    _md,
    _trust_strip,
)
from semi_pin2pin.schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES, stale_info

HUB_PATH = sl.HUB_PATH
AD_SRC_M = "en_semi_ldo"

_NULL_LABELS: dict[str, str] = {
    "vin_min_v": "Minimum input voltage",
    "iq_ua": "Quiescent current",
    "iq_ua_max": "Quiescent current (max)",
    "min_load_ma": "Minimum load current",
    "accuracy_pct_over_temp": "Accuracy over temperature",
    "max_mv": "Dropout maximum",
    "typ_mv": "Dropout typical",
    "ceramic_stable": "Ceramic (low-ESR) stability",
    "min_cout_uf": "Minimum output capacitance",
    "esr_min_ohm": "ESR minimum",
    "esr_max_ohm": "ESR maximum",
    "rth_ja_c_per_w": "Thermal resistance RθJA",
    "rth_jc_c_per_w": "Thermal resistance RθJC",
    "aec_q100": "AEC-Q100 qualification",
    "source_url": "Lifecycle source URL",
    "verified_at": "Lifecycle verified date",
}


def _null_label(path: str) -> str:
    tail = path.split(".")[-1]
    base = _NULL_LABELS.get(tail, tail)
    if "dropout_conditions[" in path and tail == "max_mv":
        idx = path.split("[", 1)[1].split("]", 1)[0]
        if idx.isdigit():
            return f"Dropout row {int(idx) + 1} · max"
        return "Dropout · max (all lower-current rows)"
    if path.startswith("stability."):
        return f"Stability · {base}"
    if path.startswith("thermal."):
        return f"Thermal · {base}"
    if path.startswith("lifecycle."):
        return f"Lifecycle · {base}"
    return base


def _null_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for f, reason in (p.get("null_reason") or {}).items():
        out.append({"field": f, "label": _null_label(f), "reason": str(reason).strip()})
    return out


def _out_label(p: dict[str, Any]) -> str:
    if p.get("output_type") == "adjustable":
        return f"Adjustable (Vref {_fmt_num(p.get('vref_v'))} V)"
    return f"Fixed {_fmt_num(p.get('vout_v'))} V"


def _pinout_order(p: dict[str, Any]) -> str:
    pin = p.get("pinout") or {}
    if pin.get("1") == "IN":
        return "Reversed (1 IN, 2 GND, 3 OUT, tab GND)"
    return f"Standard (1 {pin.get('1', 'GND/ADJ')}, 2 OUT, 3 IN, tab OUT)"


def _fmt_pinout(p: dict[str, Any]) -> str:
    pin = p.get("pinout") or {}
    keys = ["1", "2", "3", "tab"]
    return " · ".join(f"{k} {pin.get(k, '')}" for k in keys if k in pin)


def _fmt_iq(ua: Any) -> str:
    if ua is None:
        return "not listed"
    if float(ua) >= 1000:
        return f"{_fmt_num(float(ua) / 1000.0)} mA"
    return f"{_fmt_num(ua)} µA"


def _dropout_summary(p: dict[str, Any], limit: int = 5) -> str:
    rows = p.get("dropout_conditions") or []
    parts = []
    for r in rows[:limit]:
        typ = _fmt_num(r.get("typ_mv")) if r.get("typ_mv") is not None else "—"
        mx = _fmt_num(r.get("max_mv")) if r.get("max_mv") is not None else "not listed"
        parts.append(f"{_fmt_num(r.get('current_a'))} A: typ {typ} mV / max {mx} mV")
    return "; ".join(parts) if parts else "not listed"


def _rated_dropout(p: dict[str, Any]) -> str:
    rows = p.get("dropout_conditions") or []
    if not rows:
        return "not listed"
    r = max(rows, key=lambda x: float(x.get("current_a") or 0))
    typ = _fmt_num(r.get("typ_mv")) if r.get("typ_mv") is not None else "—"
    mx = _fmt_num(r.get("max_mv")) if r.get("max_mv") is not None else "n/a"
    return f"{typ} mV typ @ {_fmt_num(r.get('current_a'))} A (max {mx})"


def _fmt_temp(th: dict[str, Any]) -> str:
    lo, hi = th.get("op_temp_min_c"), th.get("op_temp_max_c")
    if lo is None or hi is None:
        return "not listed"
    return f"{_fmt_num(lo)} to {_fmt_num(hi)} °C ({th.get('op_temp_type')})"


def _fmt_stability(st: dict[str, Any]) -> str:
    cer = st.get("ceramic_stable")
    c = "yes" if cer is True else ("no" if cer is False else "not stated")
    cout = st.get("min_cout_uf")
    esr_lo, esr_hi = st.get("esr_min_ohm"), st.get("esr_max_ohm")
    esr = ""
    if esr_lo is not None or esr_hi is not None:
        esr = f" · ESR {('[' + str(esr_lo)) if esr_lo is not None else '0'}–{esr_hi if esr_hi is not None else 'n/a'} Ω"
    c_txt = f"{_fmt_num(cout)} µF" if cout is not None else "not listed"
    return f"ceramic-stable: {c} · min Cout {c_txt}{esr}"


def _part_spec_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    prov = p.get("provenance") or {}
    th = p.get("thermal") or {}
    lc = p.get("lifecycle") or {}
    q = p.get("qualification") or {}
    out_line = (f"{_fmt_num(p.get('vout_v'))} V" if p.get("output_type") == "fixed"
                else f"Vref {_fmt_num(p.get('vref_v'))} V · adjustable {_fmt_num((p.get('vout_adj_range_v') or {}).get('min_v'))}–{_fmt_num((p.get('vout_adj_range_v') or {}).get('max_v'))} V"
                if (p.get("vout_adj_range_v") or {}).get("max_v") is not None
                else f"Vref {_fmt_num(p.get('vref_v'))} V · adjustable (range not stated)")
    rows = [
        {"label": "Manufacturer", "value": p.get("manufacturer") or ""},
        {"label": "Description", "value": p.get("description") or ""},
        {"label": "Output type", "value": "Adjustable" if p.get("output_type") == "adjustable" else "Fixed"},
        {"label": "Output voltage / reference", "value": out_line},
        {"label": "Rated output current", "value": _fmt_unit(p.get("iout_max_a"), "A")},
        {"label": "Input voltage (recommended min – max)", "value": f"{_fmt_unit(p.get('vin_min_v'), 'V')} – {_fmt_unit(p.get('vin_max_v'), 'V')}"},
        {"label": "Input voltage absolute maximum", "value": _fmt_unit(p.get("vin_abs_max_v"), "V")},
        {"label": "Dropout voltage (typ / max at test current)", "value": _dropout_summary(p)},
        {"label": "Quiescent current (typ; max)", "value": f"{_fmt_iq(p.get('iq_ua'))} ({_fmt_iq(p.get('iq_ua_max'))})" + (f" — {p.get('iq_condition')}" if p.get("iq_condition") else "")},
        {"label": "Output accuracy at 25 °C (over temperature)", "value": f"±{_fmt_num(p.get('accuracy_pct_25c'))}% ({('±' + _fmt_num(p.get('accuracy_pct_over_temp')) + '%') if p.get('accuracy_pct_over_temp') is not None else 'not listed'})"},
        {"label": "Minimum load current (adjustable, max)", "value": (_fmt_unit(p.get("min_load_ma"), "mA") if p.get("min_load_ma") is not None else "not listed")},
        {"label": "Package", "value": f"{p.get('package', {}).get('name')} · JEDEC {p.get('package', {}).get('jedec_code')} · 3 leads + thermal tab"},
        {"label": "Pinout", "value": _fmt_pinout(p) + " — " + _pinout_order(p)},
        {"label": "Stability / output capacitor", "value": _fmt_stability(p.get("stability") or {}) + (f" — {(p.get('stability') or {}).get('note')}" if (p.get('stability') or {}).get('note') else "")},
        {"label": "Thermal resistance RθJA (SOT-223)", "value": _fmt_unit(th.get("rth_ja_c_per_w"), "°C/W")},
        {"label": "Thermal resistance RθJC (SOT-223)", "value": _fmt_unit(th.get("rth_jc_c_per_w"), "°C/W")},
        {"label": "Operating temperature range", "value": _fmt_temp(th)},
        {"label": "AEC-Q100", "value": _fmt_bool(q.get("aec_q100"))},
        {"label": "Lifecycle status", "value": str(lc.get("status") or "UNKNOWN") + (f" — {lc.get('note')}" if lc.get("note") and lc.get("status") != "UNKNOWN" else "")},
        {"label": "Price / stock", "value": f"{p.get('price_stock')} — not stored or provided"},
        {"label": "Datasheet", "value": f"{prov.get('document_id')} · {prov.get('revision')}"},
        {"label": "Verified at", "value": prov.get("verified_at")},
    ]
    if p.get("notes"):
        rows.append({"label": "Datasheet notes", "value": p.get("notes")})
    return rows


def _provenance_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    prov = p.get("provenance") or {}
    lc = p.get("lifecycle") or {}
    return [
        {"label": "Datasheet URL", "value": prov.get("datasheet_url") or ""},
        {"label": "Document ID", "value": prov.get("document_id") or ""},
        {"label": "Revision", "value": prov.get("revision") or ""},
        {"label": "Verified at", "value": prov.get("verified_at") or ""},
        {"label": "sha256", "value": prov.get("sha256") or "not recorded", "note": ""},
        {"label": "Verification method", "value": prov.get("verification_method") or ""},
        {"label": "Evidence locator", "value": prov.get("evidence_locator") or ""},
        {"label": "Lifecycle", "value": f"{lc.get('status') or 'UNKNOWN'}" + (f" · {lc.get('source_url')}" if lc.get("source_url") else "")},
    ]


def _compare_spec_rows(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, str]]:
    def row(label: str, va: str, vb: str) -> dict[str, str]:
        return {"label": label, "a": va, "b": vb}

    return [
        row("Manufacturer", a.get("manufacturer") or "", b.get("manufacturer") or ""),
        row("Output type", "Adjustable" if a.get("output_type") == "adjustable" else "Fixed",
            "Adjustable" if b.get("output_type") == "adjustable" else "Fixed"),
        row("Output voltage / Vref", _out_label(a), _out_label(b)),
        row("Rated output current", _fmt_unit(a.get("iout_max_a"), "A"), _fmt_unit(b.get("iout_max_a"), "A")),
        row("Input voltage (recommended min – max)", f"{_fmt_unit(a.get('vin_min_v'), 'V')} – {_fmt_unit(a.get('vin_max_v'), 'V')}",
            f"{_fmt_unit(b.get('vin_min_v'), 'V')} – {_fmt_unit(b.get('vin_max_v'), 'V')}"),
        row("Input voltage absolute maximum", _fmt_unit(a.get("vin_abs_max_v"), "V"), _fmt_unit(b.get("vin_abs_max_v"), "V")),
        row("Dropout voltage", _dropout_summary(a), _dropout_summary(b)),
        row("Quiescent current (typ)", _fmt_iq(a.get("iq_ua")), _fmt_iq(b.get("iq_ua"))),
        row("Accuracy at 25 °C (over temperature)",
            f"±{_fmt_num(a.get('accuracy_pct_25c'))}% ({('±' + _fmt_num(a.get('accuracy_pct_over_temp')) + '%') if a.get('accuracy_pct_over_temp') is not None else 'not listed'})",
            f"±{_fmt_num(b.get('accuracy_pct_25c'))}% ({('±' + _fmt_num(b.get('accuracy_pct_over_temp')) + '%') if b.get('accuracy_pct_over_temp') is not None else 'not listed'})"),
        row("Minimum load current (adjustable, max)",
            _fmt_unit(a.get("min_load_ma"), "mA") if a.get("min_load_ma") is not None else "not listed",
            _fmt_unit(b.get("min_load_ma"), "mA") if b.get("min_load_ma") is not None else "not listed"),
        row("Package", f"{a.get('package', {}).get('name')} · {a.get('package', {}).get('jedec_code')}",
            f"{b.get('package', {}).get('name')} · {b.get('package', {}).get('jedec_code')}"),
        row("Pinout", _fmt_pinout(a), _fmt_pinout(b)),
        row("Pinout order", _pinout_order(a), _pinout_order(b)),
        row("Stability / output capacitor", _fmt_stability(a.get("stability") or {}), _fmt_stability(b.get("stability") or {})),
        row("Thermal resistance RθJA / RθJC",
            f"{_fmt_unit((a.get('thermal') or {}).get('rth_ja_c_per_w'), '°C/W')} / {_fmt_unit((a.get('thermal') or {}).get('rth_jc_c_per_w'), '°C/W')}",
            f"{_fmt_unit((b.get('thermal') or {}).get('rth_ja_c_per_w'), '°C/W')} / {_fmt_unit((b.get('thermal') or {}).get('rth_jc_c_per_w'), '°C/W')}"),
        row("Operating temperature range", _fmt_temp(a.get("thermal") or {}), _fmt_temp(b.get("thermal") or {})),
        row("AEC-Q100", _fmt_bool((a.get("qualification") or {}).get("aec_q100")), _fmt_bool((b.get("qualification") or {}).get("aec_q100"))),
        row("Lifecycle status", str((a.get("lifecycle") or {}).get("status") or "UNKNOWN"), str((b.get("lifecycle") or {}).get("status") or "UNKNOWN")),
        row("Datasheet document", str((a.get("provenance") or {}).get("document_id") or ""), str((b.get("provenance") or {}).get("document_id") or "")),
        row("Datasheet revision", str((a.get("provenance") or {}).get("revision") or ""), str((b.get("provenance") or {}).get("revision") or "")),
        row("Verified at", str((a.get("provenance") or {}).get("verified_at") or ""), str((b.get("provenance") or {}).get("verified_at") or "")),
        row("Price / stock", str(a.get("price_stock")), str(b.get("price_stock"))),
    ]


def _metric_display(metric: str) -> str:
    m = str(metric)
    suffix = ""
    if "@" in m:
        m, cur = m.split("@", 1)
        cur = cur.strip()
        if cur.endswith("A") and cur[:-1].replace(".", "", 1).isdigit():
            cur = cur[:-1] + " A"
        suffix = f" @ {cur}"
    label = sl.METRIC_LABELS.get(m, m.replace("_", " "))
    return label + suffix


def _fmt_any(value: Any) -> str:
    if value is None:
        return "not listed"
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    if isinstance(value, float):
        return _fmt_num(value)
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _verdict_view(vd: dict[str, Any], *, by_mpn: dict[str, Any], include_evidence: bool = True) -> dict[str, Any]:
    gi = sl.GRADE_INFO.get(vd["verdict"], {"short": vd["verdict"], "badge": "gray", "rule": ""})
    other_mpn = vd["b"]
    other = by_mpn.get(other_mpn) or {}
    risks = [{"code": c, "label": sl.RISK_LABELS.get(c, c)} for c in (vd.get("risk_codes") or [])]
    diffs = []
    for d in vd.get("differences") or []:
        metric = d.get("metric", "")
        diffs.append({
            "metric": metric,
            "label": d.get("label") or sl.METRIC_LABELS.get(metric, _metric_display(metric)),
            "a": _fmt_any(d.get("a")), "b": _fmt_any(d.get("b")),
            "unit": d.get("unit") or "",
            "direction": d.get("direction") or "",
            "direction_label": _DIR_LABEL.get(d.get("direction") or "", d.get("direction") or ""),
            "note": d.get("note") or "",
            "delta_pct": d.get("delta_pct"),
        })
    evidence = []
    sources: dict[str, dict[str, str]] = {}
    for ev in vd.get("evidence") or []:
        metric = ev.get("metric", "")
        a_src, b_src = ev.get("a_source") or "", ev.get("b_source") or ""
        if a_src:
            sources.setdefault(a_src, {"url": a_src, "revision": ev.get("a_revision") or "", "side": "A"})
        if b_src and b_src != a_src:
            sources.setdefault(b_src, {"url": b_src, "revision": ev.get("b_revision") or "", "side": "B"})
        evidence.append({
            "metric": metric,
            "label": ev.get("label") or sl.METRIC_LABELS.get(metric, _metric_display(metric)),
            "unit": ev.get("unit") or "",
            "a_value": _fmt_any(ev.get("a_value")), "b_value": _fmt_any(ev.get("b_value")),
            "direction": ev.get("direction") or "",
            "direction_label": _DIR_LABEL.get(ev.get("direction") or "", ev.get("direction") or ""),
            "a_source": a_src, "b_source": b_src,
            "a_revision": ev.get("a_revision") or "", "b_revision": ev.get("b_revision") or "",
            "note": ev.get("note") or "",
        })
    pair_pr = sl.find_pair(vd.get("a"), vd.get("b"))
    compare_path = sl.pair_path(pair_pr) if pair_pr else None
    warnings = [{"code": w.get("code", ""), "metric": _metric_display(w.get("metric", "")), "message": w.get("message", ""),
                 "target": _fmt_any(w.get("target_value")), "candidate": _fmt_any(w.get("candidate_value"))}
                for w in (vd.get("diff_warnings") or [])]
    return {
        "a": vd.get("a"), "b": vd.get("b"),
        "a_path": sl.part_path(vd.get("a")) if vd.get("a") else None,
        "candidate": other_mpn,
        "candidate_manufacturer": other.get("manufacturer") or "",
        "candidate_output": _out_label(other) if other else "",
        "candidate_path": sl.part_path(other_mpn),
        "grade": vd["verdict"], "grade_short": gi["short"], "badge": gi["badge"], "grade_rule": gi["rule"],
        "blocking": bool(vd.get("blocking")),
        "risks": risks, "differences": diffs, "evidence": evidence if include_evidence else [],
        "diff_warnings": warnings, "matched_dropout_current_a": vd.get("matched_dropout_current_a"),
        "sources": list(sources.values()),
        "stale": vd.get("stale") or {},
        "stale_any": bool((vd.get("stale") or {}).get("any_stale")),
        "stale_warning": (vd.get("stale") or {}).get("warning"),
        "evaluated_at": vd.get("evaluated_at"),
        "candidate_basis": vd.get("candidate_basis"),
        "pair_id": vd.get("pair_id"), "pair_slug": vd.get("pair_slug"),
        "compare_path": compare_path,
    }


def _stale_view(p: dict[str, Any]) -> dict[str, Any]:
    info = stale_info(p)
    return {"verified_at": info["verified_at"], "age_days": info["age_days"],
            "stale": info["stale"], "threshold_days": info["threshold_days"]}


def _m_bench_links(base: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            out.append({"key": key, "label": label,
                        "url": f"{base.rstrip('/')}/go/ali/{key}?src={AD_SRC_M}"})
    return out


# ===========================================================================
# 1) Hub — /en/semi/ldo
# ===========================================================================

def _hub_faq() -> list[dict[str, str]]:
    return [
        {"q": "What is this SOT-223 LDO pin-to-pin replacement dataset?",
         "a": ("24 SOT-223 (TO-261-4, 3 leads + thermal tab) positive linear voltage regulators — fixed and adjustable, "
               "1117-class and compatible CMOS LDOs — from Texas Instruments, onsemi, STMicroelectronics, Diodes Incorporated "
               "and Microchip Technology, evaluated as 36 candidate pairs (72 directed verdicts). Every fact is read from the "
               "public manufacturer datasheet (document ID, revision, SHA-256, verification date); 9 datasheets were verified on 2026-12-31.")},
        {"q": "What do the four verdict grades mean?",
         "a": ("EXACT_DROP_IN_CANDIDATE: same SOT-223 pinout, same output type and fixed voltage (or Vref within 2%), rated current "
               "within 10% (a higher rated current alone stays EXACT with an IOUT_MARGIN note — usable current is set by SOT-223 thermal "
               "derating at VIN−VOUT), input rating covers the original, dropout/Iq/accuracy within tolerance, same stability class, same "
               "AEC-Q100 status and no check item. UPGRADE_CANDIDATE: no check item and at least one improvement beyond a current margin "
               "(lower dropout, lower Iq, wider input or temperature range, tighter accuracy, ceramic-stable, AEC-Q100 added). "
               "PARAMETRIC_NEAR_CHECK_REQUIRED: pin-, type- and voltage-compatible but a check item remains (dropout test-current mismatch, "
               "dropout >+25%, Iq >+25%, accuracy wider, lower input rating, narrower temperature range, ceramic/ESR stability lost, "
               "candidate NRND or a value unknown). INCOMPATIBLE_BLOCKED: package, pinout or tab differs, fixed vs adjustable, fixed "
               "voltage differs by >1%, rated current >10% lower or AEC-Q100 lost.")},
        {"q": "Why do some SOT-223 LDOs have a reversed pinout?",
         "a": ("The classic 1117 order is pin 1 ADJ/GND, pin 2 OUT, pin 3 IN, tab OUT. Some SOT-223 LDOs use the opposite order — "
               "pin 1 IN, pin 2 GND, pin 3 OUT, tab GND (for example the AP2114HA package and the Microchip MIC39100). Those parts are "
               "in the dataset with their real pinout and any comparison against a standard-order part is INCOMPATIBLE_BLOCKED with "
               "PINOUT_MISMATCH: the board needs a layout change.")},
        {"q": "Does fixed vs adjustable matter, or 3.3 V vs 5.0 V?",
         "a": ("Yes. A fixed-output part and an adjustable part with the same pinout are OUTPUT_TYPE_MISMATCH (the feedback network "
               "differs). Two fixed parts with different nominal voltages (3.3 V vs 5.0 V, 3.3 V vs 1.2 V) are VOUT_MISMATCH. Both "
               "are blocking. Two adjustable parts are compared on their reference voltage Vref (for example 1.25 V) — a Vref difference "
               "over 2% is a check item because the feedback divider has to be recalculated.")},
        {"q": "What is the MLCC / ESR stability trap?",
         "a": ("Classic 1117 LDOs generally ask for a tantalum output capacitor or an ESR band (for example 0.2–10 Ω for the MC33269, "
               "<2 Ω for the MIC39100), while CMOS LDOs such as the TLV1117LV and AP2114 are stable with 0-Ω ESR ceramic capacitors. "
               "When the original is ceramic-stable and the candidate is not, the verdict carries CERAMIC_STABILITY (check required): "
               "a low-ESR MLCC on the candidate can oscillate. The reverse case is an improvement (CERAMIC_OK).")},
        {"q": "Does AI Mall sell ICs, or show distributor prices and stock?",
         "a": ("No. We do not sell ICs: AI Mall is not a semiconductor distributor and keeps no chip price, stock or lead time — every "
               "record carries price_stock = not_provided. The Bench-test kit links point to general-purpose test accessories on "
               "AliExpress (Associate links) — never to the ICs themselves.")},
        {"q": "What does “not listed” (null) mean?",
         "a": ("It means the manufacturer datasheet does not state that value (for example adjustable 1117 versions often omit "
               "quiescent current, or a dropout maximum is given only at one current). The field stays null and the recorded null_reason "
               "is shown next to it — never estimated and never 0. A verdict that relies on an unknown value cannot be EXACT or UPGRADE; "
               "it falls to PARAMETRIC_NEAR_CHECK_REQUIRED with the PARAM_UNKNOWN risk code.")},
    ]


def render_ldo_index_en(catalog: Any, base: str) -> str:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    parts = sorted(sl.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sl.grade_counts_directed()
    total_directed = sum(counts.values())
    faq = _hub_faq()
    verified_at = sl._verified_at() or ""
    modified = (verified_at or data_updated_en(catalog)[:10])[:10]

    out_rows = []
    for p in parts:
        mpn = p["mpn"]
        vds = sl.outgoing_verdicts(mpn)
        by_grade = {g: sum(1 for v in vds if v["verdict"] == g) for g in VERDICT_GRADES}
        out_rows.append({
            "mpn": mpn, "path": sl.part_path(mpn), "manufacturer": p["manufacturer"],
            "output_type": "Adjustable" if p.get("output_type") == "adjustable" else "Fixed",
            "output": (_fmt_num(p.get("vout_v")) + " V") if p.get("output_type") == "fixed" else f"Vref {_fmt_num(p.get('vref_v'))} V",
            "iout": _fmt_unit(p.get("iout_max_a"), "A"),
            "vin": f"{_fmt_num(p.get('vin_min_v'))}–{_fmt_num(p.get('vin_max_v'))} V" if p.get("vin_min_v") is not None else f"– {_fmt_num(p.get('vin_max_v'))} V",
            "dropout": _rated_dropout(p),
            "iq": _fmt_iq(p.get("iq_ua")),
            "acc": f"±{_fmt_num(p.get('accuracy_pct_25c'))}%",
            "pinout": "standard" if (p.get("pinout") or {}).get("1") != "IN" else "reversed",
            "lifecycle": (p.get("lifecycle") or {}).get("status") or "UNKNOWN",
            "aec": _fmt_bool((p.get("qualification") or {}).get("aec_q100")),
            "n_candidates": sum(v for g, v in by_grade.items() if g != "INCOMPATIBLE_BLOCKED"),
            "n_blocked": by_grade["INCOMPATIBLE_BLOCKED"],
            "n_total": len(vds),
            "grade_counts": by_grade,
        })

    grade_rows = [{"grade": g, "short": sl.GRADE_INFO[g]["short"], "badge": sl.GRADE_INFO[g]["badge"],
                   "rule": sl.GRADE_INFO[g]["rule"], "count": counts.get(g, 0),
                   "pct": round(100.0 * counts.get(g, 0) / total_directed, 1) if total_directed else 0.0}
                  for g in VERDICT_GRADES]

    compare_rows = []
    for pr in sl.curated_compare_pairs():
        compare_rows.append({
            "pair_id": pr["pair_id"], "a": pr["a"], "b": pr["b"], "path": sl.pair_path(pr),
            "a_grade": pr["a_to_b"]["verdict"], "a_badge": sl.GRADE_INFO[pr["a_to_b"]["verdict"]]["badge"],
            "b_grade": pr["b_to_a"]["verdict"], "b_badge": sl.GRADE_INFO[pr["b_to_a"]["verdict"]]["badge"],
            "basis": pr.get("candidate_basis") or "",
        })
    all_compare_rows = []
    for pr in sl.pairs():
        all_compare_rows.append({
            "pair_id": pr["pair_id"], "a": pr["a"], "b": pr["b"], "path": sl.pair_path(pr),
            "a_grade": pr["a_to_b"]["verdict"], "a_badge": sl.GRADE_INFO[pr["a_to_b"]["verdict"]]["badge"],
            "a_short": sl.GRADE_INFO[pr["a_to_b"]["verdict"]]["short"],
            "b_grade": pr["b_to_a"]["verdict"], "b_badge": sl.GRADE_INFO[pr["b_to_a"]["verdict"]]["badge"],
            "b_short": sl.GRADE_INFO[pr["b_to_a"]["verdict"]]["short"],
            "curated": pr["pair_id"] in sl.CURATED_COMPARE_IDS,
        })

    pair_map = {}
    for pr in sl.pairs():
        pair_map[f"{pr['a']}|{pr['b']}"] = sl.pair_path(pr)
        pair_map[f"{pr['b']}|{pr['a']}"] = sl.pair_path(pr)

    manufacturers = sl.manufacturers()
    key_points = [
        f"<b>{len(parts)} SOT-223 LDOs</b> from {len(manufacturers)} manufacturers, scored as <b>{len(sl.pairs())} candidate pairs</b> "
        f"({total_directed} directed verdicts) from <b>{len(sl.sources())} manufacturer datasheets</b> verified {verified_at}.",
        f"Grades (directed verdicts): EXACT_DROP_IN_CANDIDATE <b>{counts.get('EXACT_DROP_IN_CANDIDATE', 0)}</b> · UPGRADE_CANDIDATE "
        f"<b>{counts.get('UPGRADE_CANDIDATE', 0)}</b> · PARAMETRIC_NEAR_CHECK_REQUIRED <b>{counts.get('PARAMETRIC_NEAR_CHECK_REQUIRED', 0)}</b> · "
        f"INCOMPATIBLE_BLOCKED <b>{counts.get('INCOMPATIBLE_BLOCKED', 0)}</b>.",
        "Traps built into the dataset: <b>reversed pinout</b> (1 IN / 2 GND / 3 OUT / tab GND — AP2114HA, MIC39100) → PINOUT_MISMATCH · "
        "<b>fixed vs adjustable</b> → OUTPUT_TYPE_MISMATCH · <b>3.3 V vs 5.0 V / 1.2 V</b> → VOUT_MISMATCH · "
        "<b>AEC-Q100 lost</b> → AEC_Q100_MISSING · <b>MLCC/ESR stability</b> → CERAMIC_STABILITY · <b>NRND candidate</b> (AZ1117) → LIFECYCLE_RISK.",
        "<b>Advisory only.</b> Every verdict is a candidate judgment from the cited datasheets — re-check the current datasheet, input "
        "headroom, output capacitor ESR and thermal conditions before a BOM, layout or production change.",
        f"<b>No prices, stock or lead times.</b> Every record carries <code>price_stock: \"not_provided\"</code>; only manufacturer datasheet facts are stored. "
        f"Records older than {STALE_AFTER_DAYS} days are flagged stale (<b>{sl.stale_count()}</b> stale today).",
    ]

    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage",
         "name": "SOT-223 LDO pin-to-pin replacement finder — fixed & adjustable 1117-class regulators",
         "url": f"{base}{HUB_PATH}", "inLanguage": "en",
         "description": "24 SOT-223 LDO regulators (fixed and adjustable) with 36 candidate pairs and 4-grade pin-to-pin replacement verdicts built from manufacturer datasheet evidence. Advisory only; no prices or stock.",
         "hasPart": [{"@type": "TechArticle", "headline": f"{r['mpn']} replacement — pin-compatible SOT-223 LDO",
                      "url": f"{base}{r['path']}"} for r in out_rows]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": "SOT-223 LDO pin-to-pin replacement comparisons",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{r['a']} vs {r['b']}",
                              "url": f"{base}{r['path']}"} for i, r in enumerate(all_compare_rows)]},
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOT-223 LDO", HUB_PATH)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=HUB_PATH, md_path=HUB_PATH + ".md", lang="en",
                   alternates=en_only_alternates(base, HUB_PATH),
                   title="SOT-223 LDO pin-to-pin replacement finder (24 MPNs)",
                   description=("Verify pin-to-pin SOT-223 LDO replacements (LM1117, TLV1117, NCP1117, LD1117, AZ1117 & AP2114) "
                                "from official datasheets. Pinout & MLCC ESR checks; no IC sales."),
                   jsonld=ld)
    ctx.update({
        "crumb": "SOT-223 LDO pin-to-pin engine",
        "h1": "SOT-223 LDO Pin-to-Pin Replacement Finder — Fixed & Adjustable 1117-Class Alternatives",
        "lead": ("Pin-to-pin replacement candidates for 24 SOT-223-3 LDO regulators — fixed 1.2/1.8/3.3/5.0 V and adjustable versions — "
                 "judged from 9 manufacturer datasheets by pinout (including reversed-order traps), output type and voltage, rated current, "
                 "input rating, dropout at matched current, quiescent current, accuracy, MLCC/ESR stability and AEC-Q100 status."),
        "trust_strip": _trust_strip(len(sl.sources()), verified_at, len(parts), sl.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "key_points": key_points, "grade_rows": grade_rows, "counts": counts, "total_directed": total_directed,
        "n_parts": len(parts), "n_pairs": len(sl.pairs()), "n_sources": len(sl.sources()),
        "manufacturers": manufacturers, "rows": out_rows, "compare_rows": compare_rows,
        "all_compare_rows": all_compare_rows, "pair_map_json": json.dumps(pair_map, ensure_ascii=False),
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at,
        "stale_after_days": STALE_AFTER_DAYS, "stale_count": sl.stale_count(),
        "bench_links": _m_bench_links(base), "src": AD_SRC_M,
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("ldo_index_en.html", **ctx)


def ldo_index_md(catalog: Any, base: str) -> str:
    b = base.rstrip("/")
    parts = sorted(sl.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sl.grade_counts_directed()
    total_directed = sum(counts.values())
    verified_at = sl._verified_at() or ""
    L = [
        "# SOT-223 LDO pin-to-pin replacement finder — fixed & adjustable 1117-class — AI Mall (markdown mirror)", "",
        f"> HTML: {b}{HUB_PATH} · Datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
        f"stale after {STALE_AFTER_DAYS} days",
        f"> {WE_DO_NOT_SELL_ICS_MD}", "",
        f"- Parts: {len(parts)} SOT-223 LDOs · manufacturers: {len(sl.manufacturers())} · datasheet sources: {len(sl.sources())}",
        f"- Pairs: {len(sl.pairs())} undirected = {total_directed} directed verdicts: "
        + " · ".join(f"{g} {counts.get(g, 0)}" for g in VERDICT_GRADES),
        f"- Stale today: {sl.stale_count()} of {len(parts)} (threshold {STALE_AFTER_DAYS} days)",
        "- Advisory: " + ADVISORY_TEXT, "",
        "## Grade definitions", "", "| Grade | Meaning | Rule |", "|---|---|---|",
    ]
    for g in VERDICT_GRADES:
        L.append(f"| {g} | {sl.GRADE_INFO[g]['short']} | {_md(sl.GRADE_INFO[g]['rule'])} |")
    L += ["", f"## All {len(parts)} parts (sorted by manufacturer, MPN)", "",
          "| MPN | Manufacturer | Type | Output | Iout | Vin (min–max) | Dropout (typ @ rated) | Iq typ | Accuracy | Pinout | AEC-Q100 | Lifecycle | Candidates (non-blocked) | Blocked | Part page |",
          "|---|---|---|---|---:|---|---|---:|---:|---|---|---|---:|---:|---|"]
    for p in parts:
        vds = sl.outgoing_verdicts(p["mpn"])
        nb = sum(1 for v in vds if v["verdict"] != "INCOMPATIBLE_BLOCKED")
        nk = sum(1 for v in vds if v["verdict"] == "INCOMPATIBLE_BLOCKED")
        L.append(f"| {p['mpn']} | {p['manufacturer']} | {'Adjustable' if p.get('output_type') == 'adjustable' else 'Fixed'} | "
                 f"{(str(p.get('vout_v')) + ' V') if p.get('output_type') == 'fixed' else ('Vref ' + str(p.get('vref_v')) + ' V')} | "
                 f"{p.get('iout_max_a')} A | {(str(p.get('vin_min_v')) + '–' if p.get('vin_min_v') is not None else '–') + str(p.get('vin_max_v')) + ' V'} | "
                 f"{_rated_dropout(p)} | {_fmt_iq(p.get('iq_ua'))} | ±{p.get('accuracy_pct_25c')}% | "
                 f"{'reversed' if (p.get('pinout') or {}).get('1') == 'IN' else 'standard'} | "
                 f"{'yes' if (p.get('qualification') or {}).get('aec_q100') is True else ('no' if (p.get('qualification') or {}).get('aec_q100') is False else 'not stated')} | "
                 f"{(p.get('lifecycle') or {}).get('status') or 'UNKNOWN'} | {nb} | {nk} | {b}{sl.part_path(p['mpn'])} |")
    L += ["", "## Representative comparisons (curated, in sitemap.xml)", "", "| Pair | A → B | B → A | Compare page |", "|---|---|---|---|"]
    for pr in sl.curated_compare_pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sl.pair_path(pr)} |")
    L += ["", f"## All {len(sl.pairs())} comparison pages", "",
          "| Pair | Basis | A → B | B → A | Compare page |", "|---|---|---|---|---|"]
    for pr in sl.pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr.get('candidate_basis') or ''} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sl.pair_path(pr)} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC_M}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _hub_faq():
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- {b}/llms.txt · {b}/llms-full.txt · {b}/index.md · {b}/.well-known/mcp.json · MCP tools: find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences (family=\"auto\" or \"ldo_sot223\")", ""]
    return "\n".join(L)


# ===========================================================================
# 2) Part page — /en/semi/{mpn}
# ===========================================================================

def _part_faq(p: dict[str, Any], out_vds: list[dict[str, Any]]) -> list[dict[str, str]]:
    mpn = p["mpn"]
    non_blocked = [v for v in out_vds if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    exact = [v for v in out_vds if v["verdict"] == "EXACT_DROP_IN_CANDIDATE"]
    upgrade = [v for v in out_vds if v["verdict"] == "UPGRADE_CANDIDATE"]
    near = [v for v in out_vds if v["verdict"] == "PARAMETRIC_NEAR_CHECK_REQUIRED"]
    blocked = [v for v in out_vds if v["verdict"] == "INCOMPATIBLE_BLOCKED"]

    def fmt_list(rows: list[dict[str, Any]]) -> str:
        return ", ".join(f"{v['b']} ({sl.GRADE_INFO[v['verdict']]['short']})" for v in rows) if rows else "none in the 36-pair dataset"

    faq = [{
        "q": f"What can replace {mpn}?",
        "a": (f"In the 36-pair LDO dataset, {mpn} has {len(out_vds)} evaluated candidates: {len(exact)} EXACT_DROP_IN_CANDIDATE, "
              f"{len(upgrade)} UPGRADE_CANDIDATE, {len(near)} PARAMETRIC_NEAR_CHECK_REQUIRED and {len(blocked)} INCOMPATIBLE_BLOCKED. "
              f"Exact drop-in candidates: {fmt_list(exact)}. Upgrade candidates: {fmt_list(upgrade)}."),
    }]
    if non_blocked:
        top = non_blocked[0]
        risks = ", ".join(top["risk_codes"]) if top["risk_codes"] else "no risk codes"
        faq.append({"q": f"Is {top['b']} a drop-in replacement for {mpn}?",
                    "a": (f"Verdict: {top['verdict']} ({sl.GRADE_INFO[top['verdict']]['short']}). {sl.GRADE_INFO[top['verdict']]['rule']} "
                          f"Risk codes: {risks}. Advisory only — re-check the current datasheet, input headroom and output capacitor ESR before a change.")})
    else:
        faq.append({"q": f"Why is every candidate for {mpn} blocked?",
                    "a": ("Each candidate in the dataset fails a structural or rating check (package, pinout/tab order, fixed vs adjustable, "
                          "output voltage, rated current or AEC-Q100). See the risk codes and evidence before considering any substitution.")})
    faq.append({"q": f"Where do the {mpn} values come from?",
                "a": (f"Manufacturer datasheet {p['provenance'].get('document_id')} ({p['provenance'].get('revision')}), verified "
                      f"{p['provenance'].get('verified_at')}. The PDF is not re-hosted; the URL, revision, SHA-256 and evidence locator are recorded. "
                      f"A verification older than {STALE_AFTER_DAYS} days is flagged stale.")})
    faq.append({"q": f"Does this page show prices or stock for {mpn}?",
                "a": ("No. Distributor prices, stock and lead times are never stored: every record carries price_stock = not_provided. "
                      "Only manufacturer datasheet facts and rule-based judgments are published.")})
    faq.append({"q": f"Does the replacement direction matter for {mpn}?",
                "a": (f"Yes. This page lists candidates that replace {mpn} ({mpn} → candidate). The reverse question — whether {mpn} can replace one of "
                      "them — is judged separately and can give a different grade. Open the comparison page to see both directions.")})
    nrows = _null_rows(p)
    if nrows:
        faq.append({"q": f"Which {mpn} values are “not listed” (null)?",
                    "a": ("The manufacturer datasheet does not state: " + "; ".join(f"{r['label']} — {r['reason']}" for r in nrows[:8]) +
                          ". These stay null and are never estimated; a candidate compared on an unknown value is PARAMETRIC_NEAR_CHECK_REQUIRED.")})
    return faq


def render_ldo_part_en(catalog: Any, base: str, mpn_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    p = sl.part_by_slug(mpn_slug) or sl.part(mpn_slug)
    if not p:
        return None, 404
    mpn = p["mpn"]
    path = sl.part_path(mpn)
    by_mpn = sl._data()["by_mpn"]
    out_raw = sl.outgoing_verdicts(mpn)
    in_raw = sl.incoming_verdicts(mpn)
    out_vds = [_verdict_view(v, by_mpn=by_mpn) for v in out_raw]
    in_vds = [_verdict_view(v, by_mpn=by_mpn, include_evidence=False) for v in in_raw]
    top = next((v for v in out_vds if v["grade"] != "INCOMPATIBLE_BLOCKED"), out_vds[0] if out_vds else None)
    counts = {g: sum(1 for v in out_raw if v["verdict"] == g) for g in VERDICT_GRADES}
    non_blocked = [v for v in out_raw if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    faq = _part_faq(p, out_raw)
    stale = _stale_view(p)
    prov = p.get("provenance") or {}
    verified_at = str(prov.get("verified_at") or sl._verified_at() or "")
    out_short = "adjustable" if p.get("output_type") == "adjustable" else f"fixed {_fmt_num(p.get('vout_v'))} V"
    h1 = f"{mpn} Replacement — Pin-Compatible SOT-223 LDO Alternatives ({out_short})"
    description = (f"{mpn} ({p['manufacturer']}) replacement: {len(non_blocked)} non-blocked candidates of {len(out_raw)} evaluated "
                   f"({counts['EXACT_DROP_IN_CANDIDATE']} exact, {counts['UPGRADE_CANDIDATE']} upgrade, "
                   f"{counts['PARAMETRIC_NEAR_CHECK_REQUIRED']} parametric near, {counts['INCOMPATIBLE_BLOCKED']} blocked). "
                   f"Pinout, output voltage, dropout, Iq, MLCC/ESR stability and datasheet evidence. Advisory only; price_stock: not_provided.")
    key_points = [
        f"<b>{mpn}</b> — {_e(p['manufacturer'])} · {_e(_out_label(p))} · {_e(p.get('description') or '')}",
        f"<b>{len(out_raw)} candidates evaluated</b> in the 36-pair LDO dataset: "
        + " · ".join(f"{sl.GRADE_INFO[g]['short']} <b>{counts[g]}</b>" for g in VERDICT_GRADES) + ".",
        (f"Best candidate: <b>{top['b']}</b> — {sl.GRADE_INFO[top['grade']]['short']}." if top else "No candidates in the dataset."),
        f"Datasheet: <b>{_e(prov.get('document_id'))}</b> · {_e(prov.get('revision'))} · verified {verified_at} "
        f"({stale['age_days']} days ago; stale after {STALE_AFTER_DAYS} days). Advisory only; price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{mpn} SOT-223 LDO"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOT-223 LDO", HUB_PATH), (mpn, path)]),
        _faq_ld(faq),
        {"@context": "https://schema.org", "@type": "ItemList", "name": f"Pin-to-pin replacement candidates for {mpn}",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{v['candidate']} — {v['grade_short']}",
                              "url": f"{base}{v['candidate_path']}"} for i, v in enumerate(out_vds[:10])]},
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=f"{mpn} replacement — pin-compatible SOT-223 LDO",
                   description=description, jsonld=ld)
    ctx.update({
        "crumb": f"{mpn} replacement", "h1": h1, "mpn": mpn, "part": p,
        "part_meta": {"manufacturer": p["manufacturer"], "family": _out_label(p),
                      "description": p.get("description") or ""},
        "key_points": key_points, "spec_rows": _part_spec_rows(p), "provenance_rows": _provenance_rows(p),
        "null_rows": _null_rows(p),
        "trust_strip": _trust_strip(len(sl.sources()), verified_at, len(sl.parts()), sl.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "stale": stale, "counts": counts, "n_out": len(out_raw), "n_in": len(in_raw),
        "candidates": out_vds, "reverse": in_vds, "top": top,
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at, "stale_after_days": STALE_AFTER_DAYS,
        "bench_links": _m_bench_links(base), "src": AD_SRC_M, "index_path": HUB_PATH,
        "compare_rows": [{"a": mpn, "b": v["candidate"], "path": v["compare_path"], "grade": v["grade"],
                          "badge": v["badge"], "grade_short": v["grade_short"]} for v in out_vds if v["compare_path"]],
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("ldo_part_en.html", **ctx), 200


def ldo_part_md(catalog: Any, base: str, mpn_slug: str) -> str | None:
    p = sl.part_by_slug(mpn_slug) or sl.part(mpn_slug)
    if not p:
        return None
    b = base.rstrip("/")
    mpn = p["mpn"]
    path = sl.part_path(mpn)
    by_mpn = sl._data()["by_mpn"]
    out_raw = sl.outgoing_verdicts(mpn)
    in_raw = sl.incoming_verdicts(mpn)
    counts = {g: sum(1 for v in out_raw if v["verdict"] == g) for g in VERDICT_GRADES}
    prov = p.get("provenance") or {}
    stale = _stale_view(p)
    verified_at = str(prov.get("verified_at") or sl._verified_at() or "")
    out_short = "adjustable" if p.get("output_type") == "adjustable" else f"fixed {_fmt_num(p.get('vout_v'))} V"
    L = [f"# {mpn} Replacement — Pin-Compatible SOT-223 LDO Alternatives ({out_short}) — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · Datasheet {prov.get('document_id')} ({prov.get('revision')}) verified {verified_at} · "
         f"advisory only · price_stock: not_provided · stale after {STALE_AFTER_DAYS} days (age {stale['age_days']} days)",
         f"> Advisory: {ADVISORY_TEXT}", f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- Manufacturer: {p['manufacturer']} · Type: {_out_label(p)} · {p.get('description') or ''}",
         f"- Candidates evaluated: {len(out_raw)} — " + " · ".join(f"{g} {counts[g]}" for g in VERDICT_GRADES), "",
         "## Dataset facts (manufacturer datasheet)", "", "| Field | Value |", "|---|---|"]
    for r in _part_spec_rows(p):
        L.append(f"| {r['label']} | {_md(r['value'])} |")
    nrows = _null_rows(p)
    if nrows:
        L += ["", "### Not listed (null) values — never estimated", ""]
        for r in nrows:
            L.append(f"- **{r['label']}** (`{r['field']}`) — {r['reason']}")
    L += ["", "## Provenance", "", "| Field | Value |", "|---|---|"]
    for r in _provenance_rows(p):
        L.append(f"| {r['label']} | {_md(r['value'])} |")
    L += ["", f"## Replacement candidates for {mpn} (candidate replaces {mpn})", "",
          "| Candidate | Grade | Risk codes | Key differences | Compare page |", "|---|---|---|---|---|"]
    for v in out_raw:
        vv = _verdict_view(v, by_mpn=by_mpn, include_evidence=False)
        diffs = "; ".join(f"{d['label']}: {d['a']} → {d['b']} ({d['direction_label']})" for d in vv["differences"][:4]) or "none beyond the equivalence band"
        cp = f"{b}{vv['compare_path']}" if vv["compare_path"] else "—"
        L.append(f"| [{vv['candidate']}]({b}{vv['candidate_path']}) | {vv['grade']} | {', '.join(x['code'] for x in vv['risks']) or '—'} | {_md(diffs)} | {cp} |")
    top = next((v for v in out_raw if v["verdict"] != "INCOMPATIBLE_BLOCKED"), out_raw[0] if out_raw else None)
    if top:
        tv = _verdict_view(top, by_mpn=by_mpn, include_evidence=True)
        L += ["", f"## Datasheet evidence — {mpn} (A) vs {tv['candidate']} (B)", "",
              "| Metric | A | B | Direction | A source | B source | A rev | B rev | Note |", "|---|---|---|---|---|---|---|---|---|"]
        for ev in tv["evidence"]:
            L.append(f"| {ev['label']} | {_md(ev['a_value'])} | {_md(ev['b_value'])} | {ev['direction_label']} | {ev['a_source']} | {ev['b_source']} | "
                     f"{_md(ev['a_revision'])} | {_md(ev['b_revision'])} | {_md(ev['note'])} |")
        if tv["diff_warnings"]:
            L += ["", "### Check items (diff_warnings)", ""]
            for w in tv["diff_warnings"]:
                L.append(f"- `{w['code']}` {w['metric']}: A={w['target']} B={w['candidate']} — {w['message']}")
    if in_raw:
        L += ["", f"## Where {mpn} is the candidate (it replaces another part)", "",
              "| Original | Grade | Risk codes | Compare page |", "|---|---|---|---|"]
        for v in in_raw:
            vv = _verdict_view(v, by_mpn=by_mpn, include_evidence=False)
            L.append(f"| {v['a']} | {vv['grade']} | {', '.join(x['code'] for x in vv['risks']) or '—'} | {b}{vv['compare_path']} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC_M}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _part_faq(p, out_raw):
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- Hub: {b}{HUB_PATH} (md {b}{HUB_PATH}.md) · llms.txt {b}/llms.txt · MCP: POST {b}/mcp", ""]
    return "\n".join(L)


# ===========================================================================
# 3) Compare page — /en/semi/compare/{a}-vs-{b}
# ===========================================================================

def resolve_compare_slug(pair_slug: str) -> dict[str, Any] | None:
    s = (pair_slug or "").strip()
    if "-vs-" not in s:
        return None
    a_slug, b_slug = s.split("-vs-", 1)
    return sl.find_pair(a_slug, b_slug)


def _compare_title(a_mpn: str, b_mpn: str) -> str:
    for suffix in (" — SOT-223 LDO replacement verdict", " — SOT-223 LDO replacement", " — LDO replacement", " — LDO verdict"):
        cand = f"{a_mpn} vs {b_mpn}{suffix}"
        if len(cand) <= 60:
            return cand
    return f"{a_mpn} vs {b_mpn}"


def _compare_faq(pair: dict[str, Any], av: dict[str, Any], bv: dict[str, Any]) -> list[dict[str, str]]:
    a, b = pair["a"], pair["b"]
    ab, ba = av["grade"], bv["grade"]
    av_risks = ", ".join(r["code"] for r in av.get("risks") or []) or "none"
    bv_risks = ", ".join(r["code"] for r in bv.get("risks") or []) or "none"
    diffs = av.get("differences") or []
    diff_txt = "; ".join(f"{d['label']}: {a} {d['a']} → {b} {d['b']} ({d['direction_label']})"
                         for d in diffs[:5]) or "no difference beyond the equivalence band"
    return [
        {"q": f"Can {b} replace {a} (pin-to-pin)?",
         "a": (f"Verdict {a} → {b}: {ab} ({sl.GRADE_INFO[ab]['short']}). {sl.GRADE_INFO[ab]['rule']} Risk codes: {av_risks}. "
               f"Advisory only — re-check the current datasheet, input headroom and output capacitor ESR before a change.")},
        {"q": f"Can {a} replace {b} (reverse direction)?",
         "a": (f"Verdict {b} → {a}: {ba} ({sl.GRADE_INFO[ba]['short']}). Risk codes: {bv_risks}. "
               "Direction matters: a replacement that is allowed one way can be blocked the other way.")},
        {"q": f"What is different between {a} and {b}?",
         "a": diff_txt + ". Full per-metric evidence with datasheet URLs and revisions is in the evidence table on this page."},
        {"q": "Are prices, stock or lead times included?",
         "a": ("No. Every record carries price_stock = not_provided; only manufacturer datasheet facts with provenance are stored. "
               "A verification older than 90 days is flagged stale.")},
    ]


def _adjacent_compares(pair_id: str, limit: int = 8) -> list[dict[str, str]]:
    cur = sl.pair_by_id(pair_id)
    if not cur:
        return []
    mine = {cur["a"], cur["b"]}
    curated = {pr["pair_id"] for pr in sl.curated_compare_pairs()}
    ordered = list(sl.curated_compare_pairs()) + [pr for pr in sl.pairs() if pr["pair_id"] not in curated]
    out = []
    for pr in ordered:
        if pr["pair_id"] == pair_id:
            continue
        if mine & {pr["a"], pr["b"]}:
            out.append({"a": pr["a"], "b": pr["b"], "path": sl.pair_path(pr),
                        "grade": pr["a_to_b"]["verdict"],
                        "grade_short": sl.GRADE_INFO[pr["a_to_b"]["verdict"]]["short"]})
        if len(out) >= limit:
            break
    return out


def render_ldo_compare_en(catalog: Any, base: str, pair_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None, 404
    by_mpn = sl._data()["by_mpn"]
    a, b = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sl.pair_path(pr)
    av = _verdict_view(pr["a_to_b"], by_mpn=by_mpn)
    bv = _verdict_view(pr["b_to_a"], by_mpn=by_mpn)
    a_part_v = _verdict_view(pr["a_to_b"], by_mpn=by_mpn, include_evidence=False)
    b_part_v = _verdict_view(pr["b_to_a"], by_mpn=by_mpn, include_evidence=False)
    faq = _compare_faq(pr, a_part_v, b_part_v)
    spec_rows = _compare_spec_rows(a, b)
    stale_a, stale_b = _stale_view(a), _stale_view(b)
    prov_a, prov_b = a.get("provenance") or {}, b.get("provenance") or {}
    verified_at = str(min(prov_a.get("verified_at") or "9999", prov_b.get("verified_at") or "9999"))
    if verified_at == "9999":
        verified_at = sl._verified_at() or ""
    h1 = f"{a['mpn']} vs {b['mpn']}: Pin-to-Pin Replacement Verdict (SOT-223 LDO)"
    description = (f"{a['mpn']} vs {b['mpn']} on SOT-223: {a['mpn']} → {b['mpn']} is {sl.GRADE_INFO[pr['a_to_b']['verdict']]['short']}; "
                   f"{b['mpn']} → {a['mpn']} is {sl.GRADE_INFO[pr['b_to_a']['verdict']]['short']}. "
                   f"Side-by-side pinout, output voltage, rated current, dropout, Iq, accuracy, MLCC/ESR stability and per-metric datasheet evidence. Advisory only; no prices or stock.")
    key_points = [
        f"<b>{a['mpn']} → {b['mpn']}</b> (candidate {b['mpn']} replaces {a['mpn']}): <b>{sl.GRADE_INFO[pr['a_to_b']['verdict']]['short']}</b> ({pr['a_to_b']['verdict']}).",
        f"<b>{b['mpn']} → {a['mpn']}</b> (reverse): <b>{sl.GRADE_INFO[pr['b_to_a']['verdict']]['short']}</b> ({pr['b_to_a']['verdict']}).",
        f"Both are {a.get('package', {}).get('name')} LDOs; datasheets {prov_a.get('document_id')} ({prov_a.get('verified_at')}) and "
        f"{prov_b.get('document_id')} ({prov_b.get('verified_at')}). Stale after {STALE_AFTER_DAYS} days: "
        f"{a['mpn']} {'stale' if stale_a['stale'] else 'fresh'} · {b['mpn']} {'stale' if stale_b['stale'] else 'fresh'}.",
        "Advisory only — re-check the current datasheet before a BOM, layout or production change. price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{a['mpn']} vs {b['mpn']} SOT-223 LDO replacement"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOT-223 LDO", HUB_PATH),
                         (f"{a['mpn']} vs {b['mpn']}", path)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=_compare_title(a["mpn"], b["mpn"]),
                   description=description, jsonld=ld)
    ctx.update({
        "crumb": f"{a['mpn']} vs {b['mpn']}", "h1": h1, "a": a, "b": b,
        "a_path": sl.part_path(a["mpn"]), "b_path": sl.part_path(b["mpn"]),
        "a_to_b": av, "b_to_a": bv, "spec_rows": spec_rows,
        "null_rows_a": _null_rows(a), "null_rows_b": _null_rows(b),
        "trust_strip": _trust_strip(len(sl.sources()), verified_at, len(sl.parts()), sl.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "pair_id": pr["pair_id"], "basis": pr.get("candidate_basis") or "",
        "curated": pr["pair_id"] in sl.CURATED_COMPARE_IDS,
        "key_points": key_points, "faq": faq, "advisory": ADVISORY_TEXT,
        "stale_a": stale_a, "stale_b": stale_b, "verified_at": verified_at,
        "a_prov": prov_a, "b_prov": prov_b, "stale_after_days": STALE_AFTER_DAYS,
        "bench_links": _m_bench_links(base), "src": AD_SRC_M, "index_path": HUB_PATH,
        "checked_at": verified_at or data_updated_en(catalog),
        "adjacent": _adjacent_compares(pr["pair_id"]),
    })
    return render("ldo_compare_en.html", **ctx), 200


def ldo_compare_md(catalog: Any, base: str, pair_slug: str) -> str | None:
    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None
    b = base.rstrip("/")
    by_mpn = sl._data()["by_mpn"]
    a, bb = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sl.pair_path(pr)
    av = _verdict_view(pr["a_to_b"], by_mpn=by_mpn)
    bv = _verdict_view(pr["b_to_a"], by_mpn=by_mpn)
    prov_a, prov_bb = a.get("provenance") or {}, bb.get("provenance") or {}
    verified_at = str(min(prov_a.get("verified_at") or "9999", prov_bb.get("verified_at") or "9999"))
    if verified_at == "9999":
        verified_at = sl._verified_at() or ""
    L = [f"# {a['mpn']} vs {bb['mpn']}: Pin-to-Pin Replacement Verdict (SOT-223 LDO) — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · pair {pr['pair_id']} · datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
         f"stale after {STALE_AFTER_DAYS} days", f"> Advisory: {ADVISORY_TEXT}", f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- {a['mpn']} → {bb['mpn']}: **{pr['a_to_b']['verdict']}** ({sl.GRADE_INFO[pr['a_to_b']['verdict']]['short']})",
         f"- {bb['mpn']} → {a['mpn']}: **{pr['b_to_a']['verdict']}** ({sl.GRADE_INFO[pr['b_to_a']['verdict']]['short']})",
         f"- Part pages: {b}{sl.part_path(a['mpn'])} · {b}{sl.part_path(bb['mpn'])} · Hub: {b}{HUB_PATH}", "",
         "## Side-by-side specs (manufacturer datasheets)", "",
         f"| Field | {a['mpn']} | {bb['mpn']} |", "|---|---|---|"]
    for r in _compare_spec_rows(a, bb):
        L.append(f"| {r['label']} | {_md(r['a'])} | {_md(r['b'])} |")
    for label, vv in ((f"{a['mpn']} → {bb['mpn']} (candidate {bb['mpn']} replaces {a['mpn']})", av),
                      (f"{bb['mpn']} → {a['mpn']} (reverse)", bv)):
        L += ["", f"## Verdict — {label}", "", f"**{vv['grade']}** — {vv['grade_short']}. {vv['grade_rule']}", "",
              f"Risk codes: {', '.join(x['code'] for x in vv['risks']) or 'none'}", ""]
        if vv["differences"]:
            L += ["| Metric | A | B | Direction | Note |", "|---|---|---|---|---|"]
            for d in vv["differences"]:
                L.append(f"| {d['label']} | {_md(d['a'])} | {_md(d['b'])} | {d['direction_label']} | {_md(d['note'])} |")
            L.append("")
        else:
            L += ["No difference beyond the equivalence band.", ""]
        if vv["diff_warnings"]:
            L += ["### Check items (diff_warnings)", ""]
            for w in vv["diff_warnings"]:
                L.append(f"- `{w['code']}` {w['metric']}: A={w['target']} B={w['candidate']} — {w['message']}")
            L.append("")
        L += ["| Evidence metric | A | B | Direction | A source | B source | A rev | B rev |", "|---|---|---|---|---|---|---|---|"]
        for ev in vv["evidence"]:
            L.append(f"| {ev['label']} | {_md(ev['a_value'])} | {_md(ev['b_value'])} | {ev['direction_label']} | {ev['a_source']} | "
                     f"{ev['b_source']} | {_md(ev['a_revision'])} | {_md(ev['b_revision'])} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC_M}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _compare_faq(pr, _verdict_view(pr["a_to_b"], by_mpn=by_mpn, include_evidence=False),
                          _verdict_view(pr["b_to_a"], by_mpn=by_mpn, include_evidence=False)):
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- Hub: {b}{HUB_PATH} (md {b}{HUB_PATH}.md) · llms.txt {b}/llms.txt", ""]
    return "\n".join(L)
