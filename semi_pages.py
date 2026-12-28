"""v0.13.1 — Semiconductor pin-to-pin replacement pages on AI Mall (/en/semi/...).

Routes (all English-only, hreflang en + x-default, each with a .md mirror):

  /en/semi                         — index of 50 SOIC-8 dual op-amp MPNs + quick comparator
  /en/semi/{mpn}                   — part page: replacement candidates, 4-grade verdicts, datasheet evidence
  /en/semi/compare/{a}-vs-{b}      — side-by-side comparison of a curated pair (both directions)

Data comes from `semi_mcp` (50 MPNs · 100 pairs = 200 directed verdicts · 34 manufacturer
datasheets, verified 2026-12-28). Prices and stock are NOT stored (`price_stock: "not_provided"`),
every verdict is advisory only, and a datasheet verification older than 90 days is flagged stale.
Every HTML page carries AdSense (ca-pub-4753942266685279), a "Bench-test" AliExpress Associate
box (Tracking ID ai_mall, existing keyword links) and the English affiliate disclosure.

v0.13.1 (G-36 P0): the Bench-test box keeps only bench-relevant AliExpress links (bench-specific
keywords when registered, otherwise the 2 general-purpose kit links usb-c-100w-cable and
gan-65w-charger); every page carries a "We do not sell ICs" notice, a trust strip, an advisory
card, readable null_reason text, search-intent title/H1/meta templates and added FAQ items
(replacement direction, ROHM SOP8 vs SOP-J8, price_stock, null values).
"""

from __future__ import annotations

import html
import json
from typing import Any

import semi_mcp as sm
from engine import aliexpress_go_url, aliexpress_link_for
from semi_pin2pin.schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES

SEMI_INDEX_PATH = "/en/semi"
AD_SRC = "en_semi"
# v0.13.1 (G-36): only bench-relevant links. Bench-specific keywords appear when Muse registers
# them in data/affiliate_links.json; until then the 2 general-purpose kit links are shown.
BENCH_KEYS: tuple[tuple[str, str], ...] = (
    ("soic8-test-clip", "SOIC-8 test clip"),
    ("sop8-dip8-adapter", "SOP8 to DIP-8 adapter board"),
    ("breadboard", "Solderless breadboard"),
    ("usb-c-100w-cable", "USB-C 100 W cable (test lead)"),
    ("gan-65w-charger", "65 W USB-C PD bench charger"),
)

# Short public statement used on every semiconductor page (G-36 P0).
WE_DO_NOT_SELL_ICS_HTML: str = (
    "<b>We do not sell ICs.</b> AI Mall is not a semiconductor distributor or store and keeps no chip prices, "
    "stock or lead times (<code>price_stock: \"not_provided\"</code> on every record). The Bench-test kit links "
    "point to general-purpose test accessories on AliExpress (Associate links) — never to the ICs themselves."
)
WE_DO_NOT_SELL_ICS_MD: str = (
    "We do not sell ICs. AI Mall is not a semiconductor distributor and keeps no chip prices, stock or lead times "
    "(price_stock: \"not_provided\" on every record). Bench-test kit links point to general-purpose test "
    "accessories on AliExpress (Associate links), never to the ICs themselves."
)

# null_reason field key -> human label (for the readable null block on part / compare pages)
_NULL_FIELD_LABELS: dict[str, str] = {
    "gbw_mhz": "Gain-bandwidth product",
    "slew_rate_v_per_us": "Slew rate",
    "vos_max_mv": "Input offset voltage (max)",
    "ib_typ_na": "Input bias current (typ)",
    "ib_max_na": "Input bias current (max)",
    "iq_per_amp_ua": "Quiescent current per amplifier",
    "supply_min_v": "Supply voltage range (min)",
    "supply_max_v": "Supply voltage range (max)",
    "temp_min_c": "Operating temperature range (min)",
    "temp_max_c": "Operating temperature range (max)",
    "rail_to_rail_input": "Rail-to-rail input",
    "rail_to_rail_output": "Rail-to-rail output",
    "unity_gain_stable": "Unity-gain stable",
    "sha256": "Datasheet PDF SHA-256",
}

