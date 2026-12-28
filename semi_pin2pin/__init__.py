"""semi_pin2pin — SOIC-8 dual op-amp pin-to-pin replacement verdict engine (integrated in AI Mall v0.13.0).

Data policy: this package stores only facts taken from public manufacturer
datasheets (with provenance) and rule-based judgments derived from them. It
never stores distributor prices, stock, or lead times.
"""

from .schema import (
    STALE_AFTER_DAYS,
    ADVISORY_TEXT,
    VERDICT_GRADES,
    RISK_CODES,
    STANDARD_SOIC8_DUAL_OPAMP_PINOUT,
    age_days,
    is_stale,
    stale_info,
    validate_part,
    validate_pair_verdict,
    find_forbidden_fields,
)
from .verdict import evaluate_pair, compare_pair
from .loading import (
    load_sources,
    load_parts,
    load_pairs,
    index_parts,
    validate_dataset,
    stale_report,
)
from .tools_api import (
    find_pin_compatible_alternatives,
    verify_replacement,
    explain_replacement_differences,
)

__all__ = [
    "STALE_AFTER_DAYS",
    "ADVISORY_TEXT",
    "VERDICT_GRADES",
    "RISK_CODES",
    "STANDARD_SOIC8_DUAL_OPAMP_PINOUT",
    "age_days",
    "is_stale",
    "stale_info",
    "validate_part",
    "validate_pair_verdict",
    "find_forbidden_fields",
    "evaluate_pair",
    "compare_pair",
    "load_sources",
    "load_parts",
    "load_pairs",
    "index_parts",
    "validate_dataset",
    "stale_report",
    "find_pin_compatible_alternatives",
    "verify_replacement",
    "explain_replacement_differences",
]

__version__ = "0.1.0"
