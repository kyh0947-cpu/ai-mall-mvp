"""v0.12.0 — English long-tail guide (scenario) pages built from the measured catalog.

3 pages under /en/guides/{slug} (+ .md mirrors) and one index (/en/guides, /en/guides.md):

  1. best-240w-usb-c-cable-epr-vs-100w      — USB-C PD 3.1 EPR 240 W vs 100 W, E-Marker, USB4 / Thunderbolt 5 data classes
  2. dual-4k-60hz-usb-c-dock-for-laptop     — dual 4K@60 Hz USB-C dock for a laptop (MST, bandwidth, 100 W PD input)
  3. multi-port-gan-charger-140w-300w-guide — multi-port GaN charger 140 W / 200 W / 300 W / 500 W: PD output vs box output

Every count, price and pick is computed from the catalog / ssot.py at render time so the pages stay
in sync with the data; seller-unlisted values stay "not listed" (null) and are never estimated.
"""

from __future__ import annotations

import html
import re
from typing import Any

from engine import aliexpress_keyword_for_product, aliexpress_links_for_keys
from i18n_en import PROFILE_EN, en_product_label
from schema import Catalog, url_id
from ssot import (AIRLINE, CCC_RULES, DISPLAY_BY_ID, DP_LINKS, SAMSUNG_PPS, USB_PD, VIDEO, display_bandwidth_gbps,
                  fmt_a, fmt_gbps, fmt_hz, fmt_mah, fmt_unit, fmt_v, fmt_w, fmt_wh, fmt_wh_limit, format_video_label,
                  pd_tier_table, today_kst)

# ---------------------------------------------------------------------------
# Page metadata (single source for routes, sitemap, llms.txt, index.md, health, tests)
# ---------------------------------------------------------------------------

GUIDE_EN_PAGES: list[dict[str, str]] = [
    {
        "slug": "best-240w-usb-c-cable-epr-vs-100w",
        "path": "/en/guides/best-240w-usb-c-cable-epr-vs-100w",
        "emoji": "🔌",
        "card_title": "240 W vs 100 W USB-C cable guide",
        "card_desc": "PD 3.1 EPR tiers (140 W / 180 W / 240 W), the E-Marker rule, and which of the 19 measured 240 W cables actually carry 40 Gbps or 120 Gbps data.",
        "crumb": "240 W vs 100 W USB-C cable guide",
        "h1": "240 W USB-C cable vs 100 W: PD 3.1 EPR, E-Marker and data-rate buying guide",
        "title": "240 W USB-C cable vs 100 W — PD 3.1 EPR, E-Marker & data rate (40/80/120 Gbps) | AI Mall",
        "description": ("240 W USB-C cable or 100 W? A 240 W cable only matters with USB PD 3.1 EPR (48 V × 5 A); 100 W stops at 20 V × 5 A. "
                        "Compare EPR tiers, the E-Marker rule, and the measured 240 W cables by data rate (40 Gbps USB4/TB4, 80 Gbps, 120 Gbps Thunderbolt 5) and price."),
        "src": "en_guide_cable",
        "ali_title": "Shop 240 W EPR and 100 W USB-C cables on AliExpress (global)",
        "ali_keys": ["usb-c-240w-cable", "usb-c-100w-cable"],
    },
    {
        "slug": "dual-4k-60hz-usb-c-dock-for-laptop",
        "path": "/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
        "emoji": "🖥️",
        "card_title": "Dual 4K@60 Hz USB-C dock guide",
        "card_desc": "Two 4K@60 Hz screens need about 25.1 Gbps — and macOS does not extend them over DisplayPort MST. Which measured docks list Dual 4K@60 Hz and 100 W PD input.",
        "crumb": "Dual 4K@60 Hz USB-C dock guide",
        "h1": "Dual 4K@60 Hz USB-C dock for a laptop: what to check before you buy",
        "title": "Dual 4K@60 Hz USB-C dock for laptop — MST, 25.1 Gbps bandwidth & 100 W PD input | AI Mall",
        "description": ("Dual 4K@60 Hz through one USB-C dock: two 4K@60 Hz screens need about 25.1 Gbps (DP 1.4 HBR3 = 25.92 Gbps), macOS does not extend two "
                        "displays over DisplayPort MST, and a dock that lists only 4K@60 Hz is a single-display rating. Measured docks with Dual 4K@60 Hz and 100 W PD input."),
        "src": "en_guide_dock",
        "ali_title": "Shop dual-display USB-C docks and 4K60 hubs on AliExpress (global)",
        "ali_keys": ["usb-c-4k60-hub", "usb-c-hdmi-4k60", "usb-c-4k60-cable"],
    },
    {
        "slug": "multi-port-gan-charger-140w-300w-guide",
        "path": "/en/guides/multi-port-gan-charger-140w-300w-guide",
        "emoji": "⚡",
        "card_title": "Multi-port GaN charger 140–300 W guide",
        "card_desc": "The box says 140 W, 200 W, 300 W or 500 W — the USB-C PD output is often lower. Compare the measured chargers by printed PD output, ports and price per PD watt.",
        "crumb": "Multi-port GaN charger 140–300 W guide",
        "h1": "Multi-port GaN charger 140 W / 200 W / 300 W / 500 W guide: read the PD output, not the box number",
        "title": "Multi-port GaN charger 140 W / 200 W / 300 W — PD 3.1 output vs total output guide | AI Mall",
        "description": ("A 140 W, 200 W or 300 W multi-port GaN charger can print a lower single-port USB-C PD output. Compare the measured chargers by printed "
                        "PD output (100 W / 140 W / 240 W), PPS, port count and price per PD watt — and how many watts a MacBook Air or Pro 14 needs."),
        "src": "en_guide_charger",
        "ali_title": "Shop 100 W – 240 W GaN chargers on AliExpress (global)",
        "ali_keys": ["gan-140w-charger", "gan-100w-charger", "gan-65w-charger"],
    },
    {
        "slug": "100wh-airline-power-bank-rules-2027",
        "path": "/en/guides/100wh-airline-power-bank-rules-2027",
        "emoji": "✈️",
        "card_title": "100 Wh airline power bank rules (2027)",
        "card_desc": "The 100 Wh / 160 Wh carry-on rule, the 1 January 2027 IATA DGR 68 change (no power bank over 100 Wh), mAh to Wh math and the measured power banks under 100 Wh.",
        "crumb": "100 Wh airline power bank rules (2027)",
        "h1": "100 Wh Airline Power Bank Rules (2027): IATA DGR 68, mAh to Wh and Carry-On Limits",
        "title": "100 Wh Airline Power Bank Rules 2027 — IATA DGR 68, mAh to Wh & Carry-On Limits | AI Mall",
        "description": ("Which power bank can you carry on a plane in 2027? Up to 100 Wh needs no approval; from 1 January 2027 (IATA DGR 68) "
                        "power banks over 100 Wh are forbidden for passengers and crew. Convert mAh to Wh (Wh = mAh ÷ 1000 × 3.7 V) and compare "
                        "the 16 measured under-100 Wh power banks."),
        "src": "en_guide_airline",
        "ali_title": "Shop under-100 Wh power banks on AliExpress (global)",
        "ali_keys": ["powerbank-100w"],
        "ali_note": ("AliExpress keyword link — a global search, not a price we observed. Check the printed Wh rating on the listing. "
                     "Prices in the tables are KR Market Spec Benchmark observations (Compuzone, KRW, VAT incl.), not AliExpress prices."),
    },
    {
        "slug": "thunderbolt-5-vs-usb4-cable-speed",
        "path": "/en/guides/thunderbolt-5-vs-usb4-cable-speed",
        "emoji": "⚡",
        "card_title": "Thunderbolt 5 vs USB4 cable speed",
        "card_desc": "40 / 80 / 120 Gbps data classes, 240 W EPR and what the measured cables actually print — Thunderbolt 5, USB4 2.0 and USB4.",
        "crumb": "Thunderbolt 5 vs USB4 cable speed",
        "h1": "Thunderbolt 5 vs USB4 vs USB4 2.0: Cable Speed (40 / 80 / 120 Gbps) and 240 W EPR",
        "title": "Thunderbolt 5 vs USB4 Cable Speed — 40 / 80 / 120 Gbps, 240 W EPR & What to Buy | AI Mall",
        "description": ("Thunderbolt 5 runs 80 Gbps bidirectional (120 Gbps Bandwidth Boost) and up to 240 W; USB4 2.0 runs 80 Gbps; USB4 and Thunderbolt 4 "
                        "run 40 Gbps. Compare the standards and the 30 measured cables by seller-printed data rate, with price and video rating."),
        "src": "en_guide_tb5",
        "ali_title": "Shop USB-C 240 W EPR cables on AliExpress (global) — this link does not filter for 80 / 120 Gbps; check the listing's data-rate rating",
        "ali_keys": ["usb-c-240w-cable"],
        "ali_note": ("No Thunderbolt 5 / 80–120 Gbps keyword link is registered on AliExpress yet, so no fallback link is substituted: cable rows link "
                     "to Coupang (KR) only. Prices are KR Market Spec Benchmark observations (Compuzone, KRW, VAT incl.)."),
    },
    {
        "slug": "barebone-mini-pc-traps",
        "path": "/en/guides/barebone-mini-pc-traps",
        "emoji": "🖥️",
        "card_title": "Barebone mini PC traps",
        "card_desc": "Barebone means no RAM, no SSD and no OS. Which of the 23 measured mini PCs are barebone, FreeDOS or complete — and what the low price leaves out.",
        "crumb": "Barebone mini PC traps",
        "h1": "Barebone Mini PC Traps: RAM, SSD and Windows Are Not in the Price",
        "title": "Barebone Mini PC Traps — No RAM / SSD / Windows, FreeDOS & What the Price Leaves Out | AI Mall",
        "description": ("A barebone mini PC ships without RAM, SSD and OS, and a FreeDOS prebuilt has no Windows licence. Of the 23 measured mini PCs, "
                        "18 are barebone and 19 ship without an OS. See which are complete, which need parts added and the flags to check before buying."),
        "src": "en_guide_minipc",
        "ali_title": "Companion accessories for a mini PC — USB-C dock, 4K60 cable or HDMI adapter on AliExpress (global)",
        "ali_keys": ["usb-c-4k60-hub", "usb-c-hdmi-4k60", "usb-c-4k60-cable"],
        "ali_note": ("Companion accessories only — the mini PC itself (and its RAM / SSD / Windows licence) is not linked on AliExpress because no "
                     "measured keyword match exists. PC prices are KR Market Spec Benchmark observations (Compuzone, KRW, VAT incl.)."),
    },
    {
        "slug": "4k-usb-c-pd-monitor-for-laptop",
        "path": "/en/guides/4k-usb-c-pd-monitor-for-laptop",
        "emoji": "🖥️",
        "card_title": "4K USB-C PD monitor for a laptop",
        "card_desc": "Which measured 4K monitors list USB-C with PD output (90 W, 65 W, 15 W), the 4K@60 Hz bandwidth and the laptop power budget.",
        "crumb": "4K USB-C PD monitor for a laptop",
        "h1": "4K USB-C PD Monitor for a Laptop: 15 W vs 65 W vs 90 W — Does the Monitor Charge the Laptop?",
        "title": "4K USB-C PD Monitor for Laptop — 15 W vs 65 W vs 90 W PD, 4K@60 Hz Bandwidth | AI Mall",
        "description": ("A 4K@60 Hz USB-C monitor can also charge a laptop over the same cable — but only if it prints enough USB-C PD wattage. "
                        "Of the 12 measured 4K monitors, 6 list USB-C and 4 print a PD output (15 W, 65 W, 65 W, 90 W). Compare against MacBook Air and Pro 14 needs."),
        "src": "en_guide_monitor",
        "ali_title": "Companion accessories — USB-C 4K60 cables and hubs for a 4K USB-C monitor on AliExpress (global)",
        "ali_keys": ["usb-c-4k60-cable", "usb-c-4k60-hub"],
        "ali_note": ("Companion accessories only — the monitor itself is not linked on AliExpress because no measured keyword match exists; monitor "
                     "rows link to Coupang (KR). Monitor prices are KR Market Spec Benchmark observations (Compuzone, KRW, VAT incl.)."),
    },
    {
        "slug": "samsung-45w-pps-charger-guide",
        "path": "/en/guides/samsung-45w-pps-charger-guide",
        "emoji": "📱",
        "card_title": "Samsung 45 W PPS charger guide",
        "card_desc": "Super Fast Charging 2.0 needs PPS. Which measured chargers list PPS and 45 W+, the 5 A vs 3 A cable rule, and multi-port caveats.",
        "crumb": "Samsung 45 W PPS charger guide",
        "h1": "Samsung 45 W Super Fast Charging (PPS) Charger Guide: Wattage, Cable and Port Rules",
        "title": "Samsung 45 W PPS Charger Guide — SFC 2.0, 5 A vs 3 A Cable, Multi-Port Rules | AI Mall",
        "description": ("Samsung Super Fast Charging 2.0 (45 W) and Super Fast Charging (25 W) need a USB-C PD charger with PPS. Of the 28 measured wall "
                        "chargers, 26 list PPS and 23 list PPS with 45 W or more. Check the cable rule (5 A vs the 3 A in-box cable on Galaxy S25 and later) "
                        "and the multi-port caveat."),
        "src": "en_guide_samsung",
        "ali_title": "Shop Samsung 45 W PPS chargers and 100 W cables on AliExpress (global)",
        "ali_keys": ["samsung-45w-pps-charger", "usb-c-100w-cable"],
        "ali_note": ("AliExpress keyword links — global searches, not prices we observed. Prices in the tables are KR Market Spec Benchmark observations "
                     "(Compuzone, KRW, VAT incl.), not AliExpress prices."),
    },
]

GUIDE_EN_BY_SLUG: dict[str, dict[str, str]] = {g["slug"]: g for g in GUIDE_EN_PAGES}
GUIDE_EN_PATHS: list[str] = [g["path"] for g in GUIDE_EN_PAGES]
GUIDE_INDEX_PATH = "/en/guides"


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _price(krw: int | None) -> str:
    return f"₩{krw:,}" if krw is not None else "not listed"


def _buy_html(base: str, uid: str, src: str, has_ali: bool) -> str:
    parts = []
    if has_ali:
        parts.append(f'<a class="btn btn-sm btn-accent" href="{base}/go/p/{uid}?region=global&amp;src={src}" '
                     f'rel="nofollow sponsored noopener" target="_blank">AliExpress</a>')
    parts.append(f'<a class="btn btn-sm btn-outline" href="{base}/go/p/{uid}?src={src}" '
                 f'rel="nofollow sponsored noopener" target="_blank">Coupang (KR)</a>')
    return '<div class="btn-row">' + "".join(parts) + "</div>"


def _buy_md(base: str, uid: str, src: str, has_ali: bool) -> str:
    out = []
    if has_ali:
        out.append(f"[AliExpress]({base}/go/p/{uid}?region=global&src={src})")
    out.append(f"[Coupang KR]({base}/go/p/{uid}?src={src})")
    return " · ".join(out)


def _product_link(base: str, uid: str, label: str) -> str:
    return f'<a href="{base}/p/{uid}">{_e(label)}</a>'


def _md_link(base: str, uid: str, label: str) -> str:
    return f"[{label}]({base}/p/{uid})"


