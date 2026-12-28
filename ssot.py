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
    "rule_observed_at": "2026-12-28",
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


# Airline-by-airline comparison table — observed 2026-12-28 KST from public
# airline / regulator pages (sources in ``source``).  Policy can change; the
# page says so and links the official source.
# Keys are shared by the /en/tools/airline-battery-wh calculator table and the
# /en/guides/airline-power-bank-rules-by-country-airline comparison guide.
AIRLINES: list[dict[str, Any]] = [
    {"key": "icao", "country": "Global (ICAO / IATA)", "name": "ICAO / IATA baseline (current, until 31 Dec 2026)",
     "per_person": "2 power banks",
     "under_100": "Carry-on only, no approval",
     "over_100_160": "Operator approval required (max 2)",
     "checked": "No — carry-on only",
     "in_flight": "No recharging on board; do not use to charge devices (recommended)",
     "storage": "With you / accessible",
     "short_circuit": "Individually protected against short circuit",
     "source": "IATA guidance to operators (27 Mar 2026 ICAO addendum)"},
    {"key": "iata_dgr68", "country": "Global (IATA)", "name": "IATA DGR 68th edition (from 1 Jan 2027)",
     "per_person": "2 power banks",
     "under_100": "Carry-on only, no approval",
     "over_100_160": "Forbidden (flat 100 Wh ceiling for power banks)",
     "checked": "No — carry-on only",
     "in_flight": "No recharging on board",
     "storage": "With you / accessible",
     "short_circuit": "Individually protected against short circuit",
     "source": "IATA DGR 68th edition §2.3.1.4 (effective 1 Jan 2027)"},
    {"key": "korean_air", "country": "Korea", "name": "Korean Air (Hanjin Group: Korean Air · Jin Air · Air Busan · Air Seoul)",
     "per_person": "2 power banks (since 20 Apr 2026)",
     "under_100": "No approval",
     "over_100_160": "Airline approval at check-in counter (until 31 Dec 2026)",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging strictly prohibited (since 26 Jan 2026)",
     "storage": "On your person, seat pocket or under the seat in front — never overhead bin",
     "short_circuit": "Insulating tape or one zip bag per power bank (required)",
     "source": "Korean Air notice (20 Apr 2026); Hanjin Group notice (26 Jan 2026)"},
    {"key": "asiana", "country": "Korea", "name": "Asiana Airlines (KR)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Airline approval required — 2 total including spare batteries in this band (until 31 Dec 2026)",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging prohibited (since 26 Jan 2026)",
     "storage": "On your person or in the seat pocket — not overhead bin",
     "short_circuit": "Individual bag, tape over terminals/USB ports, or terminal cap",
     "source": "Asiana notice (17 Apr 2026, effective 20 Apr 2026; use ban 26 Jan 2026)"},
    {"key": "jeju_air", "country": "Korea", "name": "Jeju Air (KR)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Not accepted — the published table caps power banks at 100 Wh",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging prohibited (since 22 Jan 2026)",
     "storage": "On your person or visible — never overhead bin",
     "short_circuit": "Individual plastic bag, insulating tape or terminal cap",
     "source": "jejuair.net — transport limitation page (observed 2026-12-28); Yonhap (21 Jan 2026)"},
    {"key": "jal", "country": "Japan", "name": "Japan Airlines — JAL (JP)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Up to 160 Wh each through 31 Dec 2026; from 1 Jan 2027 the ceiling drops to 100 Wh",
     "checked": "No — carry-on only",
     "in_flight": "Charging the power bank and charging other devices from it are prohibited",
     "storage": "With you — do not stow in overhead compartments",
     "short_circuit": "Original retail packaging or insulated terminals (tape / separate bag)",
     "source": "jal.co.jp — restricted items + notice of 9 Dec 2026 (100 Wh from 1 Jan 2027)"},
    {"key": "ana", "country": "Japan", "name": "All Nippon Airways — ANA (JP)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Up to 160 Wh through 31 Dec 2026; from 1 Jan 2027 only 100 Wh or less (approx. 27,000 mAh)",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging prohibited",
     "storage": "With you / accessible",
     "short_circuit": "Original retail packaging or insulated terminals (tape / separate bag)",
     "source": "ana.co.jp — restricted and prohibited items (observed 2026-12-28)"},
    {"key": "china_eastern", "country": "China", "name": "China Eastern (CAAC rules — all Chinese carriers)",
     "per_person": "2 power banks",
     "under_100": "No approval; CCC (3C) mark required on domestic flights (since 28 Jun 2025)",
     "over_100_160": "Airline approval required; CCC mark still required on domestic flights",
     "checked": "No — carry-on only",
     "in_flight": "No use or charging; keep the power switch off; not in overhead bin",
     "storage": "Under the seat in front or seat-back pocket — not overhead bin",
     "short_circuit": "Protected against short circuit; damaged/swollen/unmarked refused",
     "source": "ceair.com — lithium battery regulations; CAAC notice (28 Jun 2025); CAAC draft (11 Dec 2026)"},
    {"key": "delta", "country": "United States", "name": "Delta Air Lines (US)",
     "per_person": "2 power banks",
     "under_100": "Up to 100 Wh each, “no exceptions”",
     "over_100_160": "Not allowed for power banks (100–160 Wh allowance applies to spare batteries only, max 2)",
     "checked": "No — carry-on only",
     "in_flight": "No recharging on board; not during taxi, take-off or landing",
     "storage": "Carry-on / accessible",
     "short_circuit": "Protected from short circuit (FAA/TSA baseline)",
     "source": "delta.com — Battery or Fuel-Powered Items (observed 2026-12-27)"},
    {"key": "united", "country": "United States", "name": "United Airlines (US)",
     "per_person": "Not published",
     "under_100": "Power banks “less than 100 Wh”",
     "over_100_160": "Spare batteries up to 2 with max 160 Wh (carry-on); power banks over 100 Wh not listed",
     "checked": "No — carry-on only (FAA/TSA)",
     "in_flight": "Not published",
     "storage": "Carry-on / accessible",
     "short_circuit": "Protected from short circuit (FAA/TSA baseline)",
     "source": "united.com — restricted items (policy summary, observed 2026-12-27)"},
    {"key": "ba", "country": "United Kingdom", "name": "British Airways (UK)",
     "per_person": "2 power banks (within max 4 spare batteries)",
     "under_100": "No approval; capacity rating must be displayed",
     "over_100_160": "Not allowed for power banks — BA’s approval form excludes power banks",
     "checked": "No — carry-on only",
     "in_flight": "Seat power is for devices only, not power banks",
     "storage": "Seat pocket or bag under the seat in front",
     "short_circuit": "Original packaging, protective case, strong plastic bag or tape over terminals",
     "source": "britishairways.com — restricted items (observed 2026-12-28)"},
    {"key": "lufthansa", "country": "Europe (EU)", "name": "Lufthansa Group (Lufthansa · SWISS · Austrian · Brussels · Discover · Edelweiss · Eurowings · Air Dolomiti)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Advance airline approval required",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging banned since 15 Jan 2026",
     "storage": "Seat pocket, on your person or under the seat in front — not overhead bin",
     "short_circuit": "Original packaging, tape over terminals or a separate bag",
     "source": "lufthansagroup.com — Power banks on board (15 Jan 2026 update)"},
    {"key": "air_france", "country": "Europe (EU)", "name": "Air France (FR)",
     "per_person": "2 items in the 100–160 Wh band (power banks + spare batteries combined)",
     "under_100": "No approval",
     "over_100_160": "Advance approval mandatory (2 items max total, until 31 Dec 2026)",
     "checked": "No — carry-on only",
     "in_flight": "Using or charging prohibited",
     "storage": "Under your supervision and readily accessible — not overhead bin",
     "short_circuit": "Original packaging, plastic bag, individual pouch or tape over terminals",
     "source": "airfrance.co.uk — electronic devices, batteries and replacement batteries (observed 2026-12-28)"},
    {"key": "ryanair", "country": "Europe (EU)", "name": "Ryanair (IE)",
     "per_person": "2 power banks (within 20 spare batteries in total)",
     "under_100": "Only power banks up to 100 Wh are permitted",
     "over_100_160": "Not permitted in cabin or checked baggage",
     "checked": "No — carry-on only",
     "in_flight": "Use allowed except during taxi, take-off and landing; recharging the bank is banned",
     "storage": "On your person or under-seat cabin bag — not overhead lockers",
     "short_circuit": "Original retail packaging, tape over terminals or a separate bag/pouch",
     "source": "help.ryanair.com — permitted items on board (observed 2026-12-28)"},
    {"key": "easyjet", "country": "United Kingdom / EU", "name": "easyJet (UK)",
     "per_person": "2 power banks",
     "under_100": "No approval",
     "over_100_160": "Allowed up to 160 Wh per power bank (its published limit)",
     "checked": "No — cabin bags only",
     "in_flight": "Must not be recharged or used to charge other devices while on board",
     "storage": "Cabin bag, ideally where it can be monitored",
     "short_circuit": "Protect terminals / keep in a protective pouch",
     "source": "easyjet.com — restricted and unusual items (observed 2026-12-28)"},
    {"key": "emirates", "country": "UAE", "name": "Emirates (UAE)",
     "per_person": "1 power bank",
     "under_100": "Under 100 Wh only; capacity rating must be visible",
     "over_100_160": "Not allowed",
     "checked": "No — carry-on only",
     "in_flight": "Use and charging banned since 1 Oct 2025",
     "storage": "Seat pocket or under-seat bag",
     "short_circuit": "Protected against short circuit",
     "source": "emirates.com — power bank rules (effective 1 Oct 2025)"},
]

