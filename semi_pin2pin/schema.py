"""Schema, provenance and staleness rules for the SOIC-8 dual op-amp dataset.

Design rules (from the 3-agent agreement, see docs/SCHEMA.md):

* Only manufacturer-datasheet / JEDEC facts are stored, each with provenance:
  datasheet_url, document_id, revision, verified_at and a sha256 of the exact
  PDF inspected (or a ``null_reason`` when the hash could not be computed).
* Any missing value is ``None`` and MUST carry ``null_reason[field]``.
* Distributor prices / stock / lead times are NEVER stored. Every record
  carries ``price_stock: "not_provided"``. :func:`find_forbidden_fields`
  rejects any nested key that looks like a distributor commercial field.
* A record whose ``verified_at`` is older than 90 days is flagged ``stale``
  so every verdict that relies on it shows a warning.
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

STALE_AFTER_DAYS = 90
DATASET_VERSION = "0.1.0"
CATEGORY = "dual_operational_amplifier"
PACKAGE = "SOIC-8"

VERDICT_GRADES: Tuple[str, ...] = (
    "EXACT_DROP_IN_CANDIDATE",
    "UPGRADE_CANDIDATE",
    "PARAMETRIC_NEAR_CHECK_REQUIRED",
    "INCOMPATIBLE_BLOCKED",
)

ADVISORY_TEXT = (
    "Advisory only. Every verdict is a candidate judgment derived from the "
    "manufacturer datasheets cited in evidence (verified date and revision "
    "recorded). It is not a drop-in guarantee: re-check the current datasheet, "
    "application circuit, thermal and stability conditions before any BOM, "
    "layout or production change. Not intended for medical, aviation or "
    "automotive safety applications. Prices, stock and lead times are not "
    "stored or provided."
)

# Standard SOIC-8 dual op-amp pinout (pin -> function), used by the whole
# dataset. Pin names follow the JEDEC / industry-standard dual op-amp pinout.
STANDARD_SOIC8_DUAL_OPAMP_PINOUT: Dict[str, str] = {
    "1": "OUT1",
    "2": "IN1-",
    "3": "IN1+",
    "4": "V-",
    "5": "IN2+",
    "6": "IN2-",
    "7": "OUT2",
    "8": "V+",
}

_PIN_ALIASES = {
    "OUT1": "OUT1", "OUTA": "OUT1", "1OUT": "OUT1", "OUTA1": "OUT1",
    "OUT2": "OUT2", "OUTB": "OUT2", "2OUT": "OUT2",
    "IN1-": "IN1-", "1IN-": "IN1-", "INA-": "IN1-", "-INA": "IN1-", "IN-1": "IN1-", "IN1N": "IN1-",
    "IN1+": "IN1+", "1IN+": "IN1+", "INA+": "IN1+", "+INA": "IN1+", "IN+1": "IN1+", "IN1P": "IN1+",
    "IN2+": "IN2+", "2IN+": "IN2+", "INB+": "IN2+", "+INB": "IN2+", "IN+2": "IN2+", "IN2P": "IN2+",
    "IN2-": "IN2-", "2IN-": "IN2-", "INB-": "IN2-", "-INB": "IN2-", "IN-2": "IN2-", "IN2N": "IN2-",
    "V-": "V-", "VEE": "V-", "GND": "V-", "VSS": "V-", "NEG": "V-", "VN": "V-",
    "V+": "V+", "VCC": "V+", "VDD": "V+", "POS": "V+", "VP": "V+",
    "NC": "NC", "DNC": "NC", "N/C": "NC",
}


def canonical_pin_function(name: Optional[str]) -> Optional[str]:
    """Return the canonical pin function for a datasheet pin label."""
    if name is None:
        return None
    key = str(name).strip().upper().replace(" ", "").replace("_", "")
    if key in _PIN_ALIASES:
        return _PIN_ALIASES[key]
    return key or None


def canonical_pinout(pinout: Dict[str, Any]) -> Dict[str, Optional[str]]:
    return {str(k): canonical_pin_function(v) for k, v in sorted(pinout.items(), key=lambda kv: int(kv[0]))}


def pinout_matches_standard(pinout: Dict[str, Any]) -> bool:
    return canonical_pinout(pinout) == canonical_pinout(STANDARD_SOIC8_DUAL_OPAMP_PINOUT)


# ---------------------------------------------------------------------------
# Risk-code registry
# ---------------------------------------------------------------------------

# severity: "blocking" -> INCOMPATIBLE_BLOCKED
#           "check"    -> PARAMETRIC_NEAR_CHECK_REQUIRED
#           "warning"  -> informational only (does not change the grade)
RISK_CODES: Dict[str, Dict[str, str]] = {
    # --- blocking ---
    "PACKAGE_MISMATCH": {"severity": "blocking", "description": "Package is not the same SOIC-8 footprint."},
    "PINOUT_MISMATCH": {"severity": "blocking", "description": "At least one pin carries a different function; the board needs a layout/net change."},
    "CHANNEL_COUNT_MISMATCH": {"severity": "blocking", "description": "Channel count differs (dual vs single/quad); not a pin-compatible move."},
    "OUTPUT_TYPE_MISMATCH": {"severity": "blocking", "description": "Output stage differs (e.g. push-pull vs open-collector comparator)."},
    "NOT_UNITY_GAIN_STABLE": {"severity": "blocking", "description": "Candidate is not unity-gain stable while the original is."},
    "SUPPLY_RANGE_NOT_COVERING": {"severity": "blocking", "description": "Candidate supply range does not cover the original's operating supply range."},
    "NOT_DUAL_OP_AMP": {"severity": "blocking", "description": "Candidate is not a dual op-amp of the supported category."},
    # --- check (parametric / feature differences) ---
    "GBW_LOWER": {"severity": "check", "description": "Gain-bandwidth product is lower than the original (>10%)."},
    "SLEW_RATE_LOWER": {"severity": "check", "description": "Slew rate is lower than the original (>10%)."},
    "VOS_HIGHER": {"severity": "check", "description": "Maximum input offset voltage is higher than the original (>10%)."},
    "INPUT_BIAS_HIGHER": {"severity": "check", "description": "Input bias current is higher than the original (>10%)."},
    "IQ_HIGHER": {"severity": "check", "description": "Quiescent current per amplifier is higher than the original (>10%)."},
    "RRI_LOST": {"severity": "check", "description": "Original has rail-to-rail input, candidate does not."},
    "RRO_LOST": {"severity": "check", "description": "Original has rail-to-rail output, candidate does not."},
    "TEMP_RANGE_NARROWER": {"severity": "check", "description": "Candidate operating temperature range is narrower than the original."},
    "INPUT_TYPE_DIFFERENT": {"severity": "check", "description": "Input stage type changed (bipolar/JFET/CMOS); input bias, noise and source-impedance behaviour must be re-checked."},
    "PARAM_UNKNOWN": {"severity": "check", "description": "A compared parameter is not recorded for one side (null); cannot be treated as equal."},
    # --- warnings ---
    "STALE_SOURCE": {"severity": "warning", "description": "A datasheet verification record is older than 90 days; re-verify before use."},
    "INPUT_TYPE_UPGRADE_NOTE": {"severity": "warning", "description": "Input stage type differs from the original; treated as a check item."},
    "SUPPLY_RANGE_WIDER": {"severity": "warning", "description": "Candidate covers a wider supply range (a positive difference)."},
    "TEMP_RANGE_WIDER": {"severity": "warning", "description": "Candidate covers a wider temperature range (a positive difference)."},
}

BLOCKING_CODES = {k for k, v in RISK_CODES.items() if v["severity"] == "blocking"}

# ---------------------------------------------------------------------------
# Forbidden distributor / commercial fields
# ---------------------------------------------------------------------------

_FORBIDDEN_KEY_RE = re.compile(
    r"(^|_)(price|prices|cost|stock|inventory|stock_qty|qty|quantity|lead_?time|leadtime|"
    r"availability|avail|moq|distributor|distributors|digikey|mouser|lcsc|octopart|nexar|"
    r"cart|checkout|quote|pricing|unit_price|buy_url|order_url|in_stock)($|_)",
    re.IGNORECASE,
)

_ALLOWED_KEYS = {"price_stock"}  # value must be exactly "not_provided"


def find_forbidden_fields(obj: Any, path: str = "$") -> List[str]:
    """Recursively find keys that would store distributor price/stock/lead-time data."""
    hits: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k)
            child = f"{path}.{key}"
            if key in _ALLOWED_KEYS:
                if v != "not_provided":
                    hits.append(f"{child} = {v!r} (must be 'not_provided')")
            elif _FORBIDDEN_KEY_RE.search(key):
                hits.append(child)
            hits.extend(find_forbidden_fields(v, child))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_forbidden_fields(v, f"{path}[{i}]"))
    return hits


# ---------------------------------------------------------------------------
# Dates / staleness
# ---------------------------------------------------------------------------

def parse_date(value: Any) -> _dt.date:
    if isinstance(value, _dt.datetime):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    if isinstance(value, str):
        return _dt.date.fromisoformat(value[:10])
    raise ValueError(f"not an ISO date: {value!r}")


def age_days(verified_at: Any, today: Optional[_dt.date] = None) -> int:
    today = today or _dt.date.today()
    return (today - parse_date(verified_at)).days


def stale_info(record: Dict[str, Any], today: Optional[_dt.date] = None,
               max_age_days: int = STALE_AFTER_DAYS) -> Dict[str, Any]:
    prov = record.get("provenance", {}) if isinstance(record, dict) else {}
    verified = prov.get("verified_at")
    if not verified:
        return {"verified_at": None, "age_days": None, "stale": True, "threshold_days": max_age_days}
    days = age_days(verified, today)
    return {
        "verified_at": verified,
        "age_days": days,
        "stale": days > max_age_days,
        "threshold_days": max_age_days,
    }


def is_stale(record: Dict[str, Any], today: Optional[_dt.date] = None,
             max_age_days: int = STALE_AFTER_DAYS) -> bool:
    return bool(stale_info(record, today, max_age_days)["stale"])


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_REQUIRED_FIELDS = [
    "mpn", "manufacturer", "family", "description", "category", "package",
    "pin_count", "channels", "pinout", "supply_min_v", "supply_max_v",
    "gbw_mhz", "slew_rate_v_per_us", "vos_max_mv", "ib_typ_na", "ib_max_na",
    "iq_per_amp_ua", "input_type", "rail_to_rail_input", "rail_to_rail_output",
    "unity_gain_stable", "output_type", "temp_min_c", "temp_max_c",
    "price_stock", "provenance", "null_reason",
]

_NUMERIC_NONNULL = [
    "supply_min_v", "supply_max_v", "gbw_mhz", "slew_rate_v_per_us",
    "vos_max_mv", "ib_typ_na", "iq_per_amp_ua", "temp_min_c", "temp_max_c",
]
# ib_max_na may legitimately be null (many datasheets state only typical).

_PROVENANCE_REQUIRED = [
    "source_key", "source_type", "datasheet_url", "document_id", "revision",
    "verified_at", "verification_method",
]


def validate_part(record: Dict[str, Any], today: Optional[_dt.date] = None) -> List[str]:
    """Return a list of schema violations (empty list means valid)."""
    errors: List[str] = []
    if not isinstance(record, dict):
        return ["part record is not an object"]

    for field in _REQUIRED_FIELDS:
        if field not in record:
            errors.append(f"missing required field: {field}")

    if record.get("category") != CATEGORY:
        errors.append(f"category must be {CATEGORY!r}")
    if record.get("package") != PACKAGE:
        errors.append(f"package must be {PACKAGE!r}")
    if record.get("pin_count") != 8:
        errors.append("pin_count must be 8")
    if record.get("channels") != 2:
        errors.append("channels must be 2")
    if record.get("output_type") not in ("push_pull", "open_collector"):
        errors.append("output_type must be 'push_pull' or 'open_collector'")
    if record.get("input_type") not in ("bipolar", "jfet", "cmos"):
        errors.append("input_type must be bipolar/jfet/cmos")

    pinout = record.get("pinout")
    if not isinstance(pinout, dict) or not pinout_matches_standard(pinout):
        errors.append("pinout does not match the standard SOIC-8 dual op-amp pinout")

    if record.get("price_stock") != "not_provided":
        errors.append("price_stock must be 'not_provided'")

    null_reason = record.get("null_reason")
    if not isinstance(null_reason, dict):
        errors.append("null_reason must be an object")
        null_reason = {}

    for field in _REQUIRED_FIELDS:
        if field in ("null_reason", "pinout", "provenance", "price_stock"):
            continue
        if field in record and record[field] is None and field not in null_reason:
            errors.append(f"null field {field} has no null_reason")

    for field in _NUMERIC_NONNULL:
        if field in record and record[field] is None and field not in null_reason:
            errors.append(f"required numeric field is null without null_reason: {field}")
        if record.get(field) is not None:
            try:
                float(record[field])
            except (TypeError, ValueError):
                errors.append(f"numeric field {field} is not numeric: {record.get(field)!r}")

    if record.get("supply_min_v") is not None and record.get("supply_max_v") is not None:
        if float(record["supply_min_v"]) >= float(record["supply_max_v"]):
            errors.append("supply_min_v must be less than supply_max_v")
    if record.get("temp_min_c") is not None and record.get("temp_max_c") is not None:
        if float(record["temp_min_c"]) >= float(record["temp_max_c"]):
            errors.append("temp_min_c must be less than temp_max_c")

    prov = record.get("provenance")
    if not isinstance(prov, dict):
        errors.append("provenance must be an object")
    else:
        for field in _PROVENANCE_REQUIRED:
            if not prov.get(field):
                errors.append(f"provenance.{field} is required")
        url = prov.get("datasheet_url") or ""
        if not str(url).startswith("https://"):
            errors.append("provenance.datasheet_url must be an https URL")
        if prov.get("sha256") is None and "sha256" not in null_reason:
            errors.append("provenance.sha256 is null without null_reason['sha256']")
        if prov.get("verified_at"):
            try:
                d = parse_date(prov["verified_at"])
                if today is not None and d > today:
                    errors.append("provenance.verified_at is in the future")
            except ValueError:
                errors.append("provenance.verified_at is not an ISO date")

    if record.get("mpn") and record.get("provenance", {}).get("source_key"):
        pass  # cross-checked in validate_dataset (sources registry lookup)

    errors.extend(f"forbidden field: {h}" for h in find_forbidden_fields(record))
    return errors


def validate_pair_verdict(verdict_doc: Dict[str, Any], today: Optional[_dt.date] = None) -> List[str]:
    """Validate the shape of a single directed verdict object."""
    errors: List[str] = []
    if not isinstance(verdict_doc, dict):
        return ["verdict is not an object"]
    if verdict_doc.get("verdict") not in VERDICT_GRADES:
        errors.append(f"unknown verdict grade: {verdict_doc.get('verdict')!r}")
    for key in ("a", "b", "differences", "risk_codes", "evidence", "stale",
                "advisory_only", "disclaimer", "price_stock", "evaluated_at"):
        if key not in verdict_doc:
            errors.append(f"verdict missing field: {key}")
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
    if "blocking" in verdict_doc:
        blocking_codes = [c for c in verdict_doc.get("risk_codes", []) if c in BLOCKING_CODES]
        if bool(blocking_codes) != bool(verdict_doc["blocking"]):
            errors.append("blocking flag does not match blocking risk codes")
    if verdict_doc.get("verdict") == "INCOMPATIBLE_BLOCKED":
        if not any(c in BLOCKING_CODES for c in verdict_doc.get("risk_codes", [])):
            errors.append("INCOMPATIBLE_BLOCKED without a blocking risk code")
    else:
        if any(c in BLOCKING_CODES for c in verdict_doc.get("risk_codes", [])):
            errors.append("blocking risk code on a non-blocked verdict")
    errors.extend(f"forbidden field: {h}" for h in find_forbidden_fields(verdict_doc))
    return errors