def _md_esc(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _ali_key(p: dict[str, Any]) -> str | None:
    return aliexpress_keyword_for_product(p)


def _profiles() -> dict[str, dict[str, Any]]:
    from charging import PROFILE_BY_ID
    out: dict[str, dict[str, Any]] = {}
    for pid, d in PROFILE_BY_ID.items():
        en = PROFILE_EN.get(pid, {})
        out[pid] = {"id": pid, "name": en.get("name") or d["name_ko"], "note": en.get("note", ""),
                    "required_w": d["required_w"], "max_w": d["max_w"]}
    return out


# ===========================================================================
# 1) 240 W USB-C cable vs 100 W — PD 3.1 EPR, E-Marker, data rate
# ===========================================================================

def _cable_rows(catalog: Catalog) -> list[dict[str, Any]]:
    from render import _cables_en
    rows = _cables_en(catalog)
    by_id = {url_id(p): p for p in catalog.by_category.get("cable", [])}
    for r in rows:
        p = by_id.get(r["url_id"])
        sp = p["specs"] if p else {}
        r["length_m"] = sp.get("length_m")
        r["ali_key"] = _ali_key(p) if p else None
        d = r.get("data_rate_gbps")
        if d is None:
            r["band"] = "none"
            r["carries"] = "Data rate not listed"
        elif d >= 120:
            r["band"] = "120"
            r["carries"] = "120 Gbps class (Thunderbolt 5 / USB4 2.0)"
        elif d >= 80:
            r["band"] = "80"
            r["carries"] = "80 Gbps class (USB4 2.0)"
        elif d >= 40:
            r["band"] = "40"
            r["carries"] = "40 Gbps class (USB4 / Thunderbolt 4)"
        elif d < 1:
            r["band"] = "048"
            r["carries"] = "USB 2.0-class charge cable (0.48 Gbps)"
        else:
            r["band"] = "other"
            r["carries"] = f"{fmt_gbps(d)} data"
    return rows


def _cable_facts(catalog: Catalog) -> dict[str, Any]:
    cables = _cable_rows(catalog)
    w240 = [c for c in cables if (c["max_power_w"] or 0) >= 240]
    w100 = [c for c in cables if 100 <= (c["max_power_w"] or 0) < 240]
    below = [c for c in cables if (c["max_power_w"] or 0) < 100]

    def cheap(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rows, key=lambda c: (c["sale_price_krw"], c["url_id"]))[0] if rows else None

    picks = {
        "240_40_em": cheap([c for c in w240 if c["band"] == "40" and c["e_marker"] is True]),
        "240_120": cheap([c for c in w240 if c["band"] == "120"]),
        "240_80": cheap([c for c in w240 if c["band"] == "80"]),
        "240_long": cheap([c for c in w240 if c["band"] in ("40", "80", "120") and (c["length_m"] or 0) >= 1]),
        "100_charge_em": cheap([c for c in w100 if c["e_marker"] is True and c["max_current_a"] == 5.0]),
        "100_data_em": cheap([c for c in w100 if c["e_marker"] is True and c["max_current_a"] == 5.0 and (c["data_rate_gbps"] or 0) >= 10]),
    }
    return {
        "total": len(cables), "w240": w240, "w100": w100, "below": below, "picks": picks,
        "n240": len(w240), "n100": len(w100), "nbelow": len(below),
        "band": {b: sum(1 for c in w240 if c["band"] == b) for b in ("120", "80", "40", "048", "none", "other")},
        "em_yes_240": sum(1 for c in w240 if c["e_marker"] is True),
        "em_none_240": sum(1 for c in w240 if c["e_marker"] is None),
        "em_yes_100": sum(1 for c in w100 if c["e_marker"] is True),
        "em_none_100": sum(1 for c in w100 if c["e_marker"] is None),
        "five_a_240": sum(1 for c in w240 if c["max_current_a"] == 5.0),
        "video_240": sum(1 for c in w240 if c["video_text"] != "not listed"),
    }


def _cable_blocks(catalog: Catalog, base: str, page: dict[str, str]) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    f = _cable_facts(catalog)
    src = page["src"]
    w240, w100, picks = f["w240"], f["w100"], f["picks"]
    tiers = pd_tier_table()

    key_points = [
        f"<b>100 W</b> is the top of USB PD Standard Power Range: {fmt_v(USB_PD['spr_voltage_v'])} × {fmt_a(USB_PD['spr_max_a'])}. "
        f"<b>140 W</b> ({fmt_v(28)} × {fmt_a(5)}), <b>180 W</b> ({fmt_v(36)} × {fmt_a(5)}) and <b>240 W</b> ({fmt_v(48)} × {fmt_a(5)}) "
        f"need USB PD 3.1 Extended Power Range (EPR).",
        f"A USB-C cable above {fmt_a(USB_PD['e_marker_required_above_a'])} (above {fmt_w(USB_PD['e_marker_required_above_w'])}) must carry an "
        f"<b>E-Marker</b> chip — every 100 W (5 A) and every EPR (140 W+) cable needs one.",
        f"A 240 W cable is backward compatible (it still works at 100 W or 65 W), but <b>wattage says nothing about data speed</b>: "
        f"{f['band']['048']} of the {f['n240']} measured 240 W cables is a USB 2.0-class {fmt_gbps(0.48)} charge cable.",
        f"Buy a <b>240 W</b> cable when a charger or laptop uses EPR (140 W / 240 W) or you want 40 Gbps+ data in the same cable; "
        f"a <b>100 W 5 A E-Marker</b> cable is enough for a 100 W laptop (MacBook Air {fmt_w(70)}, MacBook Pro 14 {fmt_w(96)}).",
        f"Seller-printed specs only: of {f['n240']} 240 W cables, {f['em_yes_240']} list an E-Marker and {f['em_none_240']} do not "
        f"({f['five_a_240']} list a 5 A current rating). “Not listed” is unknown — never assumed.",
    ]

    blocks: list[dict[str, Any]] = []
    # v0.13.0 (G-35) — 30-second verdict matrix at the top
    p240 = picks.get("240_40_em")
    p120 = picks.get("240_120")
    matrix_rows = [
        ["<b>Charger or laptop uses 140 W / 180 W / 240 W (USB PD 3.1 EPR)</b>",
         "240 W EPR cable — 5 A, E-Marker",
         f"EPR goes to {fmt_v(48)} × {fmt_a(5)}; a {fmt_w(100)} cable caps the charge at {fmt_w(100)}.",
         f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=240">Check 240 W →</a>'],
        ["<b>Charger tops out at 100 W (20 V × 5 A)</b> — MacBook Air " + fmt_w(_profiles()["macbook-air"]["max_w"]) +
         " / MacBook Pro 14 " + fmt_w(_profiles()["macbook-pro-14"]["max_w"]),
         "100 W 5 A E-Marker cable",
         "Same charge as a 240 W cable at this wattage; usually cheaper.",
         f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=100&amp;device=macbook-pro-14">Check 100 W →</a>'],
        ["<b>Phone, earbuds or a small device (≤ 60 W)</b>",
         "3 A cable is enough (20 V × 3 A = 60 W)",
         f"An E-Marker is required only above {fmt_a(USB_PD['e_marker_required_above_a'])} / {fmt_w(USB_PD['e_marker_required_above_w'])}.",
         f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=60">Check 60 W →</a>'],
        ["<b>External SSD, or 4K@60 Hz video from a laptop</b>",
         "10 Gbps+ for data; 40 Gbps USB4 / Thunderbolt 4 class with a video rating for 4K@60 Hz",
         "Wattage says nothing about data speed or video.",
         (f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=240&amp;cable_id={p240["url_id"]}">Check the 240 W 40 Gbps pick →</a>'
          if p240 else f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=240">Check 240 W →</a>')],
        ["<b>Thunderbolt 5 / USB4 2.0 display or dock (80 / 120 Gbps)</b>",
         "80 or 120 Gbps class + 240 W EPR",
         "Only the 80 / 120 Gbps cables carry the new high-speed modes.",
         (f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=240&amp;cable_id={p120["url_id"]}">Check the 120 Gbps pick →</a>'
          if p120 else f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts=240">Check 240 W →</a>')],
    ]
    blocks.append({"type": "h2", "id": "verdict-matrix", "text": "30-second verdict matrix"})
    blocks.append({"type": "table", "columns": ["If this is you", "Buy", "Why", "Run the checker"], "rows": matrix_rows,
                   "note": "Each row links to the EPR & E-Marker checker with the wattage (and the cheapest matching measured cable) prefilled."})

    blocks.append({"type": "h2", "id": "epr-tiers", "text": "PD 3.1 EPR tiers and the E-Marker rule"})
    blocks.append({"type": "p", "html": (
        f"USB Power Delivery 3.1 adds Extended Power Range: fixed voltages of {fmt_v(28)}, {fmt_v(36)} and {fmt_v(48)} at "
        f"{fmt_a(USB_PD['epr_max_a'])}, lifting the USB-C ceiling from {fmt_w(USB_PD['spr_max_w'])} (20 V × 5 A) to "
        f"{fmt_w(USB_PD['epr_max_w'])} (48 V × 5 A). A cable that carries more than {fmt_a(USB_PD['e_marker_required_above_a'])} "
        f"(more than {fmt_w(USB_PD['e_marker_required_above_w'])} at 20 V) must have an E-Marker chip that reports its rating to the charger. "
        f"A 3 A cable without one tops out at {fmt_w(USB_PD['spr_3a_max_w'])}.")})
    tier_rows = []
    for t in tiers:
        epr = "Yes" if t["epr"] == "Yes" else "No"
        tier_rows.append([f"<b>{_e(t['label'])}</b>", _e(t["voltage"]), _e(t["current"]), _e(t["max_w"]), epr,
                          _e(t["e_marker"])])
    blocks.append({"type": "table", "columns": ["Tier", "Voltage", "Current", "Max power", "EPR", "E-Marker"],
                   "rows": tier_rows,
                   "note": "Source: ssot.py PD_TIERS — V × A = W. 100 W sits at 20 V × 5 A; EPR starts at 28 V × 5 A (140 W)."})

    blocks.append({"type": "h2", "id": "reality-check", "text": "Catalog reality check — what the measured cables actually print"})
    blocks.append({"type": "p", "html": (
        f"This catalog measures <b>{f['total']} USB-C cables</b>: <b>{f['n240']}</b> rated {fmt_w(240)}, <b>{f['n100']}</b> rated "
        f"{fmt_w(100)} and <b>{f['nbelow']}</b> below {fmt_w(100)}. The 240 W group splits by seller-printed data rate, not by price:")})
    band_rows = [
        ["120 Gbps class (Thunderbolt 5 / USB4 2.0)", str(f["band"]["120"])],
        ["80 Gbps class (USB4 2.0)", str(f["band"]["80"])],
        ["40 Gbps class (USB4 / Thunderbolt 4)", str(f["band"]["40"])],
        [f"USB 2.0-class charge cable ({fmt_gbps(0.48)})", str(f["band"]["048"])],
        ["Data rate not listed (unknown)", str(f["band"]["none"])],
        ["E-Marker listed among the 240 W cables", f"{f['em_yes_240']} of {f['n240']}"],
        ["Video output rating listed among the 240 W cables", f"{f['video_240']} of {f['n240']}"],
    ]
    blocks.append({"type": "table", "columns": ["240 W cables — seller-printed classification", "Cables"], "rows": band_rows,
                   "note": "A high wattage rating is a power ceiling; data speed and video output are separate seller-printed fields. "
                           "“Not listed” stays unknown."})

    # v0.13.0 (G-35) — Negative Proof: what a 240 W label does NOT prove
    blocks.append({"type": "h2", "id": "negative-proof", "text": "Negative Proof — what a 240 W label does not prove"})
    blocks.append({"type": "p", "html": ("A seller-printed 240 W rating is one number. These checks are what it <b>cannot</b> tell you — each one is a real trap in the measured catalog:")})
    blocks.append({"type": "ul", "items": [
        f"<b>Not data speed.</b> {f['band']['048']} of the {f['n240']} measured 240 W cables are USB 2.0-class "
        f"{fmt_gbps(0.48)} charge cables; {f['band']['40'] + f['band']['80'] + f['band']['120']} list {fmt_gbps(40)} or more.",
        f"<b>Not an E-Marker.</b> {f['em_none_240']} of the {f['n240']} 240 W cables do not print an E-Marker rating at all — "
        f"a cable above {fmt_a(5)} / {fmt_w(100)} should carry one, and “not listed” stays unknown.",
        f"<b>Not video output.</b> Only {f['video_240']} of the {f['n240']} 240 W cables print a video rating; the rest are unverified for a monitor.",
        "<b>Not speed for your phone.</b> A phone charges at the same speed on a 240 W cable as on a 3 A or 5 A cable that meets its charger’s rating; "
        "the charger and device negotiate the voltage.",
        f"<b>Not the right cable for a {fmt_w(100)} laptop.</b> A {fmt_w(100)} (20 V × 5 A) laptop gets the same charge from a {fmt_w(100)} 5 A "
        "E-Marker cable, which usually costs less.",
        f"<b>Not a guarantee over long runs.</b> {fmt_gbps(40)} / {fmt_gbps(120)} links are sold in specific lengths — check the printed length before a desk run.",
    ]})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks by seller-printed spec (not by brand)"})
    blocks.append({"type": "p", "html": ("Picks are computed from the measured catalog with a stated rule: the lowest observed sale price "
                                           "among cables that print the required rating. No review scores are used.")})
    pick_defs = [
        ("Cheapest 240 W · 40 Gbps · E-Marker listed", picks["240_40_em"], f"{fmt_w(240)} · 40 Gbps class · E-Marker listed"),
        ("Cheapest 240 W · 120 Gbps (Thunderbolt 5 class)", picks["240_120"], "120 Gbps class · 240 W"),
        ("Cheapest 240 W · 80 Gbps (USB4 2.0 class)", picks["240_80"], "80 Gbps class · 240 W"),
        ("Cheapest 240 W · 40 Gbps+ · at least 1 m", picks["240_long"], "≥ 1 m length · 40 Gbps+ · 240 W"),
        ("Cheapest 100 W · 5 A · E-Marker (charging)", picks["100_charge_em"], f"{fmt_w(100)} · 5 A · E-Marker listed"),
        ("Cheapest 100 W · 5 A · E-Marker · 10 Gbps+", picks["100_data_em"], f"{fmt_w(100)} · 5 A · E-Marker · ≥ 10 Gbps data"),
    ]
    pick_rows = []
    md_picks = []
    for label, c, rule in pick_defs:
        if not c:
            continue
        pick_rows.append([
            f"<b>{_e(label)}</b>",
            _product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])} · {_e(rule)}</div>",
            _e(c["data_rate_text"]), _e(c["e_marker_text"]), _e(c["length_text"]),
            _price(c["sale_price_krw"]), _buy_html(base, c["url_id"], src, bool(c["ali_key"])),
        ])
        md_picks.append((label, c, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Cable", "Data rate", "E-Marker", "Length", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Prices are the observed unconditional sale price (VAT included) from Compuzone; they may differ at checkout."})

    # v0.13.0 (G-35) — three scenario picks
    blocks.append({"type": "h2", "id": "scenario-picks", "text": "Three scenario picks"})
    scenario_defs = [
        ("240 W EPR laptop + 40 Gbps dock", picks.get("240_40_em"), "240 W · 40 Gbps class · E-Marker listed"),
        ("Thunderbolt 5 / USB4 2.0 (120 Gbps class)", picks.get("240_120"), "120 Gbps class · 240 W"),
        ("100 W laptop or phone charging", picks.get("100_charge_em"), "100 W · 5 A · E-Marker listed"),
        ("Long desk run (1 m or more, 40 Gbps+)", picks.get("240_long"), "≥ 1 m · 40 Gbps+ · 240 W"),
    ]
    scenario_rows = []
    for label, c, rule in scenario_defs:
        if not c:
            continue
        scenario_rows.append([f"<b>{_e(label)}</b>", _product_link(base, c["url_id"], c["name_en"]) +
                              f"<div class=\"tiny muted\">{_e(c['url_id'])} · {_e(rule)}</div>",
                              _e(c["data_rate_text"]), _e(c["e_marker_text"]), _price(c["sale_price_krw"]),
                              _buy_html(base, c["url_id"], src, bool(c["ali_key"]))])
    blocks.append({"type": "table", "columns": ["Scenario", "Pick", "Data rate", "E-Marker", "Price", "Buy"],
                   "rows": scenario_rows,
                   "note": "Same stated rule as above (lowest observed price that prints the required rating); no review scores."})

    blocks.append({"type": "h2", "id": "cables-240w", "text": f"All {f['n240']} measured 240 W USB-C cables"})
    rows240 = []
    for c in sorted(w240, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        rows240.append([
            _product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])}</div>",
            _e(c["carries"]), _e(c["video_text"]), _e(c["e_marker_text"]),
            (_e(fmt_a(c["max_current_a"])) if c["max_current_a"] is not None else "not listed"),
            _e(c["length_text"]), _price(c["sale_price_krw"]),
            _buy_html(base, c["url_id"], src, bool(c["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Cable", "Data / class", "Video out", "E-Marker", "Max current", "Length", "Price", "Buy"],
                   "rows": rows240,
                   "note": "Sorted by observed price. “Not listed” is a null with a null_reason — never estimated."})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "cables-100w", "text": f"Measured 100 W USB-C cables ({f['n100']})"})
    rows100 = []
    for c in sorted(w100, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        rows100.append([
            _product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])}</div>",
            _e(c["data_rate_text"]), _e(c["e_marker_text"]),
            (_e(fmt_a(c["max_current_a"])) if c["max_current_a"] is not None else "not listed"),
            _e(c["length_text"]), _price(c["sale_price_krw"]),
            _buy_html(base, c["url_id"], src, bool(c["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Cable", "Data rate", "E-Marker", "Max current", "Length", "Price", "Buy"],
                   "rows": rows100,
                   "note": f"{fmt_w(100)} is 20 V × 5 A (Standard Power Range): the E-Marker rule still applies. "
                           f"{f['em_yes_100']} of {f['n100']} list an E-Marker, {f['em_none_100']} do not."})
    for c in f["below"]:
        blocks.append({"type": "p", "html": (
            f"Below {fmt_w(100)}: {_product_link(base, c['url_id'], c['name_en'])} ({_price(c['sale_price_krw'])}, "
            f"{_e(c['max_power_text'])}) — a 45 W Samsung cable; fine for a phone, not a laptop at 100 W.")})

    blocks.append({"type": "h2", "id": "how-to-check", "text": "How to verify a cable before buying"})
    blocks.append({"type": "ul", "items": [
        f"<b>Match the charger’s EPR tier.</b> 100 W max on the charger → a {fmt_w(100)} 5 A E-Marker cable is enough. "
        f"140 W / 240 W charger → a {fmt_w(240)} EPR cable.",
        "<b>Check the data class separately.</b> Charging only → 0.48 Gbps is fine. External SSD or 4K/8K video → 10 Gbps or 40 Gbps. "
        "Thunderbolt 5 / USB4 2.0 → 80 Gbps or 120 Gbps class.",
        "<b>Check video output.</b> A cable that prints an 8K@60 Hz or 4K@60 Hz rating can carry DisplayPort Alt Mode video; "
        "one that prints no video rating is unverified for a monitor.",
        f"Run the numbers: <a href=\"{base}/en/tools/usbc-epr-cable-checker\">USB-C PD 3.1 EPR &amp; E-Marker cable checker</a> "
        f"— prefilled: <a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=240\">240 W</a> · "
        f"<a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=100&amp;device=macbook-pro-14\">100 W + MacBook Pro 14</a> · "
        f"<a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=60\">60 W</a> (any wattage 60–240 W against these 30 measured cables).",
        "<b>Length matters for 40 Gbps+ links.</b> Long passive USB4 / Thunderbolt cables are sold in specific lengths — check the printed length "
        "before assuming it will carry 40 Gbps or 120 Gbps over a desk run.",
    ]})

    faq = [
        {"q": "Is a 240 W USB-C cable better than a 100 W cable?",
         "a": (f"Only if you need more than {fmt_w(100)}. A {fmt_w(240)} cable is rated for USB PD 3.1 EPR (48 V × 5 A) and works backwards with "
               f"100 W and 65 W devices, but it usually costs more. For a laptop that stops at {fmt_w(100)} (MacBook Air {fmt_w(70)}, "
               f"MacBook Pro 14 {fmt_w(96)}), a {fmt_w(100)} 5 A E-Marker cable delivers the same charge.")},
        {"q": "Do I need a 240 W cable for a 140 W laptop charger?",
         "a": (f"Yes. 140 W is the first EPR tier (28 V × 5 A). A {fmt_w(100)} cable is limited to {fmt_v(20)} × {fmt_a(5)} and caps the charge at "
               f"{fmt_w(100)}; a 140 W or 240 W E-Marker EPR cable is required to reach 140 W.")},
        {"q": "What is an E-Marker in a USB-C cable?",
         "a": (f"An E-Marker is a small chip inside the cable plug that reports the cable’s current and voltage rating. USB-C requires one for any cable "
               f"above {fmt_a(USB_PD['e_marker_required_above_a'])} ({fmt_w(USB_PD['e_marker_required_above_w'])} at 20 V), so every 5 A / 100 W and "
               f"every 240 W EPR cable should list one. In this catalog {f['em_yes_240']} of {f['n240']} 240 W cables print an E-Marker — "
               f"the rest stay unverified.")},
        {"q": "Will a 240 W cable charge my phone or small devices faster?",
         "a": ("No. The charger and the device negotiate the voltage and current; the cable rating is only a ceiling. A phone charges at the same speed "
               "on a 240 W cable as on a 3 A or 5 A cable that meets its charger’s rating.")},
        {"q": "Why do some 240 W cables list only 0.48 Gbps?",
         "a": (f"Those are USB 2.0-class charge cables: they carry {fmt_w(240)} of power but only {fmt_gbps(0.48)} of data and no video rating. "
               f"In the measured catalog {f['band']['048']} of the {f['n240']} 240 W cables is in this class, {f['band']['none']} print no data rate "
               f"at all, and {f['band']['40'] + f['band']['80'] + f['band']['120']} list 40 Gbps or more.")},
        {"q": "Which 240 W cable is the best value in this catalog?",
         "a": ((f"By the stated rule (lowest observed price for a printed rating), the cheapest {fmt_w(240)} cable that lists 40 Gbps and an E-Marker is "
                f"{picks['240_40_em']['name_en']} at {_price(picks['240_40_em']['sale_price_krw'])}."
                if picks.get("240_40_em") else
                f"No {fmt_w(240)} cable in the current catalog prints both 40 Gbps and an E-Marker.") +
               (f" The cheapest 120 Gbps (Thunderbolt 5 class) cable is {picks['240_120']['name_en']} at "
                f"{_price(picks['240_120']['sale_price_krw'])}." if picks.get("240_120") else ""))},
    ]

    md: list[str] = []
    md.append("## 30-second verdict matrix")
    md.append("")
    md.append("| If this is you | Buy | Why | Checker |")
    md.append("|---|---|---|---|")
    for r in matrix_rows:
        row = [re.sub(r"<[^>]+>", "", x) if isinstance(x, str) else x for x in r]
        row = [re.sub(r"\s*→\s*$", "", x).strip() for x in row]
        md.append(f"| {_md_esc(row[0])} | {_md_esc(row[1])} | {_md_esc(row[2])} | {_md_esc(row[3])} |")
    md.append("")
    md.append("## PD 3.1 EPR tiers (source: ssot.py)")
    md.append("")
    md.append("| Tier | Voltage | Current | Max power | EPR | E-Marker |")
    md.append("|---|---|---|---|---|---|")
    for t in tiers:
        md.append(f"| {_md_esc(t['label'])} | {t['voltage']} | {t['current']} | {t['max_w']} | {t['epr']} | {t['e_marker']} |")
    md.append("")
    md.append("## Catalog reality check (seller-printed specs)")
    md.append("")
    md.append(f"- {f['total']} USB-C cables measured: {f['n240']} at {fmt_w(240)}, {f['n100']} at {fmt_w(100)}, {f['nbelow']} below {fmt_w(100)}.")
    md.append(f"- 240 W by data class: 120 Gbps {f['band']['120']} · 80 Gbps {f['band']['80']} · 40 Gbps {f['band']['40']} · "
              f"{fmt_gbps(0.48)} {f['band']['048']} · not listed {f['band']['none']}.")
    md.append(f"- 240 W: E-Marker listed {f['em_yes_240']} of {f['n240']} · 5 A listed {f['five_a_240']} of {f['n240']} · video rating listed {f['video_240']} of {f['n240']}.")
    md.append("")
    md.append("## Negative Proof — what a 240 W label does not prove")
    md.append("")
    md.append(f"- Not data speed: {f['band']['048']} of {f['n240']} 240 W cables are USB 2.0-class {fmt_gbps(0.48)} charge cables.")
    md.append(f"- Not an E-Marker: {f['em_none_240']} of {f['n240']} 240 W cables do not print an E-Marker rating.")
    md.append(f"- Not video output: only {f['video_240']} of {f['n240']} print a video rating.")
    md.append("- Not faster phone charging: the charger and device negotiate the voltage.")
    md.append(f"- Not needed for a {fmt_w(100)} laptop: a {fmt_w(100)} 5 A E-Marker cable delivers the same charge.")
    md.append(f"- Not a guarantee over long runs: check the printed length for {fmt_gbps(40)} / {fmt_gbps(120)} links.")
    md.append("")
    md.append("## Three scenario picks")
    md.append("")
    md.append("| Scenario | url_id | Pick | Price |")
    md.append("|---|---|---|---:|")
    for label, c, rule in scenario_defs:
        if c:
            md.append(f"| {_md_esc(label)} | {c['url_id']} | {_md_esc(c['name_en'])} ({_md_esc(rule)}) | {_price(c['sale_price_krw'])} |")
    md.append("")
    md.append(f"- Checker prefills: {base}/en/tools/usbc-epr-cable-checker?watts=240 · ?watts=100&device=macbook-pro-14 · ?watts=60")
    md.append("")
    md.append("## Value picks by seller-printed spec (lowest observed price for the stated rating)")
    md.append("")
    md.append("| Pick | url_id | Cable | Data rate | E-Marker | Length | Price | Buy |")
    md.append("|---|---|---|---|---|---|---:|---|")
    for label, c, rule in md_picks:
        md.append(f"| {_md_esc(label)} | {c['url_id']} | {_md_esc(c['name_en'])} | {c['data_rate_text']} | {c['e_marker_text']} | "
                  f"{c['length_text']} | {_price(c['sale_price_krw'])} | {_buy_md(base, c['url_id'], src, bool(c['ali_key']))} |")
    md.append("")
    md.append(f"## All {f['n240']} measured 240 W USB-C cables (sorted by price)")
    md.append("")
    md.append("| url_id | cable | data class | video out | E-Marker | max current | length | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---|---:|---:|---|")
    for c in sorted(w240, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        md.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['carries']} | {c['video_text']} | {c['e_marker_text']} | "
                  f"{fmt_a(c['max_current_a']) if c['max_current_a'] is not None else 'not listed'} | {c['length_text']} | "
                  f"{_price(c['sale_price_krw'])} | {_buy_md(base, c['url_id'], src, bool(c['ali_key']))} |")
    md.append("")
    md.append(f"## Measured {fmt_w(100)} USB-C cables ({f['n100']})")
    md.append("")
    md.append("| url_id | cable | data rate | E-Marker | max current | length | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---:|---:|---|")
    for c in sorted(w100, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        md.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['data_rate_text']} | {c['e_marker_text']} | "
                  f"{fmt_a(c['max_current_a']) if c['max_current_a'] is not None else 'not listed'} | {c['length_text']} | "
                  f"{_price(c['sale_price_krw'])} | {_buy_md(base, c['url_id'], src, bool(c['ali_key']))} |")
    md.append("")
    md.append("## How to verify a cable before buying")
    md.append("")
    for it in (
        f"- Match the charger’s EPR tier: 100 W max → {fmt_w(100)} 5 A E-Marker cable; 140 W / 240 W charger → 240 W EPR cable.",
        "- Check the data class separately: charging only → 0.48 Gbps is fine; SSD or 4K/8K video → 10 Gbps or 40 Gbps; Thunderbolt 5 / USB4 2.0 → 80 or 120 Gbps class.",
        f"- Run the numbers: {base}/en/tools/usbc-epr-cable-checker",
        "- Length matters for 40 Gbps+ links — check the printed length.",
    ):
        md.append(it)
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [c for c in (picks.get("240_40_em"), picks.get("240_120"), picks.get("240_80")) if c]
    related = [
        {"url": f"{base}/en/tools/usbc-epr-cable-checker", "emoji": "🔌", "title": "USB-C PD 3.1 EPR & E-Marker checker",
         "desc": "Enter 60–240 W and a measured cable: tier, E-Marker check and bottleneck."},
        {"url": f"{base}/en/guides/multi-port-gan-charger-140w-300w-guide", "emoji": "⚡", "title": "Multi-port GaN charger 140–300 W guide",
         "desc": "Which chargers print a real 140 W / 240 W PD output and what they cost per PD watt."},
        {"url": f"{base}/en/guides/dual-4k-60hz-usb-c-dock-for-laptop", "emoji": "🖥️", "title": "Dual 4K@60 Hz USB-C dock guide",
         "desc": "Two 4K@60 Hz screens, DisplayPort MST on macOS and 100 W PD input docks."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 2) Dual 4K@60 Hz USB-C dock for a laptop
# ===========================================================================

def _dock_rows(catalog: Catalog) -> list[dict[str, Any]]:
    from render import _hubs_en
    rows = _hubs_en(catalog)
    by_id = {url_id(p): p for p in catalog.by_category.get("hub", [])}
    for r in rows:
        p = by_id.get(r["url_id"])
        r["ali_key"] = _ali_key(p) if p else None
        r["card_reader"] = (p["specs"].get("card_reader") if p else None)
        r["eth_text"] = ("Yes" if r.get("ethernet") is True else ("No" if r.get("ethernet") is False else "not listed"))
        r["card_text"] = ("Yes" if r["card_reader"] is True else ("No" if r["card_reader"] is False else "not listed"))
    return rows


def _dock_facts(catalog: Catalog) -> dict[str, Any]:
    from render import _hub_power_stats
    hubs = _dock_rows(catalog)
    dual = [h for h in hubs if h["dual_listed"]]
    single60 = [h for h in hubs if not h["dual_listed"] and h["max_video_text"] not in ("not listed", "4K@30 Hz")]
    hp = _hub_power_stats(catalog)
    return {
        "hubs": hubs, "dual": dual, "single60": single60, "total": len(hubs),
        "dual_n": len(dual), "pd_listed": hp["pd_listed"], "pd_values": hp["pd_values"],
        "pd_missing": hp["pd_missing"], "passthrough": hp["passthrough_listed"],
        "single60_n": len(single60),
    }


def _dock_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    d = _dock_facts(catalog)
    src = page["src"]
    bw = lambda w, h, hz: display_bandwidth_gbps(w, h, hz)
    bw4k60 = bw(3840, 2160, 60)
    bwdual = bw(3840 * 2, 2160, 60)
    bw4k120 = bw(3840, 2160, 120)
    bw8k60 = bw(7680, 4320, 60)
    d14 = DP_LINKS[VIDEO["assumed_link"]]
    d12 = DP_LINKS["dp12_hbr2"]
    dual, single60 = d["dual"], d["single60"]
    prof = _profiles()
    mbp, mba, gb, ub = prof["macbook-pro-14"], prof["macbook-air"], prof["galaxybook"], prof["ultrabook"]

    key_points = [
        f"<b>Two 4K@60 Hz screens need about {fmt_gbps(bwdual)}</b> of video data ({fmt_gbps(bw4k60)} each, 8-bit 4:4:4). "
        f"DisplayPort 1.4 HBR3 carries {fmt_gbps(d14['data_gbps'])} — enough on paper; DP 1.2 HBR2 ({fmt_gbps(d12['data_gbps'])}) needs DSC.",
        "<b>macOS does not extend two displays over DisplayPort MST.</b> A plain USB-C DP Alt Mode hub mirrors them; "
        "on a Mac, dual 4K@60 Hz needs a Thunderbolt / USB4 dock or two separate cables.",
        f"<b>Only {d['dual_n']} of {d['total']} measured hubs</b> list <b>Dual 4K@60 Hz</b> in their seller-printed rating. "
        f"A hub that lists only 4K@60 Hz is a single-display rating — the other display is unverified.",
        f"<b>PD input</b>: {d['pd_listed']} of {d['total']} hubs print a PD input rating ({d['pd_values']}); "
        f"{d['pd_missing']} do not, and <b>{d['passthrough']}</b> print how much wattage passes through to the laptop — treat pass-through as unverified.",
        f"Laptop budget: a {fmt_w(d['pd_values'].split(' ')[0]) if d['pd_values'].endswith('W') else '100 W'} PD input covers a MacBook Air "
        f"(rated max {fmt_w(mba['max_w'])}) on paper, but a MacBook Pro 14 ({fmt_w(mbp['max_w'])}) needs the full {fmt_w(mbp['max_w'])} "
        f"before any hub reserve.",
    ]

    blocks: list[dict[str, Any]] = []
    # v0.13.0 (G-35) — OS branch banner at the top
    top_hub = next((h for h in dual if h["url_id"] == "hub-1406966"), dual[0] if dual else None)
    hub_q = f"&amp;hub_id={top_hub['url_id']}" if top_hub else ""
    hub_q_md = f"&hub_id={top_hub['url_id']}" if top_hub else ""
    mac_q = f"platform=macos&amp;connection=thunderbolt&amp;d1=4k60&amp;d2=4k60{hub_q}"
    win_q = f"platform=windows&amp;connection=usb-c-dp-alt&amp;d1=4k60&amp;d2=4k60{hub_q}"
    blocks.append({"type": "notice", "html": (
        "<b>Pick your branch first — macOS and Windows need different docks.</b><br>"
        "<b>macOS</b> — a plain USB-C DisplayPort Alt Mode dock mirrors two displays (macOS does not extend them over DisplayPort MST). "
        "Use a Thunderbolt / USB4 dock (two DisplayPort tunnels) or two cables. "
        f'<a href="{base}/en/tools/macbook-dual-4k60-dock-checker?{mac_q}">Check a macOS setup →</a><br>'
        "<b>Windows / Linux</b> — a dock that lists <b>Dual 4K@60 Hz</b> on DisplayPort 1.2+ MST can drive two extended screens. "
        f'<a href="{base}/en/tools/macbook-dual-4k60-dock-checker?{win_q}">Check a Windows setup →</a>'
    )})
    blocks.append({"type": "h2", "id": "bandwidth", "text": "Why dual 4K@60 Hz is hard: bandwidth and MST"})
    bw_rows = [
        [f"1× 4K@60 Hz (3840×2160)", f"{fmt_gbps(bw4k60)}", "Baseline per screen, 8-bit 4:4:4"],
        [f"2× 4K@60 Hz", f"<b>{fmt_gbps(bwdual)}</b>", "Two extended 4K@60 Hz screens"],
        [f"1× 4K@120 Hz", f"{fmt_gbps(bw4k120)}", "High-refresh screen"],
        [f"1× 8K@60 Hz", f"{fmt_gbps(bw8k60)}", "8K reference"],
        [f"DisplayPort 1.4 HBR3", f"{fmt_gbps(d14['data_gbps'])}", "One DP Alt Mode link — just above dual 4K@60 Hz"],
        [f"DisplayPort 1.2 HBR2", f"{fmt_gbps(d12['data_gbps'])}", "Needs DSC for two 4K@60 Hz streams"],
        [f"Thunderbolt / USB4", "40 Gbps class", "Separate DisplayPort tunnels — two displays on macOS"],
    ]
    blocks.append({"type": "table", "columns": ["Link / display", "Video data rate", "Note"], "rows": bw_rows,
                   "note": "Bandwidth = display_bandwidth_gbps() in ssot.py (8-bit 4:4:4, plus ~5 % timing/audio overhead)."})

    blocks.append({"type": "h2", "id": "dual-docks", "text": f"Docks and hubs that list Dual 4K@60 Hz ({d['dual_n']} of {d['total']} measured)"})
    rows = []
    for h in sorted(dual, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        rows.append([
            _product_link(base, h["url_id"], h["name_en"]) + f"<div class=\"tiny muted\">{_e(h['url_id'])} · {_e(h['hub_type'])}</div>",
            _e(h["max_video_text"]), str(h["ports_total"] if h["ports_total"] is not None else "not listed"),
            _e(h["pd_input_text"]), _e(h["data_rate_text"]), _e(h["eth_text"]), _e(h["card_text"]),
            _price(h["sale_price_krw"]), _buy_html(base, h["url_id"], src, bool(h["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Dock / hub", "Max video (seller)", "Ports", "PD input", "Data rate", "Ethernet", "Card reader", "Price", "Buy"],
                   "rows": rows,
                   "note": "Seller-printed hub ratings. The pass-through wattage to the laptop is not printed by any seller in this catalog — unverified."})

    blocks.append({"type": "h2", "id": "single-4k60", "text": f"Other hubs that list a 4K@60 Hz or higher single-display rating ({d['single60_n']})"})
    rows2 = []
    for h in sorted(single60, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        rows2.append([
            _product_link(base, h["url_id"], h["name_en"]) + f"<div class=\"tiny muted\">{_e(h['url_id'])} · {_e(h['hub_type'])}</div>",
            _e(h["max_video_text"]), str(h["ports_total"] if h["ports_total"] is not None else "not listed"),
            _e(h["pd_input_text"]), _e(h["data_rate_text"]), _price(h["sale_price_krw"]),
            _buy_html(base, h["url_id"], src, bool(h["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Hub", "Max video (seller)", "Ports", "PD input", "Data rate", "Price", "Buy"],
                   "rows": rows2,
                   "note": "A single-display rating is not verified for two displays at once."})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "windows-vs-mac", "text": "Windows / Linux vs macOS: which dock works"})
    blocks.append({"type": "ul", "items": [
        f"<b>Windows or Linux laptop with DisplayPort 1.2+ MST</b> — a USB-C dock that prints <b>Dual 4K@60 Hz</b> can drive two extended "
        f"4K@60 Hz screens. Verify the laptop GPU supports MST and that the dock lists the dual rating.",
        "<b>macOS</b> — DisplayPort MST does not extend two independent displays; a USB-C DP Alt Mode hub mirrors them. "
        "Use a Thunderbolt / USB4 dock (two DisplayPort tunnels) or a DisplayLink dock with its driver. Check the Mac model’s external-display limit.",
        "<b>One 4K@120 Hz or 8K screen</b> — a hub rated 4K@120 Hz or 8K is a single-display rating; read the rating against the screen’s mode "
        "(bandwidth table above).",
        f"<b>No signal?</b> Check the cable first: a USB 2.0-class {fmt_gbps(0.48)} cable cannot carry video. "
        f"<a href=\"{base}/en/tools/usbc-no-display-troubleshooter\">USB-C monitor no-signal troubleshooter</a> · "
        f"<a href=\"{base}/en/tools/macbook-dual-4k60-dock-checker\">dual 4K@60 Hz dock &amp; MST checker</a>.",
    ]})

    blocks.append({"type": "h2", "id": "pd-input", "text": "PD input and the laptop power budget"})
    rows3 = []
    for pid in ("macbook-air", "macbook-pro-14", "ultrabook", "galaxybook", "gaming-laptop"):
        p = prof.get(pid)
        if not p:
            continue
        rows3.append([f"<b>{_e(p['name'])}</b>", _e(fmt_w(p["required_w"])), _e(fmt_w(p["max_w"])), _e(p["note"])])
    blocks.append({"type": "table", "columns": ["Laptop profile (reference)", "Minimum", "Rated max", "Note"], "rows": rows3,
                   "note": "Device charging profiles from charging.py / i18n_en.PROFILE_EN — reference values, not seller-printed per model."})
    blocks.append({"type": "p", "html": (
        f"A hub that prints a {d['pd_values']} PD input accepts a charger up to that rating and forwards power to the laptop, "
        f"keeping a reserve for its own ports. Because {d['passthrough']} sellers print the pass-through wattage, the calculator shows the "
        f"zero-loss ceiling (min of charger W and hub PD input W) and keeps any reserve you enter as your own assumption: "
        f"<a href=\"{base}/en/tools/macbook-hub-power-loss\">MacBook USB-C hub power loss calculator</a>. "
        f"A {fmt_w(mbp['max_w'])} MacBook Pro 14 needs a charger whose PD output covers {fmt_w(mbp['max_w'])} before the reserve.")})

    # v0.13.0 (G-35) — power-chain CTA with prefilled checkers
    blocks.append({"type": "h2", "id": "power-chain", "text": "Power chain: charger → dock → laptop (prefilled checkers)"})
    hub_id_q = top_hub["url_id"] if top_hub else ""
    blocks.append({"type": "ul", "items": [
        f'<b>1) Charger and cable</b> — a {fmt_w(mbp["max_w"])} MacBook Pro 14 needs {fmt_w(mbp["max_w"])} of USB-C PD output: '
        f'<a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=100&amp;device=macbook-pro-14\">EPR &amp; E-Marker checker (100 W · MacBook Pro 14) →</a> · '
        f'<a href=\"{base}/en/tools/gan-power-sharing-calculator?charger_id=charger-1321128&amp;dev1=macbook-pro-14&amp;dev2=galaxy-s\">GaN power sharing (240 W charger · MacBook Pro 14 + Galaxy) →</a>',
        f'<b>2) Dock power budget</b> — charger {fmt_w(140)} → dock PD input {fmt_w(100)} → laptop: '
        f'<a href=\"{base}/en/tools/macbook-hub-power-loss?charger_id=charger-1321128&amp;hub_id={hub_id_q}&amp;laptop=macbook-pro-14\">hub power loss calculator (prefilled) →</a> · '
        f'<a href=\"{base}/en/tools/macbook-hub-power-loss?charger_id=charger-1321128&amp;hub_id={hub_id_q}&amp;laptop=macbook-air\">MacBook Air variant →</a>',
        f'<b>3) Dock bandwidth and cable</b> — '
        f'<a href=\"{base}/en/tools/macbook-dual-4k60-dock-checker?{mac_q}\">dual 4K@60 Hz dock checker (macOS · Thunderbolt) →</a> · '
        f'<a href=\"{base}/en/tools/usbc-no-display-troubleshooter\">no-signal troubleshooter →</a>',
    ]})

    faq = [
        {"q": "Can one USB-C cable drive two 4K@60 Hz monitors from a laptop?",
         "a": (f"On Windows or Linux, yes if the laptop supports DisplayPort MST and the dock lists Dual 4K@60 Hz — the two screens need about "
               f"{fmt_gbps(bwdual)}, within DisplayPort 1.4 HBR3 ({fmt_gbps(d14['data_gbps'])}). On a Mac, a plain USB-C DP Alt Mode dock mirrors "
               f"the two screens; a Thunderbolt or USB4 dock is required for two independent 4K@60 Hz displays (check your Mac’s external-display limit).")},
        {"q": "How many measured docks actually list Dual 4K@60 Hz?",
         "a": (f"{d['dual_n']} of {d['total']}: " + "; ".join(f"{h['name_en']} ({_price(h['sale_price_krw'])}, PD input {h['pd_input_text']})" for h in dual) +
               ". The rest list a single-display rating or no video rating, which is unverified for two screens.")},
        {"q": "Does a 100 W PD input dock charge a MacBook Pro 14?",
         "a": (f"The {fmt_w(mbp['max_w'])} MacBook Pro 14 profile needs a charger that supplies {fmt_w(mbp['max_w'])}. A 100 W PD input dock caps the "
               f"charger at {fmt_w(100)}, and the hub keeps a reserve that no seller prints — so staying at full speed through the hub is unverified. "
               f"A MacBook Air (minimum {fmt_w(mba['required_w'])}, rated max {fmt_w(mba['max_w'])}) fits a 100 W PD input on paper.")},
        {"q": "Why does a dock say Dual 4K@60 Hz but my Mac only mirrors?",
         "a": ("Because macOS does not use DisplayPort MST for two independent extended displays. The dock splits one DisplayPort Alt Mode link with "
               "MST; macOS sends the same stream to both screens. A Thunderbolt/USB4 dock carries two separate DisplayPort tunnels instead.")},
        {"q": "Do I need a special cable between the laptop and the dock?",
         "a": ("Use the cable included with the dock, or one that prints a video rating (DisplayPort Alt Mode, USB4 or Thunderbolt). A USB 2.0-class "
               f"charge cable ({fmt_gbps(0.48)}) cannot carry video. In this catalog {sum(1 for c in _cable_rows(catalog) if c['band'] == '048')} of "
               f"{len(_cable_rows(catalog))} cables are USB 2.0-class.")},
        {"q": "What bandwidth does a second 4K@60 Hz screen need?",
         "a": (f"Each 4K@60 Hz screen at 8-bit 4:4:4 needs about {fmt_gbps(bw4k60)}; two need about {fmt_gbps(bwdual)}. "
               f"DisplayPort 1.4 HBR3 is {fmt_gbps(d14['data_gbps'])} and DP 1.2 HBR2 is {fmt_gbps(d12['data_gbps'])}, which is why some "
               f"dual-4K@60 Hz docks rely on DSC (Display Stream Compression).")},
    ]

    md = []
    md.append("## Pick your branch first — macOS and Windows need different docks")
    md.append("")
    md.append("- **macOS**: a plain USB-C DP Alt Mode dock mirrors two displays (no DisplayPort MST). Use a Thunderbolt / USB4 dock or two cables."
              f" Checker: {base}/en/tools/macbook-dual-4k60-dock-checker?{mac_q.replace('&amp;', '&')}")
    md.append("- **Windows / Linux**: a dock that lists Dual 4K@60 Hz on DP 1.2+ MST drives two extended screens."
              f" Checker: {base}/en/tools/macbook-dual-4k60-dock-checker?{win_q.replace('&amp;', '&')}")
    md.append("")
    md.append("## Bandwidth and MST")
    md.append("")
    md.append("| Link / display | Video data rate | Note |")
    md.append("|---|---|---|")
    for r in bw_rows:
        md.append(f"| {_md_esc(r[0])} | {_md_esc(r[1].replace('<b>', '').replace('</b>', ''))} | {_md_esc(r[2])} |")
    md.append("")
    md.append(f"## Docks and hubs that list Dual 4K@60 Hz ({d['dual_n']} of {d['total']} measured)")
    md.append("")
    md.append("| url_id | dock / hub | max video | ports | PD input | data rate | ethernet | card reader | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---:|---|---|---|---|---:|---|")
    for h in sorted(dual, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        md.append(f"| {h['url_id']} | {_md_esc(h['name_en'])} | {h['max_video_text']} | {h['ports_total'] if h['ports_total'] is not None else 'not listed'} | "
                  f"{h['pd_input_text']} | {h['data_rate_text']} | {h['eth_text']} | {h['card_text']} | {_price(h['sale_price_krw'])} | "
                  f"{_buy_md(base, h['url_id'], src, bool(h['ali_key']))} |")
    md.append("")
    md.append(f"## Other hubs with a 4K@60 Hz+ single-display rating ({d['single60_n']})")
    md.append("")
    md.append("| url_id | hub | max video | ports | PD input | data rate | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---:|---|---|---:|---|")
    for h in sorted(single60, key=lambda x: (x["sale_price_krw"], x["url_id"])):
        md.append(f"| {h['url_id']} | {_md_esc(h['name_en'])} | {h['max_video_text']} | {h['ports_total'] if h['ports_total'] is not None else 'not listed'} | "
                  f"{h['pd_input_text']} | {h['data_rate_text']} | {_price(h['sale_price_krw'])} | {_buy_md(base, h['url_id'], src, bool(h['ali_key']))} |")
    md.append("")
    md.append("## PD input and the laptop power budget")
    md.append("")
    md.append("| Laptop profile (reference) | Minimum | Rated max | Note |")
    md.append("|---|---|---:|---|")
    for r in rows3:
        md.append(f"| {_md_esc(r[0].replace('<b>', '').replace('</b>', ''))} | {r[1]} | {r[2]} | {_md_esc(r[3])} |")
    md.append("")
    md.append(f"- PD input: {d['pd_listed']} of {d['total']} hubs print a PD input ({d['pd_values']}); {d['pd_missing']} do not; pass-through wattage listed by any seller: {d['passthrough']}.")
    md.append(f"- Tools: {base}/en/tools/macbook-dual-4k60-dock-checker · {base}/en/tools/macbook-hub-power-loss · {base}/en/tools/usbc-no-display-troubleshooter")
    md.append("")
    md.append("## Power chain: charger → dock → laptop (prefilled checkers)")
    md.append("")
    md.append(f"- Charger and cable: {base}/en/tools/usbc-epr-cable-checker?watts=100&device=macbook-pro-14 · {base}/en/tools/gan-power-sharing-calculator?charger_id=charger-1321128&dev1=macbook-pro-14&dev2=galaxy-s")
    md.append(f"- Dock power budget: {base}/en/tools/macbook-hub-power-loss?charger_id=charger-1321128&hub_id={hub_id_q}&laptop=macbook-pro-14")
    md.append(f"- Dock bandwidth: {base}/en/tools/macbook-dual-4k60-dock-checker?{mac_q.replace('&amp;', '&')}")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": h["name_en"], "url_id": h["url_id"]} for h in dual]
    related = [
        {"url": f"{base}/en/tools/macbook-dual-4k60-dock-checker", "emoji": "🖥️", "title": "Dual 4K@60 Hz dock & MST checker",
         "desc": "Platform, connection, two display modes, hub and cable — bandwidth-covered verdict."},
        {"url": f"{base}/en/tools/macbook-hub-power-loss", "emoji": "🔌", "title": "Hub power loss & PD passthrough calculator",
         "desc": "Zero-loss ceiling = min(charger W, hub PD input W)."},
        {"url": f"{base}/en/tools/usbc-no-display-troubleshooter", "emoji": "🖥️", "title": "USB-C monitor no-signal troubleshooter",
         "desc": "Cable video rating, monitor USB-C input, hub HDMI limit, 8-step checklist."},
        {"url": f"{base}/en/guides/best-240w-usb-c-cable-epr-vs-100w", "emoji": "🔌", "title": "240 W vs 100 W USB-C cable guide",
         "desc": "Which measured cables carry 40 Gbps / 120 Gbps and 240 W."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 3) Multi-port GaN charger 140 W / 200 W / 300 W / 500 W guide
# ===========================================================================

def _charger_rows(catalog: Catalog) -> list[dict[str, Any]]:
    rows = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") != "충전기":
            continue
        maxw = sp.get("max_output_w")
        pdw = sp.get("pd_output_w")
        price = p["prices"]["sale_price_krw"]
        rows.append({
            "url_id": url_id(p), "name_en": en_product_label(p), "max_output_w": maxw, "pd_output_w": pdw,
            "pd_version": sp.get("pd_version") or "not listed", "pps": sp.get("pps"), "gan": sp.get("gan"),
            "ports_total": sp.get("ports_total"), "sale_price_krw": price,
            "max_text": fmt_w(maxw) if maxw is not None else "not listed",
            "pd_text": fmt_w(pdw) if pdw is not None else "not listed",
            "krw_per_pd_w": (price / pdw) if pdw else None,
            "ali_key": _ali_key(p),
        })
    return rows


def _charger_facts(catalog: Catalog) -> dict[str, Any]:
    from render import _epr_facts
    rows = _charger_rows(catalog)
    ch, _cb = _epr_facts(catalog)
    pd_listed = [r for r in rows if r["pd_output_w"] is not None]

    def cheap(rs: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rs, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if rs else None

    ge140 = [r for r in rows if (r["max_output_w"] or 0) >= 140]
    pd_ge140 = [r for r in rows if (r["pd_output_w"] or 0) >= 140]
    pd_ge100 = [r for r in rows if (r["pd_output_w"] or 0) >= 100]
    pd_100 = [r for r in rows if (r["pd_output_w"] or 0) == 100]
    pd_65_99 = [r for r in rows if 65 <= (r["pd_output_w"] or 0) < 100]
    gap = [r for r in pd_listed if (r["max_output_w"] or 0) > r["pd_output_w"]]
    picks = {
        "cheap_pd140": cheap(pd_ge140),
        "cheap_pd240": cheap([r for r in rows if (r["pd_output_w"] or 0) >= 240]),
        "most_ports_pd100": (sorted(pd_ge100, key=lambda r: (-(r["ports_total"] or 0), r["sale_price_krw"], r["url_id"]))[0]
                             if pd_ge100 else None),
        "best_krw_per_w": (sorted([r for r in pd_ge100 if r["krw_per_pd_w"]], key=lambda r: (r["krw_per_pd_w"], r["url_id"]))[0]
                           if pd_ge100 else None),
    }
    return {"rows": rows, "total": len(rows), "epr": ch, "ge140": ge140, "pd_ge140": pd_ge140,
            "pd_ge100": pd_ge100, "pd_100": pd_100, "pd_65_99": pd_65_99, "gap": gap, "picks": picks,
            "pd_ge140_n": len(pd_ge140), "pd_ge100_n": len(pd_ge100), "ge140_n": len(ge140), "gap_n": len(gap)}


def _charger_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    f = _charger_facts(catalog)
    src = page["src"]
    rows, picks = f["rows"], f["picks"]
    prof = _profiles()
    mba, mbp, gb, ub, gam = prof["macbook-air"], prof["macbook-pro-14"], prof["galaxybook"], prof["ultrabook"], prof["gaming-laptop"]
    epr = f["epr"]

    key_points = [
        f"<b>Box output ≠ USB-C PD output.</b> {f['gap_n']} of {len([r for r in rows if r['pd_output_w'] is not None])} chargers that print both "
        f"values have a lower single-port PD output than their total output — e.g. a 300 W charger with a {fmt_w(140)} PD port, "
        f"or a 200 W charger with a {fmt_w(100)} PD port.",
        f"<b>Only {f['pd_ge140_n']} of {f['total']} measured wall chargers</b> print a single-port PD output of {fmt_w(140)} or more; "
        f"the maximum PD output listed is <b>{epr['max_pd_w']}</b> (box maximum {epr['max_listed_w']}).",
        f"USB-C PD 3.1 EPR tiers: {fmt_w(140)} = {fmt_v(28)} × {fmt_a(5)} · {fmt_w(180)} = {fmt_v(36)} × {fmt_a(5)} · "
        f"{fmt_w(240)} = {fmt_v(48)} × {fmt_a(5)}. Above {fmt_w(100)} needs an EPR charger and a 240 W E-Marker cable.",
        f"Laptop reference: MacBook Air {fmt_w(mba['required_w'])} min / {fmt_w(mba['max_w'])} max · MacBook Pro 14 {fmt_w(mbp['max_w'])} · "
        f"Galaxy Book {fmt_w(gb['max_w'])} · compact office laptop {fmt_w(ub['required_w'])}–{fmt_w(ub['max_w'])}.",
        f"<b>Per-port split is not printed.</b> When two or more ports are in use, no seller page in this catalog prints how many watts each port gets — "
        f"the power sharing calculator treats that as unverified.",
    ]

    blocks: list[dict[str, Any]] = []
    # v0.13.0 (G-35) — GaN box-watt trap table at the very top
    gap_rows = []
    for r in sorted(f["gap"], key=lambda r: (-(r["max_output_w"] or 0), r["sale_price_krw"])):
        share = f"{round(100.0 * r['pd_output_w'] / r['max_output_w'])}%" if r["max_output_w"] else "—"
        gap_rows.append([
            _product_link(base, r["url_id"], r["name_en"]), _e(r["max_text"]), f"<b>{_e(r['pd_text'])}</b>", share,
            str(r["ports_total"] if r["ports_total"] is not None else "not listed"), _price(r["sale_price_krw"]),
        ])
    blocks.append({"type": "h2", "id": "box-watt-trap", "text": "Box-watt trap table — total output vs USB-C PD output"})
    blocks.append({"type": "p", "html": (
        f"<b>{f['gap_n']} chargers</b> that print both numbers have a single-port USB-C PD output lower than the box total. "
        f"The laptop gets the <b>PD output</b> column, not the box number. <b>PD share of box</b> = pd_output_w ÷ max_output_w.")})
    blocks.append({"type": "table", "columns": ["Charger", "Box / total output", "USB-C PD output", "PD share of box", "Ports", "Price"], "rows": gap_rows,
                   "note": "Seller-printed pd_output_w vs max_output_w. “Not listed” is not estimated."})

    blocks.append({"type": "h2", "id": "pd-vs-box", "text": "Why the box number is not what one port delivers"})
    blocks.append({"type": "p", "html": (
        f"“140 W”, “200 W”, “300 W” or “500 W” on the box is the charger’s <b>total</b> output across all ports. A laptop plugged into one USB-C port "
        f"gets the <b>single-port USB-C PD output</b>, which sellers print separately (pd_output_w). In the measured catalog, "
        f"<b>{f['gap_n']}</b> chargers print a PD output lower than their total output. Read the PD number first, then the port count. "
        f"Conversion: <b>PD W = the printed pd_output_w</b>; <b>₩ per PD W = price ÷ pd_output_w</b> (USB-C PD 3.1 tops out at {fmt_w(USB_PD['epr_max_w'])} per port).")})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks by seller-printed PD output"})
    pick_defs = [
        ("Cheapest charger with PD output ≥ 140 W", picks["cheap_pd140"], "PD output ≥ 140 W"),
        ("Cheapest charger with PD output ≥ 240 W", picks["cheap_pd240"], "PD output ≥ 240 W"),
        ("Most ports with PD output ≥ 100 W", picks["most_ports_pd100"], "PD output ≥ 100 W · most ports"),
        ("Lowest ₩ per PD watt (PD ≥ 100 W)", picks["best_krw_per_w"], "PD output ≥ 100 W · lowest ₩/W"),
    ]
    pick_rows, md_picks = [], []
    for label, r, rule in pick_defs:
        if not r:
            continue
        per = f"₩{r['krw_per_pd_w']:.0f}/W" if r["krw_per_pd_w"] else "—"
        pick_rows.append([
            f"<b>{_e(label)}</b>",
            _product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])} · {_e(rule)}</div>",
            _e(r["max_text"]), f"<b>{_e(r['pd_text'])}</b>", str(r["ports_total"] if r["ports_total"] is not None else "not listed"),
            _e(per), _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, bool(r["ali_key"])),
        ])
        md_picks.append((label, r, rule, per))
    blocks.append({"type": "table",
                   "columns": ["Pick", "Charger", "Total output", "PD output", "Ports", "₩ per PD W", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Rules are stated in each row; picks use observed prices (Compuzone, VAT included) and seller-printed PD output only."})

    blocks.append({"type": "h2", "id": "chargers-140w", "text": f"Chargers with a printed PD output of 140 W or more ({f['pd_ge140_n']})"})
    rows140 = []
    for r in sorted(f["pd_ge140"], key=lambda r: (-(r["pd_output_w"] or 0), r["sale_price_krw"], r["url_id"])):
        per = f"₩{r['krw_per_pd_w']:.0f}" if r["krw_per_pd_w"] else "—"
        rows140.append([
            _product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])} · {_e(r['pd_version'])}</div>",
            _e(r["max_text"]), f"<b>{_e(r['pd_text'])}</b>",
            "Yes" if r["pps"] is True else ("No" if r["pps"] is False else "not listed"),
            str(r["ports_total"] if r["ports_total"] is not None else "not listed"),
            "Yes" if r["gan"] is True else ("No" if r["gan"] is False else "not listed"),
            per, _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, bool(r["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Charger", "Total output", "PD output", "PPS", "Ports", "GaN", "₩/PD W", "Price", "Buy"],
                   "rows": rows140,
                   "note": "Sorted by printed PD output, then price. Above 100 W the port needs USB PD 3.1 EPR and a 240 W E-Marker cable."})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "chargers-100w", "text": f"Chargers with a printed 100 W USB-C PD output ({len(f['pd_100'])}) and 65–99 W output ({len(f['pd_65_99'])})"})
    rows100 = []
    for r in sorted(f["pd_100"] + f["pd_65_99"], key=lambda r: (-(r["pd_output_w"] or 0), r["sale_price_krw"], r["url_id"])):
        per = f"₩{r['krw_per_pd_w']:.0f}" if r["krw_per_pd_w"] else "—"
        rows100.append([
            _product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
            _e(r["max_text"]), _e(r["pd_text"]),
            "Yes" if r["pps"] is True else ("No" if r["pps"] is False else "not listed"),
            str(r["ports_total"] if r["ports_total"] is not None else "not listed"),
            per, _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, bool(r["ali_key"])),
        ])
    blocks.append({"type": "table",
                   "columns": ["Charger", "Total output", "PD output", "PPS", "Ports", "₩/PD W", "Price", "Buy"],
                   "rows": rows100})
    blocks.append({"type": "p", "html": (
        f"Chargers whose USB-C PD output is not printed ({sum(1 for r in rows if r['pd_output_w'] is None)}) are left out of the tables above "
        f"by rule — an unlisted PD output stays unknown. Samsung Super Fast Charging 2.0 needs a PPS charger: use the "
        f"<a href=\"{base}/en/tools/samsung-45w-pps-checker\">Samsung 45 W / 25 W PPS checker</a>.")})

    blocks.append({"type": "h2", "id": "laptop-needs", "text": "How many watts does your laptop need?"})
    rows3 = []
    for pid in ("macbook-air", "macbook-pro-14", "ultrabook", "galaxybook", "gaming-laptop"):
        p = prof.get(pid)
        if p:
            rows3.append([f"<b>{_e(p['name'])}</b>", _e(fmt_w(p["required_w"])), _e(fmt_w(p["max_w"])), _e(p["note"])])
    blocks.append({"type": "table", "columns": ["Laptop profile (reference)", "Minimum", "Rated max", "Note"], "rows": rows3,
                   "note": "Reference device profiles (charging.py / PROFILE_EN), not seller-printed per model."})
    blocks.append({"type": "ul", "items": [
        f"A <b>MacBook Air</b> ({fmt_w(mba['required_w'])} min, {fmt_w(mba['max_w'])} max) charges normally from any 4-port 100 W PD charger in the 100 W table.",
        f"A <b>MacBook Pro 14</b> ({fmt_w(mbp['max_w'])}) wants a charger whose PD output is at least {fmt_w(mbp['max_w'])} — that starts in the "
        f"140 W table (the cheapest is {picks['cheap_pd140']['name_en']} at {_price(picks['cheap_pd140']['sale_price_krw'])})."
        if picks.get("cheap_pd140") else "A MacBook Pro 14 wants 96 W of PD output.",
        f"Two laptops or a laptop plus a tablet on one charger: compare the combined minimum with the charger’s total output in the "
        f"<a href=\"{base}/en/tools/gan-power-sharing-calculator?charger_id=charger-1312149&amp;dev1=macbook-pro-14&amp;dev2=galaxy-s\">GaN multi-port power sharing calculator (prefilled: 500 W / PD 240 W charger · MacBook Pro 14 + Galaxy) →</a>. The per-port split at full load is not printed (unverified).",
        f"Cable for a 140 W+ PD port: <a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=140&amp;device=macbook-pro-14\">EPR &amp; E-Marker checker (140 W · MacBook Pro 14) →</a> · "
        f"<a href=\"{base}/en/tools/usbc-epr-cable-checker?watts=240\">240 W →</a>",
        f"Charging through a USB-C hub adds a hub reserve — see the <a href=\"{base}/en/tools/macbook-hub-power-loss?charger_id=charger-1321128&amp;hub_id=hub-1406966&amp;laptop=macbook-pro-14\">hub power loss calculator (prefilled) →</a>.",
    ]})

    faq = [
        {"q": "Is a 140 W GaN charger enough for a MacBook Pro 14?",
         "a": (f"A MacBook Air needs {fmt_w(mba['required_w'])}–{fmt_w(mba['max_w'])}; a MacBook Pro 14 profile is {fmt_w(mbp['max_w'])}. "
               f"{f['pd_ge140_n']} measured chargers print a single-port PD output of {fmt_w(140)} or more, and {epr['above_100_pd']} print more than "
               f"{fmt_w(100)}. Make sure the printed USB-C PD output — not the total — is at least {fmt_w(mbp['max_w'])}.")},
        {"q": "Why does my 200 W charger only show 100 W for the laptop?",
         "a": (f"The 200 W is the total across ports; the single-port USB-C PD output printed for that model is {fmt_w(100)}. "
               f"In this catalog {f['gap_n']} chargers print a lower PD output than their total output, so the box number is not what one port delivers.")},
        {"q": "Do I need a 240 W USB-C cable for a 140 W charger?",
         "a": (f"Yes. Above {fmt_w(100)} the charger uses USB PD 3.1 EPR (28 V × 5 A = {fmt_w(140)}, 48 V × 5 A = {fmt_w(240)}), and EPR requires a "
               f"{fmt_w(240)} E-Marker cable. A {fmt_w(100)} 5 A cable caps the charge at {fmt_w(100)}.")},
        {"q": "What does PPS mean on these chargers?",
         "a": ("PPS (Programmable Power Supply) lets the charger fine-tune voltage and current for Samsung Super Fast Charging 2.0 and similar schemes. "
               f"In the measured catalog {sum(1 for r in f['pd_ge140'] if r['pps'] is True)} of {f['pd_ge140_n']} chargers with PD ≥ 140 W list PPS; "
               f"seller pages print a yes/no flag, not the PPS voltage range.")},
        {"q": "Can a 300 W or 500 W charger deliver all its watts to one USB-C port?",
         "a": (f"No — USB-C PD 3.1 tops out at {fmt_w(USB_PD['epr_max_w'])} (48 V × 5 A) per port. In this catalog the highest single-port PD output is "
               f"{epr['max_pd_w']}; a 300 W charger prints {fmt_w(140)} PD and a 500 W charger prints {fmt_w(240)} PD. The rest of the total output is "
               f"shared across the other ports.")},
        {"q": "Which multi-port GaN charger is the best value in this catalog?",
         "a": ((f"By the stated rule (lowest observed price per printed PD watt, PD ≥ 100 W), the best is {picks['best_krw_per_w']['name_en']} at "
                f"{_price(picks['best_krw_per_w']['sale_price_krw'])} ({fmt_w(picks['best_krw_per_w']['pd_output_w'])} PD, "
                f"₩{picks['best_krw_per_w']['krw_per_pd_w']:.0f} per PD W)." if picks.get("best_krw_per_w") else "") +
               (f" The cheapest {fmt_w(240)} PD charger is {picks['cheap_pd240']['name_en']} at {_price(picks['cheap_pd240']['sale_price_krw'])}."
                if picks.get("cheap_pd240") else ""))},
    ]

    md = []
    md.append("## Box-watt trap table — total output vs USB-C PD output")
    md.append("")
    md.append("| url_id | charger | total output | USB-C PD output | PD share of box | ports | price (KRW, VAT incl.) |")
    md.append("|---|---|---:|---:|---:|---:|---:|")
    for r in sorted(f["gap"], key=lambda r: (-(r["max_output_w"] or 0), r["sale_price_krw"])):
        share = f"{round(100.0 * r['pd_output_w'] / r['max_output_w'])}%" if r["max_output_w"] else "—"
        md.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['max_text']} | {r['pd_text']} | {share} | "
                  f"{r['ports_total'] if r['ports_total'] is not None else 'not listed'} | {_price(r['sale_price_krw'])} |")
    md.append("")
    md.append("Conversion: PD W = the printed pd_output_w; ₩ per PD W = price ÷ pd_output_w. USB-C PD 3.1 tops out at 240 W per port.")
    md.append("")
    md.append("## Value picks by seller-printed PD output")
    md.append("")
    md.append("| Pick | url_id | charger | total output | PD output | ports | ₩/PD W | price | buy |")
    md.append("|---|---|---|---:|---:|---:|---:|---:|---|")
    for label, r, rule, per in md_picks:
        md.append(f"| {_md_esc(label)} | {r['url_id']} | {_md_esc(r['name_en'])} | {r['max_text']} | {r['pd_text']} | "
                  f"{r['ports_total'] if r['ports_total'] is not None else 'not listed'} | {per} | {_price(r['sale_price_krw'])} | "
                  f"{_buy_md(base, r['url_id'], src, bool(r['ali_key']))} |")
    md.append("")
    md.append(f"## Chargers with a printed PD output of 140 W or more ({f['pd_ge140_n']})")
    md.append("")
    md.append("| url_id | charger | total output | PD output | PPS | ports | GaN | ₩/PD W | price | buy |")
    md.append("|---|---|---:|---:|---|---:|---|---:|---:|---|")
    for r in sorted(f["pd_ge140"], key=lambda r: (-(r["pd_output_w"] or 0), r["sale_price_krw"], r["url_id"])):
        per = f"₩{r['krw_per_pd_w']:.0f}" if r["krw_per_pd_w"] else "—"
        md.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['max_text']} | {r['pd_text']} | {r['pps']} | "
                  f"{r['ports_total'] if r['ports_total'] is not None else 'not listed'} | {r['gan']} | {per} | {_price(r['sale_price_krw'])} | "
                  f"{_buy_md(base, r['url_id'], src, bool(r['ali_key']))} |")
    md.append("")
    md.append(f"## Chargers with a printed 100 W USB-C PD output ({len(f['pd_100'])}) and 65–99 W output ({len(f['pd_65_99'])})")
    md.append("")
    md.append("| url_id | charger | total output | PD output | PPS | ports | ₩/PD W | price | buy |")
    md.append("|---|---|---:|---:|---|---:|---:|---:|---|")
    for r in sorted(f["pd_100"] + f["pd_65_99"], key=lambda r: (-(r["pd_output_w"] or 0), r["sale_price_krw"], r["url_id"])):
        per = f"₩{r['krw_per_pd_w']:.0f}" if r["krw_per_pd_w"] else "—"
        md.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['max_text']} | {r['pd_text']} | {r['pps']} | "
                  f"{r['ports_total'] if r['ports_total'] is not None else 'not listed'} | {per} | {_price(r['sale_price_krw'])} | "
                  f"{_buy_md(base, r['url_id'], src, bool(r['ali_key']))} |")
    md.append("")
    md.append("## Laptop power reference")
    md.append("")
    md.append("| Laptop profile (reference) | Minimum | Rated max | Note |")
    md.append("|---|---|---:|---|")
    for r in rows3:
        md.append(f"| {_md_esc(r[0].replace('<b>', '').replace('</b>', ''))} | {r[1]} | {r[2]} | {_md_esc(r[3])} |")
    md.append("")
    md.append(f"- Tools: {base}/en/tools/gan-power-sharing-calculator?charger_id=charger-1312149&dev1=macbook-pro-14&dev2=galaxy-s · {base}/en/tools/usbc-epr-cable-checker?watts=140&device=macbook-pro-14 · {base}/en/tools/samsung-45w-pps-checker · {base}/en/solve")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": r["name_en"], "url_id": r["url_id"]} for r in
                 [picks.get("cheap_pd140"), picks.get("cheap_pd240"), picks.get("best_krw_per_w")] if r]
    related = [
        {"url": f"{base}/en/tools/gan-power-sharing-calculator", "emoji": "🔋", "title": "GaN multi-port power sharing calculator",
         "desc": "Does the combined minimum of 1–3 devices fit the charger’s total budget?"},
        {"url": f"{base}/en/solve", "emoji": "⚡", "title": "USB-C PD charging compatibility solver",
         "desc": "15 device profiles × measured chargers: PD watts, PPS, cable bottleneck."},
        {"url": f"{base}/en/tools/usbc-epr-cable-checker", "emoji": "🔌", "title": "USB-C PD 3.1 EPR & E-Marker checker",
         "desc": "140 W / 240 W EPR tiers and the 240 W E-Marker cable rule."},
        {"url": f"{base}/en/guides/best-240w-usb-c-cable-epr-vs-100w", "emoji": "🔌", "title": "240 W vs 100 W USB-C cable guide",
         "desc": "Which measured cables carry 240 W EPR plus 40 / 80 / 120 Gbps data."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 4) 100 Wh airline power bank rules (2027) — v0.13.0
# ===========================================================================

def _powerbank_rows(catalog: Catalog) -> list[dict[str, Any]]:
    from ssot import powerbank_wh
    out: list[dict[str, Any]] = []
    for p in catalog.by_category.get("charger", []):
        sp = p["specs"]
        if sp.get("device_type") != "보조배터리":
            continue
        mah = sp.get("capacity_mah")
        wh = powerbank_wh(mah) if mah is not None else None
        ow = sp.get("pd_output_w") if sp.get("pd_output_w") is not None else sp.get("max_output_w")
        out.append({
            "url_id": url_id(p), "name_en": en_product_label(p), "capacity_mah": mah,
            "mah_text": fmt_mah(mah) if mah is not None else "not listed",
            "wh": wh, "wh_text": fmt_wh(wh) if wh is not None else "not listed",
            "out_w": ow, "out_text": fmt_w(ow) if ow is not None else "not listed",
            "pps": sp.get("pps"), "sale_price_krw": p["prices"]["sale_price_krw"], "ali_key": _ali_key(p),
        })
    out.sort(key=lambda r: (-(r["wh"] or 0), r["sale_price_krw"], r["url_id"]))
    return out


def _airline_facts(catalog: Catalog) -> dict[str, Any]:
    from ssot import airline_reference, mah_limit_for_wh, powerbank_wh
    rows = _powerbank_rows(catalog)
    ref = airline_reference()
    no_appr = [r for r in rows if r["wh"] is not None and r["wh"] <= AIRLINE["no_approval_max_wh"]]
    over100 = [r for r in rows if r["wh"] is not None and r["wh"] > AIRLINE["no_approval_max_wh"]]
    ge45 = [r for r in no_appr if (r["out_w"] or 0) >= 45]
    ge100 = [r for r in no_appr if (r["out_w"] or 0) >= 100]
    ge65 = [r for r in no_appr if (r["out_w"] or 0) >= 65]

    def cheap(rs: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rs, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if rs else None

    picks = {
        "cheapest": cheap(no_appr), "cheapest45": cheap(ge45), "cheapest65": cheap(ge65), "cheapest100": cheap(ge100),
        "biggest": sorted(no_appr, key=lambda r: (-(r["wh"] or 0), r["sale_price_krw"]))[0] if no_appr else None,
    }
    return {"rows": rows, "ref": ref, "no_appr": no_appr, "over100": over100, "ge45": ge45, "ge65": ge65,
            "ge100": ge100, "picks": picks, "total": len(rows), "max_wh": max((r["wh"] or 0) for r in rows) if rows else None,
            "mah_100": mah_limit_for_wh(AIRLINE["no_approval_max_wh"]), "mah_160": mah_limit_for_wh(AIRLINE["approval_max_wh"]),
            "wh_20000": powerbank_wh(20000), "wh_27000": powerbank_wh(27000), "wh_30000": powerbank_wh(30000)}


def _airline_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    from ssot import powerbank_wh
    f = _airline_facts(catalog)
    src = page["src"]
    ref, rows, picks = f["ref"], f["rows"], f["picks"]

    def vlabel(v: str, post: bool = False) -> str:
        if v == "allowed":
            return "Allowed — carry-on, no approval"
        if v == "airline_approval_required":
            return "Airline approval required"
        return "Forbidden (IATA DGR 68)" if post else "Forbidden"

    key_points = [
        f"<b>Wh = mAh ÷ 1000 × V</b> (V = {AIRLINE['default_voltage_v']} for a Li-ion cell). At 3.7 V, "
        f"{fmt_wh_limit(AIRLINE['no_approval_max_wh'])} = <b>{f['mah_100']:,} mAh</b> and {fmt_wh_limit(AIRLINE['approval_max_wh'])} = <b>{f['mah_160']:,} mAh</b>.",
        f"<b>Today (observed {AIRLINE['rule_observed_at']}):</b> ≤ {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} carry-on without approval · "
        f"{fmt_wh_limit(AIRLINE['no_approval_max_wh'])}–{fmt_wh_limit(AIRLINE['approval_max_wh'])} airline approval required · over "
        f"{fmt_wh_limit(AIRLINE['approval_max_wh'])} forbidden. Carry-on only, max {AIRLINE['max_powerbanks_per_person']} per person, no charging on board.",
        f"<b>From {AIRLINE['iata_dgr68_effective']} (IATA DGR 68):</b> power banks over {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} are "
        f"<b>forbidden for passengers and crew</b> — the 100–160 Wh approval route closes.",
        f"<b>Catalog:</b> {f['total']} measured power banks, all ≤ {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} "
        f"(largest {fmt_mah(max(r['capacity_mah'] for r in rows if r['capacity_mah']))} = {fmt_wh(f['max_wh'])}); "
        f"{len(f['over100'])} over 100 Wh. {len(f['ge45'])} print {fmt_w(45)} or more, {len(f['ge100'])} print {fmt_w(100)} or more.",
    ]

    blocks: list[dict[str, Any]] = []
    blocks.append({"type": "h2", "id": "thresholds", "text": "The thresholds: now and from 1 January 2027"})
    th_rows = [
        [f"≤ {fmt_wh_limit(AIRLINE['no_approval_max_wh'])}", "Carry-on, no airline approval", "Carry-on, no airline approval"],
        [f"> {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} to {fmt_wh_limit(AIRLINE['approval_max_wh'])}",
         "Airline (operator) approval required", "<b>Forbidden for passengers and crew</b>"],
        [f"> {fmt_wh_limit(AIRLINE['approval_max_wh'])}", "Forbidden", "Forbidden"],
        ["Quantity / baggage",
         f"Max {AIRLINE['max_powerbanks_per_person']} per person · carry-on only · no charging on board (ICAO addendum, 27 Mar 2026)",
         f"Max {AIRLINE['max_powerbanks_per_person']} per person · carry-on only · no charging on board"],
    ]
    blocks.append({"type": "table", "columns": ["Capacity", "Until 31 Dec 2026", "From 1 Jan 2027 (IATA DGR 68)"], "rows": th_rows,
                   "note": "ICAO/IATA general framework; individual airlines may be stricter — confirm with the operator before the flight."})

    blocks.append({"type": "h2", "id": "mah-to-wh", "text": "mAh → Wh at 3.7 V: where the 100 Wh line falls"})
    ex_rows = []
    for e in ref["examples"]:
        ex_rows.append([f"{e['mah']:,} mAh", fmt_wh(e["wh"]), vlabel(e["verdict"]), vlabel(e["post_2027_verdict"], post=True)])
    blocks.append({"type": "table", "columns": ["Capacity at 3.7 V", "Wh (mAh ÷ 1000 × 3.7)", "Now (2026)", "From 1 Jan 2027"], "rows": ex_rows,
                   "note": "A printed Wh rating on the case is the number airport staff read — if it differs from the calculation, use the printed value."})

    blocks.append({"type": "h2", "id": "measured", "text": f"Measured power banks in the catalog ({f['total']}) — Wh calculated at 3.7 V"})
    pb_rows, md_pb = [], []
    for r in rows:
        v_now = vlabel("allowed" if (r["wh"] or 0) <= AIRLINE["no_approval_max_wh"] else ("airline_approval_required" if (r["wh"] or 0) <= AIRLINE["approval_max_wh"] else "forbidden"))
        v_2027 = vlabel("allowed" if (r["wh"] or 0) <= AIRLINE["no_approval_max_wh"] else "forbidden", post=True)
        pb_rows.append([
            _product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
            _e(r["mah_text"]), _e(r["wh_text"]), _e(r["out_text"]),
            ("Yes" if r["pps"] is True else ("No" if r["pps"] is False else "not listed")),
            _e(v_now), _e(v_2027), _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, bool(r["ali_key"])),
        ])
        md_pb.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['mah_text']} | {r['wh_text']} | {r['out_text']} | {r['pps']} | "
                     f"{v_now} | {v_2027} | {_price(r['sale_price_krw'])} | {_buy_md(base, r['url_id'], src, bool(r['ali_key']))} |")
    blocks.append({"type": "table",
                   "columns": ["Power bank", "Capacity", "Wh (at 3.7 V)", "Printed output", "PPS", "Now (2026)", "From 1 Jan 2027", "Price", "Buy"],
                   "rows": pb_rows,
                   "note": "Wh is calculated from the seller-printed mAh at 3.7 V; the printed Wh on the case takes precedence. “Not listed” is not estimated."})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks under 100 Wh"})
    pick_defs = [
        ("Cheapest power bank ≤ 100 Wh", picks["cheapest"], "any output"),
        ("Cheapest ≤ 100 Wh with 45 W+ output", picks["cheapest45"], "printed output ≥ 45 W"),
        ("Cheapest ≤ 100 Wh with 65 W+ output", picks["cheapest65"], "printed output ≥ 65 W"),
        ("Cheapest ≤ 100 Wh with 100 W+ output", picks["cheapest100"], "printed output ≥ 100 W"),
        ("Highest capacity ≤ 100 Wh", picks["biggest"], "largest Wh ≤ 100 Wh"),
    ]
    pick_rows, md_picks = [], []
    for label, r, rule in pick_defs:
        if not r:
            continue
        pick_rows.append([f"<b>{_e(label)}</b>", _product_link(base, r["url_id"], r["name_en"]) +
                          f"<div class=\"tiny muted\">{_e(r['url_id'])} · {_e(rule)}</div>",
                          _e(r["mah_text"]), _e(r["wh_text"]), _e(r["out_text"]), _price(r["sale_price_krw"]),
                          _buy_html(base, r["url_id"], src, bool(r["ali_key"]))])
        md_picks.append((label, r, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Power bank", "Capacity", "Wh", "Output", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Stated rule: lowest observed sale price among power banks that meet the rule (Compuzone, VAT included); no review scores."})

    blocks.append({"type": "h2", "id": "check", "text": "Before a flight after 1 January 2027"})
    top45 = picks.get("cheapest45") or picks.get("cheapest")
    blocks.append({"type": "ul", "items": [
        f"<b>Read the printed Wh, not the mAh marketing number.</b> 20,000 mAh at 3.7 V is {fmt_wh(f['wh_20000'])}; "
        f"27,000 mAh is {fmt_wh(f['wh_27000'])}; 30,000 mAh is {fmt_wh(f['wh_30000'])} — over the 100 Wh line.",
        "<b>After 1 Jan 2027, any power bank over 100 Wh is forbidden</b> on passenger flights under IATA DGR 68 — there is no approval route left.",
        f"<b>Check the number:</b> <a href=\"{base}/en/tools/airline-battery-wh?capacity_mah=20000\">Wh calculator prefilled 20,000 mAh</a> · "
        f"<a href=\"{base}/en/tools/airline-battery-wh?capacity_mah=30000\">30,000 mAh (over 100 Wh)</a> · "
        f"<a href=\"{base}/en/tools/airline-battery-wh?units=20000,10000\">two power banks (20,000 + 10,000 mAh)</a>",
        (f"<b>Check a measured power bank:</b> <a href=\"{base}/en/tools/airline-battery-wh?capacity_mah={top45['capacity_mah']}\">"
         f"{top45['name_en']} ({top45['mah_text']} → {top45['wh_text']})</a>" if top45 else ""),
        f"<b>Flying in or from China?</b> The CCC (3C) mark rule is separate: <a href=\"{base}/en/tools/powerbank-ccc-china-flight-checker\">power bank CCC &amp; China flight checker</a>.",
    ]})

    faq = [
        {"q": "What is the 100 Wh power bank rule?",
         "a": (f"Power banks up to {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} may be carried in the cabin without airline approval. "
               f"At 3.7 V that is {f['mah_100']:,} mAh. Power banks over {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} and up to "
               f"{fmt_wh_limit(AIRLINE['approval_max_wh'])} need airline approval today; over {fmt_wh_limit(AIRLINE['approval_max_wh'])} are forbidden.")},
        {"q": "What changes on 1 January 2027?",
         "a": ("IATA DGR 68th edition takes effect on 1 January 2027 and forbids power banks over 100 Wh for passengers and crew. "
               "The 100–160 Wh airline-approval route closes, so the practical ceiling becomes a flat 100 Wh.")},
        {"q": "How do I convert mAh to Wh?",
         "a": (f"Wh = mAh ÷ 1000 × V. For a Li-ion power bank V = 3.7 V: 10,000 mAh = {fmt_wh(powerbank_wh(10000))}, "
               f"20,000 mAh = {fmt_wh(f['wh_20000'])}, 27,000 mAh = {fmt_wh(f['wh_27000'])}, 30,000 mAh = {fmt_wh(f['wh_30000'])}. "
               "If the case prints a Wh rating, that printed value is what airport staff check.")},
        {"q": "How many power banks can I bring?",
         "a": (f"Since the 27 March 2026 ICAO Technical Instructions addendum: carry-on only, at most {AIRLINE['max_powerbanks_per_person']} power banks per person, "
               "and no charging from a power bank on board. Checked baggage is not allowed.")},
        {"q": "Are the measured power banks in this catalog under 100 Wh?",
         "a": (f"Yes — all {f['total']} measured power banks are ≤ {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} (largest "
               f"{fmt_wh(f['max_wh'])} from 27,000 mAh at 3.7 V). A 30,000 mAh model ({fmt_wh(f['wh_30000'])}) would be over the line.")},
        {"q": "Do airline rules vary?",
         "a": ("Yes. The 100 Wh / 160 Wh numbers are the ICAO/IATA general framework; individual airlines and countries can be stricter. "
               "Confirm the final rule with the airline operating the flight.")},
    ]

    md: list[str] = []
    md.append("## The thresholds: now and from 1 January 2027")
    md.append("")
    md.append("| Capacity | Until 31 Dec 2026 | From 1 Jan 2027 (IATA DGR 68) |")
    md.append("|---|---|---|")
    for r in th_rows:
        md.append(f"| {_md_esc(r[0])} | {_md_esc(r[1])} | {_md_esc(r[2].replace('<b>', '').replace('</b>', ''))} |")
    md.append("")
    md.append("## mAh → Wh at 3.7 V")
    md.append("")
    md.append("| Capacity at 3.7 V | Wh | Now (2026) | From 1 Jan 2027 |")
    md.append("|---|---:|---|---|")
    for r in ex_rows:
        md.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
    md.append("")
    md.append(f"## Measured power banks in the catalog ({f['total']})")
    md.append("")
    md.append("| url_id | power bank | capacity | Wh (3.7 V) | printed output | PPS | now (2026) | from 1 Jan 2027 | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---:|---:|---|---|---|---:|---|")
    md.extend(md_pb)
    md.append("")
    md.append("## Value picks under 100 Wh")
    md.append("")
    md.append("| Pick | url_id | power bank | capacity | Wh | output | price | buy |")
    md.append("|---|---|---|---:|---:|---:|---:|---|")
    for label, r, rule in md_picks:
        md.append(f"| {_md_esc(label)} | {r['url_id']} | {_md_esc(r['name_en'])} | {r['mah_text']} | {r['wh_text']} | {r['out_text']} | "
                  f"{_price(r['sale_price_krw'])} | {_buy_md(base, r['url_id'], src, bool(r['ali_key']))} |")
    md.append("")
    md.append("## Checker prefills")
    md.append("")
    md.append(f"- {base}/en/tools/airline-battery-wh?capacity_mah=20000 · ?capacity_mah=30000 · ?units=20000,10000")
    md.append(f"- CCC & China flight: {base}/en/tools/powerbank-ccc-china-flight-checker")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": r["name_en"], "url_id": r["url_id"]} for r in (picks.get("cheapest45"), picks.get("cheapest100"), picks.get("biggest")) if r]
    related = [
        {"url": f"{base}/en/tools/airline-battery-wh", "emoji": "✈️", "title": "Airline 100 Wh power bank calculator",
         "desc": "mAh to Wh, multi-power-bank sum, 100 Wh / 160 Wh rules and the 2027 change."},
        {"url": f"{base}/en/tools/powerbank-ccc-china-flight-checker", "emoji": "🏮", "title": "Power bank CCC (3C) & China flight checker",
         "desc": "3C mark rule, recalls, 100 Wh / 160 Wh and the 2027 IATA change."},
        {"url": f"{base}/en/guides/multi-port-gan-charger-140w-300w-guide", "emoji": "⚡", "title": "Multi-port GaN charger 140–300 W guide",
         "desc": "Chargers for the trip: printed PD output vs box watts."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 5) Thunderbolt 5 vs USB4 vs USB4 2.0 cable speed — v0.13.0
# ===========================================================================

def _tb5_facts(catalog: Catalog) -> dict[str, Any]:
    rows = _cable_rows(catalog)
    by_band = {b: [c for c in rows if c["band"] == b] for b in ("120", "80", "40", "048", "other", "none")}
    w240 = [c for c in rows if (c["max_power_w"] or 0) >= 240]
    ge80 = [c for c in rows if c["band"] in ("120", "80")]
    ten = [c for c in rows if (c["data_rate_gbps"] or 0) == 10]
    twenty = [c for c in rows if (c["data_rate_gbps"] or 0) == 20]

    def cheap(rs: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rs, key=lambda c: (c["sale_price_krw"], c["url_id"]))[0] if rs else None

    picks = {
        "cheap120": cheap(by_band["120"]), "cheap80": cheap(by_band["80"]),
        "cheap40_em": cheap([c for c in by_band["40"] if (c["max_power_w"] or 0) >= 240 and c["e_marker"] is True]),
        "cheap40": cheap(by_band["40"]),
        "cheap240_em": cheap([c for c in w240 if c["e_marker"] is True]),
    }
    return {"rows": rows, "by_band": by_band, "w240": w240, "ge80": ge80, "ten": ten, "twenty": twenty,
            "picks": picks, "total": len(rows)}


def _tb5_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    f = _tb5_facts(catalog)
    src = page["src"]
    b = f["by_band"]
    picks = f["picks"]

    key_points = [
        "<b>Thunderbolt 5</b> runs 80 Gbps both ways with <b>120 Gbps Bandwidth Boost</b> (up to 120 Gbps one direction, 40 Gbps the other) and supports up to 240 W USB PD 3.1 EPR.",
        "<b>USB4 2.0</b> runs 80 Gbps (optional 120 Gbps asymmetric); <b>USB4</b> and <b>Thunderbolt 4</b> run 40 Gbps.",
        f"<b>Catalog:</b> of {f['total']} measured cables, <b>{len(b['120'])}</b> print 120 Gbps, <b>{len(b['80'])}</b> print 80 Gbps, "
        f"<b>{len(b['40'])}</b> print 40 Gbps and <b>{len(b['048'])}</b> are USB 2.0-class {fmt_gbps(0.48)} charge cables; {len(b['none'])} print no data rate.",
        f"<b>{len(f['w240'])}</b> measured cables are rated 240 W. A data-rate label and a wattage label are separate seller fields — check both.",
        "Seller listing names are loose: “USB4 2.0”, “Thunderbolt 5 compatible” and “USB4 40 Gbps” do not always match the printed number. The table below uses the seller-printed data rate only.",
    ]

    blocks: list[dict[str, Any]] = []
    blocks.append({"type": "h2", "id": "standards", "text": "Standards compared: USB4, Thunderbolt 4, USB4 2.0, Thunderbolt 5"})
    std_rows = [
        ["USB4 (Gen 3×2)", "40 Gbps", "40 Gbps bidirectional; DisplayPort tunnel", "Cable rating up to 240 W", "40 Gbps class"],
        ["Thunderbolt 4", "40 Gbps", "40 Gbps; two 4K displays or one 8K, 32 Gbps PCIe", "Up to 100 W (earlier spec)", "40 Gbps class"],
        ["USB4 2.0", "80 Gbps", "80 Gbps bidirectional; optional 120 Gbps asymmetric mode", "Cable rating up to 240 W", "80 Gbps class"],
        ["Thunderbolt 5", "80 Gbps / 120 Gbps Bandwidth Boost", "80 Gbps both ways; up to 120 Gbps one way + 40 Gbps the other", "Up to 240 W EPR", "120 Gbps class"],
    ]
    blocks.append({"type": "table", "columns": ["Standard", "Max data rate", "Key trait", "Power", "Class label used here"], "rows": std_rows,
                   "note": "From USB-IF and Intel published specifications (2024–2026). Bandwidth Boost is negotiated between host, device and cable."})

    blocks.append({"type": "h2", "id": "catalog", "text": "What the 30 measured cables actually print"})
    band_rows = [
        ["120 Gbps class (Thunderbolt 5 / USB4 2.0)", str(len(b["120"]))],
        ["80 Gbps class (USB4 2.0)", str(len(b["80"]))],
        ["40 Gbps class (USB4 / Thunderbolt 4)", str(len(b["40"]))],
        ["20 Gbps", str(len(f["twenty"]))],
        ["10 Gbps", str(len(f["ten"]))],
        [f"USB 2.0-class {fmt_gbps(0.48)} charge cable", str(len(b["048"]))],
        ["Data rate not listed (unknown)", str(len(b["none"]))],
        ["Rated 240 W (any data rate)", str(len(f["w240"]))],
    ]
    blocks.append({"type": "table", "columns": ["Seller-printed data rate", "Cables"], "rows": band_rows,
                   "note": "A cable that does not print a data rate stays unknown — never assumed from the wattage."})

    def cable_table(rows: list[dict[str, Any]], cols, note: str) -> tuple[dict[str, Any], list[str]]:
        trows, mrows = [], []
        for c in sorted(rows, key=lambda x: (x["sale_price_krw"], x["url_id"])):
            trows.append([_product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])}</div>",
                          _e(c["data_rate_text"]), _e(c["max_power_text"]), _e(c["e_marker_text"]), _e(c["video_text"]),
                          _e(c["length_text"]), _price(c["sale_price_krw"]),
                          # v0.13.1 (G-36): no AliExpress keyword exists for 80/120 Gbps cables — no fallback link on rows
                          _buy_html(base, c["url_id"], src, False)])
            mrows.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['data_rate_text']} | {c['max_power_text']} | {c['e_marker_text']} | "
                         f"{c['video_text']} | {c['length_text']} | {_price(c['sale_price_krw'])} | {_buy_md(base, c['url_id'], src, False)} |")
        return {"type": "table", "columns": cols, "rows": trows, "note": note}, mrows

    blocks.append({"type": "h2", "id": "ge80", "text": f"All measured 80 Gbps and 120 Gbps cables ({len(f['ge80'])})"})
    tbl, md_ge80 = cable_table(f["ge80"], ["Cable", "Data rate", "Max power", "E-Marker", "Video out", "Length", "Price", "Buy"],
                               "Sorted by observed price. These are the only cables that can carry USB4 2.0 / Thunderbolt 5 high-speed modes.")
    blocks.append(tbl)

    blocks.append({"type": "h2", "id": "g40", "text": f"40 Gbps USB4 / Thunderbolt 4 class cables ({len(b['40'])})"})
    tbl2, md_g40 = cable_table(b["40"], ["Cable", "Data rate", "Max power", "E-Marker", "Video out", "Length", "Price", "Buy"],
                               "40 Gbps is enough for a USB4 / Thunderbolt 4 dock or 4K@60 Hz video; it does not reach the 80 / 120 Gbps modes.")
    blocks.append(tbl2)

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks by seller-printed data rate"})
    pick_defs = [
        ("Cheapest 120 Gbps class (Thunderbolt 5 / USB4 2.0)", picks["cheap120"], "data rate ≥ 120 Gbps"),
        ("Cheapest 80 Gbps class (USB4 2.0)", picks["cheap80"], "data rate ≥ 80 Gbps"),
        ("Cheapest 40 Gbps · 240 W · E-Marker listed", picks["cheap40_em"], "40 Gbps · 240 W · E-Marker"),
        ("Cheapest 40 Gbps class (any wattage)", picks["cheap40"], "data rate ≥ 40 Gbps"),
        ("Cheapest 240 W cable with E-Marker listed", picks["cheap240_em"], "240 W · E-Marker"),
    ]
    pick_rows, md_picks = [], []
    for label, c, rule in pick_defs:
        if not c:
            continue
        pick_rows.append([f"<b>{_e(label)}</b>", _product_link(base, c["url_id"], c["name_en"]) +
                          f"<div class=\"tiny muted\">{_e(c['url_id'])} · {_e(rule)}</div>",
                          _e(c["data_rate_text"]), _e(c["max_power_text"]), _e(c["e_marker_text"]), _e(c["length_text"]),
                          _price(c["sale_price_krw"]), _buy_html(base, c["url_id"], src, False)])
        md_picks.append((label, c, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Cable", "Data rate", "Max power", "E-Marker", "Length", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Stated rule: lowest observed sale price that prints the required rating (Compuzone, VAT included)."})

    blocks.append({"type": "h2", "id": "which", "text": "Which cable for which port (with prefilled checkers)"})
    c120, c80, c40 = picks.get("cheap120"), picks.get("cheap80"), picks.get("cheap40_em") or picks.get("cheap40")
    items = [
        "<b>Thunderbolt 5 port, 120 Gbps Bandwidth Boost or 80 Gbps dock</b> → an 80 or 120 Gbps class cable with 240 W EPR.",
        "<b>USB4 / Thunderbolt 4 dock or 4K@60 Hz monitor</b> → a 40 Gbps class cable with a video rating (8K@60 Hz / 4K@60 Hz).",
        "<b>Charging only (up to 240 W)</b> → any 240 W E-Marker cable; data speed is a separate rating.",
    ]
    if c120:
        items.append(f'<b>Check the cheapest 120 Gbps pick:</b> <a href="{base}/en/tools/usbc-epr-cable-checker?watts=240&amp;cable_id={c120["url_id"]}">EPR checker prefilled with {c120["url_id"]} →</a>')
    if c80:
        items.append(f'<b>Check the cheapest 80 Gbps pick:</b> <a href="{base}/en/tools/usbc-epr-cable-checker?watts=240&amp;cable_id={c80["url_id"]}">EPR checker prefilled with {c80["url_id"]} →</a>')
    if c40:
        items.append(f'<b>Check the cheapest 40 Gbps pick:</b> <a href="{base}/en/tools/usbc-epr-cable-checker?watts=240&amp;cable_id={c40["url_id"]}">EPR checker prefilled with {c40["url_id"]} →</a>')
    items.append(f'<b>Dock bandwidth check:</b> <a href="{base}/en/tools/macbook-dual-4k60-dock-checker?platform=macos&amp;connection=thunderbolt&amp;d1=4k60&amp;d2=4k60">dual 4K@60 Hz dock &amp; MST checker (macOS · Thunderbolt) →</a>')
    blocks.append({"type": "ul", "items": items})

    faq = [
        {"q": "Is Thunderbolt 5 the same as USB4 2.0?",
         "a": ("They share the 80 Gbps physical rate, but Thunderbolt 5 is the Intel-certified specification with 80 Gbps bidirectional, "
               "120 Gbps Bandwidth Boost (up to 120 Gbps one way, 40 Gbps the other) and up to 240 W EPR. USB4 2.0 is the USB-IF name for "
               "80 Gbps (optional 120 Gbps asymmetric). A cable seller listing may say “Thunderbolt 5 compatible” — read the printed Gbps.")},
        {"q": "Do I need a 120 Gbps cable for a Thunderbolt 5 port?",
         "a": ("Only if you want the 80 / 120 Gbps data modes. A 40 Gbps cable still works for charging (up to its wattage) and 4K@60 Hz video, "
               "but it caps the link at 40 Gbps.")},
        {"q": "What is 120 Gbps Bandwidth Boost?",
         "a": ("Thunderbolt 5 normally runs 80 Gbps in both directions. Bandwidth Boost reallocates the link to up to 120 Gbps one direction "
               "and 40 Gbps the other for a high-bandwidth display or storage workload. The host, device and cable all have to support it.")},
        {"q": "Does Thunderbolt 5 support 240 W charging?",
         "a": ("Yes — Thunderbolt 5 allows up to 240 W USB PD 3.1 EPR. Charging above 100 W also needs a 240 W E-Marker cable and a 240 W charger; "
               "a 100 W cable caps the charge at 100 W.")},
        {"q": "How many measured cables print 80 Gbps or 120 Gbps?",
         "a": (f"{len(b['120']) + len(b['80'])} of {f['total']}: {len(b['120'])} print 120 Gbps and {len(b['80'])} print 80 Gbps. "
               f"{len(b['40'])} print 40 Gbps, {len(b['048'])} are USB 2.0-class {fmt_gbps(0.48)} charge cables and {len(b['none'])} print no data rate.")},
        {"q": "Is a USB4 2.0 cable backwards compatible with USB-C and USB4?",
         "a": ("Yes. The cable negotiates down to the highest rate both ends support — a 120 Gbps class cable works for 40 Gbps USB4, "
               "Thunderbolt 4 and ordinary USB-C charging.")},
    ]

    md: list[str] = []
    md.append("## Standards compared")
    md.append("")
    md.append("| Standard | Max data rate | Key trait | Power | Class label used here |")
    md.append("|---|---|---|---|---|")
    for r in std_rows:
        md.append("| " + " | ".join(_md_esc(x) for x in r) + " |")
    md.append("")
    md.append("## What the 30 measured cables actually print")
    md.append("")
    md.append("| Seller-printed data rate | Cables |")
    md.append("|---|---:|")
    for r in band_rows:
        md.append(f"| {_md_esc(r[0])} | {r[1]} |")
    md.append("")
    md.append(f"## All measured 80 Gbps and 120 Gbps cables ({len(f['ge80'])})")
    md.append("")
    md.append("| url_id | cable | data rate | max power | E-Marker | video out | length | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---|---|---:|---|")
    md.extend(md_ge80)
    md.append("")
    md.append(f"## 40 Gbps USB4 / Thunderbolt 4 class cables ({len(b['40'])})")
    md.append("")
    md.append("| url_id | cable | data rate | max power | E-Marker | video out | length | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---|---|---:|---|")
    md.extend(md_g40)
    md.append("")
    md.append("## Value picks by seller-printed data rate")
    md.append("")
    md.append("| Pick | url_id | cable | data rate | max power | E-Marker | length | price | buy |")
    md.append("|---|---|---|---|---|---|---|---:|---|")
    for label, c, rule in md_picks:
        md.append(f"| {_md_esc(label)} | {c['url_id']} | {_md_esc(c['name_en'])} | {c['data_rate_text']} | {c['max_power_text']} | "
                  f"{c['e_marker_text']} | {c['length_text']} | {_price(c['sale_price_krw'])} | {_buy_md(base, c['url_id'], src, bool(c['ali_key']))} |")
    md.append("")
    md.append("## Checker prefills")
    md.append("")
    if c120:
        md.append(f"- {base}/en/tools/usbc-epr-cable-checker?watts=240&cable_id={c120['url_id']}")
    if c80:
        md.append(f"- {base}/en/tools/usbc-epr-cable-checker?watts=240&cable_id={c80['url_id']}")
    if c40:
        md.append(f"- {base}/en/tools/usbc-epr-cable-checker?watts=240&cable_id={c40['url_id']}")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": c["name_en"], "url_id": c["url_id"]} for c in (c120, c80, c40) if c]
    related = [
        {"url": f"{base}/en/guides/best-240w-usb-c-cable-epr-vs-100w", "emoji": "🔌", "title": "240 W vs 100 W USB-C cable guide",
         "desc": "PD 3.1 EPR tiers, the E-Marker rule and all 19 measured 240 W cables."},
        {"url": f"{base}/en/tools/usbc-epr-cable-checker", "emoji": "🔌", "title": "USB-C PD 3.1 EPR & E-Marker checker",
         "desc": "Enter wattage and a measured cable: tier, E-Marker and bottleneck."},
        {"url": f"{base}/en/tools/macbook-dual-4k60-dock-checker", "emoji": "🖥️", "title": "Dual 4K@60 Hz dock & MST checker",
         "desc": "Does the dock and cable bandwidth cover your displays?"},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 6) Barebone mini PC traps — v0.13.0