# Country / regulator comparison — same observation date, sources in ``source``.
POWERBANK_COUNTRY_RULES: list[dict[str, str]] = [
    {"key": "icao", "country": "Global — ICAO / IATA", "regulator": "ICAO Technical Instructions / IATA DGR 68",
     "count": "2 power banks per person (since 27 Mar 2026)",
     "under_100": "Carry-on only, no approval",
     "over_100_160": "Airline approval (until 31 Dec 2026) → forbidden from 1 Jan 2027",
     "checked": "Forbidden — carry-on only",
     "in_flight": "No recharging on board; do not use to charge devices (recommended)",
     "short_circuit": "Individually protected against short circuit",
     "source": "ICAO addendum 27 Mar 2026; IATA DGR 68th edition (effective 1 Jan 2027)"},
    {"key": "korea", "country": "Korea", "regulator": "Ministry of Land, Infrastructure and Transport (MOLIT)",
     "count": "2 power banks per person (since 20 Apr 2026)",
     "under_100": "No airline approval; carry-on only",
     "over_100_160": "Airline approval at the check-in counter (until 31 Dec 2026)",
     "checked": "Forbidden — carry-on only",
     "in_flight": "Use and charging prohibited (all Korean carriers)",
     "short_circuit": "Insulating tape or one zip bag per battery; keep on your person / visible, never overhead bin",
     "source": "MOLIT press release (8 Apr 2026, effective 20 Apr 2026); Korea.net (8 Apr 2026)"},
    {"key": "china", "country": "China", "regulator": "CAAC · SAMR CCC (3C) mark",
     "count": "2 power banks per person",
     "under_100": "No airline approval; CCC (3C) mark required on domestic flights (since 28 Jun 2025)",
     "over_100_160": "Airline approval required (until 31 Dec 2026)",
     "checked": "Forbidden — carry-on only",
     "in_flight": "No use or charging; power switch off; not in overhead bin",
     "short_circuit": "No short-circuit / damaged / swollen / unmarked units; label visible",
     "source": "CAAC notice (28 Jun 2025); CAAC draft rules (11 Dec 2026); China Eastern lithium battery page"},
    {"key": "japan", "country": "Japan", "regulator": "MLIT (Japan Civil Aviation Bureau)",
     "count": "2 power banks per person (since 24 Apr 2026)",
     "under_100": "No airline approval",
     "over_100_160": "Allowed up to 160 Wh through 31 Dec 2026; from 1 Jan 2027 only 100 Wh or less",
     "checked": "Forbidden — carry-on only",
     "in_flight": "Charging the power bank or charging devices from it is prohibited",
     "short_circuit": "Original packaging or insulated terminals (tape / separate bag); not in overhead bin",
     "source": "MLIT notice (effective 24 Apr 2026); JAL notice (9 Dec 2026); ANA baggage page"},
    {"key": "us", "country": "United States", "regulator": "FAA / TSA (49 CFR §175.10)",
     "count": "No federal count limit under 100 Wh (personal use); airlines may be stricter",
     "under_100": "Allowed, no airline approval",
     "over_100_160": "Airline approval, max 2 spare batteries per person (until 31 Dec 2026)",
     "checked": "Forbidden for spare batteries and power banks — carry-on only",
     "in_flight": "No recharging on board (ICAO); use rules vary by airline",
     "short_circuit": "Terminals protected with manufacturer packaging or tape; separate bags",
     "source": "faa.gov PackSafe — Airline Passengers and Batteries (updated 2 Oct 2026); tsa.gov — Power Banks"},
    {"key": "eu_uk", "country": "Europe & UK", "regulator": "EASA / UK CAA + national carriers",
     "count": "2 power banks per person (UK CAA / EASA baseline)",
     "under_100": "No approval",
     "over_100_160": "Airline approval required (many carriers refuse power banks over 100 Wh)",
     "checked": "Forbidden — carry-on only",
     "in_flight": "Several carriers ban all use and charging on board (Lufthansa Group, Air France, easyJet, Ryanair — recharging ban)",
     "short_circuit": "Original packaging, tape over terminals or a separate bag/pouch",
     "source": "UK CAA power bank guidance; Lufthansa Group; British Airways; Air France; Ryanair; easyJet (observed 2026-12-28)"},
]

