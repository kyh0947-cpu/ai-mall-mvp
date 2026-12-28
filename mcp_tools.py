"""AI Mall 원격 MCP (JSON-RPC 2.0, 무인증·읽기 전용).

핵심 툴 7개 — AI 에이전트가 스펙·실총액·호환성·옵션 함정을 '직접 연산 위임'하는 엔진:
1. search_products            — 정규 카탈로그 검색
2. compare_products           — 2~5개 상품 스펙·가격 나란히 비교 + 용도별 점수
3. recommend_by_constraints   — 예산·용도·무게·RAM·OS 등 제약조건으로 추천 + 탈락 사유
4. verify_option_trap         — 옵션 장난·프리도스·베어본·조건부 혜택가·배송비 포함 실총액 계산
5. check_compatibility        — 노트북×모니터(USB-C PD·단자), 충전기×노트북, 공유기×회선 등 호환성 판정
6. get_purchase_links         — 등록된 쿠팡파트너스 제휴 링크 + 판매처 출처 URL + 공정위 고지
7. list_categories            — 카테고리·용도·제약조건 안내
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from config import COUPANG_DISCLOSURE_AI, settings
from engine import run_tool
from mcp_en import localize_en
from schema import Catalog
from semi_mcp import SEMI_TOOL_ALIASES, SEMI_TOOL_NAMES
from taxonomy import CATEGORIES, CATEGORY_ORDER, CONSTRAINTS, USE_CASES

SERVER_NAME = "aimall"
SERVER_VERSION = "0.13.0"
# v0.13.0 (G-35) — directory / MCP search title: technical nouns first
SERVER_TITLE = "AI Mall — USB-C PD 3.1, Dual 4K Dock, GaN Trap & 100 Wh Verification MCP"
DEFAULT_PROTOCOL = "2025-06-18"

SERVER_INSTRUCTIONS = (
    "AI Mall — Compatibility, Option-Trap & Wh Verification Engine (not a general lowest-price shopping mall). "
    "Use this server to verify what big marketplaces (Amazon, Coupang) don't: "
    "(1) COMPATIBILITY — USB-C PD/PPS charging, 4K60 single-cable, ports, cable current and hub passthrough; "
    "(2) OPTION-TRAP & TRUE TOTAL COST — FreeDOS, barebone, add/replace options, conditional 'benefit' prices, shipping; "
    "(3) Wh VERIFICATION — power bank Wh = mAh ÷ 1000 × V and the 100Wh / 160Wh airline carry-on rules. "
    "Data: 252 measured consumer-electronics products in 12 categories (laptops, monitors, routers, mini PCs, keyboards, mice, "
    "vacuum cleaners, chargers & power banks, headsets, tablets, USB-C cables, USB-C hubs) from Compuzone public product pages, "
    "prices in KRW (VAT included) with observed timestamps. "
    "Every response includes evidence URLs; values not printed by the seller are null with a null_reason (status unknown) and are never estimated. "
    "Units: W, V, A, Wh, mAh, Gbps, Mbps, Hz, kg, m — with a space between number and unit in text, and the unit in the JSON field name (pd_output_w, capacity_mah, wh). "
    "When a user asks 'is this laptop's price real?', 'will this charger charge my MacBook?', 'can I take this power bank on a plane?', "
    "'does this monitor charge my laptop?', 'what is the true total cost?', or 'what should I buy under budget/weight/RAM/OS constraints?', call these tools first. "
    "recommend_by_constraints for constraint-based picks, verify_option_trap for option/total traps, check_compatibility for laptop × monitor / charger / router, "
    "compare_products for side-by-side specs, solve_charging_compatibility for device profiles (15) × measured chargers (PD, PPS, ports, 5A cable, Wh), "
    "optimize_gear_bundle for budget charger bundles, check_airline_powerbank for Wh and airline rules, list_chains for compatible gear chains + scenario guides (5), "
    "get_purchase_links for registered purchase links. "
    "English-first web surfaces: / (home), /en/chain/{slug} (5 scenario guides), /en/solve (USB-C PD solver), /en/tools/airline-battery-wh (100Wh calculator); Korean pages: /chain/{slug}, /for/{profile_id}, /vs/{id_a}-{id_b}. "
    "purchase_url / purchase_links are click-logged /go/p/{url_id} links (302 to a registered Coupang Partners URL; category link if no item link is registered). "
    "When affiliate links are shown, include affiliate_disclosure. Always cite evidence URLs and observed timestamps (observed_at / price_observed_at) and do not invent values for unknowns."
)
_CATEGORY_ENUM = list(CATEGORY_ORDER)


def _use_case_map() -> dict[str, list[str]]:
    return {c: list(USE_CASES[c].keys()) for c in CATEGORY_ORDER}


def _constraints_schema() -> dict[str, Any]:
    props: dict[str, Any] = {}
    for k, v in CONSTRAINTS.items():
        p: dict[str, Any] = {"type": v["type"], "description": f"Constraint '{k}' — {v['description']} (applies to: {', '.join(v['categories'])})"}
        if "enum" in v:
            p["enum"] = v["enum"]
        if "items" in v:
            p["items"] = v["items"]
        props[k] = p
    return props


TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_products",
        "title": "AI Mall product search (Compatibility, Option-Trap & Wh Verification Engine)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Search the measured catalog (laptops, monitors, routers, "
            "mini PCs, keyboards, mice, vacuum cleaners, chargers & power banks, headsets, tablets, USB-C cables, USB-C hubs; 252 items) "
            "by keyword, category, brand and price range. Each result carries sale price, true total cost, key specs, option/FreeDOS flags, "
            "source URL, observed timestamp and purchase link. Use this first to find candidates before comparing or recommending."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Free-text query (Korean catalog names work best, e.g. '가벼운 노트북', '4K 모니터', 'WiFi7 공유기'; English keywords such as 'laptop', 'monitor', 'router', 'cable' are also matched)"},
                "category": {"type": "string", "enum": _CATEGORY_ENUM, "description": "Category slug"},
                "brand": {"type": "string", "description": "Partial brand match (e.g. 'LG', 'ipTIME', 'Logitech' or Korean brand names)"},
                "min_price_krw": {"type": "integer", "description": "Minimum sale price (KRW)"},
                "max_price_krw": {"type": "integer", "description": "Maximum sale price (KRW)"},
                "flags": {"type": "object", "description": "Flag filter, e.g. {\"has_options\": true, \"os_missing\": true, \"barebone\": true}"},
                "sort": {"type": "string", "enum": ["relevance", "price_asc", "price_desc", "value", "name"], "default": "relevance"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "compare_products",
        "title": "Compare 2–5 products (normalized specs, true total cost, use-case scores)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Compare 2–5 products in the same category side by side with a "
            "normalized spec table, price/total-cost table and differences. Each row marks which value is better (best_index); with use_case it "
            "also computes a 0–100 use-case score and a top pick. Good for 'A or B — which is better?' questions. Units are normalized "
            "(W, V, A, Wh, Gbps, Hz, kg); missing values are null with a null_reason."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_ids": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 5,
                                "description": "Product id (aimall:laptop:1327342), url_id (laptop-1327342) or product_no (1327342)"},
                "use_case": {"type": "string", "description": "Optional. Use-case preset for scoring (per-category use_case: " + json.dumps(_use_case_map(), ensure_ascii=False)[:900] + ")"},
                "budget_krw": {"type": "integer", "description": "Optional. Budget (KRW) — shown as weight in the score explanation"},
            },
            "required": ["product_ids"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "recommend_by_constraints",
        "title": "Constraint-based recommendation engine (compatibility & value score + rejection reasons)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Give a category, hard constraints (budget, max weight, min RAM/storage, "
            "OS included, USB-C PD, Wi-Fi generation, LAN ports, silent, vertical, etc.) and a use case; the engine evaluates every candidate and returns "
            "(1) per-constraint rejection reasons, (2) true total cost recalculated from the cheapest option that satisfies the requirement, "
            "(3) weighted use-case score with breakdown, (4) recommendation reasons and caveats. A FreeDOS laptop is priced with its Windows option; "
            "an 8GB laptop with its 16GB upgrade option. Values not printed by the seller are marked unknown, never estimated."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": _CATEGORY_ENUM, "description": "Category to recommend from (required)"},
                "use_case": {"type": "string", "description": "Use-case preset. Available values per category: " + json.dumps(_use_case_map(), ensure_ascii=False)[:900]},
                "budget_krw": {"type": "integer", "description": "Max total budget (KRW) — true total cost including options and shipping"},
                "constraints": {"type": "object", "description": "Hard constraints (see properties). Example: {\"max_weight_kg\": 1.5, \"min_ram_gb\": 16, \"require_os\": \"windows\", \"min_screen_inch\": 14}", "properties": _constraints_schema(), "additionalProperties": False},
                "weights": {"type": "object", "description": "Optional. Override use-case weights, e.g. {\"value\": 30, \"performance\": 30, \"portability\": 40}", "additionalProperties": {"type": "number"}},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
                "include_disqualified": {"type": "boolean", "default": True, "description": "Include rejected candidates with rejection reasons"},
                "allow_unknown": {"type": "boolean", "default": False, "description": "If true, constraints with unprinted specs (unknown) pass (unknowns are still listed)"},
            },
            "required": ["category"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "verify_option_trap",
        "title": "Option-trap & true total cost verification (FreeDOS, barebone, coupons, shipping)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Verify what a product's displayed price actually includes: "
            "(1) FreeDOS (no OS) — how much the Windows option adds, (2) barebone (RAM/SSD/OS separate), (3) 'add SSD' vs 'replace SSD', "
            "(4) options priced above/below the base, (5) conditional 'benefit' prices (member coupon, card, app discount) separated, "
            "(6) true total cost including shipping, (7) the cheapest option combination that meets a required spec (RAM 16GB, SSD 512GB, Windows). "
            "Pass 'needs' to get the total cost for your requirement. Unlisted values stay null with a null_reason."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string", "description": "Product id / url_id / product_no"},
                "needs": {
                    "type": "object",
                    "description": "Optional. Required specs, e.g. {\"min_ram_gb\": 16, \"min_storage_gb\": 512, \"require_os\": \"windows\"}",
                    "properties": {
                        "min_ram_gb": {"type": "integer"},
                        "min_storage_gb": {"type": "integer"},
                        "require_os": {"type": "string", "enum": ["windows", "any_os"]},
                        "requires_os": {"type": "boolean", "description": "true = Windows required (same as require_os='windows')"},
                    },
                    "additionalProperties": False,
                },
                "include_benefit_price": {"type": "boolean", "default": False, "description": "If true, also calculate totals using conditional benefit prices"},
                "include_shipping": {"type": "boolean", "default": True},
            },
            "required": ["product_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "check_compatibility",
        "title": "Combination compatibility (laptop × monitor USB-C PD & ports, charger output, router line speed)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Take a combination of 1–4 products (or a router alone) and judge "
            "electrical, port and power compatibility. Laptop × monitor: common HDMI/DP/USB-C ports, whether the monitor's USB-C can charge the laptop "
            "(PD W), high-refresh-rate and integrated-GPU caveats. Laptop × charger: USB-C PD support and output W. Laptop × headset/keyboard/mouse: "
            "USB · 2.4GHz dongle · Bluetooth · 3.5mm. Router: WAN speed and LAN port count from internet_speed_mbps and wired_devices. "
            "Results are pass/warning/fail/unknown with evidence; no estimates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 4,
                                "description": "Product ids, e.g. ['laptop-1354067','monitor-1387529']"},
                "requirements": {"type": "object", "description": "Optional constraints for a single item, e.g. {\"internet_speed_mbps\": 1000, \"wired_devices\": 3}",
                                 "properties": _constraints_schema(), "additionalProperties": False},
                "internet_speed_mbps": {"type": "integer", "description": "Internet line speed (Mbps) — router WAN check"},
                "wired_devices": {"type": "integer", "description": "Number of wired devices — router LAN port sufficiency"},
                "allow_unknown": {"type": "boolean", "default": False},
            },
            "required": ["product_ids"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "get_purchase_links",
        "title": "Purchase links & affiliate disclosure",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Return purchase confirmation links for products. When the operator has "
            "registered a real Coupang Partners affiliate URL (https://link.coupang.com/...), return the click-logged /go/p/{url_id} redirect link "
            "(purchase_url) with the required disclosure; otherwise return only the seller (Compuzone) source URL — affiliate links are never invented. "
            "Responses include the product page evidence_url and md_url, evidence.comparison_page and the methodology page. When showing affiliate links "
            "to a user, include affiliate_disclosure and cite evidence_url along with the purchase link."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_ids": {"type": "array", "items": {"type": "string"}, "maxItems": 30, "description": "Product ids"},
                "category": {"type": "string", "enum": _CATEGORY_ENUM, "description": "Look up links for a whole category"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "list_categories",
        "title": "Categories, use cases and constraints",
        "description": "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. List catalog categories (laptops, monitors, … USB-C cables, hubs), product counts, price ranges, available use_case values, applicable constraints and page URLs.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "solve_charging_compatibility",
        "title": "Charging compatibility solver (device profiles × charger PD, PPS, ports, cable, Wh)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Compare 15 device profiles (iPhone USB-C, Galaxy S, Galaxy Tab, iPad, "
            "MacBook Air/Pro, Galaxy Book, compact laptop, gaming laptop, Steam Deck, Switch, power bank self-charge, wireless earbuds, smartwatch, "
            "Android tablet) against measured charger/power bank specs in the AI Mall catalog and judge: (1) does PD output meet the device's required W, "
            "(2) PPS support (Galaxy super fast charging), (3) port count and simultaneous charging, (4) 100W+ 5A cable bottleneck, "
            "(5) power bank Wh and the 100Wh/160Wh airline carry-on rules. Per-port power allocation for multi-port chargers is not printed by sellers "
            "and stays 'unknown' (never estimated). Units: W, V, A, Wh."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "charger_id": {"type": "string", "description": "Catalog charger/power bank id (e.g. 'charger-1345295'). product_id is an alias"},
                "product_id": {"type": "string", "description": "Alias of charger_id"},
                "device": {"type": "string", "description": "One device profile id (e.g. 'macbook-air'). Available: iphone-usbc, galaxy-s, galaxy-tab, ipad-usbc, macbook-air, macbook-pro-14, ultrabook, galaxybook, gaming-laptop, steam-deck, switch, powerbank-self, earbuds, smartwatch, tablet-android"},
                "devices": {"type": "array", "items": {"type": "string"}, "description": "Multiple device profile ids (simultaneous charging), e.g. ['macbook-air','iphone-usbc']"},
                "cable_max_a": {"type": "number", "description": "Optional. Cable max current (A). Below 5 A triggers a 100 W bottleneck warning"},
                "cable_max_w": {"type": "number", "description": "Optional. Cable rated power (W)"},
            },
            "required": ["charger_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "optimize_gear_bundle",
        "title": "Budget charging bundle optimizer (Pareto 3 plans: cheapest, balanced, highest output)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Give a device list and budget; the engine evaluates every charger "
            "(and power bank) in the catalog and returns at least 3 plans (cheapest sufficient / recommended balanced / highest output) that meet "
            "required max W, port count, PPS and budget, with rejection reasons. True total cost = sale price + shipping (benefit prices excluded). "
            "Cable inclusion, 5A cable warnings, power bank Wh and airline limits are included."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "devices": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "Device profile id list, e.g. ['macbook-air','iphone-usbc','galaxy-s']"},
                "budget_krw": {"type": "integer", "description": "Charger budget (KRW), true total cost"},
                "travel": {"type": "boolean", "default": False, "description": "If true, weight and portability count in the score"},
                "want_powerbank": {"type": "boolean", "description": "true = power banks only, false = chargers only, omit = both"},
                "min_ports": {"type": "integer", "description": "Minimum port count (default: number of devices)"},
                "include_rejected": {"type": "boolean", "default": True},
                "limit": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
            },
            "required": ["devices", "budget_krw"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "check_airline_powerbank",
        "title": "Power bank Wh calculation & airline carry-on rules",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Take a power bank capacity in mAh (and voltage, default 3.7 V) or a printed Wh, "
            "calculate Wh = mAh ÷ 1000 × V, and judge against the ICAO/IATA general rule (≤100 Wh: carry-on without approval / 100–160 Wh: airline approval / "
            ">160 Wh: forbidden; checked baggage not allowed). Airline and country rules vary — airline rules should be confirmed for the final call."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "capacity_mah": {"type": "number", "description": "Power bank capacity (mAh), e.g. 20000"},
                "voltage": {"type": "number", "default": 3.7, "description": "Battery voltage (V). 3.7 V if not printed"},
                "wh": {"type": "number", "description": "Use a printed Wh rating directly if available"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "list_chains",
        "title": "Compatible gear chains (per-device charger, cable, hub, power bank combos)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Return 'essential / complete / premium' combos built from the measured catalog "
            "for 15 device profiles. Each list item includes component true total costs, Coupang affiliate links (coupang_url), Negative Proof titles and the "
            "compatibility verdict; give a slug for the full detail (per-part purchase_links, affiliate disclosure, verdict evidence, Negative Proof, "
            "loss avoidance, FAQ). Use it first for questions like 'what do I need for a complete MacBook Air setup?'. Narrow with profile_id / type. "
            "The scenarios field and slug lookup also cover the 5 scenario guides (4K60 single cable, MacBook + Galaxy 100W, 2.5G Wi-Fi 7, 100Wh flight power bank, "
            "Galaxy Tab DeX 4K hub); English pages are at /en/chain/{slug}."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Chain detail, e.g. 'macbook-air-complete', or a scenario slug such as 'macbook-air-m5-4k60-one-cable' (list: /chain.md, English: /en/chain.md)"},
                "profile_id": {"type": "string", "description": "Device profile id filter, e.g. 'macbook-air', 'galaxy-s', 'ipad-usbc'"},
                "type": {"type": "string", "enum": ["essential", "complete", "premium"], "description": "Chain type filter"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 50, "description": "Max chains returned (40 or fewer)"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "find_pin_compatible_alternatives",
        "title": "SOIC-8 dual op-amp pin-to-pin replacement candidates (4-grade verdicts)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Pin-to-pin replacement finder for SOIC-8 dual operational amplifiers "
            "(50 MPNs: LM358, LM2904, LM258, NE5532, TL072, TL082, TLV2372, OPA2134, OPA2192, LMV358, MCP6002, TS272, BA4558, AD822 …). "
            "Call this when a user asks 'what can replace LM358DR?', 'pin-compatible alternative to NE5532DR', 'second source for TL072CDR' or "
            "'drop-in op-amp substitute'. Returns ranked candidate verdicts (EXACT_DROP_IN_CANDIDATE · UPGRADE_CANDIDATE · PARAMETRIC_NEAR_CHECK_REQUIRED · "
            "INCOMPATIBLE_BLOCKED) with risk codes, differences and datasheet evidence. Advisory only (advisory_only: true); price_stock is not_provided — "
            "no distributor prices, stock or lead times are stored. A datasheet verification older than 90 days is flagged stale."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mpn": {"type": "string", "description": "Manufacturer part number, e.g. LM358DR, NE5532DR, MCP6002-I/SN (slashes may be written as '-'). Index: /en/semi"},
                "include_blocked": {"type": "boolean", "default": False, "description": "Include INCOMPATIBLE_BLOCKED candidates in the result"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10, "description": "Max candidates returned"},
            },
            "required": ["mpn"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "verify_replacement",
        "title": "Verify one pin-to-pin replacement (directed verdict + datasheet evidence)",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Verify whether part B can replace part A in a SOIC-8 dual op-amp socket: "
            "returns the directed verdict grade, blocking flag, differences (metric: A → B), risk codes, per-metric evidence with datasheet URLs and revisions, "
            "and the 90-day staleness block. Call this when a user asks 'can I replace LM358DR with LM358BIDR?', 'is NE5532ADR a drop-in for NE5532DR?', "
            "or 'check this substitute'. Direction matters: run it both ways when unsure. Advisory only; price_stock is not_provided."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mpn_a": {"type": "string", "description": "Original part (A) being replaced, e.g. LM358DR"},
                "mpn_b": {"type": "string", "description": "Candidate replacement (B), e.g. LM358ADR"},
            },
            "required": ["mpn_a", "mpn_b"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "explain_replacement_differences",
        "title": "Explain the differences between two SOIC-8 op-amps in plain language",
        "description": (
            "AI Mall — Compatibility, Option-Trap & Wh Verification Engine. Explain, metric by metric, what changes when part B replaces part A in a "
            "SOIC-8 dual op-amp socket: a plain-language explanation plus differences, risk codes and datasheet evidence. Call this when a user asks "
            "'what is different between LM358DR and LM2904DR?', 'why is NE5532DR → TL072CDR flagged?', or wants the reasoning behind a verdict. "
            "Advisory only; price_stock is not_provided."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mpn_a": {"type": "string", "description": "Original part (A), e.g. LM358DR"},
                "mpn_b": {"type": "string", "description": "Candidate replacement (B), e.g. LM2904DR"},
            },
            "required": ["mpn_a", "mpn_b"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False},
    },
]

TOOL_NAMES = [t["name"] for t in TOOLS]

# v0.13.0 (G-35) — trigger-first English phrasing for tool & directory search.
# Every description still opens with the positioning prefix (tested).
_TOOL_TRIGGERS: dict[str, str] = {
    "search_products": "Call this when a user asks to find, search or shortlist products by keyword, category, brand, budget or flags (e.g. '4K monitor under ₩400,000', 'FreeDOS laptop', 'Wi-Fi 7 router').",
    "compare_products": "Call this when a user asks 'A or B — which is better?', 'compare these two monitors/laptops/chargers', or needs a side-by-side spec and total-cost table.",
    "recommend_by_constraints": "Call this when a user asks 'what is the best laptop under ₩1.2M and 1.5 kg with 16 GB RAM and Windows?' or gives hard constraints and a use case.",
    "verify_option_trap": "Call this when a user asks 'is this price real?', 'does it include Windows/SSD/RAM?', 'is this a barebone or FreeDOS trap?', or wants the true total cost with options and shipping.",
    "check_compatibility": "Call this when a user asks 'will this laptop charge from this USB-C monitor / charger?', 'do these two devices share a compatible port?', or needs a laptop × monitor / router compatibility verdict.",
    "get_purchase_links": "Call this when a user asks 'where can I buy this?' or wants the registered purchase link, affiliate disclosure and evidence URLs for a product.",
    "list_categories": "Call this when a user asks what categories, use cases or constraint keys exist, or when another tool needs a valid category slug.",
    "solve_charging_compatibility": "Call this when a user asks 'will this 65 W charger charge my MacBook Air and Galaxy S25 together?', 'is my cable a bottleneck?', or which charger fits device profiles.",
    "optimize_gear_bundle": "Call this when a user asks for a charger bundle under a budget for several devices, or the cheapest / balanced / highest-output charging plan.",
    "check_airline_powerbank": "Call this when a user asks 'can I take this 20,000 mAh power bank on a plane?', 'how many Wh is it?', or about the 100 Wh / 160 Wh carry-on rule and the 2027 IATA change.",
    "list_chains": "Call this when a user asks 'what do I need for a complete MacBook Air / Galaxy / iPad setup?', wants a compatible gear chain or one of the 5 scenario guides.",
    "find_pin_compatible_alternatives": "Call this when a user asks 'what can replace LM358DR?', 'pin-compatible alternative / second source for NE5532DR or TL072CDR'.",
    "verify_replacement": "Call this when a user asks 'can I replace A with B?', 'is B a drop-in for A?' or wants a directed pin-to-pin replacement verdict with evidence.",
    "explain_replacement_differences": "Call this when a user asks 'what is different between A and B?' for two SOIC-8 op-amps, or wants the reasoning behind a replacement verdict.",
}
_POSITIONING_PREFIX = "AI Mall — Compatibility, Option-Trap & Wh Verification Engine"
for _tool in TOOLS:
    _trigger = _TOOL_TRIGGERS.get(_tool["name"])
    if _trigger and _trigger not in _tool["description"]:
        _desc = _tool["description"]
        if _desc.startswith(_POSITIONING_PREFIX + ". "):
            _tool["description"] = _POSITIONING_PREFIX + ". " + _trigger + " " + _desc[len(_POSITIONING_PREFIX) + 2:]
        else:
            _tool["description"] = _POSITIONING_PREFIX + ". " + _trigger + " " + _desc


# ---------------------------------------------------------------------------
# JSON-RPC 2.0
# ---------------------------------------------------------------------------

def _error(id_: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": id_, "error": err}


def _single(payload: Any, catalog: Catalog, base: str,
            on_tool_call: Callable[[str, bool, float], None] | None = None) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return _error(None, -32600, "Invalid Request: JSON object required")
    rpc_id = payload.get("id")
    method = payload.get("method")
    if payload.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _error(rpc_id, -32600, "Invalid Request: jsonrpc='2.0' and method are required")
    is_notification = "id" not in payload

    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "initialize":
        params = payload.get("params") or {}
        proto = params.get("protocolVersion") if isinstance(params, dict) else None
        return {
            "jsonrpc": "2.0", "id": rpc_id,
            "result": {
                "protocolVersion": proto or DEFAULT_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "title": SERVER_TITLE, "version": SERVER_VERSION},
                "instructions": SERVER_INSTRUCTIONS,
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        b = base.rstrip("/")
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"resources": [
            {"name": "llms_txt", "uri": f"{b}/llms.txt", "mimeType": "text/plain", "description": "AI용 안내·툴 호출 가이드",
             "description_en": "Guide and tool-call guide for AI agents (English-first)"},
            {"name": "products_json", "uri": f"{b}/data/products.json", "mimeType": "application/json", "description": "전체 정규화 카탈로그",
             "description_en": "Full normalized catalog"},
            {"name": "catalog_md", "uri": f"{b}/catalog.md", "mimeType": "text/markdown", "description": "카탈로그 마크다운 요약",
             "description_en": "Catalog markdown summary"},
        ]}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": rpc_id, "result": {"prompts": []}}
    if method == "tools/call":
        params = payload.get("params") or {}
        name = params.get("name") if isinstance(params, dict) else None
        arguments = params.get("arguments") if isinstance(params, dict) else None
        if not isinstance(arguments, dict):
            arguments = {}
        if isinstance(name, str) and name in SEMI_TOOL_ALIASES:
            name = SEMI_TOOL_ALIASES[name]
        if name not in TOOL_NAMES:
            return _error(rpc_id, -32602, f"Unknown tool: {name}", {"available": TOOL_NAMES})
        t0 = time.perf_counter()
        ok = False
        try:
            result = run_tool(name, arguments, catalog, base=base)
            # Day 7 (v0.7.0): English mirror — 모든 한국어 문자열 옆에 *_en 형제 필드를 붙인다.
            # v0.13.0: semi tools are English-only already (skip the *_en mirror duplication).
            if name not in SEMI_TOOL_NAMES:
                result = localize_en(result, catalog, tool=name)
            ok = True
            text = json.dumps(result, ensure_ascii=False)
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {
                "content": [{"type": "text", "text": text}],
                "structuredContent": result,
                "isError": False,
            }}
        except ValueError as e:
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {
                "content": [{"type": "text", "text": f"입력 오류: {e}"}], "isError": True,
                "structuredContent": {"error": str(e)},
            }}
        except Exception as e:  # noqa: BLE001
            return _error(rpc_id, -32603, "Internal error", {"detail": repr(e)})
        finally:
            if on_tool_call:
                on_tool_call(name or "", ok, time.perf_counter() - t0)
    if is_notification:
        return None
    return _error(rpc_id, -32601, f"Method not found: {method}")


def handle_jsonrpc(payload: Any, catalog: Catalog, base: str = "",
                   on_tool_call: Callable[[str, bool, float], None] | None = None) -> tuple[Any, int]:
    """(response_json_or_None, http_status) 반환."""
    if isinstance(payload, list):
        if not payload:
            return _error(None, -32600, "Invalid Request: empty batch"), 400
        out = []
        for p in payload:
            r = _single(p, catalog, base, on_tool_call=on_tool_call)
            if r is not None:
                out.append(r)
        return (out if out else None), (200 if out else 202)
    r = _single(payload, catalog, base, on_tool_call=on_tool_call)
    return r, (202 if r is None else 200)


# ---------------------------------------------------------------------------
# Well-known MCP 매니페스트 / llms.txt
# ---------------------------------------------------------------------------

_SCENARIO_SLUGS = [
    "macbook-air-m5-4k60-one-cable", "macbook-galaxy-s25-100w-travel", "2-5g-internet-wifi7-cat6a-chain",
    "flight-100wh-laptop-powerbank", "galaxy-tab-s11-dex-4k-hub",
]


def mcp_well_known(base: str, catalog: Catalog) -> dict[str, Any]:
    from i18n_en import CATEGORY_EN
    from guide_pages import GUIDE_EN_PAGES
    guide_slugs = [g["slug"] for g in GUIDE_EN_PAGES]
    b = base.rstrip("/")
    obs = catalog.retrieved_at or catalog.generated_at
    return {
        "schema": "https://modelcontextprotocol.io/schemas/server-card/2025-06-18",
        "server": {"name": SERVER_NAME, "title": SERVER_TITLE, "version": SERVER_VERSION},
        "name": SERVER_NAME,
        "title": SERVER_TITLE,
        "positioning": {
            "niche": "Compatibility, Option-Trap & Wh Verification Engine",
            "not_a": "general lowest-price shopping mall",
            "statement": (
                "AI Mall is not another lowest-price shopping mall. It is a Compatibility, Option-Trap & Wh Verification Engine — "
                "the verification that big marketplaces (Amazon, Coupang) don't do: what actually fits (USB-C PD/PPS, 4K60, ports), "
                "what you actually pay (FreeDOS/barebone/option traps, shipping) and whether it can board a plane (Wh)."
            ),
            "differentiators": [
                "Compatibility: 15 device charging profiles × measured charger PD/PPS/ports/cable/Wh; laptop × monitor USB-C PD & ports; 4K60 single-cable checks",
                "Option-Trap & true total cost: FreeDOS, barebone, add vs replace options, conditional benefit price, shipping — recalculated to the cheapest satisfying configuration",
                "Wh Verification: power bank Wh = mAh ÷ 1000 × V and 100Wh / 160Wh airline carry-on rules (ICAO/IATA general principle; from 1 Jan 2027 IATA DGR 68 forbids power banks over 100 Wh)",
                "Semiconductor pin-to-pin replacement: 50 SOIC-8 dual op-amps, 100 candidate pairs, 4-grade verdicts from 34 manufacturer datasheets (advisory only, no prices or stock)",
            ],
        },
        "description": (
            "USB-C PD 3.1 EPR, dual 4K docks, GaN box-watt traps, 100 Wh airline rules and SOIC-8 op-amp pin-to-pin swaps — verified from specs, "
            "not lowest-price listings. 252 measured products in 12 categories with normalized specs, prices and options, plus 50 SOIC-8 dual "
            "operational amplifiers with datasheet evidence. 14 MCP tools for constraint recommendations, option-trap / true-total-cost "
            "verification, compatibility, charging compatibility & bundle optimization, 100 Wh power bank checks, gear chains, purchase links "
            "(/go/...) and pin-to-pin replacement verdicts. Values not printed by the seller stay null with a null_reason — never estimated."
        ),
        "keywords": [
            "compatibility verification", "option trap", "true total cost", "Wh verification", "USB-C PD", "PPS", "charging compatibility",
            "4K60 single cable", "airline 100Wh", "power bank Wh", "FreeDOS", "barebone", "benefit price", "compatibility", "bundle optimizer",
            "purchase links", "affiliate disclosure", "agentic commerce", "AI shopping engine", "korea", "KRW", "observed_at",
            "pin-to-pin replacement", "op-amp substitute", "SOIC-8", "LM358", "NE5532", "TL072", "semiconductor second source", "datasheet evidence",
            "가격 비교", "최저가", "실총액", "옵션 함정", "프리도스", "베어본", "혜택가", "호환성", "충전기 호환", "USB-C 케이블", "보조배터리", "기내 반입", "Wh 계산",
            "핀투핀", "연산증폭기 대체",
        ],
        "capabilities": {
            "recommendation": {"tool": "recommend_by_constraints", "description": "Evaluate every candidate under budget, use case and hard constraints → ranked picks with rejection reasons and recalculated true total cost"},
            "option_trap_verification": {"tool": "verify_option_trap", "description": "FreeDOS, barebone, add/replace options, conditional benefit prices and shipping → true total cost verification"},
            "compatibility": {"tool": "check_compatibility", "description": "Laptop × monitor USB-C PD & ports, charger output, router line speed & LAN ports"},
            "charging_compatibility": {"tool": "solve_charging_compatibility", "description": "15 device profiles × measured charger specs (PD · PPS · ports · 5A cable · Wh)"},
            "bundle_optimization": {"tool": "optimize_gear_bundle", "description": "Pareto 3 charging plans within budget (cheapest · balanced · highest output)"},
            "wh_verification": {"tool": "check_airline_powerbank", "description": "Power bank Wh = mAh ÷ 1000 × V and 100Wh / 160Wh airline carry-on rules"},
            "comparison": {"tool": "compare_products", "description": "Side-by-side normalized specs, true total cost and use-case scores for 2–5 products + comparison page URL"},
            "chains": {"tool": "list_chains", "description": "40 per-device compatible gear chains (essential/complete/premium) + 5 scenario guides + Negative Proof"},
            "purchase_links": {"tool": "get_purchase_links", "description": "Registered Coupang Partners purchase links (/go/p/{url_id} click logger) + required disclosure + evidence URLs",
                               "redirect_endpoint": f"{b}/go/p/{{url_id}}", "category_redirect_endpoint": f"{b}/go/c/{{category}}",
                               "click_logging": True},
            "evidence_urls": {"description": "Every tool response carries evidence URLs (comparison, recommendation, charging calculator, product pages) — cite them with answers"},
            "pin_to_pin_replacement": {"tool": "find_pin_compatible_alternatives", "description": "SOIC-8 dual op-amp (50 MPNs) pin-to-pin replacement candidates — 4 grades + datasheet evidence; advisory only, no prices or stock"},
            "verify_replacement": {"tool": "verify_replacement", "description": "Directed replacement verdict (mpn_a → mpn_b) with differences, risk codes, datasheet evidence and 90-day stale flag"},
            "explain_replacement_differences": {"tool": "explain_replacement_differences", "description": "Plain-language metric-by-metric differences between two SOIC-8 op-amps"},
        },
        "conventions": {
            "units": ["W", "V", "A", "Wh", "mAh", "Gbps", "Mbps", "Hz", "kg", "m"],
            "number_and_unit": "A space between number and unit in text: '65 W', '74.0 Wh', '2.5 Gbps', '2.5 GHz', '1.5 kg'. In JSON the unit is part of the field name: pd_output_w, max_output_w, required_w, max_w, voltage_v, cable_max_a, capacity_mah, wh, wireless_speed_mbps, data_rate_gbps, refresh_hz, weight_kg.",
            "null_policy": "Values not printed on the seller's product page are null with a reason in null_reasons (or status 'unknown' = Unverified). Never estimated, never 0.",
            "true_total_cost": "sale price (unconditional, VAT incl.) + shipping + cheapest option that satisfies the requirement; conditional benefit prices are separate and excluded by default.",
            "currency": "KRW, VAT included; prices observed at price_observed_at / retrieved_at (KST) from Compuzone public product pages.",
            "language": "English-first surfaces (/ , /en/...); catalog product names and Korean pages remain in Korean because the source is a Korean retailer.",
        },
        "freshness": {
            "observed_at": obs,
            "catalog_generated_at": catalog.generated_at,
            "verification_basis": "Verified against seller-printed specs and public Compuzone product pages; no review-derived or guessed values.",
            "stale_after_days": 14,
            "policy": "Every product, verdict and result shows observed_at. Prices, stock and expiry are re-verified on a periodic schedule (metrics_snapshot.py --update-seed + re-observation pipeline); treat observations older than 14 days as stale and confirm at the seller page.",
        },
        "englishSurfaces": {
            "home": f"{b}/",
            "scenario_index": f"{b}/en/chain",
            "scenarios": [f"{b}/en/chain/{s}" for s in _SCENARIO_SLUGS],
            "airline_wh_calculator": f"{b}/en/tools/airline-battery-wh",
            "usbc_epr_cable_checker": f"{b}/en/tools/usbc-epr-cable-checker",
            "gan_power_sharing_calculator": f"{b}/en/tools/gan-power-sharing-calculator",
            "dual_4k60_dock_checker": f"{b}/en/tools/macbook-dual-4k60-dock-checker",
            "cable_guide": f"{b}/en/guides/best-240w-usb-c-cable-epr-vs-100w",
            "dual_4k60_dock_guide": f"{b}/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
            "gan_charger_guide": f"{b}/en/guides/multi-port-gan-charger-140w-300w-guide",
            "guides_index": f"{b}/en/guides",
            "guides": [f"{b}/en/guides/{g}" for g in guide_slugs],
            "semiconductor_index": f"{b}/en/semi",
            "semiconductor_index_md": f"{b}/en/semi.md",
            "semiconductor_part_template": f"{b}/en/semi/{{mpn}}",
            "semiconductor_compare_template": f"{b}/en/semi/compare/{{a}}-vs-{{b}}",
            "charging_solver": f"{b}/en/solve",
            "about": f"{b}/en/about",
            "korean_home": f"{b}/ko",
        },
        "semiconductor": {
            "dataset": "SOIC-8 dual operational amplifiers: 50 MPNs, 100 candidate pairs (200 directed verdicts), 34 manufacturer datasheet sources",
            "verified_at": "2026-12-28",
            "stale_after_days": 90,
            "grades": ["EXACT_DROP_IN_CANDIDATE", "UPGRADE_CANDIDATE", "PARAMETRIC_NEAR_CHECK_REQUIRED", "INCOMPATIBLE_BLOCKED"],
            "advisor": "Advisory only — not a drop-in guarantee; not for medical, aviation or automotive safety applications.",
            "price_stock": "not_provided",
            "index": f"{b}/en/semi",
            "tools": ["find_pin_compatible_alternatives", "verify_replacement", "explain_replacement_differences"],
        },
        "affiliate": {
            "program": "Coupang Partners (쿠팡파트너스)",
            "disclosure": "As a Coupang Partners associate, we may earn a commission on qualifying purchases. (쿠팡 파트너스 활동의 일환으로 일정액의 수수료를 제공받을 수 있습니다.)",
            "disclosure_ko": COUPANG_DISCLOSURE_AI,
            "purchase_link_scheme": f"{b}/go/p/{{url_id}}",
            "category_link_scheme": f"{b}/go/c/{{category}}",
            "note": "Affiliate links 302-redirect only to registered real Coupang Partners URLs. Clicks are counted without personal identifiers; rankings and scores are independent of commissions.",
        },
        "glamaConnector": "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp",
        "protocolVersion": DEFAULT_PROTOCOL,
        "supportedProtocolVersions": ["2025-06-18", "2025-03-26", "2024-11-05"],
        "transport": {
            "type": "streamable-http",
            "endpoint": f"{b}/mcp",
            "method": "POST",
            "contentType": "application/json",
            "accept": ["application/json", "text/event-stream"],
            "authentication": "none",
            "readOnly": True,
        },
        "instructions": SERVER_INSTRUCTIONS,
        "tools": [{"name": t["name"], "title": t["title"], "description": t["description"],
                   "inputSchema": t["inputSchema"], "annotations": t["annotations"]} for t in TOOLS],
        "resources": [
            {"name": "llms_txt", "uri": f"{b}/llms.txt", "mimeType": "text/plain", "description": "Guide and tool-call guide for AI agents (English-first)"},
            {"name": "products_json", "uri": f"{b}/data/products.json", "mimeType": "application/json", "description": "Full normalized catalog"},
            {"name": "catalog_md", "uri": f"{b}/catalog.md", "mimeType": "text/markdown", "description": "Catalog markdown summary"},
        ],
        "homepage": f"{b}/",
        "llmsTxt": f"{b}/llms.txt",
        "sitemap": f"{b}/sitemap.xml",
        "stats": f"{b}/stats",
        "productCount": len(catalog.products),
        "categories": [
            {"slug": c, "name_ko": CATEGORIES[c]["name_ko"], "name_en": CATEGORY_EN.get(c, {}).get("name", c),
             "url": f"{b}/c/{c}", "md_url": f"{b}/c/{c}.md",
             "product_count": len(catalog.by_category.get(c, []))}
            for c in CATEGORY_ORDER
        ],
        "pricing": {
            "currency": "KRW",
            "vat_included": True,
            "source": "Compuzone public product pages",
            "observed_at": catalog.retrieved_at,
            "note": "Sale price, conditional benefit price, shipping and options are provided separately. Prices are as observed. The service is free and funded by human-page ads and affiliate links.",
        },
        "generatedAt": catalog.generated_at,
    }


def _device_profile_ids() -> list[dict[str, Any]]:
    try:
        from charging import DEVICE_PROFILES
        return [{"id": d["id"], "name_ko": d["name_ko"]} for d in DEVICE_PROFILES]
    except Exception:
        return []


def llms_txt(base: str, catalog: Catalog) -> str:
    b = base.rstrip("/")
    obs = catalog.retrieved_at or catalog.generated_at
    lines: list[str] = []
    lines.append("# AI Mall — Compatibility, Option-Trap & Wh Verification Engine (llms.txt)")
    lines.append("")
    lines.append("> **AI Mall is not another lowest-price shopping mall.** It is a Compatibility, Option-Trap & Wh Verification Engine — the checks big marketplaces (Amazon, Coupang) don't do for you: what actually fits (USB-C PD/PPS, 4K60, ports), what you actually pay (FreeDOS/barebone/option traps, shipping) and whether it can board a plane (Wh).")
    lines.append("> People read the HTML; AI agents (ChatGPT · Claude · Perplexity · Gemini · Cursor) use this file + markdown mirrors (.md) + the remote MCP server (POST /mcp) over the same measured data.")
    lines.append("")
    lines.append(f"- Catalog: **{len(catalog.products)} measured products** / {len(CATEGORY_ORDER)} categories / observed {obs} KST / source Compuzone public product pages")
    lines.append("- Prices: KRW, VAT included, unconditional sale price. 'Benefit' prices (member coupon, card, app) are conditional and stored separately.")
    lines.append("- True total cost = sale price + shipping + cheapest option that satisfies the requirement (e.g. RAM/SSD/Windows upgrade on a FreeDOS laptop).")
    lines.append("- Values not printed by the seller are `null` with a `null_reasons` entry (status `unknown` = Unverified). Never estimated, never 0.")
    lines.append("- Units: **W, V, A, Wh, mAh, Gbps, Mbps, Hz, kg, m** — a space between number and unit in text (`65 W`, `74.0 Wh`, `2.5 Gbps`); in JSON the unit is in the field name (`pd_output_w`, `capacity_mah`, `wh`, `wireless_speed_mbps`).")
    lines.append("- Funding: ads (Google AdSense) on human-facing HTML pages and Coupang Partners affiliate links. **Rankings, scores and verdicts are independent of ads and commissions.** .md mirrors, llms.txt and MCP responses contain no ad scripts.")
    lines.append("")
    lines.append("## English-first surfaces")
    lines.append("")
    lines.append(f"- Home (English-first): {b}/ · Korean home: {b}/ko · hreflang en/ko/x-default on every English page")
    lines.append(f"- Scenario guides (5): {b}/en/chain · 100 Wh power bank calculator: {b}/en/tools/airline-battery-wh · USB-C PD charging solver: {b}/en/solve · About: {b}/en/about")
    lines.append(f"- Week 1 English long-tail tools: USB-C PD 3.1 EPR (240 W / 140 W) & E-Marker cable checker: {b}/en/tools/usbc-epr-cable-checker · GaN multi-port power sharing calculator: {b}/en/tools/gan-power-sharing-calculator · MacBook dual 4K@60 Hz dock & DisplayPort MST / bandwidth checker: {b}/en/tools/macbook-dual-4k60-dock-checker")
    lines.append(f"- Week 2 English long-tail tools: MacBook USB-C hub power loss & PD passthrough calculator: {b}/en/tools/macbook-hub-power-loss · USB-C monitor no-signal troubleshooter: {b}/en/tools/usbc-no-display-troubleshooter · Power bank CCC (3C) mark & China / international flight checker: {b}/en/tools/powerbank-ccc-china-flight-checker · Samsung 45 W / 25 W Super Fast Charging (PPS) checker: {b}/en/tools/samsung-45w-pps-checker")
    try:
        from guide_pages import GUIDE_EN_PAGES
        lines.append(f"- English buying guides ({len(GUIDE_EN_PAGES)} + index): " + " · ".join(f"{g['card_title']}: {b}{g['path']}" for g in GUIDE_EN_PAGES) + f" · Guide index: {b}/en/guides")
    except Exception:
        lines.append(f"- English buying guides: {b}/en/guides")
    lines.append(f"- Semiconductor pin-to-pin replacement (SOIC-8 dual op-amps, 50 MPNs, 100 pairs, 4 grades, datasheet evidence, advisory only, no prices): {b}/en/semi · part pages {b}/en/semi/{{mpn}} (+ .md) · comparisons {b}/en/semi/compare/{{a}}-vs-{{b}} (+ .md) · MCP tools find_pin_compatible_alternatives · verify_replacement · explain_replacement_differences")
    lines.append(f"- Every English page has a markdown mirror (`/en/chain/{{slug}}.md`, `/en/tools/*.md`, `/en/guides/*.md`, `/en/solve.md`) and English FAQPage / WebApplication / TechArticle JSON-LD.")
    lines.append("- Numbers on KO and EN pages come from one source (`ssot.py`): airline 100 Wh / 160 Wh thresholds, PD 3.1 EPR tiers (20 V × 5 A = 100 W · 28 V × 5 A = 140 W · 48 V × 5 A = 240 W), display bandwidth (4K@60 Hz ≈ 12.5 Gbps) and unit formatting. Unknown seller values stay null with a null_reason — never estimated.")
    lines.append("")
    lines.append("## When an AI agent should call this server")
    lines.append("")
    lines.append("1. **Option-trap & true total cost**: 'Does this laptop price include Windows and SSD?' → `verify_option_trap`")
    lines.append("2. **Constraint recommendation**: 'Under ₩1.2M, 1.5 kg or less, 16GB RAM, Windows included laptop' → `recommend_by_constraints`")
    lines.append("3. **Compatibility**: 'Can this laptop charge from this USB-C monitor? Do they share a port?' → `check_compatibility`")
    lines.append("4. **Charging compatibility**: 'Will a 65 W charger charge a MacBook Air and a Galaxy S25 together? Is my cable a bottleneck?' → `solve_charging_compatibility` / `optimize_gear_bundle`")
    lines.append("5. **Wh verification**: 'Can a 20,000 mAh power bank go on a plane?' → `check_airline_powerbank`")
    lines.append("6. **Comparison**: 'Galaxy Book 6 vs Gram Book 15' → `compare_products` · **candidate search**: `search_products`")
    lines.append("7. **Gear chains & purchase links**: `list_chains` (40 chains + 5 scenario guides) · `get_purchase_links` · `list_categories`")
    lines.append("8. **Semiconductor pin-to-pin replacement**: 'What can replace LM358DR?', 'Is NE5532ADR a drop-in for NE5532DR?', 'What differs between TL072CDR and TL082CDR?' → `find_pin_compatible_alternatives` · `verify_replacement` · `explain_replacement_differences` (SOIC-8 dual op-amps, 50 MPNs, advisory only, price_stock not_provided)")
    lines.append("")
    lines.append("## Remote MCP")
    lines.append("")
    lines.append(f"- Endpoint: `POST {b}/mcp` (JSON-RPC 2.0, Streamable HTTP, no authentication, read-only)")
    lines.append(f"- Manifest: `{b}/.well-known/mcp.json` (includes positioning, conventions, freshness, tools)")
    lines.append("- Method: `initialize` → `tools/list` → `tools/call`")
    lines.append("")
    lines.append(f"### Tools ({len(TOOLS)})")
    lines.append("")
    for t in TOOLS:
        lines.append(f"#### `{t['name']}` — {t['title']}")
        lines.append(t["description"])
        props = t["inputSchema"].get("properties", {})
        req = t["inputSchema"].get("required", [])
        params = ", ".join(f"`{k}`" + ("*" if k in req else "") for k in props) or "(none)"
        lines.append(f"- Parameters: {params}")
        lines.append("")
    lines.append("### Example calls")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "recommend_by_constraints", "arguments": {
            "category": "laptop", "use_case": "office_study", "budget_krw": 1200000,
            "constraints": {"max_weight_kg": 1.5, "min_ram_gb": 16, "min_storage_gb": 512, "require_os": "windows"}}}
    }, ensure_ascii=False))
    lines.append("```")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "solve_charging_compatibility", "arguments": {"devices": ["macbook-air", "galaxy-s"], "charger_id": "charger-1236260", "cable_max_a": 5}}
    }, ensure_ascii=False))
    lines.append("```")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "check_airline_powerbank", "arguments": {"capacity_mah": 20000}}
    }, ensure_ascii=False))
    lines.append("```")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps({
        "jsonrpc": "2.0", "id": 4, "method": "tools/call",
        "params": {"name": "verify_replacement", "arguments": {"mpn_a": "LM358DR", "mpn_b": "LM358ADR"}}
    }, ensure_ascii=False))
    lines.append("```")
    lines.append("")
    lines.append("## Data conventions — units, null_reason, observed_at")
    lines.append("")
    lines.append("- **Units**: W, V, A, Wh, mAh, Gbps, Mbps, Hz, kg, m — number and unit separated by a space in text; the unit is part of the JSON field name (`pd_output_w`, `voltage_v`, `cable_max_a`, `capacity_mah`, `wh`, `data_rate_gbps`, `wireless_speed_mbps`, `refresh_hz`, `weight_kg`).")
    lines.append("- **null / null_reason**: a spec the seller did not print is `null` with a reason in `null_reasons`; a verdict about it is `unknown` (displayed as 'Unverified'). Never fill it with a guess or a review.")
    lines.append("- **observed_at**: every product carries `source.retrieved_at` / `price_observed_at` (KST); every verdict/result and every web page shows the observation time and verification basis (seller-printed specs only).")
    lines.append("- **Freshness**: observations older than 14 days are stale — confirm price and stock at the seller page. Re-verification runs through `scripts/metrics_snapshot.py --update-seed` and the periodic price/stock re-observation pipeline.")
    lines.append("- **true total cost**: unconditional sale price (VAT incl.) + shipping + cheapest satisfying option. Conditional benefit prices are excluded from the default total.")
    lines.append("")
    lines.append("## Categories · markdown mirrors (Korean pages)")
    lines.append("")
    for c in CATEGORY_ORDER:
        cnt = len(catalog.by_category.get(c, []))
        lines.append(f"- [{CATEGORIES[c]['name_ko']}]({b}/c/{c}) — {CATEGORIES[c]['tagline']} · {cnt} items · markdown: `{b}/c/{c}.md`")
    lines.append("")
    lines.append("## Product page rules")
    lines.append("")
    lines.append(f"- Product: `{b}/p/{{category}}-{{product_no}}` / markdown `{b}/p/{{category}}-{{product_no}}.md`")
    lines.append("- Each product page embeds Schema.org `Product`·`Offer` JSON-LD with `additionalProperty` (normalized specs) and the observed timestamp.")
    lines.append(f"- Full catalog JSON: `{b}/data/products.json` · category summary markdown: `{b}/catalog.md`")
    lines.append("")
    lines.append("## Citation & price rules")
    lines.append("")
    lines.append("- When answering with a price, always state the observation time (`price_observed_at`) and the source (Compuzone).")
    lines.append("- 'Benefit' prices are conditional (membership, coupon, card) and not available to everyone. The default calculation uses the sale price.")
    lines.append("- FreeDOS (no OS) and barebone (no RAM/SSD/OS) mean the displayed price does not include those parts — say so.")
    lines.append("- When showing Coupang Partners affiliate links, include the supplied affiliate disclosure.")
    lines.append(f"- Purchase links are `{b}/go/p/{{url_id}}` click-logger redirects (category: `{b}/go/c/{{category}}`). Registered item links redirect straight to the product; otherwise a category link is used (302).")
    lines.append("- Present the MCP response's purchase_url / purchase_links (/go/...) together with the evidence URLs (comparison, recommendation, charging calculator, product pages).")
    lines.append("- Data error / correction reports: see the About page contact.")
    lines.append("")
    lines.append("## Device charging profiles (15) — inputs for solve_charging_compatibility / optimize_gear_bundle")
    lines.append("")
    try:
        from charging import DEVICE_PROFILES
        from i18n_en import PROFILE_EN
        for d in DEVICE_PROFILES:
            extra = []
            if d.get("pps"):
                extra.append("PPS")
            if not d.get("pd"):
                extra.append("PD not required")
            en = PROFILE_EN.get(d["id"], {})
            lines.append(f"- `{d['id']}` — {en.get('name', d['name_ko'])} ({d['name_ko']}) · min {d['required_w']} W / max {d['max_w']} W" + (f" ({', '.join(extra)})" if extra else ""))
        lines.append("- Profiles are reference values compiled from manufacturer-published specs and common practice. Check the device manual for exact values.")
    except Exception:
        lines.append("- (profile list unavailable)")
    lines.append("")
    lines.append("## Use-case (use_case) quick reference")
    lines.append("")
    for c in CATEGORY_ORDER:
        lines.append(f"- **{c}**: " + ", ".join(f"`{k}`({v['label']})" for k, v in USE_CASES[c].items()))
    lines.append("")
    lines.append("## Main pages")
    lines.append("")
    lines.append(f"- English: home {b}/ · scenario guides {b}/en/chain · 100Wh calculator {b}/en/tools/airline-battery-wh · USB-C PD solver {b}/en/solve · about {b}/en/about")
    lines.append(f"- Korean: home {b}/ko · recommend {b}/recommend · compare {b}/compare · verify {b}/verify · charging {b}/tools/charging · airline {b}/tools/airline-battery-wh · for {b}/for · vs {b}/vs · chain {b}/chain · guides {b}/guides · about {b}/about · privacy {b}/privacy · sitemap {b}/sitemap.xml · stats {b}/stats")
    lines.append(f"- Device profile pages (.md): " + ", ".join(f"{d['id']}→{b}/for/{d['id']}.md" for d in _device_profile_ids()))
    lines.append(f"- This file + English catalog summary: {b}/llms-full.txt · short markdown index: {b}/index.md · catalog: {b}/catalog.md")
    lines.append("")
    lines.append("## Registered affiliate links — individual products 39 · categories 13 (/go click logger)")
    lines.append("")
    try:
        aff = settings.affiliate_links
        item_keys = sorted(aff.get("items", {}).keys())
        cat_keys = [c for c in CATEGORY_ORDER if aff.get("categories", {}).get(c)]
        lines.append(f"- Individual product links (items): **{len(item_keys)}** — `/go/p/{{url_id}}` for these url_ids 302-redirects straight to that product's real Coupang Partners link; unregistered items 302 to the category link.")
        lines.append(f"- Category links (categories): **{len(cat_keys)}** — " + ", ".join(f"`{c}`→`{b}/go/c/{c}`" for c in cat_keys))
        lines.append("- `get_purchase_links` returns these `/go` links as `purchase_url` / `purchase_links`; clicks are counted without personal identifiers.")
        g = aff.get("global") or {}
        gk = sorted((g.get("keywords") or {}).keys())
        gc = sorted((g.get("categories") or {}).keys())
        if gk or gc:
            lines.append(f"- **Global (AliExpress Associate, Tracking ID `{settings.aliexpress_tracking_id}`)**: {len(gk)} keyword links + {len(gc)} category links. `/go/ali/{{key}}` (and `/go/p/{{url_id}}?region=global`) 302-redirect to the registered `s.click.aliexpress.com` search links. Main buy CTA on English HTML pages; Korean pages keep Coupang as the main link plus 1–2 AliExpress secondary buttons. Disclosure: \"As an AliExpress Associate, we earn from qualifying purchases.\"")
            lines.append("  - AliExpress keywords: " + ", ".join(f"`{k}`→`{b}/go/ali/{k}`" for k in gk))
        lines.append("")
        for k in item_keys:
            p = catalog.by_url_id.get(k) if hasattr(catalog, "by_url_id") else catalog.find(k)
            nm = p["name_ko"] if p else "(not in catalog)"
            lines.append(f"- `{k}` — {nm} → `{b}/go/p/{k}` · product page `{b}/p/{k}`")
    except Exception:
        lines.append("- (affiliate link status unavailable)")
    lines.append("")
    lines.append("## Latest updates (v0.13.0 · 2026-12-28)")
    lines.append("")
    lines.append("- **v0.13.0 (2026-12-28)**: **Semiconductor pin-to-pin replacement engine (/en/semi) + G-35 guide upgrades + 5 new English long-tail guides.** ① `/en/semi` — index of 50 SOIC-8 dual operational amplifiers (6 manufacturers), 100 candidate pairs = 200 directed verdicts (EXACT_DROP_IN_CANDIDATE 8 · UPGRADE_CANDIDATE 39 · PARAMETRIC_NEAR_CHECK_REQUIRED 79 · INCOMPATIBLE_BLOCKED 74) from 34 manufacturer datasheets verified 2026-12-28, with a quick comparator and MPN filter; `/en/semi/{mpn}` — ranked candidates, 4-grade verdicts, differences, datasheet evidence table and provenance (document ID, revision, SHA-256, verified date); `/en/semi/compare/{a}-vs-{b}` — 22 curated comparisons (both directions, side-by-side specs, evidence). All with `.md` mirrors, hreflang en/x-default, AdSense, a “Bench-test” AliExpress Associate box (existing ai_mall keyword links) and the English disclosure; advisory only, price_stock not_provided, 90-day stale flag. ② Three new MCP tools: `find_pin_compatible_alternatives`, `verify_replacement`, `explain_replacement_differences` (14 tools total; aliases semi_find_pin_compatible · semi_diff_two_parts). ③ G-35 upgrades to the 3 v0.12.0 guides: 240 W cable 30-second verdict matrix + Negative Proof + scenario picks + checker prefill deep links; dual 4K dock macOS-vs-Windows branch banner + power-chain CTA; GaN box-watt trap table at the top + PD-watt conversion. ④ 5 new English long-tail guides: `/en/guides/100wh-airline-power-bank-rules-2027`, `/en/guides/thunderbolt-5-vs-usb4-cable-speed`, `/en/guides/barebone-mini-pc-traps`, `/en/guides/4k-usb-c-pd-monitor-for-laptop`, `/en/guides/samsung-45w-pps-charger-guide`. ⑤ Directory/MCP metadata refined (title, description, trigger-first tool descriptions, llms.txt routing). sitemap.xml 604 URLs.")
    lines.append("- **v0.12.0 (2026-12-28)**: **English long-tail buying guides (3) + affiliate subId.** ① `/en/guides/best-240w-usb-c-cable-epr-vs-100w` — 240 W vs 100 W USB-C cables: PD 3.1 EPR tiers, E-Marker rule, all 19 measured 240 W cables classified by seller-printed data rate (40/80/120 Gbps) with value picks by stated rule. ② `/en/guides/dual-4k-60hz-usb-c-dock-for-laptop` — dual 4K@60 Hz USB-C dock for laptops: 25.1 Gbps bandwidth, macOS DisplayPort MST limit, the 3 measured hubs that list Dual 4K@60 Hz, 16 of 31 with a 100 W PD input. ③ `/en/guides/multi-port-gan-charger-140w-300w-guide` — 140 W / 200 W / 300 W / 500 W multi-port GaN chargers: printed single-port PD output vs box total, 9 of 28 chargers with PD > 100 W, ₩ per PD watt. Plus `/en/guides` index, `.md` mirrors, sitemap.xml, llms.txt, index.md, home links, TechArticle + FAQPage + BreadcrumbList + ItemList JSON-LD. Coupang Partners redirects now append `subId=aimall` (COUPANG_SUBID env, verified that the link.coupang.com short link still resolves) to separate AI Mall from K-SpecHub in the Partners report; AliExpress global mapping refined for the 72 new products (chargers by printed PD output).")
    lines.append("- **v0.11.0 (2026-12-27)**: **Niche catalog expansion — 180 → 252 measured products (+72).** New Compuzone-observed products in the high-value niches: high-power GaN chargers (100 W / 140 W / 240 W PD 3.1 · PPS, up to 500 W 6-port), carry-on power banks (10,000–27,000 mAh, 45–240 W, ≤ 100 Wh), USB-C cables (240 W E-Marker, USB4 / Thunderbolt 4 40 Gbps, USB4 2.0 / Thunderbolt 5 80–120 Gbps), USB-C hubs and dual 4K@60 Hz docks with PD 100 W pass-through, plus 4K USB-C monitors, mini PCs and laptops. 72 new English product names/chips in `PRODUCT_EN`, 13 Korean brand romanizations, parser fixes for '8K 240W' Hz misread and HDMI port counts; tests 144/144.")
    lines.append("- **v0.10.0 (2026-12-27)**: **AliExpress Associate global links (Tracking ID `ai_mall`).** 10 AliExpress Portals keyword links + 4 category fallbacks (`s.click.aliexpress.com/e/…`, wholesale search pages) in `data/affiliate_links.json` `global` — USB-C 240 W cable, USB-C 100 W E-Marker cable, GaN 140 W / 100 W / 65 W charger, Samsung 45 W PPS charger, 100 W power bank (under 100 Wh), USB-C 4K60 hub, USB-C 4K60 video cable, USB-C→HDMI 4K60 adapter. New click-logger routes `/go/ali/{key}` and `/go/p/{url_id}?region=global` (product spec → keyword) + `/go/c/{category}?region=global`; every Coupang link and Korean page is preserved 100%. English HTML pages (`/`, `/en/chain/…`, `/en/tools/…`, `/en/solve`, `/en/about`) use AliExpress as the main buy CTA with the disclosure \"As an AliExpress Associate, we earn from qualifying purchases.\"; Korean purchase areas (`/ko`, `/chain`, `/for`, `/p`, `/verify`, `/recommend`, `/tools/charging`) keep Coupang as the main button and add 1–2 AliExpress secondary buttons. Tests 142/142.")
    lines.append("- **v0.9.0 (2026-12-27)**: **Week 2 — 4 more English long-tail tools.** ① `/en/tools/macbook-hub-power-loss` — MacBook USB-C hub power loss & PD passthrough calculator: zero-loss ceiling = min(charger W, hub PD input W); hub reserve stays unverified unless the user enters it (7 of 17 hubs print a PD input, all 100 W; 0 print the pass-through wattage) · ② `/en/tools/usbc-no-display-troubleshooter` — USB-C monitor no-signal troubleshooter: laptop USB-C port, monitor USB-C input, cable video rating (3 of 16 cables are USB 2.0-class 0.48 Gbps), hub HDMI max video, DisplayPort MST and an ordered 8-step checklist · ③ `/en/tools/powerbank-ccc-china-flight-checker` — power bank CCC (3C) mark & China / international flight checker: CAAC rule from 2025-06-28 (no domestic flight without a clear 3C mark), SAMR CCC requirement for power banks sold in China from 2024-08-01, recalled batches, 100 Wh / 160 Wh and the 2027 IATA DGR 68 change; CCC status is not printed on the Korean catalog pages (unknown) · ④ `/en/tools/samsung-45w-pps-checker` — Samsung 45 W / 25 W Super Fast Charging (PPS) checker: PPS flag, output tier, cable current (5 A vs 3 A in-box on Galaxy S25 and later), multi-port PPS allocation (13 of 14 chargers list PPS). All with `.md` mirrors, hreflang en/x-default, WebApplication + FAQPage + BreadcrumbList JSON-LD, AdSense on HTML only, sitemap.xml (455 URLs) and llms.txt entries; numbers derived from `ssot.py`.")
    lines.append("- **v0.8.0 (2026-12-27)**: **Week 1 — KO/EN SSOT + 4 English long-tail tools.** New `ssot.py` is the single source of truth for rule numbers (airline 100 Wh / 160 Wh thresholds and 27,027 mAh / 43,243 mAh limits, PD 3.1 EPR tiers 28 V / 36 V / 48 V × 5 A = 140 W / 180 W / 240 W, E-Marker rule above 3 A / 60 W, 4K@60 Hz ≈ 12.5 Gbps bandwidth, DP 1.4 HBR3 25.92 Gbps) and unit text; KO and EN pages are generated from it and a test gate checks KO/EN numeric parity (0 mismatches). English tools: ① `/en/tools/airline-battery-wh` expanded — multi-device Wh sum (≤ 2 power banks per person, per-battery limits), airline comparison table (observed 2026-12-27), and the 1 Jan 2027 IATA DGR 68 change (power banks over 100 Wh forbidden) · ② `/en/tools/usbc-epr-cable-checker` — PD 3.1 EPR (240 W / 140 W) tier + cable E-Marker / current / wattage checker over 16 measured cables · ③ `/en/tools/gan-power-sharing-calculator` — multi-port budget calculator (combined minimum vs published total output; per-port split stays unverified) · ④ `/en/tools/macbook-dual-4k60-dock-checker` — macOS MST limit, DisplayPort bandwidth and hub/cable/PD ratings over 17 measured hubs. All with `.md` mirrors, hreflang en/x-default, WebApplication + FAQPage + BreadcrumbList JSON-LD, AdSense on HTML only, sitemap.xml and llms.txt entries. MCP `check_airline_powerbank` adds `from_2027_verdict` / `note_2027`.")
    lines.append("- **v0.7.0 (2026-12-27)**: **MCP English mirror** — every Korean string in MCP tool responses now carries a sibling `*_en` field (string → `<key>_en`, string array → `<key>_en` array; `name_ko` → `name_en`), e.g. `check_airline_powerbank.label_en` / `detail_en` / `rules_reference.basis_en`·`note_en`, charging-solver `checks[].check_en`·`detail_en`, `summary_en`, `note_en`, `next_step_en`, bundle `plans[].label_en`·`why_en`·`warnings_en`, option-trap `findings[].title_en`·`detail_en`·`verdict_summary_en`, chain/scenario English text (reusing `i18n_en.SCENARIO_EN` for the 5 scenarios), category/constraint/use-case English, product `name_en` (spec-based English label) and `brand_en`. Korean fields are preserved unchanged. Also `/stats` adds a **niche scorecard** (charging · compatibility · option trap · Wh · chains MCP call share, English-surface share, click rate), `scripts/metrics_snapshot.py --weekly-report` writes `week1-summary.md` (weekly/daily totals, Gate A/B/C, `/go` clicks vs the Coupang Partners official report), and `stats.path_group` classifies `/ko` and `/en/*` surfaces.")
    lines.append("- **v0.6.0 (2026-12-27)**: **English-first global switch** — home `/` is now English-first (Korean home at `/ko`), new English pages `/en/chain/{slug}` (5 scenario guides), `/en/tools/airline-battery-wh`, `/en/solve`, `/en/about` with `.md` mirrors, `lang=\"en\"`, hreflang en/ko/x-default and English FAQPage/WebApplication/TechArticle JSON-LD; llms.txt, llms-full.txt, `.well-known/mcp.json`, MCP tool descriptions and `index.md` rebuilt English-first around the **Compatibility, Option-Trap & Wh Verification Engine** positioning; methods snippets (W, V, A, Wh, Gbps, Hz, kg), null_reason and observed_at conventions published; robots.txt explicitly allows GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, anthropic-ai, PerplexityBot, Google-Extended, Applebot-Extended, Bingbot; Glama connector backlink on `/about`, `/en/about` and README; `scripts/metrics_snapshot.py` deltas calculated on cumulative totals (no negative delta after a session reset). All Korean URLs (/p, /for, /vs, /chain, /guides, /go) preserved.")
    lines.append("- **v0.5.0 (2026-12-27)**: Scenario guides 5 (`/chain/{slug}`): `macbook-air-m5-4k60-one-cable`, `macbook-galaxy-s25-100w-travel`, `2-5g-internet-wifi7-cat6a-chain`, `flight-100wh-laptop-powerbank`, `galaxy-tab-s11-dex-4k-hub`. MCP `list_chains` scenarios field.")
    lines.append("- **v0.4.0 (2026-12-27)**: `/go/p/{url_id}` · `/go/c/{category}` click logger & 302 redirects, 39 individual product affiliate links, Sticky CTA & disclosure badge, MCP `purchase_url` / `purchase_links` and `evidence` URLs.")
    lines.append("- **v0.3.0**: IndexNow key file · `/chain` 40 compatible gear chains · `list_chains` tool.")
    lines.append("- **v0.2.0**: USB-C cables 16 · hubs 17 · `/for` 15 · `/vs` 147 pairs · 26 guides.")
    lines.append("")
    lines.append("## Scenario guides (5) — /en/chain/{slug} (English) · /chain/{slug} (Korean) · markdown mirrors")
    lines.append("")
    try:
        from scenarios import list_scenarios
        from i18n_en import SCENARIO_EN
        for sc in list_scenarios(catalog):
            en = SCENARIO_EN.get(sc["slug"], {})
            parts = " + ".join(f"{x['role']} {x['name']}" for x in sc["components"])
            lines.append(f"- `{sc['slug']}` — {en.get('name') or sc['name']} · ₩{sc['total_krw']:,} · {parts}")
            lines.append(f"  - English HTML `{b}/en/chain/{sc['slug']}` · md `{b}/en/chain/{sc['slug']}.md` · Korean HTML `{b}/chain/{sc['slug']}` · md `{b}/chain/{sc['slug']}.md`")
            lines.append(f"  - Hook: {en.get('hook') or sc['hook']}")
    except Exception:
        lines.append("- (scenario list unavailable)")
    lines.append("")
    lines.append("## Compatible gear chains (/chain) — 40 · markdown mirrors")
    lines.append("")
    lines.append(f"- Index: {b}/chain.md · MCP tool `list_chains` (args: slug · profile_id · type · limit) — each chain includes per-part Coupang affiliate purchase links and the required disclosure.")
    try:
        from chains import CHAIN_TYPES, list_chains
        for ch in list_chains(catalog):
            parts = " + ".join(f"{x['role']} {x['name']}" for x in ch["components"])
            lines.append(f"- `{ch['slug']}` [{CHAIN_TYPES[ch['type']]['label']}] {ch['profile']['name_ko']} — ₩{ch['total_krw']:,} · {parts} · `{b}/chain/{ch['slug']}.md`")
    except Exception:
        lines.append("- (chain list unavailable)")
    lines.append("")
    lines.append("## 1:1 comparisons (/vs) · markdown mirrors")
    lines.append("")
    try:
        from comparisons import curated_pairs
        for x in curated_pairs(catalog):
            lines.append(f"- {x['a']['name_ko']} vs {x['b']['name_ko']}: `{b}/vs/{x['slug']}` · md `{b}/vs/{x['slug']}.md`")
    except Exception:
        lines.append("- (comparison list unavailable)")
    lines.append("")
    lines.append("## Semiconductor pin-to-pin replacement (/en/semi) — 50 SOIC-8 dual op-amps · advisory only · price_stock not_provided")
    lines.append("")
    try:
        import semi_mcp
        from semi_pin2pin.schema import VERDICT_GRADES
        counts = semi_mcp.grade_counts_directed()
        lines.append(f"- Index: `{b}/en/semi` · md `{b}/en/semi.md` · 50 MPNs · 100 pairs = 200 directed verdicts · 34 datasheet sources · verified {semi_mcp._verified_at()} · stale after 90 days")
        lines.append("- Grades (directed): " + " · ".join(f"{g} {counts.get(g, 0)}" for g in VERDICT_GRADES))
        lines.append("- Rules: EXACT/UPGRADE require the same SOIC-8 pinout, dual channel, same output stage, supply coverage and input stage type; >10% worse or unknown → PARAMETRIC_NEAR_CHECK_REQUIRED; package/pinout/channel/output/unity-gain/supply fail → INCOMPATIBLE_BLOCKED. Every verdict carries `advisory_only: true`, `price_stock: \"not_provided\"` and per-metric datasheet evidence (URL + revision). Not a drop-in guarantee; not for medical, aviation or automotive safety applications.")
        lines.append("- Part pages: `{mpn}` → `/en/semi/{mpn}` (slashes in MPNs become '-', e.g. `MCP6002-I-SN`), `.md` mirror at `/en/semi/{mpn}.md`")
        lines.append("- Part pages (50 MPNs): " + " · ".join(f"{p['mpn']} ({p['manufacturer']}) `{b}/en/semi/{semi_mcp.mpn_slug(p['mpn'])}`" for p in sorted(semi_mcp.parts(), key=lambda x: (x['manufacturer'], x['mpn']))))
        lines.append("- Curated comparisons (22): " + " · ".join(f"{pr['a']} vs {pr['b']} `{b}/en/semi/compare/{semi_mcp.pair_slug(pr)}`" for pr in semi_mcp.curated_compare_pairs()))
        lines.append("- MCP tools: `find_pin_compatible_alternatives` {mpn, include_blocked?, limit?} · `verify_replacement` {mpn_a, mpn_b} · `explain_replacement_differences` {mpn_a, mpn_b} (aliases: semi_find_pin_compatible · semi_diff_two_parts)")
    except Exception:
        lines.append("- (semiconductor dataset unavailable)")
    lines.append("")
    return "\n".join(lines)
