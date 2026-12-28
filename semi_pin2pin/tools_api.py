"""Reference implementations of the three MVP MCP tool contracts (stage 1).

These functions are transport-agnostic: they are what an MCP server (or the
web pages) calls. Every response is wrapped with the advisory disclaimer and
``price_stock: "not_provided"``; distributor search links are the only
outbound commercial reference (never prices/stock).

Tool names (merged from the 3-agent agreement):
  * find_pin_compatible_alternatives  (Gemini alias: semi_find_pin_compatible)
  * verify_replacement
  * explain_replacement_differences  (Gemini alias: semi_diff_two_parts)
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

from .schema import ADVISORY_TEXT, VERDICT_GRADES
from .verdict import evaluate_pair

_GRADE_ORDER = {g: i for i, g in enumerate(VERDICT_GRADES)}


def _not_found(mpn: str, kind: str = "part") -> Dict[str, Any]:
    return {
        "ok": False,
        "error": "not_found",
        "message": f"{kind} not found in the SOIC-8 dual op-amp dataset: {mpn}",
        "mpn": mpn,
        "advisory_only": True,
        "price_stock": "not_provided",
    }


def find_pin_compatible_alternatives(
    mpn: str,
    parts: List[Dict[str, Any]],
    pairs: Optional[List[Dict[str, Any]]] = None,
    include_blocked: bool = False,
    today: Optional[_dt.date] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """Return ranked pin-compatible candidates for ``mpn``.

    If ``pairs`` is supplied (the precomputed 100-pair table), only those
    candidate pairs are considered; otherwise every other part in ``parts``
    is evaluated.
    """
    by_mpn = {p["mpn"]: p for p in parts}
    a = by_mpn.get(mpn)
    if a is None:
        return _not_found(mpn)

    verdicts: List[Dict[str, Any]] = []
    if pairs is not None:
        for pair in pairs:
            for field in ("a_to_b", "b_to_a"):
                vd = pair.get(field)
                if vd and vd.get("a") == mpn:
                    vd = dict(vd)
                    vd["candidate_basis"] = pair.get("candidate_basis")
                    verdicts.append(vd)
    else:
        for p in parts:
            if p["mpn"] == mpn:
                continue
            verdicts.append(evaluate_pair(a, p, today=today))

    if not include_blocked:
        verdicts = [v for v in verdicts if v["verdict"] != "INCOMPATIBLE_BLOCKED"]

    verdicts.sort(key=lambda v: (_GRADE_ORDER.get(v["verdict"], 99),
                                 len(v.get("risk_codes", [])), v["b"]))

    return {
        "ok": True,
        "mpn": mpn,
        "category": "SOIC-8 dual operational amplifier",
        "count": len(verdicts[:limit]),
        "results": verdicts[:limit],
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
        "distributor_lookup": "Use official distributor search links; prices/stock are not stored by this dataset.",
    }


def verify_replacement(
    mpn_a: str,
    mpn_b: str,
    parts: List[Dict[str, Any]],
    today: Optional[_dt.date] = None,
) -> Dict[str, Any]:
    """Return the full directed verdict for replacing ``mpn_a`` with ``mpn_b``."""
    by_mpn = {p["mpn"]: p for p in parts}
    if mpn_a not in by_mpn:
        return _not_found(mpn_a)
    if mpn_b not in by_mpn:
        return _not_found(mpn_b)
    verdict = evaluate_pair(by_mpn[mpn_a], by_mpn[mpn_b], today=today)
    return {
        "ok": True,
        "mpn_a": mpn_a,
        "mpn_b": mpn_b,
        "verdict": verdict,
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
    }


def explain_replacement_differences(
    mpn_a: str,
    mpn_b: str,
    parts: List[Dict[str, Any]],
    today: Optional[_dt.date] = None,
) -> Dict[str, Any]:
    """Return a human-readable explanation of every difference between two parts."""
    res = verify_replacement(mpn_a, mpn_b, parts, today=today)
    if not res.get("ok"):
        return res
    vd = res["verdict"]
    lines: List[str] = []
    lines.append(f"{mpn_a} -> {mpn_b}: {vd['verdict']}")
    if vd["differences"]:
        for d in vd["differences"]:
            lines.append(
                f"- {d.get('label', d.get('metric'))}: A={d.get('a')} B={d.get('b')} ({d.get('direction')})"
                + (f" — {d['note']}" if d.get("note") else "")
            )
    else:
        lines.append("- No parametric or feature difference beyond the +/-10% equivalence band.")
    if vd["risk_codes"]:
        lines.append("Risk codes: " + ", ".join(vd["risk_codes"]))
    return {
        "ok": True,
        "mpn_a": mpn_a,
        "mpn_b": mpn_b,
        "verdict": vd["verdict"],
        "explanation": "\n".join(lines),
        "differences": vd["differences"],
        "risk_codes": vd["risk_codes"],
        "evidence": vd["evidence"],
        "stale": vd["stale"],
        "advisory_only": True,
        "disclaimer": ADVISORY_TEXT,
        "price_stock": "not_provided",
    }
