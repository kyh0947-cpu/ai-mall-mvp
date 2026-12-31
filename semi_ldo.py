"""SOT-223-3 LDO pin-to-pin replacement service (family ``ldo_sot223``) for AI Mall v0.16.0.

Additive family next to the SOIC-8 dual op-amp dataset (``semi_mcp``) and the SOIC-8 MOSFET
dataset (``semi_mosfet``):

  * data lives in ``data/semi/ldo/{parts,pairs,sources}.json`` (isolated folder),
  * the same three MCP tools (find_pin_compatible_alternatives, verify_replacement,
    explain_replacement_differences) dispatch here when the MPN belongs to this family
    (``family="auto"`` default, or ``family="ldo_sot223"``),
  * human pages: /en/semi/ldo (hub), /en/semi/{mpn} (part), /en/semi/compare/{a}-vs-{b}.

Data policy identical to the op-amp and MOSFET datasets: manufacturer-datasheet facts with
provenance only; NO distributor price, stock or lead time (``price_stock: "not_provided"`` on
every record, ``advisory_only: true`` on every verdict); verification older than 90 days is stale.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any

from semi_pin2pin import ldo_rules as lr
from semi_pin2pin.schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES

DATA_DIR = Path(__file__).resolve().parent / "data" / "semi" / "ldo"
FAMILY = lr.FAMILY
HUB_PATH = "/en/semi/ldo"

# Curated comparison pairs (pair_id) — the only LDO compare pages listed in sitemap.xml
# (the other pairs are linked from the hub and the part pages for crawl-budget control).
CURATED_COMPARE_IDS: tuple[str, ...] = (
    "L001",  # LM1117MP-3.3 vs NCP1117ST33T3G
    "L002",  # LM1117MP-3.3 vs LD1117S33TR
    "L003",  # LM1117MP-3.3 vs REG1117-3.3
    "L004",  # LM1117MP-3.3 vs AP2114H-3.3TRG1
    "L005",  # LM1117MP-3.3 vs TLV1117LV33DCYR
    "L008",  # NCP1117ST33T3G vs NCV1117ST33T3G (AEC-Q100)
    "L011",  # AZ1117S-3.3E1 vs LM1117MP-3.3 (NRND source)
    "L013",  # AZ1117S-3.3E1 vs AP2114H-3.3TRG1
    "L017",  # AP2114HA-3.3 vs AP2114H-3.3 (pin reversal trap)
    "L019",  # MIC39100-3.3WS vs LM1117MP-3.3 (pin reversal trap)
    "L020",  # MIC39100-3.3WS vs AP2114HA-3.3 (same reversed pinout)
    "L022",  # LM1117MP-5.0 vs NCP1117ST50T3G
    "L027",  # LM1117MP-ADJ vs REG1117 (adjustable)
    "L031",  # LD1117STR vs REG1117 (adjustable)
    "L032",  # LM1117MP-ADJ vs NCP1117ST33T3G (fixed vs adjustable trap)
    "L034",  # LM1117MP-3.3 vs LM1117MP-5.0 (Vout mismatch trap)
)

GRADE_INFO: dict[str, dict[str, str]] = {
    "EXACT_DROP_IN_CANDIDATE": {
        "short": "Exact drop-in candidate",
        "badge": "ok",
        "rule": "Same SOT-223-3 pinout (1 ADJ/GND, 2 OUT, 3 IN, tab OUT), same output type and fixed voltage (or Vref within 2%), rated current at least 90% of the original, input rating covers the original, dropout/Iq/accuracy within tolerance, same stability class, same AEC-Q100 status, and no check item. A higher rated current alone stays EXACT (reported as the IOUT_MARGIN note — usable current is set by SOT-223 thermal derating at VIN−VOUT).",
    },
    "UPGRADE_CANDIDATE": {
        "short": "Upgrade candidate",
        "badge": "ok",
        "rule": "No blocking or check item, and at least one rating improves beyond a current-rating margin: lower dropout (≥20%), lower quiescent current (≤50%), wider input or temperature range, tighter accuracy, ceramic-stable output capacitor, or AEC-Q100 added (a current-rating margin may accompany it; current margin alone stays EXACT).",
    },
    "PARAMETRIC_NEAR_CHECK_REQUIRED": {
        "short": "Parametric near — check required",
        "badge": "warn",
        "rule": "Pin-, type- and voltage-compatible, but a check item remains: dropout test current mismatch, dropout >+25%, Iq >+25%, accuracy wider by >0.25 pp, lower input rating, narrower temperature range, ceramic/ESR stability lost, larger Cout, higher Vref/minimum load, candidate NRND, or a value unknown (null).",
    },
    "INCOMPATIBLE_BLOCKED": {
        "short": "Incompatible — blocked",
        "badge": "bad",
        "rule": "Package, pinout (e.g. 1 IN / 2 GND / 3 OUT reversed order) or tab differs, fixed vs adjustable output, fixed voltage differs by >1%, rated output current is >10% lower, or the original's AEC-Q100 qualification is lost.",
    },
}

RISK_LABELS: dict[str, str] = {
    "NOT_AN_LDO": "Not a SOT-223 LDO",
    "PACKAGE_MISMATCH": "Package mismatch",
    "PINOUT_MISMATCH": "Pinout mismatch",
    "OUTPUT_TYPE_MISMATCH": "Fixed vs adjustable output",
    "VOUT_MISMATCH": "Output voltage differs",
    "IOUT_INSUFFICIENT": "Rated current too low",
    "AEC_Q100_MISSING": "AEC-Q100 lost",
    "CROSS_FAMILY_MISMATCH": "Cross-family mismatch",
    "VIN_RATING_LOWER": "Input voltage rating lower",
    "VIN_MIN_HIGHER": "Minimum input voltage higher",
    "IOUT_MARGIN_LOWER": "Rated current slightly lower",
    "DROPOUT_CONDITION_MISMATCH": "Dropout test current mismatch",
    "DROPOUT_HIGHER": "Dropout higher",
    "IQ_HIGHER": "Quiescent current higher",
    "VOUT_ACCURACY_WIDER": "Accuracy wider",
    "VREF_MISMATCH": "Vref differs (divider change)",
    "MIN_LOAD_HIGHER": "Min load current higher",
    "CERAMIC_STABILITY": "Ceramic stability lost (ESR)",
    "COUT_HIGHER": "Needs more Cout",
    "TEMP_RANGE_NARROWER": "Temperature range narrower",
    "PARAM_UNKNOWN": "Parameter unknown (null)",
    "LIFECYCLE_RISK": "Lifecycle risk (NRND)",
    "STALE_SOURCE": "Stale source (>90 days)",
    "VIN_MARGIN": "Input rating higher",
    "VIN_MIN_LOWER": "Lower minimum input",
    "IOUT_MARGIN": "Rated current higher",
    "DROPOUT_LOWER": "Dropout lower",
    "IQ_LOWER": "Quiescent current lower",
    "VOUT_ACCURACY_TIGHTER": "Accuracy tighter",
    "TEMP_RANGE_WIDER": "Temperature range wider",
    "CERAMIC_OK": "Ceramic-stable (0 Ω ESR)",
    "AEC_Q100_ADDED": "AEC-Q100 qualified",
    "MIN_LOAD_LOWER": "Lower min load current",
}

METRIC_LABELS: dict[str, str] = {
    "pinout_equivalence": "Pin-to-pin function map",
    "vout_v": "Fixed output voltage",
    "vref_v": "Adjustable reference voltage Vref",
    "vin_max_v": "Maximum input voltage (recommended / rated)",
    "vin_min_v": "Minimum input voltage",
    "iout_max_a": "Rated output current",
    "dropout_mv": "Dropout voltage (matched current)",
    "iq_ua": "Quiescent current (typ)",
    "accuracy_pct_25c": "Output / reference accuracy at 25 °C",
    "min_load_ma": "Minimum load current for regulation (max)",
    "ceramic_stability": "Stable with ceramic (low-ESR) output capacitor",
    "min_cout_uf": "Minimum output capacitance",
    "op_temp_range_c": "Operating temperature range",
    "lifecycle.status": "Lifecycle status",
    "package": "Package",
    "output_type": "Output type",
    "family": "Device family",
}

_GRADE_ORDER = {g: i for i, g in enumerate(VERDICT_GRADES)}
_CACHE: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Loading / lookup
# ---------------------------------------------------------------------------

def mpn_slug(mpn: str) -> str:
    return str(mpn).replace("/", "-")


def _file_sig() -> tuple[float, float, float]:
    return tuple((DATA_DIR / n).stat().st_mtime for n in ("parts.json", "pairs.json", "sources.json"))  # type: ignore[return-value]


def _data() -> dict[str, Any]:
    sig = _file_sig()
    if _CACHE.get("sig") != sig:
        parts_doc = json.loads((DATA_DIR / "parts.json").read_text(encoding="utf-8"))
        pairs_doc = json.loads((DATA_DIR / "pairs.json").read_text(encoding="utf-8"))
        sources_doc = json.loads((DATA_DIR / "sources.json").read_text(encoding="utf-8"))
        parts = parts_doc["parts"] if isinstance(parts_doc, dict) else parts_doc
        pairs = pairs_doc["pairs"] if isinstance(pairs_doc, dict) else pairs_doc
        by_mpn = {p["mpn"]: p for p in parts}
        by_slug: dict[str, str] = {}
        lookup: dict[str, str] = {}
        for m in by_mpn:
            sl = mpn_slug(m)
            by_slug[sl] = m
            lookup[m.lower()] = m
            lookup[sl.lower()] = m
        pair_by_id = {p["pair_id"]: p for p in pairs}
        pair_by_key = {frozenset((p["a"], p["b"])): p for p in pairs}
        sources = sources_doc.get("sources", sources_doc) if isinstance(sources_doc, dict) else {}
        _CACHE.update({
            "sig": sig, "parts": parts, "pairs": pairs, "sources": sources,
            "parts_doc": parts_doc, "pairs_doc": pairs_doc, "sources_doc": sources_doc,
            "by_mpn": by_mpn, "by_slug": by_slug, "lookup": lookup,
            "pair_by_id": pair_by_id, "pair_by_key": pair_by_key,
            "built_at": parts_doc.get("built_at"), "evaluated_at": pairs_doc.get("evaluated_at"),
            "dataset_version": parts_doc.get("version") or "0.1.0",
        })
    return _CACHE


def parts() -> list[dict[str, Any]]:
    return _data()["parts"]


def pairs() -> list[dict[str, Any]]:
    return _data()["pairs"]


def sources() -> dict[str, Any]:
    return _data()["sources"]


def resolve_mpn(value: Any) -> str | None:
    if value is None:
        return None
    key = str(value).strip()
    if not key:
        return None
    return _data()["lookup"].get(key.lower())


def part(mpn: Any) -> dict[str, Any] | None:
    m = resolve_mpn(mpn)
    return _data()["by_mpn"].get(m) if m else None


def part_by_slug(slug: str) -> dict[str, Any] | None:
    return _data()["by_mpn"].get(_data()["by_slug"].get(str(slug)))


def pair_by_id(pair_id: str) -> dict[str, Any] | None:
    return _data()["pair_by_id"].get(pair_id)


def pair_slug(pair: dict[str, Any]) -> str:
    return f"{mpn_slug(pair['a'])}-vs-{mpn_slug(pair['b'])}"


def pair_path(pair: dict[str, Any]) -> str:
    return f"/en/semi/compare/{pair_slug(pair)}"


def part_path(mpn: str) -> str:
    return f"/en/semi/{mpn_slug(mpn)}"


def find_pair(a: str, b: str) -> dict[str, Any] | None:
    ma, mb = resolve_mpn(a), resolve_mpn(b)
    if not ma or not mb:
        return None
    return _data()["pair_by_key"].get(frozenset((ma, mb)))


def curated_compare_pairs() -> list[dict[str, Any]]:
    out = []
    for pid in CURATED_COMPARE_IDS:
        p = pair_by_id(pid)
        if p:
            out.append(p)
    return out


def _verified_at() -> str | None:
    dates = [(p.get("provenance") or {}).get("verified_at") for p in parts()]
    dates = [str(d)[:10] for d in dates if d]
    return min(dates) if dates else None


def dataset_meta() -> dict[str, Any]:
    d = _data()
    return {"dataset_version": d["dataset_version"], "built_at": d["built_at"],
            "evaluated_at": d["evaluated_at"], "verified_at": _verified_at()}


# ---------------------------------------------------------------------------
# Dynamic 90-day staleness
# ---------------------------------------------------------------------------

def _stale_doc(a: dict[str, Any], b: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    from semi_pin2pin.schema import stale_info
    sa, sb = stale_info(a, today), stale_info(b, today)
    any_stale = bool(sa["stale"] or sb["stale"])
    warning = None
    if any_stale:
        warning = ("Datasheet verification is older than 90 days for "
                   + ", ".join(x for x, s in (("A", sa), ("B", sb)) if s["stale"])
                   + "; re-verify against the current datasheet.")
    return {"a": sa, "b": sb, "any_stale": any_stale, "warning": warning}


def with_dynamic_stale(vd: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    by_mpn = _data()["by_mpn"]
    a, b = by_mpn.get(vd.get("a")), by_mpn.get(vd.get("b"))
    if not a or not b:
        return vd
    out = dict(vd)
    sd = _stale_doc(a, b, today)
    out["stale"] = sd
    codes = list(vd.get("risk_codes") or [])
    if sd["any_stale"] and "STALE_SOURCE" not in codes:
        codes.append("STALE_SOURCE")
    elif not sd["any_stale"]:
        codes = [c for c in codes if c != "STALE_SOURCE"]
    out["risk_codes"] = codes
    return out


def outgoing_verdicts(mpn: str, today: _dt.date | None = None) -> list[dict[str, Any]]:
    m = resolve_mpn(mpn)
    if not m:
        return []
    out: list[dict[str, Any]] = []
    for p in pairs():
        for field in ("a_to_b", "b_to_a"):
            vd = p.get(field)
            if vd and vd.get("a") == m:
                v = with_dynamic_stale(dict(vd), today)
                v["candidate_basis"] = p.get("candidate_basis")
                v["pair_id"] = p.get("pair_id")
                v["pair_slug"] = pair_slug(p)
                out.append(v)
    out.sort(key=lambda v: (_GRADE_ORDER.get(v["verdict"], 99), len(v.get("risk_codes") or []), v["b"]))
    return out


def incoming_verdicts(mpn: str, today: _dt.date | None = None) -> list[dict[str, Any]]:
    m = resolve_mpn(mpn)
    if not m:
        return []
    out: list[dict[str, Any]] = []
    for p in pairs():
        for field in ("a_to_b", "b_to_a"):
            vd = p.get(field)
            if vd and vd.get("b") == m:
                v = with_dynamic_stale(dict(vd), today)
                v["candidate_basis"] = p.get("candidate_basis")
                v["pair_id"] = p.get("pair_id")
                v["pair_slug"] = pair_slug(p)
                out.append(v)
    out.sort(key=lambda v: (_GRADE_ORDER.get(v["verdict"], 99), len(v.get("risk_codes") or []), v["a"]))
    return out


def grade_counts_directed(today: _dt.date | None = None) -> dict[str, int]:
    counts = {g: 0 for g in VERDICT_GRADES}
    for p in pairs():
        for field in ("a_to_b", "b_to_a"):
            vd = p.get(field)
            if vd:
                counts[vd["verdict"]] = counts.get(vd["verdict"], 0) + 1
    return counts


def stale_count(today: _dt.date | None = None) -> int:
    from semi_pin2pin.schema import stale_info
    return sum(1 for p in parts() if stale_info(p, today)["stale"])


def manufacturers() -> list[dict[str, Any]]:
    rows: dict[str, int] = {}
    for p in parts():
        rows[p["manufacturer"]] = rows.get(p["manufacturer"], 0) + 1
    return [{"name": k, "count": v} for k, v in sorted(rows.items(), key=lambda kv: (-kv[1], kv[0]))]


def validate_all(today: _dt.date | None = None) -> list[str]:
    return validate_dataset(parts(), sources(), pairs(), today=today)


def validate_dataset(parts_list, sources_doc, pairs_list, today=None) -> list[str]:
    errors: list[str] = []
    today = today or _dt.date.today()
    src_records = sources_doc.get("sources", sources_doc) if isinstance(sources_doc, dict) else {}
    mpns = set()
    for p in parts_list:
        mpn = p.get("mpn", "<no-mpn>")
        for e in lr.validate_part(p, today):
            errors.append(f"part {mpn}: {e}")
        if mpn in mpns:
            errors.append(f"duplicate MPN: {mpn}")
        mpns.add(mpn)
        prov = p.get("provenance") or {}
        sk = prov.get("source_key")
        if sk not in src_records:
            errors.append(f"part {mpn}: provenance.source_key {sk!r} not found in sources.json")
        else:
            src = src_records[sk]
            for f in ("datasheet_url", "revision", "document_id", "sha256"):
                if prov.get(f) != src.get(f):
                    errors.append(f"part {mpn}: {f} differs from sources.json[{sk}]")
    seen = set()
    for pair in pairs_list:
        a, b = pair.get("a"), pair.get("b")
        key = tuple(sorted((str(a), str(b))))
        if key in seen:
            errors.append(f"duplicate pair: {a} - {b}")
        seen.add(key)
        if a not in mpns or b not in mpns:
            errors.append(f"pair references unknown MPN: {a} - {b}")
        for field, ea, eb in (("a_to_b", a, b), ("b_to_a", b, a)):
            vd = pair.get(field)
            if vd is None:
                continue
            for e in lr.validate_pair_verdict(vd, today):
                errors.append(f"pair {a} -> {b} ({field}): {e}")
            if vd.get("a") != ea or vd.get("b") != eb:
                errors.append(f"pair {a} -> {b} ({field}): verdict endpoints mismatch")
    for name, doc in (("parts", parts_list), ("sources", sources_doc), ("pairs", pairs_list)):
        if doc is None:
            continue
        for h in lr._find_forbidden(doc):
            errors.append(f"{name}: forbidden commercial field {h}")
    return errors


# ---------------------------------------------------------------------------
# MCP tool adapter (family ldo_sot223)
# ---------------------------------------------------------------------------

def _with_stale_in_tool_result(result: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    if not isinstance(result, dict):
        return result
    if isinstance(result.get("verdict"), dict):
        result["verdict"] = with_dynamic_stale(result["verdict"], today)
    if isinstance(result.get("results"), list):
        result["results"] = [with_dynamic_stale(v, today) if isinstance(v, dict) and "verdict" in v else v
                             for v in result["results"]]
    return result


def _not_found(mpn: str, kind: str = "part") -> dict[str, Any]:
    return {"ok": False, "error": "not_found", "mpn": mpn, "family": FAMILY,
            "message": f"{kind} not found in the SOT-223 LDO dataset: {mpn}",
            "advisory_only": True, "price_stock": "not_provided"}


def find_alternatives(mpn: str, include_blocked: bool = False, limit: int = 10,
                      today: _dt.date | None = None) -> dict[str, Any]:
    by_mpn = _data()["by_mpn"]
    a = by_mpn.get(mpn)
    if a is None:
        return _not_found(mpn)
    verdicts: list[dict[str, Any]] = []
    for p in pairs():
        for field in ("a_to_b", "b_to_a"):
            vd = p.get(field)
            if vd and vd.get("a") == mpn:
                v = with_dynamic_stale(dict(vd), today)
                v["candidate_basis"] = p.get("candidate_basis")
                v["pair_id"] = p.get("pair_id")
                v["pair_slug"] = pair_slug(p)
                verdicts.append(v)
    rejected_traps = [{"mpn": v["b"], "risk_codes": [c for c in v["risk_codes"] if c in lr.BLOCKING_CODES],
                       "reason": "; ".join(f"{c}: {lr.RISK_CODES.get(c, {}).get('description', '')}" for c in v["risk_codes"] if c in lr.BLOCKING_CODES)}
                      for v in verdicts if v["verdict"] == "INCOMPATIBLE_BLOCKED"][:5]
    if not include_blocked:
        verdicts = [v for v in verdicts if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    verdicts.sort(key=lambda v: (_GRADE_ORDER.get(v["verdict"], 99), len(v.get("risk_codes") or []), v["b"]))
    return {
        "ok": True, "mpn": mpn, "family": FAMILY,
        "category": "SOT-223-3 LDO linear voltage regulator (fixed / adjustable)",
        "count": len(verdicts[:limit]),
        "results": verdicts[:limit],
        "rejected_traps": rejected_traps,
        "advisory_only": True, "candidate_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
        "distributor_lookup": "Use official distributor search links; prices/stock are not stored by this dataset.",
    }


def verify(mpn_a: str, mpn_b: str, today: _dt.date | None = None) -> dict[str, Any]:
    by_mpn = _data()["by_mpn"]
    if mpn_a not in by_mpn:
        return _not_found(mpn_a)
    if mpn_b not in by_mpn:
        return _not_found(mpn_b)
    verdict = lr.evaluate_pair(by_mpn[mpn_a], by_mpn[mpn_b], today=today)
    return {"ok": True, "mpn_a": mpn_a, "mpn_b": mpn_b, "family": FAMILY, "verdict": verdict,
            "advisory_only": True, "disclaimer": ADVISORY_TEXT, "price_stock": "not_provided"}


def _explain_from_verdict(mpn_a: str, mpn_b: str, vd: dict[str, Any]) -> dict[str, Any]:
    lines: list[str] = [f"{mpn_a} -> {mpn_b}: {vd['verdict']}"]
    for d in vd.get("differences") or []:
        lines.append(f"- {d.get('label', d.get('metric'))}: A={d.get('a')} B={d.get('b')} ({d.get('direction')})"
                     + (f" — {d['note']}" if d.get("note") else ""))
    if not vd.get("differences"):
        lines.append("- No parametric or rating difference beyond the equivalence band.")
    if vd.get("risk_codes"):
        lines.append("Risk codes: " + ", ".join(vd["risk_codes"]))
    for w in vd.get("diff_warnings") or []:
        lines.append(f"Warning [{w['code']}] {w['metric']}: A={w['target_value']} B={w['candidate_value']} — {w['message']}")
    return {"ok": True, "mpn_a": mpn_a, "mpn_b": mpn_b, "family": FAMILY,
            "verdict": vd["verdict"], "explanation": "\n".join(lines),
            "differences": vd.get("differences", []), "diff_warnings": vd.get("diff_warnings", []),
            "risk_codes": vd.get("risk_codes", []), "evidence": vd.get("evidence", []),
            "stale": vd.get("stale"), "matched_dropout_current_a": vd.get("matched_dropout_current_a"),
            "advisory_only": True, "candidate_only": True, "disclaimer": ADVISORY_TEXT,
            "price_stock": "not_provided"}


def explain(mpn_a: str, mpn_b: str, today: _dt.date | None = None) -> dict[str, Any]:
    res = verify(mpn_a, mpn_b, today=today)
    if not res.get("ok"):
        return res
    return _explain_from_verdict(mpn_a, mpn_b, res["verdict"])


# ---------------------------------------------------------------------------
# Health / sitemap
# ---------------------------------------------------------------------------

def ldo_health() -> dict[str, Any]:
    d = _data()
    return {
        "family": FAMILY,
        "dataset_version": d["dataset_version"],
        "parts": len(parts()),
        "sources": len(sources()),
        "pairs": len(pairs()),
        "directed_verdicts": len(pairs()) * 2,
        "grade_counts_directed": grade_counts_directed(),
        "manufacturers": len(manufacturers()),
        "verified_at": _verified_at(),
        "stale_after_days": STALE_AFTER_DAYS,
        "stale_parts_today": stale_count(),
        "curated_compare_pages": len(curated_compare_pairs()),
        "hub": HUB_PATH,
        "price_stock": "not_provided",
        "advisory_only": True,
        "mcp_family": "ldo_sot223",
    }


def ldo_sitemap_paths() -> list[tuple[str, str, str]]:
    """(path, priority, changefreq): hub (1) + 24 MPN pages + 16 curated comparisons = 41 URLs."""
    out: list[tuple[str, str, str]] = [(HUB_PATH, "0.9", "weekly")]
    for p in parts():
        out.append((part_path(p["mpn"]), "0.8", "weekly"))
    for pr in curated_compare_pairs():
        out.append((pair_path(pr), "0.7", "weekly"))
    return out
