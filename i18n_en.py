"""AI Mall — English-first content for global surfaces (Day 6, v0.6.0).

English-first 전환(/ 홈, /en/... 페이지, llms.txt, MCP 매니페스트)에 쓰이는
영문 라벨·시나리오 번역·상품 표시명을 담는다.

- 가격·스펙·URL·판정(status)은 전부 기존 한국어 모듈(scenarios.py·chains.py·
  charging.py·catalog)의 실측 데이터를 그대로 사용하고, 이 파일은 **표시 문구만**
  영문으로 제공한다. 숫자를 여기서 새로 만들지 않는다.
- 영문 시나리오 텍스트(SCENARIO_EN)는 scenarios.py 의 각 항목과 같은 순서·개수를
  유지한다(테스트 test_en_scenario_structure_matches_ko 에서 검증).
"""

from __future__ import annotations

import re
from typing import Any

from ssot import (AIRLINE, USB_PD, airline_reference, display_bandwidth_gbps, fmt_a, fmt_gbps, fmt_mah, fmt_unit, fmt_v, fmt_w,
                  fmt_wh, fmt_wh_limit, pd_tier_table, POWER_SHARING_NOTE, VIDEO, DP_LINKS, fmt_num)

# ---------------------------------------------------------------------------
# 사이트·카테고리·브랜드
# ---------------------------------------------------------------------------

SITE_EN = {
    "name": "AI Mall",
    "tagline": "Compatibility, Option-Trap & Wh Verification Engine",
    "positioning": (
        "AI Mall is not another lowest-price shopping mall. It is a Compatibility, Option-Trap & Wh "
        "Verification Engine — the verification that big marketplaces (Amazon, Coupang) don't do for you: "
        "what actually fits (USB-C PD/PPS, 4K60, ports), what you actually pay (FreeDOS/barebone/option "
        "traps, shipping) and whether it can board a plane (Wh)."
    ),
    "description": (
        "Compatibility, Option-Trap & Wh Verification Engine: verifies real measured specs, true total cost "
        "and USB-C/Wh constraints for consumer electronics, then returns evidence URLs and a remote MCP server for AI agents."
    ),
    "disclosure_html": (
        "As a Coupang Partners associate, we may earn a commission on qualifying purchases. "
        "Recommendations, scores and verdicts are calculated independently of ads and commissions."
    ),
    "disclosure_ko": "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
}

CATEGORY_EN: dict[str, dict[str, str]] = {
    "laptop": {"name": "Laptops", "tagline": "Weight, battery, RAM and OS-included true total cost"},
    "monitor": {"name": "Monitors", "tagline": "Resolution, refresh rate, USB-C power output and ergonomics"},
    "router": {"name": "Routers", "tagline": "Wi-Fi 7, 2.5 Gbps WAN, LAN ports and mesh support"},
    "mini-pc": {"name": "Mini PCs", "tagline": "Barebone traps (RAM/SSD/OS sold separately) and expansion slots"},
    "keyboard": {"name": "Keyboards", "tagline": "Switch type, wired/wireless, Bluetooth and layout"},
    "mouse": {"name": "Mice", "tagline": "Silent, vertical, DPI and connection type"},
    "vacuum": {"name": "Vacuum cleaners", "tagline": "Suction (Pa vs W), runtime, weight and self-empty"},
    "charger": {"name": "Chargers & power banks", "tagline": "PD watts, port count and mAh capacity"},
    "headset": {"name": "Headsets", "tagline": "Wired/wireless, virtual 7.1, mic and battery life"},
    "tablet": {"name": "Tablets", "tagline": "Screen, RAM, storage, battery and Wi-Fi/5G"},
    "cable": {"name": "USB-C cables", "tagline": "100 W/240 W, 5 A, E-Marker, data speed and video output"},
    "hub": {"name": "USB-C hubs", "tagline": "Ports, HDMI, Ethernet, card reader and PD passthrough"},
}

BRAND_EN: dict[str, str] = {
    "삼성전자": "Samsung", "LG전자": "LG", "로지텍": "Logitech", "레노버": "Lenovo",
    "스틸시리즈": "SteelSeries", "강원전자": "NETMATE", "신지모루": "Sinjimoru",
    "에브리봇": "Everybot", "코드웨이": "CodeWay", "이지넷유비쿼터스": "EZNET",
    "크로스오버": "Crossover", "이그닉 주식회사": "iGNIC", "오존컴퍼니": "Ozone",
    "타무즈": "TAMUZ", "피코펄스": "Picopulse", "한성컴퓨터": "Hansung", "비브르": "Vivre",
    "테팔": "Tefal", "아이닉": "iNIC", "드리미": "Dreame", "디베아": "Dibea", "맥도도": "McDoDo",
    "베이직기어": "BasicGear", "아이피타임": "ipTIME", "알로코리아": "ALLOKOREA",
    "앤커(Anker)": "Anker", "터틀비치": "Turtle Beach", "케이블타임": "CableTime",
    "감성공장": "Gamsung Factory", "(주)노바트론": "Novatron",
    "모비큐": "MobiQ", "베이스어스": "Baseus", "베지그": "Vegiz", "벤션": "Vention",
    "볼트맥스": "Voltmax", "볼트미": "Voltme", "브리츠": "Britz", "비트엠": "BITM",
    "아이엑스": "IX", "아임커머스": "UM2", "알파스캔": "Alphascan", "코시": "KOSY",
    "하기비스": "Hagibis",
}

_CABLE_INCLUDED_EN = {
    "케이블 동봉(분리형)": "Cable included (detachable)",
    "미포함(분리형)": "Cable not included",
    "일체형(케이블 포함)": "Built-in cable",
}


def cable_included_en(v: Any) -> str | None:
    if not v:
        return None
    return _CABLE_INCLUDED_EN.get(str(v), str(v))

# 기기 프로파일 15종 영문 표시명
PROFILE_EN: dict[str, dict[str, str]] = {
    "iphone-usbc": {"name": "iPhone 15/16 (USB-C)", "note": "USB-C PD 20 W or more recommended"},
    "galaxy-s": {"name": "Galaxy S24/S25", "note": "25 W fast charging with PD PPS"},
    "galaxy-tab": {"name": "Galaxy Tab S10/S11", "note": "45 W fast-charging models"},
    "ipad-usbc": {"name": "iPad (USB-C)", "note": "USB-C PD 20 W or more recommended"},
    "macbook-air": {"name": "MacBook Air (M2/M3)", "note": "35 W+ adapter charges normally; 67–70 W for faster charging"},
    "macbook-pro-14": {"name": "MacBook Pro 14", "note": "96 W power adapter"},
    "ultrabook": {"name": "Compact office laptop (USB-C PD)", "note": "45 W+ PD charging is typical"},
    "galaxybook": {"name": "Galaxy Book (USB-C PD)", "note": "65 W PD charging reference (varies by model)"},
    "gaming-laptop": {"name": "Gaming laptop (PD trickle charge)", "note": "Needs its own 180 W+ DC adapter; USB-C is secondary/maintenance power"},
    "steam-deck": {"name": "Steam Deck", "note": "45 W USB-C PD"},
    "switch": {"name": "Nintendo Switch", "note": "USB-C PD 15 V 2.6 A (about 39 W)"},
    "powerbank-self": {"name": "Power bank itself (recharging)", "note": "Power bank input (self-charge) rating"},
    "earbuds": {"name": "Wireless earbuds / headset", "note": "Low-power charging (about 5 W)"},
    "smartwatch": {"name": "Smartwatch", "note": "Often needs a proprietary wireless charger"},
    "tablet-android": {"name": "Android tablet (USB-C PD)", "note": "30–45 W PD reference (varies by model)"},
}

EN_STATUS_LABEL = {
    "pass": "Pass", "warning": "Warning", "fail": "Fail", "unknown": "Unverified", "info": "Note",
}
EN_SEVERITY_LABEL = {"risk": "Risk", "warn": "Warning", "info": "Note"}
EN_OVERALL = {
    "compatible": {"label": "Compatible — enough to charge", "cls": "ok"},
    "compatible_with_warnings": {"label": "Compatible with caveats", "cls": "warn"},
    "incompatible": {"label": "Not compatible", "cls": "bad"},
    "unknown": {"label": "Unverified", "cls": "gray"},
}

# 영문 홈·툴 페이지 공통 FAQ (FAQPage JSON-LD + 화면 표시)
HOME_FAQ_EN = [
    {"q": "What is AI Mall?",
     "a": "AI Mall is a free shopping decision engine for consumer electronics. It normalizes measured specs, "
          "prices and options, then computes true total cost (FreeDOS/barebone/option traps), constraint-based "
          "recommendations and combination compatibility — for people via HTML and for AI agents via a remote MCP server."},
    {"q": "Can AI agents call this site directly?",
     "a": "Yes. The remote MCP endpoint is POST /mcp (JSON-RPC 2.0, streamable HTTP, no authentication, read-only). "
          "The manifest is /.well-known/mcp.json and the guide for LLMs is /llms.txt. There are 11 tools, including "
          "solve_charging_compatibility, check_airline_powerbank, recommend_by_constraints and verify_option_trap."},
    {"q": "Which country do the prices and products come from?",
     "a": "The catalog contains 252 real products listed on Compuzone (a Korean electronics retailer). Prices are in KRW, "
          "VAT included, observed at a recorded time. Spec-driven tools (USB-C PD/PPS charging compatibility, the 100 Wh "
          "airline power bank calculator, 4K60 single-cable checks) work for any country because they use standard specs."},
    {"q": "How is the true total cost calculated?",
     "a": "True total cost = unconditional sale price (VAT included) + shipping + the cheapest option that satisfies your "
          "requirements (for example the RAM/SSD/Windows upgrade on a FreeDOS laptop). Conditional 'benefit' prices such "
          "as member coupons or card discounts are shown separately and never used in the default total."},
    {"q": "Are recommendations influenced by ads or affiliate commissions?",
     "a": "No. Ads (Google AdSense) and Coupang Partners affiliate links fund the site on human-facing pages only, but "
          "scores, rankings and verdicts are calculated from specs and prices alone. .md mirrors, llms.txt and MCP responses "
          "contain no ad scripts."},
]

AIRLINE_REF = airline_reference()
_AIR = AIRLINE_REF
_EX = _AIR["by_mah"]

AIRLINE_FAQ_EN = [
    {"q": f"Can I take a {fmt_mah(20000)} power bank on a plane?",
     "a": f"Yes. At {fmt_v(_AIR['default_voltage_v'])}, {fmt_mah(20000)} is about {fmt_wh(_EX['20000']['wh'])} — at or below {fmt_wh_limit(_AIR['no_approval_max_wh'])}, "
          f"so it is allowed in carry-on baggage without airline approval. It must not go in checked baggage. Since 27 Mar 2026, ICAO also limits "
          f"a passenger to {_AIR['max_powerbanks_per_person']} power banks per person and forbids recharging a power bank on board."},
    {"q": "What if the Wh rating is not printed on the power bank?",
     "a": f"Check the label for mAh and V (or Wh) and calculate Wh = mAh ÷ 1000 × V. If no voltage is printed, the common "
          f"lithium-ion value of {fmt_v(_AIR['default_voltage_v'])} is used. Bring the product label as evidence for airport security."},
    {"q": f"Which mAh value crosses the {fmt_wh_limit(_AIR['no_approval_max_wh'])} limit?",
     "a": f"{fmt_wh_limit(_AIR['no_approval_max_wh'])} ÷ {fmt_v(_AIR['default_voltage_v'])} × 1000 ≈ {_AIR['mah_at_no_approval_max']:,} mAh. "
          f"Up to about {fmt_mah(27000)} ({fmt_wh(_EX['27000']['wh'])}) is allowed without approval; above {fmt_wh_limit(_AIR['no_approval_max_wh'])} "
          f"up to {fmt_wh_limit(_AIR['approval_max_wh'])} requires airline approval (until 31 Dec 2026); above {fmt_wh_limit(_AIR['approval_max_wh'])} "
          f"(about {_AIR['mah_at_approval_max']:,} mAh) is generally forbidden."},
    {"q": "Can power banks go in checked baggage?",
     "a": "As a general rule, power banks and spare lithium batteries are forbidden in checked baggage and allowed only in "
          "carry-on baggage. Check your airline's rules — limits and approval procedures vary."},
    {"q": "What changes on 1 January 2027 for power banks?",
     "a": f"From 1 Jan 2027 the IATA Dangerous Goods Regulations 68th edition forbid power banks over {fmt_wh_limit(_AIR['no_approval_max_wh'])} "
          f"for passengers and crew — the {fmt_wh_limit(_AIR['no_approval_max_wh'])}–{fmt_wh_limit(_AIR['approval_max_wh'])} approval tier is not carried over. "
          f"A {fmt_mah(30000)} bank ({fmt_wh(_EX['30000']['wh'])}) that can fly with approval in 2026 cannot be carried in 2027. "
          "National rules and airlines can be stricter or switch on a later date — check your airline's own page before you fly."},
    {"q": "How many power banks can I carry, and can I charge them on board?",
     "a": f"Since 27 Mar 2026 (ICAO addendum) a passenger may carry at most {_AIR['max_powerbanks_per_person']} power banks, in the cabin only, "
          f"and recharging a power bank on board is prohibited. Airlines can be stricter: Delta allows 2 at {fmt_wh_limit(100)} each with no exceptions, "
          f"Emirates 1 under {fmt_wh_limit(100)}, Lufthansa Group 2 (use and charging banned since 15 Jan 2026), Korean Air Group bans use and charging since 26 Jan 2026."},
    {"q": "Can I add the Wh of two power banks together?",
     "a": "No — the 100 Wh / 160 Wh limits apply to each battery, not to the sum. Airlines count each power bank separately. "
          "The multi-device calculator adds the Wh only for airline forms and to show how many units fall in the 100–160 Wh band."},
]

SOLVE_FAQ_EN = [
    {"q": "How does the USB-C PD charging compatibility solver work?",
     "a": "Pick a device profile (15 profiles such as MacBook Air, Galaxy S25, Steam Deck) and a charger or power bank from "
          "the measured catalog. The solver compares required watts, rated max watts, PD output, PPS, port count, cable "
          "rating and power bank Wh, then returns pass/warning/unverified checks — values not printed by the seller are "
          "never estimated."},
    {"q": "Why does a 100 W charger sometimes charge a laptop at only 60 W?",
     "a": "Two common causes: the cable is 3 A (60 W) instead of 5 A / E-Marker (100 W), or the charger is multi-port and splits "
          "power when several ports are used. Port-by-port allocation tables are often not published, so the solver marks "
          "them as unverified."},
    {"q": "Why does a Galaxy phone need PPS for top speed?",
     "a": "Galaxy S24/S25 models use PPS-based super fast charging (profile: 25 W min, 45 W max). A charger without PPS still "
          "charges at standard PD speed, but not at the top speed."},
    {"q": "Are the device profiles official specifications?",
     "a": "They are reference values compiled from manufacturer-published specs and common practice. The same model can "
          "differ by year and region; check the device manual for exact charging requirements."},
]

