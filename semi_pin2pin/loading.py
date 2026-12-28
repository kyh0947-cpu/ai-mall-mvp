"""Dataset loading and whole-dataset validation helpers."""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .schema import (
    STALE_AFTER_DAYS,
    VERDICT_GRADES,
    find_forbidden_fields,
    stale_info,
    validate_part,
    validate_pair_verdict,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "semi"


def _load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_sources(path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or DATA_DIR / "sources.json"
    return _load_json(path)


def load_parts(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    path = path or DATA_DIR / "parts.json"
    doc = _load_json(path)
    return doc["parts"] if isinstance(doc, dict) else doc


def load_pairs(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    path = path or DATA_DIR / "pairs.json"
    doc = _load_json(path)
    return doc["pairs"] if isinstance(doc, dict) else doc


def index_parts(parts: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {p["mpn"]: p for p in parts}


def validate_dataset(parts: List[Dict[str, Any]], sources: Dict[str, Any],
                     pairs: Optional[List[Dict[str, Any]]] = None,
                     today: Optional[_dt.date] = None) -> List[str]:
    """Validate the whole stage-1 dataset and return all errors found."""
    errors: List[str] = []
    today = today or _dt.date.today()

    source_records = sources.get("sources", sources) if isinstance(sources, dict) else {}
    if not isinstance(source_records, dict):
        errors.append("sources.json must contain a 'sources' object keyed by source_key")
        source_records = {}

    mpns = set()
    for p in parts:
        mpn = p.get("mpn", "<no-mpn>")
        for e in validate_part(p, today):
            errors.append(f"part {mpn}: {e}")
        if mpn in mpns:
            errors.append(f"duplicate MPN: {mpn}")
        mpns.add(mpn)

        prov = p.get("provenance", {})
        src_key = prov.get("source_key")
        if src_key not in source_records:
            errors.append(f"part {mpn}: provenance.source_key {src_key!r} not found in sources.json")
        else:
            src = source_records[src_key]
            if prov.get("datasheet_url") != src.get("datasheet_url"):
                errors.append(f"part {mpn}: datasheet_url differs from sources.json[{src_key}]")
            if prov.get("revision") != src.get("revision"):
                errors.append(f"part {mpn}: revision differs from sources.json[{src_key}]")
            if prov.get("document_id") != src.get("document_id"):
                errors.append(f"part {mpn}: document_id differs from sources.json[{src_key}]")
            if prov.get("sha256") != src.get("sha256"):
                errors.append(f"part {mpn}: sha256 differs from sources.json[{src_key}]")

    if pairs is not None:
        seen = set()
        for pair in pairs:
            a, b = pair.get("a"), pair.get("b")
            key = tuple(sorted((str(a), str(b))))
            if key in seen:
                errors.append(f"duplicate pair: {a} - {b}")
            seen.add(key)
            if a not in mpns or b not in mpns:
                errors.append(f"pair references unknown MPN: {a} - {b}")
            for field, exp_a, exp_b in (("a_to_b", a, b), ("b_to_a", b, a)):
                vd = pair.get(field)
                if vd is None:
                    continue
                for e in validate_pair_verdict(vd, today):
                    errors.append(f"pair {a} -> {b} ({field}): {e}")
                if vd.get("a") != exp_a or vd.get("b") != exp_b:
                    errors.append(f"pair {a} -> {b} ({field}): verdict endpoints mismatch")

    # No distributor commercial fields anywhere in the data documents
    for name, doc in (("parts", parts), ("sources", sources), ("pairs", pairs)):
        if doc is None:
            continue
        hits = find_forbidden_fields(doc)
        for h in hits:
            errors.append(f"{name}: forbidden commercial field {h}")

    return errors


def stale_report(parts: List[Dict[str, Any]], today: Optional[_dt.date] = None,
                 max_age_days: int = STALE_AFTER_DAYS) -> Dict[str, Any]:
    today = today or _dt.date.today()
    rows = []
    for p in parts:
        info = stale_info(p, today, max_age_days)
        rows.append({"mpn": p["mpn"], "verified_at": info["verified_at"],
                     "age_days": info["age_days"], "stale": info["stale"]})
    return {
        "as_of": today.isoformat(),
        "threshold_days": max_age_days,
        "stale_count": sum(1 for r in rows if r["stale"]),
        "total": len(rows),
        "parts": rows,
    }