# Other electronics and batteries in the cabin / hold — FAA/TSA + airline pages.
POWERBANK_ELECTRONICS_RULES: list[dict[str, str]] = [
    {"item": "Laptop, tablet, camera or phone (battery installed, ≤ 160 Wh)",
     "carry_on": "Yes", "checked": "Yes — powered off and protected from accidental activation",
     "rule": "Battery installed in a device up to 160 Wh may travel in either; 100–160 Wh needs airline approval on many carriers. Spare batteries are never allowed in the hold.",
     "source": "FAA PackSafe; TSA; JAL; ANA; Asiana"},
    {"item": "Spare lithium-ion battery (≤ 100 Wh)",
     "carry_on": "Yes", "checked": "No",
     "rule": "Carry-on only; terminals protected or each battery in a separate bag. Airline count limits vary (e.g. Japan: up to 20 spare ≤ 100 Wh in 2026; Asiana: up to 5 spare ≤ 100 Wh; BA: max 4 spare batteries in total).",
     "source": "FAA; JAL; ANA; Asiana; British Airways"},
    {"item": "Spare lithium-ion battery (100–160 Wh)",
     "carry_on": "Yes — airline approval", "checked": "No",
     "rule": "Max 2 per person with approval through 31 Dec 2026 (some carriers count power banks + spare batteries in this band together).",
     "source": "FAA; JAL; ANA; Air France; Asiana"},
    {"item": "Power bank / portable charger",
     "carry_on": "Yes — max 2 per person", "checked": "No",
     "rule": "≤ 100 Wh no approval; 100–160 Wh airline approval until 31 Dec 2026; from 1 Jan 2027 flat 100 Wh ceiling (IATA DGR 68). No use or recharging on board in Korea, Japan, China and most EU carriers.",
     "source": "ICAO/IATA; MOLIT; MLIT; CAAC; FAA/TSA; Lufthansa Group; Air France; BA; Ryanair; easyJet"},
    {"item": "E-cigarette / vape (lithium battery)",
     "carry_on": "Yes", "checked": "No",
     "rule": "Carry-on only, protected from short circuit; not to be used or charged on board (Lufthansa Group and Korean carriers include e-cigarettes in the same on-board ban).",
     "source": "FAA; TSA; JAL; Jeju Air; Lufthansa Group"},
    {"item": "Damaged, swollen or recalled battery / power bank",
     "carry_on": "No", "checked": "No",
     "rule": "Prohibited in both cabin and hold. Check the manufacturer model and recall lists before travel; an unreadable Wh rating can be refused.",
     "source": "FAA PackSafe; TSA; CAAC; Jeju Air; Korean Air"},
]

# What changes and when — observed 2026-12-28 KST.
POWERBANK_RULES_TIMELINE: list[dict[str, str]] = [
    {"date": "28 Jun 2025", "what": "China (CAAC): power banks without a clear CCC (3C) mark, or of a recalled model/batch, are prohibited on domestic flights."},
    {"date": "1 Oct 2025", "what": "Emirates: 1 power bank under 100 Wh only; use and charging banned."},
    {"date": "15 Jan 2026", "what": "Lufthansa Group: power bank use and charging banned on board; max 2 per person; not in the overhead bin."},
    {"date": "26 Jan 2026", "what": "Korean Air, Asiana, Jin Air, Air Busan and Air Seoul: in-flight use and charging of power banks prohibited."},
    {"date": "27 Mar 2026", "what": "ICAO Technical Instructions addendum: max 2 power banks per person, carry-on only, no recharging on board."},
    {"date": "20 Apr 2026", "what": "Korea (MOLIT): 2 power banks per person (≤ 160 Wh each; 100–160 Wh with airline approval) and no use/charging on board."},
    {"date": "24 Apr 2026", "what": "Japan (MLIT): max 2 power banks per person, no charging the power bank or charging devices from it on board."},
    {"date": "11 Dec 2026", "what": "China (CAAC) publishes draft rules: CCC mark extended to domestic-origin international flights and a transition to GB 47372-2026 (effective 1 Apr 2027) for domestically purchased power banks — not final yet; current rules apply."},
    {"date": "1 Jan 2027", "what": "IATA DGR 68th edition takes effect: power banks over 100 Wh are forbidden for passengers and crew — the 100–160 Wh approval tier closes. JAL and ANA move to a 100 Wh ceiling on flights boarding from this date."},
]