ABOUT_FAQ_EN = [
    {"q": "Who runs AI Mall?",
     "a": "AI Mall is an independent, free comparison engine. Prices come from public Compuzone product pages; the site does "
          "not sell or ship products."},
    {"q": "Is there an English version?",
     "a": "Yes. The home page, five scenario guides, the airline 100 Wh power bank calculator and the USB-C PD charging "
          "compatibility solver are available in English. Product data and guides remain in Korean because the catalog is "
          "from a Korean retailer."},
]

# --- Week 1 (v0.8.0) long-tail pages — all numbers derived from ssot.py -----
from charging import PROFILE_BY_ID as _PROFILES  # noqa: E402  (no import cycle)

_MBA = _PROFILES["macbook-air"]        # 35 W min · 70 W max
_GAL = _PROFILES["galaxy-s"]            # 25 W min · 45 W max
_TAB = _PROFILES["galaxy-tab"]          # 45 W min · 45 W max
_IPH = _PROFILES["iphone-usbc"]         # 20 W min · 27 W max

EPR_FAQ_EN = [
    {"q": "What is USB-C PD 3.1 EPR (Extended Power Range)?",
     "a": f"USB Power Delivery 3.1 adds Extended Power Range (EPR): fixed voltages of 28 V, 36 V and 48 V at up to {USB_PD['epr_max_a']} A, "
          f"raising the maximum from {fmt_w(USB_PD['spr_max_w'])} in Standard Power Range (20 V × 5 A) to {fmt_w(USB_PD['epr_max_w'])} "
          f"(48 V × 5 A). EPR is what makes 140 W (28 V × 5 A) and 240 W (48 V × 5 A) USB-C charging possible."},
    {"q": "What does a 140 W USB-C charger mean?",
     "a": f"140 W is the first EPR tier: 28 V × 5 A. A 140 W laptop charger needs a PD 3.1 EPR charger, a 5 A / 240 W E-Marker cable "
          f"and a laptop that accepts 28 V EPR. A 100 W (20 V × 5 A) charger cannot reach 140 W."},
    {"q": "Do I need an E-Marker cable for 100 W or 240 W?",
     "a": f"Yes for both. A USB-C cable that carries more than {USB_PD['e_marker_required_above_a']} A (above {fmt_w(USB_PD['e_marker_required_above_w'])} at 20 V) "
          f"must contain an E-Marker chip. 100 W uses a 5 A · 20 V E-Marker cable; 240 W EPR uses a 5 A · 48 V E-Marker cable sold as 240 W-rated. "
          f"A 3 A cable tops out at {fmt_w(USB_PD['spr_3a_max_w'])}."},
    {"q": "Is a 240 W cable backwards compatible with 65 W or 100 W chargers?",
     "a": "Yes — a higher-rated E-Marker cable is safe with lower-wattage chargers and devices; the charger and device negotiate the "
          "voltage and current. The cable rating is a ceiling, not a demand."},
    {"q": "Why does a 100 W charger sometimes not give 100 W?",
     "a": f"Two common causes: the cable is a 3 A cable (capped at {fmt_w(USB_PD['spr_3a_max_w'])}) instead of a 5 A E-Marker cable, "
          f"or the charger is multi-port and shares its total output when several ports are used. Seller pages rarely print the "
          f"per-port allocation, so it is marked unverified."},
    {"q": "How do I read the EPR tier table?",
     "a": f"Up to {fmt_w(60)}: 20 V × 3 A, no E-Marker needed. {fmt_w(60)}–{fmt_w(100)}: 20 V × 5 A, E-Marker cable required. "
          f"Above {fmt_w(100)}: PD 3.1 EPR at 28 V (up to 140 W), 36 V (up to 180 W) or 48 V (up to 240 W), always 5 A and an E-Marker cable."},
]

POWER_SHARING_FAQ_EN = [
    {"q": "What happens when a 100 W GaN charger powers a laptop and a phone at the same time?",
     "a": f"A {fmt_w(100)} charger has a {fmt_w(100)} total output budget. A MacBook Air (min {fmt_w(_MBA['required_w'])}, rated max {fmt_w(_MBA['max_w'])}) "
          f"plus a Galaxy S24/S25 (min {fmt_w(_GAL['required_w'])}, rated max {fmt_w(_GAL['max_w'])}) need {fmt_w(_MBA['required_w'] + _GAL['required_w'])} "
          f"minimum combined — inside the {fmt_w(100)} budget, so both can charge. The per-port split is not printed by the seller, so the "
          f"exact watts each port receives stay unverified. Their rated maximum is {fmt_w(_MBA['max_w'] + _GAL['max_w'])} combined, so not both "
          f"reach rated max at once."},
    {"q": "Does a 65 W charger split power across ports?",
     "a": f"Yes in principle: a 65 W multi-port charger shares its {fmt_w(65)} total output between the ports in use. A MacBook Air plus a "
          f"Galaxy phone need {fmt_w(_MBA['required_w'] + _GAL['required_w'])} minimum combined — fits in {fmt_w(65)} — while a MacBook Air plus a "
          f"Galaxy Tab ({fmt_w(_TAB['required_w'])}) need {fmt_w(_MBA['required_w'] + _TAB['required_w'])}, {fmt_w(_MBA['required_w'] + _TAB['required_w'] - 65)} over budget. "
          f"Which port is throttled is not printed by the seller (unverified)."},
    {"q": "Why can't this calculator show exact per-port watts?",
     "a": POWER_SHARING_NOTE + " Many charger pages print only a total output, or a single max output that applies to one port alone."},
    {"q": "Is GaN better than a silicon charger?",
     "a": "GaN (gallium nitride) chargers are smaller and run cooler for the same wattage, and most multi-port chargers from 65 W to 240 W "
          "in the catalog are GaN. Whether a model meets your device's need depends on its published PD output, PPS support, port count and "
          "total output — not on GaN alone."},
    {"q": "How do I charge a laptop and a phone from one charger without slowing the laptop?",
     "a": f"Check the charger's total output against the combined minimum requirement first: {fmt_w(_MBA['required_w'])} (MacBook Air) + "
          f"{fmt_w(_GAL['required_w'])} (Galaxy) + {fmt_w(_IPH['required_w'])} (iPhone) = {fmt_w(_MBA['required_w'] + _GAL['required_w'] + _IPH['required_w'])}. "
          f"A charger with at least that much total output fits on paper; for rated-max speeds use one whose total covers the rated maxima too "
          f"({fmt_w(_MBA['max_w'] + _GAL['max_w'] + _IPH['max_w'])})."},
]

_D14 = DP_LINKS[VIDEO["assumed_link"]]          # DP 1.4 HBR3 25.92 Gbps
_D12 = DP_LINKS["dp12_hbr2"]                     # DP 1.2 HBR2 17.28 Gbps
_BW_4K60 = display_bandwidth_gbps(3840, 2160, 60)          # 12.5 Gbps
_BW_DUAL_4K60 = display_bandwidth_gbps(3840 * 2, 2160, 60)  # 25.1 Gbps

DOCK_FAQ_EN = [
    {"q": "Can a MacBook drive two 4K 60 Hz monitors from one USB-C port?",
     "a": "It depends on the dock technology. A Thunderbolt 3/4/5 or USB4 dock carries two separate DisplayPort tunnels and supports two "
          "independent displays on Macs whose chip supports two external displays (check Apple's spec for your model). A plain USB-C dock that "
          "splits one DisplayPort Alt Mode link with MST does not work for extended desktops on macOS — both monitors mirror the same image. "
          "DisplayLink docks add displays over USB data but need the DisplayLink Manager driver."},
    {"q": "What is DisplayPort MST and why doesn't macOS use it?",
     "a": "MST (Multi-Stream Transport, DisplayPort 1.2+) lets one DisplayPort link carry several independent display streams — Windows and Linux "
          "use it for extended desktops through MST hubs. macOS does not support MST for multiple independent extended displays, so MST displays "
          "are mirrored on a Mac."},
    {"q": "How much bandwidth does dual 4K@60 Hz need?",
     "a": f"One 4K@60 Hz screen at 8-bit 4:4:4 needs about {fmt_gbps(_BW_4K60)} of video data (3840 × 2160 × 60 × 24 bits, plus ~5 % timing/audio overhead). "
          f"Two screens need about {fmt_gbps(_BW_DUAL_4K60)}. DisplayPort 1.4 HBR3 carries {fmt_gbps(_D14['data_gbps'])} — enough on paper; DisplayPort 1.2 HBR2 carries "
          f"{fmt_gbps(_D12['data_gbps'])} and needs DSC (Display Stream Compression) for two 4K@60 Hz streams."},
    {"q": "Do I need a Thunderbolt dock or is USB-C enough for dual 4K@60 Hz?",
     "a": "On Windows, a USB-C DP Alt Mode MST hub can drive two 4K@60 Hz displays if the laptop GPU supports DP 1.2+ MST and the hub supports DSC or "
          "enough link bandwidth. On a MacBook, use a Thunderbolt/USB4 dock (or a DisplayLink dock) — a USB-C MST hub mirrors. A hub page that lists "
          "only a single-display rating (e.g. 4K@60 Hz) is not verified for two displays."},
    {"q": "Does the dock charge the MacBook?",
     "a": f"Look at the hub's PD input rating: 100 W PD input is common. The wattage actually passed through to the laptop is not printed by the seller, "
          f"so this checker marks pass-through as unverified. For a MacBook Air (rated max {fmt_w(_MBA['max_w'])}) a {fmt_w(100)} PD input is enough on paper; "
          f"a MacBook Pro 14 ({fmt_w(_PROFILES['macbook-pro-14']['max_w'])}) needs a higher-wattage charger."},
    {"q": "Which cable do I need for a dual-display dock?",
     "a": "Use the USB-C cable that came with the dock, or a cable that lists a video rating (DisplayPort Alt Mode / Thunderbolt / USB 4) — a "
          "USB 2.0-class charge cable (0.48 Gbps) cannot carry video. The cable's data rate and video rating are shown in the measured catalog table."},
]

# --- Week 2 (v0.9.0) long-tail tools — numbers derived from ssot.py ----
from ssot import CCC_RULES, HUB_POWER, SAMSUNG_PPS, SFC_DEVICES  # noqa: E402

_MBP = _PROFILES["macbook-pro-14"]
_HUB_PD = 100          # every hub that prints pd_input_w in the catalog lists 100 W

HUB_POWER_FAQ_EN = [
    {"q": "Does a USB-C hub reduce the charging wattage my MacBook receives?",
     "a": f"Yes — a hub with PD passthrough shares the charger's budget between the laptop and the hub itself (HDMI, Ethernet and USB ports draw power). "
          f"Seller pages print the hub's PD input rating (e.g. {fmt_w(_HUB_PD)}), not how much reaches the laptop, so the calculator shows the zero-loss ceiling "
          f"min(charger W, hub PD input W) and keeps any hub reserve you enter as your own assumption."},
    {"q": "How many watts does a MacBook Air need from a hub?",
     "a": f"A MacBook Air profile needs at least {fmt_w(_MBA['required_w'])} to charge normally and up to {fmt_w(_MBA['max_w'])} for faster charging. "
          f"With a {fmt_w(_HUB_PD)} PD-input hub and a {fmt_w(_HUB_PD)} charger the zero-loss ceiling is {fmt_w(_HUB_PD)} — enough on paper for both; "
          f"the actual figure depends on the hub reserve, which the seller does not print (unverified)."},
    {"q": "What is a hub's PD input and PD passthrough?",
     "a": "PD input is the maximum charger wattage the hub's USB-C power input accepts. PD passthrough is the power the hub forwards to the host laptop — "
          "it is less than the input because the hub controller and its ports consume part of it. A hub that lists a 100 W PD input caps any charger above 100 W."},
    {"q": "Why does a 100 W charger only give my MacBook about 85 W through a hub?",
     "a": "The hub keeps a reserve for itself and its ports (commonly quoted as roughly 10–15 W for 100 W hubs). That figure is vendor-specific and not printed "
          "on the seller pages measured here, so this site does not estimate it — enter the reserve stated in your hub's manual to model the delivered wattage."},
    {"q": "Is it better to charge the MacBook directly instead of through the hub?",
     "a": f"Direct charging skips the hub reserve: a charger plugged straight into the laptop can deliver up to its PD output (subject to the cable — a 5 A E-Marker "
          f"cable is required above {fmt_w(USB_PD['e_marker_required_above_w'])}). Charge through the hub when you need the hub's ports; use the laptop's own charger when you need the fastest charge. "
          f"A {fmt_w(_MBP['max_w'])} MacBook Pro 14 needs a charger whose PD output covers {fmt_w(_MBP['max_w'])} even before the hub reserve."},
]

NO_DISPLAY_FAQ_EN = [
    {"q": "Why does my USB-C monitor say no signal when I connect it to my laptop?",
     "a": "The most common causes are: a USB-C charge cable that is USB 2.0-class (0.48 Gbps) and cannot carry DisplayPort Alt Mode video; a laptop USB-C port "
          "without DisplayPort Alt Mode; the wrong input selected on the monitor; or a hub whose HDMI rating is below the monitor's resolution/refresh rate. "
          "Test the cable and the laptop-to-monitor direct connection first."},
    {"q": "Does every USB-C port carry video?",
     "a": "No. Only USB-C ports that support DisplayPort Alt Mode (or Thunderbolt/USB4) carry video. Seller pages in this catalog rarely print whether a port does, "
          "so the troubleshooter marks it unverified and asks you to check the laptop manual."},
    {"q": "Why do two monitors on one USB-C dock mirror each other on a MacBook?",
     "a": "macOS does not support DisplayPort MST for two independent extended displays over one USB-C DP Alt Mode link — they mirror. Use a Thunderbolt 3/4/5 or USB4 "
          "dock (two separate DisplayPort tunnels) or a DisplayLink dock (needs the DisplayLink Manager driver)."},
    {"q": "How much bandwidth does a 4K 60 Hz or 4K 120 Hz monitor need?",
     "a": f"4K@60 Hz at 8-bit 4:4:4 needs about {fmt_gbps(display_bandwidth_gbps(3840, 2160, 60))} of video data — inside DisplayPort 1.4 HBR3 "
          f"({fmt_gbps(DP_LINKS['dp14_hbr3']['data_gbps'])}). 4K@120 Hz needs about {fmt_gbps(display_bandwidth_gbps(3840, 2160, 120))} and exceeds one HBR3 link, "
          f"so it needs DSC (Display Stream Compression) or a lower refresh rate. A cable or hub rated 4K@30 Hz will not show a 4K@60 Hz mode."},
    {"q": "Should I connect through the hub or directly to the monitor?",
     "a": "For troubleshooting, connect the laptop directly to the monitor first. If that works, the hub (video rating, data rate or power) is the cause — connect the hub's "
          "PD charger, check its HDMI/DisplayPort output rating, or use a hub that lists the monitor's resolution and refresh rate."},
]

