"""Semiconductor pin-to-pin replacement service (SOIC-8 dual op-amps) for AI Mall v0.13.0.

Bridges the verified stage-1 dataset (`semi_pin2pin` package + `data/semi/`) to:
  * the human web pages under /en/semi/... (semi_pages.py),
  * the remote MCP server (3 extra tools: find_pin_compatible_alternatives,
    verify_replacement, explain_replacement_differences),
  * sitemap.xml / llms.txt / index.md / /health.

Data policy (unchanged from stage 1): manufacturer-datasheet facts with
provenance only; NO distributor price, stock or lead time (every record carries
``price_stock: "not_provided"`` and every verdict ``advisory_only: true`` with
the standard disclaimer); a datasheet verification older than 90 days is stale
and is flagged dynamically at request time.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any

from semi_pin2pin import loading as _loading
from semi_pin2pin import schema as _schema
from semi_pin2pin import tools_api as _tools
from semi_pin2pin.schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES

DATA_DIR = Path(__file__).resolve().parent / "data" / "semi"

SEMI_TOOL_NAMES: tuple[str, ...] = (
    "find_pin_compatible_alternatives",
    "verify_replacement",
    "explain_replacement_differences",
)
# Gemini (G-34) aliases from the 3-agent agreement
SEMI_TOOL_ALIASES: dict[str, str] = {
    "semi_find_pin_compatible": "find_pin_compatible_alternatives",
    "semi_diff_two_parts": "explain_replacement_differences",
}

# Curated popular comparison pairs (pair_id in data/semi/pairs.json) — these get
# their own indexed /en/semi/compare/{a}-vs-{b} pages and sitemap entries.
CURATED_COMPARE_IDS: tuple[str, ...] = (
    "P001",  # LM358DR vs LM358ADR
    "P002",  # LM358DR vs LM358BIDR
    "P008",  # LM358DR vs LM2904DR
    "P009",  # LM358DR vs LM258DR
    "P015",  # NE5532DR vs NE5532ADR
    "P018",  # TL072CDR vs TL082CDR
    "P028",  # OPA2192IDR vs OPA2197IDR
    "P032",  # LMV358IDR vs MCP6002-I/SN
    "P033",  # MCP6002-I/SN vs MCP6002-E/SN
    "P034",  # MCP6022-I/SN vs MCP6022-E/SN
    "P042",  # TL072CDT vs TL082CDT
    "P045",  # BA4558FJ-E2 vs BA4558RFJ-E2
    "P048",  # LM358DR2G vs LM358DR
    "P050",  # MC33078DR2G vs MC33078DT
    "P051",  # LM358DR vs LM358DT
    "P057",  # NE5532DR vs MC33078DT
    "P059",  # NE5532DR vs OPA2134UA
    "P061",  # NE5532DR vs TL072CDR
    "P062",  # TL072CDR vs TL072CDT
    "P067",  # OPA2134UA vs AD8599ARZ
    "P082",  # AD822ARZ vs OPA2134UA
    "P086",  # MC33078DR2G vs NE5532DR
)

# Grade metadata (English-first; the canonical enum stays as in the engine)
GRADE_INFO: dict[str, dict[str, str]] = {
    "EXACT_DROP_IN_CANDIDATE": {
        "short": "Exact drop-in candidate",
        "badge": "ok",
        "rule": "Same SOIC-8 pinout, dual, same output stage; candidate supply range covers the original; every compared parameter within ±10% (equal or better); same input stage type.",
    },
    "UPGRADE_CANDIDATE": {
        "short": "Upgrade candidate",
        "badge": "ok",
        "rule": "Structure conditions met, no parameter worse beyond ±10%, and at least one parameter >25% better, a wider supply/temperature range, or rail-to-rail gained.",
    },
    "PARAMETRIC_NEAR_CHECK_REQUIRED": {
        "short": "Parametric near — check required",
        "badge": "warn",
        "rule": "Pin- and supply-compatible, but a compared parameter is worse by >10%, a feature is lost, the temperature range is narrower, the input stage type differs, or a value is unknown (null).",
    },
    "INCOMPATIBLE_BLOCKED": {
        "short": "Incompatible — blocked",
        "badge": "bad",
        "rule": "Package, pinout, channel count or output stage differs, the candidate is not unity-gain stable, or its supply range does not cover the original’s operating range.",
    },
}

RISK_LABELS: dict[str, str] = {
    "PACKAGE_MISMATCH": "Package mismatch",
    "PINOUT_MISMATCH": "Pinout mismatch",
    "CHANNEL_COUNT_MISMATCH": "Channel count mismatch",
    "OUTPUT_TYPE_MISMATCH": "Output stage mismatch",
    "NOT_UNITY_GAIN_STABLE": "Not unity-gain stable",
    "SUPPLY_RANGE_NOT_COVERING": "Supply range not covering",
    "NOT_DUAL_OP_AMP": "Not a dual op-amp",
    "GBW_LOWER": "Gain-bandwidth lower",
    "SLEW_RATE_LOWER": "Slew rate lower",
    "VOS_HIGHER": "Offset voltage higher",
    "INPUT_BIAS_HIGHER": "Input bias current higher",
    "IQ_HIGHER": "Quiescent current higher",
    "RRI_LOST": "Rail-to-rail input lost",
    "RRO_LOST": "Rail-to-rail output lost",
    "TEMP_RANGE_NARROWER": "Temperature range narrower",
    "INPUT_TYPE_DIFFERENT": "Input stage type differs",
    "PARAM_UNKNOWN": "Parameter unknown (null)",
    "STALE_SOURCE": "Stale source (>90 days)",
    "INPUT_TYPE_UPGRADE_NOTE": "Input stage type differs",
    "SUPPLY_RANGE_WIDER": "Supply range wider",
    "TEMP_RANGE_WIDER": "Temperature range wider",
}

METRIC_LABELS: dict[str, str] = {
    "gbw_mhz": "Gain-bandwidth product",
    "slew_rate_v_per_us": "Slew rate",
    "vos_max_mv": "Input offset voltage (max)",
    "iq_per_amp_ua": "Quiescent current per amplifier",
    "ib_na": "Input bias current",
    "supply_range_v": "Supply voltage range (total V+ − V−)",
    "temp_range_c": "Operating temperature range",
    "input_type": "Input stage type",
    "output_type": "Output stage",
    "pinout": "Pin-to-pin function map",
    "channels": "Channel count",
    "category": "Category",
    "package": "Package",
    "unity_gain_stable": "Unity-gain stable",
    "rail_to_rail_input": "Rail-to-rail input",
    "rail_to_rail_output": "Rail-to-rail output",
}

_GRADE_ORDER = {g: i for i, g in enumerate(VERDICT_GRADES)}

_CACHE: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Loading / lookup
# ---------------------------------------------------------------------------

def mpn_slug(mpn: str) -> str:
    """URL-safe slug for an MPN (slashes in MCP6002-I/SN become '-')."""
    return str(mpn).replace("/", "-")


def _file_sig() -> tuple[float, float, float]:
    return tuple((DATA_DIR / n).stat().st_mtime for n in ("parts.json", "pairs.json", "sources.json"))  # type: ignore[return-value]


def _data() -> dict[str, Any]:
    sig = _file_sig()
    if _CACHE.get("sig") != sig:
        parts = _loading.load_parts(DATA_DIR / "parts.json")
        pairs = _loading.load_pairs(DATA_DIR / "pairs.json")
        sources_doc = _loading.load_sources(DATA_DIR / "sources.json")
        parts_doc = json.loads((DATA_DIR / "parts.json").read_text(encoding="utf-8"))
        pairs_doc = json.loads((DATA_DIR / "pairs.json").read_text(encoding="utf-8"))
        by_mpn = {p["mpn"]: p for p in parts}
        by_slug: dict[str, str] = {}
        lookup: dict[str, str] = {}
        for m in by_mpn:
            sl = mpn_slug(m)
            by_slug[sl] = m
            lookup[m.lower()] = m
            lookup[sl.lower()] = m
        pair_by_id = {p["pair_id"]: p for p in pairs}
        pair_by_key = {}
        for p in pairs:
            pair_by_key[frozenset((p["a"], p["b"]))] = p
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


def dataset_meta() -> dict[str, Any]:
    d = _data()
    return {"dataset_version": d["dataset_version"], "built_at": d["built_at"],
            "evaluated_at": d["evaluated_at"], "verified_at": _verified_at()}


def resolve_mpn(value: Any) -> str | None:
    """Accept an exact MPN, a slug (MCP6002-I-SN) or any case variant."""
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
    """Resolve a pair from either slug or MPN endpoints; order-independent."""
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
    dates = []
    for p in parts():
        v = (p.get("provenance") or {}).get("verified_at")
        if v:
            dates.append(str(v)[:10])
    return min(dates) if dates else None


# ---------------------------------------------------------------------------
# Dynamic 90-day staleness
# ---------------------------------------------------------------------------

def _stale_doc(a: dict[str, Any], b: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    sa = _schema.stale_info(a, today)
    sb = _schema.stale_info(b, today)
    any_stale = bool(sa["stale"] or sb["stale"])
    warning = None
    if any_stale:
        warning = ("Datasheet verification is older than 90 days for "
                   + ", ".join(x for x, s in (("A", sa), ("B", sb)) if s["stale"])
                   + "; re-verify against the current datasheet.")
    return {"a": sa, "b": sb, "any_stale": any_stale, "warning": warning}


def with_dynamic_stale(vd: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    """Return a copy of a stored verdict with the 90-day staleness recomputed for today."""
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
    """Verdicts where ``mpn`` is the original (a) and the other part is the candidate (b)."""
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
    """Verdicts where ``mpn`` is the candidate (b) replacing some other part (a)."""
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
    return sum(1 for p in parts() if _schema.stale_info(p, today)["stale"])


def manufacturers() -> list[dict[str, Any]]:
    rows: dict[str, int] = {}
    for p in parts():
        rows[p["manufacturer"]] = rows.get(p["manufacturer"], 0) + 1
    return [{"name": k, "count": v} for k, v in sorted(rows.items(), key=lambda kv: (-kv[1], kv[0]))]


# ---------------------------------------------------------------------------
# MCP tool adapter
# ---------------------------------------------------------------------------

def _with_stale_in_tool_result(result: dict[str, Any], today: _dt.date | None = None) -> dict[str, Any]:
    """Recompute staleness for verdicts carried inside a tools_api response."""
    if not isinstance(result, dict):
        return result
    if isinstance(result.get("verdict"), dict):
        result["verdict"] = with_dynamic_stale(result["verdict"], today)
    if isinstance(result.get("results"), list):
        fixed = []
        for v in result["results"]:
            fixed.append(with_dynamic_stale(v, today) if isinstance(v, dict) and "verdict" in v else v)
        result["results"] = fixed
    return result


def _cross_family_verdict(mpn_a: str, mpn_b: str, fam_a: str, fam_b: str) -> dict[str, Any]:
    """v0.15.0 — one op-amp and one MOSFET: never a replacement; returned as a blocked verdict."""
    today = _dt.date.today().isoformat()
    label = {FAMILY_OPAMP: "SOIC-8 dual op-amp", FAMILY_MOSFET: "SOIC-8 MOSFET", FAMILY_LDO: "SOT-223 LDO linear regulator"}
    return {
        "family": "cross_family",
        "a": mpn_a, "b": mpn_b,
        "verdict": "INCOMPATIBLE_BLOCKED",
        "blocking": True,
        "candidate_only": True,
        "differences": [{"metric": "family", "label": "Device family", "a": fam_a, "b": fam_b, "direction": "incompatible",
                         "note": f"{mpn_a} is a {label.get(fam_a, fam_a)}; {mpn_b} is a {label.get(fam_b, fam_b)} — different device families cannot replace each other"}],
        "risk_codes": ["CROSS_FAMILY_MISMATCH"],
        "evidence": [],
        "diff_warnings": [],
        "matched_vgs_v": None,
        "null_reason": {},
        "stale": {"a": {"verified_at": None, "age_days": None, "stale": False, "threshold_days": STALE_AFTER_DAYS},
                  "b": {"verified_at": None, "age_days": None, "stale": False, "threshold_days": STALE_AFTER_DAYS},
                  "any_stale": False, "warning": None},
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
        "evaluated_at": today,
    }


FAMILY_OPAMP = "opamp_soic8_dual"
FAMILY_MOSFET = "mosfet_soic8"
FAMILY_LDO = "ldo_sot223"
_FAMILIES = ("auto", FAMILY_OPAMP, FAMILY_MOSFET, FAMILY_LDO)


def semi_tool(name: str, args: dict[str, Any] | None = None, base: str = "") -> dict[str, Any]:
    """Dispatch one of the three semi MCP tools. Raises ValueError on bad input.

    v0.16.0 — family dispatch: ``family`` = "auto" (default) | "opamp_soic8_dual" | "mosfet_soic8" | "ldo_sot223".
    Existing op-amp calls without ``family`` keep returning the same op-amp response (additive
    ``family`` field only). A MOSFET MPN is routed to the MOSFET dataset; a mixed op-amp ↔ MOSFET
    pair returns INCOMPATIBLE_BLOCKED with CROSS_FAMILY_MISMATCH instead of an error.
    """
    import semi_mosfet as mos
    import semi_ldo as ldo

    canonical = SEMI_TOOL_ALIASES.get(name, name)
    a = dict(args or {})
    parts_list = parts()
    pairs_list = pairs()
    b = (base or "").rstrip("/")
    family = str(a.get("family") or "auto").strip().lower()
    if family not in _FAMILIES:
        raise ValueError("'family' must be one of: auto, opamp_soic8_dual, mosfet_soic8, ldo_sot223.")

    def _need(key: str) -> str:
        v = a.get(key)
        if v is None or not str(v).strip():
            raise ValueError(f"Missing required argument '{key}'. Example: LM358DR (op-amp, see {b}/en/semi.md), Si4410BDY (MOSFET, see {b}/en/semi/mosfet.md) or LM1117MP-3.3/NOPB (LDO, see {b}/en/semi/ldo.md).")
        return str(v).strip()

    if canonical == "find_pin_compatible_alternatives":
        raw = _need("mpn")
        include_blocked = bool(a.get("include_blocked", False))
        try:
            limit = int(a.get("limit", 10))
        except (TypeError, ValueError):
            raise ValueError("'limit' must be a whole number (1-50).")
        limit = max(1, min(limit, 50))
        op_mpn = resolve_mpn(raw)
        mo_mpn = mos.resolve_mpn(raw)
        use_mos = (family == FAMILY_MOSFET) or (family == "auto" and not op_mpn and bool(mo_mpn))
        if use_mos:
            if not mo_mpn:
                return {"ok": False, "error": "not_found", "mpn": raw, "family": FAMILY_MOSFET,
                        "message": f"not found in the SOIC-8 MOSFET dataset: {raw}",
                        "advisory_only": True, "price_stock": "not_provided"}
            res = mos.find_alternatives(mo_mpn, include_blocked=include_blocked, limit=limit)
            res["tool"] = canonical
            res["dataset"] = "SOIC-8 MOSFETs (26 MPNs, 40 curated pairs)"
            res["evidence_url"] = f"{b}{mos.part_path(mo_mpn)}"
            res["index_url"] = f"{b}{mos.HUB_PATH}"
            res["compare_url_template"] = f"{b}/en/semi/compare/{{a}}-vs-{{b}}"
            urls = []
            for v in res.get("results", []):
                if isinstance(v, dict) and v.get("pair_slug"):
                    v["compare_url"] = f"{b}/en/semi/compare/{v['pair_slug']}"
                    urls.append(v["compare_url"])
            res["page_urls"] = urls
            return res
        ldo_mpn = ldo.resolve_mpn(raw)
        use_ldo = (family == FAMILY_LDO) or (family == "auto" and not op_mpn and not mo_mpn and bool(ldo_mpn))
        if use_ldo:
            if not ldo_mpn:
                return {"ok": False, "error": "not_found", "mpn": raw, "family": FAMILY_LDO,
                        "message": f"not found in the SOT-223 LDO dataset: {raw}",
                        "advisory_only": True, "price_stock": "not_provided"}
            res = ldo.find_alternatives(ldo_mpn, include_blocked=include_blocked, limit=limit)
            res["tool"] = canonical
            res["dataset"] = "SOT-223 LDO regulators (24 MPNs, 36 curated pairs)"
            res["evidence_url"] = f"{b}{ldo.part_path(ldo_mpn)}"
            res["index_url"] = f"{b}{ldo.HUB_PATH}"
            res["compare_url_template"] = f"{b}/en/semi/compare/{{a}}-vs-{{b}}"
            urls = []
            for v in res.get("results", []):
                if isinstance(v, dict) and v.get("pair_slug"):
                    v["compare_url"] = f"{b}/en/semi/compare/{v['pair_slug']}"
                    urls.append(v["compare_url"])
            res["page_urls"] = urls
            return res
        if family == FAMILY_LDO:
            return {"ok": False, "error": "not_found", "mpn": raw, "family": FAMILY_LDO,
                    "message": f"not found in the SOT-223 LDO dataset: {raw}",
                    "advisory_only": True, "price_stock": "not_provided"}
        mpn = op_mpn or raw
        res = _tools.find_pin_compatible_alternatives(mpn, parts_list, pairs_list, include_blocked=include_blocked, limit=limit)
        res = _with_stale_in_tool_result(res)
        if res.get("ok"):
            res["family"] = FAMILY_OPAMP
            res["tool"] = canonical
            res["dataset"] = "SOIC-8 dual operational amplifiers (50 MPNs, 100 curated pairs)"
            res["evidence_url"] = f"{b}/en/semi/{mpn_slug(mpn)}"
            res["index_url"] = f"{b}/en/semi"
            res["compare_url_template"] = f"{b}/en/semi/compare/{{a}}-vs-{{b}}"
            urls = []
            for v in res.get("results", []):
                pr = find_pair(v.get("a"), v.get("b")) if isinstance(v, dict) else None
                if pr and isinstance(v, dict):
                    v["pair_id"] = pr["pair_id"]
                    v["pair_slug"] = pair_slug(pr)
                    v["compare_url"] = f"{b}{pair_path(pr)}"
                    urls.append(v["compare_url"])
            res["page_urls"] = urls
        return res

    if canonical in ("verify_replacement", "explain_replacement_differences"):
        raw_a, raw_b = _need("mpn_a"), _need("mpn_b")
        op_a, op_b = resolve_mpn(raw_a), resolve_mpn(raw_b)
        mo_a, mo_b = mos.resolve_mpn(raw_a), mos.resolve_mpn(raw_b)

        def _cross() -> dict[str, Any]:
            fa = FAMILY_OPAMP if op_a else FAMILY_MOSFET
            fb = FAMILY_OPAMP if op_b else FAMILY_MOSFET
            vd = _cross_family_verdict(raw_a, raw_b, fa, fb)
            out: dict[str, Any] = {"ok": True, "mpn_a": raw_a, "mpn_b": raw_b, "family": "cross_family", "verdict": vd,
                                   "advisory_only": True, "disclaimer": ADVISORY_TEXT, "price_stock": "not_provided"}
            if canonical == "explain_replacement_differences":
                out["verdict"] = vd["verdict"]
                out["explanation"] = (f"{raw_a} -> {raw_b}: INCOMPATIBLE_BLOCKED (CROSS_FAMILY_MISMATCH). "
                                      f"{vd['differences'][0]['note']}.")
                out["differences"] = vd["differences"]
                out["risk_codes"] = vd["risk_codes"]
                out["evidence"] = []
                out["stale"] = vd["stale"]
            return out

        ldo_a, ldo_b = ldo.resolve_mpn(raw_a), ldo.resolve_mpn(raw_b)
        side_a = [f for f, v in ((FAMILY_OPAMP, op_a), (FAMILY_MOSFET, mo_a), (FAMILY_LDO, ldo_a)) if v]
        side_b = [f for f, v in ((FAMILY_OPAMP, op_b), (FAMILY_MOSFET, mo_b), (FAMILY_LDO, ldo_b)) if v]

        def _cross() -> dict[str, Any]:
            fa = side_a[0] if side_a else FAMILY_OPAMP
            fb = side_b[0] if side_b else FAMILY_MOSFET
            vd = _cross_family_verdict(raw_a, raw_b, fa, fb)
            out: dict[str, Any] = {"ok": True, "mpn_a": raw_a, "mpn_b": raw_b, "family": "cross_family", "verdict": vd,
                                   "advisory_only": True, "disclaimer": ADVISORY_TEXT, "price_stock": "not_provided"}
            if canonical == "explain_replacement_differences":
                out["verdict"] = vd["verdict"]
                out["explanation"] = (f"{raw_a} -> {raw_b}: INCOMPATIBLE_BLOCKED (CROSS_FAMILY_MISMATCH). "
                                      f"{vd['differences'][0]['note']}.")
                out["differences"] = vd["differences"]
                out["risk_codes"] = vd["risk_codes"]
                out["evidence"] = []
                out["stale"] = vd["stale"]
            return out

        def _not_found_ldo(missing: str) -> dict[str, Any]:
            return {"ok": False, "error": "not_found", "mpn": missing, "family": FAMILY_LDO,
                    "message": f"part not found in the SOT-223 LDO dataset: {missing}",
                    "advisory_only": True, "price_stock": "not_provided"}

        def _run_ldo() -> dict[str, Any]:
            fn = ldo.verify if canonical == "verify_replacement" else ldo.explain
            res = fn(ldo_a, ldo_b)
            if res.get("ok"):
                res["tool"] = canonical
                res["evidence_url"] = f"{b}{ldo.part_path(ldo_a)}"
                pair = ldo.find_pair(ldo_a, ldo_b)
                if pair:
                    res["compare_url"] = f"{b}{ldo.pair_path(pair)}"
                    res["pair_id"] = pair["pair_id"]
                else:
                    res["compare_url"] = None
                    res["note"] = "This pair is not in the 36 precomputed LDO pairs; the verdict was computed live from the two part records."
            return res

        use_mos = False
        if family == FAMILY_LDO:
            if ldo_a and ldo_b:
                return _run_ldo()
            if (ldo_a and (op_b or mo_b)) or (ldo_b and (op_a or mo_a)):
                return _cross()
            return _not_found_ldo(raw_a if not ldo_a else raw_b)
        if family == FAMILY_MOSFET:
            if mo_a and mo_b:
                use_mos = True
            elif (op_a or ldo_a) or (op_b or ldo_b):
                if (op_a or op_b or ldo_a or ldo_b):
                    return _cross()
            else:
                return {"ok": False, "error": "not_found", "mpn": raw_a if not mo_a else raw_b,
                        "message": f"part not found in the SOIC-8 MOSFET dataset: {raw_a if not mo_a else raw_b}",
                        "advisory_only": True, "price_stock": "not_provided"}
        elif family == FAMILY_OPAMP:
            if op_a and op_b:
                use_mos = False
            elif (mo_a or ldo_a) or (mo_b or ldo_b):
                return _cross()
            else:
                return {"ok": False, "error": "not_found", "mpn": raw_a if not op_a else raw_b,
                        "message": f"part not found in the SOIC-8 dual op-amp dataset: {raw_a if not op_a else raw_b}",
                        "advisory_only": True, "price_stock": "not_provided"}
        else:  # auto
            if len(side_a) == 1 and len(side_b) == 1:
                fam = side_a[0]
                if fam != side_b[0]:
                    return _cross()
                if fam == FAMILY_LDO:
                    return _run_ldo()
                use_mos = (fam == FAMILY_MOSFET)
            elif not side_a and not side_b:
                res = _tools.verify_replacement(raw_a, raw_b, parts_list)
                res = _with_stale_in_tool_result(res)
                return res
            elif side_a and side_b and set(side_a) != set(side_b):
                return _cross()
            else:
                # one side unknown (or ambiguous): keep v0.13 op-amp wording
                res = _tools.verify_replacement(raw_a, raw_b, parts_list)
                res = _with_stale_in_tool_result(res)
                if res.get("ok"):
                    return res
                return res

        if use_mos:
            fn = mos.verify if canonical == "verify_replacement" else mos.explain
            res = fn(mo_a, mo_b)
            if res.get("ok"):
                res["tool"] = canonical
                res["evidence_url"] = f"{b}{mos.part_path(mo_a)}"
                pair = mos.find_pair(mo_a, mo_b)
                if pair:
                    res["compare_url"] = f"{b}{mos.pair_path(pair)}"
                    res["pair_id"] = pair["pair_id"]
                else:
                    res["compare_url"] = None
                    res["note"] = "This pair is not in the 40 precomputed MOSFET pairs; the verdict was computed live from the two part records."
            return res

        mpn_a, mpn_b = op_a or raw_a, op_b or raw_b
        fn = _tools.verify_replacement if canonical == "verify_replacement" else _tools.explain_replacement_differences
        res = _with_stale_in_tool_result(fn(mpn_a, mpn_b, parts_list))
        if res.get("ok"):
            res["family"] = FAMILY_OPAMP
            res["tool"] = canonical
            res["evidence_url"] = f"{b}/en/semi/{mpn_slug(mpn_a)}"
            pair = find_pair(mpn_a, mpn_b)
            if pair:
                res["compare_url"] = f"{b}{pair_path(pair)}"
                res["pair_id"] = pair["pair_id"]
            else:
                res["compare_url"] = None
                res["note"] = "This pair is not in the 100 precomputed pairs; the verdict was computed live from the two part records."
        return res

    raise ValueError(f"Unknown semi tool: {name}")


def semi_health() -> dict[str, Any]:
    """Compact summary for /health."""
    d = _data()
    return {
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
        "price_stock": "not_provided",
        "advisory_only": True,
        "endpoints": {
            "index": "/en/semi", "index_md": "/en/semi.md",
            "part": "/en/semi/{mpn}", "part_md": "/en/semi/{mpn}.md",
            "compare": "/en/semi/compare/{a}-vs-{b}", "compare_md": "/en/semi/compare/{a}-vs-{b}.md",
        },
        "mcp_tools": list(SEMI_TOOL_NAMES),
    }


def semi_sitemap_paths() -> list[tuple[str, str, str]]:
    """(path, priority, changefreq) for the semi section — index + 50 MPN pages + curated compares."""
    out: list[tuple[str, str, str]] = [("/en/semi", "0.9", "weekly")]
    for p in parts():
        out.append((part_path(p["mpn"]), "0.8", "weekly"))
    for pr in curated_compare_pairs():
        out.append((pair_path(pr), "0.7", "weekly"))
    return out