_DIR_LABEL = {
    "equivalent": "equivalent",
    "b_better": "B better",
    "b_worse": "B worse",
    "incompatible": "incompatible",
    "different": "different",
    "unknown": "unknown",
}


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _md(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


# ---------------------------------------------------------------------------
# Value formatting (datasheet facts)
# ---------------------------------------------------------------------------

def _fmt_num(v: Any, digits: int | None = None) -> str:
    if v is None:
        return "not listed"
    f = float(v)
    if digits is None:
        if f == int(f):
            return f"{int(f):,}"
        return f"{f:,.2f}".rstrip("0").rstrip(".")
    return f"{f:,.{digits}f}"


def _fmt_unit(v: Any, unit: str, digits: int | None = None) -> str:
    if v is None:
        return "not listed"
    return f"{_fmt_num(v, digits)} {unit}"


def _fmt_bool(v: Any) -> str:
    if v is True:
        return "Yes"
    if v is False:
        return "No"
    return "not listed"


def _fmt_supply(p: dict[str, Any]) -> str:
    lo, hi = p.get("supply_min_v"), p.get("supply_max_v")
    if lo is None or hi is None:
        return "not listed"
    return f"{_fmt_num(lo)}–{_fmt_num(hi)} V"


def _fmt_temp(p: dict[str, Any]) -> str:
    lo, hi = p.get("temp_min_c"), p.get("temp_max_c")
    if lo is None or hi is None:
        return "not listed"
    return f"{_fmt_num(lo)} to {_fmt_num(hi)} °C"


def _fmt_ib(p: dict[str, Any]) -> str:
    typ, mx = p.get("ib_typ_na"), p.get("ib_max_na")
    t = _fmt_unit(typ, "nA") if typ is not None else "not listed"
    m = _fmt_unit(mx, "nA") if mx is not None else "not listed"
    return f"typ {t} · max {m}"


def _fmt_pinout(p: dict[str, Any]) -> str:
    pin = p.get("pinout") or {}
    return " · ".join(f"{k} {pin[k]}" for k in sorted(pin, key=lambda x: int(x)))


def _fmt_any(value: Any) -> str:
    if value is None:
        return "not listed"
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    if isinstance(value, float):
        return _fmt_num(value)
    return str(value)


# ---------------------------------------------------------------------------
# Shared view helpers
# ---------------------------------------------------------------------------

def _bench_links(base: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            out.append({"key": key, "label": label, "url": aliexpress_go_url(base, key, AD_SRC)})
    return out


def _stale_view(p: dict[str, Any]) -> dict[str, Any]:
    info = sm._schema.stale_info(p)
    return {"verified_at": info["verified_at"], "age_days": info["age_days"],
            "stale": info["stale"], "threshold_days": info["threshold_days"]}


def _null_reason(p: dict[str, Any], field: str) -> str:
    """Recorded null_reason text for a null field ('' when none). v0.13.1 (G-36) readability."""
    nr = p.get("null_reason") or {}
    v = nr.get(field)
    return str(v).strip() if v else ""


def _null_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    """Human-readable list of every null field of a part with its recorded null_reason."""
    out: list[dict[str, str]] = []
    for f, reason in (p.get("null_reason") or {}).items():
        out.append({"field": f, "label": _NULL_FIELD_LABELS.get(f, f), "reason": str(reason).strip()})
    return out


def _trust_strip(sources_count: int, verified_at: str, parts_count: int, stale_count: int) -> list[dict[str, str]]:
    """Trust Strip (G-36 P0) — 5 signals shown on every /en/semi page."""
    return [
        {"icon": "📄", "title": "Datasheet-verified",
         "text": f"{sources_count} manufacturer datasheets · document ID, revision, SHA-256 (when computable) and verified date"},
        {"icon": "🔗", "title": "Evidence per metric",
         "text": "Every compared value links to the datasheet URL and revision on both sides"},
        {"icon": "⚠️", "title": "Advisory only",
         "text": "Not a drop-in guarantee — re-check the datasheet and circuit before a BOM or layout change"},
        {"icon": "🚫", "title": "We do not sell ICs",
         "text": "No chip prices, stock or lead times — price_stock: not_provided on every record"},
        {"icon": "⏳", "title": f"{STALE_AFTER_DAYS}-day freshness",
         "text": f"Verified {verified_at} · {stale_count} of {parts_count} stale today · stale after {STALE_AFTER_DAYS} days"},
    ]


def _part_spec_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    prov = p.get("provenance") or {}

    def row(label: str, value: Any, field: str | None = None, note: str = "") -> dict[str, str]:
        if field and p.get(field) is None and not note:
            note = _null_reason(p, field)
        return {"label": label, "value": value, "note": note, "is_null": "1" if note else ""}

    ib_note = ""
    for f in ("ib_typ_na", "ib_max_na"):
        if p.get(f) is None and _null_reason(p, f):
            ib_note = _null_reason(p, f)
            break
    return [
        row("Manufacturer", p.get("manufacturer")),
        row("Family", p.get("family")),
        row("Description", p.get("description")),
        row("Package", f"{p.get('package')} · {p.get('pin_count')} pins · {p.get('channels')} channels"),
        row("Pinout (standard SOIC-8 dual op-amp)", _fmt_pinout(p)),
        row("Supply voltage range (total V+ − V−)", _fmt_supply(p)),
        row("Gain-bandwidth product", _fmt_unit(p.get("gbw_mhz"), "MHz"), "gbw_mhz"),
        row("Slew rate", _fmt_unit(p.get("slew_rate_v_per_us"), "V/µs"), "slew_rate_v_per_us"),
        row("Input offset voltage (max)", _fmt_unit(p.get("vos_max_mv"), "mV"), "vos_max_mv"),
        row("Input bias current", _fmt_ib(p), None, ib_note),
        row("Quiescent current per amplifier", _fmt_unit(p.get("iq_per_amp_ua"), "µA"), "iq_per_amp_ua"),
        row("Input stage", str(p.get("input_type") or "not listed").capitalize()),
        row("Rail-to-rail input", _fmt_bool(p.get("rail_to_rail_input")), "rail_to_rail_input"),
        row("Rail-to-rail output", _fmt_bool(p.get("rail_to_rail_output")), "rail_to_rail_output"),
        row("Unity-gain stable", _fmt_bool(p.get("unity_gain_stable")), "unity_gain_stable"),
        row("Output stage", str(p.get("output_type") or "not listed").replace("_", "-")),
        row("Operating temperature range", _fmt_temp(p)),
        row("Price / stock", f"{p.get('price_stock')} — not stored or provided"),
        row("Datasheet", f"{prov.get('document_id')} · {prov.get('revision')}"),
        row("Verified at", prov.get("verified_at")),
    ]


def _provenance_rows(p: dict[str, Any]) -> list[dict[str, str]]:
    prov = p.get("provenance") or {}
    sha_note = "" if prov.get("sha256") else _null_reason(p, "sha256")
    return [
        {"label": "Datasheet URL", "value": prov.get("datasheet_url") or ""},
        {"label": "Document ID", "value": prov.get("document_id") or ""},
        {"label": "Revision", "value": prov.get("revision") or ""},
        {"label": "Verified at", "value": prov.get("verified_at") or ""},
        {"label": "sha256", "value": prov.get("sha256") or "not recorded", "note": sha_note},
        {"label": "Verification method", "value": prov.get("verification_method") or ""},
        {"label": "Evidence locator", "value": prov.get("evidence_locator") or ""},
    ]


def _verdict_view(vd: dict[str, Any], base: str, *, by_mpn: dict[str, Any], include_evidence: bool = True) -> dict[str, Any]:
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
            "a": _fmt_any(d.get("a")),
            "b": _fmt_any(d.get("b")),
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
            "a_value": _fmt_any(ev.get("a_value")),
            "b_value": _fmt_any(ev.get("b_value")),
            "direction": ev.get("direction") or "",
            "direction_label": _DIR_LABEL.get(ev.get("direction") or "", ev.get("direction") or ""),
            "a_source": a_src, "b_source": b_src,
            "a_revision": ev.get("a_revision") or "", "b_revision": ev.get("b_revision") or "",
            "note": ev.get("note") or "",
        })
    pair_pr = sm.find_pair(vd.get("a"), vd.get("b"))
    compare_path = sm.pair_path(pair_pr) if pair_pr else None
    return {
        "a": vd.get("a"), "b": vd.get("b"),
        "a_path": sm.part_path(vd.get("a")) if vd.get("a") else None,
        "candidate": other_mpn,
        "candidate_manufacturer": other.get("manufacturer") or "",
        "candidate_family": other.get("family") or "",
        "candidate_path": sm.part_path(other_mpn),
        "grade": vd["verdict"],
        "grade_short": gi["short"],
        "badge": gi["badge"],
        "grade_rule": gi["rule"],
        "blocking": bool(vd.get("blocking")),
        "risks": risks,
        "differences": diffs,
        "evidence": evidence if include_evidence else [],
        "sources": list(sources.values()),
        "stale": vd.get("stale") or {},
        "stale_any": bool((vd.get("stale") or {}).get("any_stale")),
        "stale_warning": (vd.get("stale") or {}).get("warning"),
        "evaluated_at": vd.get("evaluated_at"),
        "candidate_basis": vd.get("candidate_basis"),
        "pair_id": vd.get("pair_id"),
        "pair_slug": vd.get("pair_slug"),
        "compare_path": compare_path,
    }


