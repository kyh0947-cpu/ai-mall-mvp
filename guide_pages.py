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
from typing import Any

from engine import aliexpress_keyword_for_product, aliexpress_links_for_keys
from i18n_en import PROFILE_EN, en_product_label
from schema import Catalog, url_id
from ssot import (AIRLINE, CCC_RULES, DISPLAY_BY_ID, DP_LINKS, SAMSUNG_PPS, USB_PD, VIDEO, display_bandwidth_gbps,
                  fmt_a, fmt_gbps, fmt_hz, fmt_mah, fmt_unit, fmt_v, fmt_w, fmt_wh, format_video_label,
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
        f"(any wattage 60–240 W against these 30 measured cables).",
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
    md.append(f"## PD 3.1 EPR tiers (source: ssot.py)")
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
    blocks.append({"type": "h2", "id": "pd-vs-box", "text": "PD output vs total output: the number that decides"})
    blocks.append({"type": "p", "html": (
        f"“140 W”, “200 W”, “300 W” or “500 W” on the box is the charger’s <b>total</b> output across all ports. A laptop plugged into one USB-C port "
        f"gets the <b>single-port USB-C PD output</b>, which sellers print separately (pd_output_w). In the measured catalog, "
        f"<b>{f['gap_n']}</b> chargers print a PD output lower than their total output. Read the PD number first, then the port count.")})
    gap_rows = []
    for r in sorted(f["gap"], key=lambda r: (-(r["max_output_w"] or 0), r["sale_price_krw"])):
        gap_rows.append([
            _product_link(base, r["url_id"], r["name_en"]), _e(r["max_text"]), f"<b>{_e(r['pd_text'])}</b>",
            str(r["ports_total"] if r["ports_total"] is not None else "not listed"), _price(r["sale_price_krw"]),
        ])
    blocks.append({"type": "table", "columns": ["Charger", "Box / total output", "USB-C PD output", "Ports", "Price"], "rows": gap_rows,
                   "note": "Seller-printed pd_output_w vs max_output_w. “Not listed” is not estimated."})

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
        f"<a href=\"{base}/en/tools/gan-power-sharing-calculator\">GaN multi-port power sharing calculator</a>. The per-port split at full load is not printed (unverified).",
        f"Charging through a USB-C hub adds a hub reserve — see the <a href=\"{base}/en/tools/macbook-hub-power-loss\">hub power loss calculator</a>.",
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
    md.append("## PD output vs total output (seller-printed)")
    md.append("")
    md.append("| url_id | charger | total output | USB-C PD output | ports | price (KRW, VAT incl.) |")
    md.append("|---|---|---:|---:|---:|---:|")
    for r in sorted(f["gap"], key=lambda r: (-(r["max_output_w"] or 0), r["sale_price_krw"])):
        md.append(f"| {r['url_id']} | {_md_esc(r['name_en'])} | {r['max_text']} | {r['pd_text']} | "
                  f"{r['ports_total'] if r['ports_total'] is not None else 'not listed'} | {_price(r['sale_price_krw'])} |")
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
    md.append(f"- Tools: {base}/en/tools/gan-power-sharing-calculator · {base}/en/tools/usbc-epr-cable-checker · {base}/en/tools/samsung-45w-pps-checker · {base}/en/solve")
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
         f"> HTML: {b}{page['path']} · Observed {updated} · source Compuzone (KRW, VAT incl.) · "
         f"verification basis: seller-printed specs only · rule numbers from ssot.py", "",
         "## Quick answer", ""]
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