CCC_FAQ_EN = [
    {"q": "What is the CCC (3C) mark on a power bank?",
     "a": "CCC (China Compulsory Certification, 3C in Chinese) is China's mandatory market-access mark. SAMR Announcement No. 10 of 2023 put lithium-ion batteries and "
          "power banks under CCC management: applications opened 1 Aug 2023 and from 1 Aug 2024 a power bank without a CCC certificate and mark may not be manufactured, sold, "
          "imported or used in business activities in China (standards GB 4943.1-2022 and GB 31241-2022)."},
    {"q": "Can I take a power bank without a 3C/CCC mark on a flight in China?",
     "a": f"No — since {CCC_RULES['caac_domestic_rule_from']} the Civil Aviation Administration of China (CAAC) prohibits passengers from carrying power banks without a 3C "
          f"(CCC) mark, with an unclear mark, or of a recalled model/batch on domestic flights (境内航班). A valid clear mark on the body is required."},
    {"q": "Does the CCC rule apply to international flights departing China?",
     "a": "The CAAC notice of 28 Jun 2025 is worded for domestic flights (境内航班). For international flights departing China, the airline's and destination's rules apply; "
          "whether a CCC mark is required is not stated in that notice — the checker marks it unknown and tells you to confirm with your airline."},
    {"q": "How do I get a power bank on a plane in general (100 Wh / 160 Wh)?",
     "a": f"Power banks must be in carry-on baggage (never checked), at most {AIRLINE['max_powerbanks_per_person']} per person since 27 Mar 2026. Up to "
          f"{fmt_wh_limit(AIRLINE['no_approval_max_wh'])} no airline approval is needed; {fmt_wh_limit(AIRLINE['no_approval_max_wh'])}–{fmt_wh_limit(AIRLINE['approval_max_wh'])} needs airline approval (until 31 Dec 2026) "
          f"and from 1 Jan 2027 (IATA DGR 68) power banks over {fmt_wh_limit(AIRLINE['no_approval_max_wh'])} are forbidden; above {fmt_wh_limit(AIRLINE['approval_max_wh'])} is forbidden now. "
          f"Wh = mAh ÷ 1000 × {fmt_v(AIRLINE['default_voltage_v'])}."},
    {"q": "How can I verify a power bank's CCC certificate?",
     "a": f"The certificate is checked on the official {CCC_RULES['verify_platform']} (a free public service). This site cannot query the certificate for you — "
          f"the measured catalog (a Korean retailer) does not print CCC status for any power bank, so CCC status stays unknown here and you confirm it on the body mark and the official platform."},
]

SAMSUNG_PPS_FAQ_EN = [
    {"q": "What charger does Samsung 45 W Super Fast Charging 2.0 need?",
     "a": "A USB-C PD charger that supports PPS (Programmable Power Supply) and delivers 45 W. Samsung's own 45 W EP-T4511 prints PPS 5–20 V / 2.25 A and "
          "Samsung says Super Fast Charging 2.0 is based on use with a 45 W, 5 A cable; for Galaxy S25 and later models the 3 A in-box cable also enables it. "
          "A high-wattage charger without PPS falls back to standard charging."},
    {"q": "Does a 25 W Samsung charger need PPS too?",
     "a": "Yes. Super Fast Charging (25 W) is Samsung's PPS-based mode: the 25 W EP-T2510 prints PDO 9 V / 2.77 A and PPS 3.3–5.9 V / 3 A, "
          "3.3–11.0 V / 2.25 A. A standard 3 A USB-C cable is sufficient for 25 W."},
    {"q": "Do I need a 5 A cable for 45 W on a Galaxy phone?",
     "a": f"It depends on the model. Samsung states the 45 W mode is based on a 45 W, 5 A cable, and for Galaxy S25 and later the 3 A cable in the box works too. "
          f"Before Galaxy S25, the 45 W mode needed a 5 A (E-Marker) cable — a 3 A cable topped out at 25 W. Above {USB_PD['e_marker_required_above_a']} A a USB-C cable must carry an E-Marker chip."},
    {"q": "Why does my multi-port charger only give 25 W to my Galaxy?",
     "a": "Samsung's multi-port models (EP-T5020, EP-T6530) deliver Super Fast Charging 2.0 only on USB-C port 1 and not when two or more ports are connected. "
          "Other sellers do not print the per-port PPS allocation, so the checker marks per-port split as unverified when several ports are in use."},
    {"q": "My charger has PPS — why do I still not see 'Super fast charging 2.0'?",
     "a": "Check three things: the phone model supports 45 W (e.g. S25+, S25 Ultra, S25 FE); the charger's PPS profile reaches the needed voltage/current "
          "(seller pages here print only a PPS flag, not the range); and the cable meets the current requirement. Also make sure Fast charging is on in "
          "Settings → Battery → Charging settings — the lock screen shows the mode only for the first few seconds."},
]

# MCP 툴 영문 한 줄 설명 (홈 화면용)
TOOL_SHORT_EN: dict[str, str] = {
    "recommend_by_constraints": "Budget, weight, RAM, OS… → ranked picks + rejection reasons + true total cost",
    "verify_option_trap": "FreeDOS, barebone, add/replace options, conditional benefit price, shipping → true total",
    "check_compatibility": "Laptop × monitor USB-C PD & ports, charger output, router line speed & LAN ports",
    "compare_products": "Normalized spec comparison for 2–5 products + use-case scores",
    "search_products": "Keyword, category and price-range search over 252 measured products",
    "get_purchase_links": "Registered Coupang affiliate links + source URLs + required disclosure",
    "solve_charging_compatibility": "15 device profiles × measured charger specs (PD, PPS, ports, 5 A cable, Wh)",
    "optimize_gear_bundle": "Three charging bundles within budget (cheapest, balanced, highest output)",
    "check_airline_powerbank": "Power bank Wh calculation and 100 Wh / 160 Wh carry-on rules",
    "list_chains": "Compatible gear chains (charger, cable, hub, power bank) + affiliate links + negative proofs",
    "list_categories": "Categories, use cases, constraints and page URLs",
    "find_pin_compatible_alternatives": "SOIC-8 dual op-amp pin-to-pin replacement candidates · 4-grade verdicts + datasheet evidence",
    "verify_replacement": "Directed replacement verdict (mpn_a → mpn_b) with differences, risk codes and evidence",
    "explain_replacement_differences": "Plain-language metric-by-metric differences between two SOIC-8 op-amps",
}


# ---------------------------------------------------------------------------
# 상품 영문 표시명 (시나리오·글로벌 페이지에 등장하는 상품)
# ---------------------------------------------------------------------------