# ===========================================================================

def _os_en(value: Any) -> str:
    s = str(value or "")
    if "FreeDOS" in s or "미포함" in s or not s:
        return "FreeDOS (no OS)"
    return s


def _minipc_rows(catalog: Catalog) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in catalog.by_category.get("mini-pc", []):
        sp = p["specs"]
        fl = p["flags"]
        out.append({
            "url_id": url_id(p), "name_en": en_product_label(p), "cpu": sp.get("cpu_model") or sp.get("cpu_family") or "not listed",
            "ram_gb": sp.get("ram_gb"), "storage_gb": sp.get("storage_gb"), "os": _os_en(sp.get("os")),
            "os_included": bool(sp.get("os_included")), "barebone": bool(sp.get("barebone") or fl.get("barebone")),
            "has_options": bool(fl.get("has_options")), "has_benefit_price": bool(fl.get("has_benefit_price")),
            "sale_price_krw": p["prices"]["sale_price_krw"],
            "ram_text": (f"{sp['ram_gb']} GB" if sp.get("ram_gb") else "not included"),
            "storage_text": (f"{sp['storage_gb']} GB" if sp.get("storage_gb") else "not included"),
            "state": "Barebone" if (sp.get("barebone") or fl.get("barebone")) else ("Complete (Windows)" if sp.get("os_included") else "RAM/SSD kit, no OS"),
        })
    out.sort(key=lambda r: (r["sale_price_krw"], r["url_id"]))
    return out


