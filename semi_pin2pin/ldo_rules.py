"""Schema, validation and deterministic directional verdict engine for SOT-223-3 LDO regulators.

Family: ``ldo_sot223`` — SOT-223 (TO-261-4, 3 leads + thermal tab) positive fixed and
adjustable low-dropout linear voltage regulators (1117-class and compatible CMOS LDOs).

Design rules (same data policy as the SOIC-8 op-amp and MOSFET datasets):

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

Trap design (deliberately covered by the dataset):
* pin reversal — AP2114HA (1 IN, 2 GND, 3 OUT, tab GND) and MIC39100 (same reversed
  order) vs the standard 1117 order (1 ADJ/GND, 2 OUT, 3 IN, tab OUT) -> PINOUT_MISMATCH.
* fixed vs adjustable (same pinout) -> OUTPUT_TYPE_MISMATCH.
* fixed 3.3 V vs fixed 5.0 V / 1.2 V -> VOUT_MISMATCH.
* AEC-Q100 original replaced by a non-automotive part -> AEC_Q100_MISSING.
* MLCC/ESR stability: classic 1117 outputs want a tantalum / ESR band while CMOS LDOs
  are stable with 0-ohm ceramic capacitors -> CERAMIC_STABILITY / CERAMIC_OK.
* NRND source part (AZ1117 datasheet: NOT RECOMMENDED FOR NEW DESIGN) as candidate ->
  LIFECYCLE_RISK.
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, List, Optional, Tuple

from .schema import ADVISORY_TEXT, STALE_AFTER_DAYS, VERDICT_GRADES, find_forbidden_fields, parse_date, stale_info

FAMILY = "ldo_sot223"
CATEGORY = "sot223_ldo"
PACKAGE = "SOT-223"
JEDEC_CODE = "TO-261-4"

EQ_TOL = 0.10        # +/-10% equivalence band (output current, ratings within band)
DROPOUT_TOL = 0.25   # +25% dropout tolerance (check above this)
DROPOUT_GAIN = 0.20  # >=20% lower dropout counts as an improvement
IQ_TOL = 0.25        # +25% quiescent-current tolerance
IQ_GAIN = 0.50       # <=50% of the original quiescent current counts as an improvement
ACC_TOL_PP = 0.25    # 0.25 percentage point accuracy band
VOUT_TOL = 0.01      # fixed output voltage must match within 1%
VREF_TOL = 0.02      # adjustable reference must match within 2%
COUT_TOL = 0.50      # candidate min output capacitor +50% -> check
STALE_DAYS = STALE_AFTER_DAYS

# Standard SOT-223-3 pinouts in this dataset (canonical labels).
PINOUTS: Dict[str, Dict[str, str]] = {
    "standard": {"1": "GND/ADJ", "2": "OUT", "3": "IN", "tab": "OUT"},
    "reversed": {"1": "IN", "2": "GND", "3": "OUT", "tab": "GND"},
}
PINOUT_NAMES = {"standard": "Standard 1117 order (1 ADJ/GND, 2 OUT, 3 IN, tab OUT)",
                "reversed": "Reversed order (1 IN, 2 GND, 3 OUT, tab GND)"}

OUTPUT_TYPES = ("fixed", "adjustable")

# ---------------------------------------------------------------------------
# Risk-code registry
# ---------------------------------------------------------------------------

RISK_CODES: Dict[str, Dict[str, str]] = {
    # --- blocking ---
    "NOT_AN_LDO": {"severity": "blocking", "description": "Candidate is not a SOT-223-3 linear voltage regulator of the supported family."},
    "PACKAGE_MISMATCH": {"severity": "blocking", "description": "Package is not the SOT-223 (TO-261-4) footprint (3 leads + thermal tab)."},
    "PINOUT_MISMATCH": {"severity": "blocking", "description": "Pin functions differ (pin 1/2/3 or the tab): the board needs a layout change. Example: 1 IN / 2 GND / 3 OUT / tab GND instead of 1 ADJ/GND / 2 OUT / 3 IN / tab OUT."},
    "OUTPUT_TYPE_MISMATCH": {"severity": "blocking", "description": "One part is fixed-output and the other is adjustable (the feedback network or output voltage differs)."},
    "VOUT_MISMATCH": {"severity": "blocking", "description": "Fixed output voltage differs by more than 1% (for example 3.3 V vs 5.0 V or 3.3 V vs 1.2 V)."},
    "IOUT_INSUFFICIENT": {"severity": "blocking", "description": "Candidate rated output current is more than 10% lower than the original's."},
    "AEC_Q100_MISSING": {"severity": "blocking", "description": "Original is AEC-Q100 qualified and the candidate is not qualified / not stated as AEC-Q100."},
    "CROSS_FAMILY_MISMATCH": {"severity": "blocking", "description": "Parts belong to different device families (op-amp, MOSFET or LDO) and cannot replace each other."},
    # --- check ---
    "VIN_RATING_LOWER": {"severity": "check", "description": "Candidate maximum input voltage rating is lower than the original's — verify the board rail stays below the candidate's limit."},
    "VIN_MIN_HIGHER": {"severity": "check", "description": "Candidate needs a higher minimum input voltage than the original."},
    "IOUT_MARGIN_LOWER": {"severity": "check", "description": "Candidate rated output current is lower than the original's (within the 10% band)."},
    "DROPOUT_CONDITION_MISMATCH": {"severity": "check", "description": "The two datasheets quote dropout voltage at different test currents — dropout cannot be compared directly."},
    "DROPOUT_HIGHER": {"severity": "check", "description": "Candidate dropout voltage at the matched test current is more than 25% higher than the original's (less input headroom)."},
    "IQ_HIGHER": {"severity": "check", "description": "Candidate quiescent current is more than 25% higher than the original's (battery/standby budget)."},
    "VOUT_ACCURACY_WIDER": {"severity": "check", "description": "Candidate output-voltage accuracy is wider than the original's by more than 0.25 percentage points."},
    "VREF_MISMATCH": {"severity": "check", "description": "Adjustable reference voltage differs by more than 2% — recalculate the feedback divider."},
    "MIN_LOAD_HIGHER": {"severity": "check", "description": "Candidate adjustable version needs a higher minimum load current for regulation."},
    "CERAMIC_STABILITY": {"severity": "check", "description": "Original is specified stable with ceramic (low-ESR) capacitors; the candidate datasheet requires a tantalum capacitor or an ESR band — a low-ESR MLCC may oscillate."},
    "COUT_HIGHER": {"severity": "check", "description": "Candidate requires a larger minimum output capacitor than the original."},
    "TEMP_RANGE_NARROWER": {"severity": "check", "description": "Candidate operating temperature range is narrower than the original's."},
    "PARAM_UNKNOWN": {"severity": "check", "description": "A compared parameter is not recorded for one side (null); cannot be treated as equal."},
    "LIFECYCLE_RISK": {"severity": "check", "description": "Candidate lifecycle status is NRND, LTB or OBSOLETE."},
    # --- warnings / positive differences ---
    "STALE_SOURCE": {"severity": "warning", "description": "A datasheet verification record is older than 90 days; re-verify before use."},
    "VIN_MARGIN": {"severity": "warning", "description": "Candidate has a higher maximum input voltage rating (a positive difference)."},
    "VIN_MIN_LOWER": {"severity": "warning", "description": "Candidate operates from a lower minimum input voltage (a positive difference)."},
    "IOUT_MARGIN": {"severity": "warning", "description": "Candidate has at least 10% more rated output current (a positive difference)."},
    "DROPOUT_LOWER": {"severity": "warning", "description": "Candidate dropout voltage at the matched current is at least 20% lower (a positive difference)."},
    "IQ_LOWER": {"severity": "warning", "description": "Candidate quiescent current is at most half the original's (a positive difference)."},
    "VOUT_ACCURACY_TIGHTER": {"severity": "warning", "description": "Candidate output-voltage accuracy is tighter by at least 0.25 percentage points (a positive difference)."},
    "TEMP_RANGE_WIDER": {"severity": "warning", "description": "Candidate covers a wider operating temperature range (a positive difference)."},
    "CERAMIC_OK": {"severity": "warning", "description": "Candidate is specified stable with ceramic (0-ohm ESR) output capacitors (a positive difference)."},
    "AEC_Q100_ADDED": {"severity": "warning", "description": "Candidate is AEC-Q100 qualified while the original is not (a positive difference)."},
    "MIN_LOAD_LOWER": {"severity": "warning", "description": "Candidate adjustable version needs a lower minimum load current (a positive difference)."},
}

BLOCKING_CODES = {k for k, v in RISK_CODES.items() if v["severity"] == "blocking"}
CHECK_CODES = {k for k, v in RISK_CODES.items() if v["severity"] == "check"}


def _find_forbidden(obj: Any) -> List[str]:
    return find_forbidden_fields(obj)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_REQUIRED = [
    "mpn", "family", "manufacturer", "description", "output_type", "iout_max_a",
    "vin_min_v", "vin_max_v", "vin_abs_max_v", "dropout_conditions", "iq_ua",
    "accuracy_pct_25c", "min_load_ma", "pinout", "pinout_signature", "package",
    "stability", "thermal", "qualification", "lifecycle", "price_stock",
    "advisory_only", "candidate_only", "provenance", "null_reason",
]

_PROV_REQUIRED = [
    "source_key", "source_type", "datasheet_url", "document_id", "revision",
    "sha256", "verified_at", "verification_method", "evidence_locator",
]


def _null_paths(obj: Any, prefix: str = "") -> List[str]:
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
    if path in nr:
        return True
    alt = re.sub(r"\[(\d+)\]", "[]", path)
    if alt in nr:
        return True
    tail = path.split(".")[-1]
    return tail in nr


def expected_pinout(pinout_name: str, output_type: str) -> Dict[str, str]:
    p = dict(PINOUTS[pinout_name])
    if p["1"] == "GND/ADJ":
        p["1"] = "GND" if output_type == "fixed" else "ADJ"
    return p


def pinout_signature(pinout: Dict[str, str]) -> str:
    return "|".join(f"{k}:{v}" for k, v in sorted(pinout.items(), key=lambda kv: (kv[0] != "tab", kv[0])))


def pinout_name(pinout: Dict[str, str]) -> Optional[str]:
    keys = {str(k): str(v) for k, v in (pinout or {}).items()}
    for name in PINOUTS:
        std = PINOUTS[name]
        if set(keys) != set(std):
            continue
        ok = True
        for k, v in std.items():
            if v == "GND/ADJ":
                if keys[k] not in ("GND", "ADJ"):
                    ok = False
            elif keys[k] != v:
                ok = False
        if ok:
            return name
    return None


def validate_part(record: Dict[str, Any], today: Optional[_dt.date] = None) -> List[str]:
    errors: List[str] = []
    if not isinstance(record, dict):
        return ["part record is not an object"]

    for field in _REQUIRED:
        if field not in record:
            errors.append(f"missing required field: {field}")

    if record.get("family") != FAMILY:
        errors.append(f"family must be {FAMILY!r}")
    otype = record.get("output_type")
    if otype not in OUTPUT_TYPES:
        errors.append(f"output_type must be one of {OUTPUT_TYPES}")

    # output voltage / reference consistency
    if otype == "fixed":
        if not isinstance(record.get("vout_v"), (int, float)):
            errors.append("fixed output_type requires numeric vout_v")
        if record.get("vref_v") is not None:
            errors.append("fixed output_type must not set vref_v")
    elif otype == "adjustable":
        if not isinstance(record.get("vref_v"), (int, float)):
            errors.append("adjustable output_type requires numeric vref_v")
        if record.get("vout_v") is not None:
            errors.append("adjustable output_type must not set vout_v")

    for f in ("iout_max_a", "vin_max_v", "vin_abs_max_v", "accuracy_pct_25c"):
        v = record.get(f)
        if not isinstance(v, (int, float)):
            errors.append(f"{f} must be numeric")
    if record.get("vin_min_v") is not None and not isinstance(record.get("vin_min_v"), (int, float)):
        errors.append("vin_min_v must be numeric or null")
    if record.get("iq_ua") is not None and not isinstance(record.get("iq_ua"), (int, float)):
        errors.append("iq_ua must be numeric or null")
    if record.get("min_load_ma") is not None and not isinstance(record.get("min_load_ma"), (int, float)):
        errors.append("min_load_ma must be numeric or null")

    pkg = record.get("package")
    if not isinstance(pkg, dict):
        errors.append("package must be an object")
    else:
        if pkg.get("name") != PACKAGE:
            errors.append(f"package.name must be {PACKAGE!r}")
        if pkg.get("jedec_code") != JEDEC_CODE:
            errors.append(f"package.jedec_code must be {JEDEC_CODE!r}")
        if pkg.get("pins") != 4 or pkg.get("tab") is not True:
            errors.append("package must be 4-terminal (3 leads + thermal tab)")

    # pinout must match one of the two standard SOT-223-3 orders
    pin = record.get("pinout")
    pname = pinout_name(pin) if isinstance(pin, dict) else None
    if pname is None:
        errors.append(f"pinout is not a supported SOT-223-3 order: {pin!r}")
    else:
        want = expected_pinout(pname, otype or "fixed")
        if pin != want:
            errors.append(f"pinout does not match the {pname} order for a {otype} part: expected {want}")
        sig = pinout_signature(want)
        if record.get("pinout_signature") != sig:
            errors.append(f"pinout_signature must be {sig!r}")

    drop = record.get("dropout_conditions")
    if not isinstance(drop, list) or not drop:
        errors.append("dropout_conditions must be a non-empty list")
    else:
        for j, row in enumerate(drop):
            if not isinstance(row, dict):
                errors.append(f"dropout_conditions[{j}] is not an object")
                continue
            for f in ("current_a", "typ_mv", "max_mv", "condition"):
                if f not in row:
                    errors.append(f"dropout_conditions[{j}] missing {f}")
            if row.get("typ_mv") is None and not _covered(f"dropout_conditions[{j}].typ_mv", record.get("null_reason") or {}):
                errors.append(f"dropout_conditions[{j}].typ_mv is null without null_reason")
            if row.get("max_mv") is None and not _covered(f"dropout_conditions[{j}].max_mv", record.get("null_reason") or {}):
                errors.append(f"dropout_conditions[{j}].max_mv is null without null_reason")

    stab = record.get("stability")
    if not isinstance(stab, dict):
        errors.append("stability must be an object")
    else:
        if "ceramic_stable" not in stab:
            errors.append("stability.ceramic_stable is required (true/false/null)")
        if stab.get("min_cout_uf") is None and not _covered("stability.min_cout_uf", record.get("null_reason") or {}):
            errors.append("stability.min_cout_uf is null without null_reason")

    th = record.get("thermal")
    if not isinstance(th, dict):
        errors.append("thermal must be an object")
    else:
        for f in ("op_temp_min_c", "op_temp_max_c", "op_temp_type"):
            if f not in th:
                errors.append(f"thermal.{f} is required")
        if th.get("op_temp_type") not in ("TA", "TJ"):
            errors.append("thermal.op_temp_type must be 'TA' or 'TJ'")
        if isinstance(th.get("op_temp_min_c"), (int, float)) and isinstance(th.get("op_temp_max_c"), (int, float)):
            if th["op_temp_min_c"] >= th["op_temp_max_c"]:
                errors.append("thermal.op_temp_min_c must be less than thermal.op_temp_max_c")
        if th.get("rth_ja_c_per_w") is None and not _covered("thermal.rth_ja_c_per_w", record.get("null_reason") or {}):
            errors.append("thermal.rth_ja_c_per_w is null without null_reason")
        if th.get("rth_jc_c_per_w") is None and not _covered("thermal.rth_jc_c_per_w", record.get("null_reason") or {}):
            errors.append("thermal.rth_jc_c_per_w is null without null_reason")

    q = record.get("qualification")
    if not isinstance(q, dict) or "aec_q100" not in q:
        errors.append("qualification.aec_q100 is required (true/false/null)")
    elif q.get("aec_q100") is None and not _covered("qualification.aec_q100", record.get("null_reason") or {}):
        errors.append("qualification.aec_q100 is null without null_reason")

    lc = record.get("lifecycle")
    if not isinstance(lc, dict) or lc.get("status") not in ("ACTIVE", "NRND", "LTB", "OBSOLETE", "UNKNOWN"):
        errors.append("lifecycle.status must be ACTIVE, NRND, LTB, OBSOLETE or UNKNOWN")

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

    for path in (_null_paths(record.get("dropout_conditions"), "dropout_conditions")
                 + _null_paths(record.get("stability"), "stability")
                 + _null_paths(record.get("thermal"), "thermal")
                 + _null_paths(record.get("qualification"), "qualification")
                 + _null_paths(record.get("lifecycle"), "lifecycle")
                 + _null_paths(record.get("vout_adj_range_v"), "vout_adj_range_v")):
        if not _covered(path, null_reason):
            errors.append(f"null field {path} has no null_reason")
    for f in ("vin_min_v", "iq_ua", "min_load_ma", "vout_v", "vref_v", "accuracy_pct_over_temp", "iq_ua_max", "vout_adj_range_v"):
        if f in record and record.get(f) is None and not _covered(f, null_reason):
            errors.append(f"null field {f} has no null_reason")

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
    if isinstance(value, bool):
        return "yes" if value else "no"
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


def _pinout_compatible(pa: Any, pb: Any) -> bool:
    """Compare pin functions, treating pin 1 ADJ and GND as the same physical pin (ADJ/GND)."""
    if not isinstance(pa, dict) or not isinstance(pb, dict):
        return False
    if set(pa) != set(pb):
        return False
    for k in pa:
        va, vb = str(pa.get(k)), str(pb.get(k))
        if k == "1" and {va, vb} <= {"ADJ", "GND"}:
            continue
        if va != vb:
            return False
    return True


def _dropout_map(p: Dict[str, Any]) -> Dict[float, Dict[str, Any]]:
    out: Dict[float, Dict[str, Any]] = {}
    for r in p.get("dropout_conditions") or []:
        c = r.get("current_a")
        if c is None:
            continue
        out.setdefault(round(float(c), 3), r)
    return out


def _pick_dropout(a: Dict[str, Any], b: Dict[str, Any]) -> Tuple[Optional[float], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    am, bm = _dropout_map(a), _dropout_map(b)
    common = sorted(set(am) & set(bm))
    if not common:
        return None, None, None
    # highest common test current (closest to the rated load)
    chosen = common[-1]
    return chosen, am[chosen], bm[chosen]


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

    def add_risk(code: str) -> None:
        if code not in risk:
            risk.append(code)

    def warn(code: str, metric: str, target: Any, candidate: Any, message: str) -> None:
        diff_warnings.append({"code": code, "metric": metric, "target_value": target,
                              "candidate_value": candidate, "message": message})

    # 0. family
    if a.get("family") != FAMILY or b.get("family") != FAMILY:
        add_risk("NOT_AN_LDO")
        blocking = True
        differences.append({"metric": "family", "a": a.get("family"), "b": b.get("family"),
                            "direction": "incompatible", "note": "Supported family is SOT-223-3 LDO (ldo_sot223)"})

    # 1. Mechanical & pinout hard gates
    pkg_a, pkg_b = a.get("package") or {}, b.get("package") or {}
    if pkg_a.get("name") != pkg_b.get("name") or pkg_a.get("jedec_code") != pkg_b.get("jedec_code"):
        add_risk("PACKAGE_MISMATCH")
        blocking = True
        differences.append({"metric": "package", "a": f"{pkg_a.get('name')} {pkg_a.get('jedec_code')}",
                            "b": f"{pkg_b.get('name')} {pkg_b.get('jedec_code')}",
                            "direction": "incompatible", "note": "Both parts must be SOT-223 (TO-261-4, 3 leads + tab)"})

    pin_ok = _pinout_compatible(a.get("pinout"), b.get("pinout")) and bool(a.get("pinout_signature"))
    pin_note = "Same pin functions (pin 1/2/3 + tab)" if pin_ok else "Pin functions differ — layout/net change required"
    evidence.append(_evidence_row("pinout_equivalence", "Pin-to-pin function map (SOT-223-3)",
                                  "pin", a.get("pinout_signature"), b.get("pinout_signature"),
                                  "equivalent" if pin_ok else "incompatible", a, b, pin_note))
    if not pin_ok:
        add_risk("PINOUT_MISMATCH")
        blocking = True
        differences.append({"metric": "pinout_signature", "a": a.get("pinout_signature"),
                            "b": b.get("pinout_signature"), "direction": "incompatible",
                            "note": "Pin functions differ: " + str(a.get("pinout_signature")) + " vs " + str(b.get("pinout_signature"))})

    # 2. Output type / output voltage
    ta, tb = a.get("output_type"), b.get("output_type")
    if ta != tb:
        add_risk("OUTPUT_TYPE_MISMATCH")
        blocking = True
        differences.append({"metric": "output_type", "a": ta, "b": tb, "direction": "incompatible",
                            "note": "Fixed-output vs adjustable-output parts are not drop-in interchangeable"})
    elif ta == "fixed":
        va, vb = a.get("vout_v"), b.get("vout_v")
        ev = _evidence_row("vout_v", "Fixed output voltage", "V", va, vb, "equivalent", a, b)
        if va is not None and vb is not None:
            diff = (float(vb) - float(va)) / float(va)
            if abs(diff) > VOUT_TOL + 1e-9:
                add_risk("VOUT_MISMATCH")
                blocking = True
                ev["direction"] = "incompatible"
                ev["note"] = f"Output voltage differs: {_fmt(va)} V vs {_fmt(vb)} V ({diff * 100:+.1f}%)"
                differences.append(_diff_row(ev, diff * 100.0))
            else:
                ev["note"] = f"Nominal output matches within 1% ({diff * 100:+.1f}%)"
                if abs(diff) > 1e-9:
                    differences.append(_diff_row(ev, diff * 100.0))
        evidence.append(ev)
    else:  # both adjustable
        va, vb = a.get("vref_v"), b.get("vref_v")
        ev = _evidence_row("vref_v", "Adjustable reference voltage Vref", "V", va, vb, "equivalent", a, b)
        if va is not None and vb is not None:
            diff = (float(vb) - float(va)) / float(va)
            if abs(diff) > VREF_TOL + 1e-9:
                add_risk("VREF_MISMATCH")
                check = True
                ev["direction"] = "b_worse"
                ev["note"] = f"Vref differs by {diff * 100:+.1f}% — recalculate the feedback divider"
                differences.append(_diff_row(ev, diff * 100.0))
                warn("VREF_MISMATCH", "vref_v", va, vb, "Candidate reference voltage differs by more than 2%; the set output voltage will shift.")
            else:
                ev["note"] = f"Vref matches within 2% ({diff * 100:+.2f}%)"
                if abs(diff) > 1e-9:
                    differences.append(_diff_row(ev, diff * 100.0))
        evidence.append(ev)

    # 3. Input voltage ratings
    vmin_a, vmin_b = a.get("vin_min_v"), b.get("vin_min_v")
    vmax_a, vmax_b = a.get("vin_max_v"), b.get("vin_max_v")
    vabs_a, vabs_b = a.get("vin_abs_max_v"), b.get("vin_abs_max_v")
    ev = _evidence_row("vin_max_v", "Maximum input voltage (recommended / rated)", "V", vmax_a, vmax_b, "equivalent", a, b,
                       note=f"absolute maximum: A {_fmt(vabs_a)} V, B {_fmt(vabs_b)} V")
    if isinstance(vmax_a, (int, float)) and isinstance(vmax_b, (int, float)):
        if vmax_b < vmax_a - 1e-9:
            add_risk("VIN_RATING_LOWER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = (f"Candidate maximum input rating is lower ({_fmt(vmax_a)} V → {_fmt(vmax_b)} V) — "
                          f"verify the board rail stays below {_fmt(vmax_b)} V")
            differences.append(_diff_row(ev))
            warn("VIN_RATING_LOWER", "vin_max_v", vmax_a, vmax_b, "Candidate maximum input voltage rating is lower than the original's.")
        elif vmax_b > vmax_a + 1e-9:
            improved.append("vin_max_v")
            add_risk("VIN_MARGIN")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate rating is higher ({_fmt(vmax_a)} V → {_fmt(vmax_b)} V)"
            differences.append(_diff_row(ev))
    evidence.append(ev)
    if isinstance(vabs_b, (int, float)) and isinstance(vmax_a, (int, float)) and float(vabs_b) < float(vmax_a) - 1e-9:
        # candidate absolute maximum below the original's recommended maximum
        if "VIN_RATING_LOWER" not in risk:
            add_risk("VIN_RATING_LOWER")
            check = True
            warn("VIN_RATING_LOWER", "vin_abs_max_v", vmax_a, vabs_b,
                 "Candidate absolute-maximum input voltage is below the original's recommended maximum input voltage.")
            differences.append({"metric": "vin_abs_max_v", "label": "Absolute maximum input voltage", "a": vabs_a, "b": vabs_b,
                                "unit": "V", "direction": "b_worse",
                                "note": "Candidate absolute maximum is below the original's maximum rated input"})

    ev = _evidence_row("vin_min_v", "Minimum input voltage", "V", vmin_a, vmin_b, "equivalent", a, b)
    if isinstance(vmin_a, (int, float)) and isinstance(vmin_b, (int, float)):
        if vmin_b > vmin_a + 0.1 + 1e-9:
            add_risk("VIN_MIN_HIGHER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate needs a higher minimum input ({_fmt(vmin_a)} V → {_fmt(vmin_b)} V)"
            differences.append(_diff_row(ev))
            warn("VIN_MIN_HIGHER", "vin_min_v", vmin_a, vmin_b, "Candidate needs a higher minimum input voltage.")
        elif vmin_b < vmin_a - 0.1 - 1e-9:
            improved.append("vin_min_v")
            add_risk("VIN_MIN_LOWER")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate operates from a lower minimum input ({_fmt(vmin_a)} V → {_fmt(vmin_b)} V)"
            differences.append(_diff_row(ev))
        elif abs(float(vmin_b) - float(vmin_a)) > 1e-9:
            ev["note"] = f"Within 0.1 V ({float(vmin_b) - float(vmin_a):+.2f} V)"
            differences.append(_diff_row(ev))
    evidence.append(ev)

    # 4. Output current
    iout_a, iout_b = a.get("iout_max_a"), b.get("iout_max_a")
    if isinstance(iout_a, (int, float)) and isinstance(iout_b, (int, float)):
        ev = _evidence_row("iout_max_a", "Rated output current", "A", iout_a, iout_b, "equivalent", a, b)
        delta = (float(iout_b) - float(iout_a)) / float(iout_a) * 100.0
        if float(iout_b) < float(iout_a) * (1.0 - EQ_TOL) - 1e-9:
            add_risk("IOUT_INSUFFICIENT")
            blocking = True
            ev["direction"] = "incompatible"
            ev["note"] = f"Candidate rated current is {abs(delta):.1f}% lower (limit -10%)"
            differences.append(_diff_row(ev, delta))
        elif float(iout_b) < float(iout_a) - 1e-9:
            add_risk("IOUT_MARGIN_LOWER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate rated current is {abs(delta):.1f}% lower (inside the 10% band)"
            differences.append(_diff_row(ev, delta))
            warn("IOUT_MARGIN_LOWER", "iout_max_a", iout_a, iout_b, "Candidate rated output current is slightly lower than the original's.")
        elif float(iout_b) >= float(iout_a) * (1.0 + EQ_TOL) - 1e-9:
            improved.append("iout_max_a")
            add_risk("IOUT_MARGIN")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate rated current is {delta:.1f}% higher"
            differences.append(_diff_row(ev, delta))
        else:
            if abs(delta) > 1e-9:
                ev["note"] = f"Within ±10% ({delta:+.1f}%)"
                differences.append(_diff_row(ev, delta))
        evidence.append(ev)

    # 5. Dropout voltage at the matched test current
    cur, ra, rb = _pick_dropout(a, b)
    if cur is None:
        add_risk("DROPOUT_CONDITION_MISMATCH")
        check = True
        warn("DROPOUT_CONDITION_MISMATCH", "dropout_mv", a.get("dropout_conditions"), b.get("dropout_conditions"),
             "No overlapping dropout test current between the two datasheets.")
        differences.append({"metric": "dropout_mv", "a": a.get("dropout_conditions"), "b": b.get("dropout_conditions"),
                            "direction": "unknown", "note": "No common test current for dropout comparison"})
        evidence.append(_evidence_row("dropout_mv", "Dropout voltage (matched current)", "mV",
                                      a.get("dropout_conditions"), b.get("dropout_conditions"), "unknown", a, b,
                                      "No overlapping test current condition"))
    else:
        ta_mv, tb_mv = ra.get("typ_mv"), rb.get("typ_mv")
        metric = f"dropout_mv@{_fmt(cur)}A"
        if ta_mv is None or tb_mv is None:
            add_risk("PARAM_UNKNOWN")
            check = True
            null_reason[metric] = "dropout typ missing on one side (null)"
            evidence.append(_evidence_row(metric, f"Dropout voltage at {_fmt(cur)} A (typ)", "mV",
                                          ta_mv, tb_mv, "unknown", a, b, "value not stated for one side"))
        else:
            ev = _evidence_row(metric, f"Dropout voltage at {_fmt(cur)} A (typ)", "mV",
                               ta_mv, tb_mv, "equivalent", a, b,
                               note=(f"max: A {_fmt(ra.get('max_mv'))} mV, B {_fmt(rb.get('max_mv'))} mV; "
                                     f"A condition: {ra.get('condition')}; B condition: {rb.get('condition')}"))
            delta = (float(tb_mv) - float(ta_mv)) / float(ta_mv) * 100.0
            if float(tb_mv) > float(ta_mv) * (1.0 + DROPOUT_TOL):
                add_risk("DROPOUT_HIGHER")
                check = True
                ev["direction"] = "b_worse"
                ev["note"] = f"Candidate dropout is {delta:.1f}% higher (limit +25%)"
                differences.append(_diff_row(ev, delta))
                warn("DROPOUT_HIGHER", metric, ta_mv, tb_mv, "Candidate dropout voltage exceeds the +25% tolerance at the matched current.")
            elif float(tb_mv) <= float(ta_mv) * (1.0 - DROPOUT_GAIN):
                improved.append(metric)
                add_risk("DROPOUT_LOWER")
                ev["direction"] = "b_better"
                ev["note"] = f"Candidate dropout is {abs(delta):.1f}% lower"
                differences.append(_diff_row(ev, delta))
            else:
                ev["note"] = (ev["note"] + "; " if ev["note"] else "") + f"B within tolerance of A ({delta:+.1f}%)"
                differences.append(_diff_row(ev, delta))
            evidence.append(ev)

    # 6. Quiescent current
    iq_a, iq_b = a.get("iq_ua"), b.get("iq_ua")
    if iq_a is None and iq_b is None:
        evidence.append(_evidence_row("iq_ua", "Quiescent current (typ)", "uA", None, None, "unknown", a, b,
                                      "not recorded for either side (datasheet does not state it for this version)"))
    elif iq_a is None or iq_b is None:
        add_risk("PARAM_UNKNOWN")
        check = True
        null_reason["iq_ua"] = "quiescent current missing on one side (null)"
        evidence.append(_evidence_row("iq_ua", "Quiescent current (typ)", "uA", iq_a, iq_b, "unknown", a, b,
                                      "value not stated for one side — cannot be treated as equal"))
    else:
        ev = _evidence_row("iq_ua", "Quiescent current (typ)", "uA", iq_a, iq_b, "equivalent", a, b,
                           note=f"A condition: {a.get('iq_condition') or 'n/a'}; B condition: {b.get('iq_condition') or 'n/a'}")
        delta = (float(iq_b) - float(iq_a)) / float(iq_a) * 100.0
        if float(iq_b) > float(iq_a) * (1.0 + IQ_TOL):
            add_risk("IQ_HIGHER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate quiescent current is {delta:.1f}% higher (limit +25%)"
            differences.append(_diff_row(ev, delta))
            warn("IQ_HIGHER", "iq_ua", iq_a, iq_b, "Candidate quiescent current exceeds the +25% tolerance.")
        elif float(iq_b) <= float(iq_a) * IQ_GAIN:
            improved.append("iq_ua")
            add_risk("IQ_LOWER")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate quiescent current is {abs(delta):.1f}% lower"
            differences.append(_diff_row(ev, delta))
        else:
            ev["note"] = (ev["note"] + "; " if ev["note"] else "") + f"within tolerance ({delta:+.1f}%)"
            if abs(delta) > 1e-9:
                differences.append(_diff_row(ev, delta))
        evidence.append(ev)

    # 7. Output-voltage accuracy (25 C)
    ac_a, ac_b = a.get("accuracy_pct_25c"), b.get("accuracy_pct_25c")
    if isinstance(ac_a, (int, float)) and isinstance(ac_b, (int, float)):
        ev = _evidence_row("accuracy_pct_25c", "Output / reference accuracy at 25 °C", "%", ac_a, ac_b, "equivalent", a, b,
                           note=(f"over temperature: A {_fmt(a.get('accuracy_pct_over_temp'))} %, "
                                 f"B {_fmt(b.get('accuracy_pct_over_temp'))} %"))
        if float(ac_b) > float(ac_a) + ACC_TOL_PP + 1e-9:
            add_risk("VOUT_ACCURACY_WIDER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate accuracy is wider (±{_fmt(ac_b)}% vs ±{_fmt(ac_a)}%)"
            differences.append(_diff_row(ev))
            warn("VOUT_ACCURACY_WIDER", "accuracy_pct_25c", ac_a, ac_b, "Candidate output accuracy is wider by more than 0.25 percentage points.")
        elif float(ac_b) <= float(ac_a) - ACC_TOL_PP - 1e-9:
            improved.append("accuracy_pct_25c")
            add_risk("VOUT_ACCURACY_TIGHTER")
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate accuracy is tighter (±{_fmt(ac_b)}% vs ±{_fmt(ac_a)}%)"
            differences.append(_diff_row(ev))
        else:
            if abs(float(ac_b) - float(ac_a)) > 1e-9:
                ev["note"] = (ev["note"] + "; " if ev["note"] else "") + "within 0.25 pp"
                differences.append(_diff_row(ev))
        evidence.append(ev)

    # 8. Minimum load current (adjustable only)
    ml_a, ml_b = a.get("min_load_ma"), b.get("min_load_ma")
    if ta == "adjustable" and tb == "adjustable":
        if isinstance(ml_a, (int, float)) and isinstance(ml_b, (int, float)):
            ev = _evidence_row("min_load_ma", "Minimum load current for regulation (max)", "mA", ml_a, ml_b, "equivalent", a, b)
            if float(ml_b) > float(ml_a) * (1.0 + IQ_TOL) + 0.5:
                add_risk("MIN_LOAD_HIGHER")
                check = True
                ev["direction"] = "b_worse"
                ev["note"] = f"Candidate needs {_fmt(ml_b)} mA minimum load vs {_fmt(ml_a)} mA"
                differences.append(_diff_row(ev))
                warn("MIN_LOAD_HIGHER", "min_load_ma", ml_a, ml_b, "Candidate adjustable version needs a higher minimum load current.")
            elif float(ml_b) < float(ml_a) - 1e-9:
                improved.append("min_load_ma")
                add_risk("MIN_LOAD_LOWER")
                ev["direction"] = "b_better"
                ev["note"] = f"Candidate needs less minimum load ({_fmt(ml_b)} mA vs {_fmt(ml_a)} mA)"
                differences.append(_diff_row(ev))
            evidence.append(ev)
        elif ml_b is None and ml_a is not None:
            add_risk("PARAM_UNKNOWN")
            check = True
            evidence.append(_evidence_row("min_load_ma", "Minimum load current for regulation (max)", "mA", ml_a, ml_b, "unknown", a, b,
                                          "value not stated for candidate"))

    # 9. Output capacitor / stability (MLCC ESR trap)
    sa, sb = a.get("stability") or {}, b.get("stability") or {}
    cer_a, cer_b = sa.get("ceramic_stable"), sb.get("ceramic_stable")
    cout_a, cout_b = sa.get("min_cout_uf"), sb.get("min_cout_uf")
    ev = _evidence_row("ceramic_stability", "Stable with ceramic (low-ESR) output capacitor", "bool",
                       cer_a, cer_b, "equivalent", a, b,
                       note=(f"min Cout: A {_fmt(cout_a)} uF, B {_fmt(cout_b)} uF; "
                             f"A: {sa.get('note') or 'n/a'}; B: {sb.get('note') or 'n/a'}"))
    if cer_a is True and cer_b is not True:
        add_risk("CERAMIC_STABILITY")
        check = True
        ev["direction"] = "b_worse"
        ev["note"] = "Original is specified stable with ceramic (low-ESR) capacitors; candidate requires a tantalum capacitor / ESR band (MLCC may oscillate)"
        differences.append(_diff_row(ev))
        warn("CERAMIC_STABILITY", "ceramic_stability", cer_a, cer_b,
             "Candidate is not specified stable with low-ESR ceramic output capacitors — check the ESR requirement.")
    elif cer_a is False and cer_b is True:
        improved.append("ceramic_stable")
        add_risk("CERAMIC_OK")
        ev["direction"] = "b_better"
        ev["note"] = "Candidate is stable with 0-ohm ESR ceramic output capacitors (original asks for tantalum / an ESR band)"
        differences.append({"metric": "ceramic_stability", "label": ev["label"], "a": cer_a, "b": cer_b,
                            "unit": "bool", "direction": "b_better", "note": ev["note"]})
    elif cer_a is True and cer_b is None:
        add_risk("PARAM_UNKNOWN")
        check = True
        ev["direction"] = "unknown"
        ev["note"] = "Candidate datasheet does not state capacitor-type stability"
        differences.append(_diff_row(ev))
    evidence.append(ev)

    if isinstance(cout_a, (int, float)) and isinstance(cout_b, (int, float)):
        ev = _evidence_row("min_cout_uf", "Minimum output capacitance", "uF", cout_a, cout_b, "equivalent", a, b)
        if float(cout_b) > float(cout_a) * (1.0 + COUT_TOL) + 1e-9:
            add_risk("COUT_HIGHER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = f"Candidate needs a larger minimum output capacitor ({_fmt(cout_b)} uF vs {_fmt(cout_a)} uF)"
            differences.append(_diff_row(ev))
            warn("COUT_HIGHER", "min_cout_uf", cout_a, cout_b, "Candidate requires a larger minimum output capacitor.")
        elif float(cout_b) < float(cout_a) - 1e-9:
            ev["direction"] = "b_better"
            ev["note"] = f"Candidate needs less output capacitance ({_fmt(cout_b)} uF vs {_fmt(cout_a)} uF)"
        evidence.append(ev)

    # 10. Operating temperature range
    th_a, th_b = a.get("thermal") or {}, b.get("thermal") or {}
    lo_a, hi_a = th_a.get("op_temp_min_c"), th_a.get("op_temp_max_c")
    lo_b, hi_b = th_b.get("op_temp_min_c"), th_b.get("op_temp_max_c")
    if all(isinstance(x, (int, float)) for x in (lo_a, hi_a, lo_b, hi_b)):
        ev = _evidence_row("op_temp_range_c", "Operating temperature range", "degC",
                           f"{_fmt(lo_a)} .. {_fmt(hi_a)} ({th_a.get('op_temp_type')})",
                           f"{_fmt(lo_b)} .. {_fmt(hi_b)} ({th_b.get('op_temp_type')})", "equivalent", a, b)
        narrower = float(lo_b) > float(lo_a) + 1e-9 or float(hi_b) < float(hi_a) - 1e-9
        wider = (float(lo_b) < float(lo_a) - 1e-9) or (float(hi_b) > float(hi_a) + 1e-9)
        if narrower:
            add_risk("TEMP_RANGE_NARROWER")
            check = True
            ev["direction"] = "b_worse"
            ev["note"] = (f"Candidate range does not cover the original ({_fmt(lo_a)}..{_fmt(hi_a)} {th_a.get('op_temp_type')} vs "
                          f"{_fmt(lo_b)}..{_fmt(hi_b)} {th_b.get('op_temp_type')})")
            differences.append(_diff_row(ev))
            warn("TEMP_RANGE_NARROWER", "op_temp_range_c", f"{_fmt(lo_a)}..{_fmt(hi_a)}", f"{_fmt(lo_b)}..{_fmt(hi_b)}",
                 "Candidate operating temperature range is narrower than the original's.")
        elif wider:
            improved.append("op_temp_range_c")
            add_risk("TEMP_RANGE_WIDER")
            ev["direction"] = "b_better"
            ev["note"] = "Candidate covers a wider operating temperature range"
            differences.append(_diff_row(ev))
        evidence.append(ev)

    # 11. Qualification (AEC-Q100)
    qa, qb = (a.get("qualification") or {}).get("aec_q100"), (b.get("qualification") or {}).get("aec_q100")
    if qa is True and qb is not True:
        add_risk("AEC_Q100_MISSING")
        blocking = True
        differences.append({"metric": "aec_q100", "a": True, "b": qb, "direction": "incompatible",
                            "note": "Original is AEC-Q100 qualified; candidate is not stated as AEC-Q100 qualified"})
    elif qb is True and qa is not True:
        improved.append("aec_q100")
        add_risk("AEC_Q100_ADDED")
        differences.append({"metric": "aec_q100", "a": qa, "b": True, "direction": "b_better",
                            "note": "Candidate is AEC-Q100 qualified while the original is not"})

    # 12. Lifecycle
    lc_b = (b.get("lifecycle") or {}).get("status")
    if lc_b in ("NRND", "LTB", "OBSOLETE"):
        add_risk("LIFECYCLE_RISK")
        check = True
        differences.append({"metric": "lifecycle.status", "a": (a.get("lifecycle") or {}).get("status"), "b": lc_b,
                            "direction": "b_worse", "note": f"Candidate lifecycle status is {lc_b}"})

    # 13. Staleness
    sa_i, sb_i = stale_info(a, today), stale_info(b, today)
    stale_doc = {"a": sa_i, "b": sb_i, "any_stale": bool(sa_i["stale"] or sb_i["stale"]), "warning": None}
    if sa_i["stale"] or sb_i["stale"]:
        add_risk("STALE_SOURCE")
        stale_doc["warning"] = ("Datasheet verification is older than 90 days for "
                                + ", ".join(x for x, s in (("A", sa_i), ("B", sb_i)) if s["stale"])
                                + "; re-verify against the current datasheet.")

    # Muse M-81 review (2026-12-31): a higher rated output current alone must not make an UPGRADE —
    # the usable current of a SOT-223 LDO is set by the package thermal derating at VIN - VOUT.
    # IOUT_MARGIN stays recorded as a positive difference; an UPGRADE needs another improvement too.
    other_improvements = [x for x in set(improved) if x != "iout_max_a"]
    if blocking:
        grade = "INCOMPATIBLE_BLOCKED"
    elif check:
        grade = "PARAMETRIC_NEAR_CHECK_REQUIRED"
    elif other_improvements:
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
        "matched_dropout_current_a": cur,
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