AIRLINE_SOURCES_NOTE = (
    "Airline policies observed 2026-12-28 KST from public airline and regulator pages; "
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


# ---------------------------------------------------------------------------
# 5. USB-C hub PD passthrough / power loss (Week 2, v0.9.0)
# ---------------------------------------------------------------------------
# A hub with PD passthrough feeds charger power to the laptop; the hub itself
# and its ports consume part of that budget. Sellers print the hub's PD input
# rating (mostly 100 W) but never the pass-through wattage -> the zero-loss
# ceiling is min(charger W, hub PD input W); any hub reserve is a USER
# assumption and is labelled as such (never seller data, never estimated).
HUB_POWER = {
    "note": (
        "A USB-C hub with PD passthrough passes the charger's power through to the laptop, but the hub "
        "controller and its ports draw part of that budget. Seller pages print the hub's PD input rating "
        "(mostly 100 W) but not the wattage that reaches the laptop. This calculator uses "
        "min(charger W, hub PD input W) as the zero-loss ceiling; a hub reserve you type in stays your own "
        "assumption and is never treated as seller data."
    ),
    "cable_note": (
        "The charger-to-hub cable must also carry the charger wattage — a 3 A cable tops out at 60 W; "
        "above 60 W a 5 A E-Marker cable is required."
    ),
}

HUB_POWER_MODE_EN = {
    "무전원": "Bus-powered (no power adapter of its own)",
    "유전원": "Self-powered (includes its own power adapter)",
    "유·무전원": "Bus or self-powered (optional power adapter)",
}


def evaluate_hub_power(charger_w: float | None, hub_pd_input_w: float | None, reserve_w: float | None,
                       laptop: dict[str, Any]) -> dict[str, Any]:
    """MacBook USB-C hub power loss / passthrough check.

    ``laptop``: {name, required_w, max_w}.  ``reserve_w`` is the USER's assumption of how much the hub
    keeps for itself and its ports (seller pages do not print it) — None keeps pass-through unverified.
    """
    name = laptop.get("name") or "laptop"
    req = float(laptop["required_w"])
    mx = float(laptop["max_w"])
    checks: list[dict[str, Any]] = []
    ceiling: float | None = None
    delivered: float | None = None

    # 1) charger output
    if charger_w is not None:
        checks.append({"check": "Charger output", "status": "info",
                       "detail": f"Charger rated {fmt_w(charger_w)} (PD output; fed into the hub's PD input port)."})
    # 2) hub PD input rating (seller-printed)
    if hub_pd_input_w is None:
        checks.append({"check": "Hub PD input (seller-printed)", "status": "unknown",
                       "detail": "Seller does not print a PD input rating for this hub (null_reason: pd_input_w not listed) — pass-through cannot be confirmed."})
    elif charger_w is not None and float(charger_w) > float(hub_pd_input_w):
        checks.append({"check": "Hub PD input (seller-printed)", "status": "warning",
                       "detail": f"Charger {fmt_w(charger_w)} exceeds the hub's PD input {fmt_w(hub_pd_input_w)} — the hub accepts at most {fmt_w(hub_pd_input_w)}; the rest cannot pass through."})
    else:
        checks.append({"check": "Hub PD input (seller-printed)", "status": "pass",
                       "detail": f"Hub PD input {fmt_w(hub_pd_input_w)}" + (f" ≥ charger {fmt_w(charger_w)}." if charger_w is not None else " (seller-printed).")})
    # 3) zero-loss ceiling
    if charger_w is not None and hub_pd_input_w is not None:
        ceiling = round(min(float(charger_w), float(hub_pd_input_w)), 1)
    elif charger_w is not None and hub_pd_input_w is None:
        ceiling = None
    elif hub_pd_input_w is not None and charger_w is None:
        ceiling = float(hub_pd_input_w)
    if ceiling is None:
        checks.append({"check": "Zero-loss ceiling (min of charger and hub input)", "status": "unknown",
                       "detail": "Cannot be calculated — the hub's PD input rating is not printed by the seller (unverified)."})
    elif ceiling >= mx:
        checks.append({"check": "Zero-loss ceiling (min of charger and hub input)", "status": "pass",
                       "detail": f"Ceiling {fmt_w(ceiling)} ≥ {name} rated max {fmt_w(mx)} — enough on paper if the hub took nothing."})
    elif ceiling >= req:
        checks.append({"check": "Zero-loss ceiling (min of charger and hub input)", "status": "info",
                       "detail": f"Ceiling {fmt_w(ceiling)} is below the rated max {fmt_w(mx)} but at or above the minimum {fmt_w(req)} — charges normally, not at peak speed."})
    else:
        checks.append({"check": "Zero-loss ceiling (min of charger and hub input)", "status": "fail",
                       "detail": f"Ceiling {fmt_w(ceiling)} < {name} minimum {fmt_w(req)} — the laptop cannot charge reliably through this hub even with zero loss."})
    # 4) hub reserve (user assumption)
    if reserve_w is None:
        checks.append({"check": "Hub reserve (hub + ports draw)", "status": "unknown",
                       "detail": "Seller does not print how much the hub keeps for itself and its ports (null_reason) — the wattage that reaches the laptop is unverified. If your hub manual states a figure, enter it as the reserve to model it."})
    elif reserve_w < 0:
        checks.append({"check": "Hub reserve (hub + ports draw)", "status": "warning",
                       "detail": "Reserve cannot be negative — enter 0 or more."})
    else:
        checks.append({"check": "Hub reserve (hub + ports draw)", "status": "info",
                       "detail": f"Assumed hub reserve {fmt_w(reserve_w)} — your input, not seller-printed data."})
    # 5) delivered to laptop (only with a ceiling and a reserve)
    if ceiling is not None and reserve_w is not None and reserve_w >= 0:
        delivered = round(max(0.0, ceiling - float(reserve_w)), 1)
        if delivered >= mx:
            checks.append({"check": "Delivered to laptop (ceiling − reserve)", "status": "pass",
                           "detail": f"{fmt_w(delivered)} ≥ {name} rated max {fmt_w(mx)} — covers the laptop's rated maximum."})
        elif delivered >= req:
            checks.append({"check": "Delivered to laptop (ceiling − reserve)", "status": "info",
                           "detail": f"{fmt_w(delivered)} is below rated max {fmt_w(mx)} but ≥ minimum {fmt_w(req)} — charges normally, not at peak speed."})
        else:
            checks.append({"check": "Delivered to laptop (ceiling − reserve)", "status": "fail",
                           "detail": f"{fmt_w(delivered)} < {name} minimum {fmt_w(req)} — below the minimum; use a higher-wattage charger, a lower-loss hub, or charge directly."})
        loss = round(float(charger_w) - delivered, 1) if charger_w is not None else None
        if loss is not None:
            checks.append({"check": "Power lost vs direct connection", "status": "info",
                           "detail": f"Charger {fmt_w(charger_w)} → hub → laptop {fmt_w(delivered)}: {fmt_w(loss)} not reaching the laptop (with your assumed reserve — an assumption, not seller data)."})
    else:
        checks.append({"check": "Delivered to laptop (ceiling − reserve)", "status": "unknown",
                       "detail": "Cannot be calculated without a seller-printed hub PD input and a hub reserve — stays unverified (never estimated)."})
    # 6) direct baseline
    if charger_w is not None:
        checks.append({"check": "Direct connection baseline", "status": "info",
                       "detail": f"Plugged straight into the laptop, the same charger can deliver up to {fmt_w(charger_w)} (subject to the cable: 5 A / E-Marker above 60 W). The hub path loses the hub reserve."})
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        verdict = "fail"
    elif "warning" in statuses:
        verdict = "warning"
    elif reserve_w is None or ceiling is None or "unknown" in statuses:
        verdict = "unverified"
    else:
        verdict = "pass"
    if ceiling is not None and reserve_w is not None and reserve_w >= 0:
        delivered = round(max(0.0, ceiling - float(reserve_w)), 1)
    return {
        "charger_w": charger_w, "pd_input_w": hub_pd_input_w, "reserve_w": reserve_w,
        "ceiling_w": ceiling, "delivered_w": delivered,
        "ceiling_text": fmt_w(ceiling) if ceiling is not None else "not listed",
        "delivered_text": fmt_w(delivered) if delivered is not None else "not listed",
        "laptop": {"name": name, "required_w": req, "max_w": mx},
        "checks": checks, "verdict": verdict, "note": HUB_POWER["note"],
    }


# ---------------------------------------------------------------------------
# 6. USB-C monitor / external display no-signal troubleshooter (Week 2)
# ---------------------------------------------------------------------------
_RES_RANK = {"FHD": 1, "QHD": 2, "4K": 3, "8K": 4}


def resolution_class(width: int, height: int) -> str:
    px = int(width) * int(height)
    if px >= 7680 * 4320:
        return "8K"
    if px >= 3840 * 2160:
        return "4K"
    if px >= 2560 * 1440:
        return "QHD"
    return "FHD"


def video_rating_covers(video_label: Any, width: int, height: int, hz: float) -> dict[str, Any]:
    """Does a seller video rating (e.g. '4K@60Hz', '8K@60Hz') cover this monitor mode?

    Compared by video data rate (W × H × Hz × 24 bits × 1.05): an 8K@60 Hz rating (50.1 Gbps)
    covers a 4K@100 Hz mode (20.9 Gbps) even though its refresh number is lower.
    covers=True/False/None.
    """
    p = parse_video_label(video_label)
    if not p or not p.get("res"):
        return {"covers": None, "label": format_video_label(video_label), "reason": "no resolution in the seller rating"}
    dims = {"4K": (3840, 2160), "8K": (7680, 4320)}.get(p["res"])
    if dims is None:
        return {"covers": None, "label": format_video_label(video_label), "reason": "resolution of the seller rating cannot be interpreted"}
    mon_cls = resolution_class(width, height)
    mon_bw = display_bandwidth_gbps(int(width), int(height), float(hz))
    label = format_video_label(video_label)
    if p.get("hz") is None:
        return {"covers": None, "label": label,
                "reason": f"seller rating does not state the refresh rate; the monitor's {mon_cls} @ {fmt_hz(hz)} mode needs {fmt_gbps(mon_bw)}"}
    rating_bw = display_bandwidth_gbps(dims[0], dims[1], float(p["hz"]))
    if rating_bw + 0.05 >= mon_bw:
        return {"covers": True, "label": label,
                "reason": f"rating {label} carries {fmt_gbps(rating_bw)} ≥ the monitor's {mon_cls} @ {fmt_hz(hz)} mode {fmt_gbps(mon_bw)}"}
    return {"covers": False, "label": label,
            "reason": f"rating {label} carries {fmt_gbps(rating_bw)} < the monitor's {mon_cls} @ {fmt_hz(hz)} mode {fmt_gbps(mon_bw)}"}


DISPLAY_STEPS: list[dict[str, str]] = [
    {"title": "Swap the cable first — use the one that came with the monitor",
     "body": "A USB-C charging cable can be USB 2.0-class (0.48 Gbps) and cannot carry DisplayPort Alt Mode video. Use the monitor's own USB-C cable or one the seller rates for video / Thunderbolt / USB4."},
    {"title": "Pick the right input on the monitor",
     "body": "Select the USB-C / Thunderbolt input in the monitor's source menu — many monitors do not auto-switch to USB-C."},
    {"title": "Bypass the hub: laptop → monitor directly",
     "body": "A hub adds handshake points. If the direct connection works, the hub (its HDMI rating or power) is the cause."},
    {"title": "Check that the laptop's USB-C port carries video",
     "body": "Not every USB-C port supports DisplayPort Alt Mode. A port marked with a DisplayPort / Thunderbolt icon usually does; check the laptop manual."},
    {"title": "Match the resolution and refresh rate to the link",
     "body": "A hub or cable rated 4K@30 Hz will not show a 4K@60 Hz mode; a 4K@120 Hz mode exceeds a DisplayPort 1.4 HBR3 link (25.92 Gbps). Lower the refresh rate to 60 Hz or use a higher-tier link."},
    {"title": "Two displays on one USB-C link on a Mac",
     "body": "macOS does not extend two independent displays over DisplayPort MST on one USB-C DP Alt Mode link (they mirror). Use a Thunderbolt/USB4 dock (two separate DisplayPort tunnels) or a DisplayLink dock."},
    {"title": "Power the hub",
     "body": "A bus-powered hub (no power adapter) may not have enough power for HDMI output. Connect the hub's PD charger to its PD input port."},
    {"title": "Reset the handshake",
     "body": "Connect monitor power first, then the cable; unplug and replug; then use the OS display settings (Detect displays / Win+P) to force the external output."},
]


def evaluate_no_display(os_name: str, laptop: dict[str, Any] | None, monitor: dict[str, Any] | None,
                        hub: dict[str, Any] | None = None, cable: dict[str, Any] | None = None,
                        *, connection: str = "direct", two_displays: bool = False) -> dict[str, Any]:
    """USB-C monitor / external display no-signal troubleshooter (seller-printed facts only)."""
    checks: list[dict[str, Any]] = []
    link = DP_LINKS[VIDEO["assumed_link"]]
    link_cap = link["data_gbps"]
    # 1) laptop USB-C port
    if laptop is not None:
        ports = laptop.get("ports")
        ports_txt = ", ".join(ports) if ports else "not listed"
        if not ports:
            checks.append({"check": "Laptop USB-C port (seller-printed)", "status": "unknown",
                           "detail": "Seller does not list the port types for this laptop (null_reason: ports not listed) — check the laptop's own spec for a USB-C port with DisplayPort Alt Mode."})
        elif "usb_c" not in ports and "thunderbolt" not in ports:
            checks.append({"check": "Laptop USB-C port (seller-printed)", "status": "fail",
                           "detail": f"Seller-printed ports: {ports_txt} — no USB-C port, so a USB-C monitor cannot connect directly."})
        else:
            checks.append({"check": "Laptop USB-C port (seller-printed)", "status": "pass",
                           "detail": f"Seller-printed ports: {ports_txt} — USB-C present." + (" Thunderbolt listed — Thunderbolt/USB4 docks and DisplayPort Alt Mode video are supported." if "thunderbolt" in ports else " Whether this USB-C port carries DisplayPort Alt Mode is not printed by the seller (unverified) — check the laptop manual.")})
    # 2) monitor USB-C input
    if monitor is not None:
        if monitor.get("usb_c") is False:
            checks.append({"check": "Monitor USB-C input (seller-printed)", "status": "fail",
                           "detail": f"Seller lists no USB-C input for this monitor (HDMI ×{monitor.get('hdmi_ports') if monitor.get('hdmi_ports') is not None else 'not listed'} · DP ×{monitor.get('dp_ports') if monitor.get('dp_ports') is not None else 'not listed'}) — connect with those, or use a USB-C → HDMI/DP adapter."})
        elif monitor.get("usb_c") is True:
            pd_note = (f" USB-C PD output {fmt_w(monitor['usb_c_pd_w'])} listed (also charges the laptop)."
                       if monitor.get("usb_c_pd_w") is not None else
                       " Seller does not print the USB-C PD output wattage (null_reason).")
            checks.append({"check": "Monitor USB-C input (seller-printed)", "status": "pass",
                           "detail": "Monitor lists a USB-C input." + pd_note})
        else:
            checks.append({"check": "Monitor USB-C input (seller-printed)", "status": "unknown",
                           "detail": "Seller does not state whether this monitor has a USB-C input (null_reason)."})
        # 3) monitor mode bandwidth
        if monitor.get("width") and monitor.get("height") and monitor.get("hz"):
            bw = display_bandwidth_gbps(monitor["width"], monitor["height"], monitor["hz"])
            cls = resolution_class(monitor["width"], monitor["height"])
            if bw > link_cap:
                checks.append({"check": "Monitor mode bandwidth", "status": "warning",
                               "detail": f"{cls} @ {fmt_hz(monitor['hz'])} needs {fmt_gbps(bw)} > {link['label']} {fmt_gbps(link_cap)} (assumed link) — needs DSC or a lower refresh rate (e.g. 60 Hz)."})
            else:
                checks.append({"check": "Monitor mode bandwidth", "status": "pass",
                               "detail": f"{cls} @ {fmt_hz(monitor['hz'])} needs {fmt_gbps(bw)} — inside one {link['label']} {fmt_gbps(link_cap)} link (assumed)."})
    # 4) cable video capability
    if cable is not None:
        dr = cable.get("data_rate_gbps")
        vo = cable.get("video_output")
        if dr is not None and float(dr) <= 0.5:
            checks.append({"check": "Cable video capability", "status": "fail",
                           "detail": f"USB 2.0-class cable ({fmt_gbps(dr)} data rate) — cannot carry DisplayPort Alt Mode video. This is the most common cause of 'no signal'."})
        elif vo is None:
            checks.append({"check": "Cable video capability", "status": "unknown",
                           "detail": "Seller does not print a video rating for this cable (null_reason: video_output not listed) — unverified. Use the cable that came with the monitor or one rated for DisplayPort Alt Mode."})
        elif monitor is not None and monitor.get("width"):
            cov = video_rating_covers(vo, monitor["width"], monitor["height"], monitor["hz"])
            if cov["covers"] is True:
                checks.append({"check": "Cable video capability", "status": "pass", "detail": f"Cable video rating {cov['label']} — {cov['reason']}."})
            elif cov["covers"] is False:
                checks.append({"check": "Cable video capability", "status": "warning", "detail": f"Cable video rating {cov['label']} — {cov['reason']}."})
            else:
                checks.append({"check": "Cable video capability", "status": "unknown", "detail": f"Cable video rating {cov['label']} — {cov['reason']} (unverified)."})
        else:
            checks.append({"check": "Cable video capability", "status": "pass", "detail": f"Seller lists a video rating: {format_video_label(vo)}."})
    # 5) hub
    if hub is not None:
        hdmi = hub.get("hdmi_ports")
        mv = hub.get("max_video")
        hdr = hub.get("data_rate_gbps")
        if hdmi is not None and int(hdmi) == 0:
            checks.append({"check": "Hub video output (seller-printed)", "status": "warning",
                           "detail": "Hub lists no HDMI port (seller-printed) — use a hub with an HDMI/DisplayPort output."})
        elif mv is None:
            checks.append({"check": "Hub video output (seller-printed)", "status": "unknown",
                           "detail": "Seller does not print a max video rating for this hub (null_reason: max_video not listed) — unverified."})
        elif monitor is not None and monitor.get("width"):
            cov = video_rating_covers(mv, monitor["width"], monitor["height"], monitor["hz"])
            if cov["covers"] is True:
                checks.append({"check": "Hub video output (seller-printed)", "status": "pass", "detail": f"Hub lists {cov['label']} — {cov['reason']}."})
            elif cov["covers"] is False:
                checks.append({"check": "Hub video output (seller-printed)", "status": "warning", "detail": f"Hub lists {cov['label']} — {cov['reason']}. The display may stay blank or fall back to a lower mode."})
            else:
                checks.append({"check": "Hub video output (seller-printed)", "status": "unknown", "detail": f"Hub lists {cov['label']} — {cov['reason']} (unverified)."})
        if hdr is not None and float(hdr) <= 0.5:
            checks.append({"check": "Hub data rate", "status": "warning", "detail": f"Hub data rate {fmt_gbps(hdr)} is USB 2.0-class — it cannot carry DisplayPort Alt Mode video."})
    # 6) two displays on one link
    if two_displays:
        if connection == "thunderbolt":
            checks.append({"check": "Two displays on one link", "status": "pass",
                           "detail": "Thunderbolt/USB4 carries two separate DisplayPort tunnels — two independent displays work if the laptop supports two external displays."})
        elif os_name == "macos":
            checks.append({"check": "Two displays on one link", "status": "warning",
                           "detail": "macOS does not support DisplayPort MST for two independent extended displays over one USB-C DP Alt Mode link — the two monitors mirror. Use a Thunderbolt/USB4 dock or a DisplayLink dock."})
        else:
            checks.append({"check": "Two displays on one link", "status": "info",
                           "detail": "Windows/Linux support DisplayPort MST for independent displays when the laptop GPU and port support DP 1.2+ MST — check the laptop spec."})
    if connection == "hub":
        checks.append({"check": "Connection path", "status": "info",
                       "detail": "Path: laptop USB-C → hub → HDMI/DP → monitor. Test laptop → monitor directly to isolate the hub."})
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        verdict = "fail"
    elif "warning" in statuses:
        verdict = "warning"
    elif "unknown" in statuses:
        verdict = "unverified"
    else:
        verdict = "pass"
    return {"checks": checks, "verdict": verdict, "steps": DISPLAY_STEPS, "assumed_link": {"key": VIDEO["assumed_link"], **link}}


# ---------------------------------------------------------------------------
# 7. Power bank CCC (3C) mark & China / international flight checker (Week 2)
# ---------------------------------------------------------------------------
# Rule sources (public, observed 2026-12-27 KST):
#  * SAMR Announcement No. 10 of 2023 (14 Mar 2023): CCC management for lithium-ion
#    batteries/battery packs and power banks (移动电源); from 1 Aug 2023 applications
#    accepted; from 1 Aug 2024 products without a CCC certificate and mark may not be
#    manufactured, sold, imported or used in business activities. Standards
#    GB 4943.1-2022 and GB 31241-2022.
#  * CAAC emergency notice (26-27 Jun 2025, effective 28 Jun 2025): passengers may not
#    carry power banks without a 3C (CCC) mark, with an unclear mark, or of a recalled
#    model/batch on domestic flights (境内航班).
#  * CAAC long-standing power bank rule: carry-on only; ≤ 100 Wh no approval;
#    100–160 Wh airline approval (max 2); > 160 Wh forbidden; no use in flight.
CCC_RULES = {
    "samr_announcement": "SAMR Announcement No. 10 of 2023 (14 Mar 2023)",
    "ccc_application_from": "2023-08-01",
    "ccc_enforced_from": "2024-08-01",
    "caac_domestic_rule_from": "2025-06-28",
    "standards": "GB 4943.1-2022 · GB 31241-2022",
    "observed_at": "2026-12-27",
    "verify_platform": "全国认证认可信息公共服务平台 (CNCA public query platform)",
}
CCC_ROUTES: dict[str, str] = {
    "china_domestic": "Domestic flight within China (境内航班)",
    "china_international": "International flight departing China",
    "other_international": "International flight not departing China",
}


def evaluate_powerbank_ccc(wh: float, ccc_status: str, route: str, *, count: int = 1, recalled: str = "no") -> dict[str, Any]:
    """Power bank CCC (3C) mark + Wh carry-on check for China / international routes.

    ccc_status: 'yes' | 'no' | 'unknown' (what is printed on the power bank body).
    recalled: 'yes' | 'no' | 'unknown'.
    """
    w = float(wh)
    checks: list[dict[str, Any]] = []
    v2026 = airline_verdict(w)
    v2027 = airline_verdict(w, post_2027=True)
    # 1) Wh (airline rule, shared with the airline calculator SSOT)
    if v2026 == "allowed":
        checks.append({"check": "Rated energy (Wh) — airline rule", "status": "pass",
                       "detail": f"{fmt_wh(w)} ≤ {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} — allowed in carry-on without airline approval."})
    elif v2026 == "airline_approval_required":
        checks.append({"check": "Rated energy (Wh) — airline rule", "status": "warning",
                       "detail": f"{fmt_wh(w)} is in the {fmt_wh_limit(AIRLINE['no_approval_max_wh'])}–{fmt_wh_limit(AIRLINE['approval_max_wh'])} band — airline approval required (until 31 Dec 2026); from 1 Jan 2027 (IATA DGR 68) power banks over {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} are forbidden."})
    else:
        checks.append({"check": "Rated energy (Wh) — airline rule", "status": "fail",
                       "detail": f"{fmt_wh(w)} is above {fmt_wh_limit(AIRLINE['approval_max_wh'])} — forbidden on passenger flights."})
    # 2) CCC mark itself
    if ccc_status == "yes":
        checks.append({"check": "CCC (3C) mark on the body", "status": "pass",
                       "detail": "A valid CCC (3C) mark is confirmed on the power bank body."})
    elif ccc_status == "no":
        checks.append({"check": "CCC (3C) mark on the body", "status": "fail" if route == "china_domestic" else "info",
                       "detail": "No CCC (3C) mark on the body." + (" Since 28 Jun 2025 CAAC prohibits power banks without a clear 3C/CCC mark on domestic flights in China (境内航班)." if route == "china_domestic" else " Since 1 Aug 2024 a power bank without a CCC certificate and mark may not be manufactured, sold, imported or used in business activities in China (SAMR) — relevant if you buy it in China.")})
    else:
        checks.append({"check": "CCC (3C) mark on the body", "status": "unknown",
                       "detail": "CCC (3C) mark not confirmed. Check the mark printed on the body (and verify the certificate on the official CNCA public query platform) — this site cannot query the certificate for you, so it stays unknown."})
    # 3) recalled model/batch
    if recalled == "yes":
        checks.append({"check": "Recalled model / batch", "status": "fail",
                       "detail": "A recalled model or batch — prohibited on China domestic flights (CAAC 28 Jun 2025) and subject to the manufacturer's recall."})
    elif recalled == "unknown":
        checks.append({"check": "Recalled model / batch", "status": "unknown",
                       "detail": "Recall status not confirmed — check the SAMR defect recall notices before flying."})
    # 4) route-specific rule
    if route == "china_domestic":
        if ccc_status == "yes" and recalled != "yes":
            checks.append({"check": "Route rule — China domestic flight", "status": "pass",
                           "detail": "CAAC (effective 28 Jun 2025): a clear 3C/CCC mark is required on domestic flights; marked and not recalled."})
        elif ccc_status == "no" or recalled == "yes":
            checks.append({"check": "Route rule — China domestic flight", "status": "fail",
                           "detail": "CAAC (effective 28 Jun 2025): power banks without a 3C/CCC mark, with an unclear mark, or of a recalled model/batch may not be carried on domestic flights in China."})
        else:
            checks.append({"check": "Route rule — China domestic flight", "status": "unknown",
                           "detail": "CAAC (effective 28 Jun 2025): power banks without a clear 3C/CCC mark are prohibited on domestic flights in China. Your CCC mark is not confirmed → unknown."})
    elif route == "china_international":
        checks.append({"check": "Route rule — international flight departing China", "status": "unknown",
                       "detail": "The 28 Jun 2025 CAAC notice covers domestic flights (境内航班). For international flights departing China the airline's and destination's rules apply; whether a CCC mark is required is not stated in that notice → unknown — confirm with your airline."})
    else:
        checks.append({"check": "Route rule — international flight outside China", "status": "info",
                       "detail": "CCC is a Chinese market-access requirement (SAMR, enforced from 1 Aug 2024) — not a flight rule outside China. The airline's 100 Wh / 160 Wh carry-on rules apply."})
    # 5) count (ICAO 2 per person since 27 Mar 2026)
    if count > AIRLINE["max_powerbanks_per_person"]:
        checks.append({"check": "Carry count", "status": "warning",
                       "detail": f"{count} power banks exceed the ICAO limit of {AIRLINE['max_powerbanks_per_person']} per person (since 27 Mar 2026)."})
    else:
        checks.append({"check": "Carry count", "status": "pass",
                       "detail": f"{count} power bank(s) — within the ICAO limit of {AIRLINE['max_powerbanks_per_person']} per person (since 27 Mar 2026)."})
    # 6) 2027 change
    if v2027 == "forbidden" and v2026 != "forbidden":
        checks.append({"check": "From 1 Jan 2027 (IATA DGR 68)", "status": "warning",
                       "detail": f"Power banks over {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} become forbidden for passengers and crew on 1 Jan 2027."})
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        verdict = "fail"
    elif "warning" in statuses:
        verdict = "warning"
    elif "unknown" in statuses:
        verdict = "unverified"
    else:
        verdict = "pass"
    return {
        "wh": round(w, 1), "wh_text": fmt_wh(w), "ccc_status": ccc_status, "route": route,
        "count": count, "recalled": recalled, "v2026": v2026, "v2027": v2027,
        "checks": checks, "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# 8. Samsung 45 W / 25 W Super Fast Charging (PPS) checker (Week 2)
# ---------------------------------------------------------------------------
# Samsung UK support page (observed 2026-12-27 KST): Super Fast Charging needs a
# USB-C PD charger that supports PPS. EP-T2510 25 W: PPS 3.3–11.0 V / 2.25 A. EP-T4511
# 45 W: PPS 5–20 V / 2.25 A, Super Fast Charging 2.0 "based on use with a 45 W, 5 A
# cable. For Galaxy S25 and later models, SFC 2.0 is supported when using the 3 A USB
# cable included with the device." EP-T5020 / EP-T6530: SFC 2.0 only on USB-C port 1
# and not when two or more ports are connected.
SAMSUNG_PPS = {
    "source_note": (
        "Samsung UK support — official wired charger table (observed 2026-12-27 KST): Super Fast Charging needs USB PD PPS; "
        "EP-T2510 25 W PPS 3.3–5.9 V / 3 A, 3.3–11.0 V / 2.25 A; EP-T4511 45 W PPS 5–20 V / 2.25 A; SFC 2.0 with a 45 W, 5 A cable, "
        "and on Galaxy S25 and later with the 3 A in-box cable; multi-port models deliver SFC 2.0 only on USB-C port 1 while a single port is used."
    ),
    "observed_at": "2026-12-27",
}

SFC_DEVICES: list[dict[str, Any]] = [
    {"id": "galaxy-25w", "name": "Galaxy S25 / S25 Edge · S24 base (25 W Super Fast Charging)",
     "max_w": 25, "cable_rule": "3a_ok",
     "note": "25 W Super Fast Charging — a USB PD PPS charger and a 3 A USB-C cable suffice."},
    {"id": "galaxy-45w-s25", "name": "Galaxy S25+ / S25 Ultra / S25 FE (45 W Super Fast Charging 2.0)",
     "max_w": 45, "cable_rule": "3a_ok_s25",
     "note": "Samsung: 45 W SFC 2.0 is based on a 45 W, 5 A cable; for Galaxy S25 and later the 3 A in-box cable also enables it."},
    {"id": "galaxy-45w-prev", "name": "Galaxy S24+ / S24 Ultra · Note 10+ · Tab S7+ (45 W SFC 2.0)",
     "max_w": 45, "cable_rule": "5a_required",
     "note": "Before Galaxy S25, 45 W Super Fast Charging 2.0 needed a 5 A (E-Marker) cable — the in-box 3 A cable was limited to 25 W."},
    {"id": "galaxy-tab-45w", "name": "Galaxy Tab S10 / S11 (45 W charging)",
     "max_w": 45, "cable_rule": "5a_recommended",
     "note": "Samsung's 45 W guidance names a 5 A cable; the 3 A in-box cable exception is stated for Galaxy S25 and later phones only."},
]
SFC_DEVICE_BY_ID = {d["id"]: d for d in SFC_DEVICES}


def evaluate_samsung_pps(device_id: str, charger_specs: dict[str, Any] | None, cable_specs: dict[str, Any] | None,
                         ports_in_use: int = 1) -> dict[str, Any]:
    """Samsung 45 W / 25 W Super Fast Charging (PPS) compatibility from seller-printed specs."""
    dev = SFC_DEVICE_BY_ID.get(device_id) or SFC_DEVICES[0]
    mx = float(dev["max_w"])
    checks: list[dict[str, Any]] = []
    sp = charger_specs or {}
    eff = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
    # 1) PPS flag (seller-printed)
    pps = sp.get("pps")
    if pps is True:
        checks.append({"check": "Charger PPS (seller-printed)", "status": "pass",
                       "detail": "Seller lists PPS (Programmable Power Supply) — the Samsung Super Fast Charging path."})
    elif pps is False:
        checks.append({"check": "Charger PPS (seller-printed)", "status": "fail",
                       "detail": "Seller lists no PPS — Samsung Super Fast Charging needs USB PD PPS; even a high-wattage charger without PPS falls back to standard charging."})
    else:
        checks.append({"check": "Charger PPS (seller-printed)", "status": "unknown",
                       "detail": "Seller does not list PPS support (null_reason: pps not printed) — unverified."})
    # 2) output vs device tier
    if eff is None:
        checks.append({"check": "Charger output vs device tier", "status": "unknown",
                       "detail": "Seller does not print the charger output (null_reason) — cannot compare with the device tier."})
    elif float(eff) >= mx:
        checks.append({"check": "Charger output vs device tier", "status": "pass",
                       "detail": f"PD output {fmt_w(eff)} ≥ {dev['name']} tier {fmt_w(mx)} — enough output on paper."})
    elif float(eff) >= 25:
        checks.append({"check": "Charger output vs device tier", "status": "info",
                       "detail": f"PD output {fmt_w(eff)} ≥ 25 W but below the {fmt_w(mx)} tier — at most 25 W Super Fast Charging."})
    else:
        checks.append({"check": "Charger output vs device tier", "status": "fail",
                       "detail": f"PD output {fmt_w(eff)} < 25 W — cannot reach Super Fast Charging."})
    # 3) PPS voltage/current profile — not printed in the catalog
    checks.append({"check": "PPS voltage/current profile (seller-printed)", "status": "info",
                   "detail": "Seller lists only a PPS flag, not the PPS voltage/current range (Samsung's 45 W EP-T4511 prints PPS 5–20 V / 2.25 A; the 25 W EP-T2510 prints 3.3–11.0 V / 2.25 A). Whether this charger's PPS profile reaches the device's top point is unverified — never estimated."})
    # 4) cable
    if cable_specs is None:
        checks.append({"check": "Cable current rating", "status": "unknown",
                       "detail": "No cable selected — pick a measured cable to check its seller-printed current rating."})
    else:
        ca = cable_specs.get("max_current_a")
        cw = cable_specs.get("max_power_w")
        rule = dev["cable_rule"]
        if ca is None:
            checks.append({"check": "Cable current rating", "status": "unknown",
                           "detail": "Seller does not print the cable current rating (null_reason: max_current_a not printed) — unverified."})
        elif rule == "3a_ok":
            if float(ca) >= 3:
                checks.append({"check": "Cable current rating", "status": "pass",
                               "detail": f"Cable {fmt_a(ca)} ≥ 3 A — enough for 25 W Super Fast Charging."})
            else:
                checks.append({"check": "Cable current rating", "status": "fail",
                               "detail": f"Cable {fmt_a(ca)} < 3 A — below the 25 W requirement."})
        elif rule == "3a_ok_s25":
            if float(ca) >= 5:
                checks.append({"check": "Cable current rating", "status": "pass",
                               "detail": f"Cable {fmt_a(ca)} (5 A class) — matches Samsung's 45 W, 5 A cable guidance."})
            elif float(ca) >= 3:
                checks.append({"check": "Cable current rating", "status": "info",
                               "detail": f"Cable {fmt_a(ca)} — for Galaxy S25 and later Samsung says Super Fast Charging 2.0 works with the 3 A in-box cable; 5 A is the general 45 W guidance."})
            else:
                checks.append({"check": "Cable current rating", "status": "fail",
                               "detail": f"Cable {fmt_a(ca)} < 3 A — below the 45 W requirement."})
        elif rule == "5a_required":
            if float(ca) >= 5:
                checks.append({"check": "Cable current rating", "status": "pass",
                               "detail": f"Cable {fmt_a(ca)} (5 A) — required for 45 W Super Fast Charging 2.0 on this generation."})
            else:
                checks.append({"check": "Cable current rating", "status": "fail",
                               "detail": f"Cable {fmt_a(ca)} < 5 A — this generation needs a 5 A (E-Marker) cable for 45 W; a 3 A cable tops out at 25 W."})
        else:  # 5a_recommended
            if float(ca) >= 5:
                checks.append({"check": "Cable current rating", "status": "pass",
                               "detail": f"Cable {fmt_a(ca)} (5 A) — matches Samsung's 45 W guidance for this device class."})
            elif float(ca) >= 3:
                checks.append({"check": "Cable current rating", "status": "warning",
                               "detail": f"Cable {fmt_a(ca)} — Samsung's 45 W guidance names a 5 A cable for this device class; 3 A may top out at 25 W (unverified)."})
            else:
                checks.append({"check": "Cable current rating", "status": "fail",
                               "detail": f"Cable {fmt_a(ca)} < 3 A — below the 45 W requirement."})
        if cw is not None:
            if float(cw) >= mx:
                checks.append({"check": "Cable rated power", "status": "pass", "detail": f"Cable rating {fmt_w(cw)} ≥ device tier {fmt_w(mx)}."})
            else:
                checks.append({"check": "Cable rated power", "status": "fail", "detail": f"Cable rating {fmt_w(cw)} < device tier {fmt_w(mx)}."})
        else:
            checks.append({"check": "Cable rated power", "status": "unknown",
                           "detail": "Seller does not print the cable wattage rating (null_reason: max_power_w not printed) — unverified."})
    # 5) ports / multi-port PPS allocation
    ports_total = sp.get("ports_total")
    if ports_total is None:
        checks.append({"check": "Port usage & PPS allocation", "status": "unknown",
                       "detail": "Seller does not print the port count (null_reason)."})
    elif int(ports_total) > 1:
        if ports_in_use >= 2:
            checks.append({"check": "Port usage & PPS allocation", "status": "warning",
                           "detail": f"Charger has {ports_total} ports and {ports_in_use} are in use — Samsung's multi-port models deliver Super Fast Charging 2.0 only on USB-C port 1 and not when two or more ports are connected; the per-port PPS split of this charger is not printed (unverified)."})
        else:
            checks.append({"check": "Port usage & PPS allocation", "status": "info",
                           "detail": f"Charger has {ports_total} ports with one in use — Samsung's multi-port models deliver SFC 2.0 only on USB-C port 1 and only while a single port is used; the per-port PPS allocation of this charger is not printed (unverified)."})
    else:
        checks.append({"check": "Port usage & PPS allocation", "status": "pass",
                       "detail": "Single-port charger — no port-sharing allocation to consider."})
    statuses = {c["status"] for c in checks}
    if "fail" in statuses:
        verdict = "fail"
    elif "warning" in statuses:
        verdict = "warning"
    elif "unknown" in statuses:
        verdict = "unverified"
    else:
        verdict = "pass"
    return {"device": dev, "checks": checks, "verdict": verdict,
            "charger_w": eff, "source_note": SAMSUNG_PPS["source_note"]}
