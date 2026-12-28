"""SOIC-8 MOSFET pin-to-pin replacement service (family ``mosfet_soic8``) for AI Mall v0.15.0.

Additive family next to the SOIC-8 dual op-amp dataset (``semi_mcp``):

  * data lives in ``data/semi/mosfet/{parts,pairs,sources}.json`` (isolated folder),
  * the same three MCP tools (find_pin_compatible_alternatives, verify_replacement,
    explain_replacement_differences) dispatch here when the MPN belongs to this family
    (``family="auto"`` default, or ``family="mosfet_soic8"``),
  * human pages: /en/semi/mosfet (hub), /en/semi/{mpn} (part), /en/semi/compare/{a}-vs-{b}.

Data policy identical to the op-amp dataset: manufacturer-datasheet facts with provenance
only; NO distributor price, stock or lead time (``price_stock: "not_provided"`` on every
record, ``advisory_only: true`` on every verdict); verification older than 90 days is stale.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any

from semi_pin2pin import mosfet_rules as mr
from semi_pin2pin.schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES

DATA_DIR = Path(__file__).resolve().parent / "data" / "semi" / "mosfet"
FAMILY = mr.FAMILY
HUB_PATH = "/en/semi/mosfet"

# Curated comparison pairs (pair_id) — the only MOSFET compare pages listed in sitemap.xml
# (the other pairs are linked from the hub and the part pages for crawl-budget control).
CURATED_COMPARE_IDS: tuple[str, ...] = (
    "M001",  # Si4410BDY vs Si4420BDY
    "M002",  # Si4410BDY vs IRF7413TRPBF
    "M004",  # Si4410BDY vs FDS6680A
    "M005",  # Si4410BDY vs FDS6690A
    "M006",  # Si4410BDY vs AO4406A
    "M012",  # IRF7413TRPBF vs FDS6680A
    "M015",  # Si4435DDY vs IRF7416TRPBF
    "M017",  # Si4435DDY vs FDS6675BZ
    "M018",  # Si4435DDY vs AO4407A
    "M019",  # Si4435DDY vs FDS4435BZ
    "M023",  # Si4932DY vs IRF7313TRPBF
    "M030",  # Si4925BDY vs AO4805
    "M032",  # IRF7319TRPBF vs Si4532ADY
    "M033",  # IRF7319TRPBF vs AO4606
    "M035",  # Si4410BDY vs Si4435DDY (trap: N vs P)
    "M036",  # Si4410BDY vs IRF7313TRPBF (trap: single vs dual)
)

GRADE_INFO: dict[str, dict[str, str]] = {
    "EXACT_DROP_IN_CANDIDATE": {
        "short": "Exact drop-in candidate",
        "badge": "ok",
        "rule": "Same SOIC-8 pinout, same configuration and polarity, candidate VDS/VGS/ID ratings cover the original, logic-level drive holds, and every compared parameter (matched-VGS Rds(on), Qg, Ciss, VGS(th), thermal) is within ±10% (or no worse).",
    },
    "UPGRADE_CANDIDATE": {
        "short": "Upgrade candidate",
        "badge": "ok",
        "rule": "No blocking or check item, and at least one rating improves by ≥10%: lower matched-VGS Rds(on), higher VDS or VGS, ≥10% more ID, wider temperature range, or lower RthJA.",
    },
    "PARAMETRIC_NEAR_CHECK_REQUIRED": {
        "short": "Parametric near — check required",
        "badge": "warn",
        "rule": "Pin- and rating-compatible, but a compared parameter is worse beyond tolerance (Rds(on) >+10%, Qg/Ciss >+30%, RthJA >+10%, VGS(th) shift >0.5 V), an Rds(on) test condition does not overlap, a protection feature is lost, or a value is unknown (null).",
    },
    "INCOMPATIBLE_BLOCKED": {
        "short": "Incompatible — blocked",
        "badge": "bad",
        "rule": "Package/exposed pad, configuration, channel polarity, pinout or body diode differs, VDS or VGS rating is insufficient, ID is >10% lower, logic-level drive fails, junction temperature range is narrower, or AEC-Q100 is lost.",
    },
}

RISK_LABELS: dict[str, str] = {
    "NOT_A_MOSFET": "Not a SOIC-8 MOSFET",
    "PACKAGE_MISMATCH": "Package mismatch",
    "EXPOSED_PAD_MISMATCH": "Exposed pad differs",
    "CONFIG_MISMATCH": "Configuration mismatch",
    "CHANNEL_POLARITY_MISMATCH": "Channel polarity mismatch",
    "PINOUT_MISMATCH": "Pinout mismatch",
    "BODY_DIODE_MISMATCH": "Body diode mismatch",
    "VDS_INSUFFICIENT": "VDS rating insufficient",
    "VGS_RATING_INSUFFICIENT": "VGS rating insufficient",
    "ID_INSUFFICIENT": "ID insufficient",
    "LOGIC_LEVEL_DRIVE_FAIL": "Logic-level drive fails",
    "TEMP_RANGE_INSUFFICIENT": "Temperature range narrower",
    "AEC_Q100_MISSING": "AEC-Q100 missing",
    "CROSS_FAMILY_MISMATCH": "Cross-family mismatch",
    "RDS_ON_CONDITION_MISMATCH": "Rds(on) VGS condition mismatch",
    "RDS_ON_HIGHER": "Rds(on) higher",
    "QG_MUCH_HIGHER": "Qg much higher",
    "CISS_MUCH_HIGHER": "Ciss much higher",
    "VGS_TH_SHIFT": "VGS(th) window shift",
    "THERMAL_RTH_WORSE": "RthJA worse",
    "ID_MARGIN_LOWER": "ID margin lower",
    "ID_CONDITION_MISMATCH": "ID condition mismatch",
    "SCHOTTKY_MISSING": "Integrated Schottky missing",
    "ESD_GATE_MISSING": "Gate ESD protection missing",
    "PARAM_UNKNOWN": "Parameter unknown (null)",
    "LIFECYCLE_RISK": "Lifecycle risk",
    "STALE_SOURCE": "Stale source (>90 days)",
    "VDS_MARGIN": "VDS rating higher",
    "VGS_MARGIN": "VGS rating higher",
    "ID_MARGIN": "ID margin higher",
    "TEMP_RANGE_WIDER": "Temperature range wider",
}

METRIC_LABELS: dict[str, str] = {
    "vds_max_v": "VDS rating",
    "vgs_max_v": "VGS rating",
    "id_cont_25c_a": "Continuous drain current (25 °C)",
    "rth_ja_steady_c_per_w": "Thermal resistance RthJA",
    "qg_total_nc": "Total gate charge Qg",
    "ciss_pf": "Input capacitance Ciss",
    "vgs_th_range_v": "VGS(th) range",
    "pinout_equivalence": "Pin-to-pin function map",
    "package": "Package",
    "config": "Configuration",
    "channel_type": "Channel polarity",
    "pinout_signature": "Pinout signature",
    "tj_min_c": "Junction temperature (min)",
    "tj_max_c": "Junction temperature (max)",
    "lifecycle.status": "Lifecycle status",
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
        for e in mr.validate_part(p, today):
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
            for e in mr.validate_pair_verdict(vd, today):
                errors.append(f"pair {a} -> {b} ({field}): {e}")
            if vd.get("a") != ea or vd.get("b") != eb:
                errors.append(f"pair {a} -> {b} ({field}): verdict endpoints mismatch")
    for name, doc in (("parts", parts_list), ("sources", sources_doc), ("pairs", pairs_list)):
        if doc is None:
            continue
        for h in mr._find_forbidden(doc):
            errors.append(f"{name}: forbidden commercial field {h}")
    return errors


# ---------------------------------------------------------------------------
# MCP tool adapter (family mosfet_soic8)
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
            "message": f"{kind} not found in the SOIC-8 MOSFET dataset: {mpn}",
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
    rejected_traps = [{"mpn": v["b"], "risk_codes": [c for c in v["risk_codes"] if c in mr.BLOCKING_CODES],
                       "reason": "; ".join(f"{c}: {mr.RISK_CODES.get(c, {}).get('description', '')}" for c in v["risk_codes"] if c in mr.BLOCKING_CODES)}
                      for v in verdicts if v["verdict"] == "INCOMPATIBLE_BLOCKED"][:5]
    if not include_blocked:
        verdicts = [v for v in verdicts if v["verdict"] != "INCOMPATIBLE_BLOCKED"]
    verdicts.sort(key=lambda v: (_GRADE_ORDER.get(v["verdict"], 99), len(v.get("risk_codes") or []), v["b"]))
    return {
        "ok": True, "mpn": mpn, "family": FAMILY,
        "category": "SOIC-8 MOSFET (single / dual / complementary)",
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
    verdict = mr.evaluate_pair(by_mpn[mpn_a], by_mpn[mpn_b], today=today)
    return {"ok": True, "mpn_a": mpn_a, "mpn_b": mpn_b, "family": FAMILY, "verdict": verdict,
            "advisory_only": True, "disclaimer": ADVISORY_TEXT, "price_stock": "not_provided"}


def _explain_from_verdict(mpn_a: str, mpn_b: str, vd: dict[str, Any]) -> dict[str, Any]:
    lines: list[str] = [f"{mpn_a} -> {mpn_b}: {vd['verdict']}"]
    for d in vd.get("differences") or []:
        lines.append(f"- {d.get('label', d.get('metric'))}: A={d.get('a')} B={d.get('b')} ({d.get('direction')})"
                     + (f" — {d['note']}" if d.get("note") else ""))
    if not vd.get("differences"):
        lines.append("- No parametric or rating difference beyond the +/-10% equivalence band.")
    if vd.get("risk_codes"):
        lines.append("Risk codes: " + ", ".join(vd["risk_codes"]))
    for w in vd.get("diff_warnings") or []:
        lines.append(f"Warning [{w['code']}] {w['metric']}: A={w['target_value']} B={w['candidate_value']} — {w['message']}")
    return {"ok": True, "mpn_a": mpn_a, "mpn_b": mpn_b, "family": FAMILY,
            "verdict": vd["verdict"], "explanation": "\n".join(lines),
            "differences": vd.get("differences", []), "diff_warnings": vd.get("diff_warnings", []),
            "risk_codes": vd.get("risk_codes", []), "evidence": vd.get("evidence", []),
            "stale": vd.get("stale"), "matched_vgs_v": vd.get("matched_vgs_v"),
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

def mosfet_health() -> dict[str, Any]:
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
        "mcp_family": "mosfet_soic8",
    }


def mosfet_sitemap_paths() -> list[tuple[str, str, str]]:
    """(path, priority, changefreq): hub (1) + 26 MPN pages + 16 curated comparisons = 43 URLs."""
    out: list[tuple[str, str, str]] = [(HUB_PATH, "0.9", "weekly")]
    for p in parts():
        out.append((part_path(p["mpn"]), "0.8", "weekly"))
    for pr in curated_compare_pairs():
        out.append((pair_path(pr), "0.7", "weekly"))
    return out
