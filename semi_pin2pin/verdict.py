"""Deterministic pin-to-pin replacement verdict engine (SOIC-8 dual op-amps).

The engine compares a candidate part (``b``) against an original part (``a``).

Grades
------
EXACT_DROP_IN_CANDIDATE
    Same SOIC-8 pinout/package/channels/output stage, candidate supply range
    covers the original's range, every compared parameter is within +/-10% of
    the original (or equal/better within that band) and the feature set and
    input stage type are identical.
UPGRADE_CANDIDATE
    Same structural constraints as EXACT, no parameter worse than the original
    beyond 10%, no feature lost, input stage type identical, and at least one
    parameter or feature is better by >25% (or a wider supply/temperature
    range / rail-to-rail feature is gained).
PARAMETRIC_NEAR_CHECK_REQUIRED
    Structurally pin-compatible and supply-covering, but at least one compared
    parameter is worse by >10%, a feature is lost, the temperature range is
    narrower, the input stage type differs, or a parameter is unknown.
INCOMPATIBLE_BLOCKED
    Package, pinout, channel count, output stage differ, the candidate is not
    unity-gain stable, or its supply range does not cover the original's.

All verdicts are ``advisory_only`` candidate judgments with per-metric
evidence (values + datasheet URLs + revisions) and risk codes.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional, Tuple

from .schema import (
    ADVISORY_TEXT,
    BLOCKING_CODES,
    CATEGORY,
    PACKAGE,
    RISK_CODES,
    STANDARD_SOIC8_DUAL_OPAMP_PINOUT,
    canonical_pinout,
    pinout_matches_standard,
    stale_info,
)

# Tolerances
WORSE_TOL = 0.10    # >10% worse -> "check required"
BETTER_TOL = 1.25   # >25% better -> "upgrade"
SUPPLY_EPS = 0.05   # V
TEMP_EPS = 0.5      # deg C

_HIGHER_IS_BETTER = [
    # field, label, unit, risk code when b is worse
    ("gbw_mhz", "Gain-bandwidth product", "MHz", "GBW_LOWER"),
    ("slew_rate_v_per_us", "Slew rate", "V/us", "SLEW_RATE_LOWER"),
]
_LOWER_IS_BETTER = [
    ("vos_max_mv", "Input offset voltage (max)", "mV", "VOS_HIGHER"),
    ("iq_per_amp_ua", "Quiescent current per amplifier", "uA", "IQ_HIGHER"),
]


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        if abs(value) >= 100:
            return f"{value:.0f}"
        if abs(value) >= 1:
            return f"{value:.3g}"
        return f"{value:.4g}"
    return str(value)


def _prov(part: Dict[str, Any]) -> Dict[str, Any]:
    return part.get("provenance") or {}


def _source(part: Dict[str, Any]) -> str:
    return _prov(part).get("datasheet_url") or ""


def _evidence_row(metric: str, label: str, unit: str, a_val: Any, b_val: Any,
                  direction: str, a: Dict[str, Any], b: Dict[str, Any],
                  note: str = "") -> Dict[str, Any]:
    return {
        "metric": metric,
        "label": label,
        "unit": unit,
        "a_value": a_val,
        "b_value": b_val,
        "direction": direction,
        "a_source": _source(a),
        "b_source": _source(b),
        "a_revision": _prov(a).get("revision"),
        "b_revision": _prov(b).get("revision"),
        "note": note,
    }


def _diff_row(ev: Dict[str, Any], delta_pct: Optional[float] = None) -> Dict[str, Any]:
    row = {
        "metric": ev["metric"],
        "label": ev["label"],
        "a": ev["a_value"],
        "b": ev["b_value"],
        "unit": ev["unit"],
        "direction": ev["direction"],
        "note": ev.get("note", ""),
    }
    if delta_pct is not None:
        row["delta_pct"] = round(delta_pct, 1)
    return row


def _compare_numeric(metric: str, label: str, unit: str, a_val: float, b_val: float,
                     higher_is_better: bool, a: Dict[str, Any], b: Dict[str, Any]
                     ) -> Tuple[Dict[str, Any], str, Optional[float]]:
    """Return (evidence_row, direction, delta_pct).

    direction: "b_better" | "b_worse" | "equivalent"
    delta_pct: signed change of b relative to a in percent (+ = b larger).
    """
    if a_val == 0 and b_val == 0:
        direction = "equivalent"
        delta_pct = 0.0
    elif a_val == 0:
        # a is zero and b is positive: better if lower-is-better, worse if higher-is-better
        direction = "b_better" if not higher_is_better else "b_worse"
        delta_pct = None
    else:
        delta_pct = (b_val - a_val) / abs(a_val) * 100.0
        ratio = b_val / a_val
        if higher_is_better:
            if ratio > BETTER_TOL:
                direction = "b_better"
            elif ratio < 1.0 - WORSE_TOL:
                direction = "b_worse"
            else:
                direction = "equivalent"
        else:
            if ratio < 1.0 / BETTER_TOL:
                direction = "b_better"
            elif ratio > 1.0 + WORSE_TOL:
                direction = "b_worse"
            else:
                direction = "equivalent"
    note = ""
    if delta_pct is not None and direction != "equivalent":
        note = f"B is {abs(delta_pct):.1f}% {'higher' if delta_pct > 0 else 'lower'} than A"
    ev = _evidence_row(metric, label, unit, a_val, b_val, direction, a, b, note)
    return ev, direction, delta_pct


def _effective_ib(part: Dict[str, Any]) -> Tuple[Optional[float], Optional[str]]:
    if part.get("ib_max_na") is not None:
        return float(part["ib_max_na"]), "max"
    if part.get("ib_typ_na") is not None:
        return float(part["ib_typ_na"]), "typ"
    return None, None


def evaluate_pair(a: Dict[str, Any], b: Dict[str, Any],
                  today: Optional[_dt.date] = None,
                  evaluated_at: Optional[str] = None) -> Dict[str, Any]:
    """Evaluate candidate ``b`` as a replacement for original ``a``."""
    today = today or _dt.date.today()
    evaluated_at = evaluated_at or today.isoformat()

    differences: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    risk: List[str] = []
    blocking = False
    check = False
    better_any = False
    null_reason: Dict[str, str] = {}

    def add_risk(code: str) -> None:
        if code not in risk:
            risk.append(code)

    # ------------------------------------------------------------------
    # 0. Structural checks
    # ------------------------------------------------------------------
    if a.get("category") != CATEGORY or b.get("category") != CATEGORY:
        add_risk("NOT_DUAL_OP_AMP")
        blocking = True
        differences.append({"metric": "category", "a": a.get("category"), "b": b.get("category"),
                            "direction": "incompatible", "note": "Supported category is dual operational amplifier"})

    if a.get("package") != PACKAGE or b.get("package") != PACKAGE:
        add_risk("PACKAGE_MISMATCH")
        blocking = True
        differences.append({"metric": "package", "a": a.get("package"), "b": b.get("package"),
                            "direction": "incompatible", "note": "Both parts must be SOIC-8"})

    a_pin = canonical_pinout(a.get("pinout") or {})
    b_pin = canonical_pinout(b.get("pinout") or {})
    pin_ok = (a_pin == b_pin) and bool(a_pin)
    pin_diff = [p for p in sorted(set(a_pin) | set(b_pin), key=lambda x: int(x) if str(x).isdigit() else 99)
                if a_pin.get(p) != b_pin.get(p)]
    evidence.append(_evidence_row(
        "pinout_equivalence", "Pin-to-pin function map (SOIC-8)", "pin",
        " ".join(f"{p}:{a_pin.get(p)}" for p in sorted(a_pin, key=lambda x: int(x))) if a_pin else None,
        " ".join(f"{p}:{b_pin.get(p)}" for p in sorted(b_pin, key=lambda x: int(x))) if b_pin else None,
        "equivalent" if pin_ok else "incompatible", a, b,
        "Standard dual op-amp pinout" if pin_ok else f"Pins differ: {', '.join(pin_diff)}",
    ))
    if not pin_ok:
        add_risk("PINOUT_MISMATCH")
        blocking = True
        differences.append({"metric": "pinout", "a": a_pin, "b": b_pin, "direction": "incompatible",
                            "note": f"Pins differ: {', '.join(pin_diff)}"})

    if a.get("channels") != 2 or b.get("channels") != 2 or a.get("channels") != b.get("channels"):
        add_risk("CHANNEL_COUNT_MISMATCH")
        blocking = True
        differences.append({"metric": "channels", "a": a.get("channels"), "b": b.get("channels"),
                            "direction": "incompatible", "note": "Both parts must be dual (2 channels)"})

    if a.get("output_type") != b.get("output_type"):
        add_risk("OUTPUT_TYPE_MISMATCH")
        blocking = True
        differences.append({"metric": "output_type", "a": a.get("output_type"), "b": b.get("output_type"),
                            "direction": "incompatible", "note": "Output stage differs (e.g. push-pull vs open-collector)"})
    else:
        evidence.append(_evidence_row("output_type", "Output stage", "-", a.get("output_type"), b.get("output_type"),
                                      "equivalent", a, b))

    # Unity-gain stability
    a_ugs = a.get("unity_gain_stable")
    b_ugs = b.get("unity_gain_stable")
    if a_ugs and b_ugs is False:
        add_risk("NOT_UNITY_GAIN_STABLE")
        blocking = True
        differences.append({"metric": "unity_gain_stable", "a": a_ugs, "b": b_ugs, "direction": "incompatible",
                            "note": "Candidate is not unity-gain stable"})
    elif a_ugs is False and b_ugs:
        better_any = True
        differences.append({"metric": "unity_gain_stable", "a": False, "b": True, "direction": "b_better",
                            "note": "Candidate is unity-gain stable while original is not"})

    # Supply range coverage (total supply voltage V+ - V-)
    a_min, a_max = float(a["supply_min_v"]), float(a["supply_max_v"])
    b_min, b_max = float(b["supply_min_v"]), float(b["supply_max_v"])
    supply_covers = (b_min <= a_min + SUPPLY_EPS) and (b_max >= a_max - SUPPLY_EPS)
    supply_ev = _evidence_row(
        "supply_range_v", "Supply voltage range (total V+ - V-)", "V",
        f"{_fmt(a_min)}-{_fmt(a_max)}", f"{_fmt(b_min)}-{_fmt(b_max)}",
        "equivalent" if supply_covers else "incompatible", a, b,
        "" if supply_covers else "Candidate supply range does not cover the original's operating range",
    )
    evidence.append(supply_ev)
    if not supply_covers:
        add_risk("SUPPLY_RANGE_NOT_COVERING")
        blocking = True
        differences.append(_diff_row(supply_ev))
    elif (b_min < a_min - SUPPLY_EPS) or (b_max > a_max + SUPPLY_EPS):
        better_any = True
        add_risk("SUPPLY_RANGE_WIDER")
        supply_ev["direction"] = "b_better"
        supply_ev["note"] = "Candidate covers a wider supply range"
        differences.append(_diff_row(supply_ev))

    # ------------------------------------------------------------------
    # 1. Parametric comparisons
    # ------------------------------------------------------------------
    for field, label, unit, code in _HIGHER_IS_BETTER:
        av, bv = a.get(field), b.get(field)
        if av is None or bv is None:
            add_risk("PARAM_UNKNOWN")
            check = True
            null_reason[field] = "value missing on one side (null)"
            ev = _evidence_row(field, label, unit, av, bv, "unknown", a, b, "Parameter not recorded for one side")
            evidence.append(ev)
            differences.append(_diff_row(ev))
            continue
        ev, direction, delta = _compare_numeric(field, label, unit, float(av), float(bv), True, a, b)
        evidence.append(ev)
        if direction == "b_worse":
            add_risk(code)
            check = True
            differences.append(_diff_row(ev, delta))
        elif direction == "b_better":
            better_any = True
            differences.append(_diff_row(ev, delta))

    for field, label, unit, code in _LOWER_IS_BETTER:
        av, bv = a.get(field), b.get(field)
        if av is None or bv is None:
            add_risk("PARAM_UNKNOWN")
            check = True
            null_reason[field] = "value missing on one side (null)"
            ev = _evidence_row(field, label, unit, av, bv, "unknown", a, b, "Parameter not recorded for one side")
            evidence.append(ev)
            differences.append(_diff_row(ev))
            continue
        ev, direction, delta = _compare_numeric(field, label, unit, float(av), float(bv), False, a, b)
        evidence.append(ev)
        if direction == "b_worse":
            add_risk(code)
            check = True
            differences.append(_diff_row(ev, delta))
        elif direction == "b_better":
            better_any = True
            differences.append(_diff_row(ev, delta))

    # Input bias current: prefer max limits; fall back to typical when max is absent on both sides
    a_ib, a_ib_basis = _effective_ib(a)
    b_ib, b_ib_basis = _effective_ib(b)
    if a_ib is None or b_ib is None:
        add_risk("PARAM_UNKNOWN")
        check = True
        null_reason["ib"] = "input bias current missing on one side (null)"
        ev = _evidence_row("ib_na", "Input bias current", "nA", a_ib, b_ib, "unknown", a, b,
                           "Input bias current not recorded for one side")
        evidence.append(ev)
        differences.append(_diff_row(ev))
    else:
        basis_note = ""
        if a_ib_basis != "max" or b_ib_basis != "max":
            basis_note = (f"Compared with {'max' if a_ib_basis == 'max' else 'typ'} on A and "
                          f"{'max' if b_ib_basis == 'max' else 'typ'} on B because a max limit is not stated")
        ev, direction, delta = _compare_numeric("ib_na", "Input bias current", "nA", a_ib, b_ib, False, a, b)
        ev["note"] = (ev["note"] + "; " if ev["note"] and basis_note else "") + basis_note
        evidence.append(ev)
        if direction == "b_worse":
            add_risk("INPUT_BIAS_HIGHER")
            check = True
            differences.append(_diff_row(ev, delta))
        elif direction == "b_better":
            better_any = True
            differences.append(_diff_row(ev, delta))

    # ------------------------------------------------------------------
    # 2. Feature comparisons
    # ------------------------------------------------------------------
    a_rri, b_rri = bool(a.get("rail_to_rail_input")), bool(b.get("rail_to_rail_input"))
    if a_rri and not b_rri:
        add_risk("RRI_LOST")
        check = True
        differences.append({"metric": "rail_to_rail_input", "a": True, "b": False, "direction": "b_worse",
                            "note": "Rail-to-rail input lost"})
    elif (not a_rri) and b_rri:
        better_any = True
        differences.append({"metric": "rail_to_rail_input", "a": False, "b": True, "direction": "b_better",
                            "note": "Rail-to-rail input gained"})
    evidence.append(_evidence_row("rail_to_rail_input", "Rail-to-rail input", "bool", a_rri, b_rri,
                                  "equivalent" if a_rri == b_rri else ("b_better" if b_rri else "b_worse"), a, b))

    a_rro, b_rro = bool(a.get("rail_to_rail_output")), bool(b.get("rail_to_rail_output"))
    if a_rro and not b_rro:
        add_risk("RRO_LOST")
        check = True
        differences.append({"metric": "rail_to_rail_output", "a": True, "b": False, "direction": "b_worse",
                            "note": "Rail-to-rail output lost"})
    elif (not a_rro) and b_rro:
        better_any = True
        differences.append({"metric": "rail_to_rail_output", "a": False, "b": True, "direction": "b_better",
                            "note": "Rail-to-rail output gained"})
    evidence.append(_evidence_row("rail_to_rail_output", "Rail-to-rail output", "bool", a_rro, b_rro,
                                  "equivalent" if a_rro == b_rro else ("b_better" if b_rro else "b_worse"), a, b))

    # Temperature range coverage
    a_tmin, a_tmax = float(a["temp_min_c"]), float(a["temp_max_c"])
    b_tmin, b_tmax = float(b["temp_min_c"]), float(b["temp_max_c"])
    temp_covers = (b_tmin <= a_tmin + TEMP_EPS) and (b_tmax >= a_tmax - TEMP_EPS)
    temp_ev = _evidence_row("temp_range_c", "Operating temperature range", "degC",
                            f"{_fmt(a_tmin)}..{_fmt(a_tmax)}", f"{_fmt(b_tmin)}..{_fmt(b_tmax)}",
                            "equivalent" if temp_covers else "b_worse", a, b)
    evidence.append(temp_ev)
    if not temp_covers:
        add_risk("TEMP_RANGE_NARROWER")
        check = True
        temp_ev["note"] = "Candidate temperature range is narrower than the original's"
        differences.append(_diff_row(temp_ev))
    elif (b_tmin < a_tmin - TEMP_EPS) or (b_tmax > a_tmax + TEMP_EPS):
        better_any = True
        add_risk("TEMP_RANGE_WIDER")
        temp_ev["direction"] = "b_better"
        temp_ev["note"] = "Candidate covers a wider temperature range"
        differences.append(_diff_row(temp_ev))

    # Input stage type
    a_in, b_in = a.get("input_type"), b.get("input_type")
    if a_in != b_in:
        add_risk("INPUT_TYPE_DIFFERENT")
        check = True
        differences.append({"metric": "input_type", "a": a_in, "b": b_in, "direction": "different",
                            "note": "Input stage type differs; re-check bias current, noise, source impedance and common-mode range"})
        evidence.append(_evidence_row("input_type", "Input stage type", "-", a_in, b_in, "different", a, b))
    else:
        evidence.append(_evidence_row("input_type", "Input stage type", "-", a_in, b_in, "equivalent", a, b))

    # ------------------------------------------------------------------
    # 3. Staleness
    # ------------------------------------------------------------------
    sa = stale_info(a, today)
    sb = stale_info(b, today)
    stale_doc = {
        "a": sa,
        "b": sb,
        "any_stale": bool(sa["stale"] or sb["stale"]),
        "warning": None,
    }
    if sa["stale"] or sb["stale"]:
        add_risk("STALE_SOURCE")
        stale_doc["warning"] = (
            "Datasheet verification is older than 90 days for "
            + ", ".join(x for x, s in (("A", sa), ("B", sb)) if s["stale"])
            + "; re-verify against the current datasheet."
        )

    # ------------------------------------------------------------------
    # 4. Grade
    # ------------------------------------------------------------------
    if blocking:
        grade = "INCOMPATIBLE_BLOCKED"
    elif check:
        grade = "PARAMETRIC_NEAR_CHECK_REQUIRED"
    elif better_any:
        grade = "UPGRADE_CANDIDATE"
    else:
        grade = "EXACT_DROP_IN_CANDIDATE"

    # Order risk codes: blocking first, then check, then warning; stable order
    order = {"blocking": 0, "check": 1, "warning": 2}
    risk_sorted = sorted(risk, key=lambda c: (order.get(RISK_CODES.get(c, {}).get("severity", "warning"), 3), c))

    return {
        "a": a.get("mpn"),
        "b": b.get("mpn"),
        "verdict": grade,
        "blocking": blocking,
        "differences": differences,
        "risk_codes": risk_sorted,
        "evidence": evidence,
        "null_reason": null_reason,
        "stale": stale_doc,
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
        "data_policy": {
            "catalog_commercial_data": "not_stored",
            "source": "manufacturer_datasheet_facts",
            "stale_after_days": 90,
        },
        "evaluated_at": evaluated_at,
        "dataset_version": "0.1.0",
    }


# Public alias matching the MCP tool name ``verify_replacement`` vocabulary
compare_pair = evaluate_pair
