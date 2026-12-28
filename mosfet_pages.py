"""v0.15.0 — SOIC-8 MOSFET pin-to-pin replacement pages on AI Mall (/en/semi/mosfet...).

Routes (English-only, hreflang en + x-default, each with a .md mirror):

  /en/semi/mosfet                — hub: 26 SOIC-8 MOSFET MPNs (single / dual / complementary), 40 pairs
  /en/semi/{mpn}                 — MOSFET part page (dispatched from the shared /en/semi/{mpn} route)
  /en/semi/compare/{a}-vs-{b}    — side-by-side comparison of a pair (both directions)

Data comes from `semi_mosfet` (26 MPNs · 40 pairs = 80 directed verdicts · 26 manufacturer datasheets,
verified 2026-12-28). Prices and stock are NOT stored (`price_stock: "not_provided"`), every verdict is
advisory only, and a datasheet verification older than 90 days is flagged stale. HTML pages carry
AdSense (ca-pub-4753942266685279), the "We do not sell ICs" notice, the Trust Strip and the Bench-test
AliExpress Associate box; .md mirrors carry no ads and keep the associate links.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

import semi_mosfet as sm
from engine import aliexpress_link_for
from semi_pages import (
    AD_SRC,
    BENCH_KEYS,
    WE_DO_NOT_SELL_ICS_HTML,
    WE_DO_NOT_SELL_ICS_MD,
    _DIR_LABEL,
    _article_ld,
    _bench_links,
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

HUB_PATH = sm.HUB_PATH
AD_SRC_M = "en_semi_mosfet"

_NULL_LABELS: dict[str, str] = {
    "vgs_th_typ_v": "VGS(th) typical",
    "vgs_th_max_v": "VGS(th) maximum",
    "ciss_pf": "Input capacitance Ciss",
    "esd_protected_gate": "Gate ESD protection",
    "typ_mohm": "Rds(on) typical",
    "max_mohm": "Rds(on) maximum",
    "aec_q100": "AEC-Q100 qualification",
    "source_url": "Lifecycle source URL",
    "verified_at": "Lifecycle verified date",
}

_CONFIG_LABELS = {"single": "Single", "dual_symmetric": "Dual symmetric", "complementary": "Complementary N + P"}


def _null_label(path: str) -> str:
    tail = path.split(".")[-1]
    base = _NULL_LABELS.get(tail, tail)
    if path.startswith("channels["):
        idx = path.split("[", 1)[1].split("]", 1)[0]
        unit = "Q1" if idx == "0" else "Q2"
        if "rds_on_conditions" in path:
            j = path.rsplit("[", 1)[1].split("]", 1)[0]
            return f"{unit} Rds(on) row {int(j) + 1} · {base}"
        return f"{unit} · {base}"
    if path.startswith("qualification."):
        return base
    if path.startswith("lifecycle."):
        return f"Lifecycle · {base}"
    return base


def _null_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for f, reason in (p.get("null_reason") or {}).items():
        out.append({"field": f, "label": _null_label(f), "reason": str(reason).strip()})
    return out


def _fmt_temp_range(th: dict[str, Any]) -> str:
    lo, hi = th.get("tj_min_c"), th.get("tj_max_c")
    if lo is None or hi is None:
        return "not listed"
    return f"{_fmt_num(lo)} to {_fmt_num(hi)} °C"


def _fmt_pinout(pinout: dict[str, Any]) -> str:
    return " · ".join(f"{k} {pinout[k]}" for k in sorted(pinout, key=lambda x: int(x)))


def _fmt_rds_list(ch: dict[str, Any]) -> str:
    parts = []
    for r in ch.get("rds_on_conditions") or []:
        typ = _fmt_num(r.get("typ_mohm")) if r.get("typ_mohm") is not None else "—"
        mx = _fmt_num(r.get("max_mohm")) if r.get("max_mohm") is not None else "not listed"
        temp = "" if r.get("temp_c") in (25, 25.0, None) else f" @ {_fmt_num(r.get('temp_c'))} °C"
        parts.append(f"VGS {_fmt_num(r.get('vgs_v'))} V, ID {_fmt_num(r.get('id_a'))} A: typ {typ} / max {mx} mΩ{temp}")
    return "; ".join(parts) if parts else "not listed"


def _channel_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    multi = len(p.get("channels") or []) > 1
    for i, ch in enumerate(p.get("channels") or []):
        tag = ("Q1 (N)" if ch["polarity"] == "N" else "Q1 (P)") if not multi else (
            f"Q{i + 1} ({ch['polarity']})" if p.get("config") != "complementary" else ("Q1 · N-channel" if ch["polarity"] == "N" else "Q2 · P-channel"))
        rows += [
            {"label": f"{tag} — polarity", "value": f"{ch['polarity']}-channel"},
            {"label": f"{tag} — VDS max", "value": _fmt_unit(abs(ch.get("vds_max_v")), "V") if ch.get("vds_max_v") is not None else "not listed"},
            {"label": f"{tag} — VGS max", "value": _fmt_unit(ch.get("vgs_max_v"), "V")},
            {"label": f"{tag} — continuous ID (25 °C, {ch.get('id_cont_25c_condition')})", "value": _fmt_unit(abs(ch.get("id_cont_25c_a")), "A") if ch.get("id_cont_25c_a") is not None else "not listed"},
            {"label": f"{tag} — Rds(on) conditions", "value": _fmt_rds_list(ch)},
            {"label": f"{tag} — VGS(th)", "value": f"min {_fmt_unit(ch.get('vgs_th_min_v'), 'V')} · typ {_fmt_unit(ch.get('vgs_th_typ_v'), 'V')} · max {_fmt_unit(ch.get('vgs_th_max_v'), 'V')}"},
            {"label": f"{tag} — total gate charge Qg", "value": f"{_fmt_unit(ch.get('qg_total_nc'), 'nC')} typ at VGS = {_fmt_unit(ch.get('qg_test_vgs_v'), 'V')}"},
            {"label": f"{tag} — input capacitance Ciss", "value": _fmt_unit(ch.get("ciss_pf"), "pF")},
            {"label": f"{tag} — gate ESD protection", "value": _fmt_bool(ch.get("esd_protected_gate"))},
            {"label": f"{tag} — body diode", "value": str((ch.get("body_diode") or {}).get("polarity", "not listed")).replace("_", " → ")},
        ]
    return rows


def _part_spec_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    prov = p.get("provenance") or {}
    th = p.get("thermal") or {}
    lc = p.get("lifecycle") or {}
    q = p.get("qualification") or {}
    rows = [
        {"label": "Manufacturer", "value": p.get("manufacturer") or ""},
        {"label": "Description", "value": p.get("description") or ""},
        {"label": "Configuration", "value": _CONFIG_LABELS.get(p.get("config") or "", p.get("config") or "")},
        {"label": "Package", "value": f"{p.get('package', {}).get('name')} · JEDEC {p.get('package', {}).get('jedec_code')} · 8 pins · exposed pad: No"},
        {"label": "Pinout", "value": _fmt_pinout(p.get("pinout") or {})},
    ]
    rows += _channel_rows(p)
    rows += [
        {"label": "Thermal resistance RthJA (steady-state max)", "value": _fmt_unit(th.get("rth_ja_steady_c_per_w"), "°C/W")},
        {"label": "Junction temperature range", "value": _fmt_temp_range(th)},
        {"label": "AEC-Q100", "value": _fmt_bool(q.get("aec_q100"))},
        {"label": "Lifecycle status", "value": str(lc.get("status") or "UNKNOWN")},
        {"label": "Price / stock", "value": f"{p.get('price_stock')} — not stored or provided"},
        {"label": "Datasheet", "value": f"{prov.get('document_id')} · {prov.get('revision')}"},
        {"label": "Verified at", "value": prov.get("verified_at")},
    ]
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

    rows = [
        row("Manufacturer", a.get("manufacturer") or "", b.get("manufacturer") or ""),
        row("Configuration", _CONFIG_LABELS.get(a.get("config") or "", ""), _CONFIG_LABELS.get(b.get("config") or "", "")),
        row("Package", f"{a.get('package', {}).get('name')} · JEDEC {a.get('package', {}).get('jedec_code')}",
            f"{b.get('package', {}).get('name')} · JEDEC {b.get('package', {}).get('jedec_code')}"),
        row("Pinout", _fmt_pinout(a.get("pinout") or {}), _fmt_pinout(b.get("pinout") or {})),
    ]
    ca, cb = a.get("channels") or [], b.get("channels") or []
    for i in range(max(len(ca), len(cb))):
        xa = ca[i] if i < len(ca) else None
        xb = cb[i] if i < len(cb) else None
        tag_a = f"Q{i + 1} ({xa['polarity']})" if xa else "—"
        tag_b = f"Q{i + 1} ({xb['polarity']})" if xb else "—"
        rows += [
            row(f"{tag_a} / {tag_b} — VDS max", _fmt_unit(abs(xa["vds_max_v"]), "V") if xa else "—", _fmt_unit(abs(xb["vds_max_v"]), "V") if xb else "—"),
            row(f"{tag_a} / {tag_b} — VGS max", _fmt_unit(xa.get("vgs_max_v"), "V") if xa else "—", _fmt_unit(xb.get("vgs_max_v"), "V") if xb else "—"),
            row(f"{tag_a} / {tag_b} — continuous ID (25 °C)", (f"{_fmt_unit(abs(xa.get('id_cont_25c_a')), 'A')} ({xa.get('id_cont_25c_condition')})" if xa else "—"),
                (f"{_fmt_unit(abs(xb.get('id_cont_25c_a')), 'A')} ({xb.get('id_cont_25c_condition')})" if xb else "—")),
            row(f"{tag_a} / {tag_b} — Rds(on) conditions", _fmt_rds_list(xa) if xa else "—", _fmt_rds_list(xb) if xb else "—"),
            row(f"{tag_a} / {tag_b} — VGS(th)", (f"{_fmt_unit(xa.get('vgs_th_min_v'), 'V')} / {_fmt_unit(xa.get('vgs_th_typ_v'), 'V')} / {_fmt_unit(xa.get('vgs_th_max_v'), 'V')}" if xa else "—"),
                (f"{_fmt_unit(xb.get('vgs_th_min_v'), 'V')} / {_fmt_unit(xb.get('vgs_th_typ_v'), 'V')} / {_fmt_unit(xb.get('vgs_th_max_v'), 'V')}" if xb else "—")),
            row(f"{tag_a} / {tag_b} — Qg (typ, test VGS)", (f"{_fmt_unit(xa.get('qg_total_nc'), 'nC')} @ {_fmt_unit(xa.get('qg_test_vgs_v'), 'V')}" if xa else "—"),
                (f"{_fmt_unit(xb.get('qg_total_nc'), 'nC')} @ {_fmt_unit(xb.get('qg_test_vgs_v'), 'V')}" if xb else "—")),
            row(f"{tag_a} / {tag_b} — Ciss", _fmt_unit(xa.get("ciss_pf"), "pF") if xa else "—", _fmt_unit(xb.get("ciss_pf"), "pF") if xb else "—"),
            row(f"{tag_a} / {tag_b} — gate ESD protection", _fmt_bool(xa.get("esd_protected_gate")) if xa else "—", _fmt_bool(xb.get("esd_protected_gate")) if xb else "—"),
        ]
    rows += [
        row("RthJA (steady-state max)", _fmt_unit((a.get("thermal") or {}).get("rth_ja_steady_c_per_w"), "°C/W"), _fmt_unit((b.get("thermal") or {}).get("rth_ja_steady_c_per_w"), "°C/W")),
        row("Junction temperature", _fmt_temp_range(a.get("thermal") or {}), _fmt_temp_range(b.get("thermal") or {})),
        row("Lifecycle status", str((a.get("lifecycle") or {}).get("status") or "UNKNOWN"), str((b.get("lifecycle") or {}).get("status") or "UNKNOWN")),
        row("Datasheet document", str((a.get("provenance") or {}).get("document_id") or ""), str((b.get("provenance") or {}).get("document_id") or "")),
        row("Datasheet revision", str((a.get("provenance") or {}).get("revision") or ""), str((b.get("provenance") or {}).get("revision") or "")),
        row("Verified at", str((a.get("provenance") or {}).get("verified_at") or ""), str((b.get("provenance") or {}).get("verified_at") or "")),
        row("Price / stock", str(a.get("price_stock")), str(b.get("price_stock"))),
    ]
    return rows


def _verdict_view(vd: dict[str, Any], *, by_mpn: dict[str, Any], include_evidence: bool = True) -> dict[str, Any]:
    gi = sm.GRADE_INFO.get(vd["verdict"], {"short": vd["verdict"], "badge": "gray", "rule": ""})
    other_mpn = vd["b"]
    other = by_mpn.get(other_mpn) or {}
    risks = [{"code": c, "label": sm.RISK_LABELS.get(c, c)} for c in (vd.get("risk_codes") or [])]
    diffs = []
    for d in vd.get("differences") or []:
        metric = d.get("metric", "")
        diffs.append({
            "metric": metric,
            "label": d.get("label") or sm.METRIC_LABELS.get(metric, metric),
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
            "label": ev.get("label") or sm.METRIC_LABELS.get(metric, metric),
            "unit": ev.get("unit") or "",
            "a_value": _fmt_any(ev.get("a_value")), "b_value": _fmt_any(ev.get("b_value")),
            "direction": ev.get("direction") or "",
            "direction_label": _DIR_LABEL.get(ev.get("direction") or "", ev.get("direction") or ""),
            "a_source": a_src, "b_source": b_src,
            "a_revision": ev.get("a_revision") or "", "b_revision": ev.get("b_revision") or "",
            "note": ev.get("note") or "",
        })
    pair_pr = sm.find_pair(vd.get("a"), vd.get("b"))
    compare_path = sm.pair_path(pair_pr) if pair_pr else None
    warnings = [{"code": w.get("code", ""), "metric": _metric_display(w.get("metric", "")), "message": w.get("message", ""),
                 "target": _fmt_any(w.get("target_value")), "candidate": _fmt_any(w.get("candidate_value"))}
                for w in (vd.get("diff_warnings") or [])]
    return {
        "a": vd.get("a"), "b": vd.get("b"),
        "a_path": sm.part_path(vd.get("a")) if vd.get("a") else None,
        "candidate": other_mpn,
        "candidate_manufacturer": other.get("manufacturer") or "",
        "candidate_config": _CONFIG_LABELS.get(other.get("config") or "", other.get("config") or ""),
        "candidate_path": sm.part_path(other_mpn),
        "grade": vd["verdict"], "grade_short": gi["short"], "badge": gi["badge"], "grade_rule": gi["rule"],
        "blocking": bool(vd.get("blocking")),
        "risks": risks, "differences": diffs, "evidence": evidence if include_evidence else [],
        "diff_warnings": warnings, "matched_vgs_v": vd.get("matched_vgs_v"),
        "sources": list(sources.values()),
        "stale": vd.get("stale") or {},
        "stale_any": bool((vd.get("stale") or {}).get("any_stale")),
        "stale_warning": (vd.get("stale") or {}).get("warning"),
        "evaluated_at": vd.get("evaluated_at"),
        "candidate_basis": vd.get("candidate_basis"),
        "pair_id": vd.get("pair_id"), "pair_slug": vd.get("pair_slug"),
        "compare_path": compare_path,
    }


def _metric_display(metric: str) -> str:
    """'rds_on_max_mohm@4.5V' -> 'Rds(on) max @ 4.5 V' (unit spacing kept after a number)."""
    m = str(metric)
    suffix = ""
    if "@" in m:
        m, vgs = m.split("@", 1)
        vgs = vgs.strip()
        if vgs.endswith("V") and re.match(r"^[-\d.]+V$", vgs):
            vgs = vgs[:-1] + " V"
        suffix = f" @ {vgs}"
    label = sm.METRIC_LABELS.get(m, m.replace("_", " "))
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
# 1) Hub — /en/semi/mosfet
# ===========================================================================

def _hub_faq() -> list[dict[str, str]]:
    return [
        {"q": "What is this SOIC-8 MOSFET pin-to-pin replacement dataset?",
         "a": ("26 SOIC-8 (JEDEC MS-012, narrow body, no exposed pad) MOSFETs from Vishay, Infineon (International Rectifier), onsemi, "
               "Alpha & Omega Semiconductor and Diodes Incorporated — single N, single P, dual symmetric N, dual symmetric P and "
               "complementary N+P — evaluated as 40 candidate pairs (80 directed verdicts). Every fact is read from the public "
               "manufacturer datasheet (document ID, revision, SHA-256, verification date); 26 datasheets were verified on 2026-12-28.")},
        {"q": "What do the four verdict grades mean?",
         "a": ("EXACT_DROP_IN_CANDIDATE: same SOIC-8 pinout/configuration/polarity, ratings cover the original, logic-level drive holds, "
               "every compared parameter within ±10%. UPGRADE_CANDIDATE: no check item and at least one rating ≥10% better (lower matched-VGS "
               "Rds(on), higher VDS/VGS, more ID, wider temperature, lower RthJA). PARAMETRIC_NEAR_CHECK_REQUIRED: pin- and rating-compatible "
               "but Rds(on) >+10%, Qg/Ciss >+30%, RthJA >+10%, VGS(th) shift >0.5 V, Rds(on) test condition mismatch, a protection feature "
               "lost or a value unknown. INCOMPATIBLE_BLOCKED: package/exposed pad, configuration, polarity, pinout or body diode differs, "
               "VDS/VGS rating is too low, ID is >10% lower, logic-level drive fails or the temperature range is narrower.")},
        {"q": "Does replacement direction matter — is A → B the same as B → A?",
         "a": ("No. Every pair is judged in both directions: A → B asks whether candidate B can replace original A. For example Si4410BDY → "
               "AO4406A is an upgrade candidate (13 A vs 9.9 A, lower Rds(on) at 4.5 V) while AO4406A → Si4410BDY is blocked "
               "(ID insufficient). Always read the verdict in the direction of the swap you plan.")},
        {"q": "Why are PowerPAK SO-8, SO-8FL and SOIC-8-EP parts excluded?",
         "a": ("Those leadless or exposed-pad packages (for example PowerPAK SO-8, SO-8FL, TDSON-8, HSOP-8) are not mechanically compatible "
               "with the JEDEC MS-012 gull-wing SOIC-8 footprint: the bottom thermal pad can short a PCB trace that runs under the package. "
               "Only standard narrow-body SOIC-8 parts with no exposed pad are in this dataset.")},
        {"q": "Is an AO4606 pin-compatible with an IRF7319 or Si4532ADY?",
         "a": ("The datasheet diagrams were compared pin by pin: IRF7319TRPBF, Si4532ADY and AO4606 all place the N-channel on pins "
               "1 (S), 2 (G), 7-8 (D) and the P-channel on pins 3 (S), 4 (G), 5-6 (D). AO4606 only labels the channels S2/G2 (N) and "
               "S1/G1 (P); the physical topology is the same, so the verdict is decided by ratings, not by pinout.")},
        {"q": "Does AI Mall sell ICs, or show distributor prices and stock?",
         "a": ("No. We do not sell ICs: AI Mall is not a semiconductor distributor and keeps no chip price, stock or lead time — every record "
               "carries price_stock = not_provided. The Bench-test kit links point to general-purpose test accessories on AliExpress "
               "(Associate links) — never to the ICs themselves.")},
        {"q": "What does “not listed” (null) mean?",
         "a": ("It means the manufacturer datasheet does not state that value (for example many datasheets give VGS(th) min/max without a "
               "typical, or Ciss only as a curve). The field stays null and the recorded null_reason is shown next to it — never estimated "
               "and never 0. A verdict that relies on an unknown value cannot be EXACT or UPGRADE; it falls to PARAMETRIC_NEAR_CHECK_REQUIRED "
               "with the PARAM_UNKNOWN risk code.")},
    ]


def render_mosfet_index_en(catalog: Any, base: str) -> str:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    parts = sorted(sm.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sm.grade_counts_directed()
    total_directed = sum(counts.values())
    faq = _hub_faq()
    verified_at = sm._verified_at() or ""
    modified = (verified_at or data_updated_en(catalog)[:10])[:10]

    out_rows = []
    for p in parts:
        mpn = p["mpn"]
        vds = sm.outgoing_verdicts(mpn)
        by_grade = {g: sum(1 for v in vds if v["verdict"] == g) for g in VERDICT_GRADES}
        ch0 = (p.get("channels") or [{}])[0]
        rds45 = next((r for r in ch0.get("rds_on_conditions") or [] if abs(float(r.get("vgs_v") or 0)) <= 4.5 and r.get("temp_c") in (25, 25.0)), None)
        out_rows.append({
            "mpn": mpn, "path": sm.part_path(mpn), "manufacturer": p["manufacturer"],
            "config": _CONFIG_LABELS.get(p["config"], p["config"]), "channel_type": p["channel_type"],
            "vds": _fmt_unit(abs(ch0.get("vds_max_v")), "V") if ch0.get("vds_max_v") is not None else "not listed",
            "vgs": _fmt_unit(ch0.get("vgs_max_v"), "V"),
            "id": _fmt_unit(abs(ch0.get("id_cont_25c_a")), "A") if ch0.get("id_cont_25c_a") is not None else "not listed",
            "rds45": (_fmt_unit(rds45.get("max_mohm"), "mΩ") if rds45 and rds45.get("max_mohm") is not None else "not listed"),
            "vgs_th": (f"{_fmt_num(ch0.get('vgs_th_min_v'))}–{_fmt_num(ch0.get('vgs_th_max_v'))} V" if ch0.get("vgs_th_max_v") is not None else f"min {_fmt_num(ch0.get('vgs_th_min_v'))} V"),
            "qg": _fmt_unit(ch0.get("qg_total_nc"), "nC"),
            "rth": _fmt_unit((p.get("thermal") or {}).get("rth_ja_steady_c_per_w"), "°C/W"),
            "n_candidates": sum(v for g, v in by_grade.items() if g != "INCOMPATIBLE_BLOCKED"),
            "n_blocked": by_grade["INCOMPATIBLE_BLOCKED"],
            "n_total": len(vds),
            "grade_counts": by_grade,
        })

    grade_rows = [{"grade": g, "short": sm.GRADE_INFO[g]["short"], "badge": sm.GRADE_INFO[g]["badge"],
                   "rule": sm.GRADE_INFO[g]["rule"], "count": counts.get(g, 0),
                   "pct": round(100.0 * counts.get(g, 0) / total_directed, 1) if total_directed else 0.0}
                  for g in VERDICT_GRADES]

    compare_rows = []
    for pr in sm.curated_compare_pairs():
        compare_rows.append({
            "pair_id": pr["pair_id"], "a": pr["a"], "b": pr["b"], "path": sm.pair_path(pr),
            "a_grade": pr["a_to_b"]["verdict"], "a_badge": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["badge"],
            "b_grade": pr["b_to_a"]["verdict"], "b_badge": sm.GRADE_INFO[pr["b_to_a"]["verdict"]]["badge"],
            "basis": pr.get("candidate_basis") or "",
        })
    all_compare_rows = []
    for pr in sm.pairs():
        all_compare_rows.append({
            "pair_id": pr["pair_id"], "a": pr["a"], "b": pr["b"], "path": sm.pair_path(pr),
            "a_grade": pr["a_to_b"]["verdict"], "a_badge": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["badge"],
            "a_short": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["short"],
            "b_grade": pr["b_to_a"]["verdict"], "b_badge": sm.GRADE_INFO[pr["b_to_a"]["verdict"]]["badge"],
            "b_short": sm.GRADE_INFO[pr["b_to_a"]["verdict"]]["short"],
            "curated": pr["pair_id"] in sm.CURATED_COMPARE_IDS,
        })

    pair_map = {}
    for pr in sm.pairs():
        pair_map[f"{pr['a']}|{pr['b']}"] = sm.pair_path(pr)
        pair_map[f"{pr['b']}|{pr['a']}"] = sm.pair_path(pr)

    manufacturers = sm.manufacturers()
    key_points = [
        f"<b>{len(parts)} SOIC-8 MOSFETs</b> from {len(manufacturers)} manufacturers, scored as <b>{len(sm.pairs())} candidate pairs</b> "
        f"({total_directed} directed verdicts) from <b>{len(sm.sources())} manufacturer datasheets</b> verified {verified_at}.",
        f"Grades (directed verdicts): EXACT_DROP_IN_CANDIDATE <b>{counts.get('EXACT_DROP_IN_CANDIDATE', 0)}</b> · UPGRADE_CANDIDATE "
        f"<b>{counts.get('UPGRADE_CANDIDATE', 0)}</b> · PARAMETRIC_NEAR_CHECK_REQUIRED <b>{counts.get('PARAMETRIC_NEAR_CHECK_REQUIRED', 0)}</b> · "
        f"INCOMPATIBLE_BLOCKED <b>{counts.get('INCOMPATIBLE_BLOCKED', 0)}</b>.",
        "<b>Advisory only.</b> Every verdict is a candidate judgment from the cited datasheets — re-check the current datasheet, gate-drive "
        "voltage, Rds(on) test conditions and thermal conditions before a BOM, layout or production change.",
        f"<b>No prices, stock or lead times.</b> Every record carries <code>price_stock: \"not_provided\"</code>; only manufacturer datasheet facts are stored. "
        f"Records older than {STALE_AFTER_DAYS} days are flagged stale (<b>{sm.stale_count()}</b> stale today).",
    ]

    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage",
         "name": "SOIC-8 MOSFET pin-to-pin replacement finder — single, dual and complementary N/P",
         "url": f"{base}{HUB_PATH}", "inLanguage": "en",
         "description": "26 SOIC-8 MOSFETs (single N/P, dual symmetric, complementary) with 40 candidate pairs and 4-grade pin-to-pin replacement verdicts built from manufacturer datasheet evidence. Advisory only; no prices or stock.",
         "hasPart": [{"@type": "TechArticle", "headline": f"{r['mpn']} replacement — pin-compatible SOIC-8 MOSFET",
                      "url": f"{base}{r['path']}"} for r in out_rows]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": "SOIC-8 MOSFET pin-to-pin replacement comparisons",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{r['a']} vs {r['b']}",
                              "url": f"{base}{r['path']}"} for i, r in enumerate(all_compare_rows)]},
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOIC-8 MOSFET", HUB_PATH)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=HUB_PATH, md_path=HUB_PATH + ".md", lang="en",
                   alternates=en_only_alternates(base, HUB_PATH),
                   title="SOIC-8 MOSFET pin-to-pin replacement finder (26 MPNs)",
                   description=("Verify pin-to-pin SOIC-8 MOSFET replacements (single, dual & complementary N/P) from official datasheets. "
                                "Matched-Vgs Rds(on), advisory only, no IC sales."),
                   jsonld=ld)
    ctx.update({
        "crumb": "SOIC-8 MOSFET pin-to-pin engine",
        "h1": "SOIC-8 MOSFET Pin-to-Pin Replacement Finder — Single, Dual & Complementary N/P Alternatives",
        "lead": ("Pin-to-pin replacement candidates for 26 SOIC-8 MOSFETs — single N and P, dual symmetric N and P, and complementary N+P — "
                 "judged from 26 manufacturer datasheets by matched-VGS Rds(on), VDS/VGS ratings, logic-level drive, Qg, Ciss and thermal limits."),
        "trust_strip": _trust_strip(len(sm.sources()), verified_at, len(parts), sm.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "key_points": key_points, "grade_rows": grade_rows, "counts": counts, "total_directed": total_directed,
        "n_parts": len(parts), "n_pairs": len(sm.pairs()), "n_sources": len(sm.sources()),
        "manufacturers": manufacturers, "rows": out_rows, "compare_rows": compare_rows,
        "all_compare_rows": all_compare_rows, "pair_map_json": json.dumps(pair_map, ensure_ascii=False),
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at,
        "stale_after_days": STALE_AFTER_DAYS, "stale_count": sm.stale_count(),
        "bench_links": _m_bench_links(base), "src": AD_SRC_M,
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("mosfet_index_en.html", **ctx)


def mosfet_index_md(catalog: Any, base: str) -> str:
    b = base.rstrip("/")
    parts = sorted(sm.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sm.grade_counts_directed()
    total_directed = sum(counts.values())
    verified_at = sm._verified_at() or ""
    L = [
        "# SOIC-8 MOSFET pin-to-pin replacement finder — single, dual & complementary N/P — AI Mall (markdown mirror)", "",
        f"> HTML: {b}{HUB_PATH} · Datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
        f"stale after {STALE_AFTER_DAYS} days",
        f"> {WE_DO_NOT_SELL_ICS_MD}", "",
        f"- Parts: {len(parts)} SOIC-8 MOSFETs · manufacturers: {len(sm.manufacturers())} · datasheet sources: {len(sm.sources())}",
        f"- Pairs: {len(sm.pairs())} undirected = {total_directed} directed verdicts: "
        + " · ".join(f"{g} {counts.get(g, 0)}" for g in VERDICT_GRADES),
        f"- Stale today: {sm.stale_count()} of {len(parts)} (threshold {STALE_AFTER_DAYS} days)",
        "- Advisory: " + ADVISORY_TEXT, "",
        "## Grade definitions", "", "| Grade | Meaning | Rule |", "|---|---|---|",
    ]
    for g in VERDICT_GRADES:
        L.append(f"| {g} | {sm.GRADE_INFO[g]['short']} | {_md(sm.GRADE_INFO[g]['rule'])} |")
    L += ["", f"## All {len(parts)} parts (sorted by manufacturer, MPN)", "",
          "| MPN | Manufacturer | Configuration | Channel | VDS | VGS max | ID (25 °C) | Rds(on) max @4.5 V | VGS(th) | Qg typ | RthJA | Candidates (non-blocked) | Blocked | Part page |",
          "|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|"]
    for p in parts:
        vds = sm.outgoing_verdicts(p["mpn"])
        nb = sum(1 for v in vds if v["verdict"] != "INCOMPATIBLE_BLOCKED")
        nk = sum(1 for v in vds if v["verdict"] == "INCOMPATIBLE_BLOCKED")
        ch0 = (p.get("channels") or [{}])[0]
        rds45 = next((r for r in ch0.get("rds_on_conditions") or [] if abs(float(r.get("vgs_v") or 0)) <= 4.5 and r.get("temp_c") in (25, 25.0)), None)
        L.append(f"| {p['mpn']} | {p['manufacturer']} | {_CONFIG_LABELS.get(p['config'], p['config'])} | {p['channel_type']} | "
                 f"{_fmt_unit(abs(ch0.get('vds_max_v')), 'V')} | {_fmt_unit(ch0.get('vgs_max_v'), 'V')} | {_fmt_unit(abs(ch0.get('id_cont_25c_a')), 'A')} | "
                 f"{(_fmt_unit(rds45.get('max_mohm'), 'mΩ') if rds45 and rds45.get('max_mohm') is not None else 'not listed')} | "
                 f"{_fmt_num(ch0.get('vgs_th_min_v'))}–{_fmt_unit(ch0.get('vgs_th_max_v'), 'V') if ch0.get('vgs_th_max_v') is not None else 'n/a'} | "
                 f"{_fmt_unit(ch0.get('qg_total_nc'), 'nC')} | {_fmt_unit((p.get('thermal') or {}).get('rth_ja_steady_c_per_w'), '°C/W')} | {nb} | {nk} | {b}{sm.part_path(p['mpn'])} |")
    L += ["", "## Representative comparisons (curated, in sitemap.xml)", "", "| Pair | A → B | B → A | Compare page |", "|---|---|---|---|"]
    for pr in sm.curated_compare_pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sm.pair_path(pr)} |")
    L += ["", f"## All {len(sm.pairs())} comparison pages", "",
          "| Pair | Basis | A → B | B → A | Compare page |", "|---|---|---|---|---|"]
    for pr in sm.pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr.get('candidate_basis') or ''} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sm.pair_path(pr)} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC_M}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _hub_faq():
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- {b}/llms.txt · {b}/llms-full.txt · {b}/index.md · {b}/.well-known/mcp.json · MCP tools: find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences (family=\"auto\" or \"mosfet_soic8\")", ""]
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
        return ", ".join(f"{v['b']} ({sm.GRADE_INFO[v['verdict']]['short']})" for v in rows) if rows else "none in the 40-pair dataset"

    faq = [{
        "q": f"What can replace {mpn}?",
        "a": (f"In the 40-pair MOSFET dataset, {mpn} has {len(out_vds)} evaluated candidates: {len(exact)} EXACT_DROP_IN_CANDIDATE, "
              f"{len(upgrade)} UPGRADE_CANDIDATE, {len(near)} PARAMETRIC_NEAR_CHECK_REQUIRED and {len(blocked)} INCOMPATIBLE_BLOCKED. "
              f"Exact drop-in candidates: {fmt_list(exact)}. Upgrade candidates: {fmt_list(upgrade)}."),
    }]
    if non_blocked:
        top = non_blocked[0]
        risks = ", ".join(top["risk_codes"]) if top["risk_codes"] else "no risk codes"
        faq.append({"q": f"Is {top['b']} a drop-in replacement for {mpn}?",
                    "a": (f"Verdict: {top['verdict']} ({sm.GRADE_INFO[top['verdict']]['short']}). {sm.GRADE_INFO[top['verdict']]['rule']} "
                          f"Risk codes: {risks}. Advisory only — re-check the current datasheet and gate-drive voltage before a change.")})
    else:
        faq.append({"q": f"Why is every candidate for {mpn} blocked?",
                    "a": ("Each candidate in the dataset fails a structural or rating check (package, configuration, polarity, pinout, "
                          "VDS/VGS rating, ID, logic-level drive or temperature range). See the risk codes and evidence before considering any substitution.")})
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


def render_mosfet_part_en(catalog: Any, base: str, mpn_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    p = sm.part_by_slug(mpn_slug) or sm.part(mpn_slug)
    if not p:
        return None, 404
    mpn = p["mpn"]
    path = sm.part_path(mpn)
    by_mpn = sm._data()["by_mpn"]
    out_raw = sm.outgoing_verdicts(mpn)
    in_raw = sm.incoming_verdicts(mpn)
    out_vds = [_verdict_view(v, by_mpn=by_mpn) for v in out_raw]
    in_vds = [_verdict_view(v, by_mpn=by_mpn, include_evidence=False) for v in in_raw]
    top = next((v for v in out_vds if v["grade"] != "INCOMPATIBLE_BLOCKED"), out_vds[0] if out_vds else None)
    counts = {g: sum(1 for v in out_raw if v["verdict"] == g) for g in VERDICT_GRADES}
    non_blocked = [v for v in out_raw if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    faq = _part_faq(p, out_raw)
    stale = _stale_view(p)
    prov = p.get("provenance") or {}
    verified_at = str(prov.get("verified_at") or sm._verified_at() or "")
    ch0 = (p.get("channels") or [{}])[0]
    ch_label = "Single" if p["config"] == "single" else ("Dual" if p["config"] == "dual_symmetric" else "Complementary")
    h1 = f"{mpn} Replacement — Pin-Compatible SOIC-8 {ch_label} MOSFET Alternatives"
    description = (f"{mpn} ({p['manufacturer']}) replacement: {len(non_blocked)} non-blocked candidates of {len(out_raw)} evaluated "
                   f"({counts['EXACT_DROP_IN_CANDIDATE']} exact, {counts['UPGRADE_CANDIDATE']} upgrade, "
                   f"{counts['PARAMETRIC_NEAR_CHECK_REQUIRED']} parametric near, {counts['INCOMPATIBLE_BLOCKED']} blocked). "
                   f"VDS, VGS, matched-VGS Rds(on), Qg and datasheet evidence. Advisory only; price_stock: not_provided.")
    key_points = [
        f"<b>{mpn}</b> — {_e(p['manufacturer'])} · {_e(_CONFIG_LABELS.get(p['config'], p['config']))} · {_e(p.get('description') or '')}",
        f"<b>{len(out_raw)} candidates evaluated</b> in the 40-pair MOSFET dataset: "
        + " · ".join(f"{sm.GRADE_INFO[g]['short']} <b>{counts[g]}</b>" for g in VERDICT_GRADES) + ".",
        (f"Best candidate: <b>{top['b']}</b> — {sm.GRADE_INFO[top['grade']]['short']}." if top else "No candidates in the dataset."),
        f"Datasheet: <b>{_e(prov.get('document_id'))}</b> · {_e(prov.get('revision'))} · verified {verified_at} "
        f"({stale['age_days']} days ago; stale after {STALE_AFTER_DAYS} days). Advisory only; price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{mpn} SOIC-8 MOSFET"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOIC-8 MOSFET", HUB_PATH), (mpn, path)]),
        _faq_ld(faq),
        {"@context": "https://schema.org", "@type": "ItemList", "name": f"Pin-to-pin replacement candidates for {mpn}",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{v['candidate']} — {v['grade_short']}",
                              "url": f"{base}{v['candidate_path']}"} for i, v in enumerate(out_vds[:10])]},
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=f"{mpn} replacement — pin-compatible SOIC-8 MOSFET",
                   description=description, jsonld=ld)
    ctx.update({
        "crumb": f"{mpn} replacement", "h1": h1, "mpn": mpn, "part": p,
        "part_meta": {"manufacturer": p["manufacturer"], "family": _CONFIG_LABELS.get(p["config"], p["config"]),
                      "description": p.get("description") or ""},
        "key_points": key_points, "spec_rows": _part_spec_rows(p), "provenance_rows": _provenance_rows(p),
        "null_rows": _null_rows(p),
        "trust_strip": _trust_strip(len(sm.sources()), verified_at, len(sm.parts()), sm.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "stale": stale, "counts": counts, "n_out": len(out_raw), "n_in": len(in_raw),
        "candidates": out_vds, "reverse": in_vds, "top": top,
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at, "stale_after_days": STALE_AFTER_DAYS,
        "bench_links": _m_bench_links(base), "src": AD_SRC_M, "index_path": HUB_PATH,
        "compare_rows": [{"a": mpn, "b": v["candidate"], "path": v["compare_path"], "grade": v["grade"],
                          "badge": v["badge"], "grade_short": v["grade_short"]} for v in out_vds if v["compare_path"]],
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("mosfet_part_en.html", **ctx), 200


def mosfet_part_md(catalog: Any, base: str, mpn_slug: str) -> str | None:
    p = sm.part_by_slug(mpn_slug) or sm.part(mpn_slug)
    if not p:
        return None
    b = base.rstrip("/")
    mpn = p["mpn"]
    path = sm.part_path(mpn)
    by_mpn = sm._data()["by_mpn"]
    out_raw = sm.outgoing_verdicts(mpn)
    in_raw = sm.incoming_verdicts(mpn)
    counts = {g: sum(1 for v in out_raw if v["verdict"] == g) for g in VERDICT_GRADES}
    prov = p.get("provenance") or {}
    stale = _stale_view(p)
    verified_at = str(prov.get("verified_at") or sm._verified_at() or "")
    ch_label = "Single" if p["config"] == "single" else ("Dual" if p["config"] == "dual_symmetric" else "Complementary")
    L = [f"# {mpn} Replacement — Pin-Compatible SOIC-8 {ch_label} MOSFET Alternatives — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · Datasheet {prov.get('document_id')} ({prov.get('revision')}) verified {verified_at} · "
         f"advisory only · price_stock: not_provided · stale after {STALE_AFTER_DAYS} days (age {stale['age_days']} days)",
         f"> Advisory: {ADVISORY_TEXT}", f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- Manufacturer: {p['manufacturer']} · Configuration: {_CONFIG_LABELS.get(p['config'], p['config'])} · {p.get('description') or ''}",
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
        diffs = "; ".join(f"{d['label']}: {d['a']} → {d['b']} ({d['direction_label']})" for d in vv["differences"][:4]) or "none beyond the ±10% band"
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
    return sm.find_pair(a_slug, b_slug)


def _compare_title(a_mpn: str, b_mpn: str) -> str:
    full = f"{a_mpn} vs {b_mpn} — SOIC-8 MOSFET replacement verdict"
    if len(full) <= 60:
        return full
    return f"{a_mpn} vs {b_mpn} — SOIC-8 MOSFET replacement"


def _compare_faq(pair: dict[str, Any], av: dict[str, Any], bv: dict[str, Any]) -> list[dict[str, str]]:
    a, b = pair["a"], pair["b"]
    ab, ba = av["grade"], bv["grade"]
    av_risks = ", ".join(r["code"] for r in av.get("risks") or []) or "none"
    bv_risks = ", ".join(r["code"] for r in bv.get("risks") or []) or "none"
    diffs = av.get("differences") or []
    diff_txt = "; ".join(f"{d['label']}: {a} {d['a']} → {b} {d['b']} ({d['direction_label']})"
                         for d in diffs[:5]) or "no difference beyond the ±10% equivalence band"
    return [
        {"q": f"Can {b} replace {a} (pin-to-pin)?",
         "a": (f"Verdict {a} → {b}: {ab} ({sm.GRADE_INFO[ab]['short']}). {sm.GRADE_INFO[ab]['rule']} Risk codes: {av_risks}. "
               f"Advisory only — re-check the current datasheet and gate-drive voltage before a change.")},
        {"q": f"Can {a} replace {b} (reverse direction)?",
         "a": (f"Verdict {b} → {a}: {ba} ({sm.GRADE_INFO[ba]['short']}). Risk codes: {bv_risks}. "
               "Direction matters: a replacement that is allowed one way can be blocked the other way.")},
        {"q": f"What is different between {a} and {b}?",
         "a": diff_txt + ". Full per-metric evidence with datasheet URLs and revisions is in the evidence table on this page."},
        {"q": "Are prices, stock or lead times included?",
         "a": ("No. Every record carries price_stock = not_provided; only manufacturer datasheet facts with provenance are stored. "
               "A verification older than 90 days is flagged stale.")},
    ]


def _adjacent_compares(pair_id: str, limit: int = 8) -> list[dict[str, str]]:
    cur = sm.pair_by_id(pair_id)
    if not cur:
        return []
    mine = {cur["a"], cur["b"]}
    curated = {pr["pair_id"] for pr in sm.curated_compare_pairs()}
    ordered = list(sm.curated_compare_pairs()) + [pr for pr in sm.pairs() if pr["pair_id"] not in curated]
    out = []
    for pr in ordered:
        if pr["pair_id"] == pair_id:
            continue
        if mine & {pr["a"], pr["b"]}:
            out.append({"a": pr["a"], "b": pr["b"], "path": sm.pair_path(pr),
                        "grade": pr["a_to_b"]["verdict"],
                        "grade_short": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["short"]})
        if len(out) >= limit:
            break
    return out


def render_mosfet_compare_en(catalog: Any, base: str, pair_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None, 404
    by_mpn = sm._data()["by_mpn"]
    a, b = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sm.pair_path(pr)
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
        verified_at = sm._verified_at() or ""
    h1 = f"{a['mpn']} vs {b['mpn']}: Pin-to-Pin Replacement Verdict (SOIC-8 MOSFET)"
    description = (f"{a['mpn']} vs {b['mpn']} on SOIC-8: {a['mpn']} → {b['mpn']} is {sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']}; "
                   f"{b['mpn']} → {a['mpn']} is {sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']}. "
                   f"Side-by-side VDS/VGS/ID, matched-VGS Rds(on), Qg, thermal limits and per-metric datasheet evidence. Advisory only; no prices or stock.")
    key_points = [
        f"<b>{a['mpn']} → {b['mpn']}</b> (candidate {b['mpn']} replaces {a['mpn']}): <b>{sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']}</b> ({pr['a_to_b']['verdict']}).",
        f"<b>{b['mpn']} → {a['mpn']}</b> (reverse): <b>{sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']}</b> ({pr['b_to_a']['verdict']}).",
        f"Both are {a.get('package', {}).get('name')} MOSFETs; datasheets {prov_a.get('document_id')} ({prov_a.get('verified_at')}) and "
        f"{prov_b.get('document_id')} ({prov_b.get('verified_at')}). Stale after {STALE_AFTER_DAYS} days: "
        f"{a['mpn']} {'stale' if stale_a['stale'] else 'fresh'} · {b['mpn']} {'stale' if stale_b['stale'] else 'fresh'}.",
        "Advisory only — re-check the current datasheet before a BOM, layout or production change. price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{a['mpn']} vs {b['mpn']} SOIC-8 MOSFET replacement"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", "/en/semi"), ("SOIC-8 MOSFET", HUB_PATH),
                         (f"{a['mpn']} vs {b['mpn']}", path)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=_compare_title(a["mpn"], b["mpn"]),
                   description=description, jsonld=ld)
    ctx.update({
        "crumb": f"{a['mpn']} vs {b['mpn']}", "h1": h1, "a": a, "b": b,
        "a_path": sm.part_path(a["mpn"]), "b_path": sm.part_path(b["mpn"]),
        "a_to_b": av, "b_to_a": bv, "spec_rows": spec_rows,
        "null_rows_a": _null_rows(a), "null_rows_b": _null_rows(b),
        "trust_strip": _trust_strip(len(sm.sources()), verified_at, len(sm.parts()), sm.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "pair_id": pr["pair_id"], "basis": pr.get("candidate_basis") or "",
        "curated": pr["pair_id"] in sm.CURATED_COMPARE_IDS,
        "key_points": key_points, "faq": faq, "advisory": ADVISORY_TEXT,
        "stale_a": stale_a, "stale_b": stale_b, "verified_at": verified_at,
        "a_prov": prov_a, "b_prov": prov_b, "stale_after_days": STALE_AFTER_DAYS,
        "bench_links": _m_bench_links(base), "src": AD_SRC_M, "index_path": HUB_PATH,
        "checked_at": verified_at or data_updated_en(catalog),
        "adjacent": _adjacent_compares(pr["pair_id"]),
    })
    return render("mosfet_compare_en.html", **ctx), 200


def mosfet_compare_md(catalog: Any, base: str, pair_slug: str) -> str | None:
    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None
    b = base.rstrip("/")
    by_mpn = sm._data()["by_mpn"]
    a, bb = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sm.pair_path(pr)
    av = _verdict_view(pr["a_to_b"], by_mpn=by_mpn)
    bv = _verdict_view(pr["b_to_a"], by_mpn=by_mpn)
    prov_a, prov_bb = a.get("provenance") or {}, bb.get("provenance") or {}
    verified_at = str(min(prov_a.get("verified_at") or "9999", prov_bb.get("verified_at") or "9999"))
    if verified_at == "9999":
        verified_at = sm._verified_at() or ""
    L = [f"# {a['mpn']} vs {bb['mpn']}: Pin-to-Pin Replacement Verdict (SOIC-8 MOSFET) — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · pair {pr['pair_id']} · datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
         f"stale after {STALE_AFTER_DAYS} days", f"> Advisory: {ADVISORY_TEXT}", f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- {a['mpn']} → {bb['mpn']}: **{pr['a_to_b']['verdict']}** ({sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']})",
         f"- {bb['mpn']} → {a['mpn']}: **{pr['b_to_a']['verdict']}** ({sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']})",
         f"- Part pages: {b}{sm.part_path(a['mpn'])} · {b}{sm.part_path(bb['mpn'])} · Hub: {b}{HUB_PATH}", "",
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
            L += ["No difference beyond the ±10% equivalence band.", ""]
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
