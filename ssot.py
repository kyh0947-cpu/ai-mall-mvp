"""AI Mall — single source of truth (SSOT) for rule numbers, derived values and unit text.

Day 8 / Week 1 (v0.8.0): every numeric claim that appears on both Korean and
English surfaces (airline 100 Wh / 160 Wh thresholds, PD 3.1 EPR tiers,
power-sharing budgets, display bandwidth, unit formatting) is defined here once
and derived from these constants.  ``i18n_en.py``, ``render.py``,
``charging.py`` and the templates read from this module instead of repeating
literal numbers, and ``tests/test_mvp.py`` checks KO/EN numeric parity (0
mismatches).

Rules of the house:
- Numbers are *derived*, never typed twice.
- Unit text always has a space between number and unit: ``140 W``, ``240 W``,
  ``4K@60 Hz``, ``74.0 Wh``, ``20,000 mAh``.
- Values the seller does not print stay ``None`` / "not listed" (unverified) —
  never estimated.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

KST = timezone(timedelta(hours=9))


def today_kst() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Unit formatting (space between number and unit)
# ---------------------------------------------------------------------------

def fmt_num(value: Any, digits: int | None = None) -> str:
    if value is None:
        return "—"
    f = float(value)
    if digits is None:
        if f == int(f):
            return f"{int(f):,}"
        return f"{f:,.1f}"
    return f"{f:,.{digits}f}"


def fmt_unit(value: Any, unit: str, digits: int | None = None) -> str:
    """'140 W' · '74.0 Wh' · '20,000 mAh' — one space, always."""
    if value is None:
        return "not listed"
    return f"{fmt_num(value, digits)} {unit}"


def fmt_w(v: Any) -> str:
    return fmt_unit(v, "W")


def fmt_wh(v: Any) -> str:
    return fmt_unit(v, "Wh", 1)


def fmt_wh_limit(v: Any) -> str:
    """Threshold in Wh without decimals: '100 Wh', '160 Wh'."""
    if v is None:
        return "not listed"
    return f"{int(round(float(v)))} Wh"


def fmt_mah(v: Any) -> str:
    if v is None:
        return "not listed"
    return f"{int(round(float(v))):,} mAh"


def fmt_v(v: Any) -> str:
    if v is None:
        return "not listed"
    f = float(v)
    return f"{f:g} V"


def fmt_a(v: Any) -> str:
    if v is None:
        return "not listed"
    f = float(v)
    return f"{f:g} A"


def fmt_gbps(v: Any) -> str:
    if v is None:
        return "not listed"
    f = float(v)
    return f"{f:g} Gbps" if f != int(f) or f < 100 else f"{int(f)} Gbps"


def fmt_hz(v: Any) -> str:
    if v is None:
        return "not listed"
    f = float(v)
    return f"{f:g} Hz"


def fmt_krw(v: Any) -> str:
    if v is None:
        return "—"
    return f"₩{int(v):,}"


# ---------------------------------------------------------------------------
# 1. Airline power bank rules (Wh)
# ---------------------------------------------------------------------------
# ICAO/IATA framework used by the calculator:
#   * since 27 Mar 2026 (ICAO Technical Instructions addendum): power banks are
#     carry-on only, max 2 per person, no recharging on board;
#   * up to and including 100 Wh: no airline approval;
#   * > 100 Wh to 160 Wh: operator approval required (until 31 Dec 2026);
#   * from 1 Jan 2027 (IATA DGR 68th edition): power banks over 100 Wh are
#     forbidden for passengers and crew (flat 100 Wh ceiling);
#   * over 160 Wh: forbidden on passenger flights (always).
AIRLINE = {
    "default_voltage_v": 3.7,
    "no_approval_max_wh": 100.0,
    "approval_max_wh": 160.0,
    "typical_approval_units_max": 2,
    "max_powerbanks_per_person": 2,
    "rule_observed_at": "2026-12-27",
    "iata_dgr68_effective": "2027-01-01",
}

# Quick-reference capacities (mAh at 3.7 V) used on the KO & EN airline pages
AIRLINE_EXAMPLE_MAH: tuple[int, ...] = (5_000, 10_000, 20_000, 27_000, 30_000, 50_000)
# Capacities the pages call out by name (forms, FAQ)
AIRLINE_NAMED_EXAMPLES: tuple[int, ...] = (10_000, 20_000, 30_000, 50_000)


def powerbank_wh(capacity_mah: float, voltage: float = AIRLINE["default_voltage_v"]) -> float:
    return round(float(capacity_mah) / 1000.0 * float(voltage), 1)


def mah_limit_for_wh(limit_wh: float, voltage: float = AIRLINE["default_voltage_v"]) -> int:
    """mAh at which a battery reaches ``limit_wh`` (rounded to nearest mAh)."""
    return int(round(float(limit_wh) / float(voltage) * 1000.0))


def airline_verdict(wh: float, *, post_2027: bool = False) -> str:
    """allowed | airline_approval_required | forbidden (current 2026 framework)."""
    wh = float(wh)
    if wh <= AIRLINE["no_approval_max_wh"]:
        return "allowed"
    if wh <= AIRLINE["approval_max_wh"]:
        # From 1 Jan 2027 (IATA DGR 68) power banks over 100 Wh are forbidden.
        return "forbidden" if post_2027 else "airline_approval_required"
    return "forbidden"


def airline_reference() -> dict[str, Any]:
    """Derived reference numbers shared by KO and EN airline pages, FAQ and JSON-LD."""
    v = AIRLINE["default_voltage_v"]
    lo = AIRLINE["no_approval_max_wh"]
    hi = AIRLINE["approval_max_wh"]
    examples = []
    for mah in AIRLINE_EXAMPLE_MAH:
        w = powerbank_wh(mah, v)
        examples.append({"mah": mah, "wh": w, "verdict": airline_verdict(w),
                         "post_2027_verdict": airline_verdict(w, post_2027=True)})
    return {
        "default_voltage_v": v,
        "no_approval_max_wh": lo,
        "approval_max_wh": hi,
        "mah_at_no_approval_max": mah_limit_for_wh(lo, v),
        "mah_at_approval_max": mah_limit_for_wh(hi, v),
        "max_powerbanks_per_person": AIRLINE["max_powerbanks_per_person"],
        "typical_approval_units_max": AIRLINE["typical_approval_units_max"],
        "rule_observed_at": AIRLINE["rule_observed_at"],
        "iata_dgr68_effective": AIRLINE["iata_dgr68_effective"],
        "examples": examples,
        "by_mah": {str(e["mah"]): e for e in examples},
    }


# Airline-by-airline comparison table — observed 2026-12-27 KST from public
# airline / regulator pages (sources in ``source``).  Policy can change; the
# page says so and links the official source.
AIRLINES: list[dict[str, Any]] = [
    {"key": "icao", "name": "ICAO / IATA baseline (current, until 31 Dec 2026)",
     "per_person": "2 power banks",
     "under_100": "Carry-on only, no approval",
     "over_100_160": "Operator approval required (max 2)",
     "in_flight": "No recharging on board; do not use to charge devices (recommended)",
     "source": "IATA guidance to operators (27 Mar 2026 ICAO addendum)"},
    {"key": "iata_dgr68", "name": "IATA DGR 68th edition (from 1 Jan 2027)",
     "per_person": "2 power banks",
     "under_100": "Carry-on only, no approval",
     "over_100_160": "Forbidden (flat 100 Wh ceiling for power banks)",
     "in_flight": "No recharging on board",
     "source": "IATA DGR 68th edition §2.3.1.4 (effective 1 Jan 2027)"},
    {"key": "delta", "name": "Delta Air Lines (US)",
     "per_person": "2 power banks",
     "under_100": "Up to 100 Wh each, “no exceptions”",
     "over_100_160": "Not allowed for power banks (100–160 Wh allowance applies to spare batteries only, max 2)",
     "in_flight": "No recharging on board; not during taxi, take-off or landing",
     "source": "delta.com — Battery or Fuel-Powered Items"},
    {"key": "united", "name": "United Airlines (US)",
     "per_person": "Not published",
     "under_100": "Power banks “less than 100 Wh”",
     "over_100_160": "Spare batteries up to 2 with max 160 Wh (carry-on); power banks over 100 Wh not listed",
     "in_flight": "Not published",
     "source": "united.com — restricted items (policy summary, observed 2026-12-27)"},
    {"key": "ba", "name": "British Airways (UK)",
     "per_person": "Up to 4 spare batteries, of which up to 2 may be power banks",
     "under_100": "No approval",
     "over_100_160": "With British Airways approval",
     "in_flight": "Seat power only for charging devices, not power banks",
     "source": "britishairways.com — batteries (policy summary, observed 2026-12-27)"},
    {"key": "lufthansa", "name": "Lufthansa Group (Lufthansa · SWISS · Austrian · Brussels · Discover · Edelweiss)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Advance airline approval required",
     "in_flight": "Use and charging banned since 15 Jan 2026; not in the overhead bin",
     "source": "lufthansagroup.com — Power banks on board (15 Jan 2026 update)"},
    {"key": "emirates", "name": "Emirates (UAE)",
     "per_person": "1 power bank",
     "under_100": "Under 100 Wh only; capacity rating must be visible",
     "over_100_160": "Not allowed",
     "in_flight": "Use and charging banned since 1 Oct 2025; seat pocket or under-seat bag",
     "source": "emirates.com — power bank rules (effective 1 Oct 2025)"},
    {"key": "korean_air", "name": "Korean Air · Asiana · Jin Air · Air Busan · Air Seoul (KR)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Airline approval required (until 31 Dec 2026)",
     "in_flight": "Use and charging strictly prohibited since 26 Jan 2026; not in the overhead bin",
     "source": "koreanair.com notice (26 Jan 2026); ICAO baseline"},
]

AIRLINE_SOURCES_NOTE = (
    "Airline policies observed 2026-12-27 KST from public airline and regulator pages; "
    "confirm with your airline before travel — rules change and national rules sit on top."
)


def airline_multi_check(units: list[dict[str, Any]]) -> dict[str, Any]:
    """Sum several power banks / batteries and judge each one plus the carry count.

    ``units`` items: {"wh": float} or {"capacity_mah": float, "voltage": float}.
    The 100 Wh / 160 Wh limits apply per battery, not to the sum — the sum is
    reported for airline forms and to show how many banks are in the 100–160 Wh band.
    """
    rows: list[dict[str, Any]] = []
    for i, u in enumerate(units, start=1):
        wh = u.get("wh")
        if wh is None:
            if u.get("capacity_mah") is None:
                continue
            wh = powerbank_wh(float(u["capacity_mah"]), float(u.get("voltage") or AIRLINE["default_voltage_v"]))
        wh = round(float(wh), 1)
        verdict = airline_verdict(wh)
        rows.append({
            "index": i,
            "wh": wh,
            "capacity_mah": u.get("capacity_mah"),
            "verdict": verdict,
            "post_2027_verdict": airline_verdict(wh, post_2027=True),
        })
    total_wh = round(sum(r["wh"] for r in rows), 1)
    approval_units = sum(1 for r in rows if r["verdict"] == "airline_approval_required")
    forbidden_units = sum(1 for r in rows if r["verdict"] == "forbidden")
    allowed_units = sum(1 for r in rows if r["verdict"] == "allowed")
    if not rows:
        return {"count": 0, "units": [], "total_wh": 0.0, "verdict": "unknown",
                "approval_units": 0, "forbidden_units": 0, "allowed_units": 0,
                "max_per_person": AIRLINE["max_powerbanks_per_person"], "warnings": []}
    if forbidden_units:
        verdict = "forbidden"
    elif approval_units > AIRLINE["typical_approval_units_max"] or len(rows) > AIRLINE["max_powerbanks_per_person"]:
        verdict = "warning"
    elif approval_units:
        verdict = "airline_approval_required"
    else:
        verdict = "allowed"
    warnings: list[str] = []
    if forbidden_units:
        warnings.append(f"{forbidden_units} unit(s) are over 160 Wh — not allowed on passenger flights.")
    if approval_units:
        warnings.append(
            f"{approval_units} unit(s) are in the 100–160 Wh band: airline approval is required (until 31 Dec 2026); "
            f"from 1 Jan 2027 (IATA DGR 68) power banks over 100 Wh are forbidden."
        )
    if len(rows) > AIRLINE["max_powerbanks_per_person"]:
        warnings.append(
            f"{len(rows)} power banks exceed the ICAO limit of {AIRLINE['max_powerbanks_per_person']} per person "
            f"(since 27 Mar 2026)."
        )
    total_note = (
        "The 100 Wh / 160 Wh limits apply to each battery, not to the sum. "
        "The total is the sum of the rated Wh of every unit you entered."
    )
    return {
        "count": len(rows), "units": rows, "total_wh": total_wh, "verdict": verdict,
        "approval_units": approval_units, "forbidden_units": forbidden_units, "allowed_units": allowed_units,
        "max_per_person": AIRLINE["max_powerbanks_per_person"],
        "warnings": warnings, "total_note": total_note,
    }


# ---------------------------------------------------------------------------
# 2. USB-C PD 3.1 EPR (240 W / 140 W) & cable E-Marker
# ---------------------------------------------------------------------------
USB_PD = {
    "spr_max_w": 100,           # Standard Power Range: 20 V × 5 A
    "spr_3a_max_w": 60,         # 20 V × 3 A (no E-Marker required)
    "spr_voltage_v": 20,
    "spr_max_a": 5,
    "spr_3a_a": 3,
    "epr_max_w": 240,           # Extended Power Range: 48 V × 5 A
    "epr_max_v": 48,
    "epr_max_a": 5,
    "epr_fixed_voltages_v": (28, 36, 48),   # 140 W · 180 W · 240 W at 5 A
    "e_marker_required_above_a": 3,
    "e_marker_required_above_w": 60,
}

# PD 3.1 EPR fixed-voltage tiers (V × A = W)
PD_TIERS: list[dict[str, Any]] = [
    {"max_w": 60, "voltage_v": 20, "current_a": 3, "epr": False, "e_marker": False,
     "label": "SPR 20 V × 3 A (up to 60 W)"},
    {"max_w": 100, "voltage_v": 20, "current_a": 5, "epr": False, "e_marker": True,
     "label": "SPR 20 V × 5 A (up to 100 W)"},
    {"max_w": 140, "voltage_v": 28, "current_a": 5, "epr": True, "e_marker": True,
     "label": "EPR 28 V × 5 A (up to 140 W)"},
    {"max_w": 180, "voltage_v": 36, "current_a": 5, "epr": True, "e_marker": True,
     "label": "EPR 36 V × 5 A (up to 180 W)"},
    {"max_w": 240, "voltage_v": 48, "current_a": 5, "epr": True, "e_marker": True,
     "label": "EPR 48 V × 5 A (up to 240 W)"},
]

# The tiers are self-consistent by construction: V × A = max_w.
for _t in PD_TIERS:
    assert round(_t["voltage_v"] * _t["current_a"]) == _t["max_w"], _t


def pd_tier(watts: float) -> dict[str, Any] | None:
    """Requirement tier for a requested wattage; None above 240 W (PD 3.1 EPR ceiling)."""
    w = float(watts)
    if w <= 0 or w > USB_PD["epr_max_w"]:
        return None
    for t in PD_TIERS:
        if w <= t["max_w"]:
            return dict(t)
    return None


def pd_tier_table() -> list[dict[str, Any]]:
    """Rows for the tier table, derived from PD_TIERS with formatted unit text."""
    return [{
        "label": t["label"],
        "voltage": f"{t['voltage_v']} V",
        "current": f"{t['current_a']} A",
        "max_w": f"{t['max_w']} W",
        "epr": "Yes" if t["epr"] else "No",
        "e_marker": "Required" if t["e_marker"] else "Not required",
    } for t in PD_TIERS]


def epr_cable_check(requested_w: float, cable: dict[str, Any] | None) -> dict[str, Any]:
    """Cable E-Marker / rating check for a requested charge wattage.

    ``cable`` is a catalog product dict (``specs`` with max_power_w, max_current_a,
    e_marker) or None.  Unknown seller values stay unverified — never estimated.
    """
    w = float(requested_w)
    tier = pd_tier(w)
    checks: list[dict[str, Any]] = []
    if tier is None:
        return {
            "requested_w": w, "requested": fmt_w(w), "tier": None, "max_w": USB_PD["epr_max_w"],
            "verdict": "beyond_pd", "checks": [],
            "summary": f"{fmt_w(w)} is above the USB PD 3.1 EPR maximum of {fmt_w(USB_PD['epr_max_w'])} — no USB-C PD charger or cable can deliver it over a single USB-C cable.",
        }
    checks.append({
        "check": "PD tier", "status": "info",
        "detail": f"{fmt_w(w)} needs {tier['label']}" + (" (Extended Power Range)" if tier["epr"] else " (Standard Power Range)") +
                  f" — {tier['voltage_v']} V × {tier['current_a']} A.",
    })
    if tier["e_marker"]:
        if tier["epr"]:
            em_note = (f"Above {fmt_w(USB_PD['e_marker_required_above_w'])} ({USB_PD['e_marker_required_above_a']} A at 20 V) a USB-C cable must carry an E-Marker chip; "
                       f"EPR {tier['current_a']} A / {tier['voltage_v']} V cables are sold as 240 W-rated E-Marker cables.")
        else:
            em_note = (f"Above {fmt_w(USB_PD['e_marker_required_above_w'])} ({USB_PD['e_marker_required_above_a']} A at 20 V) a USB-C cable must carry an E-Marker chip; "
                       f"a {tier['current_a']} A / {tier['voltage_v']} V ({tier['max_w']} W) cable is E-Marker-rated.")
        checks.append({"check": "E-Marker", "status": "info", "detail": em_note})
    else:
        checks.append({
            "check": "E-Marker", "status": "info",
            "detail": f"Up to {fmt_w(USB_PD['e_marker_required_above_w'])} (20 V × 3 A) an E-Marker is not required.",
        })
    if cable is None:
        return {
            "requested_w": w, "requested": fmt_w(w), "tier": tier, "checks": checks,
            "verdict": "unverified", "cable": None,
            "summary": "Pick a cable from the measured catalog to check its seller-printed rating.",
        }
    sp = cable.get("specs") or {}
    max_w = sp.get("max_power_w")
    max_a = sp.get("max_current_a")
    e_marker = sp.get("e_marker")
    name = cable.get("name_ko") or ""
    # 1) rated power
    if max_w is None:
        checks.append({"check": "Cable rated power", "status": "unknown",
                       "detail": "Seller does not list a cable wattage (null_reason: max_power_w not printed) — cannot confirm."})
    elif float(max_w) >= w:
        checks.append({"check": "Cable rated power", "status": "pass",
                       "detail": f"Cable rating {fmt_w(max_w)} ≥ requested {fmt_w(w)}."})
    else:
        checks.append({"check": "Cable rated power", "status": "fail",
                       "detail": f"Cable rating {fmt_w(max_w)} < requested {fmt_w(w)} — the cable is the bottleneck. "
                                 f"Choose a {fmt_w(tier['max_w'])}-class cable with an E-Marker."})
    # 2) current
    if max_a is None:
        checks.append({"check": "Cable current", "status": "unknown",
                       "detail": "Seller does not list a cable current rating (null_reason: max_current_a not printed) — cannot confirm."})
    elif float(max_a) + 1e-9 >= tier["current_a"]:
        checks.append({"check": "Cable current", "status": "pass",
                       "detail": f"Cable {fmt_a(max_a)} ≥ required {tier['current_a']} A."})
    else:
        checks.append({"check": "Cable current", "status": "fail",
                       "detail": f"Cable {fmt_a(max_a)} < required {tier['current_a']} A for {fmt_w(w)}."})
    # 3) E-Marker
    if tier["e_marker"]:
        if e_marker is True:
            checks.append({"check": "E-Marker chip", "status": "pass", "detail": "Seller lists an E-Marker chip."})
        elif e_marker is False:
            checks.append({"check": "E-Marker chip", "status": "fail",
                           "detail": "Seller lists no E-Marker — a cable above 3 A / 60 W is required to carry one; it cannot be relied on for this wattage."})
        else:
            checks.append({"check": "E-Marker chip", "status": "unknown",
                           "detail": "Seller does not list an E-Marker (null_reason: e_marker not printed) — unverified. "
                                     "A 5 A / 240 W cable is normally E-Marker-rated; check the product label."})
    else:
        if e_marker is True:
            checks.append({"check": "E-Marker chip", "status": "pass", "detail": "E-Marker listed (not required at this wattage)."})
        else:
            checks.append({"check": "E-Marker chip", "status": "info", "detail": "Not required at this wattage (≤ 60 W)."})
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        verdict = "bottleneck"
        summary = f"This cable cannot deliver {fmt_w(w)} — see the failed checks."
    elif "unknown" in statuses:
        verdict = "unverified"
        summary = f"The seller does not print every value needed to confirm {fmt_w(w)} — marked unverified (not estimated)."
    else:
        verdict = "supported"
        summary = f"Cable matches the {fmt_w(w)} requirement on every seller-printed value."
    return {
        "requested_w": w, "requested": fmt_w(w), "tier": tier, "checks": checks,
        "verdict": verdict, "summary": summary,
        "cable": {"name": name, "max_power_w": max_w, "max_current_a": max_a, "e_marker": e_marker},
    }


# ---------------------------------------------------------------------------
# 3. GaN multi-port power sharing (total budget arithmetic only — no estimates)
# ---------------------------------------------------------------------------
POWER_SHARING_NOTE = (
    "Seller pages print the charger's total maximum output but not the per-port allocation matrix. "
    "This calculator compares the combined minimum requirement of your devices with the published total output; "
    "it never estimates how watts are split between ports (that stays unverified)."
)


def evaluate_power_sharing(total_w: float | None, ports_total: int | None, devices: list[dict[str, Any]]) -> dict[str, Any]:
    """Budget arithmetic for one charger and several devices.

    Devices carry required_w (minimum to run/charge normally) and max_w (rated max).
    """
    demand = sum(float(d["required_w"]) for d in devices)
    demand_max = sum(float(d.get("max_w") or d["required_w"]) for d in devices)
    checks: list[dict[str, Any]] = []
    rows = [{"id": d.get("id"), "name": d.get("name"), "required_w": float(d["required_w"]),
             "max_w": float(d.get("max_w") or d["required_w"])} for d in devices]
    if total_w is None:
        return {"rows": rows, "demand_w": demand, "demand_max_w": demand_max, "total_w": None,
                "verdict": "unknown", "checks": [{"check": "Total output", "status": "unknown",
                                                   "detail": "Seller does not list the charger total output — cannot check."}],
                "shortfall_w": None, "note": POWER_SHARING_NOTE}
    total = float(total_w)
    # ports
    if ports_total is None:
        checks.append({"check": "Port count", "status": "unknown",
                       "detail": "Seller does not list the total port count (null_reason)."})
    elif len(devices) <= ports_total:
        checks.append({"check": "Port count", "status": "pass",
                       "detail": f"{len(devices)} device(s), {ports_total} port(s) — enough ports."})
    else:
        checks.append({"check": "Port count", "status": "warning",
                       "detail": f"{len(devices)} devices but only {ports_total} port(s) — not enough ports."})
    # total budget: minimum requirement
    shortfall = round(max(0.0, demand - total), 1)
    if demand <= total:
        checks.append({"check": "Total budget (minimum)", "status": "pass",
                       "detail": f"Combined minimum requirement {fmt_w(demand)} ≤ charger total output {fmt_w(total)} — the budget fits, "
                                 f"but the per-port split is not printed by the seller (unverified)."})
    else:
        checks.append({"check": "Total budget (minimum)", "status": "fail",
                       "detail": f"Combined minimum requirement {fmt_w(demand)} exceeds the charger total output {fmt_w(total)} by {fmt_w(shortfall)} — "
                                 f"at least one device will drop below its required wattage (or charge slower). Which port is throttled and by how much is not printed (unverified)."})
    # rated max
    if demand_max > total:
        checks.append({"check": "Total budget (rated max)", "status": "info" if demand <= total else "warning",
                       "detail": f"Combined rated maximum {fmt_w(demand_max)} > total output {fmt_w(total)} — "
                                 f"not every device can reach its rated maximum at the same time."})
    else:
        checks.append({"check": "Total budget (rated max)", "status": "pass",
                       "detail": f"Combined rated maximum {fmt_w(demand_max)} ≤ total output {fmt_w(total)} — every device could reach its rated maximum if the allocation allows."})
    # single-device check
    for d in rows:
        if d["required_w"] > total:
            checks.append({"check": f"{d['name']} alone", "status": "fail",
                           "detail": f"{d['name']} needs {fmt_w(d['required_w'])} — more than the charger's total output {fmt_w(total)} even when used alone."})
    if any(c["status"] == "fail" for c in checks):
        verdict = "over_budget"
    elif any(c["status"] == "warning" for c in checks):
        verdict = "warning"
    else:
        verdict = "fits"
    return {"rows": rows, "demand_w": demand, "demand_max_w": demand_max, "total_w": total,
            "verdict": verdict, "checks": checks, "shortfall_w": shortfall, "note": POWER_SHARING_NOTE,
            "headroom_w": round(total - demand, 1) if demand <= total else 0.0}


# ---------------------------------------------------------------------------
# 4. Dual 4K@60 Hz dock — DisplayPort MST / link bandwidth
# ---------------------------------------------------------------------------
# Link data rates (after line coding) used for the bandwidth check.
DP_LINKS: dict[str, dict[str, Any]] = {
    "dp11_hbr": {"label": "DisplayPort 1.1 (HBR)", "raw_gbps": 8.64, "data_gbps": 6.48, "mst": False},
    "dp12_hbr2": {"label": "DisplayPort 1.2 (HBR2)", "raw_gbps": 21.6, "data_gbps": 17.28, "mst": True},
    "dp14_hbr3": {"label": "DisplayPort 1.4 (HBR3)", "raw_gbps": 32.4, "data_gbps": 25.92, "mst": True},
    "dp20_uhbr10": {"label": "DisplayPort 2.0 (UHBR10)", "raw_gbps": 40.0, "data_gbps": 38.8, "mst": True},
    "dp20_uhbr20": {"label": "DisplayPort 2.0 (UHBR20)", "raw_gbps": 80.0, "data_gbps": 77.4, "mst": True},
    "hdmi20": {"label": "HDMI 2.0", "raw_gbps": 18.0, "data_gbps": 14.4, "mst": False},
    "hdmi21": {"label": "HDMI 2.1", "raw_gbps": 48.0, "data_gbps": 42.67, "mst": False},
}

VIDEO = {
    "bits_per_channel": 8,
    "chroma": "4:4:4",
    "timing_overhead": 1.05,       # ~5 % blanking/audio allowance on active pixel bitrate
    "assumed_link": "dp14_hbr3",   # Thunderbolt 3/4 and USB-C DP Alt Mode docks commonly expose DP 1.4 HBR3
    "platforms": {"macos": "macOS", "windows": "Windows", "linux": "Linux"},
    "connections": {
        "usb-c-dp-alt": {"label": "USB-C DisplayPort Alt Mode (MST hub/dock)"},
        "thunderbolt": {"label": "Thunderbolt 3/4/5 or USB4 dock (separate DisplayPort tunnels)"},
    },
}

DISPLAY_PRESETS: list[dict[str, Any]] = [
    {"id": "4k60", "label": "4K (3840×2160) @ 60 Hz", "width": 3840, "height": 2160, "hz": 60},
    {"id": "4k30", "label": "4K (3840×2160) @ 30 Hz", "width": 3840, "height": 2160, "hz": 30},
    {"id": "4k120", "label": "4K (3840×2160) @ 120 Hz", "width": 3840, "height": 2160, "hz": 120},
    {"id": "1440p144", "label": "QHD (2560×1440) @ 144 Hz", "width": 2560, "height": 1440, "hz": 144},
    {"id": "1440p60", "label": "QHD (2560×1440) @ 60 Hz", "width": 2560, "height": 1440, "hz": 60},
    {"id": "1080p60", "label": "Full HD (1920×1080) @ 60 Hz", "width": 1920, "height": 1080, "hz": 60},
    {"id": "5k60", "label": "5K (5120×2880) @ 60 Hz", "width": 5120, "height": 2880, "hz": 60},
    {"id": "8k60", "label": "8K (7680×4320) @ 60 Hz", "width": 7680, "height": 4320, "hz": 60},
]
DISPLAY_BY_ID = {d["id"]: d for d in DISPLAY_PRESETS}

_CHROMA_FACTOR = {"4:4:4": 3.0, "4:2:2": 2.0, "4:2:0": 1.5}


def display_bandwidth_raw_gbps(width: int, height: int, hz: float, bpc: int = 8, chroma: str = "4:4:4") -> float:
    active = float(width) * float(height) * float(hz) * float(bpc) * _CHROMA_FACTOR.get(chroma, 3.0)
    return active * VIDEO["timing_overhead"] / 1e9


def display_bandwidth_gbps(width: int, height: int, hz: float, bpc: int = 8, chroma: str = "4:4:4") -> float:
    """Video data rate in Gbps: W × H × Hz × bits/channel × chroma factor × 1.05 / 1e9."""
    return round(display_bandwidth_raw_gbps(width, height, hz, bpc, chroma), 1)


_VIDEO_RE = re.compile(r"(4K|8K)\s*@\s*(\d+)\s*Hz")


def parse_video_label(label: Any) -> dict[str, Any] | None:
    """'듀얼 4K@60Hz' → {dual: True, res: '4K', hz: 60}; '4K' → {dual: False, res: '4K', hz: None}."""
    if not label:
        return None
    s = str(label)
    dual = ("듀얼" in s) or ("dual" in s.lower())
    m = _VIDEO_RE.search(s.replace(" ", ""))
    if m:
        return {"dual": dual, "res": m.group(1), "hz": int(m.group(2)), "raw": s}
    if "4K" in s or "8K" in s:
        res = "8K" if "8K" in s else "4K"
        return {"dual": dual, "res": res, "hz": None, "raw": s}
    return {"dual": dual, "res": None, "hz": None, "raw": s}


def format_video_label(label: Any) -> str:
    """Korean catalog video label → English text with the unit space: 'Dual 4K@60 Hz'."""
    if not label:
        return "not listed"
    p = parse_video_label(label)
    if not p:
        return "not listed"
    parts = []
    if p["dual"]:
        parts.append("Dual")
    if p["res"]:
        parts.append(p["res"] + (f"@{p['hz']} Hz" if p["hz"] else ""))
    if not parts:
        return str(label)
    return " ".join(parts)


def evaluate_dock(platform: str, connection: str, displays: list[dict[str, Any]],
                  hub: dict[str, Any] | None = None, cable: dict[str, Any] | None = None,
                  laptop: dict[str, Any] | None = None) -> dict[str, Any]:
    """Dual-display dock check: OS/MST support, link bandwidth, seller-printed hub/cable ratings, PD passthrough."""
    checks: list[dict[str, Any]] = []
    rows = []
    total_raw = 0.0
    for i, d in enumerate(displays, start=1):
        raw = display_bandwidth_raw_gbps(d["width"], d["height"], d["hz"], d.get("bpc", VIDEO["bits_per_channel"]), d.get("chroma", VIDEO["chroma"]))
        total_raw += raw
        rows.append({"index": i, "label": d["label"], "width": d["width"], "height": d["height"], "hz": d["hz"],
                     "bandwidth_gbps": round(raw, 1)})
    total = round(total_raw, 1)
    link = DP_LINKS[VIDEO["assumed_link"]]
    link_cap = link["data_gbps"]
    # 1) platform / MST
    if len(rows) >= 2:
        if connection == "usb-c-dp-alt":
            if platform == "macos":
                checks.append({"check": "macOS + DisplayPort MST", "status": "warning",
                               "detail": "macOS does not support DisplayPort MST for two independent extended displays over one USB-C DP Alt Mode link — "
                                         "both monitors mirror the same image. Use a Thunderbolt/USB4 dock (two separate DisplayPort tunnels) or a DisplayLink dock "
                                         "(needs the DisplayLink Manager driver). Thunderbolt/USB4 docks work because they carry separate DisplayPort streams, not MST."})
            elif platform in ("windows", "linux"):
                checks.append({"check": "MST platform support", "status": "pass",
                               "detail": "Windows and Linux support DisplayPort MST for independent displays when the laptop GPU and USB-C port support DP 1.2+ MST — "
                                         "check your laptop's spec."})
        else:
            checks.append({"check": "Thunderbolt / USB4 dual display", "status": "pass",
                           "detail": "A Thunderbolt 3/4/5 or USB4 dock carries two separate DisplayPort tunnels, so two independent displays work on macOS and Windows "
                                     "(the Mac model must also support two external displays — check Apple's spec for your chip)."})
    # 2) bandwidth
    if connection == "usb-c-dp-alt":
        req = total
        if req <= link_cap:
            checks.append({"check": "Link bandwidth (DP Alt Mode)", "status": "pass",
                           "detail": f"Required {fmt_gbps(req)} for all displays ≤ {link['label']} {fmt_gbps(link_cap)} (assumed; the hub's DisplayPort version is not printed) — "
                                     f"fits on paper ({round(link_cap - req, 1):g} Gbps headroom)."})
        else:
            checks.append({"check": "Link bandwidth (DP Alt Mode)", "status": "warning",
                           "detail": f"Required {fmt_gbps(req)} for all displays > {link['label']} {fmt_gbps(link_cap)} (assumed) — "
                                     f"exceeds the link unless DSC (Display Stream Compression) is supported by the laptop, hub and monitor. "
                                     f"Lower the refresh rate/resolution or use a Thunderbolt/DP 2.0 dock. The hub's DisplayPort version is not printed (unverified)."})
    else:
        for r in rows:
            if r["bandwidth_gbps"] <= link_cap:
                checks.append({"check": f"Display {r['index']} tunnel bandwidth", "status": "pass",
                               "detail": f"{r['label']} needs {fmt_gbps(r['bandwidth_gbps'])} ≤ {link['label']} {fmt_gbps(link_cap)} per Thunderbolt DP tunnel (assumed; TB 5 / USB4 v2 can carry more)."})
            else:
                checks.append({"check": f"Display {r['index']} tunnel bandwidth", "status": "warning",
                               "detail": f"{r['label']} needs {fmt_gbps(r['bandwidth_gbps'])} > {link['label']} {fmt_gbps(link_cap)} — lower the refresh rate or use a Thunderbolt 5 / DP 2.0 dock."})
    # 3) seller-printed hub rating
    if hub is not None:
        sp = hub.get("specs") or {}
        mv = parse_video_label(sp.get("max_video"))
        if mv is None:
            checks.append({"check": "Hub max video (seller-printed)", "status": "unknown",
                           "detail": "Seller does not print a max video rating for this hub (null_reason: max_video not listed) — unverified."})
        else:
            lbl = format_video_label(sp.get("max_video"))
            if len(rows) >= 2 and not mv["dual"]:
                checks.append({"check": "Hub max video (seller-printed)", "status": "warning",
                               "detail": f"Seller lists a single-display rating only ({lbl}) for this hub — two independent displays are not confirmed. "
                                         f"Only a hub that lists a dual-display rating (e.g. 'Dual 4K@60 Hz') is verified for two screens."})
            elif len(rows) >= 2 and mv["dual"]:
                checks.append({"check": "Hub max video (seller-printed)", "status": "pass",
                               "detail": f"Seller lists {lbl} for this hub."})
            else:
                checks.append({"check": "Hub max video (seller-printed)", "status": "info",
                               "detail": f"Seller lists {lbl} for this hub."})
    # 4) cable video rating
    if cable is not None:
        sp = cable.get("specs") or {}
        vo = parse_video_label(sp.get("video_output"))
        if vo is None:
            checks.append({"check": "Cable video rating", "status": "unknown",
                           "detail": "Seller does not print a video rating for this cable (null_reason: video_output not listed) — unverified for video."})
        else:
            lbl = format_video_label(sp.get("video_output"))
            if len(rows) >= 2 and not vo["dual"]:
                checks.append({"check": "Cable video rating", "status": "info",
                               "detail": f"Seller lists {lbl} for this cable. A single-cable dual-display setup uses the cable as one DisplayPort/Thunderbolt link; "
                                         f"the rating covers the link, not the number of screens."})
            else:
                checks.append({"check": "Cable video rating", "status": "pass", "detail": f"Seller lists {lbl} for this cable."})
        dr = sp.get("data_rate_gbps")
        if dr is not None and float(dr) <= 0.5:
            checks.append({"check": "Cable data rate", "status": "warning",
                           "detail": f"Cable data rate {fmt_gbps(dr)} is USB 2.0-class — it cannot carry DisplayPort Alt Mode video. Choose a cable that lists a video rating."})
    # 5) PD passthrough
    if hub is not None and laptop is not None:
        sp = hub.get("specs") or {}
        pd_in = sp.get("pd_input_w")
        need = float(laptop.get("max_w") or laptop.get("required_w") or 0)
        if pd_in is None:
            checks.append({"check": "Dock PD passthrough", "status": "unknown",
                           "detail": f"Seller does not print a PD input rating for this hub (null_reason: pd_input_w not listed) — laptop charging through the dock is unverified "
                                     f"({laptop.get('name_en') or laptop.get('name_ko') or laptop.get('name', 'laptop')} rated max {fmt_w(need)})."})
        elif float(pd_in) >= need:
            checks.append({"check": "Dock PD passthrough", "status": "pass",
                           "detail": f"Hub PD input {fmt_w(pd_in)} ≥ laptop rated max {fmt_w(need)}; the wattage actually passed through to the laptop is not printed by the seller (unverified)."})
        else:
            checks.append({"check": "Dock PD passthrough", "status": "warning",
                           "detail": f"Hub PD input {fmt_w(pd_in)} < laptop rated max {fmt_w(need)} — the dock may not keep the laptop at full charge. Use the laptop's own charger."})
    statuses = {c["status"] for c in checks}
    if "warning" in statuses or "fail" in statuses:
        verdict = "warning"
    elif "unknown" in statuses:
        verdict = "unverified"
    else:
        verdict = "pass"
    return {
        "rows": rows, "total_gbps": total, "verdict": verdict, "checks": checks,
        "assumed_link": {"key": VIDEO["assumed_link"], **link},
        "platform": platform, "connection": connection,
        "display_count": len(rows),
    }
