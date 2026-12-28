"""Schema, validation and deterministic directional verdict engine for SOIC-8 MOSFETs.

Family: ``mosfet_soic8`` — SOIC-8 (JEDEC MS-012, narrow body, no exposed pad) single,
dual symmetric and complementary N/P power MOSFETs.

Design rules (same data policy as the SOIC-8 dual op-amp dataset):

* Only manufacturer-datasheet facts are stored, each with provenance: datasheet_url,
  document_id, revision, sha256 (of the exact PDF inspected), verified_at and
  verification_method.
* Any missing value is ``None`` and MUST carry a ``null_reason`` entry (dot-path key).
* Distributor prices / stock / lead times are NEVER stored. Every record carries
  ``price_stock: "not_provided"``; :func:`find_forbidden_fields` rejects any nested key
  that looks like a distributor commercial field.
* A record whose ``verified_at`` is older than 90 days is flagged ``stale`` so every
  verdict that relies on it shows a warning.
* Verdicts are directional: A is the original part designed into the board, B is the
  replacement candidate being considered (A -> B is not the same as B -> A).
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, List, Optional, Tuple

from .schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES, find_forbidden_fields, parse_date, stale_info

FAMILY = "mosfet_soic8"
CATEGORY = "soic8_mosfet"
PACKAGE = "SOIC-8"
JEDEC_CODE = "MS-012"

EQ_TOL = 0.10        # +/-10% equivalence band
SWITCH_TOL = 0.30    # +30% tolerance for Qg / Ciss switching side effects
VGS_TH_TOL_V = 0.5   # +/-0.5 V threshold window shift
STALE_DAYS = STALE_AFTER_DAYS

# Standard SOIC-8 pinouts (canonical channel labelling used by the whole dataset).
PINOUTS: Dict[str, Dict[str, str]] = {
    "single": {"1": "S", "2": "S", "3": "S", "4": "G", "5": "D", "6": "D", "7": "D", "8": "D"},
    "dual_symmetric": {"1": "S", "2": "G", "3": "S", "4": "G", "5": "D", "6": "D", "7": "D", "8": "D"},
    "complementary": {"1": "S(N)", "2": "G(N)", "3": "S(P)", "4": "G(P)",
                      "5": "D(P)", "6": "D(P)", "7": "D(N)", "8": "D(N)"},
}


def pinout_signature(config: str) -> str:
    return "|".join(f"{k}:{v}" for k, v in sorted(PINOUTS[config].items(), key=lambda kv: int(kv[0])))


PINOUT_SIGNATURES = {cfg: pinout_signature(cfg) for cfg in PINOUTS}

CONFIGS = ("single", "dual_symmetric", "complementary")
CHANNEL_TYPES = ("N", "P", "complementary_N_P")

# ---------------------------------------------------------------------------
# Risk-code registry
# ---------------------------------------------------------------------------

RISK_CODES: Dict[str, Dict[str, str]] = {
    # --- blocking ---
    "NOT_A_MOSFET": {"severity": "blocking", "description": "Candidate is not a SOIC-8 MOSFET of the supported category."},
    "PACKAGE_MISMATCH": {"severity": "blocking", "description": "Package is not the same SOIC-8 footprint (for example a PowerPAK SO-8 / SO-8FL / TDSON-8 leadless package or a non-JEDEC wide SOP8)."},
    "EXPOSED_PAD_MISMATCH": {"severity": "blocking", "description": "One package has an exposed thermal pad (SOIC-8-EP / HSOP-8) and the other does not."},
    "CONFIG_MISMATCH": {"severity": "blocking", "description": "Channel configuration differs (single vs dual, symmetric vs asymmetric, complementary vs dual)."},
    "CHANNEL_POLARITY_MISMATCH": {"severity": "blocking", "description": "Channel polarity differs (N-channel vs P-channel) or the complementary N/P positions are swapped."},
    "PINOUT_MISMATCH": {"severity": "blocking", "description": "At least one pin carries a different function; the board needs a layout or net change."},
    "BODY_DIODE_MISMATCH": {"severity": "blocking", "description": "Body-diode direction differs (an N-channel body diode conducts source-to-drain, a P-channel one drain-to-source)."},
    "VDS_INSUFFICIENT": {"severity": "blocking", "description": "Candidate drain-source voltage rating is lower than the original's."},
    "VGS_RATING_INSUFFICIENT": {"severity": "blocking", "description": "Candidate gate-source voltage rating is lower than the original's (for example +/-12 V placed where +/-20 V is specified)."},
    "ID_INSUFFICIENT": {"severity": "blocking", "description": "Candidate continuous drain current is more than 10% below the original's."},
    "LOGIC_LEVEL_DRIVE_FAIL": {"severity": "blocking", "description": "Original is a logic-level part (guaranteed at <=4.5 V VGS) and the candidate is not guaranteed at that gate voltage (or its VGS(th) max reaches the drive voltage)."},
    "TEMP_RANGE_INSUFFICIENT": {"severity": "blocking", "description": "Candidate operating junction temperature range is narrower than the original's."},
    "AEC_Q100_MISSING": {"severity": "blocking", "description": "Original is AEC-Q100 qualified and the candidate is not."},
    "CROSS_FAMILY_MISMATCH": {"severity": "blocking", "description": "One part is a SOIC-8 dual op-amp and the other is a SOIC-8 MOSFET; they are different device families and cannot replace each other."},
    # --- check ---
    "RDS_ON_CONDITION_MISMATCH": {"severity": "check", "description": "No overlapping VGS test condition for Rds(on) (the two parts were characterised at different gate voltages)."},
    "RDS_ON_HIGHER": {"severity": "check", "description": "Candidate Rds(on) max is more than 10% higher than the original at the same VGS."},
    "QG_MUCH_HIGHER": {"severity": "check", "description": "Candidate total gate charge is more than 30% higher than the original's."},
    "CISS_MUCH_HIGHER": {"severity": "check", "description": "Candidate input capacitance is more than 30% higher than the original's."},
    "VGS_TH_SHIFT": {"severity": "check", "description": "Candidate gate threshold window shifted by more than 0.5 V (risk of false turn-on or of not turning on)."},
    "THERMAL_RTH_WORSE": {"severity": "check", "description": "Candidate junction-to-ambient thermal resistance is more than 10% higher than the original's."},
    "ID_MARGIN_LOWER": {"severity": "check", "description": "Candidate continuous drain current is lower than the original's (within the 10% band)."},
    "ID_CONDITION_MISMATCH": {"severity": "check", "description": "Continuous drain current ratings are quoted on different conditions (TA vs TC) and cannot be compared directly."},
    "SCHOTTKY_MISSING": {"severity": "check", "description": "Original has an integrated body-diode Schottky and the candidate does not."},
    "ESD_GATE_MISSING": {"severity": "check", "description": "Original has an integrated gate ESD protection diode and the candidate does not."},
    "PARAM_UNKNOWN": {"severity": "check", "description": "A compared parameter is not recorded for one side (null); cannot be treated as equal."},
    "LIFECYCLE_RISK": {"severity": "check", "description": "Candidate lifecycle status is NRND, LTB or OBSOLETE."},
    # --- warnings ---
    "STALE_SOURCE": {"severity": "warning", "description": "A datasheet verification record is older than 90 days; re-verify before use."},
    "VDS_MARGIN": {"severity": "warning", "description": "Candidate has a higher drain-source voltage rating (a positive difference)."},
    "VGS_MARGIN": {"severity": "warning", "description": "Candidate has a wider gate-source voltage rating (a positive difference)."},
    "ID_MARGIN": {"severity": "warning", "description": "Candidate has at least 10% more continuous drain current (a positive difference)."},
    "TEMP_RANGE_WIDER": {"severity": "warning", "description": "Candidate covers a wider junction temperature range (a positive difference)."},
}

BLOCKING_CODES = {k for k, v in RISK_CODES.items() if v["severity"] == "blocking"}
CHECK_CODES = {k for k, v in RISK_CODES.items() if v["severity"] == "check"}

_ALLOWED_KEYS = {"price_stock"}


def _find_forbidden(obj: Any) -> List[str]:
    return find_forbidden_fields(obj)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_REQUIRED = [
    "mpn", "family", "manufacturer", "description", "config", "channel_type", "package",
    "pinout", "pinout_signature", "channels", "thermal", "price_stock",
    "advisory_only", "candidate_only", "provenance", "null_reason",
]

_CHANNEL_REQUIRED = [
    "unit", "polarity", "vds_max_v", "vgs_max_v", "id_cont_25c_a", "id_cont_25c_condition",
    "rds_on_conditions", "vgs_th_min_v", "vgs_th_typ_v", "vgs_th_max_v",
    "qg_total_nc", "qg_test_vgs_v", "ciss_pf", "esd_protected_gate", "body_diode",
]

_PROV_REQUIRED = [
    "source_key", "source_type", "datasheet_url", "document_id", "revision",
    "sha256", "verified_at", "verification_method", "evidence_locator",
]

_NUMERIC_NONNULL = ["vds_max_v", "vgs_max_v", "id_cont_25c_a"]


def _null_paths(obj: Any, prefix: str = "") -> List[str]:
    """Collect dot-paths (with list indices) of every None leaf."""
    out: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.extend(_null_paths(v, p))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_null_paths(v, f"{prefix}[{i}]"))
    elif obj is None:
        out.append(prefix)
    return out


def _covered(path: str, nr: Dict[str, Any]) -> bool:
    """A null is covered when its dot-path, or its tail (e.g. 'qg_total_nc' or 'provenance.sha256' or 'channels[0].ciss_pf'), has a reason."""
    if path in nr:
        return True
    # Channel paths may be written channel-agnostic: 'channels[].ciss_pf'
    alt = re.sub(r"\[(\d+)\]", "[]", path)
    if alt in nr:
        return True
    tail = path.split(".")[-1]
    return tail in nr


def validate_part(record: Dict[str, Any], today: Optional[_dt.date] = None) -> List[str]:
    errors: List[str] = []
    if not isinstance(record, dict):
        return ["part record is not an object"]

    for field in _REQUIRED:
        if field not in record:
            errors.append(f"missing required field: {field}")

    if record.get("family") != FAMILY:
        errors.append(f"family must be {FAMILY!r}")
    cfg = record.get("config")
    if cfg not in CONFIGS:
        errors.append(f"config must be one of {CONFIGS}")
    if record.get("channel_type") not in CHANNEL_TYPES:
        errors.append(f"channel_type must be one of {CHANNEL_TYPES}")

    pkg = record.get("package")
    if not isinstance(pkg, dict):
        errors.append("package must be an object")
    else:
        if pkg.get("name") != PACKAGE:
            errors.append(f"package.name must be {PACKAGE!r}")
        if pkg.get("jedec_code") != JEDEC_CODE:
            errors.append(f"package.jedec_code must be {JEDEC_CODE!r}")
        if pkg.get("exposed_pad") is not False:
            errors.append("package.exposed_pad must be false for the SOIC-8 (MS-012) dataset")

    if cfg in PINOUTS:
        if record.get("pinout") != PINOUTS[cfg]:
            errors.append(f"pinout does not match the standard SOIC-8 {cfg} pinout")
        if record.get("pinout_signature") != PINOUT_SIGNATURES[cfg]:
            errors.append("pinout_signature does not match the standard signature")

    if record.get("price_stock") != "not_provided":
        errors.append("price_stock must be 'not_provided'")
    if record.get("advisory_only") is not True:
        errors.append("advisory_only must be true")
    if record.get("candidate_only") is not True:
        errors.append("candidate_only must be true")

    null_reason = record.get("null_reason")
    if not isinstance(null_reason, dict):
        errors.append("null_reason must be an object")
        null_reason = {}

    chs = record.get("channels")
    if not isinstance(chs, list) or not chs:
        errors.append("channels must be a non-empty list")
        chs = []
    expected_n = {"single": 1, "dual_symmetric": 2, "complementary": 2}.get(cfg or "", None)
    if expected_n is not None and len(chs) != expected_n:
        errors.append(f"config {cfg} requires {expected_n} channel(s)")

    for i, ch in enumerate(chs):
        if not isinstance(ch, dict):
            errors.append(f"channels[{i}] is not an object")
            continue
        for f in _CHANNEL_REQUIRED:
            if f not in ch:
                errors.append(f"channels[{i}] missing required field: {f}")
        if ch.get("polarity") not in ("N", "P"):
            errors.append(f"channels[{i}].polarity must be 'N' or 'P'")
        for f in _NUMERIC_NONNULL:
            v = ch.get(f)
            if v is None:
                if not _covered(f"channels[{i}].{f}", null_reason):
                    errors.append(f"channels[{i}].{f} is null without null_reason")
            else:
                try:
                    float(v)
                except (TypeError, ValueError):
                    errors.append(f"channels[{i}].{f} is not numeric: {v!r}")
        if ch.get("id_cont_25c_condition") not in ("TA", "TC"):
            errors.append(f"channels[{i}].id_cont_25c_condition must be 'TA' or 'TC'")
        rds = ch.get("rds_on_conditions")
        if not isinstance(rds, list) or not rds:
            errors.append(f"channels[{i}].rds_on_conditions must be a non-empty list")
        else:
            for j, row in enumerate(rds):
                if not isinstance(row, dict):
                    errors.append(f"channels[{i}].rds_on_conditions[{j}] is not an object")
                    continue
                for f in ("vgs_v", "id_a", "typ_mohm", "max_mohm", "temp_c"):
                    if f not in row:
                        errors.append(f"channels[{i}].rds_on_conditions[{j}] missing {f}")
                if row.get("max_mohm") is None and not _covered(f"channels[{i}].rds_on_conditions[{j}].max_mohm", null_reason):
                    errors.append(f"channels[{i}].rds_on_conditions[{j}].max_mohm is null without null_reason")
        bd = ch.get("body_diode")
        if not isinstance(bd, dict) or bd.get("polarity") not in ("S_to_D", "D_to_S"):
            errors.append(f"channels[{i}].body_diode.polarity must be 'S_to_D' or 'D_to_S'")
        else:
            want = "S_to_D" if ch.get("polarity") == "N" else "D_to_S"
            if bd.get("polarity") != want:
                errors.append(f"channels[{i}].body_diode.polarity {bd.get('polarity')!r} inconsistent with polarity {ch.get('polarity')!r}")
            if bd.get("integrated_schottky") is None and not _covered(f"channels[{i}].body_diode.integrated_schottky", null_reason):
                errors.append(f"channels[{i}].body_diode.integrated_schottky is null without null_reason")

    # every null leaf in the record must carry a null_reason
    for path in _null_paths(record.get("channels"), "channels") + _null_paths(record.get("thermal"), "thermal") + _null_paths(record.get("qualification"), "qualification") + _null_paths(record.get("lifecycle"), "lifecycle"):
        if not _covered(path, null_reason):
            errors.append(f"null field {path} has no null_reason")

    th = record.get("thermal") or {}
    tj_min, tj_max = th.get("tj_min_c"), th.get("tj_max_c")
    if tj_min is not None and tj_max is not None and float(tj_min) >= float(tj_max):
        errors.append("thermal.tj_min_c must be less than thermal.tj_max_c")

    prov = record.get("provenance")
    if not isinstance(prov, dict):
        errors.append("provenance must be an object")
    else:
        for field in _PROV_REQUIRED:
            if not prov.get(field):
                errors.append(f"provenance.{field} is required")
        url = prov.get("datasheet_url") or ""
        if not str(url).startswith("https://"):
            errors.append("provenance.datasheet_url must be an https URL")
        if prov.get("verified_at"):
            try:
                d = parse_date(prov["verified_at"])
                if today is not None and d > today:
                    errors.append("provenance.verified_at is in the future")
            except ValueError:
                errors.append("provenance.verified_at is not an ISO date")

    errors.extend(f"forbidden field: {h}" for h in _find_forbidden(record))
    return errors


def validate_pair_verdict(verdict_doc: Dict[str, Any], today: Optional[_dt.date] = None) -> List[str]:
    errors: List[str] = []
    if not isinstance(verdict_doc, dict):
        return ["verdict is not an object"]
    if verdict_doc.get("verdict") not in VERDICT_GRADES:
        errors.append(f"unknown verdict grade: {verdict_doc.get('verdict')!r}")
    for key in ("a", "b", "differences", "risk_codes", "evidence", "stale", "advisory_only",
                "disclaimer", "price_stock", "evaluated_at", "family", "diff_warnings"):
        if key not in verdict_doc:
            errors.append(f"verdict missing field: {key}")
    if verdict_doc.get("family") != FAMILY:
        errors.append(f"verdict family must be {FAMILY!r}")
    if verdict_doc.get("advisory_only") is not True:
        errors.append("advisory_only must be true")
    if verdict_doc.get("price_stock") != "not_provided":
        errors.append("verdict price_stock must be 'not_provided'")
    if verdict_doc.get("disclaimer") != ADVISORY_TEXT:
        errors.append("disclaimer text does not match the standard advisory text")
    for code in verdict_doc.get("risk_codes", []):
        if code not in RISK_CODES:
            errors.append(f"unknown risk code: {code}")
    for ev in verdict_doc.get("evidence", []):
        if not isinstance(ev, dict) or "metric" not in ev:
            errors.append("evidence entry must be an object with a metric")
            continue
        for side in ("a_source", "b_source"):
            src = ev.get(side)
            if not src or not str(src).startswith("https://"):
                errors.append(f"evidence.{side} must be an https datasheet URL")
    if verdict_doc.get("verdict") == "INCOMPATIBLE_BLOCKED":
        if not any(c in BLOCKING_CODES for c in verdict_doc.get("risk_codes", [])):
            errors.append("INCOMPATIBLE_BLOCKED without a blocking risk code")
    else:
        if any(c in BLOCKING_CODES for c in verdict_doc.get("risk_codes", [])):
            errors.append("blocking risk code on a non-blocked verdict")
    errors.extend(f"forbidden field: {h}" for h in _find_forbidden(verdict_doc))
    return errors


# ---------------------------------------------------------------------------
# Verdict engine
# ---------------------------------------------------------------------------

def _prov(part: Dict[str, Any]) -> Dict[str, Any]:
    return part.get("provenance") or {}


def _source(part: Dict[str, Any]) -> str:
    return _prov(part).get("datasheet_url") or ""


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


def _evidence_row(metric: str, label: str, unit: str, a_val: Any, b_val: Any, direction: str,
                  a: Dict[str, Any], b: Dict[str, Any], note: str = "") -> Dict[str, Any]:
    return {
        "metric": metric, "label": label, "unit": unit,
        "a_value": a_val, "b_value": b_val, "direction": direction,
        "a_source": _source(a), "b_source": _source(b),
        "a_revision": _prov(a).get("revision"), "b_revision": _prov(b).get("revision"),
        "note": note,
    }


def _diff_row(ev: Dict[str, Any], delta_pct: Optional[float] = None) -> Dict[str, Any]:
    row = {"metric": ev["metric"], "label": ev["label"], "a": ev["a_value"], "b": ev["b_value"],
           "unit": ev["unit"], "direction": ev["direction"], "note": ev.get("note", "")}
    if delta_pct is not None:
        row["delta_pct"] = round(delta_pct, 1)
    return row


def _min_guaranteed_vgs(ch: Dict[str, Any]) -> Optional[float]:
    """Smallest |VGS| at which the datasheet specifies Rds(on) at 25 C (logic-level marker)."""
    vals = [abs(float(r["vgs_v"])) for r in (ch.get("rds_on_conditions") or [])
            if r.get("vgs_v") is not None and (r.get("temp_c") in (25, 25.0, None))]
    return min(vals) if vals else None


def _rds_map(ch: Dict[str, Any], temp_c: float = 25) -> Dict[float, Dict[str, Any]]:
    out: Dict[float, Dict[str, Any]] = {}
    for r in ch.get("rds_on_conditions") or []:
        if r.get("vgs_v") is None:
            continue
        if r.get("temp_c") not in (None, temp_c, float(temp_c)):
            continue
        # Keep the first row for each VGS at 25 C
        out.setdefault(float(r["vgs_v"]), r)
    return out


def _rds_pick(a_ch: Dict[str, Any], b_ch: Dict[str, Any]) -> Tuple[Optional[float], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Pick a common VGS test condition: prefer the original's min |VGS| (logic-level point, e.g. 4.5 V),
    then the highest common |VGS|."""
    a_map, b_map = _rds_map(a_ch), _rds_map(b_ch)
    pref = _min_guaranteed_vgs(a_ch)
    common = [v for v in a_map if v in b_map]
    if not common:
        return None, None, None
    chosen: Optional[float] = None
    if pref is not None:
        for v in common:
            if abs(v) == pref:
                chosen = v
                break
    if chosen is None:
        chosen = sorted(common, key=lambda v: abs(v), reverse=True)[0]
    return chosen, a_map[chosen], b_map[chosen]