def _compare_spec_rows(a: dict[str, Any], b: dict[str, Any]) -> list[dict[str, str]]:
    def row(label: str, va: str, vb: str, note: str = "") -> dict[str, str]:
        return {"label": label, "a": va, "b": vb, "note": note}

    pa, pb = a.get("provenance") or {}, b.get("provenance") or {}
    return [
        row("Manufacturer", a.get("manufacturer") or "", b.get("manufacturer") or ""),
        row("Family", a.get("family") or "", b.get("family") or ""),
        row("Package", f"{a.get('package')} · {a.get('pin_count')} pins", f"{b.get('package')} · {b.get('pin_count')} pins"),
        row("Pinout (standard SOIC-8 dual op-amp)", _fmt_pinout(a), _fmt_pinout(b)),
        row("Supply voltage range (total V+ − V−)", _fmt_supply(a), _fmt_supply(b)),
        row("Gain-bandwidth product", _fmt_unit(a.get("gbw_mhz"), "MHz"), _fmt_unit(b.get("gbw_mhz"), "MHz")),
        row("Slew rate", _fmt_unit(a.get("slew_rate_v_per_us"), "V/µs"), _fmt_unit(b.get("slew_rate_v_per_us"), "V/µs")),
        row("Input offset voltage (max)", _fmt_unit(a.get("vos_max_mv"), "mV"), _fmt_unit(b.get("vos_max_mv"), "mV")),
        row("Input bias current", _fmt_ib(a), _fmt_ib(b)),
        row("Quiescent current per amplifier", _fmt_unit(a.get("iq_per_amp_ua"), "µA"), _fmt_unit(b.get("iq_per_amp_ua"), "µA")),
        row("Input stage", str(a.get("input_type") or "").capitalize(), str(b.get("input_type") or "").capitalize()),
        row("Rail-to-rail input", _fmt_bool(a.get("rail_to_rail_input")), _fmt_bool(b.get("rail_to_rail_input"))),
        row("Rail-to-rail output", _fmt_bool(a.get("rail_to_rail_output")), _fmt_bool(b.get("rail_to_rail_output"))),
        row("Unity-gain stable", _fmt_bool(a.get("unity_gain_stable")), _fmt_bool(b.get("unity_gain_stable"))),
        row("Output stage", str(a.get("output_type") or "").replace("_", "-"), str(b.get("output_type") or "").replace("_", "-")),
        row("Operating temperature range", _fmt_temp(a), _fmt_temp(b)),
        row("Datasheet document", str(pa.get("document_id") or ""), str(pb.get("document_id") or "")),
        row("Datasheet revision", str(pa.get("revision") or ""), str(pb.get("revision") or "")),
        row("Verified at", str(pa.get("verified_at") or ""), str(pb.get("verified_at") or "")),
        row("Price / stock", str(a.get("price_stock")), str(b.get("price_stock"))),
    ]


def _jsonld_base_org(base: str) -> dict[str, Any]:
    return {"@type": "Organization", "name": "AI Mall", "url": f"{base}/"}


def _crumb_ld(base: str, items: list[tuple[str, str]]) -> dict[str, Any]:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": name, "item": f"{base}{path}"}
                                for i, (name, path) in enumerate(items)]}