def _minipc_facts(catalog: Catalog) -> dict[str, Any]:
    rows = _minipc_rows(catalog)
    bare = [r for r in rows if r["state"] == "Barebone"]
    kit = [r for r in rows if r["state"] == "RAM/SSD kit, no OS"]
    complete = [r for r in rows if r["state"] == "Complete (Windows)"]
    ge16 = [r for r in complete if (r["ram_gb"] or 0) >= 16 and (r["storage_gb"] or 0) >= 500]
    picks = {
        "cheap_bare": sorted(bare, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if bare else None,
        "cheap_complete": sorted(complete, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if complete else None,
        "cheap_16_500": sorted(ge16, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if ge16 else None,
        "cheap_kit": sorted(kit, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if kit else None,
    }
    return {"rows": rows, "bare": bare, "kit": kit, "complete": complete, "picks": picks, "total": len(rows),
            "n_bare": len(bare), "n_kit": len(kit), "n_complete": len(complete),
            "n_options": sum(1 for r in rows if r["has_options"]), "n_benefit": sum(1 for r in rows if r["has_benefit_price"])}


def _minipc_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    f = _minipc_facts(catalog)
    src = page["src"]
    picks, rows = f["picks"], f["rows"]

    key_points = [
        f"<b>{f['n_bare']} of {f['total']} measured mini PCs are barebone</b> — no RAM (SO-DIMM), no SSD and no OS (FreeDOS). The price is the chassis, board and CPU only.",
        f"<b>{f['n_kit']} is a RAM/SSD kit without an OS</b>, and <b>{f['n_complete']} are complete</b> with RAM, SSD and Windows Pre-installed.",
        f"<b>{f['n_options']}</b> measured mini PCs list add/replace options and <b>{f['n_benefit']}</b> list a conditional benefit price — the trap here is what is missing, not an option subtotal.",
        "AI Mall does not sell or price RAM, SSDs or Windows licences — those costs are <b>not listed</b> and never estimated. Compare only the measured mini PC price and what it includes.",
    ]

    blocks: list[dict[str, Any]] = []
    blocks.append({"type": "h2", "id": "traps", "text": "Three mini PC price traps"})
    trap_rows = [
        ["<b>Barebone</b>", "RAM (SO-DIMM), SSD (M.2) and Windows", "Flag <code>barebone</code>; RAM/SSD fields are null → “not included”",
         f"{f['n_bare']} of {f['total']} measured"],
        ["<b>FreeDOS / no OS</b>", "Windows licence and installation", "<code>os_included = false</code>; OS field prints FreeDOS",
         f"{f['n_bare'] + f['n_kit']} of {f['total']} measured"],
        ["<b>RAM/SSD kit, no OS</b>", "Windows licence only", "RAM/SSD filled, <code>os_included = false</code>", f"{f['n_kit']} of {f['total']} measured"],
        ["<b>Add / replace options, benefit price</b>", "Option subtotal or a member/coupon condition", "Read options and flag <code>has_benefit_price</code>",
         f"options {f['n_options']} · benefit price {f['n_benefit']}"],
    ]
    blocks.append({"type": "table", "columns": ["Trap", "What the low price leaves out", "How to spot it", "In this catalog"], "rows": trap_rows,
                   "note": "A barebone price cannot be compared with a complete Windows mini PC price without adding RAM, SSD and a licence — which AI Mall does not estimate."})

    blocks.append({"type": "h2", "id": "all", "text": f"All {f['total']} measured mini PCs — what is in the box"})
    all_rows, md_all = [], []
    for r in rows:
        all_rows.append([
            _product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
            _e(r["cpu"]), _e(r["ram_text"]), _e(r["storage_text"]), _e(r["os"]),
            f'<span class="badge {"bad" if r["state"] == "Barebone" else ("warn" if r["state"] == "RAM/SSD kit, no OS" else "ok")}">{_e(r["state"])}</span>',
            _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, False),
        ])
        md_all.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {_md_esc(r['cpu'])} | {r['ram_text']} | {r['storage_text']} | {r['os']} | {r['state']} | "
                      f"{_price(r['sale_price_krw'])} | {_buy_md(base, r['url_id'], src, False)} |")
    blocks.append({"type": "table", "columns": ["Mini PC", "CPU", "RAM", "Storage", "OS", "State", "Price", "Buy"],
                   "rows": all_rows,
                   "note": "Sorted by observed sale price. “not included” is a real null (barebone) — never a zero. Windows licence cost is not in the catalog."})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "barebone", "text": f"Barebone models ({f['n_bare']}) — add RAM, SSD and an OS"})
    b_rows, md_b = [], []
    for r in f["bare"]:
        b_rows.append([_product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
                       _e(r["cpu"]), _price(r["sale_price_krw"]),
                       f'<a href="{base}/verify?product_id={r["url_id"]}">Open the option-trap verifier →</a>',
                       _buy_html(base, r["url_id"], src, False)])
        md_b.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {_md_esc(r['cpu'])} | {_price(r['sale_price_krw'])} | {base}/verify?product_id={r['url_id']} |")
    blocks.append({"type": "table", "columns": ["Barebone mini PC", "CPU", "Price (chassis + board + CPU)", "Verify", "Buy"], "rows": b_rows,
                   "note": "What to add: SO-DIMM RAM, an M.2 SSD and a Windows licence (none measured here → not listed, not estimated)."})

    blocks.append({"type": "h2", "id": "complete", "text": f"Complete models — RAM, SSD and Windows included ({f['n_complete']})"})
    c_rows, md_c = [], []
    for r in f["complete"]:
        c_rows.append([_product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
                       _e(r["cpu"]), _e(r["ram_text"]), _e(r["storage_text"]), _e(r["os"]), _price(r["sale_price_krw"]),
                       _buy_html(base, r["url_id"], src, False)])
        md_c.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {_md_esc(r['cpu'])} | {r['ram_text']} | {r['storage_text']} | {r['os']} | {_price(r['sale_price_krw'])} |")
    blocks.append({"type": "table", "columns": ["Mini PC", "CPU", "RAM", "Storage", "OS", "Price", "Buy"], "rows": c_rows})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks (by stated rule)"})
    pick_defs = [
        ("Cheapest barebone (chassis + CPU only)", picks["cheap_bare"], "lowest price among barebone"),
        ("Cheapest RAM/SSD kit without an OS", picks["cheap_kit"], "lowest price among RAM/SSD kits with FreeDOS"),
        ("Cheapest complete mini PC (RAM + SSD + Windows)", picks["cheap_complete"], "lowest price among complete models"),
        ("Cheapest complete with 16 GB RAM and 500 GB+ SSD", picks["cheap_16_500"], "RAM ≥ 16 GB · SSD ≥ 500 GB · Windows"),
    ]
    pick_rows, md_picks = [], []
    for label, r, rule in pick_defs:
        if not r:
            continue
        pick_rows.append([f"<b>{_e(label)}</b>", _product_link(base, r["url_id"], r["name_en"]) +
                          f"<div class=\"tiny muted\">{_e(r['url_id'])} · {_e(rule)}</div>",
                          _e(r["cpu"]), _e(r["ram_text"]), _e(r["storage_text"]), _e(r["os"]), _price(r["sale_price_krw"]),
                          _buy_html(base, r["url_id"], src, False)])
        md_picks.append((label, r, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Mini PC", "CPU", "RAM", "Storage", "OS", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Stated rule: lowest observed sale price in the stated group (Compuzone, VAT included); no review scores."})

    blocks.append({"type": "h2", "id": "check", "text": "Check before you pay for a mini PC"})
    items = [
        "<b>Read the state column first.</b> Barebone = nothing to boot with; RAM/SSD kit = still needs Windows; complete = ready.",
        "<b>Compare like with like.</b> A barebone price plus RAM, SSD and a Windows licence is not on this page — AI Mall does not estimate those.",
        f"<b>Open the option-trap verifier</b> on any product page for the true total cost: <a href=\"{base}/verify?product_id={rows[0]['url_id']}\">example (cheapest model) →</a>" if rows else "",
        f"<b>Ports and displays:</b> check HDMI / USB-C on the <a href=\"{base}/en/tools/usbc-no-display-troubleshooter\">USB-C monitor no-signal troubleshooter</a> · "
        f"<a href=\"{base}/en/tools/macbook-dual-4k60-dock-checker\">dual 4K@60 Hz dock checker</a>.",
    ]
    blocks.append({"type": "ul", "items": [x for x in items if x]})

    faq = [
        {"q": "What does barebone mean on a mini PC?",
         "a": ("Barebone means the box contains the chassis, mainboard, CPU and cooling only — no RAM, no SSD and no operating system (FreeDOS). "
               "You must add a SO-DIMM RAM module, an M.2 SSD and a Windows or Linux install before it boots.")},
        {"q": "How many of the measured mini PCs are barebone?",
         "a": (f"{f['n_bare']} of {f['total']} measured mini PCs are barebone; {f['n_kit']} is a RAM/SSD kit without an OS; and {f['n_complete']} are "
               "complete with RAM, SSD and Windows included.")},
        {"q": "Is a FreeDOS mini PC the same as barebone?",
         "a": ("No. FreeDOS (no OS) has RAM and an SSD but no Windows licence. Barebone has none of the three: no RAM, no SSD, no OS. "
               "Both need something added before normal use.")},
        {"q": "How much should I add for RAM, SSD and Windows?",
         "a": ("AI Mall does not price parts or licences: RAM, SSD and Windows costs are not in the measured catalog and are never estimated. "
               "Compare the measured mini PC price and what it includes; check the part and licence price at the seller.")},
        {"q": "Which complete mini PC is the best value in this catalog?",
         "a": ((f"By the stated rule (lowest observed price among complete models with RAM, SSD and Windows), the cheapest is "
                f"{picks['cheap_complete']['name_en']} at {_price(picks['cheap_complete']['sale_price_krw'])}, and the cheapest with 16 GB RAM and "
                f"500 GB+ SSD is {picks['cheap_16_500']['name_en']} at {_price(picks['cheap_16_500']['sale_price_krw'])}.") if picks.get("cheap_complete") else "")},
    ]

    md: list[str] = []
    md.append("## Three mini PC price traps")
    md.append("")
    md.append("| Trap | What the low price leaves out | How to spot it | In this catalog |")
    md.append("|---|---|---|---|")
    for r in trap_rows:
        md.append("| " + " | ".join(_md_esc(x.replace('<b>', '').replace('</b>', '').replace('<code>', '').replace('</code>', '')) for x in r) + " |")
    md.append("")
    md.append(f"## All {f['total']} measured mini PCs — what is in the box")
    md.append("")
    md.append("| url_id | mini PC | CPU | RAM | storage | OS | state | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---|---|---:|---|")
    md.extend(md_all)
    md.append("")
    md.append(f"## Barebone models ({f['n_bare']})")
    md.append("")
    md.append("| url_id | barebone mini PC | CPU | price | verify |")
    md.append("|---|---|---|---:|---|")
    md.extend(md_b)
    md.append("")
    md.append(f"## Complete models — RAM, SSD and Windows included ({f['n_complete']})")
    md.append("")
    md.append("| url_id | mini PC | CPU | RAM | storage | OS | price |")
    md.append("|---|---|---|---|---|---|---:|")
    md.extend(md_c)
    md.append("")
    md.append("## Value picks")
    md.append("")
    md.append("| Pick | url_id | mini PC | CPU | RAM | storage | OS | price |")
    md.append("|---|---|---|---|---|---|---|---:|")
    for label, r, rule in md_picks:
        md.append(f"| {_md_esc(label)} | {r['url_id']} | {_md_esc(r['name_en'])} | {_md_esc(r['cpu'])} | {r['ram_text']} | {r['storage_text']} | {r['os']} | {_price(r['sale_price_krw'])} |")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": r["name_en"], "url_id": r["url_id"]} for r in (picks.get("cheap_complete"), picks.get("cheap_16_500"), picks.get("cheap_bare")) if r]
    related = [
        {"url": f"{base}/verify", "emoji": "💰", "title": "Option-trap & true total cost verifier",
         "desc": "FreeDOS, barebone, options and shipping recalculated (Korean page)."},
        {"url": f"{base}/en/tools/usbc-no-display-troubleshooter", "emoji": "🖥️", "title": "USB-C monitor no-signal troubleshooter",
         "desc": "Check laptop/monitor USB-C ports, cable video rating and hub limits."},
        {"url": f"{base}/en/tools/macbook-dual-4k60-dock-checker", "emoji": "🖥️", "title": "Dual 4K@60 Hz dock & MST checker",
         "desc": "Hubs and cables for two 4K@60 Hz monitors on a mini PC or laptop."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 7) 4K USB-C PD monitor for a laptop — v0.13.0
# ===========================================================================

def _monitor_rows(catalog: Catalog) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in catalog.by_category.get("monitor", []):
        sp = p["specs"]
        out.append({
            "url_id": url_id(p), "name_en": en_product_label(p), "inch": sp.get("screen_inch"), "resolution": sp.get("resolution") or "not listed",
            "is_4k": sp.get("resolution") == "3840x2160", "panel": sp.get("panel") or "not listed", "refresh_hz": sp.get("refresh_hz"),
            "usb_c": bool(sp.get("usb_c")), "pd_w": sp.get("usb_c_pd_w"), "hdmi": sp.get("hdmi_ports"), "dp": sp.get("dp_ports"),
            "sale_price_krw": p["prices"]["sale_price_krw"],
            "inch_text": fmt_unit(sp.get("screen_inch"), "in") if sp.get("screen_inch") is not None else "not listed",
            "refresh_text": fmt_hz(sp.get("refresh_hz")) if sp.get("refresh_hz") is not None else "not listed",
            "pd_text": fmt_w(sp.get("usb_c_pd_w")) if sp.get("usb_c_pd_w") is not None else "not listed",
        })
    out.sort(key=lambda r: (r["sale_price_krw"], r["url_id"]))
    return out


def _monitor_facts(catalog: Catalog) -> dict[str, Any]:
    rows = _monitor_rows(catalog)
    r4k = [r for r in rows if r["is_4k"]]
    usbc = [r for r in rows if r["usb_c"]]
    r4k_usbc = [r for r in r4k if r["usb_c"]]
    r4k_pd = [r for r in r4k if r["usb_c"] and r["pd_w"] is not None]
    other_usbc = [r for r in usbc if not r["is_4k"]]

    def cheap(rs: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rs, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if rs else None

    picks = {
        "cheap_4k": cheap(r4k), "cheap_4k_usbc": cheap(r4k_usbc),
        "cheap_4k_pd65": cheap([r for r in r4k_pd if (r["pd_w"] or 0) >= 65]),
        "cheap_4k_pd90": cheap([r for r in r4k_pd if (r["pd_w"] or 0) >= 90]),
        "cheap_4k_pd": cheap(r4k_pd),
    }
    return {"rows": rows, "r4k": r4k, "usbc": usbc, "r4k_usbc": r4k_usbc, "r4k_pd": r4k_pd, "other_usbc": other_usbc,
            "picks": picks, "total": len(rows), "n4k": len(r4k), "n_usbc": len(usbc), "n_4k_usbc": len(r4k_usbc), "n_4k_pd": len(r4k_pd)}


def _monitor_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    f = _monitor_facts(catalog)
    src = page["src"]
    picks, r4k = f["picks"], f["r4k"]
    prof = _profiles()
    mba, mbp, ub, gb = prof["macbook-air"], prof["macbook-pro-14"], prof["ultrabook"], prof["galaxybook"]
    bw4k60 = display_bandwidth_gbps(3840, 2160, 60)
    bw4k100 = display_bandwidth_gbps(3840, 2160, 100)
    d14 = DP_LINKS[VIDEO["assumed_link"]]

    key_points = [
        f"<b>4K@60 Hz needs about {fmt_gbps(bw4k60)} of video data</b> (8-bit 4:4:4); 4K@100 Hz needs about {fmt_gbps(bw4k100)}. "
        f"DisplayPort 1.4 HBR3 over USB-C carries {fmt_gbps(d14['data_gbps'])} — enough for one 4K@60 Hz screen with room to spare.",
        f"<b>Of the {f['n4k']} measured 4K monitors, {f['n_4k_usbc']} list USB-C and {f['n_4k_pd']} print a USB-C PD output</b> "
        f"(15 W, 65 W, 65 W, 90 W). The other {f['n_4k_usbc'] - f['n_4k_pd']} list USB-C but not the PD wattage → unverified.",
        f"<b>Charging a laptop needs the printed PD wattage to cover the laptop</b>: MacBook Air {fmt_w(mba['required_w'])}–{fmt_w(mba['max_w'])} · "
        f"MacBook Pro 14 {fmt_w(mbp['max_w'])} · Galaxy Book {fmt_w(gb['max_w'])}. A 15 W USB-C port will not charge a laptop; 65 W covers a MacBook Air on paper.",
        "The USB-C cable and the monitor’s USB-C input must carry video (DisplayPort Alt Mode) — a USB 2.0-class charge cable cannot.",
    ]

    blocks: list[dict[str, Any]] = []
    blocks.append({"type": "h2", "id": "requirements", "text": "What a 4K USB-C PD monitor has to do for a laptop"})
    req_rows = [
        ["Video bandwidth", f"4K@60 Hz ≈ {fmt_gbps(bw4k60)} · 4K@100 Hz ≈ {fmt_gbps(bw4k100)}", f"DisplayPort 1.4 HBR3 over USB-C = {fmt_gbps(d14['data_gbps'])}",
         "One 4K@60 Hz screen fits DP 1.4 HBR3 with headroom"],
        ["USB-C port", "DisplayPort Alt Mode + USB-C PD", "Version not printed by most sellers → check the seller page", "A USB-C port that only lists 15 W PD is not a laptop charger"],
        ["PD output (W)", f"MacBook Air {fmt_w(mba['required_w'])}–{fmt_w(mba['max_w'])} · MacBook Pro 14 {fmt_w(mbp['max_w'])}",
         "Printed usb_c_pd_w: 15 W · 65 W · 90 W in this catalog", "A 65 W port covers a MacBook Air; a MacBook Pro 14 needs 96 W"],
        ["Cable", "USB-C with a video rating (4K@60 Hz / 8K)", "USB 2.0-class 0.48 Gbps cables cannot carry video",
         f'<a href="{base}/en/tools/usbc-no-display-troubleshooter">No-signal troubleshooter →</a>'],
    ]
    blocks.append({"type": "table", "columns": ["Requirement", "What is needed", "What the catalog prints", "Note"], "rows": req_rows,
                   "note": "Bandwidth = display_bandwidth_gbps() in ssot.py (8-bit 4:4:4 plus ~5% timing overhead); laptop values are reference profiles, not per-model ratings."})

    blocks.append({"type": "h2", "id": "charging", "text": "Can the monitor charge the laptop? Printed PD output vs laptop profile"})
    pd_cols = [15, 65, 90]
    ch_rows = []
    for p in (mba, mbp, ub, gb):
        row = [f"<b>{_e(p['name'])}</b>", _e(fmt_w(p["required_w"])), _e(fmt_w(p["max_w"]))]
        for w in pd_cols:
            if w >= p["max_w"]:
                row.append(f"<span class=\"badge ok\">Covers rated max ({w} W)</span>")
            elif w >= p["required_w"]:
                row.append(f"<span class=\"badge warn\">Charges — below rated max ({w} W)</span>")
            else:
                row.append(f"<span class=\"badge bad\">Too low ({w} W)</span>")
        ch_rows.append(row)
    blocks.append({"type": "table", "columns": ["Laptop profile (reference)", "Minimum", "Rated max", "A 15 W USB-C port", "A 65 W port", "A 90 W port"],
                   "rows": ch_rows,
                   "note": "“Covers rated max” means the printed monitor PD output is at least the laptop profile’s rated maximum; the monitor also uses part of the link for USB data."})

    blocks.append({"type": "h2", "id": "measured", "text": f"Measured 4K monitors with USB-C ({f['n_4k_usbc']} of {f['n4k']} 4K monitors)"})
    m_rows, md_m = [], []
    for r in sorted(f["r4k_usbc"], key=lambda x: (x["sale_price_krw"], x["url_id"])):
        m_rows.append([_product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
                       _e(r["inch_text"]), _e(r["panel"]), _e(r["refresh_text"]),
                       ("Yes" if r["usb_c"] else "No"), (f"<b>{_e(r['pd_text'])}</b>" if r["pd_w"] is not None else "not listed"),
                       (str(r["hdmi"]) if r["hdmi"] is not None else "not listed"), (str(r["dp"]) if r["dp"] is not None else "not listed"),
                       _price(r["sale_price_krw"]), _buy_html(base, r["url_id"], src, False)])
        md_m.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['inch_text']} | {r['panel']} | {r['refresh_text']} | yes | {r['pd_text']} | "
                    f"{r['hdmi'] if r['hdmi'] is not None else 'not listed'} | {r['dp'] if r['dp'] is not None else 'not listed'} | {_price(r['sale_price_krw'])} | {_buy_md(base, r['url_id'], src, False)} |")
    blocks.append({"type": "table", "columns": ["Monitor", "Size", "Panel", "Refresh", "USB-C", "PD output (printed)", "HDMI", "DP", "Price", "Buy"],
                   "rows": m_rows,
                   "note": "Sorted by observed price. “not listed” is a seller-unprinted value — never estimated."})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "other", "text": f"USB-C monitors that are not 4K ({len(f['other_usbc'])})"})
    o_rows, md_o = [], []
    for r in f["other_usbc"]:
        o_rows.append([_product_link(base, r["url_id"], r["name_en"]) + f"<div class=\"tiny muted\">{_e(r['url_id'])}</div>",
                       _e(r["inch_text"]), _e(r["resolution"]), _e(r["refresh_text"]), _e(r["pd_text"]), _price(r["sale_price_krw"]),
                       _buy_html(base, r["url_id"], src, False)])
        md_o.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['resolution']} | {r['refresh_text']} | {r['pd_text']} | {_price(r['sale_price_krw'])} |")
    blocks.append({"type": "table", "columns": ["Monitor", "Size", "Resolution", "Refresh", "PD output", "Price", "Buy"], "rows": o_rows})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks (printed specs only)"})
    pick_defs = [
        ("Cheapest 4K monitor overall", picks["cheap_4k"], "4K resolution"),
        ("Cheapest 4K with a USB-C port (PD not listed)", picks["cheap_4k_usbc"], "4K · USB-C"),
        ("Cheapest 4K with printed PD ≥ 65 W", picks["cheap_4k_pd65"], "4K · USB-C PD ≥ 65 W"),
        ("Cheapest 4K with printed PD ≥ 90 W", picks["cheap_4k_pd90"], "4K · USB-C PD ≥ 90 W"),
    ]
    pick_rows, md_picks = [], []
    for label, r, rule in pick_defs:
        if not r:
            continue
        pick_rows.append([f"<b>{_e(label)}</b>", _product_link(base, r["url_id"], r["name_en"]) +
                          f"<div class=\"tiny muted\">{_e(r['url_id'])} · {_e(rule)}</div>",
                          _e(r["resolution"]), _e(r["refresh_text"]),
                          ("Yes" if r["usb_c"] else "No"), _e(r["pd_text"]), _price(r["sale_price_krw"]),
                          _buy_html(base, r["url_id"], src, False)])
        md_picks.append((label, r, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Monitor", "Resolution", "Refresh", "USB-C", "PD output", "Price", "Buy"],
                   "rows": pick_rows,
                   "note": "Stated rule: lowest observed sale price that meets the rule (Compuzone, VAT included); no review scores."})

    pd90 = picks.get("cheap_4k_pd90") or picks.get("cheap_4k_pd") or picks.get("cheap_4k_usbc")
    blocks.append({"type": "h2", "id": "check", "text": "Check before you buy (prefilled tools)"})
    items = [
        f'<b>Dock / direct connection bandwidth:</b> <a href="{base}/en/tools/macbook-dual-4k60-dock-checker?platform=macos&amp;connection=usb-c-dp-alt&amp;d1=4k60&amp;d2=none">dual 4K@60 Hz checker (one 4K@60 Hz display) →</a>',
        f'<b>No signal on the monitor:</b> <a href="{base}/en/tools/usbc-no-display-troubleshooter">USB-C monitor no-signal troubleshooter →</a>',
    ]
    if pd90:
        items.append(f'<b>Check the cable for the {pd90["name_en"]} ({pd90["pd_text"]} PD):</b> '
                     f'<a href="{base}/en/tools/usbc-epr-cable-checker?watts={int(pd90["pd_w"] or 65)}&amp;device=macbook-air">EPR &amp; E-Marker checker prefilled →</a>')
    items.append(f'<b>Charging solver (laptop × charger × cable):</b> <a href="{base}/en/solve?device=macbook-air">USB-C PD solver →</a>')
    blocks.append({"type": "ul", "items": items})

    faq = [
        {"q": "Can a 4K USB-C monitor charge a laptop through the same cable?",
         "a": ("Yes, if the monitor lists a USB-C PD output high enough for the laptop. Of the "
               f"{f['n4k']} measured 4K monitors, {f['n_4k_usbc']} list USB-C and {f['n_4k_pd']} print a PD output (15 W, 65 W, 65 W, 90 W). "
               f"A MacBook Air ({fmt_w(mba['max_w'])} rated max) is covered by 65 W or 90 W on paper; a MacBook Pro 14 ({fmt_w(mbp['max_w'])}) needs 90 W+")},
        {"q": "Is 65 W USB-C PD enough for a MacBook Air?",
         "a": (f"The MacBook Air profile is {fmt_w(mba['required_w'])} minimum and {fmt_w(mba['max_w'])} rated maximum. A monitor that prints 65 W USB-C PD "
               "covers the profile’s rated maximum on paper; the monitor also uses part of the link for USB data and its own ports.")},
        {"q": "What bandwidth does a 4K@60 Hz monitor need over USB-C?",
         "a": (f"About {fmt_gbps(bw4k60)} for 4K@60 Hz at 8-bit 4:4:4 (and about {fmt_gbps(bw4k100)} for 4K@100 Hz). DisplayPort 1.4 HBR3 over USB-C "
               f"carries {fmt_gbps(d14['data_gbps'])}, so one 4K@60 Hz screen fits; two need MST and a laptop that supports it.")},
        {"q": "Why does my USB-C monitor show no signal?",
         "a": ("Check the cable first: a USB 2.0-class 0.48 Gbps charge cable cannot carry video. Then check the laptop’s USB-C port supports "
               "DisplayPort Alt Mode and the monitor’s USB-C input. The no-signal troubleshooter walks through the 8 checks.")},
        {"q": "Are monitor prices and PD wattages verified?",
         "a": ("Prices and specs are taken from public Compuzone product pages at the observed timestamp and are seller-printed values only. "
               "A monitor that does not print a PD wattage stays “not listed” (unverified) — never estimated.")},
    ]

    md: list[str] = []
    md.append("## What a 4K USB-C PD monitor has to do for a laptop")
    md.append("")
    md.append("| Requirement | What is needed | What the catalog prints | Note |")
    md.append("|---|---|---|---|")
    for r in req_rows:
        md.append("| " + " | ".join(_md_esc(re.sub(r"<[^>]+>", "", str(x))).strip() for x in r) + " |")
    md.append("")
    md.append("## Printed PD output vs laptop profile")
    md.append("")
    md.append("| Laptop profile | Minimum | Rated max | 15 W | 65 W | 90 W |")
    md.append("|---|---:|---:|---|---|---|")
    for p in (mba, mbp, ub, gb):
        cells = []
        for w in pd_cols:
            cells.append("Covers rated max" if w >= p["max_w"] else ("Charges — below rated max" if w >= p["required_w"] else "Too low"))
        md.append(f"| {p['name']} | {fmt_w(p['required_w'])} | {fmt_w(p['max_w'])} | " + " | ".join(cells) + " |")
    md.append("")
    md.append(f"## Measured 4K monitors with USB-C ({f['n_4k_usbc']} of {f['n4k']})")
    md.append("")
    md.append("| url_id | monitor | size | panel | refresh | USB-C | PD output | HDMI | DP | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---|---|---|---|---|---:|---:|---:|---|")
    md.extend(md_m)
    md.append("")
    md.append(f"## USB-C monitors that are not 4K ({len(f['other_usbc'])})")
    md.append("")
    md.append("| url_id | monitor | resolution | refresh | PD output | price |")
    md.append("|---|---|---|---|---|---:|")
    md.extend(md_o)
    md.append("")
    md.append("## Value picks")
    md.append("")
    md.append("| Pick | url_id | monitor | resolution | refresh | USB-C | PD output | price |")
    md.append("|---|---|---|---|---|---|---|---:|")
    for label, r, rule in md_picks:
        md.append(f"| {_md_esc(label)} | {r['url_id']} | {_md_esc(r['name_en'])} | {r['resolution']} | {r['refresh_text']} | {'yes' if r['usb_c'] else 'no'} | "
                  f"{r['pd_text']} | {_price(r['sale_price_krw'])} |")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": r["name_en"], "url_id": r["url_id"]} for r in (picks.get("cheap_4k_pd90"), picks.get("cheap_4k_pd65"), picks.get("cheap_4k_usbc")) if r]
    related = [
        {"url": f"{base}/en/tools/usbc-no-display-troubleshooter", "emoji": "🖥️", "title": "USB-C monitor no-signal troubleshooter",
         "desc": "Cable video rating, monitor USB-C input, hub limits, 8 steps."},
        {"url": f"{base}/en/tools/macbook-dual-4k60-dock-checker", "emoji": "🖥️", "title": "Dual 4K@60 Hz dock & MST checker",
         "desc": "Bandwidth, MST on macOS and hub ratings for 4K@60 Hz screens."},
        {"url": f"{base}/en/guides/dual-4k-60hz-usb-c-dock-for-laptop", "emoji": "🖥️", "title": "Dual 4K@60 Hz USB-C dock guide",
         "desc": "Two 4K@60 Hz screens, macOS MST and 100 W PD input docks."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# 8) Samsung 45 W Super Fast Charging (PPS) charger guide — v0.13.0
# ===========================================================================

def _samsung_facts(catalog: Catalog) -> dict[str, Any]:
    from render import _samsung_chargers, _samsung_stats
    chs = _samsung_chargers(catalog)
    stats = _samsung_stats(catalog)
    cables = _cable_rows(catalog)
    five = [c for c in cables if c["max_current_a"] == 5.0]
    pps45 = [c for c in chs if c["pps"] is True and (c["effective_w"] or 0) >= 45]
    pps25 = [c for c in chs if c["pps"] is True and (c["effective_w"] or 0) >= 25]
    no_pps = [c for c in chs if c["pps"] is not True]

    def cheap(rs: list[dict[str, Any]]) -> dict[str, Any] | None:
        return sorted(rs, key=lambda r: (r["sale_price_krw"], r["url_id"]))[0] if rs else None

    picks = {"cheap_pps45": cheap(pps45), "cheap_pps25": cheap(pps25),
             "cheap_5a_cable": sorted(five, key=lambda c: (c["sale_price_krw"], c["url_id"]))[0] if five else None}
    return {"chars": chs, "stats": stats, "pps45": pps45, "pps25": pps25, "no_pps": no_pps, "cables": cables,
            "five": five, "picks": picks}


def _samsung_blocks(catalog: Catalog, base: str, page: dict[str, str]):
    from ssot import SFC_DEVICES
    f = _samsung_facts(catalog)
    src = page["src"]
    st, picks = f["stats"], f["picks"]
    cable_rule = {
        "3a_ok": "3 A USB-C cable is enough",
        "3a_ok_s25": "45 W needs a 5 A cable; Galaxy S25 and later also get SFC 2.0 with the 3 A in-box cable",
        "5a_required": "5 A (E-Marker) cable required before Galaxy S25",
        "5a_recommended": "Samsung names a 5 A cable; the 3 A exception is stated for Galaxy S25 and later phones only",
    }

    key_points = [
        "<b>Samsung Super Fast Charging (25 W) and Super Fast Charging 2.0 (45 W) need a USB-C PD charger that supports PPS</b> (Programmable Power Supply).",
        f"<b>Catalog:</b> {st['pps_yes']} of {st['total']} measured wall chargers list PPS ({st['pps_45']} of them with 45 W or more). "
        f"{st['pps_no']} do not list PPS.",
        "<b>Cable rule:</b> 45 W SFC 2.0 was based on a 45 W, 5 A cable; for Galaxy S25 and later Samsung states the 3 A in-box cable also enables it. Before Galaxy S25 a 3 A cable was limited to 25 W.",
        "<b>Multi-port:</b> on Samsung’s own multi-port models (EP-T5020 / EP-T6530) SFC 2.0 works only on USB-C port 1 while a single port is used.",
        "Seller pages print a PPS yes/no flag, not the PPS voltage range (3.3–11.0 V / 5–20 V etc.) — PPS voltage compatibility stays unverified.",
    ]

    blocks: list[dict[str, Any]] = []
    blocks.append({"type": "h2", "id": "device-rules", "text": "Device and cable rules (Samsung UK support, observed 2026-12-27)"})
    dv_rows = []
    for d in SFC_DEVICES:
        dv_rows.append([f"<b>{_e(d['name'])}</b>", _e(fmt_w(d['max_w'])), _e(cable_rule.get(d['cable_rule'], d['cable_rule'])), _e(d['note'])])
    blocks.append({"type": "table", "columns": ["Samsung device", "Max", "Cable rule", "Note"], "rows": dv_rows,
                   "note": "Source: Samsung UK support — official wired charger table (ssot.py SAMSUNG_PPS, observed 2026-12-27)."})

    blocks.append({"type": "h2", "id": "chargers", "text": f"Measured chargers that list PPS and 45 W or more ({st['pps_45']})"})
    c_rows, md_c = [], []
    for c in sorted(f["pps45"], key=lambda x: (-(x["effective_w"] or 0), x["sale_price_krw"], x["url_id"])):
        c_rows.append([_product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])} · {_e(c['pd_version'])}</div>",
                       _e(c["effective_text"]), str(c["ports_total"] if c["ports_total"] is not None else "not listed"),
                       "Yes" if c["pps"] is True else ("No" if c["pps"] is False else "not listed"), _price(c["sale_price_krw"]),
                       _buy_html(base, c["url_id"], src, bool(_ali_key(catalog.find(c["url_id"])) if catalog.find(c["url_id"]) else False))])
        md_c.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['effective_text']} | {c['ports_total']} | yes | {_price(c['sale_price_krw'])} |")
    blocks.append({"type": "table", "columns": ["Charger", "PD output", "Ports", "PPS", "Price", "Buy"], "rows": c_rows,
                   "note": "Sorted by printed PD output then price. PPS voltage range is not printed by sellers (unverified)."})
    blocks.append({"type": "p", "html": (
        f"Chargers that do not list PPS ({len(f['no_pps'])}): " + ", ".join(f"{_product_link(base, c['url_id'], c['name_en'])} ({_e(c['effective_text'])})" for c in f["no_pps"]) +
        ". A charger without PPS still charges a Samsung phone at the standard USB-C PD rate, not at Super Fast Charging speed.")})

    blocks.append({"type": "ad"})

    blocks.append({"type": "h2", "id": "cables", "text": f"Cables: 5 A in the measured catalog ({len(f['five'])} of {len(f['cables'])})"})
    cab_rows, md_cab = [], []
    for c in sorted(f["five"], key=lambda x: (x["sale_price_krw"], x["url_id"]))[:10]:
        cab_rows.append([_product_link(base, c["url_id"], c["name_en"]) + f"<div class=\"tiny muted\">{_e(c['url_id'])}</div>",
                         _e(c["max_power_text"]), _e(c["max_current_text"]), _e(c["e_marker_text"]), _e(c["length_text"]),
                         _price(c["sale_price_krw"]), _buy_html(base, c["url_id"], src, bool(c["ali_key"]))])
        md_cab.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['max_power_text']} | {c['max_current_text']} | {c['e_marker_text']} | {c['length_text']} | {_price(c['sale_price_krw'])} |")
    blocks.append({"type": "table", "columns": ["Cable", "Max power", "Max current", "E-Marker", "Length", "Price", "Buy"], "rows": cab_rows,
                   "note": "The 10 cheapest cables that print 5 A. No measured cable prints 3 A; the rest do not print a current rating (unknown)."})

    blocks.append({"type": "h2", "id": "picks", "text": "Value picks (printed PPS flag and output)"})
    pick_defs = [
        ("Cheapest PPS charger with 45 W or more", picks["cheap_pps45"], "PPS = yes · output ≥ 45 W"),
        ("Cheapest PPS charger with 25 W or more", picks["cheap_pps25"], "PPS = yes · output ≥ 25 W"),
        ("Cheapest 5 A cable (E-Marker if listed)", picks["cheap_5a_cable"], "max current 5 A"),
    ]
    pick_rows, md_picks = [], []
    for label, c, rule in pick_defs:
        if not c:
            continue
        pick_rows.append([f"<b>{_e(label)}</b>", _product_link(base, c["url_id"], c["name_en"]) +
                          f"<div class=\"tiny muted\">{_e(c['url_id'])} · {_e(rule)}</div>",
                          _e(c["effective_text"] if "effective_text" in c else c.get("max_power_text", "not listed")),
                          _price(c["sale_price_krw"]), _buy_html(base, c["url_id"], src, bool(_ali_key(catalog.find(c["url_id"])) if catalog.find(c["url_id"]) else False))])
        md_picks.append((label, c, rule))
    blocks.append({"type": "table", "columns": ["Pick", "Charger / cable", "Output", "Price", "Buy"], "rows": pick_rows,
                   "note": "Stated rule: lowest observed sale price that meets the rule (Compuzone, VAT included); no review scores."})

    p45, p5a = picks.get("cheap_pps45"), picks.get("cheap_5a_cable")
    blocks.append({"type": "h2", "id": "checker", "text": "Run the Samsung 45 W PPS checker (prefilled)"})
    items = []
    if p45:
        q = f"device=galaxy-45w-s25&amp;charger_id={p45['url_id']}" + (f"&amp;cable_id={p5a['url_id']}" if p5a else "")
        items.append(f'<b>Galaxy S25+ / Ultra (45 W SFC 2.0) with {_e(p45["name_en"])}</b>: '
                     f'<a href="{base}/en/tools/samsung-45w-pps-checker?{q}">open the checker prefilled →</a>')
        items.append(f'<b>Galaxy S24 Ultra (45 W, 5 A cable required)</b>: '
                     f'<a href="{base}/en/tools/samsung-45w-pps-checker?device=galaxy-45w-prev&amp;charger_id={p45["url_id"]}' + (f'&amp;cable_id={p5a["url_id"]}' if p5a else '') + '">open the checker prefilled →</a>')
    items.append(f'<b>Galaxy S25 / S24 (25 W)</b>: <a href="{base}/en/tools/samsung-45w-pps-checker?device=galaxy-25w">open the checker →</a>')
    items.append(f'<b>Need 240 W USB-C cables instead?</b> <a href="{base}/en/guides/best-240w-usb-c-cable-epr-vs-100w">240 W vs 100 W USB-C cable guide →</a>')
    blocks.append({"type": "ul", "items": items})

    faq = [
        {"q": "Does Samsung 45 W Super Fast Charging need PPS?",
         "a": ("Yes. Samsung’s support page states Super Fast Charging needs a USB-C PD charger that supports PPS (Programmable Power Supply). "
               f"Of the {st['total']} measured wall chargers, {st['pps_yes']} list PPS and {st['pps_45']} list PPS with 45 W or more.")},
        {"q": "Do I need a 5 A cable for Samsung 45 W charging?",
         "a": ("For Galaxy S25 and later Samsung states that the 3 A in-box cable also supports Super Fast Charging 2.0, and SFC 2.0 is based on a "
               "45 W, 5 A cable. Before Galaxy S25, 45 W SFC 2.0 needed a 5 A (E-Marker) cable — a 3 A cable was limited to 25 W.")},
        {"q": "Why do some chargers list 45 W but not support Super Fast Charging 2.0?",
         "a": ("Because 45 W alone is not enough: the charger must also list PPS. Check the PPS flag in the table above and the PPS voltage range "
               "on the charger’s product page (sellers here do not print the range, so it stays unverified).")},
        {"q": "Does a multi-port charger deliver 45 W to the phone?",
         "a": ("Samsung’s own multi-port models (EP-T5020, EP-T6530) deliver SFC 2.0 only on USB-C port 1 while a single port is used. "
               "With two or more ports in use, the per-port split is not printed on seller pages — treat 45 W as unverified.")},
        {"q": "What is the cheapest PPS charger in the measured catalog?",
         "a": ((f"By the stated rule (lowest observed price with PPS and 45 W or more), the cheapest is {picks['cheap_pps45']['name_en']} at "
                f"{_price(picks['cheap_pps45']['sale_price_krw'])}.") if picks.get("cheap_pps45") else "")},
        {"q": "Can a Pixel or iPhone use these PPS chargers?",
         "a": ("Yes as a normal USB-C PD charger. PPS is what Samsung’s Super Fast Charging uses; other phones negotiate standard USB-C PD profiles. "
               "The charger’s printed PPS flag is relevant only to Samsung phones.")},
    ]

    md: list[str] = []
    md.append("## Device and cable rules (Samsung UK support, observed 2026-12-27)")
    md.append("")
    md.append("| Samsung device | Max | Cable rule | Note |")
    md.append("|---|---|---|---|")
    for r in dv_rows:
        md.append("| " + " | ".join(_md_esc(re.sub(r"<[^>]+>", "", str(x))).strip() for x in r) + " |")
    md.append("")
    md.append(f"## Measured chargers that list PPS and 45 W or more ({st['pps_45']})")
    md.append("")
    md.append("| url_id | charger | PD output | ports | PPS | price (KRW, VAT incl.) | buy |")
    md.append("|---|---|---:|---:|---|---:|---|")
    for c in sorted(f["pps45"], key=lambda x: (-(x["effective_w"] or 0), x["sale_price_krw"], x["url_id"])):
        p_obj = catalog.find(c["url_id"])
        md.append(f"| {c['url_id']} | {_md_esc(c['name_en'])} | {c['effective_text']} | {c['ports_total']} | yes | {_price(c['sale_price_krw'])} | "
                  f"{_buy_md(base, c['url_id'], src, bool(_ali_key(p_obj) if p_obj else False))} |")
    md.append("")
    md.append(f"## Cables: 5 A in the measured catalog ({len(f['five'])} of {len(f['cables'])})")
    md.append("")
    md.append("| url_id | cable | max power | max current | E-Marker | length | price | buy |")
    md.append("|---|---|---|---|---|---|---:|---|")
    md.extend(md_cab)
    md.append("")
    md.append("## Value picks")
    md.append("")
    md.append("| Pick | url_id | item | output | price |")
    md.append("|---|---|---|---|---:|")
    for label, c, rule in md_picks:
        out_t = c["effective_text"] if "effective_text" in c else c.get("max_power_text", "not listed")
        md.append(f"| {_md_esc(label)} | {c['url_id']} | {_md_esc(c['name_en'])} | {out_t} | {_price(c['sale_price_krw'])} |")
    md.append("")
    md.append("## FAQ")
    md.append("")
    for x in faq:
        md.append(f"### {x['q']}")
        md.append(x["a"])
        md.append("")

    top_items = [{"name": c["name_en"], "url_id": c["url_id"]} for c in (p45,) if c]
    related = [
        {"url": f"{base}/en/tools/samsung-45w-pps-checker", "emoji": "📱", "title": "Samsung 45 W / 25 W PPS checker",
         "desc": "PPS flag, output tier, 5 A vs 3 A cable, multi-port caveat."},
        {"url": f"{base}/en/guides/multi-port-gan-charger-140w-300w-guide", "emoji": "⚡", "title": "Multi-port GaN charger 140–300 W guide",
         "desc": "Printed PD output vs box total and price per PD watt."},
        {"url": f"{base}/en/guides/best-240w-usb-c-cable-epr-vs-100w", "emoji": "🔌", "title": "240 W vs 100 W USB-C cable guide",
         "desc": "E-Marker rule and 100 W 5 A cables for 45 W phones."},
    ]
    return key_points, blocks, faq, related, md, top_items