def evaluate_pair(a: Dict[str, Any], b: Dict[str, Any], today: Optional[_dt.date] = None,
                  evaluated_at: Optional[str] = None) -> Dict[str, Any]:
    """Evaluate candidate ``b`` as a pin-to-pin replacement for original ``a`` (directional)."""
    today = today or _dt.date.today()
    evaluated_at = evaluated_at or today.isoformat()

    differences: List[Dict[str, Any]] = []
    evidence: List[Dict[str, Any]] = []
    diff_warnings: List[Dict[str, Any]] = []
    risk: List[str] = []
    blocking = False
    check = False
    improved: List[str] = []
    null_reason: Dict[str, str] = {}
    matched_vgs: List[Optional[float]] = []

    def add_risk(code: str) -> None:
        if code not in risk:
            risk.append(code)

    def warn(code: str, metric: str, target: Any, candidate: Any, message: str) -> None:
        diff_warnings.append({"code": code, "metric": metric, "target_value": target,
                              "candidate_value": candidate, "message": message})

    # 0. family / category
    if a.get("family") != FAMILY or b.get("family") != FAMILY:
        add_risk("NOT_A_MOSFET")
        blocking = True
        differences.append({"metric": "family", "a": a.get("family"), "b": b.get("family"),
                            "direction": "incompatible", "note": "Supported family is SOIC-8 MOSFET (mosfet_soic8)"})

    # 1. Mechanical & structural hard gates
    pkg_a, pkg_b = a.get("package") or {}, b.get("package") or {}
    if pkg_a.get("name") != pkg_b.get("name") or pkg_a.get("jedec_code") != pkg_b.get("jedec_code"):
        add_risk("PACKAGE_MISMATCH")
        blocking = True
        differences.append({"metric": "package", "a": f"{pkg_a.get('name')} {pkg_a.get('jedec_code')}",
                            "b": f"{pkg_b.get('name')} {pkg_b.get('jedec_code')}",
                            "direction": "incompatible", "note": "Both parts must be JEDEC MS-012 SOIC-8"})
    if bool(pkg_a.get("exposed_pad")) != bool(pkg_b.get("exposed_pad")):
        add_risk("EXPOSED_PAD_MISMATCH")
        blocking = True
        differences.append({"metric": "exposed_pad", "a": bool(pkg_a.get("exposed_pad")),
                            "b": bool(pkg_b.get("exposed_pad")), "direction": "incompatible",
                            "note": "Exposed thermal pad (SOIC-8-EP / HSOP-8 / PowerPAK SO-8) differs — solder-footprint and short-circuit risk"})
    if a.get("config") != b.get("config"):
        add_risk("CONFIG_MISMATCH")
        blocking = True
        differences.append({"metric": "config", "a": a.get("config"), "b": b.get("config"),
                            "direction": "incompatible", "note": "Channel configuration differs (single / dual symmetric / complementary)"})
    if a.get("channel_type") != b.get("channel_type"):
        add_risk("CHANNEL_POLARITY_MISMATCH")
        blocking = True
        differences.append({"metric": "channel_type", "a": a.get("channel_type"), "b": b.get("channel_type"),
                            "direction": "incompatible", "note": "Channel polarity differs (N vs P or complementary)"})
    pin_ok = a.get("pinout_signature") == b.get("pinout_signature") and bool(a.get("pinout_signature"))
    evidence.append(_evidence_row(
        "pinout_equivalence", "Pin-to-pin function map (SOIC-8)", "pin",
        a.get("pinout_signature"), b.get("pinout_signature"),
        "equivalent" if pin_ok else "incompatible", a, b,
        "Standard SOIC-8 pinout" if pin_ok else "Pin functions differ — layout/net change required",
    ))
    if not pin_ok:
        add_risk("PINOUT_MISMATCH")
        blocking = True
        differences.append({"metric": "pinout_signature", "a": a.get("pinout_signature"),
                            "b": b.get("pinout_signature"), "direction": "incompatible",
                            "note": "Pin functions differ"})

    # 2. Thermal & qualification gates
    th_a, th_b = a.get("thermal") or {}, b.get("thermal") or {}
    for field, label in (("tj_min_c", "Junction temperature range (min)"), ("tj_max_c", "Junction temperature range (max)")):
        va, vb = th_a.get(field), th_b.get(field)
        if va is None or vb is None:
            add_risk("PARAM_UNKNOWN")
            check = True
            null_reason[field] = "value missing on one side (null)"
            evidence.append(_evidence_row(field, label, "degC", va, vb, "unknown", a, b, "Parameter not recorded for one side"))
        elif field == "tj_min_c":
            ev = _evidence_row(field, label, "degC", va, vb, "equivalent", a, b)
            if vb > va:
                add_risk("TEMP_RANGE_INSUFFICIENT")
                blocking = True
                ev["direction"] = "incompatible"
                ev["note"] = "Candidate minimum junction temperature is higher (narrower range)"
                differences.append(_diff_row(ev))
            elif vb < va:
                improved.append("tj_min_c")
                ev["direction"] = "b_better"
                ev["note"] = "Candidate extends to a lower junction temperature"
                differences.append(_diff_row(ev))
            evidence.append(ev)
        else:
            ev = _evidence_row(field, label, "degC", va, vb, "equivalent", a, b)
            if vb < va:
                add_risk("TEMP_RANGE_INSUFFICIENT")
                blocking = True
                ev["direction"] = "incompatible"
                ev["note"] = "Candidate maximum junction temperature is lower (narrower range)"
                differences.append(_diff_row(ev))
            elif vb > va:
                improved.append("tj_max_c")
                add_risk("TEMP_RANGE_WIDER")
                ev["direction"] = "b_better"
                ev["note"] = "Candidate extends to a higher junction temperature"
                differences.append(_diff_row(ev))
            evidence.append(ev)

    rth_a, rth_b = th_a.get("rth_ja_steady_c_per_w"), th_b.get("rth_ja_steady_c_per_w")
    if rth_a is None or rth_b is None:
        add_risk("PARAM_UNKNOWN")
        check = True
        null_reason["rth_ja_steady_c_per_w"] = "value missing on one side (null)"
        evidence.append(_evidence_row("rth_ja_steady_c_per_w", "Thermal resistance junction-to-ambient (steady)", "degC/W",
                                      rth_a, rth_b, "unknown", a, b, "Not recorded for one side"))
    else:
        ev = _evidence_row("rth_ja_steady_c_per_w", "Thermal resistance junction-to-ambient (steady)", "degC/W",
                           rth_a, rth_b, "equivalent", a, b)
        if rth_b > rth_a * (1.0 + EQ_TOL):
            add_risk("THERMAL_RTH_WORSE")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate RthJA is {((rth_b / rth_a) - 1) * 100:.1f}% higher (limit +10%)"
            differences.append(_diff_row(ev, (rth_b - rth_a) / rth_a * 100.0))
            warn("THERMAL_RTH_WORSE", "rth_ja_steady_c_per_w", rth_a, rth_b, "Candidate RthJA exceeds the +10% tolerance.")
        elif rth_b <= rth_a * (1.0 - EQ_TOL):
            improved.append("rth_ja_steady_c_per_w")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate RthJA is {((1 - rth_b / rth_a) * 100):.1f}% lower"
            differences.append(_diff_row(ev, (rth_b - rth_a) / rth_a * 100.0))
        evidence.append(ev)

    if (a.get("qualification") or {}).get("aec_q100") is True and (b.get("qualification") or {}).get("aec_q100") is not True:
        add_risk("AEC_Q100_MISSING")
        blocking = True
        differences.append({"metric": "aec_q100", "a": True, "b": (b.get("qualification") or {}).get("aec_q100"),
                            "direction": "incompatible", "note": "Original is AEC-Q100 qualified; candidate qualification is not AEC-Q100"})

    # 3. Per-channel electrical evaluation
    chs_a, chs_b = a.get("channels") or [], b.get("channels") or []
    if len(chs_a) != len(chs_b):
        add_risk("CONFIG_MISMATCH")
        blocking = True
    else:
        for idx, (ca, cb) in enumerate(zip(chs_a, chs_b)):
            tag = ca.get("unit") or f"Q{idx + 1}"
            prefix = f"{tag}: " if len(chs_a) > 1 else ""
            if ca.get("polarity") != cb.get("polarity"):
                add_risk("CHANNEL_POLARITY_MISMATCH")
                blocking = True
            if (ca.get("body_diode") or {}).get("polarity") != (cb.get("body_diode") or {}).get("polarity"):
                add_risk("BODY_DIODE_MISMATCH")
                blocking = True
                differences.append({"metric": f"{prefix}body_diode.polarity", "a": (ca.get("body_diode") or {}).get("polarity"),
                                    "b": (cb.get("body_diode") or {}).get("polarity"), "direction": "incompatible",
                                    "note": "Body-diode direction differs"})

            # VDS and VGS max (magnitude comparison; P-channel values are negative)
            for field, label, unit, code in (("vds_max_v", "Drain-source voltage rating VDS", "V", "VDS_INSUFFICIENT"),
                                             ("vgs_max_v", "Gate-source voltage rating VGS", "V", "VGS_RATING_INSUFFICIENT")):
                va, vb = ca.get(field), cb.get(field)
                if va is None or vb is None:
                    add_risk("PARAM_UNKNOWN")
                    check = True
                    null_reason[f"{field}"] = "value missing on one side (null)"
                    evidence.append(_evidence_row(field, prefix + label, unit, va, vb, "unknown", a, b, "Parameter not recorded for one side"))
                    continue
                mag_a, mag_b = abs(float(va)), abs(float(vb))
                ev = _evidence_row(field, prefix + label, unit, va, vb, "equivalent", a, b)
                if mag_b < mag_a - 1e-9:
                    add_risk(code)
                    blocking = True
                    ev["direction"] = "incompatible"
                    ev["note"] = f"Candidate rating is lower than the original ({_fmt(mag_a)} {unit} → {_fmt(mag_b)} {unit})"
                    differences.append(_diff_row(ev))
                elif mag_b > mag_a + 1e-9:
                    improved.append(field)
                    ev["direction"] = "b_better"
                    ev["note"] = f"Candidate rating is higher ({_fmt(mag_a)} {unit} → {_fmt(mag_b)} {unit})"
                    differences.append(_diff_row(ev))
                evidence.append(ev)

            # Continuous drain current at 25 C
            ida, idb = ca.get("id_cont_25c_a"), cb.get("id_cont_25c_a")
            cond_a, cond_b = ca.get("id_cont_25c_condition"), cb.get("id_cont_25c_condition")
            if ida is None or idb is None:
                add_risk("PARAM_UNKNOWN")
                check = True
                null_reason["id_cont_25c_a"] = "value missing on one side (null)"
                evidence.append(_evidence_row("id_cont_25c_a", prefix + "Continuous drain current (25 °C)", "A", ida, idb, "unknown", a, b,
                                              "Parameter not recorded for one side"))
            else:
                mag_a, mag_b = abs(float(ida)), abs(float(idb))
                ev = _evidence_row("id_cont_25c_a", prefix + "Continuous drain current (25 °C)", "A", ida, idb, "equivalent", a, b,
                                   note=f"conditions: A {cond_a}, B {cond_b}")
                if cond_a != cond_b:
                    add_risk("ID_CONDITION_MISMATCH")
                    check = True
                    ev["direction"] = "unknown"
                    ev["note"] = f"Quoted on different conditions (A {cond_a} = {_fmt(ida)} A vs B {cond_b} = {_fmt(idb)} A) — not comparable directly"
                    differences.append(_diff_row(ev))
                    warn("ID_CONDITION_MISMATCH", f"{prefix}id_cont_25c_a", f"{_fmt(ida)} A ({cond_a})", f"{_fmt(idb)} A ({cond_b})",
                         "Continuous current ratings use different reference conditions (ambient TA vs case TC).")
                elif mag_b < mag_a * (1.0 - EQ_TOL) - 1e-9:
                    add_risk("ID_INSUFFICIENT")
                    blocking = True
                    ev["direction"] = "incompatible"
                    ev["note"] = f"Candidate current is {((1 - mag_b / mag_a) * 100):.1f}% lower (limit -10%)"
                    differences.append(_diff_row(ev, (mag_b - mag_a) / mag_a * 100.0))
                elif mag_b < mag_a - 1e-9:
                    add_risk("ID_MARGIN_LOWER")
                    check = True
                    ev["direction"] = "b_worse"
                    ev["note"] = f"Candidate current is {((1 - mag_b / mag_a) * 100):.1f}% lower (inside the 10% band)"
                    differences.append(_diff_row(ev, (mag_b - mag_a) / mag_a * 100.0))
                    warn("ID_MARGIN_LOWER", f"{prefix}id_cont_25c_a", ida, idb, "Candidate continuous drain current is slightly lower than the original.")
                elif mag_b >= mag_a * (1.0 + EQ_TOL) - 1e-9:
                    improved.append("id_cont_25c_a")
                    add_risk("ID_MARGIN")
                    ev["direction"] = "b_better"
                    ev["note"] = f"Candidate current is {((mag_b / mag_a - 1) * 100):.1f}% higher"
                    differences.append(_diff_row(ev, (mag_b - mag_a) / mag_a * 100.0))
                evidence.append(ev)

            # Logic-level gate drive check
            vgs_req = _min_guaranteed_vgs(ca)
            vgs_b_min = _min_guaranteed_vgs(cb)
            vth_b_max = cb.get("vgs_th_max_v")
            if vgs_req is not None and vgs_req <= 4.5 + 1e-9:
                fail = False
                why = ""
                if vgs_b_min is None:
                    fail = True
                    why = "Candidate datasheet gives no Rds(on) guarantee at a logic-level gate voltage"
                elif vgs_b_min > vgs_req + 1e-9:
                    fail = True
                    why = f"Candidate Rds(on) is only guaranteed from |VGS| = {_fmt(vgs_b_min)} V; original is guaranteed at {_fmt(vgs_req)} V"
                elif vth_b_max is not None and abs(float(vth_b_max)) >= vgs_req - 1e-9:
                    fail = True
                    why = f"Candidate VGS(th) max ({_fmt(vth_b_max)} V) reaches the {_fmt(vgs_req)} V logic-level drive"
                if fail:
                    add_risk("LOGIC_LEVEL_DRIVE_FAIL")
                    blocking = True
                    differences.append({"metric": f"{prefix}min_guaranteed_vgs_v", "a": vgs_req, "b": vgs_b_min,
                                        "direction": "incompatible", "note": why})
                elif vgs_b_min < vgs_req - 1e-9:
                    improved.append("min_guaranteed_vgs_v")

            # Matched-VGS Rds(on) comparison
            vgs_m, ra, rb = _rds_pick(ca, cb)
            matched_vgs.append(vgs_m)
            if vgs_m is None or ra is None or rb is None:
                add_risk("RDS_ON_CONDITION_MISMATCH")
                check = True
                warn("RDS_ON_CONDITION_MISMATCH", f"{prefix}rds_on_max_mohm", ca.get("rds_on_conditions"), cb.get("rds_on_conditions"),
                     "No overlapping VGS test condition for Rds(on) at 25 °C between the two datasheets.")
                differences.append({"metric": f"{prefix}rds_on_max_mohm", "a": ca.get("rds_on_conditions"),
                                    "b": cb.get("rds_on_conditions"), "direction": "unknown",
                                    "note": "No common VGS test condition for Rds(on)"})
                evidence.append(_evidence_row("rds_on_max_mohm", prefix + "Rds(on) max (matched VGS)", "mOhm",
                                              ca.get("rds_on_conditions"), cb.get("rds_on_conditions"), "unknown", a, b,
                                              "No overlapping VGS condition"))
            else:
                ra_m, rb_m = ra.get("max_mohm"), rb.get("max_mohm")
                metric = f"rds_on_max_mohm@{_fmt(vgs_m)}V"
                if ra_m is None or rb_m is None:
                    add_risk("PARAM_UNKNOWN")
                    check = True
                    null_reason[metric] = "Rds(on) max missing on one side (null)"
                    evidence.append(_evidence_row(metric, prefix + f"Rds(on) max at VGS = {_fmt(vgs_m)} V", "mOhm",
                                                  ra_m, rb_m, "unknown", a, b, "max value not stated for one side"))
                else:
                    ev = _evidence_row(metric, prefix + f"Rds(on) max at VGS = {_fmt(vgs_m)} V, 25 °C", "mOhm",
                                       ra_m, rb_m, "equivalent", a, b,
                                       note=f"A typ {_fmt(ra.get('typ_mohm'))} mOhm @ ID {_fmt(ra.get('id_a'))} A; B typ {_fmt(rb.get('typ_mohm'))} mOhm @ ID {_fmt(rb.get('id_a'))} A")
                    delta = (float(rb_m) - float(ra_m)) / float(ra_m) * 100.0
                    if float(rb_m) > float(ra_m) * (1.0 + EQ_TOL):
                        add_risk("RDS_ON_HIGHER")
                        check = True
                        ev["direction"] = "b_worse"
                        ev["note"] = f"Candidate Rds(on) is {delta:.1f}% higher (limit +10%)"
                        differences.append(_diff_row(ev, delta))
                        warn("RDS_ON_HIGHER", metric, ra_m, rb_m, "Candidate Rds(on) max exceeds the +10% band at the matched VGS.")
                    elif float(rb_m) <= float(ra_m) * (1.0 - EQ_TOL):
                        improved.append(metric)
                        ev["direction"] = "b_better"
                        ev["note"] = f"Candidate Rds(on) is {abs(delta):.1f}% lower"
                        differences.append(_diff_row(ev, delta))
                    else:
                        ev["note"] = (ev["note"] + "; " if ev["note"] else "") + f"B within ±10% of A ({delta:+.1f}%)"
                        differences.append(_diff_row(ev, delta))
                    evidence.append(ev)

            # Switching side effects: Qg and Ciss
            for field, label, unit, code in (("qg_total_nc", "Total gate charge Qg", "nC", "QG_MUCH_HIGHER"),
                                             ("ciss_pf", "Input capacitance Ciss", "pF", "CISS_MUCH_HIGHER")):
                va, vb = ca.get(field), cb.get(field)
                if va is None or vb is None:
                    add_risk("PARAM_UNKNOWN")
                    check = True
                    null_reason[field] = "value missing on one side (null)"
                    evidence.append(_evidence_row(field, prefix + label, unit, va, vb, "unknown", a, b, "Parameter not recorded for one side"))
                    continue
                ev = _evidence_row(field, prefix + label, unit, va, vb, "equivalent", a, b)
                delta = (float(vb) - float(va)) / float(va) * 100.0
                if float(vb) > float(va) * (1.0 + SWITCH_TOL):
                    add_risk(code)
                    check = True
                    ev["direction"] = "b_worse"
                    ev["note"] = f"Candidate {field} is {delta:.1f}% higher (limit +30%)"
                    differences.append(_diff_row(ev, delta))
                    warn(code, f"{prefix}{field}", va, vb, f"Candidate {field} exceeds the +30% switching side-effect tolerance; verify gate drive.")
                elif delta > 5.0:
                    ev["note"] = f"Candidate is {delta:.1f}% higher (within the +30% tolerance)"
                    differences.append(_diff_row(ev, delta))
                    warn(f"{field}_HIGHER_NOTE", f"{prefix}{field}", va, vb, f"Candidate {field} is {delta:.1f}% higher — within the +30% tolerance, check gate resistor / drive.")
                elif delta < -5.0:
                    improved.append(field)
                    ev["direction"] = "b_better"
                    ev["note"] = f"Candidate is {abs(delta):.1f}% lower"
                    differences.append(_diff_row(ev, delta))
                evidence.append(ev)

            # VGS(th) window shift
            a_min, a_max = ca.get("vgs_th_min_v"), ca.get("vgs_th_max_v")
            b_min, b_max = cb.get("vgs_th_min_v"), cb.get("vgs_th_max_v")
            if a_min is not None and b_min is not None and abs(float(b_min)) < abs(float(a_min)) - VGS_TH_TOL_V:
                add_risk("VGS_TH_SHIFT")
                check = True
                differences.append({"metric": f"{prefix}vgs_th_min_v", "a": a_min, "b": b_min, "direction": "b_worse",
                                    "note": "Candidate minimum VGS(th) is more than 0.5 V lower — false turn-on risk"})
                warn("VGS_TH_SHIFT", f"{prefix}vgs_th_min_v", a_min, b_min, "Candidate VGS(th) min is more than 0.5 V lower.")
            if a_max is not None and b_max is not None and abs(float(b_max)) > abs(float(a_max)) + VGS_TH_TOL_V:
                add_risk("VGS_TH_SHIFT")
                check = True
                differences.append({"metric": f"{prefix}vgs_th_max_v", "a": a_max, "b": b_max, "direction": "b_worse",
                                    "note": "Candidate maximum VGS(th) is more than 0.5 V higher — may not turn on fully"})
                warn("VGS_TH_SHIFT", f"{prefix}vgs_th_max_v", a_max, b_max, "Candidate VGS(th) max is more than 0.5 V higher.")
            if a_min is not None and a_max is not None:
                evidence.append(_evidence_row("vgs_th_range_v", prefix + "Gate threshold voltage VGS(th) range", "V",
                                              f"{_fmt(a_min)} .. {_fmt(a_max)}", (f"{_fmt(b_min)} .. {_fmt(b_max)}" if b_min is not None and b_max is not None else "not fully listed"),
                                              "equivalent" if (b_min is not None and b_max is not None and abs(float(b_min)) >= abs(float(a_min)) - VGS_TH_TOL_V and abs(float(b_max)) <= abs(float(a_max)) + VGS_TH_TOL_V) else "different",
                                              a, b))

            # Gate ESD protection & integrated Schottky
            if ca.get("esd_protected_gate") is True and cb.get("esd_protected_gate") is not True:
                add_risk("ESD_GATE_MISSING")
                check = True
                differences.append({"metric": f"{prefix}esd_protected_gate", "a": True, "b": cb.get("esd_protected_gate"),
                                    "direction": "b_worse", "note": "Original has an integrated gate ESD protection diode; candidate does not state one"})
            if (ca.get("body_diode") or {}).get("integrated_schottky") is True and (cb.get("body_diode") or {}).get("integrated_schottky") is not True:
                add_risk("SCHOTTKY_MISSING")
                check = True
                differences.append({"metric": f"{prefix}body_diode.integrated_schottky", "a": True,
                                    "b": (cb.get("body_diode") or {}).get("integrated_schottky"), "direction": "b_worse",
                                    "note": "Original has an integrated body-diode Schottky; candidate does not"})

    # Lifecycle
    lc_b = (b.get("lifecycle") or {}).get("status")
    if lc_b in ("NRND", "LTB", "OBSOLETE"):
        add_risk("LIFECYCLE_RISK")
        check = True
        differences.append({"metric": "lifecycle.status", "a": (a.get("lifecycle") or {}).get("status"), "b": lc_b,
                            "direction": "b_worse", "note": f"Candidate lifecycle status is {lc_b}"})

    # 4. Staleness
    sa, sb = stale_info(a, today), stale_info(b, today)
    stale_doc = {"a": sa, "b": sb, "any_stale": bool(sa["stale"] or sb["stale"]), "warning": None}
    if sa["stale"] or sb["stale"]:
        add_risk("STALE_SOURCE")
        stale_doc["warning"] = ("Datasheet verification is older than 90 days for "
                                + ", ".join(x for x, s in (("A", sa), ("B", sb)) if s["stale"])
                                + "; re-verify against the current datasheet.")

    if blocking:
        grade = "INCOMPATIBLE_BLOCKED"
    elif check:
        grade = "PARAMETRIC_NEAR_CHECK_REQUIRED"
    elif improved:
        grade = "UPGRADE_CANDIDATE"
    else:
        grade = "EXACT_DROP_IN_CANDIDATE"

    order = {"blocking": 0, "check": 1, "warning": 2}
    risk_sorted = sorted(risk, key=lambda c: (order.get(RISK_CODES.get(c, {}).get("severity", "warning"), 3), c))

    return {
        "family": FAMILY,
        "a": a.get("mpn"),
        "b": b.get("mpn"),
        "verdict": grade,
        "blocking": blocking,
        "candidate_only": True,
        "differences": differences,
        "risk_codes": risk_sorted,
        "evidence": evidence,
        "diff_warnings": diff_warnings,
        "matched_vgs_v": matched_vgs[0] if len(matched_vgs) == 1 else matched_vgs,
        "null_reason": null_reason,
        "improvements": sorted(set(improved)),
        "stale": stale_doc,
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
        "data_policy": {"catalog_commercial_data": "not_stored", "source": "manufacturer_datasheet_facts",
                        "stale_after_days": STALE_DAYS},
        "evaluated_at": evaluated_at,
        "dataset_version": "0.1.0",
    }


compare_pair = evaluate_pair