def _faq_ld(faq: list[dict[str, str]]) -> dict[str, Any]:
    return {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en",
            "mainEntity": [{"@type": "Question", "name": f["q"],
                            "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]}


def _article_ld(base: str, path: str, h1: str, description: str, date_modified: str, about: str) -> dict[str, Any]:
    return {"@context": "https://schema.org", "@type": "TechArticle",
            "headline": h1, "description": description, "inLanguage": "en",
            "dateModified": date_modified, "datePublished": date_modified,
            "mainEntityOfPage": {"@type": "WebPage", "@id": f"{base}{path}"},
            "author": _jsonld_base_org(base), "publisher": _jsonld_base_org(base),
            "about": {"@type": "Thing", "name": about}, "isAccessibleForFree": True,
            "citation": f"{base}/en/semi"}


# ===========================================================================
# 1) Index — /en/semi
# ===========================================================================

def semi_cards(base: str) -> list[dict[str, str]]:
    return [{
        "url": f"{base}{SEMI_INDEX_PATH}",
        "emoji": "🔬",
        "title": "Semiconductor pin-to-pin replacement engine",
        "desc": ("SOIC-8 dual op-amp replacements: 50 MPNs, 100 pairs, 4-grade verdicts built from 34 manufacturer "
                 "datasheets — evidence links, 90-day stale flag, advisory only, no prices or stock."),
    }]


def _index_faq() -> list[dict[str, str]]:
    return [
        {"q": "What is this semiconductor pin-to-pin replacement dataset?",
         "a": ("50 SOIC-8 dual operational amplifiers from Texas Instruments, ST, Microchip, ROHM, onsemi and ADI, evaluated as 100 candidate pairs "
               "(200 directed verdicts). Each fact is taken from a public manufacturer datasheet with document ID, revision, SHA-256 and verification "
               "date; 34 datasheet sources were verified on 2026-12-28.")},
        {"q": "What do the four verdict grades mean?",
         "a": ("EXACT_DROP_IN_CANDIDATE: same SOIC-8 pinout, dual, same output stage, candidate supply range covers the original, every compared "
               "parameter within ±10% and same input stage. UPGRADE_CANDIDATE: no parameter worse beyond ±10% and at least one >25% better or a "
               "wider supply/temperature range or rail-to-rail gained. PARAMETRIC_NEAR_CHECK_REQUIRED: pin- and supply-compatible but a parameter is "
               "worse by >10%, a feature is lost, the input stage type differs, or a value is unknown. INCOMPATIBLE_BLOCKED: package, pinout, "
               "channel count, output stage, unity-gain stability or supply range does not fit.")},
        {"q": "Is a verdict a drop-in guarantee?",
         "a": ("No. Every verdict is advisory only — a candidate judgment derived from the cited manufacturer datasheets. Re-check the current "
               "datasheet, application circuit, thermal and stability conditions before any BOM, layout or production change. Not intended for "
               "medical, aviation or automotive safety applications.")},
        {"q": "Are prices, stock or lead times shown?",
         "a": ("No. Distributor commercial data is not stored or provided: every record carries price_stock = not_provided. The dataset stores only "
               "manufacturer datasheet facts and rule-based judgments derived from them.")},
        {"q": "What happens when a datasheet record gets old?",
         "a": (f"Each record carries its verification date. A record older than {STALE_AFTER_DAYS} days is flagged stale, and every verdict that relies on "
               "it shows a STALE_SOURCE warning — re-verify against the current datasheet before use.")},
        {"q": "How do I compare two parts?",
         "a": ("Pick an original part (A) and a candidate (B) in the quick comparator above, or open a part page to see its ranked candidates. "
               "Representative pairs also have a dedicated comparison page at /en/semi/compare/{a}-vs-{b}.")},
        # v0.13.1 (G-36) — 4 added FAQ items: direction, ROHM SOP8, price_stock (we do not sell ICs), null
        {"q": "Does replacement direction matter — is A → B the same as B → A?",
         "a": ("No. Every pair is judged in both directions separately: A → B asks whether candidate B can replace original A. A swap that is "
               "EXACT or UPGRADE one way can be PARAMETRIC_NEAR_CHECK_REQUIRED or INCOMPATIBLE_BLOCKED the other way — for example when the "
               "reverse direction loses a wider supply range or rail-to-rail input. Always read the verdict in the direction of the swap you plan.")},
        {"q": "Why are ROHM SOP8 (F-suffix) parts excluded while BA4558FJ-E2 is included?",
         "a": ("ROHM's SOP-J8 package (FJ suffix, 4.90 × 6.00 mm) matches JEDEC SOIC-8 and is included: BA4558FJ-E2, BA4558RFJ-E2 and BA4560FJ-E2. "
               "ROHM's SOP8 package (F suffix, 5.00 × 6.20 mm) is not JEDEC SOIC-8 and was excluded from the dataset because the footprint is not "
               "pin-to-pin compatible.")},
        {"q": "Does AI Mall sell ICs, or show distributor prices and stock?",
         "a": ("No. We do not sell ICs: AI Mall is not a semiconductor distributor and keeps no chip price, stock or lead time — every record carries "
               "price_stock = not_provided. The Bench-test kit links point to general-purpose test accessories on AliExpress (test clip, adapter "
               "board, breadboard, USB-C cable, bench charger) — not to the ICs themselves.")},
        {"q": "What does “not listed” (null) mean?",
         "a": ("It means the manufacturer datasheet does not state that value. The field stays null and the recorded null_reason is shown next to it — "
               "never estimated and never 0. A verdict that relies on an unknown value cannot be EXACT or UPGRADE; it falls to "
               "PARAMETRIC_NEAR_CHECK_REQUIRED with the PARAM_UNKNOWN risk code.")},
    ]


def render_semi_index_en(catalog: Any, base: str) -> str:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    parts = sorted(sm.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sm.grade_counts_directed()
    total_directed = sum(counts.values())
    faq = _index_faq()
    today = None
    verified_at = sm._verified_at() or ""
    modified = (verified_at or data_updated_en(catalog)[:10])[:10]

    out_rows = []
    for p in parts:
        mpn = p["mpn"]
        vds = sm.outgoing_verdicts(mpn, today)
        by_grade = {g: sum(1 for v in vds if v["verdict"] == g) for g in VERDICT_GRADES}
        out_rows.append({
            "mpn": mpn, "path": sm.part_path(mpn), "manufacturer": p["manufacturer"], "family": p["family"],
            "gbw": _fmt_unit(p.get("gbw_mhz"), "MHz"), "slew": _fmt_unit(p.get("slew_rate_v_per_us"), "V/µs"),
            "vos": _fmt_unit(p.get("vos_max_mv"), "mV"), "supply": _fmt_supply(p),
            "input_type": str(p.get("input_type") or "").capitalize(),
            "rri": _fmt_bool(p.get("rail_to_rail_input")), "rro": _fmt_bool(p.get("rail_to_rail_output")),
            "temp": _fmt_temp(p),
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
        a, b = pr["a"], pr["b"]
        compare_rows.append({
            "pair_id": pr["pair_id"], "a": a, "b": b, "path": sm.pair_path(pr),
            "a_grade": pr["a_to_b"]["verdict"], "a_badge": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["badge"],
            "b_grade": pr["b_to_a"]["verdict"], "b_badge": sm.GRADE_INFO[pr["b_to_a"]["verdict"]]["badge"],
            "basis": pr.get("candidate_basis") or "",
        })

    # v0.13.3 (G-38 P2): every one of the 100 pairs gets a link from the /en/semi index
    # (22 representative/curated + the remaining 78), so the comparison pages are crawlable
    # in one hop from the section index as well as from the part pages.
    all_compare_rows = []
    for pr in sm.pairs():
        a, b = pr["a"], pr["b"]
        all_compare_rows.append({
            "pair_id": pr["pair_id"], "a": a, "b": b, "path": sm.pair_path(pr),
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
        f"<b>{len(parts)} SOIC-8 dual op-amps</b> from {len(manufacturers)} manufacturers, scored as <b>{len(sm.pairs())} candidate pairs</b> "
        f"({total_directed} directed verdicts) from <b>{len(sm.sources())} manufacturer datasheets</b> verified {verified_at}.",
        f"Grades (directed verdicts): EXACT_DROP_IN_CANDIDATE <b>{counts.get('EXACT_DROP_IN_CANDIDATE', 0)}</b> · UPGRADE_CANDIDATE "
        f"<b>{counts.get('UPGRADE_CANDIDATE', 0)}</b> · PARAMETRIC_NEAR_CHECK_REQUIRED <b>{counts.get('PARAMETRIC_NEAR_CHECK_REQUIRED', 0)}</b> · "
        f"INCOMPATIBLE_BLOCKED <b>{counts.get('INCOMPATIBLE_BLOCKED', 0)}</b>.",
        "<b>Advisory only.</b> Every verdict is a candidate judgment from the cited datasheets — re-check the current datasheet, application circuit, "
        "thermal and stability conditions before a BOM, layout or production change. Not for medical, aviation or automotive safety applications.",
        f"<b>No prices, stock or lead times.</b> Every record carries <code>price_stock: \"not_provided\"</code>; only manufacturer datasheet facts are stored. "
        f"Records older than {STALE_AFTER_DAYS} days are flagged stale (<b>{sm.stale_count(today)} of {len(parts)}</b> stale today).",
    ]

    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": "SOIC-8 dual op-amp pin-to-pin replacement finder — LM358, NE5532, TL072, TL082 alternatives",
         "url": f"{base}{SEMI_INDEX_PATH}", "inLanguage": "en",
         "description": "50 SOIC-8 dual operational amplifiers, 100 candidate pairs, 4-grade pin-to-pin replacement verdicts with manufacturer datasheet evidence. Advisory only; no prices or stock.",
         "hasPart": [{"@type": "TechArticle", "headline": f"{r['mpn']} replacement — pin-compatible SOIC-8 dual op-amp alternatives",
                      "url": f"{base}{r['path']}"} for r in out_rows]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": "SOIC-8 dual op-amp pin-to-pin replacement comparisons",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{r['a']} vs {r['b']}",
                              "url": f"{base}{r['path']}"} for i, r in enumerate(all_compare_rows)]},
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", SEMI_INDEX_PATH)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=SEMI_INDEX_PATH, md_path=SEMI_INDEX_PATH + ".md", lang="en",
                   alternates=en_only_alternates(base, SEMI_INDEX_PATH),
                   title="SOIC-8 Dual Op-Amp Pin-to-Pin Replacement Finder",
                   description=("Find a pin-to-pin replacement for 50 SOIC-8 dual operational amplifiers — LM358, LM2904, NE5532, TL072, TL082, "
                                "OPA2134, MCP6002 and more. 100 candidate pairs, 4-grade verdicts (exact drop-in, upgrade, parametric near, "
                                "incompatible) with manufacturer datasheet evidence. Advisory only; no prices or stock."),
                   jsonld=ld)
    ctx.update({
        "crumb": "Semiconductor pin-to-pin engine",
        "h1": "SOIC-8 Dual Op-Amp Replacement Finder — LM358, NE5532, TL072, TL082 Pin-to-Pin Alternatives",
        "lead": ("Pin-to-pin replacement candidates for 50 SOIC-8 dual operational amplifiers — LM358, LM2904, NE5532, TL072, TL082, OPA2134, "
                 "MCP6002 and more — judged from 34 manufacturer datasheets. Pick a part to see its ranked candidates, or compare a pair side by side."),
        "trust_strip": _trust_strip(len(sm.sources()), verified_at, len(parts), sm.stale_count(today)),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "key_points": key_points, "grade_rows": grade_rows, "counts": counts, "total_directed": total_directed,
        "n_parts": len(parts), "n_pairs": len(sm.pairs()), "n_sources": len(sm.sources()),
        "manufacturers": manufacturers, "rows": out_rows, "compare_rows": compare_rows,
        "all_compare_rows": all_compare_rows,
        "pair_map_json": json.dumps(pair_map, ensure_ascii=False),
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at,
        "stale_after_days": STALE_AFTER_DAYS, "stale_count": sm.stale_count(today),
        "bench_links": _bench_links(base), "src": AD_SRC,
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("semi_index_en.html", **ctx)


def semi_index_md(catalog: Any, base: str) -> str:
    b = base.rstrip("/")
    parts = sorted(sm.parts(), key=lambda p: (p["manufacturer"], p["mpn"]))
    counts = sm.grade_counts_directed()
    total_directed = sum(counts.values())
    verified_at = sm._verified_at() or ""
    L = [
        "# SOIC-8 dual op-amp pin-to-pin replacement finder — LM358, NE5532, TL072, TL082 alternatives — AI Mall (markdown mirror)", "",
        f"> HTML: {b}{SEMI_INDEX_PATH} · Datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
        f"stale after {STALE_AFTER_DAYS} days",
        f"> {WE_DO_NOT_SELL_ICS_MD}", "",
        f"- Parts: {len(parts)} SOIC-8 dual op-amps · manufacturers: {len(sm.manufacturers())} · datasheet sources: {len(sm.sources())}",
        f"- Pairs: {len(sm.pairs())} undirected = {total_directed} directed verdicts: "
        + " · ".join(f"{g} {counts.get(g, 0)}" for g in VERDICT_GRADES),
        f"- Stale today: {sm.stale_count()} of {len(parts)} (threshold {STALE_AFTER_DAYS} days)",
        "- Advisory: " + ADVISORY_TEXT, "",
        "## Grade definitions", "",
        "| Grade | Meaning | Rule |", "|---|---|---|",
    ]
    for g in VERDICT_GRADES:
        L.append(f"| {g} | {sm.GRADE_INFO[g]['short']} | {_md(sm.GRADE_INFO[g]['rule'])} |")
    L += ["", f"## All {len(parts)} parts (sorted by manufacturer, MPN)", "",
          "| MPN | Manufacturer | Family | GBW | Slew rate | Vos max | Supply | Input | RRI | RRO | Temp | Candidates (non-blocked) | Blocked | Part page |",
          "|---|---|---|---:|---:|---:|---|---|---|---|---|---:|---:|---|"]
    for p in parts:
        vds = sm.outgoing_verdicts(p["mpn"])
        nb = sum(1 for v in vds if v["verdict"] != "INCOMPATIBLE_BLOCKED")
        nk = sum(1 for v in vds if v["verdict"] == "INCOMPATIBLE_BLOCKED")
        L.append(f"| {p['mpn']} | {p['manufacturer']} | {p['family']} | {_fmt_unit(p.get('gbw_mhz'), 'MHz')} | "
                 f"{_fmt_unit(p.get('slew_rate_v_per_us'), 'V/µs')} | {_fmt_unit(p.get('vos_max_mv'), 'mV')} | {_fmt_supply(p)} | "
                 f"{str(p.get('input_type') or '').capitalize()} | {_fmt_bool(p.get('rail_to_rail_input'))} | {_fmt_bool(p.get('rail_to_rail_output'))} | "
                 f"{_fmt_temp(p)} | {nb} | {nk} | {b}{sm.part_path(p['mpn'])} |")
    L += ["", "## Representative comparisons", "", "| Pair | A → B | B → A | Compare page |", "|---|---|---|---|"]
    for pr in sm.curated_compare_pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sm.pair_path(pr)} |")
    L += ["", f"## All {len(sm.pairs())} comparison pages", "",
          "Every candidate pair in the dataset has a side-by-side comparison page (A → B and B → A verdicts, specs, datasheet evidence).", "",
          "| Pair | A → B | B → A | Compare page |", "|---|---|---|---|"]
    for pr in sm.pairs():
        L.append(f"| {pr['pair_id']} {pr['a']} vs {pr['b']} | {pr['a_to_b']['verdict']} | {pr['b_to_a']['verdict']} | {b}{sm.pair_path(pr)} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "",
          "## FAQ", ""]
    for x in _index_faq():
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- {b}/llms.txt · {b}/llms-full.txt · {b}/index.md · {b}/.well-known/mcp.json · MCP tools: find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences", ""]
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
        return ", ".join(f"{v['b']} ({sm.GRADE_INFO[v['verdict']]['short']})" for v in rows) if rows else "none in the 100-pair dataset"

    faq = [
        {"q": f"What can replace {mpn}?",
         "a": (f"In the 100-pair dataset, {mpn} has {len(out_vds)} evaluated candidates: {len(exact)} EXACT_DROP_IN_CANDIDATE, "
               f"{len(upgrade)} UPGRADE_CANDIDATE, {len(near)} PARAMETRIC_NEAR_CHECK_REQUIRED and {len(blocked)} INCOMPATIBLE_BLOCKED. "
               f"Exact drop-in candidates: {fmt_list(exact)}. Upgrade candidates: {fmt_list(upgrade)}.")},
    ]
    if non_blocked:
        top = non_blocked[0]
        risks = ", ".join(top["risk_codes"]) if top["risk_codes"] else "no risk codes"
        faq.append({"q": f"Is {top['b']} a drop-in replacement for {mpn}?",
                    "a": (f"Verdict: {top['verdict']} ({sm.GRADE_INFO[top['verdict']]['short']}). {sm.GRADE_INFO[top['verdict']]['rule']} "
                          f"Risk codes: {risks}. Advisory only — re-check the current datasheet before a BOM or layout change.")})
    else:
        faq.append({"q": f"Why is every candidate for {mpn} blocked?",
                    "a": ("Each candidate in the dataset fails a structural check (pinout, package, channels, output stage, unity-gain stability or "
                          "supply-range coverage). See the risk codes and evidence on this page before considering any substitution.")})
    faq.append({"q": f"Where do the {mpn} values come from?",
                "a": (f"Manufacturer datasheet {p['provenance'].get('document_id')} ({p['provenance'].get('revision')}), verified "
                      f"{p['provenance'].get('verified_at')}. The PDF is not re-hosted; the URL, revision, SHA-256 (when computed) and evidence locator are recorded. "
                      f"A verification older than {STALE_AFTER_DAYS} days is flagged stale.")})
    faq.append({"q": f"Does this page show prices or stock for {mpn}?",
                "a": ("No. Distributor prices, stock and lead times are never stored: every record carries price_stock = not_provided. "
                      "Only manufacturer datasheet facts and rule-based judgments are published.")})
    faq.append({"q": f"Does the replacement direction matter for {mpn}?",
                "a": (f"Yes. This page lists candidates that replace {mpn} ({mpn} → candidate). The reverse question — whether {mpn} can replace one of "
                      "them — is judged separately and can give a different grade (a wider supply range or rail-to-rail input can be lost in reverse). "
                      "Open the comparison page to see both directions.")})
    nrows = _null_rows(p)
    if nrows:
        faq.append({"q": f"Which {mpn} values are “not listed” (null)?",
                    "a": ("The manufacturer datasheet does not state: " + "; ".join(f"{r['label']} — {r['reason']}" for r in nrows) +
                          ". These stay null and are never estimated; a candidate compared on an unknown value is PARAMETRIC_NEAR_CHECK_REQUIRED.")})
    return faq


def _load_part_or_none(mpn_slug: str) -> dict[str, Any] | None:
    return sm.part_by_slug(mpn_slug) or sm.part(mpn_slug)


def render_semi_part_en(catalog: Any, base: str, mpn_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    p = _load_part_or_none(mpn_slug)
    if not p:
        return None, 404
    mpn = p["mpn"]
    path = sm.part_path(mpn)  # canonical slug
    by_mpn = sm._data()["by_mpn"]
    out_raw = sm.outgoing_verdicts(mpn)
    in_raw = sm.incoming_verdicts(mpn)
    out_vds = [_verdict_view(v, base, by_mpn=by_mpn) for v in out_raw]
    in_vds = [_verdict_view(v, base, by_mpn=by_mpn, include_evidence=False) for v in in_raw]
    top = next((v for v in out_vds if v["grade"] != "INCOMPATIBLE_BLOCKED"), out_vds[0] if out_vds else None)
    counts = {g: sum(1 for v in out_raw if v["verdict"] == g) for g in VERDICT_GRADES}
    non_blocked = [v for v in out_raw if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    faq = _part_faq(p, out_raw)
    stale = _stale_view(p)
    prov = p.get("provenance") or {}
    verified_at = str(prov.get("verified_at") or sm._verified_at() or "")
    h1 = f"{mpn} Replacement — Pin-Compatible SOIC-8 Dual Op-Amp Alternatives"
    description = (f"{mpn} ({p['manufacturer']}) replacement: {len(non_blocked)} non-blocked candidates of {len(out_raw)} evaluated "
                   f"({counts['EXACT_DROP_IN_CANDIDATE']} exact drop-in, {counts['UPGRADE_CANDIDATE']} upgrade, "
                   f"{counts['PARAMETRIC_NEAR_CHECK_REQUIRED']} parametric near, {counts['INCOMPATIBLE_BLOCKED']} blocked). "
                   f"Pinout, specs and per-metric datasheet evidence. Advisory only; price_stock: not_provided.")
    key_points = [
        f"<b>{mpn}</b> — {_e(p['manufacturer'])} · {_e(p['family'])} · {_e(p.get('description') or '')}",
        f"<b>{len(out_raw)} candidates evaluated</b> in the 100-pair dataset: "
        + " · ".join(f"{sm.GRADE_INFO[g]['short']} <b>{counts[g]}</b>" for g in VERDICT_GRADES) + ".",
        (f"Best candidate: <b>{top['b']}</b> — {sm.GRADE_INFO[top['grade']]['short']}." if top else "No candidates in the dataset."),
        f"Datasheet: <b>{_e(prov.get('document_id'))}</b> · {_e(prov.get('revision'))} · verified {verified_at} "
        f"({stale['age_days']} days ago; stale after {STALE_AFTER_DAYS} days). Advisory only; price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{mpn} SOIC-8 dual operational amplifier"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", SEMI_INDEX_PATH), (mpn, path)]),
        _faq_ld(faq),
        {"@context": "https://schema.org", "@type": "ItemList", "name": f"Pin-to-pin replacement candidates for {mpn}",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{v['candidate']} — {v['grade_short']}",
                              "url": f"{base}{v['candidate_path']}"} for i, v in enumerate(out_vds[:10])]},
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=f"{mpn} Replacement — Pin-Compatible SOIC-8 Dual Op-Amp",
                   description=description, jsonld=ld)
    ctx.update({
        "crumb": f"{mpn} replacement", "h1": h1, "mpn": mpn, "part": p,
        "part_meta": {"manufacturer": p["manufacturer"], "family": p["family"], "description": p.get("description") or ""},
        "key_points": key_points, "spec_rows": _part_spec_rows(p), "provenance_rows": _provenance_rows(p),
        "null_rows": _null_rows(p),
        "trust_strip": _trust_strip(len(sm.sources()), verified_at, len(sm.parts()), sm.stale_count()),
        "we_do_not_sell_ics": WE_DO_NOT_SELL_ICS_HTML,
        "stale": stale, "counts": counts, "n_out": len(out_raw), "n_in": len(in_raw),
        "candidates": out_vds, "reverse": in_vds, "top": top,
        "faq": faq, "advisory": ADVISORY_TEXT, "verified_at": verified_at, "stale_after_days": STALE_AFTER_DAYS,
        "bench_links": _bench_links(base), "src": AD_SRC, "index_path": SEMI_INDEX_PATH,
        "compare_rows": [{"a": mpn, "b": v["candidate"], "path": v["compare_path"], "grade": v["grade"],
                          "badge": v["badge"], "grade_short": v["grade_short"]} for v in out_vds if v["compare_path"]],
        "checked_at": verified_at or data_updated_en(catalog),
    })
    return render("semi_part_en.html", **ctx), 200


def semi_part_md(catalog: Any, base: str, mpn_slug: str) -> str | None:
    p = _load_part_or_none(mpn_slug)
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
    L = [f"# {mpn} Replacement — Pin-Compatible SOIC-8 Dual Op-Amp Alternatives — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · Datasheet {prov.get('document_id')} ({prov.get('revision')}) verified {verified_at} · "
         f"advisory only · price_stock: not_provided · stale after {STALE_AFTER_DAYS} days (age {stale['age_days']} days)",
         f"> Advisory: {ADVISORY_TEXT}",
         f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- Manufacturer: {p['manufacturer']} · Family: {p['family']} · {p.get('description') or ''}",
         f"- Candidates evaluated: {len(out_raw)} — " + " · ".join(f"{g} {counts[g]}" for g in VERDICT_GRADES),
         "", "## Dataset facts (manufacturer datasheet)", "",
         "| Field | Value |", "|---|---|"]
    for r in _part_spec_rows(p):
        L.append(f"| {r['label']} | {_md(r['value'])}{(' — ' + _md(r['note'])) if r.get('note') else ''} |")
    nrows = _null_rows(p)
    if nrows:
        L += ["", "### Not listed (null) values — never estimated", ""]
        for r in nrows:
            L.append(f"- **{r['label']}** — {r['reason']}")
    L += ["", "## Provenance", "", "| Field | Value |", "|---|---|"]
    for r in _provenance_rows(p):
        L.append(f"| {r['label']} | {_md(r['value'])}{(' — ' + _md(r['note'])) if r.get('note') else ''} |")
    L += ["", f"## Replacement candidates for {mpn} (candidate replaces {mpn})", "",
          "| Candidate | Grade | Risk codes | Key differences | Compare page |", "|---|---|---|---|---|"]
    for v in out_raw:
        vv = _verdict_view(v, b, by_mpn=by_mpn, include_evidence=False)
        diffs = "; ".join(f"{d['label']}: {d['a']} → {d['b']} ({d['direction_label']})" for d in vv["differences"][:4]) or "none beyond ±10%"
        L.append(f"| [{vv['candidate']}]({b}{vv['candidate_path']}) | {vv['grade']} | {', '.join(x['code'] for x in vv['risks']) or '—'} | "
                 f"{_md(diffs)} | {b}{vv['compare_path']} |" if vv["compare_path"] else
                 f"| [{vv['candidate']}]({b}{vv['candidate_path']}) | {vv['grade']} | {', '.join(x['code'] for x in vv['risks']) or '—'} | {_md(diffs)} | — |")
    top = next((v for v in out_raw if v["verdict"] != "INCOMPATIBLE_BLOCKED"), out_raw[0] if out_raw else None)
    if top:
        tv = _verdict_view(top, b, by_mpn=by_mpn, include_evidence=True)
        L += ["", f"## Datasheet evidence — {mpn} (A) vs {tv['candidate']} (B)", "",
              "| Metric | A | B | Direction | A source | B source | A rev | B rev | Note |", "|---|---|---|---|---|---|---|---|---|"]
        for ev in tv["evidence"]:
            L.append(f"| {ev['label']} | {_md(ev['a_value'])} | {_md(ev['b_value'])} | {ev['direction_label']} | {ev['a_source']} | {ev['b_source']} | "
                     f"{_md(ev['a_revision'])} | {_md(ev['b_revision'])} | {_md(ev['note'])} |")
    if in_raw:
        L += ["", f"## Where {mpn} is the candidate (it replaces another part)", "",
              "| Original | Grade | Risk codes | Compare page |", "|---|---|---|---|"]
        for v in in_raw:
            vv = _verdict_view(v, b, by_mpn=by_mpn, include_evidence=False)
            L.append(f"| {v['a']} | {vv['grade']} | {', '.join(x['code'] for x in vv['risks']) or '—'} | {b}{vv['compare_path']} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _part_faq(p, out_raw):
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- Index: {b}{SEMI_INDEX_PATH} (md {b}{SEMI_INDEX_PATH}.md) · llms.txt {b}/llms.txt · MCP: POST {b}/mcp", ""]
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


def _compare_faq(pair: dict[str, Any], av: dict[str, Any], bv: dict[str, Any]) -> list[dict[str, str]]:
    a, b = pair["a"], pair["b"]
    ab, ba = av["grade"], bv["grade"]
    av_risks = ", ".join(r["code"] for r in av.get("risks") or []) or "none"
    bv_risks = ", ".join(r["code"] for r in bv.get("risks") or []) or "none"
    diffs = av.get("differences") or []
    diff_txt = "; ".join(f"{d['label']}: {a} {d['a']} → {b} {d['b']} ({d['direction_label']})"
                         for d in diffs[:5]) or "no parametric or feature difference beyond the ±10% equivalence band"
    return [
        {"q": f"Can {b} replace {a} (pin-to-pin)?",
         "a": (f"Verdict {a} → {b}: {ab} ({sm.GRADE_INFO[ab]['short']}). "
               f"{sm.GRADE_INFO[ab]['rule']} Risk codes: {av_risks}. "
               f"Advisory only — re-check the current datasheet and application circuit before a change.")},
        {"q": f"Can {a} replace {b} (reverse direction)?",
         "a": (f"Verdict {b} → {a}: {ba} ({sm.GRADE_INFO[ba]['short']}). "
               f"Risk codes: {bv_risks}. Direction matters: a replacement that is allowed one way can be blocked the other way.")},
        {"q": f"What is different between {a} and {b}?",
         "a": diff_txt + ". Full per-metric evidence with datasheet URLs and revisions is in the evidence table on this page."},
        {"q": "Are prices, stock or lead times included?",
         "a": ("No. Every record carries price_stock = not_provided; only manufacturer datasheet facts with provenance are stored. "
               "A verification older than 90 days is flagged stale.")},
    ]


def _compare_title(a_mpn: str, b_mpn: str) -> str:
    """v0.13.3 — <title> for a comparison page (no ' | AI Mall' suffix; ≤ 60 chars).

    Restores the "Replacement" keyword that the old 60-char cut had pushed out; for the
    few longest MPN pairs (28-char "A vs B"), falls back to the shorter form to stay ≤ 60.
    """
    full = f"{a_mpn} vs {b_mpn} — Pin-to-Pin Replacement Verdict"
    if len(full) <= 60:
        return full
    return f"{a_mpn} vs {b_mpn} — Pin-to-Pin Replacement"


def render_semi_compare_en(catalog: Any, base: str, pair_slug: str) -> tuple[str | None, int]:
    from render import base_ctx, data_updated_en, en_only_alternates, render

    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None, 404
    by_mpn = sm._data()["by_mpn"]
    a, b = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sm.pair_path(pr)
    av = _verdict_view(pr["a_to_b"], base, by_mpn=by_mpn)
    bv = _verdict_view(pr["b_to_a"], base, by_mpn=by_mpn)
    a_part_v = _verdict_view(pr["a_to_b"], base, by_mpn=by_mpn, include_evidence=False)
    b_part_v = _verdict_view(pr["b_to_a"], base, by_mpn=by_mpn, include_evidence=False)
    faq = _compare_faq(pr, a_part_v, b_part_v)
    spec_rows = _compare_spec_rows(a, b)
    stale_a, stale_b = _stale_view(a), _stale_view(b)
    prov_a, prov_b = a.get("provenance") or {}, b.get("provenance") or {}
    verified_at = str(min(prov_a.get("verified_at") or "9999", prov_b.get("verified_at") or "9999"))
    if verified_at == "9999":
        verified_at = sm._verified_at() or ""
    h1 = f"{a['mpn']} vs {b['mpn']}: Pin-to-Pin Replacement Verdict (SOIC-8 Dual Op-Amp)"
    description = (f"{a['mpn']} vs {b['mpn']} on SOIC-8: {a['mpn']} → {b['mpn']} is {sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']}; "
                   f"{b['mpn']} → {a['mpn']} is {sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']}. "
                   f"Side-by-side specs, differences and per-metric datasheet evidence. Advisory only; no prices or stock.")
    key_points = [
        f"<b>{a['mpn']} → {b['mpn']}</b> (candidate {b['mpn']} replaces {a['mpn']}): <b>{sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']}</b> "
        f"({pr['a_to_b']['verdict']}).",
        f"<b>{b['mpn']} → {a['mpn']}</b> (reverse): <b>{sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']}</b> ({pr['b_to_a']['verdict']}).",
        f"Both are {a.get('package')} dual op-amps; datasheets {prov_a.get('document_id')} ({prov_a.get('verified_at')}) and "
        f"{prov_b.get('document_id')} ({prov_b.get('verified_at')}). Stale after {STALE_AFTER_DAYS} days: "
        f"{a['mpn']} {'stale' if stale_a['stale'] else 'fresh'} · {b['mpn']} {'stale' if stale_b['stale'] else 'fresh'}.",
        "Advisory only — re-check the current datasheet before a BOM, layout or production change. price_stock = not_provided.",
    ]
    ld = [
        _article_ld(base, path, h1, description, verified_at[:10], f"{a['mpn']} vs {b['mpn']} SOIC-8 dual op-amp replacement"),
        _crumb_ld(base, [("Home", "/"), ("Semiconductor pin-to-pin engine", SEMI_INDEX_PATH),
                         (f"{a['mpn']} vs {b['mpn']}", path)]),
        _faq_ld(faq),
    ]
    ctx = base_ctx(catalog, base, path=path, md_path=path + ".md", lang="en",
                   alternates=en_only_alternates(base, path),
                   title=_compare_title(a['mpn'], b['mpn']),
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
        "bench_links": _bench_links(base), "src": AD_SRC, "index_path": SEMI_INDEX_PATH,
        "checked_at": verified_at or data_updated_en(catalog),
        "adjacent": _adjacent_compares(pr["pair_id"], base),
    })
    return render("semi_compare_en.html", **ctx), 200


def _adjacent_compares(pair_id: str, base: str, limit: int = 8) -> list[dict[str, str]]:
    """Neighbouring comparisons that share a part — curated pairs first, then all remaining pairs (v0.13.3)."""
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
                        "grade": pr["a_to_b"]["verdict"], "grade_short": sm.GRADE_INFO[pr["a_to_b"]["verdict"]]["short"]})
        if len(out) >= limit:
            break
    return out


def semi_compare_md(catalog: Any, base: str, pair_slug: str) -> str | None:
    pr = resolve_compare_slug(pair_slug)
    if not pr:
        return None
    b = base.rstrip("/")
    by_mpn = sm._data()["by_mpn"]
    a, bb = by_mpn[pr["a"]], by_mpn[pr["b"]]
    path = sm.pair_path(pr)
    av = _verdict_view(pr["a_to_b"], b, by_mpn=by_mpn)
    bv = _verdict_view(pr["b_to_a"], b, by_mpn=by_mpn)
    prov_a, prov_bb = a.get("provenance") or {}, bb.get("provenance") or {}
    verified_at = str(min(prov_a.get("verified_at") or "9999", prov_bb.get("verified_at") or "9999"))
    if verified_at == "9999":
        verified_at = sm._verified_at() or ""
    L = [f"# {a['mpn']} vs {bb['mpn']}: Pin-to-Pin Replacement Verdict (SOIC-8 Dual Op-Amp) — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{path} · pair {pr['pair_id']} · datasheets verified {verified_at} · advisory only · price_stock: not_provided · "
         f"stale after {STALE_AFTER_DAYS} days", f"> Advisory: {ADVISORY_TEXT}", f"> {WE_DO_NOT_SELL_ICS_MD}", "",
         f"- {a['mpn']} → {bb['mpn']}: **{pr['a_to_b']['verdict']}** ({sm.GRADE_INFO[pr['a_to_b']['verdict']]['short']})",
         f"- {bb['mpn']} → {a['mpn']}: **{pr['b_to_a']['verdict']}** ({sm.GRADE_INFO[pr['b_to_a']['verdict']]['short']})",
         f"- Part pages: {b}{sm.part_path(a['mpn'])} · {b}{sm.part_path(bb['mpn'])}", "",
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
            L += ["No parametric or feature difference beyond the ±10% equivalence band.", ""]
        L += ["| Evidence metric | A | B | Direction | A source | B source | A rev | B rev |", "|---|---|---|---|---|---|---|---|"]
        for ev in vv["evidence"]:
            L.append(f"| {ev['label']} | {_md(ev['a_value'])} | {_md(ev['b_value'])} | {ev['direction_label']} | {ev['a_source']} | "
                     f"{ev['b_source']} | {_md(ev['a_revision'])} | {_md(ev['b_revision'])} |")
    L += ["", "## Bench-test kit (AliExpress Associate links, Tracking ID ai_mall)", ""]
    for key, label in BENCH_KEYS:
        if aliexpress_link_for(key):
            L.append(f"- {html.unescape(label)}: {b}/go/ali/{key}?src={AD_SRC}")
    L += ["", "As an AliExpress Associate, we earn from qualifying purchases.", "", "## FAQ", ""]
    for x in _compare_faq(pr, _verdict_view(pr["a_to_b"], b, by_mpn=by_mpn, include_evidence=False),
                          _verdict_view(pr["b_to_a"], b, by_mpn=by_mpn, include_evidence=False)):
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"- Index: {b}{SEMI_INDEX_PATH} (md {b}{SEMI_INDEX_PATH}.md) · llms.txt {b}/llms.txt", ""]
    return "\n".join(L)