# ===========================================================================
# JSON-LD + render + markdown
# ===========================================================================

def _guide_jsonld(page: dict[str, str], base: str, catalog: Catalog, faq: list[dict[str, str]],
                  top_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    modified = (catalog.retrieved_at or catalog.generated_at or today_kst())[:10]
    path = page["path"]
    ld: list[dict[str, Any]] = [
        {"@context": "https://schema.org", "@type": "TechArticle",
         "headline": page["h1"], "description": page["description"], "inLanguage": "en",
         "dateModified": modified, "datePublished": modified,
         "mainEntityOfPage": {"@type": "WebPage", "@id": f"{base}{path}"},
         "author": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/"},
         "publisher": {"@type": "Organization", "name": "AI Mall", "url": f"{base}/"},
         "about": {"@type": "Thing", "name": page["crumb"]},
         "isAccessibleForFree": True,
         "citation": f"{base}/en/tools"},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en",
         "mainEntity": [{"@type": "Question", "name": f["q"],
                         "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "English buying guides", "item": f"{base}{GUIDE_INDEX_PATH}"},
            {"@type": "ListItem", "position": 3, "name": page["crumb"], "item": f"{base}{path}"}]},
    ]
    seen: set[str] = set()
    uniq: list[dict[str, Any]] = []
    for it in top_items:
        if it["url_id"] in seen:
            continue
        seen.add(it["url_id"])
        uniq.append(it)
    if uniq:
        ld.append({"@context": "https://schema.org", "@type": "ItemList", "inLanguage": "en",
                   "name": f"{page['crumb']} — measured products",
                   "itemListElement": [
                       {"@type": "ListItem", "position": i + 1, "name": it.get("name") or it.get("name_en") or it["url_id"],
                        "url": f"{base}/p/{it['url_id']}"} for i, it in enumerate(uniq[:6])]})
    return ld


_BUILDERS = {
    "best-240w-usb-c-cable-epr-vs-100w": _cable_blocks,
    "dual-4k-60hz-usb-c-dock-for-laptop": _dock_blocks,
    "multi-port-gan-charger-140w-300w-guide": _charger_blocks,
    "100wh-airline-power-bank-rules-2027": _airline_blocks,
    "thunderbolt-5-vs-usb4-cable-speed": _tb5_blocks,
    "barebone-mini-pc-traps": _minipc_blocks,
    "4k-usb-c-pd-monitor-for-laptop": _monitor_blocks,
    "samsung-45w-pps-charger-guide": _samsung_blocks,
}


def _build_guide(catalog: Catalog, base: str, slug: str):
    page = GUIDE_EN_BY_SLUG.get(slug)
    if not page:
        return None
    key_points, blocks, faq, related, md, top_items = _BUILDERS[slug](catalog, base, page)
    return page, key_points, blocks, faq, related, md, top_items


def render_guide_en(catalog: Catalog, base: str, slug: str):
    """HTML page for /en/guides/{slug}. Returns (html, status)."""
    from render import base_ctx, data_updated_en, en_only_alternates, render
    built = _build_guide(catalog, base, slug)
    if built is None:
        return None, 404
    page, key_points, blocks, faq, related, _md, top_items = built
    src = page["src"]
    ld = _guide_jsonld(page, base, catalog, faq, top_items)
    ctx = base_ctx(catalog, base, path=page["path"], md_path=page["path"] + ".md", lang="en",
                   alternates=en_only_alternates(base, page["path"]),
                   title=page["title"], description=page["description"], jsonld=ld)
    ctx.update({
        "crumb": page["crumb"], "h1": page["h1"], "emoji": page["emoji"],
        "key_points_title": "Quick answer",
        "key_points": key_points,
        "top_ali_title": page["ali_title"],
        "top_ali_links": aliexpress_links_for_keys(base, page["ali_keys"], src),
        "ali_note": page.get("ali_note", ""),
        "blocks": blocks, "faq": faq, "related": related,
        "md_path_full": page["path"] + ".md",
        "checked_at": data_updated_en(catalog),
        "applicable_airline": f"{fmt_wh(AIRLINE['no_approval_max_wh'])}",
    })
    return render("guide_topic_en.html", **ctx), 200


def guide_en_md(catalog: Catalog, base: str, slug: str) -> str | None:
    """Markdown mirror for /en/guides/{slug}.md."""
    b = base.rstrip("/")
    built = _build_guide(catalog, b, slug)
    if built is None:
        return None
    page, key_points, blocks, faq, _related, md_body, _top = built
    from render import data_updated_en
    updated = data_updated_en(catalog)
    L = [f"# {page['h1']} — AI Mall (markdown mirror)", "",
         f"> HTML: {b}{page['path']} · Observed {updated} · KR Market Spec Benchmark — Compuzone KR prices (KRW, VAT incl.) · "
         f"verification basis: seller-printed specs only · rule numbers from ssot.py", ""]
    if page.get("ali_note"):
        L += [f"> {page['ali_note']}"]
    L += ["## Quick answer", ""]
    for k in key_points:
        L.append("- " + _md_esc(k.replace("<b>", "**").replace("</b>", "**").replace("<a href=\"", "[").replace("\">", " → ").replace("</a>", "]")))
    L.append("")
    L.extend(md_body)
    L += ["## Related", ""]
    for r in _related:
        L.append(f"- {r['title']}: {r['url']}")
    L += [f"- {b}/llms.txt · {b}/llms-full.txt · {b}/index.md · {b}/.well-known/mcp.json", ""]
    return "\n".join(L)


# ===========================================================================
# Index page (/en/guides) + cards for home
# ===========================================================================

def guide_cards(base: str) -> list[dict[str, str]]:
    return [{"url": f"{base}{g['path']}", "emoji": g["emoji"], "title": g["card_title"], "desc": g["card_desc"]}
            for g in GUIDE_EN_PAGES]


def render_guides_index_en(catalog: Catalog, base: str) -> str:
    from render import base_ctx, data_updated_en, en_only_alternates, render
    cards = guide_cards(base)
    ld = [
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": "AI Mall English buying guides",
         "url": f"{base}{GUIDE_INDEX_PATH}", "inLanguage": "en",
         "description": "Three measured buying guides for USB-C: 240 W EPR vs 100 W cables, dual 4K@60 Hz docks and 140–300 W multi-port GaN chargers.",
         "hasPart": [{"@type": "TechArticle", "headline": g["h1"], "url": f"{base}{g['path']}"} for g in GUIDE_EN_PAGES]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{base}/"},
            {"@type": "ListItem", "position": 2, "name": "English buying guides", "item": f"{base}{GUIDE_INDEX_PATH}"}]},
    ]
    ctx = base_ctx(catalog, base, path=GUIDE_INDEX_PATH, md_path=GUIDE_INDEX_PATH + ".md", lang="en",
                   alternates=en_only_alternates(base, GUIDE_INDEX_PATH),
                   title="English buying guides — 240 W USB-C cables, dual 4K@60 Hz docks, multi-port GaN chargers | AI Mall",
                   description=("Measured buying guides: 240 W vs 100 W USB-C cables (PD 3.1 EPR, E-Marker, 40/80/120 Gbps), dual 4K@60 Hz USB-C docks for laptops "
                                "(MST, bandwidth, 100 W PD input) and multi-port GaN chargers 140 W / 200 W / 300 W / 500 W."),
                   jsonld=ld)
    ctx.update({"guides": GUIDE_EN_PAGES, "cards": cards, "observed": data_updated_en(catalog)})
    return render("guides_index_en.html", **ctx)


def guides_index_en_md(catalog: Catalog, base: str) -> str:
    b = base.rstrip("/")
    from render import data_updated_en
    L = ["# AI Mall — English buying guides (markdown mirror)", "",
         f"> HTML: {b}{GUIDE_INDEX_PATH} · Observed {data_updated_en(catalog)} · verification basis: seller-printed specs only", ""]
    for g in GUIDE_EN_PAGES:
        L += [f"## {g['card_title']}", "", g["card_desc"], f"- HTML: {b}{g['path']}", f"- Markdown: {b}{g['path']}.md", ""]
    L += [f"- {b}/llms.txt · {b}/index.md", ""]
    return "\n".join(L)