PRODUCT_EN: dict[str, dict[str, Any]] = {
    "cable-1087760": {
        "name": "soopii Thunderbolt 4 240 W cable, S43 [0.4 m]",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker not listed", "0.4 m", "8K@60 Hz"],
    },
    "monitor-1223883": {
        "name": 'Dell P2725QE 27" 4K 100 Hz USB-C monitor',
        "chips": ["27-inch", "4K UHD", "100 Hz", "USB-C", "USB-C PD output not listed", "HDMI ×1"],
    },
    "charger-988497": {
        "name": "Samsung 65 W Trio 3-port charger EP-T6530 (2× USB-C / 1× USB-A)",
        "chips": ["PD up to 65 W", "3 ports", "PPS", "Cable not included"],
    },
    "cable-1371940": {
        "name": "Vesperode BP-UC240W40G USB4 40 Gbps 240 W USB-C cable 8K/60 Hz (1.5 m)",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker not listed"],
    },
    "monitor-1364783": {
        "name": "Samsung ViewFinity S7 S27H710 4K UHD",
        "chips": ["27-inch", "4K UHD", "60 Hz", "No USB-C"],
    },
    "charger-1215877": {
        "name": "GaN 65 W 3-port charger USB-C [DR-PD65 W-T7] (+ USB-C cable included)",
        "chips": ["PD up to 65 W", "3 ports", "PPS", "GaN"],
    },
    "cable-1228561": {
        "name": "Thunderbolt 5 PD 240 W USB-C cable [0.8 m] OWCCBLTB5C",
        "chips": ["Up to 240 W", "5 A", "120 Gbps", "E-Marker"],
    },
    "charger-1236260": {
        "name": "Sinjimoru OPDi GaN PD 100 W 4-port grounded charger (black)",
        "chips": ["PD up to 100 W", "4 ports", "PPS", "GaN", "Cable not included"],
    },
    "cable-1184476": {
        "name": "NETMATE USB 3.1 Gen2 USB-C 5 A 100 W cable 1 m [NM-UCC301PD]",
        "chips": ["Up to 100 W", "5 A", "10 Gbps", "E-Marker", "1 m"],
    },
    "charger-1287204": {
        "name": "Belkin BoostCharge Pro 100 W 3-port GaN charger [WCH016] white",
        "chips": ["PD up to 100 W", "3 ports", "PPS", "GaN"],
    },
    "charger-918886": {
        "name": "Goda GaN 100 W PD charger 20 V 4.5 A USB-C PPS APC QC3.0 [ZX-3U11T]",
        "chips": ["PD up to 100 W", "3 ports", "PPS", "GaN"],
    },
    "cable-1228527": {
        "name": "Hyper USB-C to USB-C 100 W charge/data cable [2 m]",
        "chips": ["Up to 100 W", "5 A", "10 Gbps", "E-Marker not listed"],
    },
    "charger-1125683": {
        "name": "Samsung 20,000 mAh 45 W USB-C power bank [EB-P4520]",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 45 W", "Carry-on allowed (no airline approval)"],
    },
    "router-1397094": {
        "name": "ipTIME BE5100 PLUS (Wi-Fi 7 router)",
        "chips": ["Wi-Fi 7", "Wireless 4,800 Mbps", "Wired 2.5 Gbps", "2 bands", "LAN ×4"],
    },
    "hub-1385864": {
        "name": "NEXI NX-UC71MH 7-in-1 USB-C hub [NX1790]",
        "chips": ["7 ports", "HDMI ×2", "Ethernet", "PD output not listed", "Dual 4K@60 Hz", "10 Gbps"],
    },
    "router-1302707": {
        "name": "ipTIME BE9400QCA tri-band Wi-Fi 7 router",
        "chips": ["Wi-Fi 7", "Wireless 9,400 Mbps", "Wired 2.5 Gbps", "3 bands"],
    },
    "router-1295722": {
        "name": "ASUS TUF Gaming BE9400 (Wi-Fi 7 router)",
        "chips": ["Wi-Fi 7", "Wireless 5,760 Mbps", "Wired 2.5 Gbps", "3 bands"],
    },
    "router-1295721": {
        "name": "ASUS ROG GS-BE7200X (Wi-Fi 7 router)",
        "chips": ["Wi-Fi 7", "Wireless 5,760 Mbps", "Wired 10 Gbps", "2 bands"],
    },
    "router-1347297": {
        "name": "ipTIME BE19000QCA (Wi-Fi 7 router)",
        "chips": ["Wi-Fi 7", "Wireless 11,520 Mbps", "Wired 10 Gbps", "4 bands"],
    },
    "router-1023285": {
        "name": "TP-Link Omada ER707-M2 (2.5 Gbps VPN router)",
        "chips": ["Wi-Fi not listed", "Wired 2.5 Gbps"],
    },
    "charger-1312148": {
        "name": "Nexode retractable-cable PD PPS 165 W 20,000 mAh power bank [U-55987]",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 165 W", "Carry-on allowed (no airline approval)"],
    },
    "charger-1312147": {
        "name": "Nexode retractable-cable 45 W PD PPS 20,000 mAh power bank [U-55988]",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 45 W", "Carry-on allowed (no airline approval)"],
    },
    "charger-1405359": {
        "name": "Prime Power Bank 20,100 mAh 220 W A110B",
        "chips": ["20,100 mAh", "≈74.4 Wh", "PD up to 220 W", "Carry-on allowed (no airline approval)"],
    },
    "charger-1337873": {
        "name": "Samsung 10,000 mAh 25 W dual power bank [EB-P3401]",
        "chips": ["10,000 mAh", "≈37.0 Wh", "PD up to 25 W", "Carry-on allowed (no airline approval)"],
    },
    "hub-1224164": {
        "name": "Ugreen U-35999 6-in-1 4K 60 Hz USB-C hub (2× USB-C, 2× USB-A)",
        "chips": ["6 ports", "HDMI ×1", "No Ethernet", "PD 100 W", "4K@60 Hz", "10 Gbps"],
    },
    "charger-1221060": {
        "name": "Samsung 45 W PD USB-C charger EP-T4511 (black, cable not included)",
        "chips": ["PD up to 45 W", "1 port", "PPS", "Cable not included"],
    },
    "hub-1209300": {
        "name": "UNO U-35998 6-in-1 HDMI PD USB 3.2 hub",
        "chips": ["6 ports", "HDMI ×1", "No Ethernet", "PD 100 W"],
    },
    "hub-1389187": {
        "name": "NEXI NX-6IN1DOCK 6-in-1 dock (Switch / Steam Deck)",
        "chips": ["6 ports", "HDMI ×1", "Ethernet", "PD 100 W"],
    },
    "hub-1154048": {
        "name": "NEXTU DockZone 2297TCH-8K 10-port USB hub",
        "chips": ["10 ports", "HDMI ×1", "Ethernet", "PD 100 W"],
    },
    "hub-1192601": {
        "name": "CableMate CM-C5IN1 5-in-1 USB-C hub [CM4814]",
        "chips": ["5 ports", "HDMI ×1", "Ethernet", "PD 100 W"],
    },
    "tablet-1272832": {
        "name": "Samsung Galaxy Tab S11 Wi-Fi SM-X730N [128GB, gray]",
        "chips": ['10.9-inch', "12GB RAM", "128GB", "8,400 mAh"],
    },
    "tablet-1228119": {
        "name": "Samsung Galaxy Tab S10 FE Wi-Fi [128GB, gray]",
        "chips": ['10.9-inch', "8GB RAM", "128GB", "8,000 mAh", "45 W charging"],
    },
    "tablet-1228107": {
        "name": "Samsung Galaxy Tab S10 FE+ Wi-Fi SM-X620N [128GB, gray]",
        "chips": ['13.1-inch', "8GB RAM", "128GB", "10,090 mAh", "45 W charging"],
    },
    "mini-pc-1210815": {
        "name": "ASUS NUC14MNK15 (Essential Mill Canyon) N150 [barebone]",
        "chips": ["Intel N-series N150"],
    },
    "mini-pc-1218862": {
        "name": "ASUS NUC14MNK35 (Essential Mill Canyon) N355 [barebone]",
        "chips": ["Intel N-series N355"],
    },
    "mini-pc-1387145": {
        "name": "Picopulse Mini PC R7H (Ryzen 7, 16GB/256GB, FreeDOS)",
        "chips": ["AMD Ryzen 7"],
    },
    "mini-pc-1404419": {
        "name": "Beelink EQi13 (i5-13420H / 16GB / 500GB / dual LAN / Wi-Fi 6 / Win 11 Pro)",
        "chips": ["Intel Core i5-13420H"],
    },
    # --- v0.11.0 니치 확장 72종 (충전기·보조배터리·USB-C 케이블·허브·모니터·미니PC·노트북) ---
    "charger-1236496": {
        "name": "BasicGear 140 W PD 3.1 GaN PPS 4-port charger [ZX-4U21T]",
        "chips": ["PD up to 140 W", "4 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1145800": {
        "name": "ALLOKOREA 140 W PD 3.0 GaN PPS 5-port charger [UC5140GPD]",
        "chips": ["Max 140 W", "PD up to 100 W", "5 ports", "GaN", "PPS", "PD 3.0", "Cable not included"],
    },
    "charger-1088698": {
        "name": "Hyper 140 W PD 3.1 GaN PPS 3-port charger [HJG140]",
        "chips": ["PD up to 140 W", "3 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1406425": {
        "name": "McDoDo 140 W PD 3.1 GaN PPS 3-port charger [CH321]",
        "chips": ["PD up to 140 W", "3 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1395471": {
        "name": "BasicGear 140 W PD 3.1 GaN PPS 5-port charger",
        "chips": ["PD up to 140 W", "5 ports", "GaN", "PPS", "PD 3.1"],
    },
    "charger-1138920": {
        "name": "Belkin 200 W PD 3.1 GaN PPS 4-port charger [WCH015kr]",
        "chips": ["Max 200 W", "PD up to 140 W", "4 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1252101": {
        "name": "Ugreen 300 W PD 3.1 GaN PPS 5-port charger [CD333]",
        "chips": ["Max 300 W", "PD up to 140 W", "5 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1312149": {
        "name": "Ugreen 500 W PD 3.1 GaN PPS 6-port charger [U-6529]",
        "chips": ["Max 500 W", "PD up to 240 W", "6 ports", "GaN", "PPS", "PD 3.1", "Cable not included"],
    },
    "charger-1321128": {
        "name": "HAVIT 240 W GaN PPS 6-port charger",
        "chips": ["PD up to 240 W", "6 ports", "GaN", "PPS", "Cable not included"],
    },
    "charger-1242216": {
        "name": "Britz 100 W PD 3.0 GaN PPS 4-port charger [BZ-PD100W]",
        "chips": ["PD up to 100 W", "4 ports", "GaN", "PPS", "PD 3.0", "Cable not included"],
    },
    "charger-1105075": {
        "name": "NETMATE 100 W PD 3.0 GaN PPS 4-port charger [NM-GN100W]",
        "chips": ["PD up to 100 W", "4 ports", "GaN", "PPS", "PD 3.0", "Cable not included"],
    },
    "charger-1060279": {
        "name": "UM2 200 W PD 3.0 GaN PPS 5-port charger [GAN2-LCD220W]",
        "chips": ["Max 200 W", "PD up to 100 W", "5 ports", "GaN", "PPS", "PD 3.0", "Cable not included"],
    },
    "charger-1312145": {
        "name": "Ugreen 200 W PD 3.0 GaN PPS 8-port charger [X766]",
        "chips": ["Max 200 W", "PD up to 100 W", "8 ports", "GaN", "PPS", "PD 3.0", "Cable not included"],
    },
    "charger-1274293": {
        "name": "Hagibis 200 W PD 3.0 GaN 5-port charger [PD-085PT]",
        "chips": ["Max 200 W", "PD up to 100 W", "5 ports", "GaN", "PD 3.0", "Cable not included"],
    },
    "charger-1265539": {
        "name": "Ugreen 100 W PD PPS 20,000 mAh power bank",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 100 W", "PPS", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1234123": {
        "name": "Ugreen 130 W PD PPS 20,000 mAh power bank",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 130 W", "PPS", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1233878": {
        "name": "Ugreen 145 W PD PPS 25,000 mAh power bank [U-90597]",
        "chips": ["25,000 mAh", "≈92.5 Wh", "PD up to 145 W", "PPS", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1207423": {
        "name": "Voltmax 140 W PD 24,000 mAh power bank [PB-0201]",
        "chips": ["24,000 mAh", "≈88.8 Wh", "PD up to 140 W", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1313053": {
        "name": "Vention 200 W PD PPS 27,000 mAh power bank",
        "chips": ["27,000 mAh", "≈99.9 Wh", "PD up to 200 W", "PPS", "2 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1202557": {
        "name": "Sharge 170 W PD 24,000 mAh power bank [Shargeek170]",
        "chips": ["24,000 mAh", "≈88.8 Wh", "PD up to 170 W", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1382157": {
        "name": "Belkin 240 W PD 27,000 mAh power bank (built-in cable)",
        "chips": ["27,000 mAh", "≈99.9 Wh", "PD up to 240 W", "2 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1313055": {
        "name": "Vention 140 W PD PPS 20,000 mAh power bank",
        "chips": ["20,000 mAh", "≈74.0 Wh", "PD up to 140 W", "PPS", "2 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1336697": {
        "name": "Voltme 205 W PD PPS 25,000 mAh power bank",
        "chips": ["25,000 mAh", "≈92.5 Wh", "PD up to 205 W", "PPS", "3 ports", "Carry-on allowed (no airline approval)"],
    },
    "charger-1321919": {
        "name": "ALLOKOREA 35 W PD 10,000 mAh power bank (built-in cable)",
        "chips": ["10,000 mAh", "≈37.0 Wh", "PD up to 35 W", "1 port", "Carry-on allowed (no airline approval)"],
    },
    "cable-1240533": {
        "name": "NEXI 40 Gbps 240 W USB-C cable [NX1527] (0.5 m), 8K@60 Hz",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker", "0.5 m", "8K@60 Hz"],
    },
    "cable-1390832": {
        "name": "COMQ 40 Gbps 240 W USB-C cable [CQ-USB405] (0.5 m), 8K@60 Hz",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker", "0.5 m", "8K@60 Hz"],
    },
    "cable-1134592": {
        "name": "MBF 40 Gbps 240 W USB-C cable [MBF-U40-05] (0.5 m), 8K@60 Hz",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker", "0.5 m", "8K@60 Hz"],
    },
    "cable-1144689": {
        "name": "CodeWay 40 Gbps 240 W USB-C cable [DG7474-1.2M] (1.2 m), 8K",
        "chips": ["Up to 240 W", "40 Gbps", "E-Marker", "1.2 m", "8K"],
    },
    "cable-968986": {
        "name": "EZNET 40 Gbps 240 W USB-C cable [NEXT-TBT4018-40G] (1.8 m), 8K",
        "chips": ["Up to 240 W", "5 A", "40 Gbps", "E-Marker not listed", "1.8 m", "8K"],
    },
    "cable-1383405": {
        "name": "Ugreen 40 Gbps 240 W USB-C cable [U-65175] (1 m)",
        "chips": ["Up to 240 W", "40 Gbps", "E-Marker not listed", "1 m"],
    },
    "cable-1174820": {
        "name": "Baseus 40 Gbps 240 W USB-C cable [USB4] (1 m), 8K@60 Hz",
        "chips": ["Up to 240 W", "40 Gbps", "E-Marker not listed", "1 m", "8K@60 Hz"],
    },
    "cable-1380928": {
        "name": "KOSY 120 Gbps 240 W USB-C cable (1 m)",
        "chips": ["Up to 240 W", "120 Gbps", "E-Marker not listed", "1 m"],
    },
    "cable-1347563": {
        "name": "MobiQ 120 Gbps 240 W USB-C cable [EM-TB5TW0.5M] (0.5 m)",
        "chips": ["Up to 240 W", "120 Gbps", "E-Marker not listed", "0.5 m"],
    },
    "cable-1224579": {
        "name": "Belkin 120 Gbps 240 W USB-C cable [INZ005qc] (1 m), 4K",
        "chips": ["Up to 240 W", "120 Gbps", "E-Marker not listed", "1 m", "4K"],
    },
    "cable-1268037": {
        "name": "Ytek 80 Gbps 240 W USB-C cable [YT-U4V2-050] (0.5 m)",
        "chips": ["Up to 240 W", "80 Gbps", "E-Marker", "0.5 m"],
    },
    "cable-1359141": {
        "name": "Ytek 80 Gbps 240 W USB-C cable [YT-U4V2-018M] (0.18 m), 8K",
        "chips": ["Up to 240 W", "80 Gbps", "E-Marker", "0.18 m", "8K"],
    },
    "cable-1207505": {
        "name": "CableTime 0.48 Gbps 240 W USB-C cable (2 m)",
        "chips": ["Up to 240 W", "5 A", "0.48 Gbps", "E-Marker", "2 m"],
    },
    "cable-1243383": {
        "name": "Vegiz 40 Gbps 240 W USB-C cable (2 m)",
        "chips": ["Up to 240 W", "40 Gbps", "E-Marker", "2 m"],
    },
    "hub-1406966": {
        "name": "NEXI 11-port USB-C dock [NX-11DOCK-LED]",
        "chips": ["11 ports", "HDMI ×2", "Ethernet", "PD 100 W", "Dual 4K@60 Hz", "10 Gbps", "Card reader"],
    },
    "hub-1213958": {
        "name": "EZNET 7-port USB-C hub [2371TCH-DUAL]",
        "chips": ["7 ports", "HDMI ×2", "Ethernet", "PD 100 W", "Dual 4K@60 Hz", "5 Gbps"],
    },
    "hub-1308449": {
        "name": "Anyzone 7-port USB-C hub [ANY-HUB6]",
        "chips": ["7 ports", "HDMI ×1", "No Ethernet", "PD 100 W", "4K@60 Hz", "5 Gbps", "Card reader"],
    },
    "hub-1216663": {
        "name": "Ugreen 10-port USB-C dock [U-45366]",
        "chips": ["10 ports", "HDMI ×2", "Ethernet", "PD 100 W", "4K@60 Hz", "10 Gbps", "Card reader"],
    },
    "hub-1119333": {
        "name": "NETMATE 11-port USB-C dock [NM-TCD04]",
        "chips": ["11 ports", "HDMI ×1", "Ethernet", "PD 100 W", "4K@60 Hz", "10 Gbps", "Card reader"],
    },
    "hub-1195433": {
        "name": "NETMATE 9-port USB-C dock [NM-TCD13B]",
        "chips": ["9 ports", "HDMI ×1", "Ethernet", "PD 100 W", "8K@30 Hz", "10 Gbps", "Card reader"],
    },
    "hub-986542": {
        "name": "Ugreen 7-port USB-C hub [U-60515]",
        "chips": ["7 ports", "HDMI ×1", "Ethernet", "PD 100 W", "4K@60 Hz", "5 Gbps", "Card reader"],
    },
    "hub-1406923": {
        "name": "j5create 12-port USB-C hub [JCD367]",
        "chips": ["12 ports", "HDMI ×1", "Ethernet", "PD output not listed", "4K", "5 Gbps", "Card reader"],
    },
    "hub-1089545": {
        "name": "IX 9-port USB-C hub [IX-U31M9-M2]",
        "chips": ["9 ports", "HDMI ×1", "Ethernet", "PD 100 W", "4K@60 Hz", "10 Gbps", "Card reader"],
    },
    "hub-1186459": {
        "name": "Vention 11-port USB-C dock",
        "chips": ["11 ports", "HDMI ×1", "Ethernet", "PD 100 W", "8K", "10 Gbps", "Card reader"],
    },
    "hub-1365516": {
        "name": "Ugreen 12-port USB-C hub [U-55767]",
        "chips": ["12 ports", "HDMI ×1", "Ethernet", "PD output not listed", "10 Gbps", "Card reader"],
    },
    "hub-1291208": {
        "name": "Belkin 5-port USB-C hub [AVC021]",
        "chips": ["5 ports", "HDMI ×1", "No Ethernet", "PD output not listed", "4K@60 Hz", "10 Gbps"],
    },
    "hub-1347756": {
        "name": "Belkin 6-port USB-C hub [INC027]",
        "chips": ["6 ports", "HDMI ×1", "Ethernet", "PD output not listed", "10 Gbps", "Card reader"],
    },
    "hub-1195340": {
        "name": "Belkin 11-port USB-C dock [INC020qc]",
        "chips": ["11 ports", "HDMI ×1", "Ethernet", "PD output not listed", "10 Gbps", "Card reader"],
    },
    "monitor-1251494": {
        "name": "LG UltraFine 27UP850K 27\" 4K UHD 60 Hz IPS monitor",
        "chips": ["27-inch", "4K UHD", "60 Hz", "IPS panel", "USB-C", "USB-C PD 90 W", "HDMI ×1", "HDR10"],
    },
    "monitor-1294394": {
        "name": "Crossover 32UCA950 ProArt 32\" 4K UHD 60 Hz IPS monitor",
        "chips": ["32-inch", "4K UHD", "60 Hz", "IPS panel", "USB-C", "USB-C PD 65 W", "HDMI ×2"],
    },
    "monitor-1292746": {
        "name": "Crossover 32UCA9 ProArt 32\" 4K UHD 60 Hz IPS monitor",
        "chips": ["32-inch", "4K UHD", "60 Hz", "IPS panel", "USB-C", "USB-C PD 15 W", "HDMI ×2"],
    },
    "monitor-1288112": {
        "name": "AOC U27B3C 27\" 4K UHD 60 Hz IPS monitor",
        "chips": ["27-inch", "4K UHD", "60 Hz", "IPS panel", "USB-C", "USB-C PD 65 W", "HDR10"],
    },
    "monitor-1202543": {
        "name": "LG UltraHD 27US500 27\" 4K UHD 60 Hz IPS monitor",
        "chips": ["27-inch", "4K UHD", "60 Hz", "IPS panel", "No USB-C", "HDMI ×1", "HDR10"],
    },
    "monitor-1368349": {
        "name": "Samsung ViewFinity S7 LS32H701 32\" 4K UHD 60 Hz VA monitor",
        "chips": ["32-inch", "4K UHD", "60 Hz", "VA panel", "No USB-C", "HDMI ×1", "HDR10"],
    },
    "monitor-1302447": {
        "name": "BITM Newsync 3277UHD 32\" 4K UHD 60 Hz IPS monitor",
        "chips": ["32-inch", "4K UHD", "60 Hz", "IPS panel", "No USB-C", "HDMI ×1"],
    },
    "monitor-1306145": {
        "name": "Hansung TFG27U06P2 27\" 4K UHD 60 Hz IPS monitor",
        "chips": ["27-inch", "4K UHD", "60 Hz", "IPS panel", "No USB-C"],
    },
    "mini-pc-1187282": {
        "name": "IPCNUC NUC-5 (i5-1235U, Wi-Fi 6) [barebone]",
        "chips": ["Intel i5-1235U", "Barebone (no RAM/SSD/OS)", "Wi-Fi 6", "2500 Mbps LAN"],
    },
    "mini-pc-1231865": {
        "name": "IPCNUC NUC-1 Zero (N100, fanless Wi-Fi 6) [barebone]",
        "chips": ["Intel N100", "Barebone (no RAM/SSD/OS)", "Wi-Fi 6", "1000 Mbps LAN"],
    },
    "mini-pc-1187283": {
        "name": "IPCNUC NUC-1 (N100, Wi-Fi 6) [barebone]",
        "chips": ["Intel N100", "Barebone (no RAM/SSD/OS)", "Wi-Fi 6", "1000 Mbps LAN"],
    },
    "mini-pc-1237717": {
        "name": "ASUS NUC 15 Pro Tall NUC15CRHU7 (Core Ultra 7 255H) [barebone]",
        "chips": ["Intel Ultra 7 255H", "Barebone (no RAM/SSD/OS)", "Wi-Fi 7", "2500 Mbps LAN", "Thunderbolt / USB4"],
    },
    "mini-pc-1237719": {
        "name": "ASUS NUC 15 Pro Slim NUC15CRKU7 (Core Ultra 7 255H) [barebone]",
        "chips": ["Intel Ultra 7 255H", "Barebone (no RAM/SSD/OS)", "Wi-Fi 7", "2500 Mbps LAN", "Thunderbolt / USB4"],
    },
    "mini-pc-1213765": {
        "name": "ASUS NUC14MNK97 (Essential Mill Canyon) N97 [barebone]",
        "chips": ["Intel N97", "Barebone (no RAM/SSD/OS)", "Wi-Fi 6E", "2500 Mbps LAN"],
    },
    "mini-pc-1401538": {
        "name": "ASUS ExpertCenter PN54-S1 (Ryzen 5 220) [barebone]",
        "chips": ["AMD Ryzen 5-220", "Barebone (no RAM/SSD/OS)", "Wi-Fi 7", "Thunderbolt / USB4"],
    },
    "mini-pc-1401559": {
        "name": "Geekom A9 MAX (Ryzen AI 9 HX470) [barebone]",
        "chips": ["AMD Ryzen AI 9 HX470", "Barebone (no RAM/SSD/OS)", "2500 Mbps LAN"],
    },
    "laptop-1328496": {
        "name": "ASUS Zenbook 14 OLED UX3405CA (Intel Ultra 5-225H / 16 GB / 512 GB / Windows 11 Home)",
        "chips": ["Intel Ultra 5-225H", "16 GB RAM", "512 GB SSD", "14-inch", "60 Hz", "OLED", "1.3 kg"],
    },
    "laptop-1317267": {
        "name": "ASUS Zenbook S14 OLED UX5406AA (Intel Ultra 9-386H / 32 GB / 1024 GB / Windows 11 Home)",
        "chips": ["Intel Ultra 9-386H", "32 GB RAM", "1024 GB SSD", "14-inch", "120 Hz", "OLED", "1.3 kg"],
    },
    "laptop-1295212": {
        "name": "HP OmniBook 5 16-AF1084TU (Intel Ultra 7-255U / 32 GB / 512 GB / Windows 11 Home)",
        "chips": ["Intel Ultra 7-255U", "32 GB RAM", "512 GB SSD", "16-inch", "60 Hz", "1.8 kg"],
    },
    "laptop-1288124": {
        "name": "Dell Pro 14 Essential PV14250 (Intel Core 5 120U / 8 GB / 512 GB / Windows 11 Pro)",
        "chips": ["Intel Core 5 120U", "8 GB RAM", "512 GB SSD", "14-inch", "1.8 kg"],
    },
}


def brand_en(brand: Any) -> str:
    b = str(brand or "").strip()
    return BRAND_EN.get(b, b)


def en_product(p: dict[str, Any]) -> dict[str, Any]:
    """카탈로그 상품 → 영문 표시명/칩. PRODUCT_EN 에 있으면 그것을, 없으면 스펙 기반 라벨."""
    uid = f"{p['category']}-{p['product_no']}" if "url_id" not in p else p["url_id"]
    hit = PRODUCT_EN.get(uid)
    if hit:
        return {"name": hit["name"], "chips": list(hit.get("chips") or [])}
    return {"name": en_product_label(p), "chips": []}


def en_product_label(p: dict[str, Any]) -> str:
    """영문 표시명이 없는 상품(충전기 등)의 스펙 기반 영문 라벨."""
    uid = f"{p['category']}-{p['product_no']}"
    hit = PRODUCT_EN.get(uid)
    if hit:
        return hit["name"]
    sp = p.get("specs") or {}
    cat = p.get("category")
    brand = brand_en(p.get("brand"))
    model = ""
    m = re.search(r"\[([A-Za-z0-9][A-Za-z0-9\-_./+ ]{2,30})\]", str(p.get("name_ko") or ""))
    if m:
        model = m.group(1).strip()
        # '[1.2m]' / '[0.8M]' / '[100W]' are measurements, not model names
        if re.fullmatch(r"\d+(?:\.\d+)?\s*[A-Za-z]{1,4}", model):
            model = ""
    bits: list[str] = []
    if cat == "charger":
        dt = sp.get("device_type")
        if dt == "보조배터리":
            kind = "Power bank"
            if sp.get("capacity_mah"):
                bits.append(f"{int(sp['capacity_mah']):,} mAh")
        else:
            kind = "PD charger"
        w = sp.get("pd_output_w") or sp.get("max_output_w")
        if w:
            bits.append(f"{int(w)} W")
        if sp.get("ports_total"):
            bits.append(f"{int(sp['ports_total'])}-port")
        if sp.get("pps") is True:
            bits.append("PPS")
        if sp.get("gan") is True:
            bits.append("GaN")
    elif cat == "cable":
        kind = "USB-C cable"
        if sp.get("max_power_w"):
            bits.append(f"{int(sp['max_power_w'])} W")
        if sp.get("max_current_a"):
            bits.append(f"{sp['max_current_a']} A")
        if sp.get("length_m"):
            bits.append(f"{sp['length_m']} m")
    elif cat == "hub":
        kind = "USB-C hub"
        if sp.get("ports_total"):
            bits.append(f"{int(sp['ports_total'])}-port")
    elif cat == "monitor":
        kind = "Monitor"
        if sp.get("screen_inch"):
            bits.append(f"{sp['screen_inch']:g}-inch")
    elif cat == "router":
        kind = "Router"
        if sp.get("wifi_standard"):
            bits.append(str(sp["wifi_standard"]))
    elif cat == "laptop":
        kind = "Laptop"
    elif cat == "tablet":
        kind = "Tablet"
    else:
        kind = str(CATEGORY_EN.get(cat, {}).get("name") or cat or "Product").rstrip("s")
    head = " ".join(x for x in [brand, kind] if x)
    label = head + ((" " + " ".join(bits)) if bits else "")
    if model:
        label += f" ({model})"
    return label


def en_tool_line(name: str) -> str:
    return TOOL_SHORT_EN.get(name, "")


# ---------------------------------------------------------------------------
# 영문 시나리오 콘텐츠 — scenarios.py 의 5개 slug 와 1:1
# ---------------------------------------------------------------------------
# components / alternatives 는 url_id 로 매핑하고, 가격·판정 status 는 한국어
# 시나리오 데이터에서 그대로 가져온다. checks / negative_proofs / faq 는 같은
# 순서의 영문 문장이다.

SCENARIO_EN: dict[str, dict[str, Any]] = {
    # ------------------------------------------------------------------ S1
    "macbook-air-m5-4k60-one-cable": {
        "name": "MacBook Air M5 4K 60 Hz single-cable setup",
        "title": "MacBook Air M5 4K 60 Hz single-cable setup — Thunderbolt 4 cable, 4K monitor, 65 W charger | AI Mall",
        "meta_description": "Connect a MacBook Air (M5) to a 4K 60 Hz monitor with one USB-C cable: an 8K@60 Hz 240 W Thunderbolt 4 "
                            "cable, a USB-C 4K monitor and a 65 W PD charger, verified with measured specs and true total cost.",
        "hook": "One USB-C cable for 4K 60 Hz video and data. The monitor's USB-C PD output isn't listed, so a separate 65 W "
                "charger guarantees laptop charging.",
        "profile_note": "MacBook Air profile (reference): 35 W min · 70 W rated max · USB-C PD · PPS not required.",
        "answer": [
            "To connect a MacBook Air to a 4K 60 Hz monitor with a single cable you need ① a USB-C cable rated for 4K@60 Hz "
            "(DisplayPort Alt Mode) and ② a 4K monitor with a USB-C input. This setup pairs an 8K@60 Hz · 40 Gbps · 240 W "
            "Thunderbolt 4 cable (₩11,400) with the 27-inch 4K 100 Hz USB-C monitor Dell P2725QE (₩579,000).",
            "The monitor's USB-C PD output (W) is not listed on its product page, so it is marked 'unverified'. Rather than "
            "assuming the monitor charges the laptop, a 65 W PD charger (₩44,900) is included — ₩635,300 total (true total "
            "cost, laptop excluded).",
        ],
        "who": [
            "You want to drive a 27-inch 4K monitor from a MacBook Air (M2/M3/M4/M5) with one cable.",
            "You'd rather not buy separate charging and video cables.",
            "You want to avoid hubs or cables that fall back to 4K@30 Hz.",
        ],
        "components": {
            "cable-1087760": {
                "role": "4K60 single cable",
                "why": "USB-C cable rated Thunderbolt 4 · 240 W · 40 Gbps · 8K@60 Hz. Carries video (DP Alt Mode), 240 W power and "
                       "40 Gbps data over one cable.",
            },
            "monitor-1223883": {
                "role": "4K USB-C monitor",
                "why": "27-inch 4K UHD IPS 100 Hz with a USB-C input and a built-in USB hub — receives video and data over a "
                       "single USB-C cable.",
            },
            "charger-988497": {
                "role": "65 W PD charger",
                "why": "65 W PD · PPS · 3 ports (2× USB-C + 1× USB-A). Since the monitor's USB-C PD output is not listed, this "
                       "charger guarantees laptop power.",
            },
        },
        "checks_summary": "Cable video output, monitor 4K 60 Hz, USB-C port and charger output all pass. Note the 0.4 m cable "
                          "length and the unlisted monitor USB-C PD output.",
        "checks_overall_label": "Compatible with caveats",
        "checks": [
            {"check": "Cable video output",
             "detail": "Cable rated 8K@60 Hz · 40 Gbps (Thunderbolt 4) — enough for 4K@60 Hz. (USB 2.0 charge-only cables may "
                       "not carry video.)"},
            {"check": "Monitor resolution & refresh rate",
             "detail": "3840×2160 (4K UHD) · 100 Hz · IPS — a panel capable of 4K 60 Hz output."},
            {"check": "Monitor USB-C port",
             "detail": "USB-C port present · built-in USB hub — video and data over one USB-C cable."},
            {"check": "Monitor USB-C PD output",
             "detail": "USB-C PD output (W) is not listed on the product page, so charging power cannot be confirmed (not "
                       "estimated). Don't assume the monitor charges the laptop — use the separate 65 W charger."},
            {"check": "Cable length",
             "detail": "0.4 m — only enough if the laptop sits right beside the monitor stand or arm. To route behind the "
                       "desk, choose the 1.5 m cable (Vesperode BP-240W40G, ₩12,900)."},
            {"check": "USB-C ports", "detail": "2× USB-C ports (3 ports total)"},
            {"check": "Output meets requirement",
             "detail": "Charger PD/max output 65 W ≥ required max 35 W — MacBook Air (M2/M3) (needs 35 W)."},
            {"check": "Max charging speed",
             "detail": "65 W charges normally, but is below the device's rated max 70 W, so it won't reach peak speed."},
            {"check": "Cable", "detail": "Cable rating (240 W) supports the charger output (65 W)."},
        ],
        "negative_proofs": [
            {"title": "Charge-only C-to-C (USB 2.0) cables may not do 4K 60 Hz",
             "detail": "0.48 Gbps-class charge cables often don't support DisplayPort Alt Mode video. Choose a cable rated "
                       "10 Gbps+ data with video output (4K@60 Hz / 8K@60 Hz)."},
            {"title": "A 4K 60 Hz monitor without USB-C can't do single-cable",
             "detail": "Samsung ViewFinity S7 S27H710 4K (₩329,000) has only HDMI/DP, so one USB-C cable won't work. Monitors "
                       "without USB-C need an HDMI cable or hub as well."},
            {"title": "0.4 m cable may be too short for your desk",
             "detail": "0.4 m leaves room only right beside the stand or arm. If you route the cable behind the desk or the "
                       "monitor sits far, go up to 1.5 m (Vesperode, ₩12,900)."},
            {"title": "Monitor USB-C PD output unlisted — laptop charging not guaranteed",
             "detail": "This monitor's product page lists no USB-C PD output (W). Don't assume the monitor charges the "
                       "MacBook Air; charge separately with a 65 W charger."},
            {"title": "External display support varies by MacBook Air model and lid state",
             "detail": "MacBook Air external display limits differ with the lid open or closed. Check Apple's official specs "
                       "for the M5 (the charging profile is a reference value)."},
            {"title": "Laptop not included in the total",
             "detail": "This total is the true total cost of the cable, monitor and charger only. The laptop is priced "
                       "separately."},
        ],
        "loss_avoidance": [
            "A 4K@30 Hz hub or cable drops even a 60 Hz monitor to 30 Hz and makes the mouse stutter — this setup only picks "
            "cables rated 4K@60 Hz or higher.",
            "A charge-only (USB 2.0) cable shows 'No signal' on the monitor — one 40 Gbps · 8K@60 Hz cable handles video, data "
            "and power together.",
            "Many USB-C monitors don't list PD output, so matching the charger at the same time avoids laptop power worries.",
            "0.4 m (₩11,400) is the cheapest, but some desk layouts need 1.5 m (₩12,900) — check your desk first.",
        ],
        "faq": [
            {"q": "Can a MacBook Air M5 connect to a 4K 60 Hz monitor with one cable?",
             "a": "Yes, provided ① the monitor has a USB-C (DP Alt Mode) input and ② the cable is rated for 4K@60 Hz video. "
                  "This setup pairs an 8K@60 Hz · 40 Gbps Thunderbolt 4 cable with a USB-C 4K monitor."},
            {"q": "Does that one cable also charge the MacBook?",
             "a": "The monitor's USB-C PD output (W) is not listed on the product page, so it is marked unverified. To be "
                  "certain, connect the 65 W PD charger in this set as well; it meets the MacBook Air's 35 W minimum."},
            {"q": "What causes 4K 60 Hz to drop to 30 Hz?",
             "a": "The usual causes are ① a hub limited to 4K@30 Hz, ② a charge-only cable that doesn't carry video, or ③ a "
                  "monitor HDMI port at 1.4 (4K@30 Hz). Match the cable's video rating (4K@60 Hz / 8K@60 Hz) and the hub's "
                  "max_video to 4K@60 Hz."},
            {"q": "Isn't a 0.4 m cable too short?",
             "a": "It is fine right beside the monitor, but short for routing behind a desk. A 1.5 m 240 W · 40 Gbps cable "
                  "(Vesperode BP-UC240W40G, ₩12,900) costs only ₩1,500 more."},
        ],
        "alternatives": {
            "cable-1371940": "If you need 1.5 m — 240 W · 40 Gbps · 8K@60 Hz, ₩12,900",
            "monitor-1364783": "Cheapest 4K 60 Hz without USB-C (₩329,000) — HDMI/DP only, so a hub or HDMI cable is needed",
            "charger-1215877": "65 W 3-port with USB-C cable included, ₩15,190 — value pick (verify the bundled cable rating)",
            "cable-1228561": "Thunderbolt 5 0.8 m, 240 W · 120 Gbps · 8K@120 Hz, ₩52,400 — next-gen premium cable",
        },
        "not_in_catalog": [],
        "related": {
            "/for/macbook-air": {"label": "MacBook Air charging set", "note": "Charger, cable, hub and power bank set"},
            "/chain/macbook-air-complete": {"label": "MacBook Air complete chain", "note": "Charger + cable + hub + power bank total"},
            "/guides/monitor-usb-c-charging": {"label": "Monitor USB-C charging guide (Korean)", "note": "How to read PD output (W)"},
            "/guides/thunderbolt-usb4-usbc-difference": {"label": "Thunderbolt vs USB4 vs USB-C (Korean)", "note": "40 Gbps · 120 Gbps · 240 W ratings"},
            "/guides/usb-c-cable-100w-240w": {"label": "USB-C 100 W vs 240 W cables (Korean)", "note": "5 A · E-Marker · 60 W bottleneck"},
        },
    },
    # ------------------------------------------------------------------ S2
    "macbook-galaxy-s25-100w-travel": {
        "name": "One-charger travel setup: MacBook + Galaxy S25 at 100 W",
        "title": "One-charger travel setup: MacBook + Galaxy S25 at 100 W — 100 W PPS 4-port charger, 5 A cable | AI Mall",
        "meta_description": "Charge a MacBook Air (35–70 W) and a Galaxy S25 (25–45 W PPS) with one charger on a trip: a PD 100 W "
                            "PPS 4-port charger and a 5 A E-Marker 100 W USB-C cable, verified against measured specs.",
        "hook": "One PD 100 W · PPS · 4-port charger + a 5 A 100 W cable = charge a MacBook Air and a Galaxy S25 together while "
                "travelling.",
        "profile_note": "Charging profiles (reference): MacBook Air 35 W min · 70 W max / Galaxy S25 25 W min · 45 W max · PPS.",
        "answer": [
            "To charge a MacBook Air (35 W min · 70 W max) and a Galaxy S25 (25 W min · 45 W max, PPS) with a single charger you "
            "need ① PD 100 W or more, ② PPS support and ③ at least two ports. This setup is the Sinjimoru OPDi GaN PD 100 W "
            "4-port charger (₩39,900) plus the NETMATE 5 A 100 W cable (₩10,510) — ₩50,410 total.",
            "The charger's port-by-port power allocation table is not listed on the product page, so it is marked "
            "'unverified'. The caveat that power may be shared when the laptop and phone charge at once is listed under "
            "Negative Proof.",
        ],
        "who": [
            "You travel with a MacBook Air and a Galaxy S25 and want to carry one charger.",
            "You bought a 100 W charger and want to avoid being limited to 60 W by the cable.",
            "Galaxy S25 PPS super fast charging hasn't been working for you.",
        ],
        "components": {
            "charger-1236260": {
                "role": "100 W multi-port charger",
                "why": "PD 100 W · PPS · GaN · 4 ports (3× USB-C + 1× USB-A). One travel charger for a MacBook Air and a "
                       "Galaxy S25 together.",
            },
            "cable-1184476": {
                "role": "5 A 100 W cable",
                "why": "5 A · 100 W · E-Marker · 10 Gbps, 1 m USB-C cable. A 5 A cable keeps the 100 W output from being capped "
                       "at 60 W.",
            },
        },
        "checks_summary": "Output (100 W ≥ 35 W), max speed, PPS, simultaneous ports (4 ≥ 2) and cable (100 W 5 A) all pass. "
                          "Power sharing under simultaneous load and the grounded plug abroad are caveats.",
        "checks_overall_label": "Compatible with caveats",
        "checks": [
            {"check": "Cable 5 A · E-Marker",
             "detail": "5 A · up to 100 W · E-Marker · 1 m · 10 Gbps — carries the 100 W charger output without a bottleneck."},
            {"check": "Galaxy S25 PPS super fast charging",
             "detail": "Charger supports PPS · the Galaxy profile uses PPS-based super fast charging (25 W min · 45 W max) — "
                       "without PPS the top speed is not reached."},
            {"check": "Charger weight (travel)",
             "detail": "246g — reasonable for a 100 W 4-port. A lighter 3-port option (Belkin BoostCharge Pro 100 W, 185g, "
                       "₩79,900) is also available."},
            {"check": "Grounded plug (abroad)",
             "detail": "This charger has a grounded (3-pin) plug — you'll need a country-specific plug adapter when "
                       "travelling."},
            {"check": "USB-C ports", "detail": "3× USB-C ports (4 ports total)"},
            {"check": "Output meets requirement",
             "detail": "Charger PD/max output 100 W ≥ required max 35 W — MacBook Air (M2/M3) (needs 35 W), Galaxy S24/S25 "
                       "(needs 25 W)."},
            {"check": "Max charging speed",
             "detail": "Charger 100 W ≥ device rated max 70 W — full-speed charging is possible (when the cable carries enough "
                       "current)."},
            {"check": "PPS", "detail": "The charger supports PPS — beneficial for PPS-based super fast charging such as Galaxy."},
            {"check": "Simultaneous charging ports",
             "detail": "2 devices, 4 ports total — enough ports."},
            {"check": "Power sharing when charging simultaneously",
             "detail": "The per-port power allocation matrix for multi-port use is not listed on the product page and is "
                       "not estimated. Max output may apply to 'one port only' — check the seller or maker allocation table."},
            {"check": "Cable", "detail": "Cable rating (100 W) supports the charger output (100 W)."},
        ],
        "negative_proofs": [
            {"title": "Power sharing unverified — 100 W may apply to one port only",
             "detail": "Multi-port chargers rarely publish their allocation matrix. Plugging in a MacBook and a Galaxy may "
                       "split the output (e.g. laptop 65 W + phone 25 W — check the maker's table)."},
            {"title": "A 3 A cable caps 100 W at 60 W",
             "detail": "Delivering 100 W needs a 5 A · E-Marker (100 W) or 240 W EPR cable. Any spare C-to-C cable rated 3 A "
                       "(60 W) will hold the MacBook at 60 W."},
            {"title": "A 100 W charger without PPS slows the Galaxy S25",
             "detail": "Galaxy S25 uses PPS-based super fast charging (profile max 45 W). A charger without PPS charges at "
                       "standard PD speed only."},
            {"title": "Grounded plug — needs an adapter abroad",
             "detail": "This charger has a grounded (3-pin) Korean plug. Pack a plug adapter for the country you visit."},
            {"title": "1 m cable may be short if the outlet is far",
             "detail": "When the hotel outlet is far away, add a 2 m cable (Hyper 100 W 2 m, ₩7,400)."},
            {"title": "Charger and cable only (laptop and phone excluded)",
             "detail": "This total is the true total cost of the charger and cable only."},
        ],
        "loss_avoidance": [
            "Connecting a 3 A (60 W) cable to a 100 W charger caps the MacBook at 60 W — the 5 A · E-Marker cable (₩10,510) is "
            "included to use the full 100 W.",
            "A 100 W charger without PPS can't give the Galaxy S25 25 W/45 W super fast charging — we checked PPS before picking.",
            "Carrying two chargers on a trip is extra weight and outlets — one 4-port charger covers laptop, phone, earbuds "
            "and watch.",
            "Power may be shared when charging at once, so when the laptop needs a quick top-up, use one port alone for 100 W.",
        ],
        "faq": [
            {"q": "Can a MacBook Air and a Galaxy S25 be charged together with one charger?",
             "a": "Yes. The PD 100 W · PPS · 4-port charger (Sinjimoru OPDi GaN 100 W, ₩39,900) can host both devices. Note "
                  "that the per-port allocation table is not published, so 100 W is the one-port figure and output may be "
                  "shared when both are connected."},
            {"q": "Does a 100 W charger charge the Galaxy S25 at 45 W?",
             "a": "Galaxy S25 charging speed depends on PPS support and the device's own cap (profile max 45 W; some models "
                  "25 W), not on charger watts alone. This charger supports PPS, so it meets the requirement."},
            {"q": "Is a 5 A cable really necessary?",
             "a": "To use 100 W you need a 5 A · E-Marker cable. A 3 A cable is capped at 60 W. The NETMATE cable here is "
                  "rated 5 A · 100 W · E-Marker (₩10,510)."},
            {"q": "How heavy is the charger for travel?",
             "a": "The OPDi 100 W 4-port is 246g. The lighter Belkin BoostCharge Pro 100 W 3-port (185g, ₩79,900) is an "
                  "alternative if weight matters more."},
        ],
        "alternatives": {
            "charger-1287204": "Belkin 100 W 3-port PD 3.1, 185g, ₩79,900 — lightweight alternative",
            "charger-918886": "Goda 100 W 3-port (2× USB-C + 1× USB-A) PPS, ₩41,400",
            "cable-1228527": "Hyper 100 W 2 m, ₩7,400 — when you need a longer cable",
            "charger-1125683": "20,000 mAh · 45 W power bank (≈74 Wh, carry-on allowed), ₩42,300 — flights and long days",
        },
        "not_in_catalog": [],
        "related": {
            "/for/galaxy-s": {"label": "Galaxy S24/S25 charging set", "note": "25 W PPS reference set"},
            "/for/macbook-air": {"label": "MacBook Air charging set", "note": "35–70 W PD reference"},
            "/guides/pps-galaxy-fast-charging": {"label": "PPS and Galaxy fast charging (Korean)", "note": "25 W/45 W chargers and 5 A cables"},
            "/guides/gan-multiport-charger-ports": {"label": "GaN multi-port power sharing (Korean)", "note": "Splitting 65 W/100 W"},
            "/guides/charging-hub-compatibility": {"label": "Why charger watts alone aren't enough (Korean)", "note": "PD · PPS · 5 A · Wh"},
        },
    },
    # ------------------------------------------------------------------ S3
    "2-5g-internet-wifi7-cat6a-chain": {
        "name": "2.5 Gbps internet + Wi-Fi 7 router + Cat6a wired chain",
        "title": "2.5 Gbps internet + Wi-Fi 7 router + Cat6a chain — 2.5 Gbps wired router and LAN cable rules | AI Mall",
        "meta_description": "Get the most from a 2.5 Gbps internet line: a Wi-Fi 7 router with 2.5 Gbps wired ports, Cat6a LAN "
                            "cable and 2.5 Gbps wired devices. Compare measured router prices, port speeds and band differences.",
        "hook": "To use a 2.5 Gbps line, start with the router's '2.5 Gbps wired port' rating. Cheapest Wi-Fi 7 2.5 Gbps router, plus "
                "Cat6a and switch criteria.",
        "profile_note": "2.5 Gbps wired (2.5GBASE-T) runs up to 100 m over Cat5e or better (IEEE 802.3bz). For 10GBASE-T, "
                        "Cat6a (500 MHz) is recommended.",
        "answer": [
            "To actually use 2.5 Gbps internet you need ① a router whose wired ports (WAN/LAN) are 2.5 Gbps or faster, ② LAN cable "
            "Cat5e or better (Cat6a for 10G), and ③ wired devices whose LAN port is also 2.5G. This setup pairs the "
            "ipTIME BE5100 PLUS (Wi-Fi 7, 2.5 Gbps wired, 4 LAN ports, ₩103,600) with a USB-C hub that has Ethernet, NEXI "
            "NX-UC71MH (₩32,800) — ₩136,400 total.",
            "The Compuzone catalog (252 items) has no LAN cables or 2.5 Gbps switches, so no product links are made for them — "
            "only spec criteria. Wi-Fi 7's 6 GHz band and 2.5 Gbps wired are separate; compare tri-band models in the "
            "alternatives below.",
        ],
        "who": [
            "You subscribed to 2.5 Gbps internet (or a 2.5 Gbps modem) but your router or cable is stuck at 1G.",
            "You're looking for a Wi-Fi 7 router whose wired ports are 2.5G.",
            "You want to connect a NAS, desktop or mini PC over 2.5 Gbps wired Ethernet.",
        ],
        "components": {
            "router-1397094": {
                "role": "Wi-Fi 7 router (2.5 Gbps wired)",
                "why": "Wi-Fi 7 · wired up to 2.5 Gbps · 4 LAN ports · USB · VPN. The cheapest Wi-Fi 7 router that takes a "
                       "2.5 Gbps line (₩103,600).",
            },
            "hub-1385864": {
                "role": "USB-C wired hub",
                "why": "7-port hub (2× HDMI · dual 4K@60 Hz · Ethernet · USB 3.2 10 Gbps) for wiring a laptop or tablet. "
                       "※ Ethernet speed is not listed, so 2.5 Gbps is not guaranteed.",
            },
        },
        "checks_summary": "Wi-Fi 7, 2.5 Gbps wired and 4 LAN ports pass. Cat6a cable, the 2.5 Gbps switch and the USB-C hub's "
                          "Ethernet speed are unverified.",
        "checks_overall_label": "Compatible with caveats",
        "checks": [
            {"check": "Router Wi-Fi generation",
             "detail": "Wi-Fi 7 (802.11be) · 2.4 + 5 GHz dual band · wireless up to 4,800 Mbps."},
            {"check": "Router wired port speed",
             "detail": "Wired up to 2.5 Gbps · 4 LAN ports · 1 WAN port — takes the 2.5 Gbps internet line directly."},
            {"check": "6 GHz band (Wi-Fi 7 tri-band)",
             "detail": "This model is dual-band (2.4 · 5 GHz). If you need 6 GHz, choose the BE9400QCA (₩239,000, tri-band · "
                       "2.5 Gbps)."},
            {"check": "Cat6a LAN cable",
             "detail": "The 252-item Compuzone catalog has no LAN cables or switches, so no product link was made. "
                       "2.5GBASE-T runs up to 100 m over Cat5e or better; Cat6a (500 MHz) is recommended for 10G."},
            {"check": "2.5 Gbps switch (hub)",
             "detail": "There is no 2.5 Gbps switch in the catalog either. If you have three or more wired devices, check a 2.5 Gbps "
                       "switch separately."},
            {"check": "USB-C hub Ethernet speed",
             "detail": "NX-UC71MH has an Ethernet port but does not list its speed (1G/2.5 Gbps), so 2.5 Gbps is not guaranteed "
                       "(often 1 Gbps)."},
        ],
        "negative_proofs": [
            {"title": "The wireless speed in the model name (BE5100) is separate from wired 2.5G",
             "detail": "This model's wireless rating is 4,800 Mbps and its wired ports top out at 2.5 Gbps. If your internet "
                       "line is 1G, 2.5 Gbps wired only helps inside your LAN (NAS ↔ PC)."},
            {"title": "Some Wi-Fi 7 routers are dual-band without 6 GHz",
             "detail": "BE5100 PLUS is 2.4 · 5 GHz dual-band. If you need 6 GHz (Wi-Fi 7 tri-band), choose BE9400QCA (₩239,000) "
                       "or TUF BE9400 (₩299,000)."},
            {"title": "Cat6a LAN cable and 2.5 Gbps switches aren't in the catalog — no links",
             "detail": "The 252-item Compuzone catalog has no LAN cables or switches. 2.5GBASE-T runs up to 100 m over Cat5e "
                       "or better; for 10G choose Cat6a (500 MHz · 10 Gbps)."},
            {"title": "The device at the other end needs a 2.5 Gbps port too",
             "detail": "If a laptop's Ethernet is 1G, plugging into a 2.5 Gbps router still negotiates 1G. USB-C hubs' Ethernet "
                       "is often 1G — check the speed rating (the device candidates below are 2.5 Gbps LAN mini PCs)."},
            {"title": "Avoid Cat5 (100 Mbps) cables",
             "detail": "A single old Cat5 cable behind a wall or desk drops that segment to 100 Mbps. Check the jacket print "
                       "for Cat5e or better."},
            {"title": "Router and hub only (wired devices excluded)",
             "detail": "The 2.5G-capable mini PC or desktop is not included in the total."},
        ],
        "loss_avoidance": [
            "Some Wi-Fi 7 routers still have 1G wired ports — if you brought in a 2.5 Gbps line, check for 'wired up to 2.5G'.",
            "A laptop with 1G LAN drops to 1G on a wired link — add a 2.5 Gbps LAN mini PC (device candidates below) or a 2.5 Gbps NIC.",
            "One Cat5 (100 Mbps) cable can drop the whole run to 100 Mbps — Cat5e or better; Cat6a against 10G.",
            "If you need tri-band (6 GHz), it's the BE9400QCA (₩239,000), not the BE5100 PLUS (₩103,600) — look at device "
            "count and distance first.",
        ],
        "faq": [
            {"q": "I have 2.5 Gbps internet but only get 1G — why?",
             "a": "All three links must support 2.5G: the router's wired ports (WAN/LAN), the LAN cable (Cat5e or better) "
                  "and the connected device's LAN (2.5 Gbps). If any one is 1G, it negotiates at 1G."},
            {"q": "Do I really need a Cat6a cable?",
             "a": "2.5 Gbps (2.5GBASE-T) runs up to 100 m over Cat5e or better, so Cat6a is not mandatory. For 10 Gbps or long "
                  "runs, Cat6a (500 MHz) is recommended. Just avoid Cat5 (100 Mbps) cable."},
            {"q": "Which Wi-Fi 7 routers have 2.5 Gbps wired ports?",
             "a": "In this catalog: ipTIME BE5100 PLUS (₩103,600), BE9400QCA (₩239,000) and TUF Gaming BE9400 (₩299,000) "
                  "list 2.5 Gbps wired; ROG GS-BE7200X (₩279,000) and BE19000QCA (₩479,000) list 10 Gbps wired."},
            {"q": "Can a USB-C hub give me 2.5 Gbps Ethernet?",
             "a": "The USB-C hubs in this catalog don't list Ethernet speed (1G/2.5 Gbps), so 2.5 Gbps can't be guaranteed. Connect "
                  "2.5 Gbps wired through a device with 2.5 Gbps LAN (e.g. a mini PC) or a separate 2.5 Gbps switch/adapter."},
        ],
        "alternatives": {
            "router-1302707": "Tri-band (2.4 · 5 · 6 GHz) · 2.5 Gbps wired, ₩239,000",
            "router-1295722": "TUF Gaming BE9400 — tri-band · 2.5 Gbps wired · 3 LAN ports, ₩299,000",
            "router-1295721": "ROG GS-BE7200X — dual-band · 10 Gbps wired · 5 LAN ports, ₩279,000",
            "router-1347297": "ipTIME BE19000QCA — 4 bands · 10 Gbps wired, ₩479,000",
            "router-1023285": "TP-Link Omada ER707-M2 — 2.5 Gbps · 6 WAN VPN router (no Wi-Fi), ₩272,000",
        },
        "not_in_catalog": [
            {"item": "Cat6a LAN cable",
             "note": "The catalog (252 Compuzone items) has no LAN cables, so no link is given. Buying criteria: Cat6a "
                     "(500 MHz · 10 Gbps · up to 100 m) or Cat5e or better if you only need 2.5G."},
            {"item": "2.5 Gbps switch (hub)",
             "note": "There is no 2.5 Gbps switch in the catalog. With three or more wired devices, choose a 2.5 Gbps switch "
                     "separately (check port count, power adapter and fan)."},
        ],
        "related": {
            "/c/router": {"label": "Router category", "note": "12 measured routers (Korean)"},
            "/guides/router-wifi7-25g-setup": {"label": "Wi-Fi 7 · 2.5 Gbps WAN router guide (Korean)", "note": "Start from your line speed"},
            "/guides/minipc-home-server-nas": {"label": "Mini PC home server / NAS guide (Korean)", "note": "2.5 Gbps LAN · NVMe slots"},
            "/c/mini-pc": {"label": "Mini PC category", "note": "15 models including 2.5 Gbps LAN mini PCs (Korean)"},
        },
        "device_category_name_en": "mini PCs with 2.5 Gbps LAN",
    },
    # ------------------------------------------------------------------ S4
    "flight-100wh-laptop-powerbank": {
        "name": "Airline-legal sub-100 Wh laptop power bank + cable set",
        "title": "Sub-100 Wh airline laptop power bank + cable set — 20,000 mAh (74 Wh) · 45 W | AI Mall",
        "meta_description": "A power bank to charge a laptop on a plane: 20,000 mAh ≈ 74 Wh (allowed in carry-on without "
                            "approval), 45 W PD output and a 5 A E-Marker cable, verified with the Wh formula.",
        "hook": "20,000 mAh = about 74 Wh → carry-on allowed without airline approval. PD 45 W charges a MacBook Air; 5 A cable "
                "included.",
        "profile_note": "Wh = mAh ÷ 1000 × V (3.7 V reference). Airline and country rules vary; as a general rule power banks "
                        "are forbidden in checked baggage and allowed in carry-on only.",
        "answer": [
            "The carry-on limit for power banks is in Wh, not mAh. Wh = mAh ÷ 1000 × 3.7 V gives about 74.0 Wh for "
            "20,000 mAh — at or below 100 Wh, so it is allowed in carry-on (hand) baggage without airline approval. This set "
            "is a 20,000 mAh · PD 45 W · PPS power bank (₩42,300) plus the NETMATE 5 A · 100 W cable (₩10,510) — ₩52,810 "
            "total.",
            "45 W meets the MacBook Air's 35 W minimum but falls short of its rated 70 W max, so it is 'charges normally, not "
            "at top speed'. For top speed, see the 165 W · 20,000 mAh (74 Wh, ₩89,900) alternative.",
        ],
        "who": [
            "You want to charge a laptop from a power bank on long flights or business trips.",
            "You want to convert mAh labels like 20000 mAh or 27000 mAh into Wh to check carry-on eligibility.",
            "You're unsure whether the power bank output (45 W) matches the cable rating.",
        ],
        "components": {
            "charger-1125683": {
                "role": "Laptop power bank",
                "why": "20,000 mAh → about 74.0 Wh (at 3.7 V) · PD 45 W · PPS · 3× USB-C · 402g. At or below 100 Wh, so carry-on "
                       "without airline approval.",
            },
            "cable-1184476": {
                "role": "5 A 100 W cable",
                "why": "5 A · 100 W · E-Marker · 10 Gbps, 1 m USB-C cable. Carries the 45 W power bank output without a "
                       "bottleneck, and works later with 100 W chargers.",
            },
        },
        "checks_summary": "74.0 Wh (≤100 Wh) · carry-on allowed · 45 W ≥ 35 W · cable 100 W 5 A. Note 45 W < rated 70 W (not top "
                          "speed) and the 402g weight.",
        "checks_overall_label": "Compatible — enough to charge",
        "checks": [
            {"check": "Power bank capacity · Wh",
             "detail": "20,000 mAh ÷ 1000 × 3.7 V = about 74.0 Wh — carry-on allowed without airline approval."},
            {"check": "Carry-on rule (100 Wh)",
             "detail": "Power banks at or below 100 Wh are allowed in carry-on (hand) baggage without airline approval. "
                       "They cannot go in checked baggage (cargo hold)."},
            {"check": "Power bank weight",
             "detail": "402g — adds to your backpack weight. Lighter 10,000 mAh (37 Wh) models barely charge a laptop once."},
            {"check": "USB-C ports", "detail": "3× USB-C ports (3 ports total)"},
            {"check": "Output meets requirement",
             "detail": "Charger PD/max output 45 W ≥ required max 35 W — MacBook Air (M2/M3) (needs 35 W)."},
            {"check": "Max charging speed",
             "detail": "45 W charges normally but is below the device's rated max 70 W, so peak speed isn't reached."},
            {"check": "Cable", "detail": "Cable rating (100 W) supports the charger output (45 W)."},
            {"check": "Power bank Wh · carry-on",
             "detail": "About 74.0 Wh (at 3.7 V) — carry-on allowed without airline approval. Power banks at or below 100 Wh "
                       "are generally carry-on only and cannot go in checked baggage."},
        ],
        "negative_proofs": [
            {"title": "Over 100 Wh needs airline approval; over 160 Wh is forbidden",
             "detail": "Wh = mAh ÷ 1000 × 3.7 V. 20,000 mAh = 74.0 Wh · 27,000 mAh ≈ 99.9 Wh · 30,000 mAh ≈ 111.0 Wh (approval "
                       "needed) · over 160 Wh (about 43,243 mAh) is generally forbidden."},
            {"title": "Power banks are banned from checked baggage — carry-on only",
             "detail": "They cannot go in checked baggage (cargo hold). As a general rule they are allowed in carry-on "
                       "(hand) baggage only."},
            {"title": "45 W output falls short of the MacBook Air's 70 W max",
             "detail": "It meets the 35 W minimum and charges normally, but won't reach top speed. For top speed, see the "
                       "165 W · 20,000 mAh (74 Wh, ₩89,900) model."},
            {"title": "'PD 45 W' and 'max 45 W' are different — check the PD output (W)",
             "detail": "Some power banks list only 'max output' with no separate PD output (e.g. a 20100 mAh 220 W model has "
                       "no PD output listed). Pick laptop-capable power banks by their PD output rating."},
            {"title": "A 3 A cable works at 45 W, but 5 A is recommended",
             "detail": "45 W (20 V) charges over a 3 A cable too. However, a later 100 W charger needs a 5 A · E-Marker cable, "
                       "and the price gap is small, so the 5 A cable (₩10,510) is in the set."},
            {"title": "Airline and country rules may differ",
             "detail": "This follows the ICAO/IATA general rule; airlines may limit quantities or require approval. Check "
                       "your airline's rules for the final call."},
            {"title": "Power bank and cable only (laptop excluded)",
             "detail": "This total is the true total cost of the power bank and cable only. The laptop is priced separately."},
        ],
        "loss_avoidance": [
            "30,000 mAh (about 111 Wh) and up crosses 100 Wh and needs airline approval — 20,000 mAh (74 Wh) is the standard "
            "for 'carry-on without approval'.",
            "Power banks with only 25 W/20 W PD may show 'charging' on a MacBook Air while the battery slowly drops — pick "
            "PD 45 W or more.",
            "Without a cable you can't use it on the plane or in the hotel — a 5 A 100 W cable (₩10,510) is in the set.",
            "20,000 mAh · 45 W weighs 402g — for less weight a 10,000 mAh (37 Wh) model exists but barely charges a laptop once.",
        ],
        "faq": [
            {"q": "Can a 20,000 mAh power bank go on a plane?",
             "a": "Yes. 20,000 mAh is about 74.0 Wh (at 3.7 V), at or below 100 Wh: carry-on (hand) only without airline "
                  "approval, and not in checked baggage."},
            {"q": "At what mAh does a power bank exceed 100 Wh?",
             "a": "With Wh = mAh ÷ 1000 × 3.7 V, 100 Wh is about 27,028 mAh. Up to 27,000 mAh (99.9 Wh) is allowed without "
                  "approval; above 100 Wh up to 160 Wh needs airline approval; above 160 Wh (about 43,243 mAh) is generally "
                  "forbidden."},
            {"q": "Can a 45 W power bank charge a MacBook Air?",
             "a": "Yes. The MacBook Air needs at least 35 W, so it charges normally — just not at peak speed (rated max "
                  "70 W). The 165 W · 20,000 mAh (₩89,900) model gets closer to top speed."},
            {"q": "Does any cable work with a power bank?",
             "a": "A 3 A cable is enough for 45 W, but to pair with a 100 W charger or use 100 W PD input you need a 5 A · "
                  "E-Marker cable. The price gap is small, so the 5 A cable is recommended."},
        ],
        "alternatives": {
            "charger-1312148": "Nexode 165 W · 20,000 mAh (74 Wh) · PPS, ₩89,900 — for MacBook top speed",
            "charger-1312147": "Nexode 45 W · 20,000 mAh (74 Wh) with built-in cable, ₩46,900",
            "charger-1405359": "Prime Power Bank 20,100 mAh (74.4 Wh) · 220 W, ₩140,900 — no PD output listed (verify)",
            "charger-1337873": "10,000 mAh (37 Wh) · 25 W, ₩33,550 — light every-day carry (slow for laptops)",
            "cable-1228527": "Hyper 100 W 2 m, ₩7,400 — longer cable",
        },
        "not_in_catalog": [],
        "related": {
            "/tools/airline-battery-wh": {"label": "Airline power bank Wh calculator", "note": "Instant mAh → Wh conversion (Korean)"},
            "/guides/airline-powerbank-wh": {"label": "Airline power bank Wh guide (Korean)", "note": "100 Wh · 160 Wh rules"},
            "/for/macbook-air": {"label": "MacBook Air charging set", "note": "35–70 W PD reference"},
            "/chain/macbook-air-complete": {"label": "MacBook Air complete chain", "note": "Charger + cable + hub + power bank"},
            "/guides/charging-hub-compatibility": {"label": "Why charger watts alone aren't enough (Korean)", "note": "PD · PPS · 5 A · Wh"},
        },
    },
    # ------------------------------------------------------------------ S5
    "galaxy-tab-s11-dex-4k-hub": {
        "name": "Galaxy Tab S11 DeX 4K output hub + cable set",
        "title": "Galaxy Tab S11 DeX 4K output hub + cable set — 4K@60 Hz HDMI hub, 45 W charger, 5 A cable | AI Mall",
        "meta_description": "Use a Galaxy Tab S11 in DeX desktop mode with a 4K monitor: a 4K@60 Hz HDMI hub with PD "
                            "passthrough, a 45 W PD charger and a 5 A cable, verified with measured specs.",
        "hook": "DeX 4K 60 Hz needs a 4K@60 Hz-rated hub + PD passthrough + a 45 W charger. Don't confuse it with a 4K@30 Hz hub "
                "(₩14,000).",
        "profile_note": "Tablet profile (reference): Galaxy Tab S10/S11 requires 45 W min · 45 W max · USB-C PD.",
        "answer": [
            "To put a Galaxy Tab S11 into DeX desktop mode on a 4K 60 Hz monitor you need ① a USB-C hub rated HDMI 4K@60 Hz "
            "and ② PD passthrough (charger plugged into the hub). This setup uses a 4K@60 Hz · PD input 100 W · USB 3.2 "
            "10 Gbps hub (Ugreen U-35999 6-in-1, ₩39,900), a 45 W PD charger meeting the Tab's 45 W requirement (₩29,880) and "
            "a 5 A · 100 W cable (₩10,510) — ₩80,290 total.",
            "A 4K@30 Hz hub (e.g. CM-C5IN1, ₩14,000) drops DeX to 30 Hz and makes the mouse stutter. The hub's PD input 100 W "
            "is an 'input' rating; the watts delivered to the tablet are not listed and are not estimated.",
        ],
        "who": [
            "You want to connect a Galaxy Tab S11 in DeX desktop mode to a 4K monitor, keyboard and mouse.",
            "You bought a 4K@30 Hz hub and couldn't get 60 Hz.",
            "The tablet battery drains while you use DeX because it isn't charging.",
        ],
        "components": {
            "hub-1224164": {
                "role": "4K@60 Hz HDMI hub",
                "why": "Ugreen U-35999 6-in-1 hub — 1× HDMI (4K@60 Hz) · PD input 100 W · USB 3.2 10 Gbps · 2× USB-C + 2× USB-A. "
                       "Outputs DeX at 4K 60 Hz while charging.",
            },
            "charger-1221060": {
                "role": "45 W PD charger",
                "why": "45 W PD · PPS · single USB-C. The cheapest 45 W charger (₩29,880) that meets the Galaxy Tab S11 "
                       "profile (45 W required).",
            },
            "cable-1184476": {
                "role": "5 A 100 W cable",
                "why": "5 A · 100 W · E-Marker · 10 Gbps, 1 m USB-C cable. Removes the bottleneck between the hub's 100 W PD "
                       "input and the 45 W charger.",
            },
        },
        "checks_summary": "Hub 4K@60 Hz, PD input 100 W, USB 3.2 10 Gbps and the 45 W charger (meets 45 W) pass. No Ethernet "
                          "and DeX resolution are notes.",
        "checks_overall_label": "Compatible — enough to charge",
        "checks": [
            {"check": "Hub video output (HDMI)",
             "detail": "1× HDMI · rated 4K@60 Hz — capable of outputting DeX desktop mode to a 4K 60 Hz monitor."},
            {"check": "Hub PD passthrough input",
             "detail": "PD input 100 W — plug the 45 W charger into the hub to charge and output HDMI at once. The watts "
                       "actually delivered to the tablet are not listed and are not estimated."},
            {"check": "Hub USB speed",
             "detail": "USB 3.2 · 10 Gbps · 6 ports total (2× USB-C · 2× USB-A · 1× HDMI · 1× PD input)."},
            {"check": "Hub Ethernet",
             "detail": "This hub has no Ethernet port. For wired internet, choose NEXI NX-UC71MH 7-in-1 (₩32,800, "
                       "Ethernet · dual 4K@60 Hz)."},
            {"check": "DeX external display resolution",
             "detail": "DeX external output depends on the tablet's USB-C (DisplayPort Alt Mode) support; resolution and "
                       "refresh rate vary with tablet, monitor and cable. Not listed on the product page — reference only."},
            {"check": "USB-C ports", "detail": "1× USB-C port (1 port total)"},
            {"check": "Output meets requirement",
             "detail": "Charger PD/max output 45 W ≥ required max 45 W — Galaxy Tab S10/S11 (needs 45 W)."},
            {"check": "Max charging speed",
             "detail": "Charger 45 W ≥ device rated max 45 W — full-speed charging is possible (when the cable carries enough "
                       "current)."},
            {"check": "Cable", "detail": "Cable rating (100 W) supports the charger output (45 W)."},
        ],
        "negative_proofs": [
            {"title": "A 4K@30 Hz hub drops DeX to 30 Hz",
             "detail": "Of the 17 USB-C hubs in the catalog, only some list HDMI max_video at 4K@60 Hz or higher. Check "
                       "carefully against 4K@30 Hz models (e.g. CableMate CM-C5IN1, ₩14,000)."},
            {"title": "Hub PD 'input 100 W' ≠ 100 W delivered to the tablet",
             "detail": "The hub lists PD input W; the watts actually passed to the tablet or laptop are not listed and are "
                       "not estimated. This set uses a 45 W charger to meet the tablet's 45 W requirement."},
            {"title": "Watch hubs without a PD input rating",
             "detail": "NEXI NX-UC71MH 7-in-1 (₩32,800) has 2× HDMI · Ethernet · dual 4K@60 Hz, but no PD input (W) rating, "
                       "which may be a disadvantage while charging (unverified)."},
            {"title": "Galaxy Tab S11 charges at 45 W — a 25 W charger gives about half",
             "detail": "The tablet profile (reference) requires 45 W · max 45 W. A 25 W charger charges normally but not at "
                       "top speed."},
            {"title": "For 4K 60 Hz, the monitor also needs 4K 60 Hz+ · HDMI 2.0",
             "detail": "Even with a 4K@60 Hz hub, a monitor with HDMI 1.4 (4K@30 Hz) drops to 30 Hz. Check the monitor's max "
                       "refresh rate."},
            {"title": "Hub, charger and cable only (tablet excluded)",
             "detail": "The Galaxy Tab S11 itself is listed in the tablet candidates below, separate from this total."},
        ],
        "loss_avoidance": [
            "Hubs differ: 4K@30 Hz (₩14,000) vs 4K@60 Hz (₩39,900) — at 30 Hz the mouse and scrolling stutter.",
            "A hub without PD passthrough lets the tablet drain while you use DeX — pick a hub rated PD input 100 W.",
            "Without the 45 W charger (₩29,880), a 25 W charger won't reach the Galaxy Tab S11's 45 W charging.",
            "Without the 5 A cable (₩10,510), the 45 W charger and hub PD input 100 W can bottleneck.",
        ],
        "faq": [
            {"q": "Can a Galaxy Tab S11 connect to a 4K 60 Hz monitor in DeX?",
             "a": "It works when the hub is rated HDMI 4K@60 Hz and the tablet supports USB-C DisplayPort Alt Mode output. "
                  "This set uses a 4K@60 Hz · PD input 100 W hub. Resolution and refresh rate can vary with the tablet and "
                  "monitor combination."},
            {"q": "Can the tablet charge while using DeX?",
             "a": "Yes. Plug the 45 W charger into a hub with PD passthrough to output HDMI and charge at the same time. Note "
                  "the hub's 100 W is an input rating; the watts delivered to the tablet are not listed and not estimated."},
            {"q": "What's the difference between a 4K@60 Hz hub and a 4K@30 Hz hub?",
             "a": "The maximum HDMI refresh rate. A 4K@30 Hz hub (e.g. CM-C5IN1, ₩14,000) sends only 30 frames per second at "
                  "4K, so the mouse looks choppy. For DeX desktop use, pick a 4K@60 Hz-rated hub."},
            {"q": "Which hub should I choose for wired internet?",
             "a": "The U-35999 in this set has no Ethernet port. For wired internet, choose NEXI NX-UC71MH 7-in-1 "
                  "(₩32,800, Ethernet · dual 4K@60 Hz) — note it has no PD input W rating."},
        ],
        "alternatives": {
            "hub-1209300": "UNO U-35998 6-in-1 4K@60 Hz · PD 100 W, ₩35,900 — cheaper alternative",
            "hub-1385864": "NEXI NX-UC71MH 7-in-1 — dual 4K@60 Hz · Ethernet, ₩32,800 (no PD input rating)",
            "hub-1389187": "NEXI NX-6IN1DOCK — 4K@120 Hz · PD 100 W · Ethernet, ₩42,800",
            "hub-1154048": "NEXTU DockZone 2297TCH-8K — 10 ports · 8K@30 Hz · Ethernet, ₩40,600",
            "hub-1192601": "CableMate CM-C5IN1 5-in-1 — 4K@30 Hz · PD 100 W, ₩14,000 (not suitable for DeX 4K 60 Hz)",
        },
        "not_in_catalog": [],
        "related": {
            "/for/galaxy-tab": {"label": "Galaxy Tab charging set", "note": "45 W PD reference set"},
            "/chain/galaxy-tab-complete": {"label": "Galaxy Tab complete chain", "note": "Charger + cable + hub + power bank"},
            "/guides/usb-c-hub-docking-guide": {"label": "USB-C hub & docking guide (Korean)", "note": "HDMI · Ethernet · PD passthrough"},
            "/guides/tablet-for-students": {"label": "Tablet guide for students (Korean)", "note": "Screen · RAM · battery · weight"},
            "/guides/charger-pd-wattage": {"label": "65 W vs 100 W chargers (Korean)", "note": "Matching PD output"},
        },
        "device_category_name_en": "Galaxy Tab tablets",
    },
}


# ---------------------------------------------------------------------------
# 영문 홈·툴 페이지용 카탈로그 헬퍼
# ---------------------------------------------------------------------------

def scenario_en(sc: dict[str, Any]) -> dict[str, Any] | None:
    return SCENARIO_EN.get(sc.get("slug", ""))


def en_components(sc: dict[str, Any]) -> list[dict[str, Any]]:
    """한국어 시나리오 구성품에 영문 역할·이유·칩을 붙여 돌려준다."""
    en = SCENARIO_EN.get(sc["slug"], {})
    comp_en = en.get("components") or {}
    out = []
    for c in sc["components"]:
        e = comp_en.get(c["url_id"], {})
        prod = PRODUCT_EN.get(c["url_id"], {})
        out.append({**c,
                    "role": e.get("role") or c["role"],
                    "name": prod.get("name") or c["name"],
                    "chips": list(prod.get("chips") or c.get("chips") or []),
                    "why": e.get("why") or c.get("why") or ""})
    return out


def en_alternatives(sc: dict[str, Any]) -> list[dict[str, Any]]:
    en = SCENARIO_EN.get(sc["slug"], {})
    notes = en.get("alternatives") or {}
    out = []
    for a in sc.get("alternatives") or []:
        prod = PRODUCT_EN.get(a["url_id"], {})
        out.append({**a,
                    "name": prod.get("name") or a["name"],
                    "chips": list(prod.get("chips") or a.get("chips") or []),
                    "note": notes.get(a["url_id"]) or a.get("note") or ""})
    return out


def en_not_in_catalog(sc: dict[str, Any]) -> list[dict[str, str]]:
    en = SCENARIO_EN.get(sc["slug"], {})
    rows = en.get("not_in_catalog") or []
    if rows:
        return rows
    return [{"item": n["item"], "note": n["note"]} for n in (sc.get("not_in_catalog") or [])]


def en_device_candidates(sc: dict[str, Any]) -> list[dict[str, Any]]:
    en = SCENARIO_EN.get(sc["slug"], {})
    out = []
    for c in sc.get("device_candidates") or []:
        prod = PRODUCT_EN.get(c["url_id"], {})
        out.append({**c,
                    "name": prod.get("name") or c["name"],
                    "chips": list(prod.get("chips") or c.get("chips") or [])})
    return out
