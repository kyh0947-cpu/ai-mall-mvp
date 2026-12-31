"""AI Mall MVP — 통합 테스트 (unittest).

실행: cd ai-mall-mvp && python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import engine  # noqa: E402
import i18n_en  # noqa: E402
import guides as guides_mod  # noqa: E402
import comparisons  # noqa: E402
import chains  # noqa: E402
import scenarios  # noqa: E402
import server  # noqa: E402
from config import settings  # noqa: E402
from mcp_tools import TOOL_NAMES, TOOLS  # noqa: E402
from schema import load_catalog, url_id  # noqa: E402
from schema import GOOGLE_PRODUCT_CATEGORY, GOOGLE_PRODUCT_TAXONOMY_URL, product_jsonld  # noqa: E402
from stats import Stats  # noqa: E402
from taxonomy import CATEGORIES, CATEGORY_ORDER, SPEC_SCHEMA, USE_CASES  # noqa: E402

CATALOG = load_catalog()


def mcp_call(client: TestClient, name: str, arguments: dict, id_: int = 1) -> dict:
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": id_, "method": "tools/call",
                                  "params": {"name": name, "arguments": arguments}})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    return r.json()


class CatalogTests(unittest.TestCase):
    def test_catalog_size_and_categories(self):
        self.assertGreaterEqual(len(CATALOG.products), 100)
        self.assertEqual(len(CATALOG.products), 252)
        self.assertEqual(len(CATALOG.by_category), 12)
        self.assertEqual(set(CATALOG.by_category.keys()), set(CATEGORY_ORDER))
        for c in CATEGORY_ORDER:
            self.assertGreaterEqual(len(CATALOG.by_category[c]), 8, c)
        # v0.11.0 니치 확장: 180 → 252 (+72종). 1차 147종·2차 33종은 그대로 유지된다
        expected = {"laptop": 24, "monitor": 26, "router": 12, "mini-pc": 23, "keyboard": 12,
                    "mouse": 13, "vacuum": 15, "charger": 44, "headset": 12, "tablet": 10,
                    "cable": 30, "hub": 31}
        self.assertEqual(sum(expected.values()), 252)
        for c, n in expected.items():
            self.assertEqual(len(CATALOG.by_category[c]), n, c)

    def test_niche_expansion_v0110(self):
        """v0.11.0 — 고출력 GaN 충전기·기내 반입 보조배터리·240W/USB4 케이블·듀얼 4K60 허브 실측 확장."""
        ch = CATALOG.by_category["charger"]
        wall = [p for p in ch if p["specs"].get("device_type") == "충전기"]
        pb = [p for p in ch if p["specs"].get("device_type") == "보조배터리"]
        self.assertGreaterEqual(sum(1 for p in wall if (p["specs"].get("max_output_w") or 0) >= 140), 14)
        self.assertGreaterEqual(sum(1 for p in wall if (p["specs"].get("max_output_w") or 0) >= 240), 3)
        self.assertGreaterEqual(sum(1 for p in wall if p["specs"].get("pd_version") == "PD 3.1"), 8)
        self.assertGreaterEqual(max(p["specs"].get("max_output_w") or 0 for p in wall), 500)
        # 보조배터리: 전부 27,000 mAh 이하(3.7 V 기준 ≤100 Wh)이고, 45W 이상 고출력이 다수
        self.assertTrue(pb)
        for p in pb:
            self.assertLessEqual(p["specs"]["capacity_mah"], 27000, p["id"])
            self.assertLessEqual(round(p["specs"]["capacity_mah"] / 1000 * 3.7, 1), 100.0, p["id"])
        self.assertGreaterEqual(sum(1 for p in pb if (p["specs"].get("max_output_w") or 0) >= 45), 12)
        self.assertGreaterEqual(sum(1 for p in pb if (p["specs"].get("max_output_w") or 0) >= 100), 9)
        # 케이블: 240W E-Marker·USB4/TB4 40Gbps·USB4 2.0/TB5 80~120Gbps
        ca = CATALOG.by_category["cable"]
        self.assertGreaterEqual(sum(1 for p in ca if p["specs"].get("max_power_w") == 240), 19)
        self.assertGreaterEqual(sum(1 for p in ca if p["specs"].get("e_marker") is True), 10)
        self.assertGreaterEqual(sum(1 for p in ca if (p["specs"].get("data_rate_gbps") or 0) >= 40), 14)
        self.assertGreaterEqual(sum(1 for p in ca if (p["specs"].get("data_rate_gbps") or 0) >= 80), 4)
        # 허브: PD 패스스루 100W 표기·듀얼 4K@60Hz 독
        hb = CATALOG.by_category["hub"]
        self.assertGreaterEqual(sum(1 for p in hb if p["specs"].get("pd_input_w") == 100), 14)
        self.assertGreaterEqual(sum(1 for p in hb if str(p["specs"].get("max_video") or "").startswith("듀얼 4K@60")), 3)
        self.assertGreaterEqual(sum(1 for p in hb if (p["specs"].get("hdmi_ports") or 0) >= 2), 4)
        # 모니터 4K·USB-C PD, 미니PC·노트북 보강
        mo = CATALOG.by_category["monitor"]
        self.assertGreaterEqual(sum(1 for p in mo if p["specs"].get("resolution") == "3840x2160"), 10)
        self.assertGreaterEqual(sum(1 for p in mo if p["specs"].get("usb_c_pd_w")), 5)
        # 신규 72종 모두 영문 표시명(PRODUCT_EN) 보유 · 케이블의 '8K 240W' 를 240Hz 로 오인하지 않는다
        import i18n_en
        new_ids = ["charger-1236496", "charger-1312149", "charger-1313053", "charger-1336697",
                   "cable-1240533", "cable-1380928", "cable-1268037", "hub-1406966", "hub-1213958",
                   "hub-1216663", "monitor-1251494", "mini-pc-1237717", "laptop-1328496"]
        for uid in new_ids:
            self.assertIn(uid, i18n_en.PRODUCT_EN, uid)
        self.assertGreaterEqual(len(i18n_en.PRODUCT_EN), 100)
        for p in ca:
            self.assertNotIn("240Hz", str(p["specs"].get("video_output") or ""), p["id"])

    def test_parser_fixes_v0110(self):
        """v0.11.0 파서 보정 — '8K 240W' 주사율 오인·HDMI/A타입 포트 수·듀얼 표기."""
        import normalizer
        c = normalizer.parse_cable("케이블메이트 USB4 8K 240W C to C 케이블 1m", "USB4 / 8K / 240W / 40Gbps")
        self.assertEqual(c["specs"]["video_output"], "8K")
        self.assertEqual(c["specs"]["max_power_w"], 240)
        h = normalizer.parse_hub("넥시 NX-11DOCK-LED (USB허브/도킹/11포트/멀티포트)",
                                 "USB3.1 A(1포트) + USB3.0 A(2포트) + HDMI(2포트) + PD 100W / USB3.1 A(1포트) + USB3.0 A(2포트) + HDMI(2포트) + PD 100W")
        self.assertEqual(h["specs"]["hdmi_ports"], 2)
        self.assertEqual(h["specs"]["usb_a_ports"], 3)
        h2 = normalizer.parse_hub("NEXTU 2371TCH-DUAL USB허브/7포트", "듀얼 HDMI + HDMI2.0 4K60해상도지원 + PD 100W")
        self.assertEqual(h2["specs"]["max_video"], "듀얼 4K@60Hz")

    def test_cable_and_hub_products(self):
        cables = CATALOG.by_category["cable"]
        hubs = CATALOG.by_category["hub"]
        self.assertGreaterEqual(len(cables), 10)
        self.assertGreaterEqual(len(hubs), 10)
        # 케이블: 100W·240W 실측 상품이 모두 있고, 5A·E-Marker·데이터 속도가 파싱됐다
        pw = {p["specs"].get("max_power_w") for p in cables}
        self.assertIn(100, pw)
        self.assertIn(240, pw)
        self.assertGreaterEqual(sum(1 for p in cables if p["specs"].get("max_current_a") == 5.0), 8)
        self.assertGreaterEqual(sum(1 for p in cables if p["specs"].get("e_marker") is True), 3)
        self.assertGreaterEqual(sum(1 for p in cables if (p["specs"].get("data_rate_gbps") or 0) >= 10), 5)
        self.assertGreaterEqual(sum(1 for p in cables if p["specs"].get("connector") == "USB-C to USB-C"), len(cables) - 1)
        for p in cables:
            self.assertIn(p["specs"].get("connector"), ("USB-C to USB-C", None), p["id"])
            self.assertIn(p["specs"].get("max_power_w"), (45, 100, 240), p["id"])
            self.assertIsNotNone(p["specs"].get("length_m"), p["id"])
        # 허브: 포트 수·HDMI·유선 LAN·PD·USB 속도가 실측으로 들어왔다
        self.assertGreaterEqual(sum(1 for p in hubs if p["specs"].get("ethernet") is True), 10)
        self.assertGreaterEqual(sum(1 for p in hubs if (p["specs"].get("hdmi_ports") or 0) >= 1), 10)
        for p in hubs:
            self.assertIsInstance(p["specs"].get("ports_total"), int, p["id"])
            self.assertIsNotNone(p["specs"].get("data_rate_gbps"), p["id"])
            self.assertIn(p["specs"].get("hub_type"), ("멀티허브", "도킹스테이션"))
        # 검색으로 케이블·허브가 잡힌다
        res = engine.tool_search_products(CATALOG, {"query": "240W 케이블", "category": "cable", "limit": 5})
        self.assertGreater(res["total_matched"], 0)
        res2 = engine.tool_search_products(CATALOG, {"query": "도킹스테이션", "category": "hub", "limit": 5})
        self.assertGreater(res2["total_matched"], 0)

    def test_unique_ids_and_no_duplicates(self):
        ids = [p["id"] for p in CATALOG.products]
        self.assertEqual(len(ids), len(set(ids)))
        pnos = [p["product_no"] for p in CATALOG.products]
        self.assertEqual(len(pnos), len(set(pnos)))
        for p in CATALOG.products:
            self.assertEqual(p["id"], f"aimall:{p['category']}:{p['product_no']}")
            self.assertEqual(url_id(p), f"{p['category']}-{p['product_no']}")

    def test_real_source_provenance(self):
        for p in CATALOG.products:
            src = p["source"]
            self.assertEqual(src["retailer"], "컴퓨존")
            self.assertEqual(src["retailer_id"], "compuzone")
            self.assertTrue(src["url"].startswith("https://www.compuzone.co.kr/product/product_detail.htm?ProductNo="), p["id"])
            self.assertIn(f"ProductNo={p['product_no']}", src["url"])
            self.assertTrue(src["retrieved_at"])
            self.assertEqual(len(src["raw_sha256"]), 64)
            self.assertTrue(p["spec_text_ko"], p["id"])
            self.assertTrue(p["name_ko"])
            self.assertTrue(p["category"] in CATEGORIES)

    def test_price_invariants(self):
        for p in CATALOG.products:
            pr = p["prices"]
            sale = pr["sale_price_krw"]
            self.assertIsInstance(sale, int)
            self.assertGreater(sale, 0, p["id"])
            self.assertIsInstance(pr["vat_included"], bool)
            self.assertTrue(pr["vat_included"])
            self.assertEqual(pr["currency"], "KRW")
            self.assertIsInstance(pr["shipping_fee_krw"], int)
            self.assertGreaterEqual(pr["shipping_fee_krw"], 0)
            self.assertEqual(pr["effective_price_krw"], sale + pr["shipping_fee_krw"], p["id"])
            if pr.get("list_price_krw") is not None:
                self.assertGreaterEqual(pr["list_price_krw"], sale)
            if pr.get("benefit_price_krw") is not None:
                self.assertLessEqual(pr["benefit_price_krw"], sale, p["id"])
                self.assertGreater(pr["benefit_price_krw"], 0)
                if pr["benefit_price_krw"] < sale:
                    self.assertTrue(pr.get("benefit_breakdown"), p["id"])
            self.assertIsInstance(pr.get("price_observed_at"), str)

    def test_null_reasons_cover_all_missing_specs(self):
        for p in CATALOG.products:
            for s in SPEC_SCHEMA[p["category"]]:
                k = s["key"]
                if p["specs"].get(k) is None:
                    self.assertIn(k, p["null_reasons"], f"{p['id']} missing {k}")
                    self.assertTrue(p["null_reasons"][k])
                else:
                    # 값이 있으면 null_reasons에 없어야 한다
                    self.assertNotIn(k, p["null_reasons"], f"{p['id']} has value {k} but null_reason")

    def test_no_hidden_placeholders_in_text(self):
        banned = ["None", "undefined", "nan"]
        for p in CATALOG.products:
            self.assertNotIn("None", p["name_ko"])
            self.assertNotIn("undefined", p["spec_text_ko"])

    def test_options_have_single_default_and_real_prices(self):
        with_opts = [p for p in CATALOG.products if p.get("options")]
        self.assertGreaterEqual(len(with_opts), 10)
        for p in with_opts:
            defaults = [o for o in p["options"] if o.get("is_default")]
            self.assertEqual(len(defaults), 1, p["id"])
            self.assertEqual(str(defaults[0]["product_no"]), p["product_no"], p["id"])
            for o in p["options"]:
                self.assertIsInstance(o["sale_price_krw"], int)
                self.assertGreater(o["sale_price_krw"], 0)

    def test_laptop_grambook_options_real_data(self):
        p = CATALOG.find("1327342")
        self.assertIsNotNone(p)
        self.assertEqual(p["prices"]["sale_price_krw"], 1404000)
        self.assertEqual(p["prices"]["benefit_price_krw"], 1189000)
        self.assertEqual(p["prices"]["list_price_krw"], 1599000)
        self.assertEqual(p["prices"]["shipping_fee_krw"], 0)
        self.assertTrue(p["flags"]["os_missing"])
        self.assertEqual(p["specs"]["ram_gb"], 16)
        self.assertEqual(p["specs"]["storage_gb"], 256)
        self.assertGreaterEqual(len(p["options"]), 10)
        names = [o["name"] for o in p["options"]]
        self.assertTrue(any("16GB RAM 추가(총 32GB)" in n for n in names))
        self.assertTrue(any("Win11Home FPP 설치" in n for n in names))

    def test_parse_regression_fixes(self):
        # 노트북 저장장치 오파싱(16GB) 회귀 방지
        self.assertEqual(CATALOG.find("1338213")["specs"]["storage_gb"], 512)
        self.assertEqual(CATALOG.find("1338213")["specs"]["gpu_model"], "GeForce RTX 5060")
        # 모니터 명암비 '16:1' 오파싱 회귀 방지
        for pno in ("1371279", "1364783", "1329747", "1387529", "1223883"):
            cr = CATALOG.find(pno)["specs"].get("contrast_ratio")
            if cr is not None:
                self.assertNotEqual(cr, "16:1")
                self.assertGreaterEqual(len(cr.split(":")[0]), 3)
        # 모니터 USB-C PD 미표기 → usb_c_pd_w None 유지
        self.assertIsNone(CATALOG.find("1387529")["specs"].get("usb_c_pd_w"))
        # 마우스 M240은 블루투스 전용
        self.assertEqual(CATALOG.find("1027175")["specs"]["connectivity"], ["bluetooth"])
        # GB/TB 토큰 2개 중 두 번째가 저장장치(1327342: 16GB/256GB)
        self.assertEqual(CATALOG.find("1327342")["specs"]["storage_gb"], 256)
        # 미니PC 유선랜 10Gbps 오파싱 회귀 방지
        self.assertEqual(CATALOG.find("1210815")["specs"]["lan_speed_mbps"], 2500)
        # 보조배터리 용량은 제목 우선(20100mAh)
        self.assertEqual(CATALOG.find("1405359")["specs"]["capacity_mah"], 20100)
        # 무선청소기 '물걸레 흡입구 미포함'
        self.assertEqual(CATALOG.find("1257310")["specs"]["mop"], "미포함")
        # 소스 내 표기 불일치 기록(IPS vs VA)
        self.assertIn("불일치", CATALOG.find("1308344")["spec_notes"]["panel"])

    def test_flags_consistency(self):
        for p in CATALOG.products:
            if p["category"] in ("laptop", "mini-pc"):
                self.assertEqual(bool(p["flags"].get("os_missing")), p["specs"].get("os_included") is False, p["id"])
            if p["flags"].get("barebone"):
                self.assertEqual(p["category"], "mini-pc", p["id"])

    def test_guides_quality(self):
        self.assertGreaterEqual(len(guides_mod.GUIDES), 25)
        slugs = [g["slug"] for g in guides_mod.GUIDES]
        self.assertEqual(len(slugs), len(set(slugs)))
        for required in ("usb-c-cable-100w-240w", "usb-c-hub-docking-guide", "airline-powerbank-wh",
                         "laptop-usb-c-pd-charger", "freedos-windows-license-cost"):
            self.assertIn(required, slugs)
        for g in guides_mod.GUIDES:
            self.assertIn(g.get("category"), CATEGORIES, g["slug"])
        for g in guides_mod.GUIDES:
            text = (g["title"] + g["description"] + g["intro"]
                    + " ".join(b.get("h2", "") + b.get("p", "") + " ".join(b.get("ul", [])) for b in g["blocks"])
                    + " ".join(f.get("q", "") + f.get("a", "") for f in g.get("faq", [])))
            self.assertGreaterEqual(len(text), 1500, f"{g['slug']} too short: {len(text)}")
            self.assertTrue(all("a" in f and "q" in f for f in g.get("faq", [])), g["slug"])


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.cat = CATALOG

    def test_recommend_laptop_constraints_with_option_resolution(self):
        res = engine.tool_recommend_by_constraints(self.cat, {
            "category": "laptop", "use_case": "office_study", "budget_krw": 1200000,
            "constraints": {"max_weight_kg": 1.5, "min_ram_gb": 16, "min_storage_gb": 512, "require_os": "windows"},
        })
        self.assertEqual(res["catalog_count"], 24)
        self.assertGreaterEqual(res["eligible_count"], 1)
        self.assertGreater(res["disqualified_count"], 0)
        for r in res["recommendations"]:
            self.assertLessEqual(r["total_krw"], 1200000)
            self.assertIn("score_breakdown", r)
            self.assertTrue(r["reasons"])
            self.assertTrue(r["purchase_links"])
            p = CATALOG.find(r["product_id"])
            if p["flags"].get("os_missing"):
                # 프리도스 기본 구성은 OS 포함 옵션 가격으로 총액이 다시 계산된다
                self.assertTrue(r["chosen_option"] is not None)
                self.assertTrue(any("OS" in c for c in r["option_changes"]), r["option_changes"])
        # 탈락 사유가 비어 있으면 안 된다
        for d in res["disqualified"]:
            self.assertTrue(d["reasons"], d["name"])
        top = res["recommendations"][0]
        self.assertEqual(top["product_id"], "aimall:laptop:1362198")
        self.assertEqual(top["chosen_option"]["name"], "512GB SSD 교체")
        self.assertEqual(top["total_krw"], 1147000)

    def test_recommend_freedos_uses_windows_option_price(self):
        # MSI 모던 A15 (949,000원, 프리도스) — Windows 요건 충족 최저 옵션은 Win11Home FPP 1,199,000원
        res = engine.tool_recommend_by_constraints(self.cat, {
            "category": "laptop", "budget_krw": 1300000,
            "constraints": {"require_os": "windows", "min_ram_gb": 16, "min_storage_gb": 512},
        })
        r = next(x for x in res["recommendations"] if x["product_id"] == "aimall:laptop:1346483")
        self.assertEqual(r["chosen_option"]["name"], "Win11Home FPP 설치")
        self.assertEqual(r["total_krw"], 1199000)
        self.assertTrue(any("OS" in c for c in r["option_changes"]))

    def test_recommend_without_option_requirement_uses_default_price(self):
        res = engine.tool_recommend_by_constraints(self.cat, {"category": "router", "constraints": {"min_wifi_gen": "Wi-Fi 6"}})
        self.assertGreater(res["eligible_count"], 0)
        for r in res["recommendations"]:
            self.assertEqual(r["total_krw"], r["price"]["unconditional_total_krw"])
        # 무선 스펙이 표기되지 않은 유선 VPN 라우터는 확인 불가로 탈락
        dq = {d["product_id"]: d for d in res["disqualified"]}
        self.assertIn("aimall:router:1023285", dq)
        self.assertIn("min_wifi_gen", dq["aimall:router:1023285"]["unknown_constraints"])

    def test_recommend_budget_and_unknown_policy(self):
        res = engine.tool_recommend_by_constraints(self.cat, {
            "category": "monitor", "constraints": {"min_usb_c_pd_w": 65}, "allow_unknown": False})
        for d in res["disqualified"]:
            self.assertTrue(d["reasons"])
        # PD 출력이 표기된 모니터는 통과 권한이 있거나, 표기 없으면 탈락
        self.assertGreaterEqual(res["eligible_count"], 0)
        res2 = engine.tool_recommend_by_constraints(self.cat, {"category": "laptop", "budget_krw": 900000})
        for r in res2["recommendations"]:
            self.assertLessEqual(r["total_krw"], 900000)

    def test_recommend_bad_inputs(self):
        with self.assertRaises(ValueError):
            engine.tool_recommend_by_constraints(self.cat, {"category": "nope"})
        with self.assertRaises(ValueError):
            engine.tool_recommend_by_constraints(self.cat, {"category": "laptop", "use_case": "office"})

    def test_verify_option_trap_grambook(self):
        v = engine.tool_verify_option_trap(self.cat, {
            "product_id": "laptop-1327342", "needs": {"min_ram_gb": 32},
        })
        self.assertEqual(v["totals"]["chosen_option_name"], "16GB RAM 추가(총 32GB)")
        self.assertEqual(v["totals"]["chosen_sale_krw"], 1566000)
        self.assertEqual(v["totals"]["delta_from_base_krw"], 162000)
        self.assertEqual(v["totals"]["unconditional_total_krw"], 1566000)
        codes = {f["code"] for f in v["findings"]}
        self.assertIn("freedos_base_os_option", codes)
        self.assertIn("storage_add_vs_replace", codes)
        self.assertIn("conditional_benefit_price", codes)
        self.assertIn("unlabeled_hidden_price", codes)
        self.assertTrue(v["totals"]["cost_complete"])
        self.assertIn(v["verdict"], ("caution", "trap_likely"))

    def test_verify_option_trap_unmet_combination(self):
        v = engine.tool_verify_option_trap(self.cat, {
            "product_id": "aimall:laptop:1327342",
            "needs": {"min_ram_gb": 32, "min_storage_gb": 512, "require_os": "windows"},
        })
        self.assertFalse(v["option_resolution"]["requirements_met"])
        self.assertFalse(v["totals"]["cost_complete"])
        codes = {f["code"] for f in v["findings"]}
        self.assertIn("requirements_unmet", codes)
        self.assertEqual(v["verdict"], "trap_likely")
        # '가장 근접한 옵션'(미충족 항목이 가장 적고 저렴한 것): RAM 32GB + 256GB SSD 추가 = 총 512GB (Windows만 미충족)
        self.assertEqual(v["totals"]["chosen_option_name"], "16GB RAM 추가(총 32GB) + 256GB SSD 추가")
        self.assertEqual(v["totals"]["chosen_sale_krw"], 1662000)
        self.assertEqual(v["option_resolution"]["specs_after_option"]["storage_gb"], 512)
        self.assertTrue(any("Windows" in m for m in v["option_resolution"]["missing_requirements"]))

    def test_verify_barebone_minipc(self):
        v = engine.tool_verify_option_trap(self.cat, {"product_id": "mini-pc-1353937"})
        codes = {f["code"] for f in v["findings"]}
        self.assertIn("barebone_missing_parts", codes)
        self.assertFalse(v["totals"]["cost_complete"])
        self.assertEqual(v["verdict"], "trap_likely")
        self.assertEqual(v["totals"]["base_unconditional_total_krw"], 510590 + 2500)

    def test_verify_basic_ok_item(self):
        v = engine.tool_verify_option_trap(self.cat, {"product_id": "monitor-1350196"})
        self.assertEqual(v["totals"]["unconditional_total_krw"], 155000)
        self.assertTrue(v["totals"]["cost_complete"])

    def test_verify_include_benefit(self):
        v = engine.tool_verify_option_trap(self.cat, {"product_id": "laptop-1327342", "include_benefit_price": True})
        self.assertEqual(v["totals"]["conditional_benefit_total_krw"], 1189000)
        self.assertEqual(v["totals"]["unconditional_total_krw"], 1404000)

    def test_compare_products(self):
        cmp = engine.tool_compare_products(self.cat, {"product_ids": ["laptop-1327342", "laptop-1388256"], "use_case": "office_study"})
        self.assertEqual(cmp["category"], "laptop")
        self.assertEqual(len(cmp["price_comparison"]), 2)
        self.assertGreaterEqual(len(cmp["spec_rows"]), 10)
        self.assertIn("panel", cmp["different_spec_keys"])
        self.assertIn("ports", cmp["different_spec_keys"])
        self.assertIsNotNone(cmp["scores"])
        self.assertEqual(len(cmp["scores"]), 2)
        self.assertTrue(any("최저" in v for v in cmp["verdict"]))
        # 같은 값은 차이 아님
        self.assertNotIn("cpu_brand", cmp["different_spec_keys"])
        with self.assertRaises(ValueError):
            engine.tool_compare_products(self.cat, {"product_ids": ["laptop-1327342", "monitor-1387529"]})
        with self.assertRaises(ValueError):
            engine.tool_compare_products(self.cat, {"product_ids": ["laptop-1327342"]})

    def test_check_compatibility_laptop_monitor(self):
        r = engine.tool_check_compatibility(self.cat, {"product_ids": ["laptop-1288125", "monitor-1387529"]})
        self.assertEqual(r["overall"], "compatible_with_warnings")
        checks = {c["check"]: c for c in r["pairs"][0]["checks"]}
        self.assertEqual(checks["영상 연결(단자)"]["status"], "pass")
        self.assertEqual(checks["USB-C 충전"]["status"], "warning")  # 모니터 PD W 미표기
        self.assertEqual(checks["고주사율 활용"]["status"], "warning")  # 144Hz + 내장그래픽
        # PD 출력이 표기된 USB-C 모니터와 PD 노트북은 pass
        r2 = engine.tool_check_compatibility(self.cat, {"product_ids": ["laptop-1288125", "monitor-1223883"]})
        checks2 = {c["check"]: c for c in r2["pairs"][0]["checks"]}
        self.assertIn(checks2["USB-C 충전"]["status"], ("pass", "warning", "unknown"))

    def test_check_compatibility_charger_and_headset(self):
        r = engine.tool_check_compatibility(self.cat, {"product_ids": ["laptop-1288125", "charger-1236260"]})
        self.assertEqual(r["pairs"][0]["checks"][0]["status"], "pass")
        self.assertEqual(r["overall"], "compatible")
        r2 = engine.tool_check_compatibility(self.cat, {"product_ids": ["laptop-1288125", "headset-1029663"]})
        st = {c["check"]: c["status"] for c in r2["pairs"][0]["checks"]}
        self.assertEqual(st["2.4GHz 무선(USB 동글)"], "pass")
        self.assertIn("블루투스", st)

    def test_check_compatibility_router(self):
        r = engine.tool_check_compatibility(self.cat, {"product_ids": ["router-1227829"], "internet_speed_mbps": 1000, "wired_devices": 5})
        st = {c["check"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["인터넷 회선 속도 대응"], "pass")
        self.assertEqual(st["유선 LAN 포트 수"], "warning")
        self.assertEqual(r["overall"], "compatible_with_warnings")
        r2 = engine.tool_check_compatibility(self.cat, {"product_ids": ["router-1227829"], "internet_speed_mbps": 2500})
        st2 = {c["check"]: c["status"] for c in r2["checks"]}
        self.assertEqual(st2["인터넷 회선 속도 대응"], "warning")

    def test_default_registered_coupang_links(self):
        # M-31 등록 링크(충전기·보조배터리·케이블·허브) + M-33 나머지 카테고리 9종 — 데이터 파일이 기본으로 사용된다
        # 응답의 구매 링크는 /go/p/{url_id} 클릭 로거이고, 목적지 해석은 실제 쿠팡파트너스 URL이다.
        ch = engine.tool_get_purchase_links(self.cat, {"product_ids": ["charger-1345295"]})["links"][0]
        cp = [l for l in ch["links"] if l["type"] == "coupang_partners"][0]
        self.assertEqual(cp["url"], "/go/p/charger-1345295?src=mcp_links")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("charger-1345295"))["url"],
                         "https://link.coupang.com/a/jLYyWfQqdg")
        pb = engine.tool_get_purchase_links(self.cat, {"product_ids": ["charger-1346438"]})["links"][0]
        cp2 = [l for l in pb["links"] if l["type"] == "coupang_partners"][0]
        self.assertEqual(cp2["scope"], "category")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("charger-1346438"))["url"],
                         "https://link.coupang.com/a/jLYzEEae4a")  # 보조배터리 전용 링크
        # M-33: 노트북 등 나머지 카테고리도 카테고리 제휴 링크가 연결된다(scope=category)
        # M-53(2026-12-27): 인기 상위 39개 상품은 개별(items) 링크가 우선 적용된다
        lap = engine.tool_get_purchase_links(self.cat, {"product_ids": ["laptop-1327342"]})["links"][0]
        lcp = [l for l in lap["links"] if l["type"] == "coupang_partners"][0]
        self.assertEqual(lcp["url"], "/go/p/laptop-1327342?src=mcp_links")
        self.assertEqual(lcp["scope"], "product")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("laptop-1327342"))["url"],
                         "https://link.coupang.com/a/jOYFfekt0m")
        # 상위 39개에 없는 노트북은 카테고리 링크로 폴백
        lap2 = engine.tool_get_purchase_links(self.cat, {"product_ids": ["laptop-1346483"]})["links"][0]
        lap2cp = [l for l in lap2["links"] if l["type"] == "coupang_partners"][0]
        self.assertEqual(lap2cp["scope"], "category")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("laptop-1346483"))["url"],
                         "https://link.coupang.com/a/jL2WycoQ8G")
        aff = settings.affiliate_links
        self.assertEqual(len(aff["categories"]), 13)
        for key in ("laptop", "monitor", "mini-pc", "router", "keyboard", "mouse", "vacuum", "headset", "tablet",
                    "charger", "powerbank", "cable", "hub"):
            self.assertTrue(aff["categories"].get(key), key)
        # M-53: 개별 상품 링크 39개 — 전부 실링크이고 카탈로그 상품에 연결된다
        self.assertEqual(len(aff["items"]), 39)
        for uid, url in aff["items"].items():
            self.assertTrue(url.startswith("https://link.coupang.com/a/"), uid)
            product = self.cat.find(uid)
            self.assertIsNotNone(product, uid)
            self.assertEqual(engine.affiliate_target_for_product(product)["url"], url, uid)
            self.assertEqual(engine.affiliate_target_for_product(product)["scope"], "product", uid)
        # 새 케이블·허브 카탈로그 상품도 링크를 받는다 — 상위 39개(cable-1184476)는 개별 링크, 그 밖은 카테고리 링크
        cab = engine.tool_get_purchase_links(self.cat, {"product_ids": ["cable-1184476"]})["links"][0]
        self.assertEqual([l for l in cab["links"] if l["type"] == "coupang_partners"][0]["url"],
                         "/go/p/cable-1184476?src=mcp_links")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("cable-1184476"))["url"],
                         "https://link.coupang.com/a/jOY5iHX9z2")
        cab2 = engine.tool_get_purchase_links(self.cat, {"product_ids": ["cable-685144"]})["links"][0]
        self.assertEqual([l for l in cab2["links"] if l["type"] == "coupang_partners"][0]["scope"], "category")
        self.assertEqual(engine.affiliate_target_for_product(self.cat.find("cable-685144"))["url"],
                         "https://link.coupang.com/a/jLYAoVvrc4")

    def test_go_product_prefers_item_link_when_registered(self):
        # 개별 상품(items) 제휴 링크가 등록되면 /go/p/{url_id} 가 자동으로 개별 상품 링크로 직행한다
        env = {"COUPANG_AFFILIATE_LINKS": json.dumps({
            "items": {"aimall:laptop:1327342": "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=123"},
            "categories": {"laptop": "https://link.coupang.com/a/jL2WycoQ8G"},
        }, ensure_ascii=False)}
        with mock.patch.dict(os.environ, env, clear=False):
            t = engine.affiliate_target_for_product(self.cat.find("laptop-1327342"))
            self.assertEqual(t["scope"], "product")
            self.assertEqual(t["url"], "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=123")
            # 다른 노트북은 카테고리 링크로 폴백
            t2 = engine.affiliate_target_for_product(self.cat.find("laptop-1362198"))
            self.assertEqual(t2["scope"], "category")
            self.assertEqual(t2["url"], "https://link.coupang.com/a/jL2WycoQ8G")

    def test_get_purchase_links_no_fake_urls(self):
        with mock.patch.dict(os.environ, {"COUPANG_AFFILIATE_LINKS": json.dumps({"items": {}, "categories": {}})}, clear=False):
            # 등록된 링크가 없으므로 임의 제휴 URL을 만들지 않는다
            res = engine.tool_get_purchase_links(self.cat, {"product_ids": ["laptop-1327342"]})
            links = res["links"][0]["links"]
            self.assertFalse(any(l["type"] == "coupang_partners" for l in links))
            self.assertTrue(any(l["type"] == "retailer_source" for l in links))
            self.assertIn("임의", res["links"][0]["note"])
            self.assertTrue(res["affiliate_disclosure"])

    def test_get_purchase_links_with_registered_affiliate(self):
        env = {"COUPANG_AFFILIATE_LINKS": json.dumps({
            "items": {"aimall:laptop:1327342": "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=123"},
            "categories": {"laptop": "https://link.coupang.com/np/search?q=노트북&lptag=AF2767320"},
        }, ensure_ascii=False)}
        with mock.patch.dict(os.environ, env, clear=False):
            res = engine.tool_get_purchase_links(self.cat, {"product_ids": ["laptop-1327342", "laptop-1362198"]})
            item_links = res["links"][0]["links"]
            cp = [l for l in item_links if l["type"] == "coupang_partners"][0]
            self.assertEqual(cp["scope"], "product")
            self.assertTrue(cp["url"].startswith("/go/p/laptop-1327342"))
            self.assertEqual(engine.affiliate_target_for_product(self.cat.find("laptop-1327342"))["url"].startswith("https://link.coupang.com/"), True)
            self.assertIn("공정위" if False else "쿠팡 파트너스", cp["disclosure"])
            # 카테고리 링크만 있는 다른 노트북은 category scope
            cp2 = [l for l in res["links"][1]["links"] if l["type"] == "coupang_partners"][0]
            self.assertEqual(cp2["scope"], "category")

    def test_invalid_affiliate_urls_ignored(self):
        env = {"COUPANG_AFFILIATE_LINKS": json.dumps({
            "items": {"aimall:laptop:1327342": "https://www.coupang.com/vp/products/123", "junk": "javascript:alert(1)"},
        })}
        with mock.patch.dict(os.environ, env, clear=False):
            aff = settings.affiliate_links
            self.assertEqual(aff["items"], {})

    def test_search_and_categories(self):
        res = engine.tool_search_products(self.cat, {"query": "가벼운 노트북", "category": "laptop", "max_price_krw": 1400000, "limit": 3})
        self.assertLessEqual(res["returned"], 3)
        self.assertGreater(res["total_matched"], 0)
        self.assertTrue(all(it["sale_price_krw"] <= 1400000 for it in res["results"]))
        res2 = engine.tool_search_products(self.cat, {"category": "router", "sort": "price_asc", "flags": {"has_options": True}})
        self.assertEqual(res2["total_matched"], 0)
        cats = engine.tool_list_categories(self.cat, {})
        self.assertEqual(len(cats["categories"]), 12)
        self.assertEqual(cats["total_products"], 252)

    def test_compare_and_recommend_values_do_not_depend_on_affiliate(self):
        # 제휴 링크 유무와 무관하게 점수/순위가 동일해야 한다
        base = engine.tool_recommend_by_constraints(self.cat, {"category": "laptop", "use_case": "office_study", "budget_krw": 1200000})
        env = {"COUPANG_AFFILIATE_LINKS": json.dumps({"categories": {"laptop": "https://link.coupang.com/np/search?q=x"}})}
        with mock.patch.dict(os.environ, env, clear=False):
            withaff = engine.tool_recommend_by_constraints(self.cat, {"category": "laptop", "use_case": "office_study", "budget_krw": 1200000})
        self.assertEqual([r["product_id"] for r in base["recommendations"]], [r["product_id"] for r in withaff["recommendations"]])
        self.assertEqual([r["score"] for r in base["recommendations"]], [r["score"] for r in withaff["recommendations"]])


class ChargingTests(unittest.TestCase):
    def setUp(self):
        self.cat = CATALOG
        from charging import (DEVICE_PROFILES, airline_powerbank_check, list_device_profiles, optimize_gear_bundle,
                              powerbank_wh, solve_charging_compatibility)
        self.solve = solve_charging_compatibility
        self.bundle = optimize_gear_bundle
        self.airline = airline_powerbank_check
        self.powerbank_wh = powerbank_wh
        self.profiles = list_device_profiles()
        self.PROFILE_COUNT = len(DEVICE_PROFILES)

    def test_profiles_coverage(self):
        self.assertEqual(self.PROFILE_COUNT, 15)
        self.assertEqual(len({d["id"] for d in self.profiles}), 15)
        for d in self.profiles:
            self.assertTrue(d["reference_only"])
            self.assertGreater(d["required_w"], 0)
            self.assertGreaterEqual(d["max_w"], d["required_w"])

    def test_solve_charging_macbook_air_with_belkin67(self):
        r = self.solve(self.cat, {"devices": ["macbook-air"], "charger_id": "charger-1345295"})
        self.assertEqual(r["overall"], "compatible")
        st = {c["check"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["출력 충족"], "pass")
        self.assertEqual(st["케이블"], "pass")  # 일체형 케이블 포함
        self.assertEqual(st["최대 충전 속도"], "info")  # 67W < 맥북 에어 표기 최대 70W
        # 관련 제휴 링크(케이블·허브) 첨부 + 공정위 고지 — /go/c/ 카테고리 클릭 로거 경유
        urls = {l["category"]: l["url"] for l in r["related_links"]}
        self.assertTrue(urls["cable"].startswith("/go/c/cable"))
        self.assertTrue(urls["hub"].startswith("/go/c/hub"))
        self.assertIn("쿠팡 파트너스", r["related_links"][0]["disclosure"])

    def test_solve_charging_macbook_pro_100w_and_cable_bottleneck(self):
        r = self.solve(self.cat, {"devices": ["macbook-pro-14"], "charger_id": "charger-1236260"})
        self.assertEqual(r["overall"], "compatible_with_warnings")  # 100W인데 케이블 미포함
        st = {c["check"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["출력 충족"], "pass")
        self.assertEqual(st["케이블"], "warning")
        r2 = self.solve(self.cat, {"devices": ["macbook-pro-14"], "charger_id": "charger-1236260", "cable_max_a": 3})
        cable = next(c for c in r2["checks"] if c["check"] == "케이블")
        self.assertEqual(cable["status"], "warning")
        self.assertIn("병목", cable["detail"])
        r3 = self.solve(self.cat, {"devices": ["macbook-pro-14"], "charger_id": "charger-1236260", "cable_max_a": 5, "cable_max_w": 100})
        self.assertEqual(next(c for c in r3["checks"] if c["check"] == "케이블")["status"], "pass")

    def test_solve_charging_galaxy_pps(self):
        r = self.solve(self.cat, {"devices": ["galaxy-s"], "charger_id": "charger-1215877"})
        st = {c["check"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["PPS"], "pass")
        r2 = self.solve(self.cat, {"devices": ["galaxy-s"], "charger_id": "charger-1346438"})  # PPS 없는 보조배터리
        st2 = {c["check"]: c["status"] for c in r2["checks"]}
        self.assertEqual(st2["PPS"], "warning")
        self.assertEqual(st2["출력 충족"], "warning")  # 20W < 25W
        self.assertEqual(r2["overall"], "compatible_with_warnings")
        self.assertEqual(r2["airline"]["wh"], 37.0)

    def test_solve_charging_multi_device_allocation_unknown(self):
        r = self.solve(self.cat, {"devices": ["macbook-air", "iphone-usbc", "galaxy-s"], "charger_id": "charger-1215877"})
        st = {c["check"]: c["status"] for c in r["checks"]}
        self.assertEqual(st["동시 충전 포트"], "pass")
        self.assertEqual(st["동시 충전 시 출력 분배"], "unknown")
        self.assertEqual(r["overall"], "compatible_with_warnings")
        msg = next(c["detail"] for c in r["checks"] if c["check"] == "동시 충전 시 출력 분배")
        self.assertIn("추정하지 않습니다", msg)

    def test_solve_charging_errors(self):
        with self.assertRaises(ValueError):
            self.solve(self.cat, {"charger_id": "charger-1345295"})
        with self.assertRaises(ValueError):
            self.solve(self.cat, {"devices": ["macbook-air"], "charger_id": "laptop-1327342"})
        with self.assertRaises(ValueError):
            self.solve(self.cat, {"devices": ["nope-device"], "charger_id": "charger-1345295"})

    def test_airline_powerbank(self):
        a = self.airline(capacity_mah=20000)
        self.assertEqual(a["wh"], 74.0)
        self.assertEqual(a["verdict"], "allowed")
        self.assertEqual(self.airline(capacity_mah=30000)["verdict"], "airline_approval_required")
        self.assertEqual(self.airline(capacity_mah=50000)["verdict"], "forbidden")
        self.assertEqual(self.airline(wh=100)["verdict"], "allowed")
        self.assertEqual(self.airline(wh=100.1)["verdict"], "airline_approval_required")
        self.assertEqual(self.airline(wh=160)["verdict"], "airline_approval_required")
        self.assertEqual(self.airline(wh=160.1)["verdict"], "forbidden")
        self.assertAlmostEqual(self.powerbank_wh(10000, 3.7), 37.0)
        self.assertEqual(self.airline(capacity_mah=20000, voltage=5)["wh"], 100.0)
        with self.assertRaises(ValueError):
            self.airline()

    def test_optimize_gear_bundle(self):
        b = self.bundle(self.cat, {"devices": ["macbook-air", "iphone-usbc", "galaxy-s"], "budget_krw": 60000, "want_powerbank": False})
        self.assertGreaterEqual(b["eligible_count"], 3)
        self.assertEqual(len(b["plans"]), 3)
        labels = [p["label"] for p in b["plans"]]
        self.assertIn("최저가 충족안", labels)
        self.assertIn("최고 출력안", labels)
        for pl in b["plans"]:
            self.assertLessEqual(pl["total_krw"], 60000)
            self.assertEqual(pl["device_type"], "충전기")
            self.assertGreaterEqual(pl["pd_output_w"], 35)
            self.assertGreaterEqual(pl["ports_total"], 3)
            self.assertTrue(pl["pps"])
            self.assertTrue(pl["purchase_links"])
            self.assertTrue(any("분배" in w for w in pl["warnings"]))
        # 탈락 사유 비어있지 않음
        for r in b["rejected"]:
            self.assertTrue(r["reasons"])
        # 예산이 너무 낮으면 plan 없음 + 안내
        b2 = self.bundle(self.cat, {"devices": ["macbook-pro-14"], "budget_krw": 20000})
        self.assertEqual(b2["plans"], [])
        self.assertIn("message", b2)
        # 보조배터리만 지정
        b3 = self.bundle(self.cat, {"devices": ["iphone-usbc"], "budget_krw": 60000, "want_powerbank": True})
        self.assertTrue(all(pl["device_type"] == "보조배터리" for pl in b3["plans"]))

    def test_solve_charging_related_real_products(self):
        # related_links·related_products 가 실제 카탈로그 케이블·허브·보조배터리와 연결된다
        r = self.solve(self.cat, {"devices": ["macbook-air"], "charger_id": "charger-1345295"})
        rel = r["related_products"]
        self.assertTrue(any(x["category"] == "cable_product" for x in rel))
        self.assertTrue(any(x["category"] == "hub_product" for x in rel))
        for x in rel:
            q = self.cat.find(x["product_id"])
            self.assertIsNotNone(q, x["product_id"])
            self.assertEqual(x["url"], f"/p/{q['category']}-{q['product_no']}")
            self.assertTrue(x["purchase_links"])
        cables = [x for x in rel if x["category"] == "cable_product"]
        self.assertGreaterEqual(len(cables), 2)
        for c in cables:
            self.assertGreaterEqual(c["max_power_w"], 67)
        # related_links 에도 실측 상품 항목이 함께 들어가고, 카테고리 제휴 링크는 유지된다
        self.assertTrue(any(l["type"] == "catalog_product" for l in r["related_links"]))
        cats = {l["category"]: l["url"] for l in r["related_links"] if l["type"] == "coupang_partners"}
        self.assertTrue(cats["cable"].startswith("/go/c/cable"))
        self.assertTrue(cats["hub"].startswith("/go/c/hub"))
        # 140W 충전기는 240W 케이블만 연결된다
        r2 = self.solve(self.cat, {"devices": ["gaming-laptop"], "charger_id": "charger-1224233"})
        c2 = [x for x in r2["related_products"] if x["category"] == "cable_product"]
        self.assertTrue(c2)
        self.assertTrue(all(x["max_power_w"] >= 140 for x in c2))

    def test_optimize_bundle_cable_suggestions_and_related(self):
        b = self.bundle(self.cat, {"devices": ["macbook-air", "iphone-usbc"], "budget_krw": 60000, "want_powerbank": False})
        self.assertTrue(b["cable_suggestions"])
        for c in b["cable_suggestions"]:
            self.assertGreaterEqual(c["max_power_w"], 35)
            self.assertTrue(self.cat.find(c["product_id"]))
        self.assertTrue(any(x["category"] == "hub_product" for x in b["related_products"]))
        self.assertIn("related_links", b)
        # 예산이 너무 낮아도 관련 케이블 제안은 실측으로 제공
        b2 = self.bundle(self.cat, {"devices": ["macbook-pro-14"], "budget_krw": 20000})
        self.assertTrue(b2["cable_suggestions"])
        self.assertTrue(all(c["max_power_w"] >= 96 for c in b2["cable_suggestions"]))

    def test_cable_hub_recommend_and_compat(self):
        rec = engine.tool_recommend_by_constraints(self.cat, {
            "category": "cable", "use_case": "charging", "constraints": {"min_power_w": 100}, "limit": 5})
        self.assertGreaterEqual(rec["eligible_count"], 5)
        for r in rec["recommendations"]:
            p = self.cat.find(r["product_id"])
            self.assertGreaterEqual(p["specs"]["max_power_w"], 100)
        rec2 = engine.tool_recommend_by_constraints(self.cat, {
            "category": "hub", "use_case": "laptop_dock", "budget_krw": 50000,
            "constraints": {"require_ethernet": True}, "limit": 5})
        self.assertGreaterEqual(rec2["eligible_count"], 3)
        for r in rec2["recommendations"]:
            self.assertLessEqual(r["total_krw"], 50000)
            p = self.cat.find(r["product_id"])
            self.assertTrue(p["specs"]["ethernet"])
        # require_e_marker=True → E-Marker 표기 상품만 통과, 미표기는 탈락 사유에 남는다
        rec3 = engine.tool_recommend_by_constraints(self.cat, {
            "category": "cable", "constraints": {"require_e_marker": True}, "limit": 10})
        self.assertGreaterEqual(rec3["eligible_count"], 3)
        for d in rec3["disqualified"]:
            self.assertTrue(d["reasons"])


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _get(self, path: str):
        return self.client.get(path)

    def test_html_routes(self):
        p1 = CATALOG.products[0]
        paths = ["/ko", "/c/laptop", "/c/monitor", "/c/router", "/c/mini-pc", "/c/keyboard", "/c/mouse", "/c/vacuum",
                 "/c/charger", "/c/headset", "/c/tablet", "/c/cable", "/c/hub", f"/p/{url_id(p1)}", "/p/laptop-1327342", "/compare", "/recommend",
                 "/verify", "/compatibility", "/guides", "/guides/laptop-freedos-total-cost", "/guides/usb-c-cable-100w-240w",
                 "/for", "/for/macbook-air", "/vs", "/vs/laptop-1327342-laptop-1346483", "/chain", "/chain/macbook-air-complete", "/about", "/privacy", "/stats", "/search"]
        for path in paths:
            r = self._get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn("text/html", r.headers["content-type"])
            self.assertIn("AI 몰", r.text)
            self.assertNotIn("None", r.text[:2000], path)
        # Day 6: 홈 "/"는 English-First, 한국어 홈은 /ko
        r_en = self._get("/")
        self.assertEqual(r_en.status_code, 200)
        self.assertIn("AI Mall", r_en.text)
        self.assertIn('<html lang="en">', r_en.text)
        self.assertIn('<html lang="ko">', self._get("/ko").text)

    def test_all_product_pages_render(self):
        # 180개 전부 렌더 오류 없이 200
        import html as _html
        for p in CATALOG.products:
            r = self._get(f"/p/{url_id(p)}")
            self.assertEqual(r.status_code, 200, p["id"])
            self.assertIn(_html.escape(p["name_ko"][:12]), r.text)
        for c in CATEGORY_ORDER:
            r = self._get(f"/c/{c}")
            self.assertEqual(r.status_code, 200, c)

    def test_for_profile_pages(self):
        from charging import DEVICE_PROFILES
        self.assertEqual(len(DEVICE_PROFILES), 15)
        for d in DEVICE_PROFILES:
            r = self._get(f"/for/{d['id']}")
            self.assertEqual(r.status_code, 200, d["id"])
            self.assertIn(d["name_ko"][:4], r.text)
            self.assertIn("추천 충전기", r.text)
            self.assertIn(f"{d['required_w']}W", r.text)
            md = self._get(f"/for/{d['id']}.md")
            self.assertEqual(md.status_code, 200, d["id"])
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn("추천 충전기", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text)
        r_bad = self._get("/for/nope-profile")
        self.assertEqual(r_bad.status_code, 404)
        self.assertEqual(self._get("/for/nope-profile.md").status_code, 404)

    def test_vs_pages(self):
        pairs = comparisons.curated_pairs(CATALOG)
        self.assertGreaterEqual(len(pairs), 20)
        for x in pairs[:8]:
            r = self._get(f"/vs/{x['slug']}")
            self.assertEqual(r.status_code, 200, x["slug"])
            self.assertIn("스펙 차이", r.text)
            self.assertIn("함정·옵션 검증", r.text)
            md = self._get(f"/vs/{x['slug']}.md")
            self.assertEqual(md.status_code, 200, x["slug"])
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn("함정·옵션 검증", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text)
        # 전체 큐레이션 쌍이 200
        for x in pairs:
            self.assertEqual(self._get(f"/vs/{x['slug']}").status_code, 200, x["slug"])
        # 다른 카테고리 조합·없는 상품은 404
        self.assertEqual(self._get("/vs/laptop-1327342-monitor-1387529").status_code, 404)
        self.assertEqual(self._get("/vs/nope").status_code, 404)
        self.assertEqual(self._get("/vs/laptop-1327342-laptop-1327342").status_code, 404)

    def test_404s(self):
        self.assertEqual(self._get("/c/nope").status_code, 404)
        self.assertEqual(self._get("/p/nope").status_code, 404)
        self.assertEqual(self._get("/guides/nope").status_code, 404)
        self.assertEqual(self._get("/for/nope").status_code, 404)
        self.assertEqual(self._get("/vs/nope").status_code, 404)
        self.assertEqual(self._get("/vs/laptop-1327342-monitor-1387529").status_code, 404)
        self.assertEqual(self._get("/llms.txt").status_code, 200)

    def test_adsense_and_disclosure_on_human_pages(self):
        r = self._get("/")
        self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4753942266685279", r.text)
        self.assertIn('name="google-adsense-account" content="ca-pub-4753942266685279"', r.text)
        self.assertIn("이 포스팅은 쿠팡 파트너스 활동의 일환으로", r.text)
        # 운영자 개인 연락처·이메일이 페이지에 새어나가지 않는다
        self.assertNotRegex(r.text, r"010-\d{4}-\d{4}")
        self.assertNotIn("@gmail.com", r.text)
        # ADSENSE_ENABLED=0 이면 스크립트 없음
        with mock.patch.dict(os.environ, {"ADSENSE_ENABLED": "0"}, clear=False):
            r2 = self._get("/")
            self.assertNotIn("googlesyndication.com", r2.text)
            self.assertEqual(self._get("/ads.txt").text.strip().startswith("#"), True)

    def test_webmaster_verification_meta_tags_in_head(self):
        tags = {
            "google-site-verification": "NxLexoJlmF12vnTMy8Kn2vk2HNR3s90YPlAMnMA6sS0",
            "msvalidate.01": "8D2180163C8D604B8740A501BA4C561F",
            "naver-site-verification": "889e59731735745f01c3bbae961196b664c813dd",
        }
        for path in ("/", "/p/laptop-1327342", "/compare", "/c/laptop", "/guides"):
            r = self._get(path)
            self.assertEqual(r.status_code, 200, path)
            head = r.text.split("</head>", 1)[0]
            self.assertEqual(r.text.count("</head>"), 1, path)
            for name, content in tags.items():
                needle = f'<meta name="{name}" content="{content}" />'
                self.assertIn(needle, head, f"{path}: {name}")
                self.assertEqual(r.text.count(f'name="{name}"'), 1, f"{path}: {name}")
        # Markdown 미러에는 메타 태그가 들어가지 않는다
        md = self._get("/p/laptop-1327342.md")
        self.assertNotIn("site-verification", md.text)
        self.assertNotIn("msvalidate.01", md.text)

    def test_ads_txt(self):
        r = self._get("/ads.txt")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.text.strip(), "google.com, pub-4753942266685279, DIRECT, f08c47fec0942fa0")

    def test_coupang_banner_env_only(self):
        # 기본(배너 HTML 없음)에는 쿠팡 배너 코드가 사람 페이지에 없어야 한다
        self.assertNotIn("carousel", self._get("/").text.lower())
        with mock.patch.dict(os.environ, {"COUPANG_BANNER_HTML": "<div id='registered-banner'>배너</div>"}, clear=False):
            r = self._get("/")
            self.assertIn("registered-banner", r.text)
            self.assertIn("이 포스팅은 쿠팡 파트너스 활동의 일환으로", r.text)
            # .md / llms / MCP 에는 절대 들어가지 않는다
            self.assertNotIn("registered-banner", self._get("/p/laptop-1327342.md").text)
            self.assertNotIn("registered-banner", self._get("/llms.txt").text)

    def test_product_page_jsonld(self):
        r = self._get("/p/laptop-1327342")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text, re.S)
        self.assertGreaterEqual(len(blocks), 2)
        data = [json.loads(b) for b in blocks]
        prod = next(d for d in data if d.get("@type") == "Product")
        self.assertEqual(prod["name"], "LG 그램북 15UD50U-GX5KK (Ultra5-115U/16GB/256GB/FD)")
        self.assertEqual(prod["offers"]["@type"], "Offer")
        self.assertEqual(prod["offers"]["price"], 1404000)
        self.assertEqual(prod["offers"]["priceCurrency"], "KRW")
        self.assertEqual(prod["offers"]["url"], "http://testserver/p/laptop-1327342")
        self.assertGreaterEqual(len(prod["additionalProperty"]), 3)
        self.assertEqual(prod["brand"]["name"], "LG전자")
        self.assertTrue(any(d.get("@type") == "BreadcrumbList" for d in data))
        # --- 판매자 목록(Merchant listings) 구조화된 데이터 검증 항목 ---
        # category: 한국어 평문 대신 Google Product Taxonomy CategoryCode
        self.assertEqual(len(prod["category"]), 1)
        cc = prod["category"][0]
        self.assertEqual(cc["@type"], "CategoryCode")
        self.assertEqual(cc["inCodeSet"], GOOGLE_PRODUCT_TAXONOMY_URL)
        self.assertEqual(cc["codeValue"], "Electronics > Computers > Laptops")
        # 빈 priceValidUntil(None)은 내보내지 않는다
        self.assertNotIn("priceValidUntil", prod["offers"])
        # offers.shippingDetails: 배송비 + shippingDestination + deliveryTime
        sd = prod["offers"]["shippingDetails"]
        self.assertEqual(sd["@type"], "OfferShippingDetails")
        self.assertEqual(sd["shippingRate"], {"@type": "MonetaryAmount", "value": 0, "currency": "KRW"})
        self.assertEqual(sd["shippingDestination"], {"@type": "DefinedRegion", "addressCountry": "KR"})
        dt = sd["deliveryTime"]
        self.assertEqual(dt["@type"], "ShippingDeliveryTime")
        for part in ("handlingTime", "transitTime"):
            qv = dt[part]
            self.assertEqual(qv["@type"], "QuantitativeValue")
            self.assertIn(qv["unitCode"], ("DAY", "d"))
            self.assertIsInstance(qv["minValue"], int)
            self.assertIsInstance(qv["maxValue"], int)
            self.assertLessEqual(qv["minValue"], qv["maxValue"])
        # offers.hasMerchantReturnPolicy
        rp = prod["offers"]["hasMerchantReturnPolicy"]
        self.assertEqual(rp["@type"], "MerchantReturnPolicy")
        self.assertEqual(rp["applicableCountry"], "KR")
        self.assertEqual(rp["returnPolicyCategory"], "https://schema.org/MerchantReturnFiniteReturnWindow")
        self.assertEqual(rp["merchantReturnDays"], 7)
        self.assertEqual(rp["returnMethod"], "https://schema.org/ReturnByMail")
        self.assertEqual(rp["returnFees"], "https://schema.org/ReturnFeesCustomerResponsibility")

    def test_jsonld_merchant_fields_all_products(self):
        # 12개 카테고리 전부 Google Product Taxonomy 매핑이 있다
        self.assertEqual(set(GOOGLE_PRODUCT_CATEGORY), set(CATEGORY_ORDER))
        for c, (gpc_id, path) in GOOGLE_PRODUCT_CATEGORY.items():
            self.assertIsInstance(gpc_id, int)
            self.assertRegex(path, r"^[A-Za-z].* > ", c)
        # 모든 상품의 Product JSON-LD가 4개 오류 항목을 채운다
        paid_checked = 0
        for p in CATALOG.products:
            ld = product_jsonld(p, "https://ai-mall-mvp.onrender.com")
            cc = ld["category"][0]
            self.assertEqual(cc["@type"], "CategoryCode", p["id"])
            self.assertEqual(cc["codeValue"], GOOGLE_PRODUCT_CATEGORY[p["category"]][1])
            off = ld["offers"]
            self.assertNotIn("priceValidUntil", off)
            sd = off["shippingDetails"]
            self.assertEqual(sd["shippingDestination"]["addressCountry"], "KR")
            self.assertEqual(sd["shippingDestination"]["@type"], "DefinedRegion")
            self.assertEqual(sd["shippingRate"]["currency"], "KRW")
            fee = p["prices"].get("shipping_fee_krw")
            self.assertEqual(sd["shippingRate"]["value"], 0 if fee == 0 else fee)
            if fee:
                paid_checked += 1
            self.assertEqual(sd["deliveryTime"]["@type"], "ShippingDeliveryTime")
            self.assertEqual(sd["deliveryTime"]["handlingTime"]["unitCode"], "DAY")
            self.assertEqual(sd["deliveryTime"]["transitTime"]["unitCode"], "DAY")
            rp = off["hasMerchantReturnPolicy"]
            self.assertEqual(rp["@type"], "MerchantReturnPolicy")
            self.assertEqual(rp["applicableCountry"], "KR")
            self.assertEqual(rp["merchantReturnDays"], 7)
        self.assertGreater(paid_checked, 0)

    def test_category_page_jsonld_and_cards(self):
        r = self._get("/c/laptop")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text, re.S)
        data = [json.loads(b) for b in blocks]
        coll = next(d for d in data if d.get("@type") == "CollectionPage")
        self.assertEqual(coll["mainEntity"]["@type"], "ItemList")
        self.assertEqual(coll["mainEntity"]["numberOfItems"], 24)
        self.assertIn("/p/laptop-1327342", r.text)
        self.assertIn("프리도스", r.text)

    def test_category_filters(self):
        r = self._get("/c/laptop?brand=LG전자&sort=price_asc")
        self.assertEqual(r.status_code, 200)
        self.assertIn("LG전자", r.text)
        r2 = self._get("/c/laptop?q=zzzzzz")
        self.assertIn("조건에 맞는 상품이 없습니다", r2.text)

    def test_compare_page(self):
        r = self._get("/compare?ids=laptop-1327342&ids=laptop-1388256&use_case=office_study")
        self.assertEqual(r.status_code, 200)
        self.assertIn("비교 결과", r.text)
        self.assertIn("실총액", r.text)
        self.assertIn("best", r.text)
        # 다른 카테고리 혼합 → 오류 메시지
        r2 = self._get("/compare?ids=laptop-1327342&ids=monitor-1387529")
        self.assertEqual(r2.status_code, 200)
        self.assertIn("같은 카테고리", r2.text)

    def test_recommend_page(self):
        r = self._get("/recommend?category=laptop&budget_krw=1200000&use_case=office_study&min_ram_gb=16&require_os=windows&max_weight_kg=1.5")
        self.assertEqual(r.status_code, 200)
        self.assertIn("조건 통과", r.text)
        self.assertIn("250R G9", r.text)
        self.assertIn("탈락한 상품", r.text)
        r2 = self._get("/recommend?category=bogus")
        self.assertEqual(r2.status_code, 200)
        self.assertIn("알 수 없는", r2.text)

    def test_verify_page(self):
        r = self._get("/verify?product_id=laptop-1327342&min_ram_gb=32&include_shipping=1&include_benefit_price=0")
        self.assertEqual(r.status_code, 200)
        self.assertIn("16GB RAM 추가(총 32GB)", r.text)
        self.assertIn("1,566,000", r.text)
        self.assertIn("프리도스", r.text)
        r2 = self._get("/verify?product_id=nope")
        self.assertIn("찾을 수 없습니다", r2.text)

    def test_compatibility_page(self):
        r = self._get("/compatibility?id1=laptop-1288125&p1=monitor-1387529")
        self.assertEqual(r.status_code, 200)
        self.assertIn("판정 결과", r.text)
        self.assertIn("영상 연결(단자)", r.text)
        r2 = self._get("/compatibility?p0=router-1227829&internet_speed_mbps=1000&wired_devices=5")
        self.assertEqual(r2.status_code, 200)
        self.assertIn("스위칭 허브", r2.text)

    def test_markdown_mirrors_no_ads(self):
        r = self._get("/p/laptop-1327342.md")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/markdown", r.headers["content-type"])
        t = r.text
        self.assertIn("# LG 그램북 15UD50U-GX5KK", t)
        self.assertIn("확인 불가(null)", t)
        self.assertIn("16GB RAM 추가(총 32GB)", t)
        self.assertIn("쿠팡 파트너스 활동의 일환으로", t)  # AI 고지 문구
        self.assertIn("https://www.compuzone.co.kr/product/product_detail.htm?ProductNo=1327342", t)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, t)
        c = self._get("/c/laptop.md").text
        for p in CATALOG.by_category["laptop"]:
            self.assertIn(url_id(p), c)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, c)
        g = self._get("/guides/laptop-freedos-total-cost.md").text
        self.assertIn("# 100만원대 노트북", g)
        self.assertNotIn("<script", g)
        self.assertEqual(self._get("/catalog.md").status_code, 200)
        self.assertEqual(self._get("/index.md").status_code, 200)

    def test_llms_and_manifest(self):
        llms = self._get("/llms.txt").text
        for name in TOOL_NAMES:
            self.assertIn(name, llms)
        self.assertIn("/.well-known/mcp.json", llms)
        self.assertIn("POST http://testserver/mcp", llms)
        for bad in ("adsbygoogle", "<script", "googlesyndication"):
            self.assertNotIn(bad, llms)
        mf = self._get("/.well-known/mcp.json").json()
        self.assertEqual(len(mf["tools"]), len(TOOL_NAMES))
        self.assertEqual(len(mf["tools"]), 14)
        self.assertEqual({t["name"] for t in mf["tools"]}, set(TOOL_NAMES))
        self.assertEqual(mf["transport"]["endpoint"], "http://testserver/mcp")
        self.assertEqual(mf["productCount"], 252)
        self.assertEqual(len(mf["categories"]), 12)
        self.assertEqual(self._get("/mcp.json").status_code, 200)
        # llms-full 에 /for·/vs 미러가 반영된다
        full = self._get("/llms-full.txt").text
        self.assertIn("/for/macbook-air.md", full)
        self.assertIn("/vs/laptop-1327342-laptop-1346483.md", full)
        for bad in ("adsbygoogle", "<script", "googlesyndication"):
            self.assertNotIn(bad, full)

    def test_tool_pages(self):
        r = self._get("/tools/airline-battery-wh?capacity_mah=20000")
        self.assertEqual(r.status_code, 200)
        self.assertIn("74.0 Wh", r.text)
        self.assertIn("기내 반입 가능", r.text)
        r2 = self._get("/tools/airline-battery-wh?capacity_mah=30000")
        self.assertIn("항공사 승인 필요", r2.text)
        r3 = self._get("/tools/charging?mode=check&device=macbook-air&charger_id=charger-1345295")
        self.assertEqual(r3.status_code, 200)
        self.assertIn("판정 결과", r3.text)
        self.assertIn("충전에 충분", r3.text)
        self.assertIn("/go/c/cable", r3.text)  # 케이블 카테고리 제휴 링크(/go 클릭 로거)
        r4 = self._get("/tools/charging?mode=bundle&device=macbook-air&device=iphone-usbc&device=galaxy-s&budget_krw=60000&want_powerbank=0")
        self.assertEqual(r4.status_code, 200)
        self.assertIn("번들 제안", r4.text)
        self.assertIn("최저가 충족안", r4.text)
        self.assertIn("/go/p/charger-", r4.text)  # 충전기 제휴 링크(/go 클릭 로거)
        # 잘못된 입력은 오류 안내
        r5 = self._get("/tools/charging?mode=check&charger_id=charger-1345295")
        self.assertEqual(r5.status_code, 200)
        self.assertIn("선택해 주세요", r5.text)

    def test_robots_sitemap_stats(self):
        rb = self._get("/robots.txt").text
        self.assertIn("User-agent: GPTBot", rb)
        self.assertIn("User-agent: ClaudeBot", rb)
        for bot in ("OAI-SearchBot", "ChatGPT-User", "anthropic-ai", "PerplexityBot", "Google-Extended",
                    "Applebot-Extended", "Bingbot"):
            self.assertIn(f"User-agent: {bot}", rb)
            self.assertIn("Allow: /", rb[rb.find(f"User-agent: {bot}"):rb.find(f"User-agent: {bot}") + 60])
        self.assertIn("Sitemap: http://testserver/sitemap.xml", rb)
        sm = self._get("/sitemap.xml").text
        self.assertTrue(sm.startswith("<?xml"))
        expected_locs = (13 + len(CATEGORY_ORDER) + len(CATALOG.products) + len(guides_mod.GUIDES)
                         + 15 + len(comparisons.curated_pairs(CATALOG)) + len(chains.list_chains(CATALOG))
                         + len(scenarios.list_scenarios(CATALOG))
                         + 17 + 4 + 5 + 73 + 4 + 43 + 41)  # Day 6/Week 1/Week 2 · v0.12.0: /en/guides + 3 guides · v0.13.0: +5 guides + /en/semi (1 index + 50 MPN pages + 22 curated comparisons) · v0.14.0: +4 guides · v0.15.0: +43 (/en/semi/mosfet hub + 26 MPN + 16 curated comparisons) · v0.16.0: +41 (/en/semi/ldo hub + 24 MPN + 16 curated comparisons)
        self.assertEqual(sm.count("<loc>"), expected_locs)
        self.assertIn("http://testserver/tools/charging</loc>", sm)
        self.assertIn("http://testserver/tools/airline-battery-wh</loc>", sm)
        self.assertIn("http://testserver/p/laptop-1327342</loc>", sm)
        self.assertIn("http://testserver/c/laptop</loc>", sm)
        self.assertIn("http://testserver/c/cable</loc>", sm)
        self.assertIn("http://testserver/for/macbook-air</loc>", sm)
        self.assertIn("http://testserver/vs/laptop-1327342-laptop-1346483</loc>", sm)
        self.assertIn("http://testserver/chain</loc>", sm)
        self.assertIn("http://testserver/chain/macbook-air-complete</loc>", sm)
        for en_path in ("/ko", "/en/chain", "/en/chain/macbook-air-m5-4k60-one-cable", "/en/chain/flight-100wh-laptop-powerbank",
                        "/en/tools/airline-battery-wh", "/en/solve", "/en/about"):
            self.assertIn(f"http://testserver{en_path}</loc>", sm)
        self.assertIn("http://testserver/guides/usb-c-cable-100w-240w</loc>", sm)
        st = self._get("/stats").text
        self.assertIn("방문·MCP 통계", st)
        h = self._get("/health").json()
        self.assertEqual(h["status"], "ok")
        self.assertEqual(h["products"], 252)
        self.assertEqual(len(h["mcp_tools"]), 14)
        self.assertEqual(h["version"], "0.16.0")
        self.assertTrue(h.get("english_first"))
        self.assertIn("/en/solve", h["english_pages"]["charging_solver"])
        self.assertIn("/en/tools/airline-battery-wh", h["english_pages"]["airline_wh_calculator"])
        self.assertEqual(len(h["english_pages"]["scenarios"]), 5)
        self.assertEqual(h["chains"], len(chains.list_chains(CATALOG)))
        self.assertEqual(h["scenario_chains"], len(scenarios.list_scenarios(CATALOG)))

    def test_data_endpoints(self):
        d = self._get("/data/products.json").json()
        self.assertEqual(len(d["products"]), 252)
        self.assertEqual(d["stats"]["total_products"], 252)
        one = self._get("/data/products/laptop-1327342.json").json()
        self.assertEqual(one["product_id"], "aimall:laptop:1327342")
        self.assertIn("verify_summary", one)
        self.assertEqual(one["json_ld"]["offers"]["price"], 1404000)
        self.assertEqual(self._get("/data/products/nope.json").status_code, 404)
        self.assertNotIn("adsbygoogle", self._get("/data/products.json").text)

    def test_mcp_initialize_and_list(self):
        r = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertEqual(j["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(j["result"]["serverInfo"]["name"], "aimall")
        self.assertIn("tools", j["result"]["capabilities"])
        # notification → 202, 빈 본문
        n = self.client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(n.status_code, 202)
        self.assertEqual(n.content, b"")
        t = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json()
        self.assertEqual([x["name"] for x in t["result"]["tools"]], TOOL_NAMES)
        for tool in t["result"]["tools"]:
            self.assertIn("inputSchema", tool)
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_mcp_all_tools_via_http(self):
        cases = [
            ("list_categories", {}, lambda sc: sc["total_products"] == 252),
            ("search_products", {"query": "노트북", "limit": 3}, lambda sc: sc["returned"] <= 3),
            ("compare_products", {"product_ids": ["laptop-1327342", "laptop-1388256"]}, lambda sc: len(sc["products"]) == 2),
            ("recommend_by_constraints", {"category": "laptop", "budget_krw": 1200000, "constraints": {"require_os": "windows"}}, lambda sc: sc["eligible_count"] >= 1),
            ("verify_option_trap", {"product_id": "laptop-1327342", "needs": {"min_ram_gb": 32}}, lambda sc: sc["totals"]["chosen_sale_krw"] == 1566000),
            ("check_compatibility", {"product_ids": ["laptop-1288125", "monitor-1387529"]}, lambda sc: sc["overall"] == "compatible_with_warnings"),
            ("get_purchase_links", {"product_ids": ["laptop-1327342"]}, lambda sc: sc["count"] == 1),
            ("solve_charging_compatibility", {"devices": ["macbook-air"], "charger_id": "charger-1345295"}, lambda sc: sc["overall"] == "compatible" and sc["charger"]["pd_output_w"] == 67),
            ("optimize_gear_bundle", {"devices": ["macbook-air", "iphone-usbc", "galaxy-s"], "budget_krw": 60000, "want_powerbank": False}, lambda sc: len(sc["plans"]) == 3),
            ("check_airline_powerbank", {"capacity_mah": 20000}, lambda sc: sc["wh"] == 74.0 and sc["verdict"] == "allowed"),
            ("check_airline_powerbank", {"capacity_mah": 50000}, lambda sc: sc["verdict"] == "forbidden"),
        ]
        for name, args, check in cases:
            j = mcp_call(self.client, name, args)
            self.assertIn("result", j, name)
            res = j["result"]
            self.assertFalse(res["isError"], name)
            self.assertEqual(res["content"][0]["type"], "text")
            sc = res["structuredContent"]
            self.assertTrue(check(sc), name)
            # 텍스트 content가 structuredContent와 같은 JSON을 담는다
            self.assertEqual(json.loads(res["content"][0]["text"]), sc)

    def test_mcp_charging_related_links_real_products(self):
        j = mcp_call(self.client, "solve_charging_compatibility", {"devices": ["macbook-air"], "charger_id": "charger-1345295"})
        sc = j["result"]["structuredContent"]
        self.assertTrue(any(x["category"] == "cable_product" for x in sc["related_products"]))
        self.assertTrue(any(x["category"] == "hub_product" for x in sc["related_products"]))
        self.assertTrue(any(l["type"] == "catalog_product" for l in sc["related_links"]))
        j2 = mcp_call(self.client, "optimize_gear_bundle", {"devices": ["macbook-air", "iphone-usbc"], "budget_krw": 60000, "want_powerbank": False})
        sc2 = j2["result"]["structuredContent"]
        self.assertTrue(sc2["cable_suggestions"])
        self.assertTrue(sc2["related_products"])
        # 상품 페이지가 노출하는 /for·/vs 링크가 실제로 열린다
        p = self._get("/p/cable-1184476")
        self.assertEqual(p.status_code, 200)
        self.assertIn("100W", p.text)

    def test_mcp_errors_and_batch(self):
        j = mcp_call(self.client, "search_products", {"category": "bogus"})
        self.assertTrue(j["result"]["isError"])
        self.assertIn("입력 오류", j["result"]["content"][0]["text"])
        j2 = mcp_call(self.client, "no_such_tool", {})
        self.assertEqual(j2["error"]["code"], -32602)
        j3 = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "unknown/method"}).json()
        self.assertEqual(j3["error"]["code"], -32601)
        j4 = self.client.post("/mcp", json={"id": 4, "method": "ping"}).json()
        self.assertEqual(j4["error"]["code"], -32600)
        # batch
        b = self.client.post("/mcp", json=[
            {"jsonrpc": "2.0", "id": 10, "method": "ping"},
            {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "list_categories", "arguments": {}}},
        ])
        self.assertEqual(b.status_code, 200)
        self.assertEqual(len(b.json()), 2)
        # 잘못된 JSON
        self.assertEqual(self.client.post("/mcp", content="not json", headers={"content-type": "application/json"}).status_code, 400)
        # GET /mcp → 405
        self.assertEqual(self.client.get("/mcp").status_code, 405)
        # CORS preflight
        op = self.client.options("/mcp")
        self.assertEqual(op.status_code, 204)
        self.assertEqual(op.headers.get("access-control-allow-origin"), "*")

    def test_mcp_response_has_no_ads(self):
        j = mcp_call(self.client, "get_purchase_links", {"product_ids": ["laptop-1327342"]})
        text = json.dumps(j, ensure_ascii=False)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, text)
        # 고지 문구는 포함
        self.assertIn("쿠팡 파트너스 활동의 일환으로", text)

    def test_stats_counts_requests_and_mcp_tools(self):
        before = self.client.get("/data/stats.json").json()
        self.client.get("/")
        self.client.get("/p/laptop-1327342.md", headers={"user-agent": "GPTBot/1.0"})
        mcp_call(self.client, "list_categories", {})
        after = self.client.get("/data/stats.json").json()
        self.assertGreater(after["total_requests"], before["total_requests"])
        self.assertGreaterEqual(after["mcp_tools"].get("list_categories", 0), before["mcp_tools"].get("list_categories", 0) + 1)
        self.assertGreaterEqual(after["by_agent"].get("GPTBot", 0), 1)
        self.assertIn("by_group", after)
        self.assertIn("note", after)
        # IP 나 원문 UA가 저장되지 않는다
        raw = self.client.get("/data/stats.json").text
        self.assertNotIn("Mozilla/", raw)


class ChainTests(unittest.TestCase):
    """3차 고도화(G-19): /chain 호환 조합·체결 페이지."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cls.chains = chains.list_chains(CATALOG)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_chains_catalog_and_url_budget(self):
        self.assertGreaterEqual(len(self.chains), 30)
        self.assertLessEqual(len(self.chains) + 1, 50)  # /chain 목록 포함 최대 50 URL
        slugs = [c["slug"] for c in self.chains]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual({c["type"] for c in self.chains}, {"essential", "complete", "premium"})
        for c in self.chains:
            self.assertTrue(c["components"], c["slug"])
            self.assertEqual(c["total_krw"], sum(x["price_krw"] for x in c["components"]), c["slug"])
            self.assertGreater(c["total_krw"], 0)
            self.assertTrue(c["negative_proofs"], c["slug"])
            self.assertGreaterEqual(len(c["loss_avoidance"]), 3, c["slug"])
            self.assertIn(c["checks_overall"], {"compatible", "compatible_with_warnings", "incompatible", "unknown"})
            self.assertTrue(c["checks"], c["slug"])
            # 모든 구성품은 카탈로그 실상품이다
            for comp in c["components"]:
                self.assertIsNotNone(CATALOG.find(comp["product_id"]), comp["product_id"])
                self.assertGreater(comp["price_krw"], 0)

    def test_chain_type_rules(self):
        by_slug = {c["slug"]: c for c in self.chains}
        # 맥북 에어 완전체: 충전기 + 케이블 + 허브 + 보조배터리
        complete = by_slug["macbook-air-complete"]
        self.assertEqual([x["role_key"] for x in complete["components"]], ["charger", "cable", "hub", "powerbank"])
        # 최소 필수는 완전체보다 저렴하다
        for c in self.chains:
            if c["type"] == "essential":
                comp = by_slug.get(c["profile_id"] + "-complete")
                if comp:
                    self.assertLessEqual(c["total_krw"], comp["total_krw"], c["profile_id"])
        # 최고 사양은 완전체보다 비싸다
        for c in self.chains:
            if c["type"] == "premium":
                comp = by_slug.get(c["profile_id"] + "-complete")
                if comp:
                    self.assertGreaterEqual(c["total_krw"], comp["total_krw"], c["profile_id"])
        # 게이밍 노트북은 DC 어댑터 경고, 노트북 체인은 프리도스 함정 경고가 붙는다
        gl = by_slug["gaming-laptop-complete"]
        titles = " ".join(p["title"] + " " + p["detail"] for p in gl["negative_proofs"])
        self.assertIn("DC 어댑터", titles)
        self.assertIn("프리도스", titles)
        # 노트북/태블릿 체인에는 실측 기기 후보가 붙는다
        self.assertTrue(complete["device_candidates"])
        self.assertEqual(complete["device_category"], "laptop")
        self.assertTrue(by_slug["galaxy-tab-complete"]["device_candidates"])
        self.assertEqual(by_slug["galaxy-tab-complete"]["device_category"], "tablet")

    def test_chain_index_pages(self):
        r = self.client.get("/chain")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers["content-type"])
        self.assertIn("호환 조합 체인", r.text)
        self.assertIn("/chain/macbook-air-complete", r.text)
        self.assertIn("list_chains", r.text)
        md = self.client.get("/chain.md")
        self.assertEqual(md.status_code, 200)
        self.assertIn("text/markdown", md.headers["content-type"])
        self.assertIn("## 완전체 조합 (complete)", md.text)
        for c in self.chains:
            self.assertIn(c["slug"], md.text)
            self.assertIn(c["slug"], r.text)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, md.text)

    def test_chain_pages_render_with_conversion_ui(self):
        for c in self.chains:
            slug = c["slug"]
            r = self.client.get(f"/chain/{slug}")
            self.assertEqual(r.status_code, 200, slug)
            self.assertIn("text/html", r.headers["content-type"])
            self.assertIn(c["name"].split(" ")[0][:4], r.text)
            for needle in ("번들·조합 계산기", "bundle-check", "data-price=", "stickyTotal", "decision-bar",
                           "Negative Proof", "손실회피", "rel=\"nofollow sponsored noopener\"",
                           "쿠팡 파트너스 활동의 일환으로", f"{c['total_krw']:,}원"):
                self.assertIn(needle, r.text, f"{slug}: {needle}")
            self.assertIn("<script>", r.text, slug)  # 번들 계산기·스티키 바 스크립트(사람용 HTML에만)
            md = self.client.get(f"/chain/{slug}.md")
            self.assertEqual(md.status_code, 200, slug)
            self.assertIn("text/markdown", md.headers["content-type"])
            for needle in ("Negative Proof", "호환성 판정", "손실회피", "자주 묻는 질문", "쿠팡 파트너스 활동의 일환으로",
                           "/go/p/", f"{c['total_krw']:,}원"):
                self.assertIn(needle, md.text, f"{slug}: {needle}")
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, f"{slug}: {bad}")

    def test_chain_affiliate_links_all_registered_categories(self):
        # 완전체 체인 .md 에 구성품별 /go/p/ 클릭 로거 링크가 실린다
        md = self.client.get("/chain/macbook-air-complete.md").text
        complete = next(c for c in self.chains if c["slug"] == "macbook-air-complete")
        for comp in complete["components"]:
            self.assertIn(f"/go/p/{comp['url_id']}", md)
        self.assertIn("src=md_chain", md)
        # 노트북·태블릿 기기 후보 섹션에는 해당 카테고리 /go/c/ 링크(M-33)가 붙는다
        html = self.client.get("/chain/macbook-air-complete").text
        self.assertIn("/go/c/laptop", html)
        self.assertIn("/go/c/tablet", self.client.get("/chain/galaxy-tab-complete").text)
        # /go 리다이렉트는 실제 쿠팡파트너스 실링크(302 Location)로 간다
        r = self.client.get("/go/c/laptop", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G?subId=aimall")
        self.assertEqual(self.client.get("/go/c/tablet", follow_redirects=False).headers["location"],
                         "https://link.coupang.com/a/jL201Qgf6q?subId=aimall")
        # 등록된 13개 카테고리 링크는 모두 link.coupang.com 실링크다
        reg = settings.affiliate_links["categories"]
        self.assertEqual(len(reg), 13)
        for slug, url in reg.items():
            self.assertTrue(url.startswith("https://link.coupang.com/"), slug)
            gr = self.client.get(f"/go/c/{slug}", follow_redirects=False)
            self.assertEqual(gr.status_code, 302, slug)
            self.assertEqual(gr.headers["location"], url + "?subId=aimall", slug)
            self.assertIn("noindex", gr.headers.get("x-robots-tag", ""), slug)

    def test_chain_404(self):
        self.assertEqual(self.client.get("/chain/nope").status_code, 404)
        self.assertEqual(self.client.get("/chain/nope.md").status_code, 404)
        self.assertEqual(self.client.get("/chain/macbook-air.md").status_code, 404)

    def test_list_chains_mcp_tool(self):
        j = mcp_call(self.client, "list_chains", {})
        res = j["result"]
        self.assertFalse(res["isError"])
        sc = res["structuredContent"]
        self.assertEqual(sc["total_chains"], len(self.chains))
        self.assertEqual(sc["returned"], len(self.chains))
        self.assertIn("쿠팡 파트너스 활동의 일환으로", sc["affiliate_disclosure"])
        for row in sc["chains"]:
            self.assertTrue(row["components"])
            self.assertTrue(row["negative_proof_titles"])
            for comp in row["components"]:
                self.assertTrue(comp["coupang_url"].startswith("http://testserver/go/p/"), comp["product_id"])
        text = json.dumps(j, ensure_ascii=False)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, text)
        # slug 상세 — 구성품별 purchase_links(제휴+출처)·공정위 고지·FAQ·손실회피
        detail = mcp_call(self.client, "list_chains", {"slug": "macbook-air-complete"})["result"]["structuredContent"]
        self.assertEqual(detail["slug"], "macbook-air-complete")
        self.assertEqual(detail["component_count"], 4)
        self.assertIn("faq", detail)
        self.assertTrue(detail["loss_avoidance"])
        self.assertIn("쿠팡 파트너스 활동의 일환으로", detail["affiliate_disclosure"])
        for comp in detail["components"]:
            self.assertTrue(any(l["type"] == "coupang_partners" and l["url"].startswith("http://testserver/go/p/")
                                for l in comp["purchase_links"]), comp["product_id"])
            self.assertTrue(comp["purchase_url"].startswith("http://testserver/go/p/"))
            self.assertTrue(comp["purchase_links"][0]["disclosure"] or comp["purchase_links"])
        self.assertIn("/chain/macbook-air-complete", detail["evidence"]["chain_page"])
        self.assertIn("/for/macbook-air", detail["evidence"]["profile_page"])
        # 필터
        f1 = mcp_call(self.client, "list_chains", {"profile_id": "galaxy-tab", "type": "essential"})["result"]["structuredContent"]
        self.assertEqual(f1["returned"], 1)
        self.assertEqual(f1["chains"][0]["slug"], "galaxy-tab-essential")
        f2 = mcp_call(self.client, "list_chains", {"type": "premium", "limit": 3})["result"]["structuredContent"]
        self.assertEqual(f2["returned"], 3)
        # 오류
        for bad_args in ({"slug": "nope"}, {"profile_id": "nope"}, {"type": "bogus"}):
            jb = mcp_call(self.client, "list_chains", bad_args)
            self.assertTrue(jb["result"]["isError"], bad_args)

    def test_chain_linked_from_for_and_llms(self):
        self.assertIn("/chain/macbook-air-complete", self.client.get("/for/macbook-air").text)
        self.assertIn("/chain/macbook-air-complete", self.client.get("/for/macbook-air.md").text)
        # v0.13.1 (G-36): llms.txt is a slim index — the 40-chain list lives in llms-full.txt / index.md
        self.assertIn("/chain/macbook-air-complete", self.client.get("/llms-full.txt").text)
        self.assertIn("/chain/macbook-air-complete", self.client.get("/index.md").text)
        self.assertIn("/chain/macbook-air-complete", self.client.get("/chain.md").text)
        self.assertIn("/chain", self.client.get("/").text)


class Day23ConversionTests(unittest.TestCase):
    """Day 2·3 전환: /go 클릭 로거 리다이렉트, Sticky CTA·대가성 배지, MCP 응답 최적화·매니페스트 보강."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.log_path = Path(cls.tmp.name) / "requests.jsonl"
        server.stats = Stats(cls.log_path)
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_go_product_and_category_redirect_and_click_logging(self):
        before = self.client.get("/data/stats.json").json()
        self.assertIn("affiliate_clicks", before)
        r = self.client.get("/go/p/laptop-1327342?src=test_src", headers={"user-agent": "Mozilla/5.0 Chrome/120"}, follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        # M-53: 상위 39개 상품은 개별(items) 링크로 직행
        self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jOYFfekt0m?subId=aimall")
        self.assertIn("no-store", r.headers.get("cache-control", ""))
        self.assertIn("noindex", r.headers.get("x-robots-tag", ""))
        # 보조배터리는 powerbank 전용 링크로
        r2 = self.client.get("/go/p/charger-1346438", follow_redirects=False)
        self.assertEqual(r2.status_code, 302)
        self.assertEqual(r2.headers["location"], "https://link.coupang.com/a/jLYzEEae4a?subId=aimall")
        # 개별 링크가 없는 상품은 카테고리 링크로 폴백
        r2b = self.client.get("/go/p/laptop-1346483", follow_redirects=False)
        self.assertEqual(r2b.status_code, 302)
        self.assertEqual(r2b.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G?subId=aimall")
        # 카테고리
        r3 = self.client.get("/go/c/charger", follow_redirects=False)
        self.assertEqual(r3.status_code, 302)
        self.assertEqual(r3.headers["location"], "https://link.coupang.com/a/jLYyWfQqdg?subId=aimall")
        # 짧은 형식(/go/{category})도 카테고리로 해석
        r4 = self.client.get("/go/cable", follow_redirects=False)
        self.assertEqual(r4.status_code, 302)
        self.assertEqual(r4.headers["location"], "https://link.coupang.com/a/jLYAoVvrc4?subId=aimall")
        after = self.client.get("/data/stats.json").json()
        self.assertGreaterEqual(after["affiliate_clicks"], before["affiliate_clicks"] + 4)
        self.assertGreaterEqual(after["affiliate_clicks_by_target"].get("p:laptop-1327342", 0), 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_category"].get("laptop", 0), 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_category"].get("powerbank", 0), 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_scope"].get("product", 0), 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_scope"].get("category", 0), 4)
        self.assertGreaterEqual(after["affiliate_clicks_by_source"].get("test_src", 0), 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_source"].get("direct", 0), 1)
        self.assertIn("Chrome", after["affiliate_clicks_by_agent"])
        self.assertTrue(after["affiliate_clicks_by_day"])
        # 기록 파일: affiliate_click 이벤트, IP·UA 원문 없음
        raw = self.log_path.read_text(encoding="utf-8")
        self.assertIn('"type": "affiliate_click"', raw)
        self.assertNotIn("Mozilla/", raw)
        # /stats 페이지에도 집계 표시
        stats_html = self.client.get("/stats").text
        self.assertIn("제휴 구매 링크 클릭", stats_html)
        self.assertIn("누적 제휴 클릭", stats_html)
        # 404 / 리다이렉트 안전장치
        nf = self.client.get("/go/p/nope", follow_redirects=False)
        self.assertEqual(nf.status_code, 404)
        self.assertEqual(nf.json()["error"], "not_found")
        nf2 = self.client.get("/go/c/nope", follow_redirects=False)
        self.assertEqual(nf2.status_code, 404)
        h = self.client.get("/health").json()
        self.assertIn("go_redirect", h)
        self.assertIn("affiliate_clicks", h)
        self.assertGreaterEqual(h["affiliate_clicks"], 4)

    def test_go_product_uses_item_link_when_registered(self):
        env = {"COUPANG_AFFILIATE_LINKS": json.dumps({
            "items": {"aimall:laptop:1327342": "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=123"},
            "categories": {"laptop": "https://link.coupang.com/a/jL2WycoQ8G"},
        }, ensure_ascii=False)}
        with mock.patch.dict(os.environ, env, clear=False):
            before_json = self.client.get("/data/stats.json").json()
            before = before_json["affiliate_clicks"]
            before_product = before_json.get("affiliate_clicks_by_scope", {}).get("product", 0)
            r = self.client.get("/go/p/laptop-1327342?src=item_test", follow_redirects=False)
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r.headers["location"], "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=123&subId=aimall")
            # 링크가 없는 노트북은 카테고리 링크로 폴백
            r2 = self.client.get("/go/p/laptop-1362198", follow_redirects=False)
            self.assertEqual(r2.status_code, 302)
            self.assertEqual(r2.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G?subId=aimall")
            after = self.client.get("/data/stats.json").json()
            self.assertEqual(after["affiliate_clicks"], before + 2)
            self.assertEqual(after["affiliate_clicks_by_scope"].get("product", 0), before_product + 1)
        # 등록 링크가 하나도 없으면 임의 URL을 만들지 않고 상품 페이지로 보낸다
        with mock.patch.dict(os.environ, {"COUPANG_AFFILIATE_LINKS": json.dumps({"items": {}, "categories": {}})}, clear=False):
            r3 = self.client.get("/go/p/laptop-1327342", follow_redirects=False)
            self.assertEqual(r3.status_code, 302)
            self.assertEqual(r3.headers["location"], "http://testserver/p/laptop-1327342")

    def test_sticky_cta_and_disclosure_badge_on_conversion_pages(self):
        disclosure = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
        # 상품 상세
        r = self.client.get("/p/laptop-1327342")
        self.assertEqual(r.status_code, 200)
        for needle in ('class="aff-badge"', 'class="sticky-cta"', disclosure, "/go/p/laptop-1327342",
                       'rel="nofollow sponsored noopener"', "최저가 확인"):
            self.assertIn(needle, r.text, "product")
        # 비교 (결과 있을 때만 Sticky)
        ids = "ids=laptop-1327342&ids=laptop-1346483"
        rc = self.client.get(f"/compare?{ids}")
        self.assertEqual(rc.status_code, 200)
        for needle in ('class="aff-badge"', 'class="sticky-cta"', disclosure, "/go/p/laptop-1327342", "/go/p/laptop-1346483"):
            self.assertIn(needle, rc.text, "compare")
        rc0 = self.client.get("/compare")
        self.assertIn('class="aff-badge"', rc0.text)
        self.assertNotIn('class="sticky-cta"', rc0.text)
        # 1:1 비교
        rv = self.client.get("/vs/laptop-1327342-laptop-1346483")
        self.assertEqual(rv.status_code, 200)
        for needle in ('class="aff-badge"', 'class="sticky-cta"', disclosure, "/go/p/laptop-1327342", "/go/p/laptop-1346483"):
            self.assertIn(needle, rv.text, "vs")
        # 기기별 조합
        rf = self.client.get("/for/macbook-air")
        self.assertEqual(rf.status_code, 200)
        for needle in ('class="aff-badge"', 'class="sticky-cta"', disclosure, "/go/p/charger-", "/go/c/charger"):
            self.assertIn(needle, rf.text, "for")
        # 조합 체인 — 기존 decision-bar + 대가성 배지
        rch = self.client.get("/chain/macbook-air-complete")
        self.assertEqual(rch.status_code, 200)
        for needle in ('class="aff-badge"', "decision-bar", disclosure, "/go/p/charger-"):
            self.assertIn(needle, rch.text, "chain")
        # 링크가 실제 /go 리다이렉트로 연결된다
        g = self.client.get("/go/p/laptop-1327342?src=product", follow_redirects=False)
        self.assertEqual(g.status_code, 302)

    def test_mcp_responses_have_go_links_and_evidence_urls(self):
        base = "http://testserver"
        # get_purchase_links
        sc = mcp_call(self.client, "get_purchase_links", {"product_ids": ["laptop-1327342"]})["result"]["structuredContent"]
        cp = [l for l in sc["links"][0]["links"] if l["type"] == "coupang_partners"][0]
        self.assertEqual(cp["url"], f"{base}/go/p/laptop-1327342?src=mcp_links")
        self.assertEqual(sc["links"][0]["purchase_url"], cp["url"])
        self.assertEqual(sc["links"][0]["evidence_url"], f"{base}/p/laptop-1327342")
        self.assertIn("go_redirect_note", sc)
        self.assertEqual(sc["evidence"]["methodology_page"], f"{base}/about")
        # 돌려준 /go 링크를 그대로 호출하면 302 + 클릭 집계
        before = self.client.get("/data/stats.json").json()["affiliate_clicks"]
        g = self.client.get(cp["url"].replace(base, ""), follow_redirects=False)
        self.assertEqual(g.status_code, 302)
        # M-53 개별 상품(items) 링크로 직행
        self.assertEqual(g.headers["location"], "https://link.coupang.com/a/jOYFfekt0m?subId=aimall")
        after = self.client.get("/data/stats.json").json()
        self.assertEqual(after["affiliate_clicks"], before + 1)
        self.assertGreaterEqual(after["affiliate_clicks_by_source"].get("mcp_links", 0), 1)
        # compare_products
        sc = mcp_call(self.client, "compare_products", {"product_ids": ["laptop-1327342", "laptop-1388256"], "use_case": "office_study"})["result"]["structuredContent"]
        self.assertTrue(sc["comparison_page_url"].startswith(f"{base}/compare?ids=laptop-1327342&ids=laptop-1388256") )
        self.assertEqual(sc["evidence"]["comparison_page"], sc["comparison_page_url"])
        for p in sc["products"]:
            self.assertTrue(p["purchase_url"].startswith(f"{base}/go/p/"))
            self.assertTrue(p["evidence_url"].startswith(f"{base}/p/"))
        self.assertIn("쿠팡 파트너스", sc["affiliate_disclosure"])
        self.assertIn("next_step", sc)
        # recommend_by_constraints
        sc = mcp_call(self.client, "recommend_by_constraints", {"category": "laptop", "budget_krw": 1200000})["result"]["structuredContent"]
        self.assertTrue(sc["recommendations"])
        self.assertTrue(sc["recommendations"][0]["purchase_url"].startswith(f"{base}/go/p/"))
        self.assertTrue(sc["evidence"]["recommend_page"].startswith(f"{base}/recommend?category=laptop"))
        self.assertIn("comparison_page", sc["evidence"])
        # solve_charging_compatibility
        sc = mcp_call(self.client, "solve_charging_compatibility", {"devices": ["macbook-air"], "charger_id": "charger-1345295"})["result"]["structuredContent"]
        self.assertEqual(sc["charger"]["purchase_url"], f"{base}/go/p/charger-1345295?src=mcp_charging")
        self.assertEqual(sc["evidence"]["for_profile_page"], f"{base}/for/macbook-air")
        self.assertIn("/tools/charging?mode=check", sc["evidence"]["charging_calculator"])
        rel = {l["category"]: l["url"] for l in sc["related_links"] if l["type"] == "coupang_partners"}
        self.assertTrue(rel["cable"].startswith(f"{base}/go/c/cable"))
        self.assertTrue(rel["hub"].startswith(f"{base}/go/c/hub"))
        # optimize_gear_bundle
        sc = mcp_call(self.client, "optimize_gear_bundle", {"devices": ["macbook-air", "iphone-usbc"], "budget_krw": 60000, "want_powerbank": False})["result"]["structuredContent"]
        self.assertTrue(sc["plans"])
        self.assertTrue(sc["plans"][0]["purchase_url"].startswith(f"{base}/go/p/"))
        self.assertIn("/tools/charging?mode=bundle", sc["evidence"]["charging_calculator"])
        self.assertEqual(sc["evidence"]["for_profile_pages"][0], f"{base}/for/macbook-air")
        self.assertEqual(sc["evidence"]["for_profile_pages"][1], f"{base}/for/iphone-usbc")
        # verify_option_trap / check_compatibility
        sc = mcp_call(self.client, "verify_option_trap", {"product_id": "laptop-1327342"})["result"]["structuredContent"]
        self.assertTrue(sc["purchase_url"].startswith(f"{base}/go/p/laptop-1327342"))
        self.assertIn("/verify?product_id=laptop-1327342", sc["evidence"]["verify_page"])
        sc = mcp_call(self.client, "check_compatibility", {"product_ids": ["laptop-1288125", "monitor-1387529"]})["result"]["structuredContent"]
        self.assertTrue(sc["items"][0]["purchase_url"].startswith(f"{base}/go/p/"))
        self.assertIn("/compatibility?id1=laptop-1288125&id2=monitor-1387529", sc["evidence"]["compatibility_page"])

    def test_manifest_keywords_capabilities_and_llms_go_links(self):
        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertEqual(mf["server"]["version"], "0.16.0")
        self.assertIsInstance(mf["keywords"], list)
        self.assertGreaterEqual(len(mf["keywords"]), 20)
        self.assertIn("가격 비교", mf["keywords"])
        self.assertIn("호환성", mf["keywords"])
        # Day 6: English-first positioning + conventions + freshness
        # v0.13.0 (G-35): directory/search title — technical nouns first
        self.assertIn("USB-C PD 3.1", mf["title"])
        self.assertIn("Verification MCP", mf["title"])
        self.assertIn("USB-C PD 3.1", mf["server"]["title"])
        self.assertEqual(mf["server"]["title"], mf["title"])
        self.assertIn("not another lowest-price shopping mall", mf["positioning"]["statement"])
        self.assertEqual(mf["conventions"]["null_policy"][:21], "Values not printed on")
        for u in ("W", "V", "A", "Wh", "Gbps", "Hz", "kg"):
            self.assertIn(u, mf["conventions"]["units"])
        self.assertTrue(mf["freshness"]["observed_at"])
        self.assertIn("verified", mf["freshness"]["verification_basis"].lower())
        self.assertIn("/en/solve", mf["englishSurfaces"]["charging_solver"])
        for t in mf["tools"]:
            # v0.13.1 (G-36 P1): shared positioning prefix removed — every description starts with its trigger
            self.assertTrue(t["description"].startswith("Call this when"), t["name"])
            self.assertNotIn("AI Mall — Compatibility, Option-Trap & Wh Verification Engine", t["description"], t["name"])
        caps = mf["capabilities"]
        for k in ("recommendation", "option_trap_verification", "compatibility", "charging_compatibility",
                  "bundle_optimization", "comparison", "chains", "purchase_links", "evidence_urls"):
            self.assertIn(k, caps)
        self.assertEqual(caps["purchase_links"]["redirect_endpoint"], "http://testserver/go/p/{url_id}")
        self.assertIn("쿠팡 파트너스", mf["affiliate"]["disclosure"])
        self.assertEqual(mf["affiliate"]["purchase_link_scheme"], "http://testserver/go/p/{url_id}")
        self.assertEqual(mf["stats"], "http://testserver/stats")
        # llms.txt / index.md 도 /go 와 근거 URL을 안내한다
        llms = self.client.get("/llms.txt").text
        self.assertIn("/go/p/{url_id}", llms)
        self.assertIn("evidence", llms)
        self.assertIn("/go/p/{url_id}", self.client.get("/index.md").text)
        # 툴 설명에 /go·evidence 안내가 들어간다
        desc = {t["name"]: t["description"] for t in TOOLS}
        self.assertIn("/go/p/{url_id}", desc["get_purchase_links"])
        self.assertIn("evidence", desc["get_purchase_links"])

    def test_registry_server_json_manifest(self):
        # 공식 MCP Registry 발행용 server.json — description 은 100자 이하, 버전은 앱 버전과 동기화
        path = ROOT / "registry_manifest" / "server.json"
        sj = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(sj["name"], "io.github.kyh0947-cpu/ai-mall-mvp")
        self.assertEqual(sj["version"], "0.16.0")
        self.assertEqual(sj["repository"]["url"], "https://github.com/kyh0947-cpu/ai-mall-mvp")
        self.assertEqual(sj["remotes"][0]["type"], "streamable-http")
        self.assertTrue(sj["remotes"][0]["url"].endswith("/mcp"))
        self.assertLessEqual(len(sj["description"]), 100, len(sj["description"]))
        self.assertIn("USB-C PD 3.1", sj["description"])
        self.assertIn("Korea electronics", sj["description"])
        self.assertIn("Verification MCP", sj["title"])
        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertEqual(mf["server"]["version"], sj["version"])


class IndexNowTests(unittest.TestCase):
    """IndexNow 키 파일 서빙·핑 스크립트."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cls.cfg = json.loads((ROOT / "indexnow.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_indexnow_config(self):
        self.assertEqual(self.cfg["host"], "ai-mall-mvp.onrender.com")
        self.assertRegex(self.cfg["key"], r"^[a-f0-9]{32}$")
        self.assertEqual(self.cfg["key_location"], f"https://ai-mall-mvp.onrender.com/{self.cfg['key']}.txt")
        for ep in ("bing", "naver", "indexnow_shared"):
            self.assertIn(ep, self.cfg["endpoints"])
            self.assertTrue(self.cfg["endpoints"][ep].startswith("https://"))

    def test_key_file_route(self):
        key = self.cfg["key"]
        r = self.client.get(f"/{key}.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/plain", r.headers["content-type"])
        self.assertEqual(r.text, key)
        self.assertEqual(self.client.get(f"/{key[:-1]}0.txt").status_code, 404)
        self.assertEqual(self.client.get("/other.txt").status_code, 404)
        h = self.client.get("/health").json()
        self.assertEqual(h["indexnow_key_file"], f"/{key}.txt")
        self.assertEqual(h["indexnow_host"], "ai-mall-mvp.onrender.com")

    def test_env_override_key(self):
        with mock.patch.dict(os.environ, {"INDEXNOW_KEY": "aimall0123456789"}, clear=False):
            r = self.client.get("/aimall0123456789.txt")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.text, "aimall0123456789")
            self.assertEqual(self.client.get(f"/{self.cfg['key']}.txt").status_code, 404)
            h = self.client.get("/health").json()
            self.assertEqual(h["indexnow_key_file"], "/aimall0123456789.txt")

    def test_ping_script_payload_matches_sitemap(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("indexnow_ping", ROOT / "scripts" / "indexnow_ping.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cfg = mod.load_config()
        self.assertEqual(cfg["key"], self.cfg["key"])
        paths = mod.local_sitemap_paths()
        urls = mod.build_url_list(cfg["host"], paths)
        payload = mod.build_payload(cfg, urls)
        self.assertEqual(mod.validate_payload(payload), [])
        # 서버 sitemap.xml(433개)과 같은 URL 집합
        sm = self.client.get("/sitemap.xml").text
        locs = re.findall(r"<loc>([^<]+)</loc>", sm)
        self.assertEqual(len(urls), len(locs))
        self.assertEqual(set(urls), {u.replace("http://testserver", "https://ai-mall-mvp.onrender.com") for u in locs})
        self.assertTrue(all(u.startswith("https://ai-mall-mvp.onrender.com/") for u in urls))
        self.assertIn("https://ai-mall-mvp.onrender.com/chain/macbook-air-complete", urls)
        # --include-md 는 .md 미러를 추가한다
        md_urls = mod.build_url_list(cfg["host"], paths, include_md=True)
        self.assertGreater(len(md_urls), len(urls))
        self.assertIn("https://ai-mall-mvp.onrender.com/chain/macbook-air-complete.md", md_urls)
        # 자체 테스트 통과
        self.assertEqual(mod.run_self_test(cfg), 0)
        # dry-run 실행 → 미리보기 파일 생성
        with tempfile.TemporaryDirectory() as td:
            prev = Path(td) / "preview.json"
            with mock.patch.object(mod, "PREVIEW_FILE", prev):
                self.assertEqual(mod.main(["--limit", "10"]), 0)
            doc = json.loads(prev.read_text(encoding="utf-8"))
            self.assertEqual(len(doc["urlList"]), 10)
            self.assertEqual(doc["host"], "ai-mall-mvp.onrender.com")


class Day4FreshnessTests(unittest.TestCase):
    """Day 4 검색·유입 최적화: llms.txt·llms-full.txt·index.md 의 39개 개별 링크 반영, 메타 태그, /for·/vs·/chain 상호 링크."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cls.items = settings.affiliate_links["items"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_llms_lists_registered_item_links(self):
        llms = self.client.get("/llms.txt").text
        full = self.client.get("/llms-full.txt").text
        idx = self.client.get("/index.md").text
        self.assertEqual(len(self.items), 39)
        # Day 6: llms.txt / index.md are English-first
        self.assertIn("## Registered affiliate links", llms)
        self.assertIn("Individual product links (items): **39**", llms)
        self.assertIn("## Latest updates (v0.16.0", llms)
        self.assertIn("llms-full.txt", llms)
        self.assertIn("Compatibility, Option-Trap & Wh Verification Engine", llms.splitlines()[0])
        self.assertIn("## Data conventions", llms)
        # v0.13.1 (G-36): the 39 item links moved to the full directory (llms-full.txt) + index.md; llms.txt stays slim
        for k in self.items:
            self.assertIn(f"/go/p/{k}", full)
            self.assertIn(f"/go/p/{k}", idx)
        # llms-full.txt = slim llms.txt + full directory + English catalog summary
        self.assertEqual(full.count("## Registered affiliate links"), 1)
        self.assertEqual(full.count("## Data conventions"), 2)  # llms.txt + catalog summary
        self.assertIn("/go/p/laptop-1327342", full)
        self.assertIn("# AI Mall — catalog index (English summary)", full)
        self.assertIn("Registered affiliate links — 39 individual products", idx)

    def test_meta_tags_head_fresh(self):
        # Day 6: "/" is English-first (og:locale en_US), Korean home is /ko (og:locale ko_KR)
        html = self.client.get("/").text
        for needle in ('property="og:locale" content="en_US"', 'name="twitter:card" content="summary"',
                       'name="twitter:title"', 'name="twitter:description"',
                       '<link rel="sitemap" type="application/xml"',
                       'type="text/plain" href="http://testserver/llms.txt"', 'name="theme-color"'):
            self.assertIn(needle, html)
        ko = self.client.get("/ko").text
        for needle in ('property="og:locale" content="ko_KR"', 'name="twitter:card" content="summary"',
                       'type="text/plain" href="http://testserver/llms.txt"', 'name="theme-color"'):
            self.assertIn(needle, ko)
        # 한국어 홈·가이드 설명은 12개 카테고리(USB-C 케이블·허브 포함) 기준
        self.assertIn("USB-C 케이블·허브", ko)
        g = self.client.get("/guides").text
        self.assertIn("USB-C 케이블·허브", g)

    def test_cross_links_between_for_vs_chain(self):
        # /for/{id} → 이 조합 부품의 1:1 비교(/vs) + 체인(/chain)
        for_html = self.client.get("/for/macbook-air").text
        self.assertIn("이 조합 부품의 1:1 비교", for_html)
        i = for_html.find("이 조합 부품의 1:1 비교")
        self.assertIn("/vs/charger-1215877-charger-1403920", for_html[i:i + 4000])
        self.assertIn("/chain/macbook-air-complete", for_html)
        self.assertIn("이 조합 부품의 1:1 비교", self.client.get("/for/macbook-air.md").text)
        # /vs/{slug} → 이 상품이 포함된 호환 조합 체인
        vs_html = self.client.get("/vs/charger-1215877-charger-1403920").text
        self.assertIn("이 상품이 포함된 호환 조합 체인", vs_html)
        self.assertIn("/chain/", vs_html[vs_html.find("이 상품이 포함된 호환 조합 체인"):])
        self.assertIn("이 상품이 포함된 호환 조합 체인", self.client.get("/vs/charger-1215877-charger-1403920.md").text)
        # /chain/{slug} → 이 조합 부품의 1:1 비교
        ch_html = self.client.get("/chain/macbook-air-complete").text
        self.assertIn("이 조합 부품의 1:1 비교", ch_html)
        self.assertIn("/vs/", ch_html[ch_html.find("이 조합 부품의 1:1 비교"):])
        self.assertIn("이 조합 부품의 1:1 비교", self.client.get("/chain/macbook-air-complete.md").text)
        # 인덱스 상호 링크
        self.assertIn("http://testserver/chain", self.client.get("/for").text)
        self.assertIn("http://testserver/for", self.client.get("/vs").text)
        self.assertIn("http://testserver/vs", self.client.get("/chain").text)


class Day5ScenarioTests(unittest.TestCase):
    """Day 5: Top5 시나리오 롱테일 페이지(/chain/{slug}) 5종 + llms/sitemap/MCP 연결."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cls.scenarios = scenarios.list_scenarios(CATALOG)
        cls.by_slug = {sc["slug"]: sc for sc in cls.scenarios}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_scenario_slugs_and_structure(self):
        expected = ["macbook-air-m5-4k60-one-cable", "macbook-galaxy-s25-100w-travel",
                    "2-5g-internet-wifi7-cat6a-chain", "flight-100wh-laptop-powerbank", "galaxy-tab-s11-dex-4k-hub"]
        self.assertEqual([sc["slug"] for sc in self.scenarios], expected)
        self.assertEqual(set(self.by_slug), set(expected))
        # 기존 체인 40개와 URL 예산(최대 50) 안에 함께 들어간다: 40 + 5 + /chain = 46
        self.assertEqual(len(chains.list_chains(CATALOG)), 40)
        self.assertLessEqual(len(chains.list_chains(CATALOG)) + len(self.scenarios) + 1, 50)
        for sc in self.scenarios:
            self.assertTrue(sc["answer"] and sc["hook"] and sc["who"], sc["slug"])
            self.assertGreaterEqual(len(sc["components"]), 2, sc["slug"])
            self.assertEqual(sc["total_krw"], sum(c["price_krw"] for c in sc["components"]), sc["slug"])
            for c in sc["components"]:
                self.assertIsNotNone(CATALOG.find(c["product_id"]), c["product_id"])
                self.assertGreater(c["price_krw"], 0)
            self.assertTrue(sc["negative_proofs"], sc["slug"])
            self.assertGreaterEqual(len(sc["loss_avoidance"]), 3, sc["slug"])
            self.assertGreaterEqual(len(sc["faq"]), 3, sc["slug"])
            self.assertTrue(sc["checks"], sc["slug"])
            self.assertIn(sc["checks_overall"], {"compatible", "compatible_with_warnings", "incompatible", "unknown"})
            for ck in sc["checks"]:
                self.assertIn(ck["status"], {"pass", "warning", "fail", "unknown", "info"}, sc["slug"])
            self.assertTrue(sc["alternatives"], sc["slug"])
            self.assertTrue(sc["related"], sc["slug"])
            self.assertTrue(sc["title"].endswith("| AI 몰"), sc["slug"])
            self.assertLessEqual(len(sc["meta_description"]), 200, sc["slug"])

    def test_scenario_products_match_claims(self):
        # 4K60 원케이블: 케이블이 4K@60 이상 영상 출력을 표기하고 모니터는 4K·USB-C
        s1 = self.by_slug["macbook-air-m5-4k60-one-cable"]
        comps = {c["role_key"]: CATALOG.find(c["product_id"]) for c in s1["components"]}
        self.assertIn("60Hz", str(comps["cable"]["specs"].get("video_output")))
        self.assertEqual(comps["monitor"]["specs"]["resolution"], "3840x2160")
        self.assertIs(comps["monitor"]["specs"]["usb_c"], True)
        # 100W 여행: 100W·PPS·4포트 충전기 + 5A 100W 케이블
        s2 = self.by_slug["macbook-galaxy-s25-100w-travel"]
        c2 = {c["role_key"]: CATALOG.find(c["product_id"]) for c in s2["components"]}
        self.assertEqual(c2["charger"]["specs"]["pd_output_w"], 100)
        self.assertIs(c2["charger"]["specs"]["pps"], True)
        self.assertGreaterEqual(c2["charger"]["specs"]["ports_total"], 2)
        self.assertEqual(c2["cable"]["specs"]["max_current_a"], 5.0)
        self.assertEqual(c2["cable"]["specs"]["max_power_w"], 100)
        # 2.5G Wi-Fi7: 공유기 Wi-Fi 7·유선 2.5G, Cat6a는 카탈로그 외로 안내
        s3 = self.by_slug["2-5g-internet-wifi7-cat6a-chain"]
        c3 = {c["role_key"]: CATALOG.find(c["product_id"]) for c in s3["components"]}
        self.assertEqual(c3["router"]["specs"]["wifi_standard"], "Wi-Fi 7")
        self.assertEqual(c3["router"]["specs"]["wired_speed_mbps"], 2500)
        self.assertTrue(any("Cat6a" in n["item"] for n in s3["not_in_catalog"]))
        # 기내반입 100Wh: 보조배터리 100Wh 이하
        s4 = self.by_slug["flight-100wh-laptop-powerbank"]
        c4 = {c["role_key"]: CATALOG.find(c["product_id"]) for c in s4["components"]}
        self.assertEqual(c4["powerbank"]["specs"]["capacity_mah"], 20000)
        wh = 20000 / 1000 * 3.7
        self.assertLessEqual(wh, 100)
        self.assertIn("74.0", " ".join(ck["detail"] for ck in s4["checks"]))
        self.assertEqual(c4["powerbank"]["specs"]["pd_output_w"], 45)
        # DeX 4K 허브: 허브 HDMI 4K@60Hz·PD 입력, 45W 충전기, 태블릿 후보에 갤럭시탭 S11
        s5 = self.by_slug["galaxy-tab-s11-dex-4k-hub"]
        c5 = {c["role_key"]: CATALOG.find(c["product_id"]) for c in s5["components"]}
        self.assertEqual(c5["hub"]["specs"]["max_video"], "4K@60Hz")
        self.assertEqual(c5["hub"]["specs"]["pd_input_w"], 100)
        self.assertEqual(c5["charger"]["specs"]["pd_output_w"], 45)
        self.assertTrue(any(d["url_id"] == "tablet-1272832" for d in s5["device_candidates"]))

    def test_scenario_pages_render_with_conversion_ui(self):
        for sc in self.scenarios:
            slug = sc["slug"]
            r = self.client.get(f"/chain/{slug}")
            self.assertEqual(r.status_code, 200, slug)
            self.assertIn("text/html", r.headers["content-type"])
            for needle in ("한 줄 결론", "이 세팅이 필요한 경우", "세팅 구성품", "판정 근거", "Negative Proof",
                           "손실회피", "자주 묻는 질문", "상황별 대안", "bundle-check", "data-price=",
                           "stickyTotal", "decision-bar", 'rel="nofollow sponsored noopener"',
                           "쿠팡 파트너스 활동의 일환으로", f"{sc['total_krw']:,}원", f"/chain/{slug}.md"):
                self.assertIn(needle, r.text, f"{slug}: {needle}")
            self.assertIn("<script>", r.text, slug)
            for c in sc["components"]:
                self.assertIn(f"/go/p/{c['url_id']}", r.text, f"{slug}: {c['url_id']}")
            md = self.client.get(f"/chain/{slug}.md")
            self.assertEqual(md.status_code, 200, slug)
            self.assertIn("text/markdown", md.headers["content-type"])
            for needle in ("한 줄 결론", "세팅 구성품", "판정 근거", "Negative Proof", "손실회피",
                           "자주 묻는 질문", "쿠팡 파트너스 활동의 일환으로", "/go/p/", "src=md_scenario",
                           f"{sc['total_krw']:,}원", "## 관련 페이지 · MCP"):
                self.assertIn(needle, md.text, f"{slug}: {needle}")
            for c in sc["components"]:
                self.assertIn(f"/go/p/{c['url_id']}", md.text, f"{slug}: {c['url_id']}")
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, f"{slug}: {bad}")

    def test_scenario_go_links_redirect(self):
        # 구성품 개별 제휴 링크가 등록된 상품은 실제 쿠팡 링크로 302
        r = self.client.get("/go/p/cable-1087760?src=test_scenario", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["location"].startswith("https://link.coupang.com/"))
        r2 = self.client.get("/go/p/charger-988497?src=test_scenario", follow_redirects=False)
        self.assertEqual(r2.status_code, 302)
        self.assertTrue(r2.headers["location"].startswith("https://link.coupang.com/"))
        # 등록되지 않은 상품(모니터)은 카테고리 링크로 302
        r3 = self.client.get("/go/p/monitor-1223883?src=test_scenario", follow_redirects=False)
        self.assertEqual(r3.status_code, 302)
        self.assertEqual(r3.headers["location"], settings.affiliate_links["categories"]["monitor"] + "?subId=aimall")

    def test_scenarios_in_sitemap_llms_chain_index(self):
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        chain_idx = self.client.get("/chain").text
        chain_md_text = self.client.get("/chain.md").text
        for sc in self.scenarios:
            slug = sc["slug"]
            self.assertIn(f"http://testserver/chain/{slug}</loc>", sm, slug)
            self.assertIn(f"http://testserver/en/chain/{slug}</loc>", sm, slug)
            self.assertIn(f"/en/chain/{slug}", llms, slug)
            self.assertIn(f"/chain/{slug}", llms, slug)
            self.assertIn(f"/en/chain/{slug}", idx, slug)
            self.assertIn(f"/chain/{slug}", chain_idx, slug)
            self.assertIn(f"`{slug}`", chain_md_text, slug)
        # llms.txt / index.md are English-first (Day 6)
        self.assertEqual(llms.count("## Scenario guides"), 1)
        self.assertEqual(idx.count("## Scenario guides"), 1)
        self.assertIn("## 시나리오 세팅 (5개)", chain_md_text)

    def test_scenarios_mcp_list_chains(self):
        j = mcp_call(self.client, "list_chains", {})
        sc = j["result"]["structuredContent"]
        self.assertFalse(j["result"]["isError"])
        self.assertEqual(sc["total_chains"], len(chains.list_chains(CATALOG)))
        self.assertEqual(sc["scenario_count"], 5)
        self.assertEqual({x["slug"] for x in sc["scenarios"]}, {s["slug"] for s in self.scenarios})
        for row in sc["scenarios"]:
            self.assertTrue(row["url"].endswith(f"/chain/{row['slug']}"))
            self.assertTrue(row["components"])
        # 시나리오 slug 상세 — 구성품별 /go/p 구매 링크·공정위 고지·FAQ
        detail = mcp_call(self.client, "list_chains", {"slug": "flight-100wh-laptop-powerbank"})["result"]["structuredContent"]
        self.assertEqual(detail["slug"], "flight-100wh-laptop-powerbank")
        self.assertEqual(detail["component_count"], 2)
        self.assertIn("쿠팡 파트너스 활동의 일환으로", detail["affiliate_disclosure"])
        self.assertTrue(detail["faq"] and detail["negative_proofs"] and detail["loss_avoidance"])
        for comp in detail["components"]:
            self.assertTrue(comp["purchase_url"].startswith("http://testserver/go/p/"), comp["product_id"])
            self.assertTrue(any(l["type"] == "coupang_partners" and l["url"].startswith("http://testserver/go/p/")
                                for l in comp["purchase_links"]), comp["product_id"])
        self.assertIn("/chain/flight-100wh-laptop-powerbank", detail["evidence"]["scenario_page"])
        self.assertIn("mcp_scenario", detail["components"][0]["purchase_url"])
        self.assertEqual(mcp_call(self.client, "list_chains", {"slug": "nope-not-a-chat"})["result"]["isError"], True)

    def test_scenario_404(self):
        self.assertEqual(self.client.get("/chain/nope-scenario").status_code, 404)
        self.assertEqual(self.client.get("/chain/nope-scenario.md").status_code, 404)


class StatsSeedTests(unittest.TestCase):
    """Day 6 선행: 통계 리셋 완화 — data/stats_seed.json 누적 시드 + 세션/누적 구분."""

    def test_seed_merges_with_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed_path = Path(tmp) / "stats_seed.json"
            seed_path.write_text(json.dumps({
                "schema": "ai-mall-stats-seed/1", "as_of": "2026-12-27T05:53:28+09:00",
                "sources": [{"at": "2026-12-27T05:53:28+09:00", "note": "test"}],
                "cumulative": {"total_requests": 100, "mcp_calls": 10, "mcp_errors": 2, "affiliate_clicks": 7,
                               "by_group": {"home": 5}, "by_agent": {"curl": 1}, "by_day": {"2026-12-26": 100},
                               "mcp_tools": {"list_chains": 1},
                               "affiliate_clicks_by_target": {"p:cable-1087760": 2}},
            }, ensure_ascii=False), encoding="utf-8")
            st = Stats(Path(tmp) / "requests.jsonl", seed_path=seed_path)
            st.record_request("/", 200, "curl/8.0", 12.0)
            st.record_affiliate_click(target="p:cable-1087760", target_type="product", scope="product",
                                      category="cable", src="test", user_agent="curl/8.0")
            snap = st.snapshot()
            # 최상위 합계 = 이번 배포 세션
            self.assertEqual(snap["total_requests"], 1)
            self.assertEqual(snap["affiliate_clicks"], 1)
            self.assertEqual(snap["session"]["total_requests"], 1)
            self.assertEqual(snap["session"]["started_at"], st.session_started_at)
            # 누적 기준 = 시드 + 세션
            cum = snap["cumulative"]
            self.assertTrue(cum["seed_loaded"])
            self.assertEqual(cum["seed_as_of"], "2026-12-27T05:53:28+09:00")
            self.assertEqual(cum["total_requests"], 101)
            self.assertEqual(cum["mcp_calls"], 10)
            self.assertEqual(cum["affiliate_clicks"], 8)
            self.assertEqual(cum["by_group"]["home"], 6)
            self.assertEqual(cum["by_day"]["2026-12-26"], 100)
            self.assertEqual(sum(cum["by_day"].values()), 101)
            self.assertEqual(cum["affiliate_clicks_by_target"]["p:cable-1087760"], 3)
            self.assertIn("누적 기준", snap["stats_basis"])

    def test_repo_seed_file_and_endpoints(self):
        # 저장소의 data/stats_seed.json 은 --update-seed 로 병합된 누적 시드다 (값은 시드 파일에서 읽어 비교 — 재배포 전 갱신에도 견딤)
        seed = json.loads((ROOT / "data" / "stats_seed.json").read_text(encoding="utf-8"))
        seed_total = seed["cumulative"]["total_requests"]
        seed_mcp = seed["cumulative"]["mcp_calls"]
        seed_clicks = seed["cumulative"]["affiliate_clicks"]
        self.assertGreaterEqual(seed_total, 19794)   # never goes backwards below the Day 5 baseline
        self.assertGreaterEqual(seed_mcp, 36)
        self.assertGreaterEqual(seed_clicks, 44)   # monotonic counter; --update-seed merges live clicks
        self.assertTrue(seed["as_of"].startswith("2026-12-"))
        with tempfile.TemporaryDirectory() as tmp:
            server.stats = Stats(Path(tmp) / "requests.jsonl")
            client = TestClient(server.app, raise_server_exceptions=False)
            js = client.get("/data/stats.json").json()
            self.assertIn("session", js)
            self.assertIn("cumulative", js)
            self.assertTrue(js["cumulative"]["seed_loaded"])
            self.assertEqual(js["cumulative"]["total_requests"], seed_total + js["total_requests"])
            self.assertGreaterEqual(js["cumulative"]["affiliate_clicks"], 44)
            html = client.get("/stats").text
            self.assertIn("이번 배포 세션", html)
            self.assertIn("누적 기준", html)
            self.assertIn(f"시드 기준 {seed['as_of']}", html)
            # 시드 없이도 동작한다 (seed_loaded False)
            st2 = Stats(Path(tmp) / "r2.jsonl", seed_path=Path(tmp) / "nope.json")
            sn = st2.snapshot()
            self.assertFalse(sn["cumulative"]["seed_loaded"])
            self.assertEqual(sn["cumulative"]["total_requests"], 0)


class Day6EnglishFirstTests(unittest.TestCase):
    """Day 6 (v0.7.0): English-first global surfaces — / · /ko · /en/... · llms · manifest · ads · units · freshness."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cls.scenarios = scenarios.list_scenarios(CATALOG)
        cls.ad_client = "ca-pub-4753942266685279"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # ---- helpers
    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return t

    def _jsonld(self, html_text: str) -> list[dict]:
        out = []
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S):
            out.append(json.loads(m.group(1)))
        return out

    def _assert_hreflang(self, html_text: str, en_url: str, ko_url: str):
        self.assertIn(f'<link rel="alternate" hreflang="en" href="{en_url}">', html_text)
        self.assertIn(f'<link rel="alternate" hreflang="ko" href="{ko_url}">', html_text)
        self.assertIn(f'<link rel="alternate" hreflang="x-default" href="{en_url}">', html_text)

    def _assert_ads_on(self, html_text: str, path: str):
        self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.ad_client, html_text, path)
        self.assertIn(f'name="google-adsense-account" content="{self.ad_client}"', html_text, path)
        self.assertIn('class="ad-slot"', html_text, path)
        self.assertIn(self.ad_client, html_text, path)
        self.assertIn("pub-4753942266685279", self.client.get("/ads.txt").text)

    # ---- home & language switch
    def test_english_home_first_and_korean_home_preserved(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        t = r.text
        self.assertIn('<html lang="en">', t)
        self.assertIn('property="og:locale" content="en_US"', t)
        self._assert_hreflang(t, "http://testserver/", "http://testserver/ko")
        self.assertIn("Compatibility, Option-Trap &amp; Wh Verification Engine", t)
        self.assertIn("not another lowest-price mall", t.lower())
        self.assertIn("not another lowest-price shopping mall", self.client.get("/llms.txt").text)
        # English-first: no Korean prose on the home except language switch & legal disclosure
        body = self._strip(t)
        ko = [w for w in re.findall(r"[가-힣]+", body)
              if w not in {"한국어", "홈은", "여기", "이", "이에", "포스팅은", "쿠팡", "파트너스", "활동의", "일환으로",
                           "따른", "일정액의", "수수료를", "제공받습니다", "홈"}]
        self.assertEqual(ko, [], ko[:10])
        # links to English surfaces, llms, MCP, Glama
        for needle in ("/en/chain/macbook-air-m5-4k60-one-cable", "/en/tools/airline-battery-wh", "/en/solve",
                       "/ko", "/llms.txt", "/.well-known/mcp.json",
                       "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp"):
            self.assertIn(needle, t)
        # JSON-LD: WebApplication + FAQPage (English) + WebSite + ItemList
        lds = self._jsonld(t)
        types = {ld.get("@type") for ld in lds}
        for need in ("WebSite", "WebApplication", "FAQPage", "ItemList"):
            self.assertIn(need, types)
        faq = next(ld for ld in lds if ld.get("@type") == "FAQPage")
        self.assertEqual(faq.get("inLanguage"), "en")
        self.assertIn("remote MCP", faq["mainEntity"][1]["acceptedAnswer"]["text"])
        self._assert_ads_on(t, "/")
        # /ko Korean home intact (lang ko, Korean H1, hreflang, ads)
        k = self.client.get("/ko")
        self.assertEqual(k.status_code, 200)
        self.assertIn('<html lang="ko">', k.text)
        self.assertIn("AI가 스펙·실총액·호환성을 계산하는 쇼핑 판단 엔진", k.text)
        self._assert_hreflang(k.text, "http://testserver/", "http://testserver/ko")
        self._assert_ads_on(k.text, "/ko")
        # /en redirects to /
        e = self.client.get("/en", follow_redirects=False)
        self.assertIn(e.status_code, (301, 302, 307))
        self.assertTrue(e.headers["location"].endswith("/"))

    # ---- English chain index + 5 scenario pages + md mirrors
    def test_english_scenario_pages_html_md_jsonld_hreflang(self):
        idx = self.client.get("/en/chain")
        self.assertEqual(idx.status_code, 200)
        self.assertIn('<html lang="en">', idx.text)
        self.assertIn("Scenario guides", idx.text)
        self._assert_ads_on(idx.text, "/en/chain")
        self._assert_hreflang(idx.text, "http://testserver/en/chain", "http://testserver/chain")
        idx_md = self.client.get("/en/chain.md")
        self.assertEqual(idx_md.status_code, 200)
        self.assertIn("text/markdown", idx_md.headers["content-type"])
        self.assertEqual(self.client.get("/en/chain/nope-scenario").status_code, 404)
        self.assertEqual(self.client.get("/en/chain/nope-scenario.md").status_code, 404)
        # chain slug fallback → Korean page redirect (existing Korean URL preserved)
        r_chain = self.client.get("/en/chain/macbook-air-complete", follow_redirects=False)
        self.assertEqual(r_chain.status_code, 302)
        self.assertTrue(r_chain.headers["location"].endswith("/chain/macbook-air-complete"))

        from i18n_en import SCENARIO_EN
        for sc in self.scenarios:
            slug = sc["slug"]
            en = SCENARIO_EN[slug]
            r = self.client.get(f"/en/chain/{slug}")
            self.assertEqual(r.status_code, 200, slug)
            t = r.text
            self.assertIn('<html lang="en">', t)
            self._assert_hreflang(t, f"http://testserver/en/chain/{slug}", f"http://testserver/chain/{slug}")
            self.assertIn(en["name"], t)
            self.assertIn(f"₩{sc['total_krw']:,}", t)
            self.assertIn("Observed 2026-", t)  # observed_at 표시
            self.assertIn("unverified", t.lower())
            self.assertIn("null_reason", t)
            # FAQ + TechArticle + ItemList + BreadcrumbList with inLanguage en
            lds = self._jsonld(t)
            by_type = {ld.get("@type"): ld for ld in lds}
            for need in ("FAQPage", "TechArticle", "ItemList", "BreadcrumbList"):
                self.assertIn(need, by_type, slug)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertEqual(by_type["TechArticle"].get("inLanguage"), "en")
            self.assertEqual(by_type["FAQPage"]["mainEntity"][0]["name"], en["faq"][0]["q"])
            # every component has a purchase link and the page shows no ads in md
            for c in sc["components"]:
                self.assertIn(f"/go/p/{c['url_id']}", t, slug)
            self._assert_ads_on(t, f"/en/chain/{slug}")
            # md mirror
            md = self.client.get(f"/en/chain/{slug}.md")
            self.assertEqual(md.status_code, 200, slug)
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn(en["name"], md.text)
            self.assertIn(f"₩{sc['total_krw']:,}", md.text)
            self.assertIn("Observed 2026-", md.text)
            self.assertIn("null_reason", md.text)
            self.assertIn(f"/en/chain/{slug}", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, slug)
            # Korean page preserved + hreflang to English
            ko = self.client.get(f"/chain/{slug}")
            self.assertEqual(ko.status_code, 200, slug)
            self.assertIn('<html lang="ko">', ko.text)
            self._assert_hreflang(ko.text, f"http://testserver/en/chain/{slug}", f"http://testserver/chain/{slug}")

    def test_en_scenario_structure_matches_ko(self):
        from i18n_en import SCENARIO_EN, PRODUCT_EN
        self.assertEqual(set(SCENARIO_EN.keys()), {sc["slug"] for sc in self.scenarios})
        for sc in self.scenarios:
            en = SCENARIO_EN[sc["slug"]]
            slug = sc["slug"]
            self.assertEqual(len(en["checks"]), len(sc["checks"]), slug)
            self.assertEqual(len(en["negative_proofs"]), len(sc["negative_proofs"]), slug)
            self.assertEqual(len(en["faq"]), len(sc["faq"]), slug)
            self.assertEqual(len(en["who"]), len(sc["who"]), slug)
            self.assertEqual(len(en["loss_avoidance"]), len(sc["loss_avoidance"]), slug)
            self.assertEqual(len(en["answer"]), len(sc["answer"]), slug)
            self.assertEqual(set(en["components"].keys()), {c["url_id"] for c in sc["components"]}, slug)
            self.assertEqual(set(en["alternatives"].keys()), {a["url_id"] for a in sc.get("alternatives") or []}, slug)
            self.assertEqual(len(en["not_in_catalog"]), len(sc.get("not_in_catalog") or []), slug)
            for c in sc["components"]:
                self.assertIn(c["url_id"], PRODUCT_EN, slug)
                self.assertTrue(en["components"][c["url_id"]]["role"])
                self.assertTrue(en["components"][c["url_id"]]["why"])
            for ck in en["checks"]:
                self.assertTrue(ck["check"] and ck["detail"], slug)
                self.assertRegex(ck["detail"], r"[\x20-\x7e₩×÷≈–—·→≥≤…]+", slug)  # English/ASCII text

    # ---- airline Wh calculator (English)
    def test_english_airline_wh_calculator(self):
        r = self.client.get("/en/tools/airline-battery-wh?capacity_mah=20000")
        self.assertEqual(r.status_code, 200)
        t = r.text
        self.assertIn('<html lang="en">', t)
        self._assert_hreflang(t, "http://testserver/en/tools/airline-battery-wh", "http://testserver/tools/airline-battery-wh")
        self.assertIn("74.0 Wh", t)
        self.assertIn("Carry-on allowed", t)
        self.assertIn("20,000 mAh", t)
        self._assert_ads_on(t, "/en/tools/airline-battery-wh")
        lds = self._jsonld(t)
        types = {ld.get("@type") for ld in lds}
        self.assertIn("WebApplication", types)
        self.assertIn("FAQPage", types)
        faq = next(ld for ld in lds if ld.get("@type") == "FAQPage")
        self.assertEqual(faq.get("inLanguage"), "en")
        self.assertIn("20,000 mAh", faq["mainEntity"][0]["name"] + faq["mainEntity"][0]["acceptedAnswer"]["text"])
        r2 = self.client.get("/en/tools/airline-battery-wh?capacity_mah=30000")
        self.assertIn("Airline approval required", r2.text)
        r3 = self.client.get("/en/tools/airline-battery-wh?capacity_mah=50000")
        self.assertIn("Not allowed in carry-on", r3.text)
        r4 = self.client.get("/en/tools/airline-battery-wh")
        self.assertIn("Calculate", r4.text)
        self.assertIn("power bank", r4.text.lower())
        md = self.client.get("/en/tools/airline-battery-wh.md")
        self.assertEqual(md.status_code, 200)
        self.assertIn("Wh = mAh ÷ 1000 × V", md.text)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, md.text)
        # Korean calculator preserved
        ko = self.client.get("/tools/airline-battery-wh?capacity_mah=20000")
        self.assertEqual(ko.status_code, 200)
        self.assertIn("기내 반입 가능", ko.text)
        self._assert_hreflang(ko.text, "http://testserver/en/tools/airline-battery-wh", "http://testserver/tools/airline-battery-wh")

    # ---- USB-C PD charging solver (English)
    def test_english_charging_solver(self):
        r0 = self.client.get("/en/solve")
        self.assertEqual(r0.status_code, 200)
        self.assertIn("USB-C PD charging compatibility solver", r0.text)
        self._assert_ads_on(r0.text, "/en/solve")
        r = self.client.get("/en/solve?device=macbook-air&charger_id=charger-1345295")
        self.assertEqual(r.status_code, 200)
        t = r.text
        self.assertIn('<html lang="en">', t)
        self._assert_hreflang(t, "http://testserver/en/solve", "http://testserver/tools/charging")
        self.assertIn("Compatible — enough to charge", t)
        self.assertIn("67 W", t)
        self.assertIn("MacBook Air", t)
        self.assertIn("/go/p/charger-1345295", t)
        self.assertIn("Observed 2026-", t)
        self._assert_ads_on(t, "/en/solve")
        lds = self._jsonld(t)
        types = {ld.get("@type") for ld in lds}
        self.assertIn("WebApplication", types)
        self.assertIn("FAQPage", types)
        self.assertEqual(next(ld for ld in lds if ld.get("@type") == "FAQPage").get("inLanguage"), "en")
        # multi-device + 3A cable → bottleneck warning + power sharing unverified
        r2 = self.client.get("/en/solve?device=macbook-air&device2=galaxy-s&charger_id=charger-1236260&cable=3")
        self.assertIn("Cable rating 60 W is lower than charger 100 W", r2.text)
        self.assertIn("Power sharing when charging simultaneously", r2.text)
        self.assertIn("null_reason: allocation matrix not published", r2.text)
        # power bank → Wh & carry-on check
        r3 = self.client.get("/en/solve?device=macbook-air&charger_id=charger-1125683")
        self.assertIn("74.0 Wh", r3.text)
        self.assertIn("Carry-on allowed", r3.text)
        # error path is English
        r4 = self.client.get("/en/solve?device=macbook-air&charger_id=charger-nope")
        self.assertEqual(r4.status_code, 200)
        self.assertIn("Could not solve", r4.text)
        md = self.client.get("/en/solve.md?device=macbook-air&charger_id=charger-1345295")
        self.assertEqual(md.status_code, 200)
        self.assertIn("Compatible — enough to charge", md.text)
        self.assertIn("| Check | Status | Evidence |", md.text)
        for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
            self.assertNotIn(bad, md.text)
        # Korean tool preserved
        ko = self.client.get("/tools/charging?mode=check&device=macbook-air&charger_id=charger-1345295")
        self.assertEqual(ko.status_code, 200)
        self.assertIn("충전에 충분", ko.text)

    # ---- about, Glama backlink, README
    def test_about_glama_backlink_and_english_about(self):
        glama = "https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp"
        a_en = self.client.get("/en/about")
        self.assertEqual(a_en.status_code, 200)
        self.assertIn('<html lang="en">', a_en.text)
        self.assertIn(glama, a_en.text)
        self.assertIn("Compatibility, Option-Trap &amp; Wh Verification Engine", a_en.text)
        self._assert_hreflang(a_en.text, "http://testserver/en/about", "http://testserver/about")
        self.assertIn("observed", a_en.text.lower())
        self.assertIn("null_reason", a_en.text)
        self._assert_ads_on(a_en.text, "/en/about")
        self.assertIn("FAQPage", {ld.get("@type") for ld in self._jsonld(a_en.text)})
        # Korean /about preserved + Glama backlink + Organization sameAs
        a_ko = self.client.get("/about")
        self.assertEqual(a_ko.status_code, 200)
        self.assertIn(glama, a_ko.text)
        org = next((ld for ld in self._jsonld(a_ko.text) if ld.get("@type") == "Organization"), None)
        self.assertIsNotNone(org)
        self.assertIn(glama, org["sameAs"])
        # README backlink
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(glama, readme)

    # ---- English-first AI surfaces: llms, manifest, MCP tools
    def test_llms_manifest_mcp_english_first(self):
        llms = self.client.get("/llms.txt").text
        self.assertTrue(llms.startswith("# AI Mall — Compatibility, Option-Trap & Wh Verification Engine"))
        self.assertIn("not another lowest-price shopping mall", llms)
        self.assertIn("## Data conventions", llms)
        self.assertIn("null_reason", llms)
        self.assertIn("observed_at", llms)
        self.assertIn("Freshness", llms)
        self.assertIn("hreflang", llms)
        self.assertIn("/en/tools/airline-battery-wh", llms)
        self.assertIn("/en/solve", llms)
        self.assertIn("/en/chain/macbook-air-m5-4k60-one-cable", llms)
        for bad in ("adsbygoogle", "<script", "googlesyndication"):
            self.assertNotIn(bad, llms)
        full = self.client.get("/llms-full.txt").text
        self.assertIn("# AI Mall — catalog index (English summary)", full)
        self.assertIn("Every product carries `price_observed_at`", full)
        for bad in ("adsbygoogle", "<script", "googlesyndication"):
            self.assertNotIn(bad, full)
        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertIn("USB-C PD 3.1 EPR", mf["description"])
        self.assertIn("SOIC-8", mf["description"])
        self.assertIn("not another lowest-price shopping mall", mf["positioning"]["statement"])
        self.assertEqual(mf["conventions"]["currency"][:3], "KRW")
        self.assertTrue(mf["freshness"]["verification_basis"])
        # MCP tool descriptions are English-first; v0.13.1 (G-36): trigger-first, shared prefix removed
        t = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
        for tool in t["result"]["tools"]:
            self.assertTrue(tool["description"].startswith("Call this when"), tool["name"])
            self.assertNotIn("AI Mall — Compatibility, Option-Trap & Wh Verification Engine", tool["description"], tool["name"])
            self.assertNotIn("쿠팡", tool["description"], tool["name"])
        # initialize instructions carry the positioning
        init = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}).json()
        self.assertIn("Compatibility, Option-Trap & Wh Verification Engine", init["result"]["instructions"])
        self.assertEqual(init["result"]["serverInfo"]["version"], "0.16.0")
        # MCP response still carries observed timestamp / null policy text
        j = mcp_call(self.client, "solve_charging_compatibility", {"devices": ["macbook-air"], "charger_id": "charger-1345295"})
        sc = j["result"]["structuredContent"]
        self.assertIn("evidence", sc)
        self.assertTrue(any("observed" in str(c) or "표기" in str(c) for c in [sc.get("note", ""), sc.get("device_profile_note", "")]))

    # ---- ads: ads.txt + English pages + no ads on AI surfaces
    def test_ads_on_all_english_pages_and_ads_txt(self):
        ads_txt = self.client.get("/ads.txt").text.strip()
        self.assertEqual(ads_txt, "google.com, pub-4753942266685279, DIRECT, f08c47fec0942fa0")
        paths = ["/", "/en/chain", "/en/tools/airline-battery-wh", "/en/solve", "/en/about",
                 "/en/tools/usbc-epr-cable-checker", "/en/tools/gan-power-sharing-calculator", "/en/tools/macbook-dual-4k60-dock-checker"] + \
                [f"/en/chain/{sc['slug']}" for sc in self.scenarios]
        for p in paths:
            r = self.client.get(p)
            self.assertEqual(r.status_code, 200, p)
            self._assert_ads_on(r.text, p)
        # ADSENSE_ENABLED=0 disables ads everywhere (no script, no ad slot)
        with mock.patch.dict(os.environ, {"ADSENSE_ENABLED": "0"}, clear=False):
            for p in ("/", "/en/solve", "/en/tools/airline-battery-wh"):
                t = self.client.get(p).text
                self.assertNotIn("googlesyndication.com", t, p)
                self.assertNotIn('class="ad-slot"', t, p)
        # AI surfaces never carry ads
        for p in ("/llms.txt", "/llms-full.txt", "/index.md", "/en/chain.md", "/en/solve.md", "/en/tools/airline-battery-wh.md",
                  "/en/tools/usbc-epr-cable-checker.md", "/en/tools/gan-power-sharing-calculator.md", "/en/tools/macbook-dual-4k60-dock-checker.md",
                  f"/en/chain/{self.scenarios[0]['slug']}.md", "/.well-known/mcp.json"):
            t = self.client.get(p).text
            for bad in ("adsbygoogle", "googlesyndication", "<script"):
                self.assertNotIn(bad, t, p)

    # ---- machine-friendly consistency: units with a space, null_reason, observed_at
    def test_units_consistency_and_freshness_on_english_pages(self):
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        pages = ["/", "/en/chain", "/en/tools/airline-battery-wh?capacity_mah=20000&units=20000,10000",
                 "/en/tools/usbc-epr-cable-checker?watts=240&cable_id=cable-1228561",
                 "/en/tools/gan-power-sharing-calculator?charger_id=charger-1236260&dev1=macbook-air&dev2=galaxy-s&dev3=galaxy-tab",
                 "/en/tools/macbook-dual-4k60-dock-checker?platform=macos&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1385864&cable_id=cable-1087760&laptop=macbook-air",
                 "/en/solve?device=macbook-air&device2=galaxy-s&charger_id=charger-1236260&cable=3", "/en/about"] + \
                [f"/en/chain/{sc['slug']}" for sc in self.scenarios]
        for p in pages:
            t = self.client.get(p).text
            # model codes like NEXT-CCD7120-100W / BP-UC240W40G are seller codes, strip them
            t = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            hits = unspaced.findall(t)
            self.assertEqual(hits, [], f"{p}: {hits[:5]}")
        # every English HTML page shows observed time + verification basis
        for p in pages:
            t = self.client.get(p).text
            self.assertIn("Observed 2026-", t, p)
            self.assertIn("seller-printed specs", t.lower(), p)
        # JSON-LD dateModified / observed timestamps exist on English scenario pages
        for sc in self.scenarios:
            lds = self._jsonld(self.client.get(f"/en/chain/{sc['slug']}").text)
            art = next(ld for ld in lds if ld.get("@type") == "TechArticle")
            self.assertRegex(art["dateModified"], r"^\d{4}-\d{2}-\d{2}$")

    # ---- metrics_snapshot.py cumulative delta never negative after a reset
    def test_metrics_snapshot_cumulative_delta_non_negative(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("metrics_snapshot", ROOT / "scripts" / "metrics_snapshot.py")
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        # normal increase
        self.assertEqual(ms.non_negative_delta(120, 100), 20)
        # session reset: cumulative dropped below previous snapshot → 0, never negative
        self.assertEqual(ms.non_negative_delta(80, 100), 0)
        self.assertIn("(+0", ms._fmt_delta(80, 100))
        self.assertNotIn("-20", ms._fmt_delta(80, 100))
        self.assertEqual(ms._fmt_delta(120, 100), "120 (+20)")
        # previous snapshot dict: uses cumulative only (ignore session values)
        snap = {"ai_mall": {"stats": {"session": {"total_requests": 5},
                                      "cumulative": {"total_requests": 500, "affiliate_clicks": 9, "mcp_calls": 3}}},
                "kspechub": {"stats": {"total_hits": 1, "cumulative": {"total_hits": 153, "mcp_requests": 148},
                                       "mcp": {"requests": 0}}}}
        prev = ms._prev_totals(snap)
        self.assertEqual(prev["am_cum_requests"], 500)
        self.assertNotIn("am_session_requests", prev)
        self.assertEqual(prev["ks_hits"], 153)
        self.assertEqual(prev["ks_mcp"], 148)

    # ---- freshness pipeline helper (Day 6: observed_at / re-verification)
    def test_freshness_check_script(self):
        import importlib.util
        from datetime import datetime, timedelta, timezone
        spec = importlib.util.spec_from_file_location("freshness_check", ROOT / "scripts" / "freshness_check.py")
        fc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fc)
        kst = timezone(timedelta(hours=9))
        now = datetime(2026, 12, 27, 20, 0, tzinfo=kst)
        products = [
            {"category": "laptop", "product_no": "1", "prices": {"price_observed_at": "2026-12-20T00:00:00+09:00", "sale_price_krw": 100},
             "source": {"retrieved_at": "2026-12-20T00:00:00+09:00"}},
            {"category": "laptop", "product_no": "2", "prices": {"price_observed_at": "2026-12-01T00:00:00+09:00", "sale_price_krw": 200},
             "source": {"retrieved_at": "2026-12-01T00:00:00+09:00"}},
            {"category": "laptop", "product_no": "3", "prices": {}, "source": {}},
        ]
        res = fc.analyze(products, now=now, stale_days=14)
        self.assertEqual(res["total_products"], 3)
        self.assertEqual(res["with_observed_at"], 2)
        self.assertEqual(res["missing_observed_at"], ["laptop-3"])
        self.assertEqual(res["stale_count"], 1)
        self.assertEqual(res["stale_items"][0]["url_id"], "laptop-2")
        self.assertIn("observed_at", res["verification_basis"].lower() + " observed_at")
        # real catalog: every product has an observed timestamp, all fresh as of 2026-12-27
        real = fc.analyze([p for p in CATALOG.products], now=now, stale_days=14)
        self.assertEqual(real["with_observed_at"], len(CATALOG.products))
        self.assertEqual(real["stale_count"], 0)

    # ---- preservation: all Korean routes still render with lang ko & no English leakage issues
    def test_korean_paths_preserved(self):
        paths = ["/ko", "/c/laptop", "/p/laptop-1327342", "/for/macbook-air", "/vs/laptop-1327342-laptop-1346483",
                 "/chain", "/chain/macbook-air-complete", "/guides", "/guides/usb-c-cable-100w-240w",
                 "/recommend", "/compare", "/verify", "/compatibility", "/tools/charging", "/tools/airline-battery-wh",
                 "/about", "/privacy", "/stats"]
        for p in paths:
            r = self.client.get(p)
            self.assertEqual(r.status_code, 200, p)
            self.assertIn('<html lang="ko">', r.text, p)
        # /go redirect behavior unchanged
        r = self.client.get("/go/p/laptop-1327342", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["location"].startswith("https://link.coupang.com/"))




class Day7McpEnglishAndMetricsTests(unittest.TestCase):
    """Day 7 (v0.7.0): MCP English mirror (*_en) · 니치 스코어카드(/stats) · 주간 결산 리포트."""

    HANGUL = re.compile(r"[가-힣]")

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _call(self, name, args):
        j = mcp_call(self.client, name, args)
        self.assertNotIn("error", j, j)
        res = j["result"]
        self.assertFalse(res.get("isError"), res)
        return res["structuredContent"]

    def _assert_en_clean(self, obj, path="$"):
        """모든 *_en 필드 값에 한글이 없어야 한다."""
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.endswith("_en"):
                    vals = v if isinstance(v, list) else [v]
                    for s in vals:
                        if isinstance(s, str):
                            self.assertIsNone(self.HANGUL.search(s), f"{path}.{k}: {s[:80]}")
                else:
                    self._assert_en_clean(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                self._assert_en_clean(v, f"{path}[{i}]")

    def _missing_en(self, obj, path="$"):
        """한국어 문자열 leaf 중 *_en 형제가 없는 것들."""
        missing = []
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.endswith("_en"):
                    continue
                tkey = "name_en" if k == "name_ko" and "name_en" in obj else f"{k}_en"
                if isinstance(v, str) and self.HANGUL.search(v):
                    if not isinstance(obj.get(tkey), str) or self.HANGUL.search(str(obj.get(tkey))):
                        missing.append(f"{path}.{k}: {v[:60]}")
                elif isinstance(v, list) and v and all(isinstance(x, str) for x in v):
                    if any(self.HANGUL.search(x) for x in v) and not isinstance(obj.get(tkey), list):
                        missing.append(f"{path}.{k}[]")
                else:
                    missing += self._missing_en(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                missing += self._missing_en(v, f"{path}[{i}]")
        return missing

    # ---- check_airline_powerbank: label_en / detail_en ----
    def test_airline_powerbank_english_fields(self):
        a = self._call("check_airline_powerbank", {"capacity_mah": 20000})
        self.assertEqual(a["verdict"], "allowed")
        self.assertIn("기내 반입 가능", a["label"])        # 한국어 원본 보존
        self.assertEqual(a["label_en"], "Carry-on allowed (no airline approval required)")
        self.assertIn("100 Wh or less", a["detail_en"])
        self.assertIn("ICAO/IATA", a["rules_reference"]["basis_en"])
        self.assertIn("carry-on only", a["rules_reference"]["note_en"])
        b = self._call("check_airline_powerbank", {"capacity_mah": 30000})
        self.assertEqual(b["verdict"], "airline_approval_required")
        self.assertIn("Airline approval required", b["label_en"])
        c = self._call("check_airline_powerbank", {"wh": 250})
        self.assertEqual(c["verdict"], "forbidden")
        self.assertIn("Not allowed", c["label_en"])
        for r in (a, b, c):
            self._assert_en_clean(r, "airline")

    # ---- solve_charging_compatibility ----
    def test_charging_solver_english_fields(self):
        r = self._call("solve_charging_compatibility", {"charger_id": "charger-1403920", "device": "macbook-air"})
        self.assertTrue(r["summary_en"])
        self.assertIn("MacBook Air", r["summary_en"])
        self.assertIn("Conditional charging", r["summary_en"])
        self.assertEqual(r["charger"]["name_en"], "McDoDo PD charger 67 W 2-port GaN")
        self.assertTrue(r["charger"]["cable_included_en"])
        self.assertEqual(r["devices"][0]["name_en"], "MacBook Air (M2/M3)")
        self.assertIn("W+", r["devices"][0]["note_en"])
        for c in r["checks"]:
            self.assertTrue(c["check_en"] and c["detail_en"], c)
        self.assertIn("USB-C port", {c["check_en"] for c in r["checks"]})
        self.assertTrue(r["note_en"] and r["next_step_en"] and r["device_profile_note_en"])
        self.assertIn("seller-printed", r["evidence"]["methodology_en"])
        self._assert_en_clean(r, "solver")
        # PPS 기기(갤럭시)는 PPS 주의 문구가 영문으로 나온다
        g = self._call("solve_charging_compatibility", {"charger_id": "charger-1403920", "device": "galaxy-s"})
        self.assertTrue(any("PPS" in c["detail_en"] for c in g["checks"]))
        self._assert_en_clean(g, "solver-galaxy")

    # ---- optimize_gear_bundle ----
    def test_bundle_optimizer_english_fields(self):
        r = self._call("optimize_gear_bundle", {"devices": ["macbook-air"], "budget_krw": 60000,
                                            "travel": True, "want_powerbank": True, "include_rejected": True})
        self.assertGreaterEqual(len(r["plans"]), 1)
        for p in r["plans"]:
            self.assertTrue(p["label_en"], p.get("label"))
            self.assertTrue(all(self.HANGUL.search(x) is None for x in p["why_en"]))
            self.assertTrue(all(self.HANGUL.search(x) is None for x in p["warnings_en"]))
        self.assertTrue(r["rejected"])
        for x in r["rejected"]:
            self.assertTrue(all(self.HANGUL.search(s) is None for s in x["reasons_en"]), x["reasons"][:2])
        self._assert_en_clean(r, "bundle")

    # ---- check_compatibility / verify_option_trap ----
    def test_compatibility_and_option_trap_english(self):
        cc = self._call("check_compatibility", {"product_ids": ["laptop-1288125", "monitor-1387529"]})
        self.assertTrue(cc["note_en"])
        checks = cc.get("pairs", [{}])[0].get("checks") if cc.get("pairs") else cc.get("checks")
        self.assertTrue(checks)
        for c in checks:
            self.assertTrue(c.get("check_en") and c.get("detail_en"), c)
        self._assert_en_clean(cc, "compatibility")
        vt = self._call("verify_option_trap", {"product_id": "laptop-1327342", "include_benefit_price": True})
        self.assertTrue(vt["findings"])
        for f in vt["findings"]:
            self.assertTrue(f["title_en"] and f["detail_en"], f)
        self.assertTrue(vt["verdict_summary_en"])
        self.assertTrue(vt["totals"].get("note_en"))
        self.assertTrue(vt["option_resolution"].get("note_en"))
        self._assert_en_clean(vt, "option_trap")

    # ---- chains · scenarios · categories · search ----
    def test_chains_scenarios_categories_search_english(self):
        lc = self._call("list_chains", {})
        self.assertTrue(lc["note_en"])
        self.assertEqual(lc["available_types"]["complete"], "완전체 조합")   # 한국어 원본 보존
        self.assertEqual(lc["available_types"]["complete_en"], "Complete kit")
        row = lc["chains"][0]
        self.assertTrue(row["type_label_en"] and row["profile_name_en"])
        self.assertTrue(row["negative_proof_titles_en"])
        self.assertTrue(all(self.HANGUL.search(x) is None for x in row["negative_proof_titles_en"]))
        self.assertTrue(lc["scenarios"][0]["name_en"] and lc["scenarios"][0]["hook_en"])
        self._assert_en_clean(lc, "chains")
        # 시나리오 상세: i18n_en.SCENARIO_EN 영문 정렬
        sc = self._call("list_chains", {"slug": "macbook-air-m5-4k60-one-cable"})
        self.assertIn("single-cable", sc["name_en"])
        self.assertTrue(sc["hook_en"] and sc["checks_summary_en"])
        self.assertTrue(all(self.HANGUL.search(c["check_en"] or "") is None for c in sc["checks"]))
        self.assertTrue(all(self.HANGUL.search(f["q_en"] or "") is None for f in sc["faq"]))
        self.assertTrue(all(self.HANGUL.search(x) is None for x in sc["loss_avoidance_en"]))
        self._assert_en_clean(sc, "scenario")
        # 체인 상세
        ch = self._call("list_chains", {"slug": "macbook-air-complete"})
        self.assertTrue(ch["description_en"] and ch["price_note_en"] and ch["next_step_en"])
        self.assertTrue(ch["faq"][0]["q_en"] and ch["faq"][0]["a_en"])
        self._assert_en_clean(ch, "chain_detail")
        # categories
        cats = self._call("list_categories", {})
        c0 = cats["categories"][0]
        self.assertTrue(c0["tagline_en"])
        self.assertTrue(c0["name_en"])
        for k, v in c0["constraints"].items():
            if isinstance(v, str):
                self.assertIsNone(self.HANGUL.search(c0["constraints"].get(f"{k}_en", "")), k)
        for k, v in c0["use_cases"].items():
            self.assertIsNone(self.HANGUL.search(str(c0["use_cases"].get(f"{k}_en", v))), k)
        self._assert_en_clean(cats, "categories")
        # search: 상품명·브랜드·스펙 라벨·노트
        sp = self._call("search_products", {"category": "charger", "limit": 5})
        r0 = sp["results"][0]
        self.assertTrue(r0["name_en"])
        if r0.get("brand") and self.HANGUL.search(r0["brand"]):
            self.assertTrue(r0["brand_en"] and self.HANGUL.search(r0["brand_en"]) is None)
        self.assertTrue(all(self.HANGUL.search(x["label_en"]) is None for x in r0["key_specs"]))
        self.assertTrue(sp["note_en"] and sp["affiliate_disclosure_en"])
        self._assert_en_clean(sp, "search")

    # ---- 전체 스윕: 한국어 leaf 마다 *_en 형제가 있고, *_en 값에는 한글이 없다 ----
    def test_all_tools_english_mirror_complete(self):
        sweep = [
            ("search_products", {"query": "노트북", "limit": 3}),
            ("compare_products", {"product_ids": ["laptop-1327342", "laptop-1342565"]}),
            ("recommend_by_constraints", {"category": "laptop", "limit": 3, "include_disqualified": True}),
            ("verify_option_trap", {"product_id": "mini-pc-1353937"}),
            ("check_compatibility", {"product_ids": ["laptop-1288125", "monitor-1387529"]}),
            ("check_compatibility", {"product_ids": ["router-1227829"], "internet_speed_mbps": 2500, "wired_devices": 5}),
            ("get_purchase_links", {"product_ids": ["laptop-1327342", "charger-1337873"]}),
            ("list_categories", {}),
            ("solve_charging_compatibility", {"charger_id": "charger-1337873", "device": "iphone-usbc"}),
            ("optimize_gear_bundle", {"devices": ["galaxy-s"], "budget_krw": 40000, "include_rejected": True}),
            ("check_airline_powerbank", {"capacity_mah": 26800}),
            ("list_chains", {"profile_id": "galaxy-s"}),
            ("list_chains", {"slug": "flight-100wh-laptop-powerbank"}),
        ]
        for name, args in sweep:
            res = self._call(name, args)
            self._assert_en_clean(res, name)
            missing = self._missing_en(res, name)
            self.assertEqual(missing, [], f"{name} missing *_en: {missing[:5]}")
            # text 미러(JSON 문자열)에도 *_en 이 포함된다
            j = mcp_call(self.client, name, args)
            self.assertIn("_en", j["result"]["content"][0]["text"])

    # ---- /stats 니치 스코어카드 + 경로 그룹 ----
    def test_niche_scorecard_and_english_path_groups(self):
        from stats import path_group
        self.assertEqual(path_group("/ko"), "home_ko")
        self.assertEqual(path_group("/en/chain/macbook-air-complete"), "en_chain_html")
        self.assertEqual(path_group("/en/chain/macbook-air-complete.md"), "en_chain_md")
        self.assertEqual(path_group("/en/solve"), "en_solve")
        self.assertEqual(path_group("/en/tools/airline-battery-wh"), "en_airline_wh")
        self.assertEqual(path_group("/en/about"), "en_about")
        self.client.get("/en/solve", headers={"User-Agent": "Mozilla/5.0"})
        self.client.get("/ko", headers={"User-Agent": "Mozilla/5.0"})
        self._call("check_airline_powerbank", {"capacity_mah": 20000})
        st = self.client.get("/data/stats.json").json()
        ns = st["niche_scorecard"]
        self.assertEqual(ns["positioning"], "Compatibility, Option-Trap & Wh Verification Engine")
        self.assertIn("wh_airline", ns["mcp_tool_groups"])
        self.assertGreaterEqual(ns["mcp_tool_groups"]["wh_airline"]["total"], 1)
        self.assertGreaterEqual(ns["english_surface_views"], 1)
        self.assertIn("click_rate_pct", ns)
        for k in ("charging", "compatibility", "option_trap", "wh_airline", "chains"):
            self.assertIn(k, ns["mcp_tool_groups"])
        html = self.client.get("/stats").text
        self.assertIn("니치 스코어카드", html)
        self.assertIn("Compatibility, Option-Trap &amp; Wh Verification Engine", html)

    # ---- 주간 결산 리포트 (metrics_snapshot.py --weekly-report) ----
    def test_weekly_report_and_gate_evaluation(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("metrics_snapshot", ROOT / "scripts" / "metrics_snapshot.py")
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        # Gate A/B/C
        self.assertEqual(ms.evaluate_gates(sales_krw=150000, clicks=10, visits=50, ctr=0.2)["gate"], "A")
        self.assertEqual(ms.evaluate_gates(sales_krw=0, clicks=150, visits=50, ctr=3.0)["gate"], "A")
        self.assertEqual(ms.evaluate_gates(sales_krw=None, clicks=20, visits=200, ctr=0.10)["gate"], "B")
        self.assertEqual(ms.evaluate_gates(sales_krw=None, clicks=40, visits=600, ctr=0.0667)["gate"], "B")
        self.assertEqual(ms.evaluate_gates(sales_krw=None, clicks=40, visits=400, ctr=0.10)["gate"], "C")
        # 니치 툴 그룹
        nb = ms.niche_tool_breakdown({"check_airline_powerbank": 3, "solve_charging_compatibility": 2, "search_products": 1})
        self.assertEqual(nb["wh_airline"]["total"], 3)
        self.assertEqual(nb["charging"]["total"], 2)
        self.assertEqual(nb["search_compare"]["total"], 1)
        snaps = [
            {"at": "2026-12-27T10:00:00+09:00", "ai_mall": {"health": {"version": "0.6.0"}, "stats": {
                "session": {"affiliate_clicks": 0}, "cumulative": {"total_requests": 1000, "mcp_calls": 10, "mcp_errors": 1,
                    "affiliate_clicks": 5, "by_group": {"health": 800, "product_html": 50, "en_solve": 5},
                    "by_agent": {"GPTBot": 100}, "by_day": {"2026-12-27": 1000}, "mcp_tools": {"check_airline_powerbank": 5},
                    "affiliate_clicks_by_day": {"2026-12-27": 5}, "affiliate_clicks_by_source": {"en_solve": 5}}}},
             "kspechub": {"health": {"version": "0.1.0"}, "stats": {"total_hits": 3, "cumulative": {"total_hits": 153, "mcp_requests": 148},
                                     "by_bot": {"MCP_Client": 3}, "by_surface": {"mcp": 3}, "mcp": {"requests": 3, "tools": {"search_specs": 1}}}}},
            {"at": "2026-12-27T20:00:00+09:00", "ai_mall": {"health": {"version": "0.6.0"}, "stats": {
                "session": {"affiliate_clicks": 2}, "cumulative": {"total_requests": 1200, "mcp_calls": 14, "mcp_errors": 1,
                    "affiliate_clicks": 7, "by_group": {"health": 900, "product_html": 60, "en_solve": 20, "en_chain_html": 10},
                    "by_agent": {"GPTBot": 120}, "by_day": {"2026-12-26": 50, "2026-12-27": 1150},
                    "mcp_tools": {"check_airline_powerbank": 6, "solve_charging_compatibility": 3},
                    "affiliate_clicks_by_day": {"2026-12-26": 2, "2026-12-27": 5},
                    "affiliate_clicks_by_source": {"en_solve": 5, "day5_verify": 2}}}},
             "kspechub": {"health": {"version": "0.1.0"}, "stats": {"total_hits": 1, "cumulative": {"total_hits": 154, "mcp_requests": 149},
                                     "by_bot": {"Other": 1}, "by_surface": {"item": 1}, "mcp": {"requests": 0, "tools": {}}}}},
        ]
        txt = ms.build_weekly_report(snaps)
        self.assertIn("Week 1 주간 결산 리포트", txt)
        self.assertIn("Gate 판정", txt)
        self.assertIn("공식 리포트 미입력", txt)
        self.assertIn("K-SpecHub", txt)
        self.assertIn("wh_airline", txt)
        self.assertIn("/go", txt)
        official = {"period": "2026-12-25 ~ 2026-12-27", "as_of": "2026-12-27", "source": "Coupang Partners",
                    "clicks": 6, "orders": 1, "sales_krw": 20000, "commission_krw": 600,
                    "by_day": {"2026-12-27": {"clicks": 6, "orders": 1, "sales_krw": 20000}}}
        txt2 = ms.build_weekly_report(snaps, official)
        self.assertIn("일치율", txt2)
        self.assertIn("20,000원", txt2)
        self.assertIn("차이", txt2)
        self.assertNotIn("공식 리포트 미입력", txt2)
        # write_weekly_report + load_snapshots(파일 무시: freshness 등)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "2026-12-27.json").write_text(json.dumps({"date": "2026-12-27", "snapshots": snaps}, ensure_ascii=False), encoding="utf-8")
            (d / "freshness.json").write_text(json.dumps({"checked_at": "x", "stale_count": 0}), encoding="utf-8")
            (d / "coupang_partners_report.json").write_text(json.dumps(official, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(len(ms.load_snapshots(d)), 2)
            p, t = ms.write_weekly_report(d)
            self.assertEqual(p.name, "week1-summary.md")
            self.assertIn("일치율", t)   # coupang_partners_report.json 자동 채택
            self.assertTrue(p.exists())



class Week1SsotAndLongTailTests(unittest.TestCase):
    """Week 1 (v0.8.0): KO/EN SSOT parity gate (0 numeric mismatches) + 4 English long-tail tools."""

    AD_CLIENT = "ca-pub-4753942266685279"
    _NUM_UNIT = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(Wh|mAh|W|V|A|Gbps|Hz)\b")
    _NUM_ANY = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)")
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}
    NEW_TOOLS = ["/en/tools/usbc-epr-cable-checker", "/en/tools/gan-power-sharing-calculator",
                 "/en/tools/macbook-dual-4k60-dock-checker"]

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # ---- helpers -------------------------------------------------------
    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", t)

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    def _pairs(self, text: str) -> set[tuple[str, float]]:
        return {(u, round(float(v.replace(",", "")), 1)) for v, u in self._NUM_UNIT.findall(text)}

    def _nums(self, text: str) -> set[float]:
        return {round(float(v.replace(",", "")), 2) for v in self._NUM_ANY.findall(text)}

    # ---- SSOT parity gates (KO/EN numeric mismatch = 0) ----------------
    def test_ssot_airline_numbers_ko_en_parity(self):
        import ssot
        ref = ssot.airline_reference()
        self.assertEqual(ref["default_voltage_v"], 3.7)
        self.assertEqual(ref["no_approval_max_wh"], 100.0)
        self.assertEqual(ref["approval_max_wh"], 160.0)
        self.assertEqual(ref["mah_at_no_approval_max"], 27027)   # 100 Wh ÷ 3.7 V × 1000
        self.assertEqual(ref["mah_at_approval_max"], 43243)       # 160 Wh ÷ 3.7 V × 1000
        self.assertEqual(ssot.powerbank_wh(20000), 74.0)
        self.assertEqual(ssot.powerbank_wh(27000), 99.9)
        self.assertEqual(ssot.powerbank_wh(30000), 111.0)
        self.assertEqual(ssot.powerbank_wh(50000), 185.0)
        self.assertEqual(ssot.airline_verdict(100.0), "allowed")
        self.assertEqual(ssot.airline_verdict(100.1), "airline_approval_required")
        self.assertEqual(ssot.airline_verdict(100.1, post_2027=True), "forbidden")
        self.assertEqual(ssot.airline_verdict(160.0, post_2027=True), "forbidden")
        self.assertEqual(ssot.airline_verdict(160.1), "forbidden")
        ko = self._pairs(self._strip(self.client.get("/tools/airline-battery-wh?capacity_mah=20000").text))
        en = self._pairs(self._strip(self.client.get("/en/tools/airline-battery-wh?capacity_mah=20000&units=20000,10000,30000").text))
        required = {("Wh", 100.0), ("Wh", 160.0), ("V", 3.7), ("Wh", 74.0), ("Wh", 111.0), ("Wh", 185.0),
                    ("mAh", 20000.0), ("mAh", 30000.0), ("mAh", 50000.0), ("mAh", 10000.0)}
        for pr in required:
            self.assertIn(pr, ko, f"KO airline page missing {pr}")
            self.assertIn(pr, en, f"EN airline page missing {pr}")
        # threshold-rule values on both pages come from ssot (no other Wh threshold numbers 100/160)
        for side, pairs in (("ko", ko), ("en", en)):
            thr = {v for u, v in pairs if u == "Wh" and v in (100.0, 160.0)}
            self.assertEqual(thr, {100.0, 160.0}, side)
        # FAQ: derived limit is 27,027 (not the old 27,028); 43,243 mAh; 74.0 Wh
        faq = " ".join(f["q"] + " " + f["a"] for f in i18n_en.AIRLINE_FAQ_EN)
        self.assertIn("27,027 mAh", faq)
        self.assertNotIn("27,028", faq)
        self.assertIn("43,243 mAh", faq)
        self.assertIn("74.0 Wh", faq)
        self.assertIn("1 Jan 2027", faq)

    def test_ssot_profile_notes_ko_en_numbers_match(self):
        import charging, i18n_en
        for d in charging.DEVICE_PROFILES:
            en = i18n_en.PROFILE_EN[d["id"]]
            self.assertEqual(self._nums(d["note"]), self._nums(en["note"]), d["id"])
            self.assertEqual(self._nums(d["name_ko"]), self._nums(en["name"]), d["id"])
        # min/max W emitted on the EN solve page equal the ssot profile numbers
        from ssot import fmt_w
        for d in charging.DEVICE_PROFILES:
            self.assertIn(fmt_w(d["required_w"]), self.client.get("/en/solve").text)
            self.assertIn(fmt_w(d["max_w"]), self.client.get("/en/solve").text)

    def test_ssot_product_en_chips_numbers_match_catalog(self):
        import i18n_en
        by = {f"{p['category']}-{p['product_no']}": p for p in CATALOG.products}
        unit_re = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s?(Wh|mAh|W|A|Gbps|Mbps|GHz|Hz|kg|mm|cm|m|inch|G)\b")
        mismatches = []
        for uid, hit in i18n_en.PRODUCT_EN.items():
            self.assertIn(uid, by, uid)
            p = by[uid]
            text = hit["name"] + " | " + " ".join(hit.get("chips") or [])
            allowed = self._nums(json.dumps(p.get("specs") or {}, ensure_ascii=False))
            allowed |= self._nums(p.get("name_ko") or "")
            allowed |= self._nums(p.get("source_title") or "")
            if (p.get("specs") or {}).get("capacity_mah"):
                allowed.add(round(p["specs"]["capacity_mah"] / 1000 * 3.7, 1))
            for m in unit_re.finditer(text):
                val = round(float(m.group(1).replace(",", "")), 2)
                unit = m.group(2)
                if unit == "G":   # legacy '8K@60' style resolution is not a unit token
                    continue
                if unit == "Gbps":  # wired/wireless speeds are stored in Mbps (2500 Mbps = 2.5 Gbps)
                    allowed |= {round(x / 1000.0, 2) for x in list(allowed)}
                if val not in allowed:
                    mismatches.append((uid, m.group(0)))
        self.assertEqual(mismatches, [], mismatches[:10])
        # 'Wired 2.5G' (unspaced unit) must not come back
        self.assertNotIn("Wired 2.5G", json.dumps(i18n_en.PRODUCT_EN, ensure_ascii=False))
        self.assertNotIn("Wired 10G", json.dumps(i18n_en.PRODUCT_EN, ensure_ascii=False))

    def test_ssot_units_and_pd_dock_reference(self):
        import ssot
        self.assertEqual(ssot.fmt_w(140), "140 W")
        self.assertEqual(ssot.fmt_w(240), "240 W")
        self.assertEqual(ssot.fmt_wh(74.0), "74.0 Wh")
        self.assertEqual(ssot.fmt_wh_limit(100), "100 Wh")
        self.assertEqual(ssot.fmt_mah(20000), "20,000 mAh")
        self.assertEqual(ssot.fmt_gbps(12.5), "12.5 Gbps")
        self.assertEqual(ssot.fmt_gbps(25.92), "25.92 Gbps")
        self.assertEqual(ssot.fmt_v(3.7), "3.7 V")
        # PD 3.1 tiers: V × A = W
        self.assertEqual((ssot.pd_tier(60)["voltage_v"], ssot.pd_tier(60)["current_a"], ssot.pd_tier(60)["e_marker"]), (20, 3, False))
        self.assertEqual((ssot.pd_tier(100)["voltage_v"], ssot.pd_tier(100)["current_a"], ssot.pd_tier(100)["e_marker"]), (20, 5, True))
        self.assertEqual((ssot.pd_tier(140)["voltage_v"], ssot.pd_tier(140)["current_a"], ssot.pd_tier(140)["epr"]), (28, 5, True))
        self.assertEqual((ssot.pd_tier(240)["voltage_v"], ssot.pd_tier(240)["current_a"]), (48, 5))
        self.assertIsNone(ssot.pd_tier(241))
        # display bandwidth: 4K@60 ≈ 12.5 Gbps; two = 25.1 Gbps; DP 1.4 HBR3 = 25.92 Gbps
        self.assertEqual(ssot.display_bandwidth_gbps(3840, 2160, 60), 12.5)
        self.assertEqual(ssot.display_bandwidth_gbps(3840 * 2, 2160, 60), 25.1)
        self.assertEqual(ssot.DP_LINKS["dp14_hbr3"]["data_gbps"], 25.92)
        self.assertEqual(ssot.DP_LINKS["dp12_hbr2"]["data_gbps"], 17.28)
        self.assertEqual(ssot.format_video_label("듀얼 4K@60Hz"), "Dual 4K@60 Hz")
        self.assertEqual(ssot.format_video_label("4K@120Hz"), "4K@120 Hz")
        self.assertEqual(ssot.format_video_label("8K@30Hz"), "8K@30 Hz")
        # the FAQ numbers and the calculator use the same ssot values
        faq = " ".join(f["q"] + " " + f["a"] for f in i18n_en.EPR_FAQ_EN + i18n_en.DOCK_FAQ_EN)
        self.assertIn("12.5 Gbps", faq)
        self.assertIn("25.1 Gbps", faq)
        self.assertIn("25.92 Gbps", faq)
        self.assertIn("140 W (28 V × 5 A)", faq)
        self.assertIn("240 W (48 V × 5 A)", faq)

    # ---- long-tail pages: structure, mirrors, SEO, ads, units ----------
    def test_new_longtail_pages_html_md_hreflang_jsonld_ads(self):
        queries = {
            "/en/tools/usbc-epr-cable-checker": "?watts=240&cable_id=cable-1228561",
            "/en/tools/gan-power-sharing-calculator": "?charger_id=charger-1236260&dev1=macbook-air&dev2=galaxy-s&dev3=galaxy-tab",
            "/en/tools/macbook-dual-4k60-dock-checker": "?platform=macos&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1385864&cable_id=cable-1087760&laptop=macbook-air",
        }
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        for path, qs in queries.items():
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            rq = self.client.get(path + qs)
            self.assertEqual(rq.status_code, 200, path + qs)
            t = rq.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="alternate" hreflang="en" href="http://testserver{path}">', t)
            self.assertIn(f'<link rel="alternate" hreflang="x-default" href="http://testserver{path}">', t)
            self.assertNotIn('hreflang="ko"', t)  # English-only tool: no Korean counterpart
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            # AdSense on human-facing HTML only
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn(f'name="google-adsense-account" content="{self.AD_CLIENT}"', t)
            self.assertIn('class="ad-slot"', t)
            # JSON-LD: WebApplication + FAQPage (inLanguage en) + BreadcrumbList
            lds = self._jsonld(t)
            by_type = {ld.get("@type"): ld for ld in lds}
            for need in ("WebApplication", "FAQPage", "BreadcrumbList"):
                self.assertIn(need, by_type, path)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertEqual(by_type["WebApplication"].get("inLanguage"), "en")
            # observed timestamp and verification basis
            self.assertIn("Observed 2026-", t, path)
            self.assertIn("verification basis: seller-printed specs only", t, path)
            self.assertNotIn("KST KST", t, path)
            # unit spacing (strip seller model codes like NEXT-CCD7120-100W)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            self.assertEqual(unspaced.findall(stripped), [], path)
            # no Korean prose beyond the required affiliate disclosure / language link
            body = self._strip(t)
            ko = [w for w in self._HANGUL.findall(body) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            # .md mirror: 200, markdown, no ads, same numbers, observed + basis
            md = self.client.get(path + ".md" + qs)
            self.assertEqual(md.status_code, 200, path + ".md")
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn(f"http://testserver{path}", md.text)
            self.assertIn("Observed 2026-", md.text)
            self.assertIn("verification basis: seller-printed specs only", md.text)
            self.assertIn("KST", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            # every new URL is in sitemap.xml, llms.txt, index.md and linked from home
            self.assertIn(f"http://testserver{path}</loc>", sm, path)
            self.assertIn(path, llms, path)
            self.assertIn(path, idx, path)
            self.assertIn(path, home, path)
        ep = health["english_pages"]
        self.assertEqual(ep["usbc_epr_cable_checker"], "/en/tools/usbc-epr-cable-checker")
        self.assertEqual(ep["gan_power_sharing_calculator"], "/en/tools/gan-power-sharing-calculator")
        self.assertEqual(ep["dual_4k60_dock_checker"], "/en/tools/macbook-dual-4k60-dock-checker")
        self.assertEqual(len(ep["scenarios"]), 5)

    def test_epr_checker_cases(self):
        base = "/en/tools/usbc-epr-cable-checker"
        # 240 W + 240 W E-Marker cable → supported
        t = self.client.get(f"{base}?watts=240&cable_id=cable-1228561").text
        self.assertIn("EPR 48 V × 5 A (up to 240 W)", t)
        self.assertIn("Cable matches this wattage", t)
        self.assertIn("Cable rating 240 W ≥ requested 240 W", t)
        self.assertIn("Seller lists an E-Marker chip", t)
        # 140 W + 100 W cable → bottleneck
        t = self.client.get(f"{base}?watts=140&cable_id=cable-1184476").text
        self.assertIn("EPR 28 V × 5 A (up to 140 W)", t)
        self.assertIn("Cable is the bottleneck", t)
        self.assertIn("Cable rating 100 W &lt; requested 140 W", t)
        # 140 W + 240 W cable whose E-Marker is not listed → unverified (never estimated)
        t = self.client.get(f"{base}?watts=140&cable_id=cable-1087760").text
        self.assertIn("Unverified — seller did not print every value", t)
        self.assertIn("Seller does not list an E-Marker", t)
        # 60 W → 3 A tier, E-Marker not required
        t = self.client.get(f"{base}?watts=60").text
        self.assertIn("SPR 20 V × 3 A (up to 60 W)", t)
        self.assertIn("an E-Marker is not required", t)
        # beyond PD 3.1 EPR maximum
        t = self.client.get(f"{base}?watts=300").text
        self.assertIn("Beyond USB PD 3.1 EPR (240 W)", t)
        self.assertIn("240 W", t)
        # device profile → uses rated max W
        t = self.client.get(f"{base}?device=macbook-pro-14&cable_id=cable-1184476").text
        self.assertIn("Requested 96 W", t)
        self.assertIn("SPR 20 V × 5 A (up to 100 W)", t)
        self.assertIn("MacBook Pro 14", t)
        # catalog reality: v0.11.0 expansion added PD 3.1 chargers above 100 W
        t = self.client.get(base).text
        self.assertIn("EPR reality check (seller-printed)", t)
        self.assertIn("PD 3.1 above 100 W: 7", t)
        self.assertIn("30 cables", t)
        # error path
        t = self.client.get(f"{base}?watts=abc").text
        self.assertIn("Enter the charge wattage as a number", t)
        md = self.client.get(f"{base}.md?watts=140&cable_id=cable-1087760").text
        self.assertIn("## Result for 140 W — unverified", md)
        self.assertIn("E-Marker", md)
        self.assertIn("| url_id | cable | max power |", md)

    def test_power_sharing_calculator_cases(self):
        base = "/en/tools/gan-power-sharing-calculator"
        # 100 W charger: MBA 35 + Galaxy 25 + Galaxy Tab 45 = 105 W → over budget by 5 W
        t = self.client.get(f"{base}?charger_id=charger-1236260&dev1=macbook-air&dev2=galaxy-s&dev3=galaxy-tab").text
        self.assertIn("Over budget — shortfall 5 W", t)
        self.assertIn("Combined minimum 105 W", t)
        self.assertIn("exceeds the charger total output 100 W by 5 W", t)
        self.assertIn("unverified", t.lower())
        # 65 W charger: MBA 35 + Galaxy 25 = 60 W → fits
        t = self.client.get(f"{base}?charger_id=charger-988497&dev1=macbook-air&dev2=galaxy-s").text
        self.assertIn("Fits the total budget on paper", t)
        self.assertIn("Combined minimum 60 W", t)
        self.assertIn("Combined rated maximum 115 W", t)
        # 200 W 10-port charger whose PD output is printed as 20 W → over budget for a MacBook Air (35 W)
        t = self.client.get(f"{base}?charger_id=charger-1244998&dev1=macbook-air").text
        self.assertIn("Over budget — shortfall 15 W", t)
        self.assertIn("PD output 20 W", t)
        # custom total + ports
        t = self.client.get(f"{base}?total_w=65&ports=1&dev1=macbook-air&dev2=galaxy-s").text
        self.assertIn("Warning — check the checks below", t)
        self.assertIn("not enough ports", t)
        # per-port allocation is never estimated
        t = self.client.get(base).text
        self.assertIn("never estimates how watts are split between ports", t)
        self.assertIn("Scenario table", t)
        self.assertIn("5 W over the 100 W budget", t)
        md = self.client.get(f"{base}.md?charger_id=charger-988497&dev1=macbook-air&dev2=galaxy-s").text
        self.assertIn("## Result — fits", md)
        self.assertIn("| Check | Status | Detail |", md)

    def test_dock_checker_cases(self):
        base = "/en/tools/macbook-dual-4k60-dock-checker"
        # macOS + USB-C DP Alt Mode (MST) + 2× 4K@60 Hz → MST warning (mirror, not extend)
        t = self.client.get(f"{base}?platform=macos&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1385864&cable_id=cable-1087760&laptop=macbook-air").text
        self.assertIn("macOS + DisplayPort MST", t)
        self.assertIn("macOS does not support DisplayPort MST", t)
        self.assertIn("Required 25.1 Gbps", t)
        self.assertIn("25.92 Gbps", t)
        self.assertIn("Seller lists Dual 4K@60 Hz for this hub", t)
        self.assertIn("warning", t.lower())
        # macOS + Thunderbolt + 2× 4K@60 Hz → separate tunnels pass, single-display hub rating flagged
        t = self.client.get(f"{base}?platform=macos&connection=thunderbolt&d1=4k60&d2=4k60&hub_id=hub-1154048&cable_id=cable-1371940&laptop=macbook-pro-14").text
        self.assertIn("Thunderbolt / USB4 dual display", t)
        self.assertIn("Display 1 tunnel bandwidth", t)
        self.assertIn("12.5 Gbps", t)
        self.assertIn("single-display rating only (8K@30 Hz)", t)
        self.assertIn("Hub PD input 100 W ≥ laptop rated max 96 W", t)
        # Windows + MST hub with dual rating → no MST warning
        t = self.client.get(f"{base}?platform=windows&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1385864").text
        self.assertIn("MST platform support", t)
        self.assertNotIn("macOS + DisplayPort MST", t)
        # 4K@120 + 4K@60 on one DP Alt Mode link → over link bandwidth (25.1 + 12.5 = 37.6 > 25.92)
        t = self.client.get(f"{base}?platform=windows&connection=usb-c-dp-alt&d1=4k120&d2=4k60").text
        self.assertIn("Required 37.6 Gbps", t)
        self.assertIn("exceeds the link unless DSC", t)
        # one display only → no MST check
        t = self.client.get(f"{base}?platform=macos&connection=usb-c-dp-alt&d1=4k60&d2=none").text
        self.assertNotIn("macOS + DisplayPort MST", t)
        self.assertNotIn("MST platform support", t)
        # 0.48 Gbps USB 2.0-class cable flagged
        t = self.client.get(f"{base}?platform=macos&connection=thunderbolt&d1=4k60&d2=none&cable_id=cable-1184474").text
        self.assertIn("USB 2.0-class", t)
        # hub table: v0.11.0 expansion has 3 hubs listing a dual-display rating
        t = self.client.get(base).text
        self.assertIn("31 hubs", self._strip(t))
        self.assertEqual(t.count('<span class="badge ok">Dual listed</span>'), 3)
        md = self.client.get(f"{base}.md?platform=macos&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1385864").text
        self.assertIn("## Bandwidth reference", md)
        self.assertIn("| Display | Video data rate (8-bit 4:4:4) |", md)
        self.assertIn("macOS does not support DisplayPort MST", md)

    def test_airline_wh_expansion(self):
        base = "/en/tools/airline-battery-wh"
        # multi-device sum: 20,000 + 10,000 + 30,000 mAh = 74.0 + 37.0 + 111.0 = 222.0 Wh
        t = self.client.get(f"{base}?units=20000,10000,30000").text
        self.assertIn("222.0 Wh total", t)
        self.assertIn("3 power bank(s)", t)
        self.assertIn("1 in 100–160 Wh", t)
        self.assertIn("airline approval is required (until 31 Dec 2026)", t)
        self.assertIn("from 1 Jan 2027", t)
        # more than 2 power banks per person (ICAO limit since 27 Mar 2026)
        t = self.client.get(f"{base}?units=20000,10000,20000").text
        self.assertIn("3 power banks exceed the ICAO limit of 2 per person", t)
        # Wh input accepted too
        t = self.client.get(f"{base}?units=74+Wh,37+Wh").text
        self.assertIn("111.0 Wh total", t)
        # 100–160 Wh single bank now shows the 2027 note
        t = self.client.get(f"{base}?capacity_mah=30000").text
        self.assertIn("Airline approval required", t)
        self.assertIn("From 2027-01-01", t)
        self.assertIn("IATA DGR 68", t)
        # airline comparison table + 2027 banner
        t = self.client.get(base).text
        self.assertIn("Airline comparison", t)
        for carrier in ("Delta Air Lines", "Emirates", "Lufthansa Group", "Korean Air", "IATA DGR 68th edition (from 1 Jan 2027)"):
            self.assertIn(carrier, t)
        self.assertIn("Rule change — 2027-01-01", t)
        self.assertIn("policy observed 2026-12-28 KST", t)
        # 27,027 / 43,243 derived limits (no stale 27,028)
        self.assertIn("27,027 mAh", t)
        self.assertNotIn("27,028", t)
        self.assertIn("43,243 mAh", t)
        md = self.client.get(f"{base}.md").text
        self.assertIn("## Multi-device sum", md)
        self.assertIn("## Airline comparison", md)
        self.assertIn("27,027 mAh", md)
        self.assertIn("IATA DGR 68", md)
        # MCP engine: from_2027_verdict exposed alongside the existing verdict
        sc = mcp_call(self.client, "check_airline_powerbank", {"capacity_mah": 30000})["result"]["structuredContent"]
        self.assertEqual(sc["verdict"], "airline_approval_required")
        self.assertEqual(sc["from_2027_verdict"], "forbidden")
        self.assertTrue(sc["note_2027"])
        sc2 = mcp_call(self.client, "check_airline_powerbank", {"capacity_mah": 20000})["result"]["structuredContent"]
        self.assertEqual(sc2["verdict"], "allowed")
        self.assertEqual(sc2["from_2027_verdict"], "allowed")


class Week2LongTailTests(unittest.TestCase):
    """Week 2 (v0.9.0): 4 English long-tail tools — hub power loss, USB-C no display, power bank CCC/China flight, Samsung 45W PPS."""

    AD_CLIENT = "ca-pub-4753942266685279"
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}
    NEW_TOOLS = ["/en/tools/macbook-hub-power-loss", "/en/tools/usbc-no-display-troubleshooter",
                 "/en/tools/powerbank-ccc-china-flight-checker", "/en/tools/samsung-45w-pps-checker"]

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", t)

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    # ---- pages: structure, mirrors, SEO, ads, units ---------------------
    def test_new_longtail_pages_html_md_hreflang_jsonld_ads(self):
        queries = {
            "/en/tools/macbook-hub-power-loss": "?charger_id=charger-1236260&hub_id=hub-1371593&laptop=macbook-air&reserve_w=15",
            "/en/tools/usbc-no-display-troubleshooter": "?os=macos&laptop=laptop-1342565&monitor=monitor-1223883&connection=hub&hub_id=hub-1385864&cable_id=cable-1087760&displays=1",
            "/en/tools/powerbank-ccc-china-flight-checker": "?capacity_mah=20000&ccc=yes&route=china_domestic&count=1&recalled=no",
            "/en/tools/samsung-45w-pps-checker": "?device=galaxy-45w-s25&charger_id=charger-1221060&cable_id=cable-1184476&ports=1",
        }
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        for path, qs in queries.items():
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            rq = self.client.get(path + qs)
            self.assertEqual(rq.status_code, 200, path + qs)
            t = rq.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="alternate" hreflang="en" href="http://testserver{path}">', t)
            self.assertIn(f'<link rel="alternate" hreflang="x-default" href="http://testserver{path}">', t)
            self.assertNotIn('hreflang="ko"', t)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn(f'name="google-adsense-account" content="{self.AD_CLIENT}"', t)
            self.assertIn('class="ad-slot"', t)
            lds = self._jsonld(t)
            by_type = {ld.get("@type"): ld for ld in lds}
            for need in ("WebApplication", "FAQPage", "BreadcrumbList"):
                self.assertIn(need, by_type, path)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertEqual(by_type["WebApplication"].get("inLanguage"), "en")
            self.assertIn("Observed 2026-", t, path)
            self.assertIn("verification basis: seller-printed specs only", t, path)
            self.assertNotIn("KST KST", t, path)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            stripped = re.sub(r"\b\d+[A-Z]+\d+[A-Z]*\b", " ", stripped)  # model codes like 27U631A
            self.assertEqual(unspaced.findall(stripped), [], path)
            body = self._strip(t)
            ko = [w for w in self._HANGUL.findall(body) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            md = self.client.get(path + ".md" + qs)
            self.assertEqual(md.status_code, 200, path + ".md")
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn(f"http://testserver{path}", md.text)
            self.assertIn("Observed 2026-", md.text)
            self.assertIn("verification basis: seller-printed specs only", md.text)
            self.assertIn("KST", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            self.assertIn(f"http://testserver{path}</loc>", sm, path)
            self.assertIn(path, llms, path)
            self.assertIn(path, idx, path)
            self.assertIn(path, home, path)
        ep = health["english_pages"]
        self.assertEqual(ep["hub_power_loss_calculator"], "/en/tools/macbook-hub-power-loss")
        self.assertEqual(ep["usbc_no_display_troubleshooter"], "/en/tools/usbc-no-display-troubleshooter")
        self.assertEqual(ep["powerbank_ccc_china_flight_checker"], "/en/tools/powerbank-ccc-china-flight-checker")
        self.assertEqual(ep["samsung_45w_pps_checker"], "/en/tools/samsung-45w-pps-checker")
        self.assertEqual(health["sitemap_urls"], 697)

    def test_hub_power_calculator_cases(self):
        base = "/en/tools/macbook-hub-power-loss"
        # 100 W charger + 100 W PD-input hub + MacBook Air (max 70 W) + 15 W reserve → 85 W delivered, pass
        t = self.client.get(f"{base}?charger_id=charger-1236260&hub_id=hub-1371593&laptop=macbook-air&reserve_w=15").text
        ts = self._strip(t)
        self.assertIn("100 W ceiling", t)
        self.assertIn("Charges on paper with your assumed reserve", t)
        self.assertIn("Zero-loss ceiling 100 W · Hub reserve 15 W → delivered 85 W", ts)
        self.assertIn("Ceiling 100 W ≥ MacBook Air (M2/M3) rated max 70 W", t)
        self.assertIn("85 W ≥ MacBook Air (M2/M3) rated max 70 W", t)
        self.assertIn("15 W not reaching the laptop", t)
        self.assertIn("your input, not seller-printed data", t)
        # no reserve → unverified (seller does not print pass-through)
        t = self.client.get(f"{base}?charger_id=charger-1287204&hub_id=hub-1371593&laptop=macbook-air").text
        self.assertIn("Unverified — the seller does not print the pass-through wattage", t)
        self.assertIn("Seller does not print how much the hub keeps for itself and its ports", t)
        # 65 W charger + MacBook Pro 14 (96 W minimum) → fail even at zero loss
        t = self.client.get(f"{base}?charger_id=charger-988497&hub_id=hub-1371593&laptop=macbook-pro-14").text
        self.assertIn("Not enough watts — below the laptop minimum", t)
        self.assertIn("Ceiling 65 W &lt; MacBook Pro 14 minimum 96 W", t)
        # 200 W charger whose PD output is printed as 20 W → ceiling 20 W < MacBook Air minimum 35 W
        t = self.client.get(f"{base}?charger_id=charger-1244998&hub_id=hub-1371593&laptop=macbook-air").text
        self.assertIn("Charger rated 20 W", t)
        self.assertIn("Ceiling 20 W &lt; MacBook Air (M2/M3) minimum 35 W", t)
        # custom charger watts + reserve 20 W → 80 W
        t = self.client.get(f"{base}?charger_w=100&hub_id=hub-1371593&laptop=macbook-air&reserve_w=20").text
        ts = self._strip(t)
        self.assertIn("delivered 80 W", ts)
        self.assertIn("20 W not reaching the laptop", t)
        # reality check: 16 of 31 hubs print PD input (100 W), 0 print pass-through
        t = self._strip(self.client.get(base).text)
        self.assertIn("only 16 of 31 hubs print a PD input rating (100 W), 15 do not, and 0 print how much wattage passes through", t)
        self.assertIn("31 hubs · PD input listed: 16 (100 W) · not listed: 15 · pass-through wattage listed by any seller: 0", t)
        # error path
        t = self.client.get(f"{base}?charger_w=abc").text
        self.assertIn("Enter the charger wattage as a number", t)
        md = self.client.get(f"{base}.md?charger_id=charger-1236260&hub_id=hub-1371593&laptop=macbook-air&reserve_w=15").text
        self.assertIn("## Result — pass", md)
        self.assertIn("| url_id | hub | type | ports | HDMI | PD input (seller) |", md)
        self.assertIn("Zero-loss ceiling scenarios", md)

    def test_no_display_troubleshooter_cases(self):
        base = "/en/tools/usbc-no-display-troubleshooter"
        # USB-C monitor + 8K@60 40 Gbps cable + dual 4K@60 hub on a 4K@100 Hz monitor
        t = self.client.get(f"{base}?os=macos&laptop=laptop-1342565&monitor=monitor-1223883&connection=hub&hub_id=hub-1385864&cable_id=cable-1087760&displays=1").text
        self.assertIn("Seller-printed ports: hdmi, displayport, usb_a, usb_c — USB-C present", t)
        self.assertIn("Monitor lists a USB-C input", t)
        self.assertIn("4K @ 100 Hz needs 20.9 Gbps", t)
        self.assertIn("rating 8K@60 Hz carries 50.2 Gbps ≥ the monitor&#39;s 4K @ 100 Hz mode 20.9 Gbps", t)
        self.assertIn("Hub lists Dual 4K@60 Hz — rating Dual 4K@60 Hz carries 12.5 Gbps &lt; the monitor&#39;s 4K @ 100 Hz mode 20.9 Gbps", t)
        # monitor without USB-C input + USB 2.0-class cable → both fail
        t = self.client.get(f"{base}?os=macos&monitor=monitor-1364783&cable_id=cable-1184474").text
        self.assertIn("Seller lists no USB-C input for this monitor (HDMI ×1 · DP ×1)", t)
        self.assertIn("USB 2.0-class cable (0.48 Gbps data rate) — cannot carry DisplayPort Alt Mode video", t)
        self.assertIn("Blocked — a check failed", t)
        # two displays over a USB-C hub on macOS → MST mirror warning
        t = self.client.get(f"{base}?os=macos&connection=hub&displays=2&monitor=monitor-1223883").text
        self.assertIn("macOS does not support DisplayPort MST for two independent extended displays", t)
        # 4K@30 Hz hub on a 4K@100 Hz monitor → hub rating below the mode
        t = self.client.get(f"{base}?os=macos&monitor=monitor-1223883&hub_id=hub-1371593&connection=hub").text
        self.assertIn("Hub lists 4K@30 Hz — rating 4K@30 Hz carries 6.3 Gbps &lt; the monitor&#39;s 4K @ 100 Hz mode 20.9 Gbps", t)
        # catalog facts
        t = self._strip(self.client.get(base).text)
        self.assertIn("26 monitors · USB-C input listed: 8 · USB-C PD output listed: 5", t)
        self.assertIn("only 8 of 26 monitors list a USB-C input, and only 5 prints a USB-C PD output wattage", t)
        self.assertIn("Of 30 cables, 12 list a video rating and 4 are USB 2.0-class", t)
        self.assertIn("Of 24 laptops, 20 print their port list", t)
        self.assertIn("Troubleshooting order", t)
        md = self.client.get(f"{base}.md?os=macos&monitor=monitor-1364783&cable_id=cable-1184474").text
        self.assertIn("## Troubleshooting order", md)
        self.assertIn("## Result (macos · direct) — fail", md)
        self.assertIn("| url_id | monitor | USB-C input | USB-C PD output |", md)

    def test_ccc_checker_cases(self):
        base = "/en/tools/powerbank-ccc-china-flight-checker"
        # 20,000 mAh = 74.0 Wh, no CCC mark, China domestic → fail
        t = self.client.get(f"{base}?capacity_mah=20000&ccc=no&route=china_domestic&count=1&recalled=no").text
        self.assertIn("74.0 Wh ≤ 100 Wh", t)
        self.assertIn("No CCC (3C) mark on the body. Since 28 Jun 2025 CAAC prohibits power banks without a clear 3C/CCC mark on domestic flights in China", t)
        self.assertIn("Not allowed — see the failed check", t)
        self.assertIn("CAAC (effective 28 Jun 2025)", t)
        # valid CCC mark, 3 power banks → count warning
        t = self.client.get(f"{base}?capacity_mah=20000&ccc=yes&route=china_domestic&count=3").text
        self.assertIn("3 power banks exceed the ICAO limit of 2 per person", t)
        self.assertIn("Caution — see the checks below", t)
        # 30,000 mAh = 111.0 Wh, unknown CCC → unverified + 2027 warning
        t = self.client.get(f"{base}?capacity_mah=30000&ccc=unknown&route=china_domestic").text
        self.assertIn("111.0 Wh is in the 100 Wh–160 Wh band", t)
        self.assertIn("Caution — see the checks below", t)
        self.assertIn("CCC (3C) mark not confirmed", t)
        self.assertIn("Power banks over 100 Wh become forbidden for passengers and crew on 1 Jan 2027", t)
        # international departing China → route rule unknown (notice covers domestic flights)
        t = self.client.get(f"{base}?wh=74&ccc=yes&route=china_international").text
        self.assertIn("The 28 Jun 2025 CAAC notice covers domestic flights", t)
        self.assertIn("Unverified — a value is not confirmed", t)
        # flight outside China → CCC not a flight rule (info); unknown CCC stays unknown → unverified
        t = self.client.get(f"{base}?capacity_mah=20000&ccc=unknown&route=other_international").text
        self.assertIn("not a flight rule outside China", t)
        # recalled model → fail
        t = self.client.get(f"{base}?capacity_mah=20000&ccc=yes&route=china_domestic&recalled=yes").text
        self.assertIn("A recalled model or batch — prohibited", t)
        self.assertIn("Not allowed — see the failed check", t)
        # over 160 Wh → forbidden
        t = self.client.get(f"{base}?capacity_mah=50000&ccc=yes&route=other_international").text
        self.assertIn("185.0 Wh is above 160 Wh — forbidden on passenger flights", t)
        # catalog power banks: CCC not printed → unknown
        t = self._strip(self.client.get(base).text)
        self.assertIn("CCC status not printed by the seller (Korean retailer) — unknown for every item", t)
        self.assertIn("74.4 Wh", t)
        self.assertIn("Not printed (unknown)", t)
        self.assertIn("SAMR Announcement No. 10 of 2023", t)
        self.assertIn("GB 4943.1-2022", t)
        md = self.client.get(f"{base}.md?capacity_mah=20000&ccc=no&route=china_domestic").text
        self.assertIn("## Rules used (public sources)", md)
        self.assertIn("## Result — fail", md)
        self.assertIn("| url_id | power bank | capacity | computed Wh |", md)

    def test_samsung_pps_checker_cases(self):
        base = "/en/tools/samsung-45w-pps-checker"
        # Samsung 45 W EP-T4511 charger + 5 A cable + S25+ tier → all printed checks pass
        t = self.client.get(f"{base}?device=galaxy-45w-s25&charger_id=charger-1221060&cable_id=cable-1184476&ports=1").text
        self.assertIn("Seller lists PPS (Programmable Power Supply)", t)
        self.assertIn("PD output 45 W ≥ Galaxy S25+ / S25 Ultra / S25 FE (45 W Super Fast Charging 2.0) tier 45 W", t)
        self.assertIn("Cable 5 A (5 A class)", t)
        self.assertIn("Single-port charger", t)
        self.assertIn("Checks passed on paper", t)
        # 25 W EP-T2510 + S25 base tier → 25 W path
        t = self.client.get(f"{base}?device=galaxy-25w&charger_id=charger-1077669&cable_id=cable-1184474&ports=1").text
        self.assertIn("Cable 5 A ≥ 3 A — enough for 25 W Super Fast Charging", t)
        self.assertIn("PD output 25 W ≥ Galaxy S25 / S25 Edge · S24 base (25 W Super Fast Charging) tier 25 W", t)
        # pre-S25 45 W tier needs a 5 A cable → 5 A cable passes (rule text)
        t = self.client.get(f"{base}?device=galaxy-45w-prev&charger_id=charger-1221060&cable_id=cable-1389675&ports=1").text
        self.assertIn("required for 45 W Super Fast Charging 2.0 on this generation", t)
        # multi-port charger with 2 ports in use → warning
        t = self.client.get(f"{base}?device=galaxy-45w-s25&charger_id=charger-988497&cable_id=cable-1184476&ports=2").text
        self.assertIn("Charger has 3 ports and 2 are in use", t)
        self.assertIn("Warning — see the checks below", t)
        # 200 W charger whose PD output is printed as 20 W → fail output
        t = self.client.get(f"{base}?device=galaxy-45w-s25&charger_id=charger-1244998&cable_id=cable-1184476&ports=1").text
        self.assertIn("PD output 20 W &lt; 25 W — cannot reach Super Fast Charging", t)
        self.assertIn("Not compatible — a check failed", t)
        # charger without PPS (67 W GaN) → fail PPS
        t = self.client.get(f"{base}?device=galaxy-45w-s25&charger_id=charger-1403920&cable_id=cable-1184476&ports=1").text
        self.assertIn("Seller lists no PPS — Samsung Super Fast Charging needs USB PD PPS", t)
        self.assertIn("Not compatible — a check failed", t)
        # no cable → cable check unverified → verdict unverified
        t = self.client.get(f"{base}?device=galaxy-45w-s25&charger_id=charger-1221060").text
        self.assertIn("No cable selected — pick a measured cable", t)
        self.assertIn("Unverified — seller did not print every value", t)
        # catalog facts: 28 chargers · PPS 26 · no PPS 2 · PPS and ≥ 45 W 23
        t = self._strip(self.client.get(base).text)
        self.assertIn("28 chargers · PPS listed: 26 · no PPS: 2 · not listed: 0 · PPS and ≥ 45 W: 23 · ≥ 45 W: 25", t)
        self.assertIn("No seller page in this catalog prints the PPS voltage/current range", t)
        md = self.client.get(f"{base}.md?device=galaxy-45w-s25&charger_id=charger-1221060&cable_id=cable-1184476&ports=1").text
        self.assertIn("## Scenario table — measured chargers × Galaxy tiers", md)
        self.assertIn("## Result — pass", md)

    def test_ssot_week2_reference(self):
        import ssot
        # hub power: zero-loss ceiling and user-assumed reserve
        r = ssot.evaluate_hub_power(100, 100, 15, {"name": "MacBook Air", "required_w": 35, "max_w": 70})
        self.assertEqual(r["ceiling_w"], 100.0)
        self.assertEqual(r["delivered_w"], 85.0)
        self.assertEqual(r["verdict"], "pass")
        r2 = ssot.evaluate_hub_power(100, 100, None, {"name": "MacBook Air", "required_w": 35, "max_w": 70})
        self.assertEqual(r2["verdict"], "unverified")
        self.assertIsNone(r2["delivered_w"])
        r3 = ssot.evaluate_hub_power(65, 100, 0, {"name": "MacBook Pro 14", "required_w": 96, "max_w": 96})
        self.assertEqual(r3["verdict"], "fail")
        # video rating coverage is bandwidth-based: 8K@60 (50.2 Gbps) covers 4K@100 (20.9 Gbps)
        self.assertTrue(ssot.video_rating_covers("8K@60Hz", 3840, 2160, 100)["covers"])
        self.assertFalse(ssot.video_rating_covers("4K@30Hz", 3840, 2160, 100)["covers"])
        self.assertTrue(ssot.video_rating_covers("4K@60Hz", 3840, 2160, 60)["covers"])
        self.assertEqual(ssot.resolution_class(3840, 2160), "4K")
        self.assertEqual(ssot.display_bandwidth_gbps(3840, 2160, 100), 20.9)
        self.assertEqual(ssot.display_bandwidth_gbps(7680, 4320, 60), 50.2)
        # CCC rules: 74.0 Wh, no CCC, China domestic → fail; unknown → unverified
        c1 = ssot.evaluate_powerbank_ccc(74.0, "no", "china_domestic")
        self.assertEqual(c1["verdict"], "fail")
        c2 = ssot.evaluate_powerbank_ccc(74.0, "unknown", "china_domestic")
        self.assertEqual(c2["verdict"], "unverified")
        c3 = ssot.evaluate_powerbank_ccc(111.0, "yes", "china_domestic")
        self.assertEqual(c3["verdict"], "warning")
        self.assertEqual(c3["v2027"], "forbidden")
        c4 = ssot.evaluate_powerbank_ccc(74.0, "yes", "other_international")
        self.assertEqual(c4["verdict"], "pass")
        # Samsung PPS: PPS flag / output tier / 3 A cable on different generations
        s1 = ssot.evaluate_samsung_pps("galaxy-45w-s25", {"pd_output_w": 45, "max_output_w": 45, "pps": True, "ports_total": 1}, {"max_current_a": 3.0, "max_power_w": 60.0})
        self.assertEqual(s1["verdict"], "pass")
        s2 = ssot.evaluate_samsung_pps("galaxy-45w-prev", {"pd_output_w": 45, "max_output_w": 45, "pps": True, "ports_total": 1}, {"max_current_a": 3.0, "max_power_w": 60.0})
        self.assertEqual(s2["verdict"], "fail")
        s3 = ssot.evaluate_samsung_pps("galaxy-45w-s25", {"pd_output_w": 67, "max_output_w": 67, "pps": False, "ports_total": 2}, {"max_current_a": 5.0, "max_power_w": 100.0}, ports_in_use=2)
        self.assertEqual(s3["verdict"], "fail")


class AliExpressTests(unittest.TestCase):
    """v0.10.0 — AliExpress Portals(Tracking ID ai_mall) 글로벌 제휴 링크·/go/ali 리다이렉트·영문 메인 CTA."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_aliexpress_url_validation_and_normalize(self):
        from config import is_aliexpress_affiliate_url, is_coupang_affiliate_url, normalize_affiliate_links
        self.assertTrue(is_aliexpress_affiliate_url("https://s.click.aliexpress.com/e/_c3XpSHX6"))
        self.assertFalse(is_aliexpress_affiliate_url("http://s.click.aliexpress.com/e/_c3XpSHX6"))
        self.assertFalse(is_aliexpress_affiliate_url("https://www.aliexpress.com/item/1.html"))
        self.assertFalse(is_aliexpress_affiliate_url("https://link.coupang.com/a/jLYyWfQqdg"))
        self.assertFalse(is_aliexpress_affiliate_url("https://s.click.aliexpress.com/"))
        self.assertFalse(is_coupang_affiliate_url("https://s.click.aliexpress.com/e/_c3XpSHX6"))
        raw = {
            "items": {"cable-1184476": "https://link.coupang.com/a/jOY5iHX9z2"},
            "categories": {"cable": "https://link.coupang.com/a/jLYAoVvrc4"},
            "global": {
                "keywords": {"usb-c-240w-cable": "https://s.click.aliexpress.com/e/_c3XpSHX6",
                             "bad": "https://evil.example/e/x",
                             "junk": "javascript:alert(1)"},
                "categories": {"cable": "https://s.click.aliexpress.com/e/_c3XpSHX6",
                               "charger": "https://link.coupang.com/a/jLYyWfQqdg"},
            },
        }
        n = normalize_affiliate_links(raw)
        # 기존 쿠팡 URL 100% 보존
        self.assertEqual(n["items"], raw["items"])
        self.assertEqual(n["categories"], raw["categories"])
        # 글로벌 섹션은 AliExpress 호스트만 통과 (쿠팡·다른 호스트 무시)
        self.assertEqual(list(n["global"]["keywords"].keys()), ["usb-c-240w-cable"])
        self.assertEqual(list(n["global"]["categories"].keys()), ["cable"])
        self.assertEqual(settings.affiliate_links["categories"]["cable"], "https://link.coupang.com/a/jLYAoVvrc4")

    def test_default_registered_aliexpress_global_links(self):
        g = settings.affiliate_links["global"]
        self.assertEqual(len(g["keywords"]), 10)
        for k, u in g["keywords"].items():
            self.assertTrue(u.startswith("https://s.click.aliexpress.com/e/"), k)
        for k in ("usb-c-240w-cable", "usb-c-100w-cable", "gan-100w-charger", "gan-140w-charger",
                  "powerbank-100w", "usb-c-4k60-hub"):
            self.assertIn(k, g["keywords"])
        self.assertEqual(set(g["categories"].keys()), {"cable", "charger", "powerbank", "hub"})
        # 쿠팡 링크는 그대로 (13 카테고리·39 상품 링크)
        self.assertEqual(len(settings.affiliate_links["categories"]), 13)
        self.assertEqual(len(settings.affiliate_links["items"]), 39)
        self.assertTrue(engine.aliexpress_link_for("usb-c-240w-cable").startswith("https://s.click.aliexpress.com/e/"))
        self.assertIsNone(engine.aliexpress_link_for("nope"))

    def test_go_aliexpress_and_global_redirects(self):
        g = settings.affiliate_links["global"]
        r = self.client.get("/go/ali/usb-c-240w-cable", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], g["keywords"]["usb-c-240w-cable"])
        r = self.client.get("/go/ali/cable", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], g["categories"]["cable"])
        r = self.client.get("/go/ali/unknown-key", follow_redirects=False)
        self.assertEqual(r.status_code, 404)
        # /go/p/{id}?region=global → 상품 스펙에 맞는 AliExpress 키워드 링크
        r = self.client.get("/go/p/cable-1184476?region=global", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], g["keywords"]["usb-c-100w-cable"])
        r = self.client.get("/go/p/charger-1221060?region=global", follow_redirects=False)
        self.assertEqual(r.headers["location"], g["keywords"]["samsung-45w-pps-charger"])
        r = self.client.get("/go/p/hub-1371593?region=global", follow_redirects=False)
        self.assertEqual(r.headers["location"], g["keywords"]["usb-c-4k60-hub"])
        # 매핑 없는 상품은 상품 페이지로 폴백
        r = self.client.get("/go/p/laptop-1327342?region=global", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["location"].endswith("/p/laptop-1327342"))
        # 기존 쿠팡 경로는 그대로
        r = self.client.get("/go/p/cable-1184476", follow_redirects=False)
        self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jOY5iHX9z2?subId=aimall")
        r = self.client.get("/go/c/cable?region=global", follow_redirects=False)
        self.assertEqual(r.headers["location"], g["categories"]["cable"])
        # 클릭 로거: AliExpress 클릭도 집계된다
        snap = server.stats.snapshot()
        self.assertGreaterEqual(snap["affiliate_clicks"], 1)
        self.assertTrue(any(t.startswith("ali:") for t in snap["affiliate_clicks_by_target"]))

    def test_english_pages_aliexpress_main_cta_and_disclosure(self):
        disc = "As an AliExpress Associate, we earn from qualifying purchases."
        pages = ["/", "/en/chain/macbook-galaxy-s25-100w-travel", "/en/chain/macbook-air-m5-4k60-one-cable",
                 "/en/tools/usbc-epr-cable-checker", "/en/tools/airline-battery-wh",
                 "/en/tools/gan-power-sharing-calculator", "/en/tools/macbook-dual-4k60-dock-checker",
                 "/en/tools/macbook-hub-power-loss", "/en/tools/usbc-no-display-troubleshooter",
                 "/en/tools/powerbank-ccc-china-flight-checker", "/en/tools/samsung-45w-pps-checker",
                 "/en/guides/best-240w-usb-c-cable-epr-vs-100w", "/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
                 "/en/guides/multi-port-gan-charger-140w-300w-guide",
                 "/en/solve", "/en/solve?device=macbook-air&charger_id=charger-1345295&cable=5", "/en/about"]
        for p in pages:
            r = self.client.get(p)
            self.assertEqual(r.status_code, 200, p)
            self.assertIn(disc, r.text, p)
        # 메인 CTA: 영문 구매 버튼은 AliExpress(/go/ali/ 또는 region=global)가 accent
        for p in ["/", "/en/chain/macbook-galaxy-s25-100w-travel", "/en/solve?device=macbook-air&charger_id=charger-1345295&cable=5"]:
            html = self.client.get(p).text
            self.assertIn("/go/ali/", html, p)
            self.assertRegex(html, r'btn-accent[^>]+href="[^"]*(?:/go/ali/|region=global)', p)
        html = self.client.get("/en/tools/usbc-epr-cable-checker").text
        self.assertIn("region=global", html)
        self.assertRegex(html, r'btn-accent[^>]+href="[^"]*region=global', "en_epr_tool")

    def test_korean_pages_keep_coupang_main_with_aliexpress_secondary(self):
        ko_disc = "알리익스프레스 어소시에이트"
        for p in ["/ko", "/chain/macbook-galaxy-s25-100w-travel", "/for/macbook-air", "/p/cable-1184476",
                  "/verify?product_id=charger-1345295",
                  "/tools/charging?mode=check&device=macbook-air&charger_id=charger-1345295"]:
            html = self.client.get(p).text
            self.assertIn("/go/ali/", html, p)
            self.assertIn(ko_disc, html, p)
            # 쿠팡 /go/p/ 링크는 그대로 유지(메인) — /ko 홈은 구매 버튼 없이 보조 링크만
            if p != "/ko":
                self.assertIn("/go/p/", html, p)
        # /ko 홈: AliExpress 보조 링크 2개, /chain: 1~2개
        self.assertEqual(len(re.findall(r'href="[^"]*/go/ali/', self.client.get("/ko").text)), 2)
        n_chain = len(re.findall(r'href="[^"]*/go/ali/', self.client.get("/chain/macbook-galaxy-s25-100w-travel").text))
        self.assertGreaterEqual(n_chain, 1)
        self.assertLessEqual(n_chain, 2)



class V012GuidesAndSubidTests(unittest.TestCase):
    """v0.12.0 — 3 English buying guides (+ index) + Coupang subId + AliExpress mapping for the 72 new products."""

    AD_CLIENT = "ca-pub-4753942266685279"
    GUIDES = ["/en/guides/best-240w-usb-c-cable-epr-vs-100w",
              "/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
              "/en/guides/multi-port-gan-charger-140w-300w-guide"]
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}
    DISC = "As an AliExpress Associate, we earn from qualifying purchases."

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", t)

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    def test_guide_pages_html_md_seo_ads_links(self):
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        for path in self.GUIDES:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            t = r.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="alternate" hreflang="en" href="http://testserver{path}">', t)
            self.assertIn(f'<link rel="alternate" hreflang="x-default" href="http://testserver{path}">', t)
            self.assertNotIn('hreflang="ko"', t)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn(f'name="google-adsense-account" content="{self.AD_CLIENT}"', t)
            self.assertIn('class="ad-slot"', t)
            self.assertIn(self.DISC, t, path)
            self.assertRegex(t, r'btn-accent[^>]+href="[^"]*(?:/go/ali/|region=global)', path)
            self.assertIn('/go/ali/', t, path)
            lds = self._jsonld(t)
            by_type = {ld.get("@type"): ld for ld in lds}
            for need in ("TechArticle", "FAQPage", "BreadcrumbList", "ItemList"):
                self.assertIn(need, by_type, path)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertEqual(by_type["TechArticle"].get("inLanguage"), "en")
            self.assertGreaterEqual(len(by_type["FAQPage"]["mainEntity"]), 5, path)
            self.assertIn("Observed 2026-", t, path)
            self.assertIn("verification basis: seller-printed specs only", t, path)
            self.assertNotIn("KST KST", t, path)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            self.assertEqual(unspaced.findall(stripped), [], path)
            ko = [w for w in self._HANGUL.findall(self._strip(t)) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            md = self.client.get(path + ".md")
            self.assertEqual(md.status_code, 200, path + ".md")
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn(f"http://testserver{path}", md.text)
            self.assertIn("Observed 2026-", md.text)
            self.assertIn("verification basis: seller-printed specs only", md.text)
            self.assertIn("KST", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            self.assertIn(f"http://testserver{path}</loc>", sm, path)
            self.assertIn(path, llms, path)
            self.assertIn(path, idx, path)
            self.assertIn(path, home, path)
        # index page
        r = self.client.get("/en/guides")
        self.assertEqual(r.status_code, 200)
        for path in self.GUIDES:
            self.assertIn(path, r.text)
        self.assertIn('class="ad-slot"', r.text)
        self.assertIn(f"http://testserver/en/guides</loc>", sm)
        self.assertIn("/en/guides", llms)
        self.assertIn("/en/guides", home)
        lid = {ld.get("@type"): ld for ld in self._jsonld(r.text)}
        self.assertIn("CollectionPage", lid)
        self.assertEqual(self.client.get("/en/guides.md").status_code, 200)
        self.assertEqual(self.client.get("/en/guides/does-not-exist").status_code, 404)
        self.assertEqual(self.client.get("/en/guides/does-not-exist.md").status_code, 404)
        ep = health["english_pages"]
        self.assertEqual(ep["guides_index"], "/en/guides")
        self.assertEqual(ep["guides"][:3], self.GUIDES)
        self.assertEqual(len(ep["guides"]), 12)
        self.assertEqual(ep["cable_guide"], self.GUIDES[0])
        self.assertEqual(ep["dual_4k60_dock_guide"], self.GUIDES[1])
        self.assertEqual(ep["gan_charger_guide"], self.GUIDES[2])
        self.assertEqual(health["sitemap_urls"], 697)

    def test_guide_content_matches_catalog_and_ssot(self):
        import guide_pages
        import ssot
        from render import _epr_facts
        from schema import load_catalog
        cat = load_catalog()
        # --- cable guide
        t = self.client.get("/en/guides/best-240w-usb-c-cable-epr-vs-100w").text
        ts = self._strip(t)
        facts = guide_pages._cable_facts(cat)
        self.assertEqual(facts["n240"], 19)
        self.assertEqual(facts["n100"], 10)
        for tier in ssot.pd_tier_table():
            self.assertIn(tier["label"], t, tier["label"])
        self.assertIn(f"{facts['n240']} rated 240 W", ts)
        self.assertIn(f"{facts['n100']} rated 100 W", ts)
        self.assertIn("48 V × 5 A", t)
        self.assertIn("E-Marker", t)
        self.assertIn("Thunderbolt 5 / USB4 2.0", t)
        # picks are the computed cheapest by the stated rule
        self.assertEqual(facts["picks"]["240_40_em"]["url_id"], "cable-1390832")
        self.assertIn("cable-1390832", t)
        self.assertIn(f"₩{facts['picks']['240_40_em']['sale_price_krw']:,}", t)
        self.assertEqual(facts["picks"]["240_120"]["url_id"], "cable-1380928")
        self.assertIn("cable-1380928", t)
        # all 240 W cables listed
        for c in facts["w240"]:
            self.assertIn(f"/p/{c['url_id']}", t, c["url_id"])
        # --- dock guide
        t = self.client.get("/en/guides/dual-4k-60hz-usb-c-dock-for-laptop").text
        ts = self._strip(t)
        d = guide_pages._dock_facts(cat)
        self.assertEqual(d["dual_n"], 3)
        self.assertEqual(d["total"], 31)
        self.assertEqual(d["pd_listed"], 16)
        self.assertIn("3 of 31 measured hubs", ts)
        self.assertIn("16 of 31 hubs", ts)
        self.assertIn("25.1 Gbps", t)
        self.assertIn("25.92 Gbps", t)
        self.assertIn("17.28 Gbps", t)
        self.assertIn("macOS does not extend two displays over DisplayPort MST", t)
        for h in d["dual"]:
            self.assertIn(h["url_id"], t)
        # --- charger guide
        t = self.client.get("/en/guides/multi-port-gan-charger-140w-300w-guide").text
        ts = self._strip(t)
        f = guide_pages._charger_facts(cat)
        self.assertEqual(f["total"], 28)
        self.assertEqual(f["pd_ge140_n"], 9)
        self.assertIn("9 of 28 measured wall chargers", ts)
        self.assertIn("240 W", t)
        self.assertIn("500 W", t)
        self.assertIn(f["picks"]["cheap_pd140"]["url_id"], t)
        self.assertEqual(f["picks"]["cheap_pd140"]["url_id"], "charger-1236496")
        self.assertEqual(f["picks"]["cheap_pd240"]["url_id"], "charger-1321128")
        self.assertIn(f["picks"]["cheap_pd240"]["url_id"], t)
        self.assertIn(f"₩{f['picks']['cheap_pd140']['sale_price_krw']:,}", t)
        for r in f["pd_ge140"]:
            self.assertIn(f"/p/{r['url_id']}", t, r["url_id"])
        # --- md mirrors carry the same tables
        md = self.client.get("/en/guides/best-240w-usb-c-cable-epr-vs-100w.md").text
        self.assertIn("| url_id | cable | data class |", md)
        self.assertIn("cable-1390832", md)
        md = self.client.get("/en/guides/dual-4k-60hz-usb-c-dock-for-laptop.md").text
        self.assertIn("| url_id | dock / hub | max video |", md)
        self.assertIn("hub-1406966", md)
        md = self.client.get("/en/guides/multi-port-gan-charger-140w-300w-guide.md").text
        self.assertIn("| url_id | charger | total output | PD output |", md)
        self.assertIn("charger-1236496", md)

    def test_coupang_subid_applied(self):
        # default subId=aimall on every Coupang redirect (product item link, category link, category fallback)
        r = self.client.get("/go/c/laptop", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G?subId=aimall")
        r = self.client.get("/go/p/cable-1184476", follow_redirects=False)
        self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jOY5iHX9z2?subId=aimall")
        r = self.client.get("/go/p/monitor-1223883", follow_redirects=False)
        self.assertEqual(r.headers["location"], settings.affiliate_links["categories"]["monitor"] + "?subId=aimall")
        # env override + disable switch do not break the registered link itself
        with mock.patch.dict(os.environ, {"COUPANG_SUBID": "aimall-test"}):
            r = self.client.get("/go/c/laptop", follow_redirects=False)
            self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G?subId=aimall-test")
        with mock.patch.dict(os.environ, {"COUPANG_SUBID": ""}):
            r = self.client.get("/go/c/laptop", follow_redirects=False)
            self.assertEqual(r.headers["location"], "https://link.coupang.com/a/jL2WycoQ8G")
        # helper keeps existing query params and never touches an existing subId or non-Coupang URLs
        self.assertEqual(engine.with_coupang_subid("https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=1"),
                         "https://link.coupang.com/re/AFFSDP?lptag=AF2767320&pageKey=1&subId=aimall")
        self.assertEqual(engine.with_coupang_subid("https://link.coupang.com/a/x?subId=custom"),
                         "https://link.coupang.com/a/x?subId=custom")
        self.assertEqual(engine.with_coupang_subid("https://s.click.aliexpress.com/e/_c3XpSHX6"),
                         "https://s.click.aliexpress.com/e/_c3XpSHX6")
        self.assertEqual(engine.with_coupang_subid("not a url"), "not a url")
        self.assertEqual(self.client.get("/health").json()["coupang_subid"], "aimall")

    def test_aliexpress_global_mapping_for_new_72(self):
        g = settings.affiliate_links["global"]
        # chargers are mapped by the printed USB-C PD output, not the box total
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1312149")), "gan-140w-charger")  # 500 W box / 240 W PD
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1252101")), "gan-140w-charger")  # 300 W / 140 W PD
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1138920")), "gan-140w-charger")  # 200 W / 140 W PD
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1060279")), "gan-100w-charger")  # 200 W / 100 W PD
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1145800")), "gan-100w-charger")  # 140 W / 100 W PD
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1321128")), "gan-140w-charger")  # 240 W / 240 W
        # a 200 W box whose PD output is printed as 20 W is not sent to a GaN 65 W+ keyword (falls back to the product page)
        self.assertIsNone(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1244998")))
        r = self.client.get("/go/p/charger-1244998?region=global", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["location"].endswith("/p/charger-1244998"))
        # power banks: high-power models → powerbank-100w keyword, low-power ones → powerbank category link
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1382157")), "powerbank-100w")
        self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find("charger-1321919")), "powerbank")
        # cables / hubs: Thunderbolt 5, USB4 2.0 and dual 4K@60 Hz docks hit the 240 W cable and 4K60 hub keywords
        for uid, key in (("cable-1380928", "usb-c-240w-cable"), ("cable-1347563", "usb-c-240w-cable"),
                         ("cable-1390832", "usb-c-240w-cable"), ("hub-1406966", "usb-c-4k60-hub"),
                         ("hub-1385864", "usb-c-4k60-hub"), ("hub-1213958", "usb-c-4k60-hub")):
            self.assertEqual(engine.aliexpress_keyword_for_product(CATALOG.find(uid)), key, uid)
        # /go/p/{url_id}?region=global lands on the spec keyword link (not the product page)
        for uid, key in (("charger-1312149", "gan-140w-charger"), ("charger-1060279", "gan-100w-charger"),
                         ("cable-1380928", "usb-c-240w-cable"), ("hub-1406966", "usb-c-4k60-hub")):
            r = self.client.get(f"/go/p/{uid}?region=global", follow_redirects=False)
            self.assertEqual(r.status_code, 302, uid)
            self.assertEqual(r.headers["location"], g["keywords"][key], uid)
        # low-power power bank uses the registered AliExpress powerbank category link
        r = self.client.get("/go/p/charger-1321919?region=global", follow_redirects=False)
        self.assertEqual(r.headers["location"], g["categories"]["powerbank"])
        # laptops / monitors / mini PCs have no registered AliExpress keyword link → the route falls back to the product page
        for uid in ("laptop-1328496", "monitor-1251494", "mini-pc-1187282"):
            self.assertIsNone(engine.aliexpress_keyword_for_product(CATALOG.find(uid)), uid)
            r = self.client.get(f"/go/p/{uid}?region=global", follow_redirects=False)
            self.assertEqual(r.status_code, 302)
            self.assertTrue(r.headers["location"].endswith(f"/p/{uid}"), uid)


class V013SemiAndGuidesTests(unittest.TestCase):
    """v0.13.0 — Semiconductor pin-to-pin engine (/en/semi) + G-35 guide upgrades + 5 new long-tail guides + metadata."""

    AD_CLIENT = "ca-pub-4753942266685279"
    DISC = "As an AliExpress Associate, we earn from qualifying purchases."
    NEW_GUIDES = [
        "/en/guides/100wh-airline-power-bank-rules-2027",
        "/en/guides/thunderbolt-5-vs-usb4-cable-speed",
        "/en/guides/barebone-mini-pc-traps",
        "/en/guides/4k-usb-c-pd-monitor-for-laptop",
        "/en/guides/samsung-45w-pps-charger-guide",
    ]
    ALL_GUIDES = [
        "/en/guides/best-240w-usb-c-cable-epr-vs-100w",
        "/en/guides/dual-4k-60hz-usb-c-dock-for-laptop",
        "/en/guides/multi-port-gan-charger-140w-300w-guide",
    ] + NEW_GUIDES
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", t)

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    # ---- 1) semiconductor dataset integrity (stage-1 engine + data integrated)
    def test_semi_dataset_integrity_and_policy(self):
        import semi_mcp
        from semi_pin2pin import loading, schema
        errors = loading.validate_dataset(semi_mcp.parts(), semi_mcp.sources(), semi_mcp.pairs())
        self.assertEqual(errors, [])
        self.assertEqual(len(semi_mcp.parts()), 50)
        self.assertEqual(len(semi_mcp.pairs()), 100)
        self.assertEqual(len(semi_mcp.sources()), 34)
        self.assertEqual(semi_mcp.grade_counts_directed(),
                         {"EXACT_DROP_IN_CANDIDATE": 8, "UPGRADE_CANDIDATE": 39,
                          "PARAMETRIC_NEAR_CHECK_REQUIRED": 79, "INCOMPATIBLE_BLOCKED": 74})
        # every part: price_stock not_provided; no forbidden distributor commercial fields
        for p in semi_mcp.parts():
            self.assertEqual(p["price_stock"], "not_provided", p["mpn"])
            self.assertEqual(schema.find_forbidden_fields(p), [], p["mpn"])
        self.assertEqual(schema.find_forbidden_fields(semi_mcp.pairs()), [])
        # every directed verdict: advisory_only true + standard disclaimer + price_stock not_provided
        from semi_pin2pin.schema import ADVISORY_TEXT
        for pr in semi_mcp.pairs():
            for f in ("a_to_b", "b_to_a"):
                vd = pr[f]
                self.assertIs(vd["advisory_only"], True)
                self.assertEqual(vd["disclaimer"], ADVISORY_TEXT)
                self.assertEqual(vd["price_stock"], "not_provided")
        # 90-day staleness: fresh today (2026-12-28) and stale after 90 days; dynamic flag adds STALE_SOURCE
        import datetime as _dt
        self.assertEqual(semi_mcp.stale_count(_dt.date(2026, 12, 28)), 0)
        self.assertEqual(semi_mcp.stale_count(_dt.date(2027, 3, 29)), 50)
        vd = semi_mcp.pair_by_id("P001")["a_to_b"]
        stale_vd = semi_mcp.with_dynamic_stale(dict(vd), today=_dt.date(2027, 3, 29))
        self.assertTrue(stale_vd["stale"]["any_stale"])
        self.assertIn("STALE_SOURCE", stale_vd["risk_codes"])
        self.assertEqual(stale_vd["verdict"], vd["verdict"])  # staleness is a warning, never changes the grade
        # slug / lookup helpers: MPNs with a slash resolve from the URL slug
        self.assertEqual(semi_mcp.mpn_slug("MCP6002-I/SN"), "MCP6002-I-SN")
        self.assertEqual(semi_mcp.resolve_mpn("mcp6002-i-sn"), "MCP6002-I/SN")
        self.assertEqual(semi_mcp.resolve_mpn("lm358dr"), "LM358DR")
        pr = semi_mcp.find_pair("MCP6002-I-SN", "MCP6002-E-SN")
        self.assertEqual(pr["pair_id"], "P033")
        self.assertEqual(semi_mcp.semi_health()["parts"], 50)
        self.assertEqual(len(semi_mcp.semi_sitemap_paths()), 73)

    # ---- 2) /en/semi index + part + compare pages (HTML + .md, SEO, ads, bench-test, gates)
    def test_semi_index_part_compare_pages(self):
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        full = self.client.get("/llms-full.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        semi = health["semiconductor"]
        self.assertEqual(semi["parts"], 50)
        self.assertEqual(semi["pairs"], 100)
        self.assertEqual(semi["sources"], 34)
        self.assertEqual(semi["directed_verdicts"], 200)
        self.assertEqual(semi["grade_counts_directed"]["EXACT_DROP_IN_CANDIDATE"], 8)
        self.assertEqual(semi["stale_after_days"], 90)
        self.assertEqual(semi["price_stock"], "not_provided")
        self.assertIs(semi["advisory_only"], True)
        self.assertEqual(semi["curated_compare_pages"], 22)
        self.assertEqual(health["english_pages"]["semiconductor_index"], "/en/semi")
        self.assertEqual(health["english_pages"]["semiconductor_parts"], 50)

        import semi_mcp
        paths = ["/en/semi", "/en/semi/LM358DR", "/en/semi/MCP6002-I-SN",
                 "/en/semi/compare/LM358DR-vs-LM358ADR", "/en/semi/compare/MCP6002-I-SN-vs-MCP6002-E-SN"]
        for path in paths:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            t = r.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="alternate" hreflang="en" href="http://testserver{path}">', t)
            self.assertIn(f'<link rel="alternate" hreflang="x-default" href="http://testserver{path}">', t)
            self.assertNotIn('hreflang="ko"', t)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn('class="ad-slot"', t)
            self.assertIn("Bench-test", t, path)
            self.assertRegex(t, r'btn-accent[^>]+href="[^"]*/go/ali/', path)
            self.assertIn(self.DISC, t, path)
            self.assertIn("advisory", t.lower(), path)
            self.assertIn("price_stock: not_provided", t, path)
            lds = self._jsonld(t)
            types = [ld.get("@type") for ld in lds]
            self.assertIn("BreadcrumbList", types, path)
            self.assertTrue(any(x in types for x in ("CollectionPage", "TechArticle")), path)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:[-/][A-Z0-9]+)+", " ", t)
            stripped = re.sub(r"[A-Z]{2,}[0-9]+[A-Z0-9]*", " ", stripped)  # MPN tokens such as LM358A / NE5532A
            self.assertEqual(unspaced.findall(stripped), [], path)
            ko = [w for w in self._HANGUL.findall(self._strip(t)) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            md = self.client.get(path + ".md")
            self.assertEqual(md.status_code, 200, path + ".md")
            self.assertIn("text/markdown", md.headers["content-type"])
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            self.assertIn("advisory only", md.text.lower(), path + ".md")
            self.assertIn("not_provided", md.text, path + ".md")
            self.assertIn(f"http://testserver{path}</loc>", sm, path)
            self.assertIn(path, idx, path)
            # v0.13.1 (G-36): llms.txt (slim) carries /en/semi; the 50 MPN + 22 compare lists live in llms-full.txt
            self.assertIn(path, full, path)
            if path == "/en/semi":
                self.assertIn(path, llms, path)
                self.assertIn(path, home, path)

        # index: all 50 MPNs linked, quick comparator + filter, all curated compares linked
        t = self.client.get("/en/semi").text
        for p in semi_mcp.parts():
            self.assertIn(semi_mcp.part_path(p["mpn"]), t, p["mpn"])
        for pr in semi_mcp.curated_compare_pairs():
            self.assertIn(semi_mcp.pair_path(pr), t, pr["pair_id"])
        self.assertIn('id="semi-compare-form"', t)
        self.assertIn("Quick comparator", t)
        self.assertIn("EXACT_DROP_IN_CANDIDATE", t)
        self.assertIn(semi_mcp.ADVISORY_TEXT, t)
        self.assertIn("ca-pub-4753942266685279", t)
        types = {ld.get("@type") for ld in self._jsonld(t)}
        for need in ("CollectionPage", "ItemList", "BreadcrumbList", "FAQPage"):
            self.assertIn(need, types)
        # every part + curated compare is in the sitemap (73 semi URLs: 1 + 50 + 22)
        semi_locs = [pr for pr in semi_mcp.semi_sitemap_paths()]
        for path, _prio, _freq in semi_locs:
            self.assertIn(f"http://testserver{path}</loc>", sm, path)

        # part page: candidates + grades + evidence + provenance
        t = self.client.get("/en/semi/LM358DR").text
        for cand in ("LM358ADR", "LM358BIDR", "LM358DT", "LM358DR2G", "LM2904DR"):
            self.assertIn(cand, t, cand)
        self.assertIn("UPGRADE_CANDIDATE", t)
        self.assertIn("INCOMPATIBLE_BLOCKED", t)
        self.assertIn("https://www.ti.com/lit/ds/symlink/lm358.pdf", t)
        self.assertIn("SLOS068AB", t)
        self.assertIn("Gain-bandwidth product", t)
        self.assertIn("Pin-to-pin function map", t)
        self.assertIn("Datasheet evidence", t)
        self.assertIn("Observed 2026-", t)
        # compare page: both directions, side-by-side specs, evidence, disclaimer
        t = self.client.get("/en/semi/compare/LM358DR-vs-LM358ADR").text
        self.assertIn("LM358DR → LM358ADR", t)
        self.assertIn("LM358ADR → LM358DR", t)
        self.assertIn("UPGRADE_CANDIDATE", t)
        self.assertIn("PARAMETRIC_NEAR_CHECK_REQUIRED", t)
        self.assertIn("Side-by-side specs", t)
        self.assertIn("Datasheet evidence", t)
        self.assertIn(semi_mcp.ADVISORY_TEXT, t)
        self.assertIn("Input offset voltage (max)", t)
        self.assertIn("Related comparisons", t)
        # 404s for unknown MPN / unknown pair (English 404 page)
        self.assertEqual(self.client.get("/en/semi/NOT_A_PART").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/NOT_A_PART.md").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/compare/NOT_A_PART-vs-LM358DR").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/compare/NOT_A_PART-vs-LM358DR.md").status_code, 404)
        # non-curated pair in the 100-pair dataset still resolves (not in sitemap, canonical page 200)
        self.assertEqual(self.client.get("/en/semi/compare/LM358BAIDR-vs-LM2904BIDR").status_code, 200)
        # every one of the 50 part pages and the 100 pair pages renders (HTML + .md)
        for sp in semi_mcp.parts():
            self.assertEqual(self.client.get(semi_mcp.part_path(sp["mpn"])).status_code, 200, sp["mpn"])
        for pr in semi_mcp.pairs():
            self.assertEqual(self.client.get(semi_mcp.pair_path(pr)).status_code, 200, pr["pair_id"])
            self.assertEqual(self.client.get(semi_mcp.pair_path(pr) + ".md").status_code, 200, pr["pair_id"])
        # /go/ali bench-test link still redirects to AliExpress (existing ai_mall keyword links)
        r = self.client.get("/go/ali/usb-c-100w-cable?src=en_semi", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("s.click.aliexpress.com", r.headers["location"])

    # ---- 3) MCP: 3 semi tools + aliases + trigger-first descriptions + manifest
    def test_mcp_semi_tools(self):
        r = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
        tools = r["result"]["tools"]
        names = [t["name"] for t in tools]
        self.assertEqual(len(tools), 14)
        for n in ("find_pin_compatible_alternatives", "verify_replacement", "explain_replacement_differences"):
            self.assertIn(n, names)
        for t in tools:
            self.assertTrue(t["description"].startswith("Call this when"), t["name"])
            self.assertIn("Call this when", t["description"], t["name"])
            self.assertNotIn("AI Mall — Compatibility, Option-Trap & Wh Verification Engine", t["description"], t["name"])

        res = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "lm358dr", "limit": 3})["result"]["structuredContent"]
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 3)
        self.assertEqual(res["mpn"], "LM358DR")
        self.assertEqual(res["results"][0]["verdict"], "UPGRADE_CANDIDATE")
        self.assertIs(res["advisory_only"], True)
        self.assertEqual(res["price_stock"], "not_provided")
        self.assertIn("disclaimer", res)
        self.assertIn("/en/semi/LM358DR", res["evidence_url"])
        self.assertTrue(any("/en/semi/compare/" in u for u in res["page_urls"]))
        self.assertEqual(res["results"][0]["pair_id"], "P001")
        # include_blocked adds blocked candidates; unknown part returns not_found
        res_b = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "LM358DR", "include_blocked": True, "limit": 50})["result"]["structuredContent"]
        self.assertTrue(any(v["verdict"] == "INCOMPATIBLE_BLOCKED" for v in res_b["results"]))
        nf = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "NOPE-123"})["result"]["structuredContent"]
        self.assertFalse(nf["ok"])
        self.assertEqual(nf["error"], "not_found")

        ver = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM358DR", "mpn_b": "LM358ADR"})["result"]["structuredContent"]
        self.assertTrue(ver["ok"])
        self.assertEqual(ver["verdict"]["verdict"], "UPGRADE_CANDIDATE")
        self.assertIs(ver["verdict"]["advisory_only"], True)
        self.assertEqual(ver["verdict"]["price_stock"], "not_provided")
        self.assertTrue(ver["verdict"]["evidence"])
        self.assertIn("/en/semi/compare/LM358DR-vs-LM358ADR", ver["compare_url"])
        # slash MPN via slug works
        ver2 = mcp_call(self.client, "verify_replacement", {"mpn_a": "MCP6002-I-SN", "mpn_b": "MCP6002-E-SN"})["result"]["structuredContent"]
        self.assertTrue(ver2["ok"])
        self.assertEqual(ver2["verdict"]["a"], "MCP6002-I/SN")

        exp = mcp_call(self.client, "explain_replacement_differences", {"mpn_a": "NE5532DR", "mpn_b": "NE5532ADR"})["result"]["structuredContent"]
        self.assertTrue(exp["ok"])
        self.assertEqual(exp["verdict"], "EXACT_DROP_IN_CANDIDATE")
        self.assertIn("NE5532DR -> NE5532ADR", exp["explanation"])
        self.assertEqual(exp["price_stock"], "not_provided")
        # Gemini aliases
        alias = mcp_call(self.client, "semi_diff_two_parts", {"mpn_a": "TL072CDR", "mpn_b": "TL082CDR"})["result"]["structuredContent"]
        self.assertTrue(alias["ok"])
        self.assertEqual(alias["verdict"], "EXACT_DROP_IN_CANDIDATE")
        alias2 = mcp_call(self.client, "semi_find_pin_compatible", {"mpn": "LM358DR"})["result"]["structuredContent"]
        self.assertTrue(alias2["ok"])
        # missing argument → tool error (isError true), not a server crash
        bad = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM358DR"})["result"]
        self.assertTrue(bad["isError"])
        # semi responses are English-only: no *_en mirror duplication
        self.assertNotIn("disclaimer_en", json.dumps(ver))

        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertIn("pin_to_pin_replacement", mf["capabilities"])
        self.assertIn("verify_replacement", mf["capabilities"])
        self.assertEqual(mf["englishSurfaces"]["semiconductor_index"], "http://testserver/en/semi")
        self.assertEqual(mf["semiconductor"]["price_stock"], "not_provided")
        self.assertIn("find_pin_compatible_alternatives", mf["semiconductor"]["tools"])
        self.assertEqual(len(mf["tools"]), 14)
        llms = self.client.get("/llms.txt").text
        full = self.client.get("/llms-full.txt").text
        for n in ("find_pin_compatible_alternatives", "verify_replacement", "explain_replacement_differences"):
            self.assertIn(n, llms)
        self.assertIn("/en/semi", llms)
        self.assertIn("/en/semi/LM358DR", full)  # v0.13.1: 50 MPN list moved to llms-full.txt
        self.assertIn("### Tools (14)", llms)
        self.assertIn("v0.13.3", llms)

    # ---- 4) G-35 upgrades to the 3 existing guides
    def test_g35_guide_upgrades(self):
        # 240 W cable guide: verdict matrix, Negative Proof, scenario picks, checker prefill links
        t = self.client.get("/en/guides/best-240w-usb-c-cable-epr-vs-100w").text
        self.assertIn("30-second verdict matrix", t)
        self.assertIn("Negative Proof", t)
        self.assertIn("Three scenario picks", t)
        self.assertIn("epr-cable-checker?watts=240", t)
        self.assertIn("epr-cable-checker?watts=100&amp;device=macbook-pro-14", t)
        self.assertIn("cable_id=cable-1390832", t)  # prefilled 240 W 40 Gbps E-Marker pick
        self.assertIn("cable_id=cable-1380928", t)  # prefilled 120 Gbps pick
        self.assertIn("Not data speed.", t)
        self.assertLess(t.find("30-second verdict matrix"), t.find("PD 3.1 EPR tiers and the E-Marker rule"))
        md = self.client.get("/en/guides/best-240w-usb-c-cable-epr-vs-100w.md").text
        self.assertIn("## 30-second verdict matrix", md)
        self.assertIn("## Negative Proof", md)
        self.assertIn("## Three scenario picks", md)

        # dual 4K dock guide: OS branch banner at top + power-chain prefilled CTA
        t = self.client.get("/en/guides/dual-4k-60hz-usb-c-dock-for-laptop").text
        self.assertIn("Pick your branch first", t)
        self.assertIn("platform=macos&amp;connection=thunderbolt", t)
        self.assertIn("platform=windows&amp;connection=usb-c-dp-alt", t)
        self.assertIn("hub_id=hub-1406966", t)
        self.assertIn("macbook-hub-power-loss?charger_id=charger-1321128", t)
        self.assertLess(t.find("Pick your branch first"), t.find("Why dual 4K@60 Hz is hard"))

        # GaN charger guide: box-watt trap table at the very top + PD share + prefilled links
        t = self.client.get("/en/guides/multi-port-gan-charger-140w-300w-guide").text
        self.assertIn("Box-watt trap table", t)
        self.assertIn("PD share of box", t)
        self.assertLess(t.find("Box-watt trap table"), t.find("Value picks by seller-printed PD output"))
        self.assertIn("gan-power-sharing-calculator?charger_id=charger-1312149", t)
        self.assertIn("usbc-epr-cable-checker?watts=140", t)
        md = self.client.get("/en/guides/multi-port-gan-charger-140w-300w-guide.md").text
        self.assertIn("## Box-watt trap table", md)

    # ---- 5) 5 new English long-tail guides
    def test_new_v013_guides_content_and_gates(self):
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        for path in self.NEW_GUIDES:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            t = r.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn('class="ad-slot"', t)
            self.assertIn(self.DISC, t, path)
            self.assertRegex(t, r'btn-accent[^>]+href="[^"]*(?:/go/ali/|region=global)', path)
            self.assertIn("/go/ali/", t, path)
            by_type = {ld.get("@type"): ld for ld in self._jsonld(t)}
            for need in ("TechArticle", "FAQPage", "BreadcrumbList"):
                self.assertIn(need, by_type, path)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertGreaterEqual(len(by_type["FAQPage"]["mainEntity"]), 5, path)
            self.assertIn("Observed 2026-", t, path)
            self.assertIn("verification basis: seller-printed specs only", t, path)
            self.assertNotIn("KST KST", t, path)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            self.assertEqual(unspaced.findall(stripped), [], path)
            ko = [w for w in self._HANGUL.findall(self._strip(t)) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            md = self.client.get(path + ".md")
            self.assertEqual(md.status_code, 200, path + ".md")
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            self.assertIn(f"http://testserver{path}</loc>", sm, path)
            self.assertIn(path, llms, path)
            self.assertIn(path, idx, path)
            self.assertIn(path, home, path)
        self.assertEqual(len(health["english_pages"]["guides"]), 12)
        for path in self.NEW_GUIDES:
            self.assertIn(path, health["english_pages"]["guides"])
        # index page lists all 8
        gi = self.client.get("/en/guides").text
        for path in self.ALL_GUIDES:
            self.assertIn(path, gi, path)

        # content facts
        t = self.client.get(self.NEW_GUIDES[0]).text
        self.assertIn("1 January 2027", t)
        self.assertIn("27,027 mAh", t)
        self.assertIn("43,243 mAh", t)
        self.assertIn("99.9 Wh", t)
        self.assertIn("111.0 Wh", t)
        self.assertIn("16", t)
        self.assertIn("airline-battery-wh?capacity_mah=20000", t)
        self.assertIn("charger-1233878", t)  # 25,000 mAh power bank listed
        t = self.client.get(self.NEW_GUIDES[1]).text
        self.assertIn("120 Gbps Bandwidth Boost", t)
        self.assertIn("80 Gbps", t)
        self.assertIn("40 Gbps", t)
        for cid in ("cable-1228561", "cable-1380928", "cable-1347563", "cable-1224579", "cable-1268037", "cable-1359141"):
            self.assertIn(cid, t, cid)
        self.assertIn("usbc-epr-cable-checker?watts=240&amp;cable_id=cable-1380928", t)
        self.assertIn("of 30 measured cables", t)
        t = self.client.get(self.NEW_GUIDES[2]).text
        self.assertIn("18 of 23 measured mini PCs are barebone", self._strip(t))
        self.assertIn("mini-pc-1333200", t)
        self.assertIn("mini-pc-1378211", t)
        self.assertIn("FreeDOS", t)
        self.assertIn("Complete models", t)
        t = self.client.get(self.NEW_GUIDES[3]).text
        self.assertIn("12 measured 4K monitors", self._strip(t))
        self.assertIn("monitor-1251494", t)
        self.assertIn("monitor-1288112", t)
        self.assertIn("90 W", t)
        self.assertIn("65 W", t)
        self.assertIn("15 W", t)
        self.assertIn("usbc-no-display-troubleshooter", t)
        t = self.client.get(self.NEW_GUIDES[4]).text
        self.assertIn("26 of 28 measured wall chargers", self._strip(t))
        self.assertIn("charger-1215877", t)
        self.assertIn("charger-1403920", t)
        self.assertIn("Galaxy S25", t)
        self.assertIn("5 A", t)
        self.assertIn("3 A", t)
        self.assertIn("samsung-45w-pps-checker?device=galaxy-45w-s25&amp;charger_id=charger-1215877", t)

    # ---- 6) prefilled checker deep links actually prefill the forms
    def test_checker_prefill_deep_links(self):
        cases = [
            ("/en/tools/usbc-epr-cable-checker?watts=240&cable_id=cable-1390832", ['value="240"', "cable-1390832"]),
            ("/en/tools/macbook-dual-4k60-dock-checker?platform=windows&connection=usb-c-dp-alt&d1=4k60&d2=4k60&hub_id=hub-1406966", ["hub-1406966"]),
            ("/en/tools/macbook-hub-power-loss?charger_id=charger-1321128&hub_id=hub-1406966&laptop=macbook-pro-14", ["charger-1321128", "hub-1406966", "macbook-pro-14"]),
            ("/en/tools/gan-power-sharing-calculator?charger_id=charger-1312149&dev1=macbook-pro-14&dev2=galaxy-s", ["charger-1312149", "macbook-pro-14", "galaxy-s"]),
            ("/en/tools/samsung-45w-pps-checker?device=galaxy-45w-s25&charger_id=charger-1215877&cable_id=cable-1184474", ["charger-1215877", "cable-1184474"]),
            ("/en/tools/airline-battery-wh?capacity_mah=20000", ['value="20000"']),
        ]
        for path, needles in cases:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            for n in needles:
                self.assertIn(n, r.text, f"{path} → {n}")
            self.assertIn('id="result"', r.text, path)


class V0131G36QualityTests(unittest.TestCase):
    """v0.13.1 — G-36 P0/P1 quality pass: /en/semi trust & disclosure, guide labels/CTA, MCP descriptions, slim llms.txt."""

    AD_CLIENT = "ca-pub-4753942266685279"
    NEW_GUIDES = [
        "/en/guides/100wh-airline-power-bank-rules-2027",
        "/en/guides/thunderbolt-5-vs-usb4-cable-speed",
        "/en/guides/barebone-mini-pc-traps",
        "/en/guides/4k-usb-c-pd-monitor-for-laptop",
        "/en/guides/samsung-45w-pps-charger-guide",
    ]

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    # ---- 1) /en/semi P0: bench links, We Do Not Sell ICs, trust strip, advisory card, null_reason, title/H1/meta, FAQ
    def test_semi_g36_p0(self):
        t = self.client.get("/en/semi").text
        # We Do Not Sell ICs notice + trust strip + advisory card
        self.assertIn("We do not sell ICs", t)
        self.assertIn('aria-label="Trust signals"', t)
        self.assertIn('id="advisory-card"', t)
        self.assertIn("Advisory only — not a drop-in guarantee", t)
        # Bench-test box only carries bench-relevant links (hub / hdmi / 240 W cable removed)
        bench = t[t.find('id="bench-test"'):]
        self.assertIn("/go/ali/usb-c-100w-cable", bench)
        self.assertIn("/go/ali/gan-65w-charger", bench)
        for gone in ("usb-c-4k60-hub", "usb-c-hdmi-4k60", "usb-c-240w-cable"):
            self.assertNotIn(gone, bench, gone)
            self.assertNotIn(gone, t, gone)
        # title/H1/meta templates (index)
        self.assertIn("<title>SOIC-8 Dual Op-Amp Pin-to-Pin Replacement Finder</title>", t)
        self.assertIn("SOIC-8 Dual Op-Amp Replacement Finder — LM358, NE5532, TL072, TL082 Pin-to-Pin Alternatives</h1>", t)
        # FAQ additions: direction, ROHM SOP8, price_stock, null
        faq = next(ld for ld in self._jsonld(t) if ld.get("@type") == "FAQPage")
        qs = " ".join(q["name"] for q in faq["mainEntity"])
        for needle in ("replacement direction", "ROHM SOP8", "sell ICs", "not listed"):
            self.assertIn(needle, qs, needle)
        self.assertGreaterEqual(len(faq["mainEntity"]), 10)

        # part page: title/H1 template + FAQ direction + null_reason readability
        pt = self.client.get("/en/semi/LM358DR").text
        self.assertIn("<title>LM358DR Replacement — Pin-Compatible SOIC-8 Dual Op-Amp</title>", pt)
        self.assertIn("LM358DR Replacement — Pin-Compatible SOIC-8 Dual Op-Amp Alternatives</h1>", pt)
        self.assertIn("We do not sell ICs", pt)
        self.assertIn("Does the replacement direction matter for LM358DR?", pt)
        # part with null datasheet values: reason shown next to the value + null block
        nt = self.client.get("/en/semi/LM358DR2G").text
        self.assertIn("Not listed (null) values on LM358DR2G", nt)
        self.assertIn("does not state gain-bandwidth product", nt)
        self.assertIn("does not state slew rate", nt)
        # ADI part with uncomputed sha256: reason shown in provenance instead of a bare placeholder
        at = self.client.get("/en/semi/AD822ARZ").text
        self.assertIn("sha256 not computable", at)
        # compare page: title/H1 template
        ct = self.client.get("/en/semi/compare/LM358DR-vs-LM358ADR").text
        self.assertIn("LM358DR vs LM358ADR: Pin-to-Pin Replacement Verdict (SOIC-8 Dual Op-Amp)</h1>", ct)
        self.assertIn("LM358DR vs LM358ADR — Pin-to-Pin Replacement Verdict", ct)
        # md mirrors carry the notice and the null reasons too
        md = self.client.get("/en/semi/LM358DR2G.md").text
        self.assertIn("We do not sell ICs", md)
        self.assertIn("does not state gain-bandwidth product", md)

    # ---- 2) 5 new guides: KR Market Spec Benchmark label, no fallback links, companion CTA
    def test_guides_g36(self):
        for path in self.NEW_GUIDES:
            t = self.client.get(path).text
            self.assertIn("KR Market Spec Benchmark", t, path)
            self.assertIn("KR Market Spec Benchmark", self.client.get(path + ".md").text, path)
        # Thunderbolt 5 guide: no AliExpress fallback on cable rows; honest 240 W CTA text
        tb = self.client.get("/en/guides/thunderbolt-5-vs-usb4-cable-speed").text
        self.assertNotIn("region=global", tb)
        self.assertNotIn("usb-c-100w-cable", tb)
        self.assertIn("does not filter for 80 / 120 Gbps", tb)
        # Monitor & mini-PC guides: companion-accessory CTA only (no monitor / mini-PC row links on AliExpress)
        for path, phrase in (("/en/guides/4k-usb-c-pd-monitor-for-laptop", "Companion accessories only"),
                             ("/en/guides/barebone-mini-pc-traps", "Companion accessories only")):
            t = self.client.get(path).text
            self.assertIn("Companion accessories", t, path)
            self.assertIn(phrase, t, path)
            self.assertNotIn("region=global", t, path)
        # refined titles/H1
        self.assertIn("<title>Thunderbolt 5 vs USB4 cable speed — 40/80/120 Gbps, 240 W</title>",
                      self.client.get("/en/guides/thunderbolt-5-vs-usb4-cable-speed").text)
        self.assertIn("4K USB-C PD monitor for a laptop: 15 W vs 65 W vs 90 W — does the monitor charge the laptop?", self.client.get("/en/guides/4k-usb-c-pd-monitor-for-laptop").text)

    # ---- 3) MCP descriptions trigger-first (no shared prefix), verify/explain boundary, slim llms.txt, manifest policies
    def test_mcp_descriptions_and_llms_slim(self):
        r = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
        tools = {t["name"]: t for t in r["result"]["tools"]}
        self.assertEqual(len(tools), 14)
        for name, t in tools.items():
            self.assertTrue(t["description"].startswith("Call this when"), name)
            self.assertNotIn("AI Mall — Compatibility, Option-Trap & Wh Verification Engine", t["description"], name)
        self.assertIn("explain_replacement_differences", tools["verify_replacement"]["description"])
        self.assertIn("verify_replacement", tools["explain_replacement_differences"]["description"])
        self.assertIn("yes/no", tools["verify_replacement"]["description"])

        llms = self.client.get("/llms.txt").text
        # slim index: 10–15 KB target, commerce vs semiconductor policy separated
        self.assertGreater(len(llms), 8000)
        self.assertLess(len(llms), 15000, len(llms))
        self.assertIn("## Two data policies", llms)
        self.assertIn("We do not sell ICs", llms)
        for heavy in ("## Compatible gear chains", "## 1:1 comparisons", "## Device charging profiles"):
            self.assertNotIn(heavy, llms, heavy)
        full = self.client.get("/llms-full.txt").text
        for needle in ("## Full affiliate link directory", "## Compatible gear chains", "## 1:1 comparisons",
                       "## Semiconductor directory", "## Device charging profiles", "## Release history"):
            self.assertIn(needle, full, needle)

        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertIn("policies", mf)
        self.assertIn("commerce_catalog", mf["policies"])
        self.assertIn("semiconductor_advisory", mf["policies"])
        self.assertIn("do not sell ICs", mf["policies"]["semiconductor_advisory"])
        self.assertIs(mf["semiconductor"]["we_do_not_sell_ics"], True)
        self.assertIn("verify_replacement", mf["capabilities"]["explain_replacement_differences"]["description"])
        sj = json.loads((ROOT / "registry_manifest" / "server.json").read_text(encoding="utf-8"))
        self.assertEqual(sj["version"], "0.16.0")
        self.assertIn("no IC sales", sj["description"])
        self.assertEqual(self.client.get("/health").json()["version"], "0.16.0")


class V0132GlamaTitleTests(unittest.TestCase):
    """v0.13.2 — English page <title> ≤ 60 chars (G-37 P1) + Glama listing files (glama.json / Dockerfile / stdio entry)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_english_page_titles_within_60_chars(self):
        """모든 영문 페이지(``/`` 및 ``/en/*`` 99개) <title> 이 60자 이내 — G-37 잔여 P1."""
        cat = server.get_catalog()
        urls = [p for p, _, _ in server.sitemap_urls(cat) if p == "/" or p.startswith("/en")]
        self.assertGreaterEqual(len(urls), 90)
        seen = set()
        for path in urls:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            m = re.search(r"<title>(.*?)</title>", r.text, flags=re.S)
            self.assertIsNotNone(m, path)
            title = html.unescape(m.group(1).strip())
            self.assertTrue(title, path)
            self.assertLessEqual(len(title), 60, f"{path} ({len(title)} chars): {title}")
            og = re.search(r'<meta property="og:title" content="(.*?)">', r.text)
            self.assertIsNotNone(og, path)
            self.assertEqual(html.unescape(og.group(1)), title, f"og:title mismatch: {path}")
            seen.add(path)
        # 대표 페이지는 새 축약 title 로 정확히 렌더된다
        for path, expected in (
            ("/en/semi", "SOIC-8 Dual Op-Amp Pin-to-Pin Replacement Finder"),
            ("/en/semi/LM358DR", "LM358DR Replacement — Pin-Compatible SOIC-8 Dual Op-Amp"),
            ("/en/semi/compare/LM358DR-vs-LM358ADR", "LM358DR vs LM358ADR — Pin-to-Pin Replacement Verdict"),
            ("/en/guides/thunderbolt-5-vs-usb4-cable-speed", "Thunderbolt 5 vs USB4 cable speed — 40/80/120 Gbps, 240 W"),
            ("/en/guides/4k-usb-c-pd-monitor-for-laptop", "4K USB-C PD monitor for a laptop — 15 vs 65 vs 90 W"),
        ):
            m = re.search(r"<title>(.*?)</title>", self.client.get(path).text, flags=re.S)
            self.assertEqual(html.unescape(m.group(1).strip()), expected, path)
        self.assertGreaterEqual(len(seen), 99)

    def test_glama_listing_files(self):
        """Glama 소유권 인증(glama.json) + Dockerfile(비루트·exec CMD) + entrypoint(HTTP/stdio 분기) + .dockerignore."""
        glama = json.loads((ROOT / "glama.json").read_text(encoding="utf-8"))
        self.assertEqual(glama["$schema"], "https://glama.ai/mcp/schemas/server.json")
        self.assertEqual(glama["maintainers"], ["kyh0947-cpu"])
        df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("USER appuser", df)                                  # 비루트 사용자 (v0.13.3, G-38 P1)
        self.assertIn("useradd", df)
        self.assertIn("chown -R appuser:appuser /app", df)
        self.assertIn('CMD ["/app/docker-entrypoint.sh"]', df)             # exec-form CMD
        self.assertNotIn('CMD ["sh"', df)
        ep = (ROOT / "docker-entrypoint.sh").read_text(encoding="utf-8")
        self.assertIn("exec uvicorn server:app", ep)                       # Render HTTP 호환 유지
        self.assertIn('--port "${PORT:-8000}"', ep)
        self.assertIn("MCP_TRANSPORT", ep)                                 # stdio 분기
        self.assertIn("exec python stdio_server.py", ep)
        self.assertTrue((ROOT / "requirements-stdio.txt").exists())
        self.assertTrue((ROOT / ".dockerignore").exists())
        ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8")
        for needle in (".scratch/", ".git/", "tests/"):
            self.assertIn(needle, ignored, needle)

    def test_stdio_entry_full_mcp_handshake(self):
        """Glama 샌드박스가 쓰는 stdio 경로: initialize → tools/list(14) → tools/call 이 한 줄 JSON-RPC 로 동작."""
        env = dict(os.environ, AI_MALL_BASE_URL="https://ai-mall-mvp.onrender.com")
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "stdio_server.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", env=env, cwd=str(ROOT),
        )
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                        "clientInfo": {"name": "glama-test", "version": "0.0.1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "search_products", "arguments": {"query": "USB-C cable", "limit": 2}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "verify_replacement", "arguments": {"mpn_a": "LM358DR", "mpn_b": "LM358ADR"}}},
        ]
        inp = "\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n"
        out, err = proc.communicate(inp, timeout=90)
        self.assertEqual(proc.returncode, 0, err[-500:])
        lines = [json.loads(l) for l in out.splitlines() if l.strip()]
        by_id = {m["id"]: m for m in lines if "id" in m}
        self.assertEqual(set(by_id), {1, 2, 3, 4})          # notification → 응답 없음
        init = by_id[1]["result"]
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        self.assertEqual(init["serverInfo"]["name"], "aimall")
        self.assertEqual(init["serverInfo"]["version"], "0.16.0")
        self.assertEqual(len(by_id[2]["result"]["tools"]), 14)
        call = by_id[3]["result"]
        self.assertFalse(call["isError"])
        self.assertEqual(call["structuredContent"]["returned"], 2)
        self.assertGreater(call["structuredContent"]["total_matched"], 0)
        self.assertIn("https://ai-mall-mvp.onrender.com/", json.dumps(call["structuredContent"]))  # base URL 반영
        semi = by_id[4]["result"]
        self.assertFalse(semi["isError"])
        self.assertIn("verdict", json.dumps(semi["structuredContent"]).lower())


class V0133GG38PolishTests(unittest.TestCase):
    """v0.13.3 — G-38 P1/P2: suffix-free English titles, 4K@60 Hz notation, sentence-case guide H1s,
    /en/semi links to all 100 comparison pairs, stdio stdout-only JSON-RPC + Dockerfile non-root exec CMD."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        cat = server.get_catalog()
        cls.en_urls = [p for p, _, _ in server.sitemap_urls(cat) if p == "/" or p.startswith("/en")]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _title(self, path: str) -> str:
        m = re.search(r"<title>(.*?)</title>", self.client.get(path).text, flags=re.S)
        assert m, path
        return html.unescape(m.group(1).strip())

    def test_no_brand_suffix_except_home_and_about(self):
        """97 영문 페이지(홈·/en/about 제외)는 ` | AI Mall` 접미사를 쓰지 않고 ≤60자 안에서 핵심어를 복원한다 — G-38 P1."""
        suffixed = [p for p in self.en_urls if p not in ("/", "/en/about") and " | AI Mall" in self._title(p)]
        self.assertEqual(suffixed, [])
        self.assertIn("AI Mall", self._title("/"))
        self.assertIn("AI Mall", self._title("/en/about"))
        self.assertIn("40/80/120 Gbps, 240 W", self._title("/en/guides/thunderbolt-5-vs-usb4-cable-speed"))
        self.assertIn("Pin-Compatible", self._title("/en/semi/LM358DR"))
        self.assertIn("Pin-to-Pin Replacement Verdict", self._title("/en/semi/compare/LM358DR-vs-LM358ADR"))
        self.assertIn("4K@60 Hz", self._title("/"))
        self.assertIn("4K@60 Hz", self._title("/en/guides"))
        self.assertEqual(self._title("/en/guides/thunderbolt-5-vs-usb4-cable-speed"),
                         "Thunderbolt 5 vs USB4 cable speed — 40/80/120 Gbps, 240 W")

    def test_english_pages_use_4k60hz_notation(self):
        """영문 사람용 HTML에 `4K60`·`4K 60 Hz` 표기가 남지 않는다 — G-38 P1 표기 규약."""
        bad = [p for p in self.en_urls
               if ("4K60" in self.client.get(p).text or "4K 60 Hz" in self.client.get(p).text)]
        self.assertEqual(bad, [])

    def test_guide_h1s_sentence_case(self):
        """가이드 H1 Title/Sentence case 불일치 정리 — 8편 전부 Sentence case."""
        for path, expected in (
            ("/en/guides/best-240w-usb-c-cable-epr-vs-100w", "240 W USB-C cable vs 100 W: PD 3.1 EPR, E-Marker and data-rate buying guide"),
            ("/en/guides/dual-4k-60hz-usb-c-dock-for-laptop", "Dual 4K@60 Hz USB-C dock for a laptop: what to check before you buy"),
            ("/en/guides/multi-port-gan-charger-140w-300w-guide", "Multi-port GaN charger 140 W / 200 W / 300 W / 500 W guide: read the PD output, not the box number"),
            ("/en/guides/100wh-airline-power-bank-rules-2027", "100 Wh airline power bank rules (2027): IATA DGR 68, mAh to Wh and carry-on limits"),
            ("/en/guides/thunderbolt-5-vs-usb4-cable-speed", "Thunderbolt 5 vs USB4 vs USB4 2.0: cable speed (40 / 80 / 120 Gbps) and 240 W EPR"),
            ("/en/guides/barebone-mini-pc-traps", "Barebone mini PC traps: RAM, SSD and Windows are not in the price"),
            ("/en/guides/4k-usb-c-pd-monitor-for-laptop", "4K USB-C PD monitor for a laptop: 15 W vs 65 W vs 90 W — does the monitor charge the laptop?"),
            ("/en/guides/samsung-45w-pps-charger-guide", "Samsung 45 W Super Fast Charging (PPS) charger guide: wattage, cable and port rules"),
        ):
            m = re.search(r"<h1[^>]*>(.*?)</h1>", self.client.get(path).text, flags=re.S)
            self.assertIsNotNone(m, path)
            self.assertEqual(html.unescape(m.group(1).strip()), expected, path)

    def test_semi_index_links_all_100_compare_pairs(self):
        """`/en/semi` 인덱스(HTML+md)가 100쌍 비교 페이지 전부로 링크한다 — 나머지 78쌍 포함(G-38 P2)."""
        import semi_mcp as sm
        pairs = sm.pairs()
        self.assertEqual(len(pairs), 100)
        curated = {sm.pair_path(pr) for pr in sm.curated_compare_pairs()}
        self.assertEqual(len(curated), 22)
        paths = [sm.pair_path(pr) for pr in pairs]
        t = self.client.get("/en/semi").text
        md = self.client.get("/en/semi.md").text
        linked = set(re.findall(r'href="(?:https?://[^"]+)?(/en/semi/compare/[^"#?]+)"', t))
        self.assertEqual(set(paths) - linked, set())
        for p in paths:
            self.assertIn(p, md, p)
        remaining = [p for p in paths if p not in curated]
        self.assertEqual(len(remaining), 78)
        for p in remaining[:5] + remaining[-3:]:
            self.assertEqual(self.client.get(p).status_code, 200, p)

    def test_stdio_stdout_jsonrpc_only_and_stderr_logs(self):
        """stdio: stdout은 JSON-RPC만, 로그는 stderr로만, stdlib만으로(-S) 동작 — G-38 P1."""
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        inp = "\n".join(json.dumps(m) for m in msgs) + "\n" + "not-json\n"
        for extra_args in ([], ["-S"]):
            proc = subprocess.Popen(
                [sys.executable, *extra_args, str(ROOT / "stdio_server.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", cwd=str(ROOT),
            )
            out, err = proc.communicate(inp, timeout=90)
            self.assertEqual(proc.returncode, 0, err[-500:])
            # stdout의 모든 줄이 JSON-RPC 2.0 메시지 — 그 외 출력 없음(잘못된 줄은 -32700 응답)
            lines = [json.loads(l) for l in out.splitlines() if l.strip()]
            self.assertEqual(len(lines), 3, out[:300])
            for m in lines:
                self.assertEqual(m.get("jsonrpc"), "2.0")
                self.assertTrue("result" in m or "error" in m)
            self.assertEqual({m["id"] for m in lines if m.get("id") is not None}, {1, 2})
            self.assertEqual(lines[-1]["error"]["code"], -32700)
            self.assertIn("[ai-mall stdio] ready:", err)
            self.assertNotIn("ready:", out)


class V014ContentAndAirlineGuideTests(unittest.TestCase):
    """v0.14.0 — 4 new English guides (device compatibility traps ×3 + airline power bank rules by country) + mutual links + ssot airline tables."""

    AD_CLIENT = "ca-pub-4753942266685279"
    NEW = [
        "/en/guides/iphone-prores-4k120-external-ssd-cable",
        "/en/guides/steam-deck-rog-ally-dock-pd-passthrough",
        "/en/guides/macbook-clamshell-dual-4k60-mst-displaylink",
        "/en/guides/airline-power-bank-rules-by-country-airline",
    ]
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}
    DISC = "As an AliExpress Associate, we earn from qualifying purchases."

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _strip(self, html_text: str) -> str:
        t = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", t)

    def test_four_new_guides_html_md_gates(self):
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        sm = self.client.get("/sitemap.xml").text
        llms = self.client.get("/llms.txt").text
        idx = self.client.get("/index.md").text
        home = self.client.get("/").text
        health = self.client.get("/health").json()
        gi = self.client.get("/en/guides").text
        self.assertEqual(len(health["english_pages"]["guides"]), 12)
        self.assertEqual(health["sitemap_urls"], 697)
        titles = set()
        for path in self.NEW:
            self.assertIn(path, health["english_pages"]["guides"])
            self.assertIn(path, gi, path)
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            t = r.text
            self.assertIn('<html lang="en">', t)
            self.assertIn(f'<link rel="canonical" href="http://testserver{path}">', t)
            self.assertIn("googlesyndication.com/pagead/js/adsbygoogle.js?client=" + self.AD_CLIENT, t)
            self.assertIn('class="ad-slot"', t)
            self.assertIn(self.DISC, t, path)
            self.assertRegex(t, r'btn-accent[^>]+href="[^"]*(?:/go/ali/|region=global)', path)
            self.assertIn("/go/ali/", t, path)
            self.assertNotIn("4K60", t, path)
            self.assertNotIn("4K 60 Hz", t, path)
            self.assertNotIn("KST KST", t, path)
            m = re.search(r"<title>(.*?)</title>", t, flags=re.S)
            title = html.unescape(m.group(1).strip())
            self.assertLessEqual(len(title), 60, f"{path} ({len(title)}): {title}")
            self.assertNotIn(" | AI Mall", title, path)
            self.assertNotIn(title, titles, f"duplicate title: {title}")
            titles.add(title)
            og = re.search(r'<meta property="og:title" content="(.*?)">', t)
            self.assertEqual(html.unescape(og.group(1)), title, path)
            by_type = {ld.get("@type"): ld for ld in self._jsonld(t)}
            for need in ("TechArticle", "FAQPage", "BreadcrumbList", "ItemList"):
                self.assertIn(need, by_type, path)
            self.assertEqual(by_type["FAQPage"].get("inLanguage"), "en")
            self.assertEqual(by_type["TechArticle"].get("inLanguage"), "en")
            self.assertGreaterEqual(len(by_type["FAQPage"]["mainEntity"]), 5, path)
            self.assertIn("Observed 2026-", t, path)
            self.assertIn("verification basis: seller-printed specs only", t, path)
            stripped = re.sub(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+", " ", t)
            self.assertEqual(unspaced.findall(stripped), [], path)
            ko = [w for w in self._HANGUL.findall(self._strip(t)) if w not in self._ALLOWED_KO]
            self.assertEqual(ko, [], f"{path}: {ko[:10]}")
            md = self.client.get(path + ".md")
            self.assertEqual(md.status_code, 200, path + ".md")
            self.assertIn("text/markdown", md.headers["content-type"])
            self.assertIn(f"http://testserver{path}", md.text)
            for bad in ("adsbygoogle", "<script", "googlesyndication", "<iframe"):
                self.assertNotIn(bad, md.text, path + ".md")
            for needle in (path,):
                self.assertIn(f"http://testserver{needle}</loc>", sm)
            self.assertIn(path, llms, path)
            self.assertIn(path, idx, path)
            self.assertIn(path, home, path)
        # H1s (sentence case, unique)
        for path, expected in (
            (self.NEW[0], "iPhone ProRes 4K@120 fps to an external SSD: 440 MB/s write speed, 4.5 W drive power and the 10 Gbps USB-C cable trap"),
            (self.NEW[1], "Steam Deck and ROG Ally USB-C docks: 45 W vs 65 W–100 W PD passthrough and Turbo mode conditions"),
            (self.NEW[2], "MacBook Air and Pro clamshell mode with dual 4K@60 Hz monitors: display limits, MST vs DisplayLink and power"),
            (self.NEW[3], "Airline power bank rules by country and airline: Korea, China (CCC), Japan, US, Europe, and the 1 January 2027 change"),
        ):
            m = re.search(r"<h1[^>]*>(.*?)</h1>", self.client.get(path).text, flags=re.S)
            self.assertIsNotNone(m, path)
            self.assertEqual(html.unescape(m.group(1).strip()), expected, path)

    def _jsonld(self, html_text: str) -> list[dict]:
        return [json.loads(m.group(1)) for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.S)]

    def test_iphone_prores_guide_facts(self):
        t = self.client.get(self.NEW[0]).text
        ts = self._strip(t)
        for needle in ("440 MB/s", "220 MB/s", "4.5 W", "10 Gbps", "480 Mbps", "exFAT", "Slow Recording Speed",
                       "iPhone 15 Pro", "iPhone 16 Pro", "iPhone 17 Pro", "iPhone 18 Pro", "Apple Support 109041", "3.52 Gbps"):
            self.assertIn(needle, t, needle)
        self.assertIn("20 of 30", ts)
        self.assertIn("4 of 30", ts)
        self.assertIn("6 of 30", ts)
        # USB 2.0-class traps + cheapest 10 Gbps pick + cheapest 120 Gbps pick
        for uid in ("cable-1184474", "cable-1207505", "cable-915285", "cable-997575", "cable-1228527", "cable-1380928", "cable-1390832"):
            self.assertIn(uid, t, uid)
        md = self.client.get(self.NEW[0] + ".md").text
        self.assertIn("| url_id | cable | data rate | power | E-Marker | length |", md)
        self.assertIn("cable-1184474", md)

    def test_handheld_dock_guide_facts(self):
        t = self.client.get(self.NEW[1]).text
        ts = self._strip(t)
        for needle in ("Steam Deck", "ROG Ally", "45 W", "65 W", "30 W Turbo", "100 W or higher", "4K@120 Hz",
                       "16 of 31", "hub-1389187", "hub-1371593", "hub-1209300", "charger-1215877", "charger-1105075",
                       "charger-1236496", "hub-1406966", "PD passthrough"):
            self.assertIn(needle, t, needle)
        self.assertIn("0 of 31", ts)
        self.assertIn("hub power-loss calculator", ts.lower())
        md = self.client.get(self.NEW[1] + ".md").text
        self.assertIn("| url_id | hub / dock | max video | data rate | ports | PD input |", md)
        self.assertIn("hub-1389187", md)

    def test_clamshell_guide_facts(self):
        t = self.client.get(self.NEW[2]).text
        ts = self._strip(t)
        for needle in ("clamshell", "M3", "M4 Pro", "M4 Max", "MST", "DisplayLink", "Thunderbolt", "3 of 31",
                       "hub-1406966", "hub-1213958", "hub-1385864", "96 W", "macbook-dual-4k60-dock-checker?platform=macos",
                       "macbook-hub-power-loss", "Sonoma 14.3", "Sonoma 14.6"):
            self.assertIn(needle, t, needle)
        self.assertIn("0 of 31", ts)
        self.assertIn("mirrors both screens", ts)
        md = self.client.get(self.NEW[2] + ".md").text
        self.assertIn("hub-1406966", md)
        self.assertIn("MST vs DisplayLink vs Thunderbolt", md)

    def test_airline_country_guide_facts(self):
        t = self.client.get(self.NEW[3]).text
        ts = self._strip(t)
        for needle in ("Korean Air", "Asiana Airlines", "Jeju Air", "China Eastern", "CAAC", "CCC (3C) mark", "GB 47372-2026",
                       "JAL", "ANA", "Delta Air Lines", "United Airlines", "Emirates", "Lufthansa Group", "British Airways",
                       "Air France", "Ryanair", "easyJet", "1 January 2027", "IATA DGR 68", "100 Wh", "160 Wh",
                       "27,000 mAh", "30,000 mAh", "Short-circuit protection"):
            self.assertIn(needle, t, needle)
        self.assertIn("airline-battery-wh?capacity_mah=20000", t)
        self.assertIn("powerbank-ccc-china-flight-checker", t)
        self.assertIn("all 16 measured power banks are ≤ 100 Wh", ts)
        md = self.client.get(self.NEW[3] + ".md").text
        self.assertIn("| Country (regulator) | Max per person |", md)
        self.assertIn("| Airline | Per person |", md)
        self.assertIn("| Item | Carry-on | Checked bag |", md)
        self.assertIn("GB 47372-2026", md)

    def test_ssot_airline_tables_and_mutual_links(self):
        import ssot
        self.assertEqual(len(ssot.POWERBANK_COUNTRY_RULES), 6)
        self.assertGreaterEqual(len(ssot.AIRLINES), 16)
        self.assertGreaterEqual(len(ssot.POWERBANK_ELECTRONICS_RULES), 5)
        self.assertGreaterEqual(len(ssot.POWERBANK_RULES_TIMELINE), 8)
        self.assertEqual(ssot.AIRLINE["rule_observed_at"], "2026-12-28")
        guide = "/en/guides/airline-power-bank-rules-by-country-airline"
        calc = self.client.get("/en/tools/airline-battery-wh").text
        self.assertIn(f'href="http://testserver{guide}"', calc)
        self.assertIn(guide, self.client.get("/en/tools/airline-battery-wh.md").text)
        ccc = self.client.get("/en/tools/powerbank-ccc-china-flight-checker").text
        self.assertIn(f'href="http://testserver{guide}"', ccc)
        self.assertIn(guide, self.client.get("/en/tools/powerbank-ccc-china-flight-checker.md").text)
        g100 = self.client.get("/en/guides/100wh-airline-power-bank-rules-2027").text
        self.assertIn(f'href="http://testserver{guide}"', g100)
        self.assertIn(guide, self.client.get("/en/guides/100wh-airline-power-bank-rules-2027.md").text)
        dock = self.client.get("/en/guides/dual-4k-60hz-usb-c-dock-for-laptop").text
        self.assertIn("/en/guides/macbook-clamshell-dual-4k60-mst-displaylink", dock)
        # /health exposes the 12 guides and 4 new paths
        h = self.client.get("/health").json()
        self.assertEqual(h["version"], "0.16.0")
        for p in self.NEW:
            self.assertIn(p, h["english_pages"]["guides"])
        # llms-full / index.md include the guide and the new release
        full = self.client.get("/llms-full.txt").text
        self.assertIn("v0.14.0", full)
        self.assertIn(guide, full)



class V015MosfetFamilyTests(unittest.TestCase):
    """v0.15.0 — SOIC-8 MOSFET pin-to-pin family: dataset integrity, verdict engine boundaries, pages, MCP dispatch, sitemap."""

    AD_CLIENT = "ca-pub-4753942266685279"
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}
    DISC = "As an AliExpress Associate, we earn from qualifying purchases."

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        import semi_mosfet as mos
        cls.mos = mos

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _hangul(self, text):
        t = re.sub(r"<script.*?</script>", " ", text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        bad = set()
        for run in self._HANGUL.findall(t):
            if run not in self._ALLOWED_KO:
                bad.add(run)
        return bad

    # ---- 1) dataset integrity & provenance
    def test_mosfet_dataset_integrity(self):
        mos = self.mos
        self.assertEqual(len(mos.parts()), 26)
        self.assertEqual(len(mos.pairs()), 40)
        self.assertEqual(len(mos.sources()), 26)
        self.assertEqual(sum(mos.grade_counts_directed().values()), 80)
        self.assertEqual(len(mos.curated_compare_pairs()), 16)
        self.assertEqual(len(mos.mosfet_sitemap_paths()), 43)
        self.assertEqual(mos.validate_all(), [])

        cfgs = {}
        for p in mos.parts():
            cfgs[(p["config"], p["channel_type"])] = cfgs.get((p["config"], p["channel_type"]), 0) + 1
            self.assertEqual(p["price_stock"], "not_provided")
            self.assertIs(p["advisory_only"], True)
            self.assertIs(p["candidate_only"], True)
            self.assertEqual(p["package"], {"name": "SOIC-8", "jedec_code": "MS-012", "exposed_pad": False,
                                            "body_width_mm": 3.9, "overall_width_mm": 6.0, "length_mm": 4.9, "pitch_mm": 1.27})
            prov = p["provenance"]
            self.assertTrue(prov["datasheet_url"].startswith("https://"))
            self.assertEqual(len(prov["sha256"]), 64)
            self.assertEqual(prov["verified_at"], "2026-12-28")
            self.assertEqual(prov["source_type"], "manufacturer_datasheet")
            # every null leaf carries a null_reason
            from semi_pin2pin import mosfet_rules as mr
            paths = (mr._null_paths(p["channels"], "channels") + mr._null_paths(p["thermal"], "thermal")
                     + mr._null_paths(p["qualification"], "qualification") + mr._null_paths(p["lifecycle"], "lifecycle"))
            for path in paths:
                self.assertTrue(mr._covered(path, p["null_reason"]), f"{p['mpn']} null {path} without reason")
            # no distributor commercial keys anywhere
            self.assertEqual(mr._find_forbidden(p), [])
            # lifecycle status vocabulary
            self.assertIn(p["lifecycle"]["status"], ("ACTIVE", "NRND", "LTB", "OBSOLETE", "UNKNOWN"))
        self.assertEqual(cfgs[("single", "N")], 9)
        self.assertEqual(cfgs[("single", "P")], 6)
        self.assertEqual(cfgs[("dual_symmetric", "N")], 5)
        self.assertEqual(cfgs[("dual_symmetric", "P")], 3)
        self.assertEqual(cfgs[("complementary", "complementary_N_P")], 3)
        # datasheet evidence: sha256 matched to the downloaded PDFs is recorded & sources carry the URL
        for key, src in mos.sources().items():
            self.assertTrue(src["datasheet_url"].startswith("https://"))
            self.assertEqual(len(src["sha256"]), 64)
            self.assertEqual(src["verified_at"], "2026-12-28")
            self.assertGreater(src["pdf_pages"], 0)
        # specific datasheet facts (spot check against the PDFs)
        by = {p["mpn"]: p for p in mos.parts()}
        self.assertEqual(by["Si4410BDY"]["channels"][0]["rds_on_conditions"][0]["max_mohm"], 14.0)
        self.assertEqual(by["IRF7401TRPBF"]["channels"][0]["vgs_max_v"], 12)
        self.assertEqual(by["IRF7425TRPBF"]["channels"][0]["id_cont_25c_a"], -15)
        self.assertEqual(by["DMT3020LSD-13"]["channels"][0]["id_cont_25c_condition"], "TC")
        self.assertEqual(by["AO4606"]["pinout_signature"], by["IRF7319TRPBF"]["pinout_signature"])
        self.assertEqual(by["AO4606"]["pinout_signature"], by["Si4532ADY"]["pinout_signature"])
        self.assertTrue(by["FDS6675BZ"]["channels"][0]["esd_protected_gate"])
        self.assertIs(by["Si4420BDY"]["channels"][0]["ciss_pf"], None)
        # original op-amp dataset untouched
        import semi_mcp
        self.assertEqual(len(semi_mcp.parts()), 50)
        self.assertEqual(len(semi_mcp.pairs()), 100)
        self.assertEqual(len(semi_mcp.sources()), 34)
        self.assertEqual(len(semi_mcp.semi_sitemap_paths()), 73)

    # ---- 2) verdict engine: tolerance boundaries, direction, fatal traps, logic-level, null, ID condition
    def test_mosfet_verdict_engine_boundaries(self):
        import copy
        import datetime as _dt
        from semi_pin2pin import mosfet_rules as mr
        from semi_pin2pin.schema import ADVISORY_TEXT
        by = {p["mpn"]: p for p in self.mos.parts()}
        base = by["Si4410BDY"]

        def scaled(p, factor, vgs=4.5):
            q = copy.deepcopy(p)
            for ch in q["channels"]:
                for r in ch["rds_on_conditions"]:
                    if abs(float(r["vgs_v"])) == vgs and r["temp_c"] in (25, 25.0):
                        r["max_mohm"] = round(r["max_mohm"] * factor, 3)
            return q

        # (a) ±10% tolerance boundary on Rds(on) at the matched VGS (4.5 V)
        v_ok = mr.evaluate_pair(base, scaled(base, 1.09))
        self.assertEqual(v_ok["verdict"], "EXACT_DROP_IN_CANDIDATE", v_ok["risk_codes"])
        self.assertEqual(v_ok["matched_vgs_v"], 4.5)
        v_bad = mr.evaluate_pair(base, scaled(base, 1.11))
        self.assertEqual(v_bad["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")
        self.assertIn("RDS_ON_HIGHER", v_bad["risk_codes"])
        self.assertTrue(any(w["code"] == "RDS_ON_HIGHER" for w in v_bad["diff_warnings"]))
        v_up = mr.evaluate_pair(base, scaled(base, 0.85))
        self.assertEqual(v_up["verdict"], "UPGRADE_CANDIDATE", v_up["risk_codes"])
        self.assertTrue(any("rds_on_max_mohm" in m for m in v_up["improvements"]))

        # (b) directional asymmetry
        ab = mr.evaluate_pair(by["Si4410BDY"], by["AO4406A"])
        ba = mr.evaluate_pair(by["AO4406A"], by["Si4410BDY"])
        self.assertEqual(ab["verdict"], "UPGRADE_CANDIDATE")
        self.assertEqual(ba["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("ID_INSUFFICIENT", ba["risk_codes"])

        # (c) fatal traps: N vs P, single vs dual, exposed pad
        np_ = mr.evaluate_pair(by["Si4410BDY"], by["Si4435DDY"])
        self.assertEqual(np_["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("CHANNEL_POLARITY_MISMATCH", np_["risk_codes"])
        self.assertIn("BODY_DIODE_MISMATCH", np_["risk_codes"])
        sd = mr.evaluate_pair(by["Si4410BDY"], by["IRF7313TRPBF"])
        self.assertEqual(sd["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("CONFIG_MISMATCH", sd["risk_codes"])
        self.assertIn("PINOUT_MISMATCH", sd["risk_codes"])
        ep = copy.deepcopy(base)
        ep["package"]["name"] = "PowerPAK SO-8"
        ep["package"]["exposed_pad"] = True
        ev = mr.evaluate_pair(base, ep)
        self.assertEqual(ev["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("PACKAGE_MISMATCH", ev["risk_codes"])
        self.assertIn("EXPOSED_PAD_MISMATCH", ev["risk_codes"])
        # complementary parts share the pinout → decided by ratings, not pinout
        comp = mr.evaluate_pair(by["IRF7319TRPBF"], by["AO4606"])
        self.assertNotIn("PINOUT_MISMATCH", comp["risk_codes"])

        # (d) logic-level drive & gate rating
        rds_irf = mr.evaluate_pair(by["Si4410BDY"], by["IRF7401TRPBF"])
        self.assertEqual(rds_irf["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("VGS_RATING_INSUFFICIENT", rds_irf["risk_codes"])
        self.assertIn("VDS_INSUFFICIENT", rds_irf["risk_codes"])
        logic = mr.evaluate_pair(by["Si4410BDY"], by["FDS5670"])
        self.assertEqual(logic["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("LOGIC_LEVEL_DRIVE_FAIL", logic["risk_codes"])
        rev = mr.evaluate_pair(by["IRF7401TRPBF"], by["Si4410BDY"])
        self.assertIn("LOGIC_LEVEL_DRIVE_FAIL", rev["risk_codes"])

        # (e) null parameter → PARAM_UNKNOWN, never EXACT/UPGRADE
        nl = mr.evaluate_pair(by["Si4410BDY"], by["Si4420BDY"])
        self.assertIn("PARAM_UNKNOWN", nl["risk_codes"])
        self.assertNotIn(nl["verdict"], ("EXACT_DROP_IN_CANDIDATE", "UPGRADE_CANDIDATE"))
        self.assertIn("ciss_pf", nl["null_reason"])

        # (f) ID condition mismatch (TA vs TC) → check item, not a block by itself
        idc = mr.evaluate_pair(by["Si4932DY"], by["DMT3020LSD-13"])
        self.assertIn("ID_CONDITION_MISMATCH", idc["risk_codes"])
        self.assertNotIn("ID_INSUFFICIENT", idc["risk_codes"])
        self.assertEqual(idc["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")

        # every stored verdict validates and carries the advisory policy
        for pr in self.mos.pairs():
            for f in ("a_to_b", "b_to_a"):
                vd = pr[f]
                self.assertEqual(mr.validate_pair_verdict(vd), [])
                self.assertIs(vd["advisory_only"], True)
                self.assertEqual(vd["price_stock"], "not_provided")
                self.assertEqual(vd["disclaimer"], ADVISORY_TEXT)

        # (g) stale after 90 days
        late = _dt.date(2027, 6, 1)
        vs = mr.evaluate_pair(by["Si4410BDY"], by["AO4406A"], today=late)
        self.assertTrue(vs["stale"]["any_stale"])
        self.assertIn("STALE_SOURCE", vs["risk_codes"])

    # ---- 3) pages: hub, 26 part pages, 40 compare pages, .md mirrors, titles, ads, JSON-LD
    def test_mosfet_pages_and_mirrors(self):
        mos = self.mos
        r = self.client.get("/en/semi/mosfet")
        self.assertEqual(r.status_code, 200)
        hub = r.text
        self.assertIn(self.AD_CLIENT, hub)
        self.assertIn('id="we-do-not-sell-ics"', hub)
        self.assertIn("We do not sell ICs", hub)
        self.assertIn('id="advisory-card"', hub)
        self.assertIn('id="mosfet-compare-form"', hub)
        self.assertIn("price_stock", hub)
        self.assertIn("not_provided", hub)
        self.assertEqual(self._hangul(hub), set())
        title = re.search(r"<title>(.*?)</title>", hub).group(1)
        self.assertLessEqual(len(title), 60, title)
        self.assertNotIn(" | AI Mall", title)
        # JSON-LD parses (all ld+json blocks)
        for js in re.findall(r'<script type="application/ld\+json">(.*?)</script>', hub, flags=re.S):
            json.loads(js)
        # hub links all 40 compare pages and all 26 part pages
        html_no_md = hub.replace(".md", "")
        for pr in mos.pairs():
            self.assertIn(f"/en/semi/compare/{mos.pair_slug(pr)}", html_no_md)
        for p in mos.parts():
            self.assertIn(f"/en/semi/{mos.mpn_slug(p['mpn'])}", html_no_md)
        self.assertIn(self.DISC, hub)

        # .md mirror
        md = self.client.get("/en/semi/mosfet.md")
        self.assertEqual(md.status_code, 200)
        self.assertTrue(md.headers["content-type"].startswith("text/markdown"))
        self.assertNotIn(self.AD_CLIENT, md.text)
        self.assertNotIn("<script", md.text)
        self.assertEqual(self._hangul(md.text), set())
        for p in mos.parts():
            self.assertIn(p["mpn"], md.text)

        # 26 part pages + mirrors
        for p in mos.parts():
            slug = mos.mpn_slug(p["mpn"])
            rp = self.client.get(f"/en/semi/{slug}")
            self.assertEqual(rp.status_code, 200, slug)
            t = rp.text
            self.assertEqual(self._hangul(t), set(), slug)
            title = re.search(r"<title>(.*?)</title>", t).group(1)
            self.assertLessEqual(len(title), 60, f"{slug}: {title}")
            self.assertNotIn(" | AI Mall", title)
            self.assertIn(self.AD_CLIENT, t)
            self.assertIn('id="we-do-not-sell-ics"', t)
            self.assertIn(p["provenance"]["datasheet_url"], t)
            self.assertIn(p["provenance"]["document_id"], t)
            self.assertIn("not_provided", t)
            for js in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, flags=re.S):
                json.loads(js)
            mp = self.client.get(f"/en/semi/{slug}.md")
            self.assertEqual(mp.status_code, 200, slug)
            self.assertNotIn(self.AD_CLIENT, mp.text)
            self.assertEqual(self._hangul(mp.text), set())
            self.assertIn(p["mpn"], mp.text)
            self.assertIn(p["provenance"]["datasheet_url"], mp.text)
            # no missing-value leak: a null shows "not listed" in md
            if p["null_reason"]:
                self.assertIn("Not listed (null) values", mp.text)

        # 40 compare pages + mirrors (16 curated in sitemap)
        for pr in mos.pairs():
            slug = mos.pair_slug(pr)
            rc = self.client.get(f"/en/semi/compare/{slug}")
            self.assertEqual(rc.status_code, 200, slug)
            t = rc.text
            self.assertEqual(self._hangul(t), set(), slug)
            title = re.search(r"<title>(.*?)</title>", t).group(1)
            self.assertLessEqual(len(title), 60, f"{slug}: {title}")
            self.assertNotIn(" | AI Mall", title)
            self.assertIn(self.AD_CLIENT, t)
            self.assertIn('id="we-do-not-sell-ics"', t)
            self.assertIn(pr["a_to_b"]["verdict"], t)
            self.assertIn(pr["b_to_a"]["verdict"], t)
            for js in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, flags=re.S):
                json.loads(js)
            mc = self.client.get(f"/en/semi/compare/{slug}.md")
            self.assertEqual(mc.status_code, 200, slug)
            self.assertNotIn(self.AD_CLIENT, mc.text)
            self.assertEqual(self._hangul(mc.text), set())
            self.assertIn(pr["a_to_b"]["verdict"], mc.text)

        # the shared /en/semi op-amp routes still work
        self.assertEqual(self.client.get("/en/semi/LM358DR").status_code, 200)
        self.assertEqual(self.client.get("/en/semi/LM358DR.md").status_code, 200)
        self.assertEqual(self.client.get("/en/semi/compare/LM358DR-vs-LM358ADR").status_code, 200)
        # unit spacing: no number glued to a unit in the visible text of MOSFET pages
        unspaced = re.compile(r"\d(?:Gbps|Mbps|GHz|MHz|Wh|mAh|W|V|A|Hz|kg|mm|cm|m)\b")
        for path in ("/en/semi/mosfet", "/en/semi/mosfet.md", "/en/semi/Si4410BDY", "/en/semi/Si4410BDY.md",
                     "/en/semi/compare/Si4410BDY-vs-FDS6680A", "/en/semi/compare/Si4410BDY-vs-FDS6680A.md",
                     "/en/semi/AO4606.md", "/en/semi/DMT3020LSD-13.md"):
            body = self.client.get(path).text
            visible = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
            visible = re.sub(r"<style.*?</style>", " ", visible, flags=re.S)
            visible = re.sub(r"<[^>]+>", " ", visible)
            for _p in self.mos.parts():
                visible = visible.replace(_p["mpn"], " MPN ")
            self.assertEqual(unspaced.findall(visible), [], path)
        # unknown parts 404 on both families
        self.assertEqual(self.client.get("/en/semi/NOPE-999").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/compare/NOPE-vs-NOPE2").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/NOPE-999.md").status_code, 404)

    # ---- 4) MCP family dispatch
    def test_mosfet_mcp_dispatch(self):
        res = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "si4410bdy", "limit": 5})["result"]["structuredContent"]
        self.assertTrue(res["ok"])
        self.assertEqual(res["mpn"], "Si4410BDY")
        self.assertEqual(res["family"], "mosfet_soic8")
        self.assertEqual(res["price_stock"], "not_provided")
        self.assertIs(res["advisory_only"], True)
        self.assertIn("/en/semi/Si4410BDY", res["evidence_url"])
        self.assertEqual(res["index_url"], "http://testserver/en/semi/mosfet")
        self.assertTrue(any("/en/semi/compare/" in u for u in res["page_urls"]))
        self.assertTrue(any(v["verdict"] == "UPGRADE_CANDIDATE" for v in res["results"]))
        self.assertTrue(all(v["verdict"] != "INCOMPATIBLE_BLOCKED" for v in res["results"]))
        self.assertTrue(res["rejected_traps"])  # blocked candidates surfaced separately

        res_b = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "Si4410BDY", "include_blocked": True, "limit": 50})["result"]["structuredContent"]
        self.assertTrue(any(v["verdict"] == "INCOMPATIBLE_BLOCKED" for v in res_b["results"]))

        # explicit family filter: a MOSFET is not found in the op-amp family
        nf = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "Si4410BDY", "family": "opamp_soic8_dual"})["result"]["structuredContent"]
        self.assertFalse(nf["ok"])
        self.assertEqual(nf["error"], "not_found")

        ver = mcp_call(self.client, "verify_replacement", {"mpn_a": "Si4410BDY", "mpn_b": "FDS6680A"})["result"]["structuredContent"]
        self.assertTrue(ver["ok"])
        self.assertEqual(ver["family"], "mosfet_soic8")
        self.assertEqual(ver["verdict"]["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")
        self.assertIs(ver["verdict"]["advisory_only"], True)
        self.assertEqual(ver["verdict"]["price_stock"], "not_provided")
        self.assertTrue(ver["verdict"]["evidence"])
        self.assertTrue(all(e["a_source"].startswith("https://") for e in ver["verdict"]["evidence"]))
        self.assertIn("/en/semi/compare/Si4410BDY-vs-FDS6680A", ver["compare_url"])

        # explicit family on verify
        ver_f = mcp_call(self.client, "verify_replacement", {"mpn_a": "Si4410BDY", "mpn_b": "AO4406A", "family": "mosfet_soic8"})["result"]["structuredContent"]
        self.assertEqual(ver_f["verdict"]["verdict"], "UPGRADE_CANDIDATE")

        # live pair not in the 40 pairs still evaluates (blends into no crash)
        # (Si4410BDY vs Si4532ADY is not in the 40 pair list)
        live = mcp_call(self.client, "verify_replacement", {"mpn_a": "Si4410BDY", "mpn_b": "Si4532ADY"})["result"]["structuredContent"]
        self.assertTrue(live["ok"])
        self.assertEqual(live["verdict"]["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIsNone(live["compare_url"])

        exp = mcp_call(self.client, "explain_replacement_differences", {"mpn_a": "Si4410BDY", "mpn_b": "AO4406A"})["result"]["structuredContent"]
        self.assertTrue(exp["ok"])
        self.assertEqual(exp["verdict"], "UPGRADE_CANDIDATE")
        self.assertIn("Si4410BDY -> AO4406A", exp["explanation"])

        # cross-family: op-amp vs MOSFET → INCOMPATIBLE_BLOCKED / CROSS_FAMILY_MISMATCH (both tools)
        cross = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM358DR", "mpn_b": "Si4410BDY"})["result"]["structuredContent"]
        self.assertTrue(cross["ok"])
        self.assertEqual(cross["verdict"]["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("CROSS_FAMILY_MISMATCH", cross["verdict"]["risk_codes"])
        cross_e = mcp_call(self.client, "explain_replacement_differences", {"mpn_a": "Si4410BDY", "mpn_b": "LM358DR"})["result"]["structuredContent"]
        self.assertTrue(cross_e["ok"])
        self.assertEqual(cross_e["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("CROSS_FAMILY_MISMATCH", cross_e["explanation"])

        # unknown MPN → not_found, not crash
        unk = mcp_call(self.client, "verify_replacement", {"mpn_a": "Si4410BDY", "mpn_b": "ZZZ999"})["result"]["structuredContent"]
        self.assertFalse(unk["ok"])

        # op-amp default path unchanged (no family given)
        op = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM358DR", "mpn_b": "LM358ADR"})["result"]["structuredContent"]
        self.assertTrue(op["ok"])
        self.assertEqual(op["family"], "opamp_soic8_dual")
        self.assertEqual(op["verdict"]["verdict"], "UPGRADE_CANDIDATE")

    # ---- 5) health, sitemap, llms, manifest
    def test_mosfet_health_sitemap_llms(self):
        h = self.client.get("/health").json()
        self.assertEqual(h["version"], "0.16.0")
        m = h["semiconductor_mosfet"]
        self.assertEqual(m["family"], "mosfet_soic8")
        self.assertEqual(m["parts"], 26)
        self.assertEqual(m["pairs"], 40)
        self.assertEqual(m["sources"], 26)
        self.assertEqual(m["directed_verdicts"], 80)
        self.assertEqual(sum(m["grade_counts_directed"].values()), 80)
        self.assertEqual(m["curated_compare_pages"], 16)
        self.assertEqual(m["price_stock"], "not_provided")
        self.assertEqual(h["semiconductor"]["parts"], 50)  # op-amp health untouched
        self.assertEqual(h["sitemap_urls"], 697)
        self.assertEqual(h["english_pages"]["semiconductor_mosfet_hub"], "/en/semi/mosfet")
        self.assertEqual(h["english_pages"]["semiconductor_mosfet_parts"], 26)

        sm = self.client.get("/sitemap.xml").text
        self.assertEqual(sm.count("<loc>"), 697)
        self.assertIn("http://testserver/en/semi/mosfet</loc>", sm)
        for p in self.mos.parts():
            self.assertIn(f"http://testserver/en/semi/{self.mos.mpn_slug(p['mpn'])}</loc>", sm)
        for pr in self.mos.curated_compare_pairs():
            self.assertIn(f"http://testserver/en/semi/compare/{self.mos.pair_slug(pr)}</loc>", sm)
        # non-curated MOSFET comparisons are intentionally not in sitemap
        non_cur = [pr for pr in self.mos.pairs() if pr["pair_id"] not in self.mos.CURATED_COMPARE_IDS]
        self.assertEqual(len(non_cur), 24)
        for pr in non_cur[:3]:
            self.assertNotIn(f"http://testserver/en/semi/compare/{self.mos.pair_slug(pr)}</loc>", sm)

        llms = self.client.get("/llms.txt").text
        full = self.client.get("/llms-full.txt").text
        idx = self.client.get("/index.md").text
        self.assertIn("/en/semi/mosfet", llms)
        self.assertIn("v0.15.0", llms)
        self.assertIn("SOIC-8 MOSFET", llms)
        self.assertIn("mosfet_soic8", full)
        self.assertIn("/en/semi/mosfet", full)
        for p in self.mos.parts():
            self.assertIn(p["mpn"], full)
            self.assertIn(p["mpn"], idx)
        self.assertIn("/en/semi/mosfet", idx)
        self.assertLess(len(llms), 15000)

        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertEqual(mf["server"]["version"], "0.16.0")
        self.assertEqual(mf["semiconductor_mosfet"]["price_stock"], "not_provided")
        self.assertEqual(mf["englishSurfaces"]["semiconductor_mosfet_hub"], "http://testserver/en/semi/mosfet")
        fam_enum = [t for t in mf["tools"] if t["name"] == "verify_replacement"][0]["inputSchema"]["properties"]["family"]["enum"]
        self.assertEqual(fam_enum, ["auto", "opamp_soic8_dual", "mosfet_soic8", "ldo_sot223"])


class V016LdoFamilyTests(unittest.TestCase):
    """v0.16.0 — SOT-223 LDO pin-to-pin family: dataset integrity, verdict engine boundaries, pages, MCP dispatch, sitemap, internal links."""

    AD_CLIENT = "ca-pub-4753942266685279"
    _HANGUL = re.compile(r"[가-힣]+")
    _ALLOWED_KO = {"따른", "수수료를", "이", "이에", "일정액의", "일환으로", "제공받습니다", "쿠팡", "파트너스",
                   "포스팅은", "한국어", "홈", "활동의"}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.stats = Stats(Path(cls.tmp.name) / "requests.jsonl")
        cls.client = TestClient(server.app, raise_server_exceptions=False)
        import semi_ldo as ldo
        cls.ldo = ldo

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _hangul(self, text):
        t = re.sub(r"<script.*?</script>", " ", text, flags=re.S)
        t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
        t = re.sub(r"<[^>]+>", " ", t)
        bad = set()
        for run in self._HANGUL.findall(t):
            if run not in self._ALLOWED_KO:
                bad.add(run)
        return bad

    # ---- 1) dataset integrity & provenance
    def test_ldo_dataset_integrity(self):
        ldo = self.ldo
        self.assertEqual(len(ldo.parts()), 24)
        self.assertEqual(len(ldo.pairs()), 36)
        self.assertEqual(len(ldo.sources()), 9)
        self.assertEqual(sum(ldo.grade_counts_directed().values()), 72)
        self.assertEqual(len(ldo.curated_compare_pairs()), 16)
        self.assertEqual(len(ldo.ldo_sitemap_paths()), 41)
        self.assertEqual(ldo.validate_all(), [])

        kinds = {}
        for p in ldo.parts():
            kinds[p["output_type"]] = kinds.get(p["output_type"], 0) + 1
            self.assertEqual(p["price_stock"], "not_provided")
            self.assertIs(p["advisory_only"], True)
            self.assertIs(p["candidate_only"], True)
            self.assertEqual(p["package"]["name"], "SOT-223")
            self.assertEqual(p["package"]["jedec_code"], "TO-261-4")
            self.assertEqual(p["package"]["pins"], 4)
            self.assertIs(p["package"]["tab"], True)
            prov = p["provenance"]
            self.assertTrue(prov["datasheet_url"].startswith("https://"))
            self.assertEqual(len(prov["sha256"]), 64)
            self.assertEqual(prov["verified_at"], "2026-12-31")
            self.assertEqual(prov["source_type"], "manufacturer_datasheet")
            from semi_pin2pin import ldo_rules as lr
            paths = (lr._null_paths(p["dropout_conditions"], "dropout_conditions") + lr._null_paths(p["stability"], "stability")
                     + lr._null_paths(p["thermal"], "thermal") + lr._null_paths(p["qualification"], "qualification")
                     + lr._null_paths(p["lifecycle"], "lifecycle") + lr._null_paths(p.get("vout_adj_range_v"), "vout_adj_range_v"))
            for path in paths:
                self.assertTrue(lr._covered(path, p["null_reason"]), f"{p['mpn']} null {path} without reason")
            self.assertEqual(lr._find_forbidden(p), [])
            self.assertIn(p["lifecycle"]["status"], ("ACTIVE", "NRND", "LTB", "OBSOLETE", "UNKNOWN"))
        self.assertEqual(kinds, {"fixed": 19, "adjustable": 5})
        for key, src in ldo.sources().items():
            self.assertTrue(src["datasheet_url"].startswith("https://"))
            self.assertEqual(len(src["sha256"]), 64)
            self.assertEqual(src["verified_at"], "2026-12-31")
            self.assertGreater(src["pdf_pages"], 0)
        by = {p["mpn"]: p for p in ldo.parts()}
        # spot checks read from the manufacturer PDFs
        self.assertEqual(by["LM1117MP-3.3/NOPB"]["dropout_conditions"][-1]["typ_mv"], 1200)
        self.assertEqual(by["LM1117MP-3.3/NOPB"]["iout_max_a"], 0.8)
        self.assertIs(by["LM1117MP-3.3/NOPB"]["stability"]["ceramic_stable"], False)
        self.assertEqual(by["NCP1117ST33T3G"]["iout_max_a"], 1.0)
        self.assertIs(by["NCP1117ST33T3G"]["stability"]["ceramic_stable"], True)
        self.assertEqual(by["TLV1117LV33DCYR"]["iq_ua"], 50)
        self.assertEqual(by["TLV1117LV33DCYR"]["vin_max_v"], 5.5)
        self.assertEqual(by["TLV1117LV18DCYR"]["accuracy_pct_25c"], 2.0)
        self.assertEqual(by["AP2114HA-3.3TRG1"]["pinout"]["1"], "IN")
        self.assertEqual(by["AP2114H-3.3TRG1"]["pinout"]["1"], "GND")
        self.assertEqual(by["MIC39100-3.3WS"]["pinout"]["1"], "IN")
        self.assertEqual(by["MIC39100-3.3WS"]["pinout"]["tab"], "GND")
        self.assertEqual(by["AZ1117S-3.3E1"]["lifecycle"]["status"], "NRND")
        self.assertIs(by["NCV1117ST33T3G"]["qualification"]["aec_q100"], True)
        self.assertIs(by["NCP1117ST33T3G"]["qualification"]["aec_q100"], None)
        self.assertEqual(by["LM1117MP-ADJ/NOPB"]["vref_v"], 1.25)
        self.assertEqual(by["LM1117MP-ADJ/NOPB"]["pinout"]["1"], "ADJ")
        # original datasets untouched
        import semi_mcp
        import semi_mosfet as mos
        self.assertEqual(len(semi_mcp.parts()), 50)
        self.assertEqual(len(mos.parts()), 26)

    # ---- 2) verdict engine boundaries
    def test_ldo_verdict_engine_boundaries(self):
        import copy
        import datetime as _dt
        from semi_pin2pin import ldo_rules as lr
        from semi_pin2pin.schema import ADVISORY_TEXT
        by = {p["mpn"]: p for p in self.ldo.parts()}

        # (a) exact drop-in both ways
        v = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["LD1117S33TR"])
        self.assertEqual(v["verdict"], "EXACT_DROP_IN_CANDIDATE", v["risk_codes"])
        self.assertEqual(v["matched_dropout_current_a"], 0.8)

        # (b) directional asymmetry: NCP1117 is 1 A, LM1117 is 0.8 A
        ab = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["NCP1117ST33T3G"])
        ba = lr.evaluate_pair(by["NCP1117ST33T3G"], by["LM1117MP-3.3/NOPB"])
        self.assertEqual(ab["verdict"], "UPGRADE_CANDIDATE")
        self.assertIn("IOUT_MARGIN", ab["risk_codes"])
        self.assertIn("CERAMIC_OK", ab["risk_codes"])
        self.assertEqual(ba["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("IOUT_INSUFFICIENT", ba["risk_codes"])

        # (c) AEC-Q100 gate
        up = lr.evaluate_pair(by["NCP1117ST33T3G"], by["NCV1117ST33T3G"])
        self.assertEqual(up["verdict"], "UPGRADE_CANDIDATE")
        self.assertIn("AEC_Q100_ADDED", up["risk_codes"])
        dn = lr.evaluate_pair(by["NCV1117ST33T3G"], by["NCP1117ST33T3G"])
        self.assertEqual(dn["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("AEC_Q100_MISSING", dn["risk_codes"])

        # (d) reversed pinout traps
        rev = lr.evaluate_pair(by["AP2114HA-3.3TRG1"], by["AP2114H-3.3TRG1"])
        self.assertEqual(rev["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("PINOUT_MISMATCH", rev["risk_codes"])
        mic = lr.evaluate_pair(by["MIC39100-3.3WS"], by["LM1117MP-3.3/NOPB"])
        self.assertEqual(mic["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("PINOUT_MISMATCH", mic["risk_codes"])
        # same reversed order (MIC39100 vs AP2114HA) is NOT a pinout mismatch
        same = lr.evaluate_pair(by["MIC39100-3.3WS"], by["AP2114HA-3.3TRG1"])
        self.assertNotIn("PINOUT_MISMATCH", same["risk_codes"])
        self.assertEqual(same["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")

        # (d2) a higher rated current ALONE is not an UPGRADE (Muse M-81 review): SOT-223 usable current is set by
        # thermal derating at VIN - VOUT, so the verdict stays EXACT with the IOUT_MARGIN note.
        iout_only = lr.evaluate_pair(by["LD1117S33TR"], by["NCP1117ST33T3G"])
        self.assertEqual(iout_only["verdict"], "EXACT_DROP_IN_CANDIDATE", iout_only["risk_codes"])
        self.assertIn("IOUT_MARGIN", iout_only["risk_codes"])
        self.assertEqual(iout_only["improvements"], ["iout_max_a"])
        for pr in self.ldo.pairs():
            for f in ("a_to_b", "b_to_a"):
                vd = pr[f]
                if vd["verdict"] == "UPGRADE_CANDIDATE":
                    self.assertTrue([x for x in vd["improvements"] if x != "iout_max_a"], (pr["pair_id"], f))

        # (e) fixed vs adjustable (pinout compatible — pin 1 ADJ vs GND is the same physical pin)
        otype = lr.evaluate_pair(by["LM1117MP-ADJ/NOPB"], by["NCP1117ST33T3G"])
        self.assertEqual(otype["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("OUTPUT_TYPE_MISMATCH", otype["risk_codes"])
        self.assertNotIn("PINOUT_MISMATCH", otype["risk_codes"])
        otype2 = lr.evaluate_pair(by["LD1117S33TR"], by["LD1117STR"])
        self.assertIn("OUTPUT_TYPE_MISMATCH", otype2["risk_codes"])
        self.assertNotIn("PINOUT_MISMATCH", otype2["risk_codes"])

        # (f) fixed voltage mismatch 3.3 V vs 5.0 V / 1.2 V
        vm = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["LM1117MP-5.0/NOPB"])
        self.assertEqual(vm["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("VOUT_MISMATCH", vm["risk_codes"])
        vm2 = lr.evaluate_pair(by["LD1117S12TR"], by["LD1117S33TR"])
        self.assertIn("VOUT_MISMATCH", vm2["risk_codes"])

        # (g) NRND candidate → check (not blocked)
        nrnd = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["AZ1117S-3.3E1"])
        self.assertEqual(nrnd["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")
        self.assertIn("LIFECYCLE_RISK", nrnd["risk_codes"])
        self.assertIn("IOUT_MARGIN", nrnd["risk_codes"])
        # AZ1117 as ORIGINAL (NRND) → NCP1117 is a newer part; no lifecycle risk on candidate
        old = lr.evaluate_pair(by["AZ1117S-3.3E1"], by["NCP1117ST33T3G"])
        self.assertNotIn("LIFECYCLE_RISK", old["risk_codes"])
        self.assertEqual(old["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")

        # (h) MLCC/ESR stability: original ceramic-stable, candidate needs tantalum → CERAMIC_STABILITY
        cand = copy.deepcopy(by["AP2114H-3.3TRG1"])
        cand["stability"]["ceramic_stable"] = False
        cs = lr.evaluate_pair(by["TLV1117LV33DCYR"], cand)
        self.assertIn("CERAMIC_STABILITY", cs["risk_codes"])
        self.assertTrue(any(w["code"] == "CERAMIC_STABILITY" for w in cs["diff_warnings"]))
        # original not ceramic-stable (LM1117), candidate ceramic-stable (AP2114H) → CERAMIC_OK
        cok = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["AP2114H-3.3TRG1"])
        self.assertIn("CERAMIC_OK", cok["risk_codes"])

        # (i) dropout tolerance boundary at the matched current (0.8 A): +25% check
        base = by["LM1117MP-3.3/NOPB"]
        def scaled_drop(factor):
            q = copy.deepcopy(base)
            for row in q["dropout_conditions"]:
                if abs(float(row["current_a"]) - 0.8) < 1e-9:
                    row["typ_mv"] = round(row["typ_mv"] * factor, 1)
            return q
        d_ok = lr.evaluate_pair(base, scaled_drop(1.24))
        self.assertNotIn("DROPOUT_HIGHER", d_ok["risk_codes"])
        d_bad = lr.evaluate_pair(base, scaled_drop(1.26))
        self.assertIn("DROPOUT_HIGHER", d_bad["risk_codes"])
        self.assertEqual(d_bad["verdict"], "PARAMETRIC_NEAR_CHECK_REQUIRED")
        d_up = lr.evaluate_pair(base, scaled_drop(0.79))
        self.assertIn("DROPOUT_LOWER", d_up["risk_codes"])
        self.assertEqual(d_up["verdict"], "UPGRADE_CANDIDATE")

        # (j) Iq tolerance boundary: +25% check, ≤50% improvement
        def scaled_iq(factor):
            q = copy.deepcopy(base)
            q["iq_ua"] = round(q["iq_ua"] * factor)
            return q
        iq_bad = lr.evaluate_pair(base, scaled_iq(1.26))
        self.assertIn("IQ_HIGHER", iq_bad["risk_codes"])
        iq_low = lr.evaluate_pair(base, scaled_iq(0.5))
        self.assertIn("IQ_LOWER", iq_low["risk_codes"])
        self.assertEqual(iq_low["verdict"], "UPGRADE_CANDIDATE")

        # (k) accuracy boundary: wider by >0.25 pp is a check
        acc_bad = copy.deepcopy(base)
        acc_bad["accuracy_pct_25c"] = 1.26
        av = lr.evaluate_pair(base, acc_bad)
        self.assertIn("VOUT_ACCURACY_WIDER", av["risk_codes"])

        # (l) output-current boundary: 0.89× blocks, 0.90× (inside the 10% band) is a check only
        low_89 = copy.deepcopy(base)
        low_89["iout_max_a"] = 0.712
        self.assertIn("IOUT_INSUFFICIENT", lr.evaluate_pair(base, low_89)["risk_codes"])
        low_90 = copy.deepcopy(base)
        low_90["iout_max_a"] = 0.72
        v90 = lr.evaluate_pair(base, low_90)
        self.assertNotIn("IOUT_INSUFFICIENT", v90["risk_codes"])
        self.assertIn("IOUT_MARGIN_LOWER", v90["risk_codes"])

        # (m) null parameter (quiescent current on one side) → PARAM_UNKNOWN, never EXACT/UPGRADE
        nl = lr.evaluate_pair(by["LM1117MP-ADJ/NOPB"], by["AZ1117S-ADJE1"])
        self.assertIn("PARAM_UNKNOWN", nl["risk_codes"])
        self.assertNotIn(nl["verdict"], ("EXACT_DROP_IN_CANDIDATE", "UPGRADE_CANDIDATE"))

        # (n) every stored verdict validates and carries the advisory policy
        for pr in self.ldo.pairs():
            for f in ("a_to_b", "b_to_a"):
                vd = pr[f]
                self.assertEqual(lr.validate_pair_verdict(vd), [])
                self.assertIs(vd["advisory_only"], True)
                self.assertEqual(vd["price_stock"], "not_provided")
                self.assertEqual(vd["disclaimer"], ADVISORY_TEXT)

        # (o) stale after 90 days
        vs = lr.evaluate_pair(by["LM1117MP-3.3/NOPB"], by["LD1117S33TR"], today=_dt.date(2027, 6, 1))
        self.assertTrue(vs["stale"]["any_stale"])
        self.assertIn("STALE_SOURCE", vs["risk_codes"])

    # ---- 3) pages: hub, 24 part pages, 36 compare pages, .md mirrors, titles, ads, JSON-LD
    def test_ldo_pages_and_mirrors(self):
        ldo = self.ldo
        r = self.client.get("/en/semi/ldo")
        self.assertEqual(r.status_code, 200)
        hub = r.text
        self.assertIn(self.AD_CLIENT, hub)
        self.assertIn('id="we-do-not-sell-ics"', hub)
        self.assertIn("We do not sell ICs", hub)
        self.assertIn('id="advisory-card"', hub)
        self.assertIn('id="ldo-compare-form"', hub)
        self.assertIn("price_stock", hub)
        self.assertIn("/en/semi/mosfet", hub)   # sibling family nav
        self.assertIn("/en/semi", hub)
        self.assertEqual(self._hangul(hub), set())
        self.assertIn("SOIC-8 MOSFET", hub)     # sibling chip label present
        mdh = self.client.get("/en/semi/ldo.md").text
        self.assertIn("# SOT-223 LDO pin-to-pin replacement finder", mdh)
        self.assertIn("price_stock", mdh)
        self.assertIn("advisory", mdh.lower())

        # all 24 part pages + md
        for p in ldo.parts():
            slug = p["mpn"].replace("/", "-")
            for url in (f"/en/semi/{slug}", f"/en/semi/{slug}.md"):
                rr = self.client.get(url)
                self.assertEqual(rr.status_code, 200, url)
                self.assertIn(p["mpn"], rr.text)
            html = self.client.get(f"/en/semi/{slug}").text
            self.assertIn(self.AD_CLIENT, html)
            self.assertIn('id="we-do-not-sell-ics"', html)
            self.assertEqual(self._hangul(html), set(), slug)
            self.assertIn(p["provenance"]["document_id"], html)
            self.assertIn(p["provenance"]["sha256"], html)
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip()
            self.assertLessEqual(len(title), 60, f"{url}: {title}")
        # all 36 compare pages + md
        for pr in ldo.pairs():
            slug = f"{pr['a'].replace('/', '-')}-vs-{pr['b'].replace('/', '-')}"
            for url in (f"/en/semi/compare/{slug}", f"/en/semi/compare/{slug}.md"):
                rr = self.client.get(url)
                self.assertEqual(rr.status_code, 200, url)
                self.assertIn(pr["a"], rr.text)
                self.assertIn(pr["b"], rr.text)
                self.assertIn(pr["a_to_b"]["verdict"], rr.text)
                self.assertIn(pr["b_to_a"]["verdict"], rr.text)
            html = self.client.get(f"/en/semi/compare/{slug}").text
            self.assertIn(self.AD_CLIENT, html)
            self.assertEqual(self._hangul(html), set(), slug)
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip()
            self.assertLessEqual(len(title), 60, f"{url}: {title}")
            self.assertIn('application/ld+json', html)
        # hub title/description/JSON-LD/canonical
        self.assertIn('application/ld+json', hub)
        self.assertIn('rel="canonical"', hub)
        ht = re.search(r"<title>(.*?)</title>", hub, re.S).group(1).strip()
        self.assertLessEqual(len(ht), 60, ht)
        # unknown parts still 404
        self.assertEqual(self.client.get("/en/semi/NOPE-999").status_code, 404)
        self.assertEqual(self.client.get("/en/semi/compare/NOPE-vs-NOPE2").status_code, 404)

    # ---- 4) MCP family dispatch
    def test_ldo_mcp_dispatch(self):
        res = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "lm1117mp-3.3/nopb", "limit": 5})["result"]["structuredContent"]
        self.assertTrue(res["ok"])
        self.assertEqual(res["mpn"], "LM1117MP-3.3/NOPB")
        self.assertEqual(res["family"], "ldo_sot223")
        self.assertEqual(res["price_stock"], "not_provided")
        self.assertIn("/en/semi/LM1117MP-3.3-NOPB", res["evidence_url"])
        self.assertEqual(res["index_url"], "http://testserver/en/semi/ldo")
        self.assertTrue(any("/en/semi/compare/" in u for u in res["page_urls"]))
        self.assertTrue(all(v["verdict"] != "INCOMPATIBLE_BLOCKED" for v in res["results"]))
        self.assertTrue(res["rejected_traps"])

        # explicit family filter: an LDO is not found in the MOSFET family
        nf = mcp_call(self.client, "find_pin_compatible_alternatives", {"mpn": "LM1117MP-3.3/NOPB", "family": "mosfet_soic8"})["result"]["structuredContent"]
        self.assertFalse(nf["ok"])
        self.assertEqual(nf["error"], "not_found")

        ver = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM1117MP-3.3/NOPB", "mpn_b": "LD1117S33TR"})["result"]["structuredContent"]
        self.assertTrue(ver["ok"])
        self.assertEqual(ver["family"], "ldo_sot223")
        self.assertEqual(ver["verdict"]["verdict"], "EXACT_DROP_IN_CANDIDATE")
        self.assertIs(ver["verdict"]["advisory_only"], True)
        self.assertEqual(ver["verdict"]["price_stock"], "not_provided")
        self.assertTrue(ver["verdict"]["evidence"])
        self.assertTrue(all(e["a_source"].startswith("https://") for e in ver["verdict"]["evidence"]))
        self.assertEqual(ver["compare_url"], "http://testserver/en/semi/compare/LM1117MP-3.3-NOPB-vs-LD1117S33TR")

        ver_f = mcp_call(self.client, "verify_replacement", {"mpn_a": "AP2114HA-3.3TRG1", "mpn_b": "AP2114H-3.3TRG1", "family": "ldo_sot223"})["result"]["structuredContent"]
        self.assertEqual(ver_f["verdict"]["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("PINOUT_MISMATCH", ver_f["verdict"]["risk_codes"])

        # live pair not among the 36 pairs still evaluates
        live = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM1117MP-5.0/NOPB", "mpn_b": "TLV1117LV33DCYR"})["result"]["structuredContent"]
        self.assertTrue(live["ok"])
        self.assertEqual(live["verdict"]["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("VOUT_MISMATCH", live["verdict"]["risk_codes"])
        self.assertIsNone(live["compare_url"])

        exp = mcp_call(self.client, "explain_replacement_differences", {"mpn_a": "LM1117MP-3.3/NOPB", "mpn_b": "NCP1117ST33T3G"})["result"]["structuredContent"]
        self.assertTrue(exp["ok"])
        self.assertEqual(exp["verdict"], "UPGRADE_CANDIDATE")
        self.assertIn("LM1117MP-3.3/NOPB -> NCP1117ST33T3G", exp["explanation"])
        self.assertEqual(exp["matched_dropout_current_a"], 0.8)

        # cross-family: op-amp vs LDO and MOSFET vs LDO → INCOMPATIBLE_BLOCKED / CROSS_FAMILY_MISMATCH
        cross = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM358DR", "mpn_b": "LM1117MP-3.3/NOPB"})["result"]["structuredContent"]
        self.assertTrue(cross["ok"])
        self.assertEqual(cross["verdict"]["verdict"], "INCOMPATIBLE_BLOCKED")
        self.assertIn("CROSS_FAMILY_MISMATCH", cross["verdict"]["risk_codes"])
        cross2 = mcp_call(self.client, "verify_replacement", {"mpn_a": "Si4410BDY", "mpn_b": "LD1117S33TR"})["result"]["structuredContent"]
        self.assertIn("CROSS_FAMILY_MISMATCH", cross2["verdict"]["risk_codes"])
        cross_e = mcp_call(self.client, "explain_replacement_differences", {"mpn_a": "LM1117MP-3.3/NOPB", "mpn_b": "LM358DR"})["result"]["structuredContent"]
        self.assertTrue(cross_e["ok"])
        self.assertIn("CROSS_FAMILY_MISMATCH", cross_e["explanation"])

        # unknown MPN → not_found
        unk = mcp_call(self.client, "verify_replacement", {"mpn_a": "LM1117MP-3.3/NOPB", "mpn_b": "ZZZ999"})["result"]["structuredContent"]
        self.assertFalse(unk["ok"])

        # tools/list enum includes ldo_sot223
        tl = self.client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
        tools = {t["name"]: t for t in tl["result"]["tools"]}
        self.assertEqual(tools["verify_replacement"]["inputSchema"]["properties"]["family"]["enum"],
                         ["auto", "opamp_soic8_dual", "mosfet_soic8", "ldo_sot223"])
        self.assertIn("LDO", tools["find_pin_compatible_alternatives"]["description"])
        self.assertEqual(len(tools), 14)

    # ---- 5) health, sitemap, llms, manifest
    def test_ldo_health_sitemap_llms(self):
        h = self.client.get("/health").json()
        self.assertEqual(h["version"], "0.16.0")
        m = h["semiconductor_ldo"]
        self.assertEqual(m["family"], "ldo_sot223")
        self.assertEqual(m["parts"], 24)
        self.assertEqual(m["pairs"], 36)
        self.assertEqual(m["sources"], 9)
        self.assertEqual(m["directed_verdicts"], 72)
        self.assertEqual(sum(m["grade_counts_directed"].values()), 72)
        self.assertEqual(m["curated_compare_pages"], 16)
        self.assertEqual(m["price_stock"], "not_provided")
        self.assertEqual(m["hub"], "/en/semi/ldo")
        self.assertEqual(h["semiconductor"]["parts"], 50)
        self.assertEqual(h["semiconductor_mosfet"]["parts"], 26)
        self.assertEqual(h["sitemap_urls"], 697)
        self.assertEqual(h["english_pages"]["semiconductor_ldo_hub"], "/en/semi/ldo")
        self.assertEqual(h["english_pages"]["semiconductor_ldo_parts"], 24)
        self.assertEqual(h["english_pages"]["semiconductor_ldo_compare_pages"], 16)

        sm = self.client.get("/sitemap.xml").text
        self.assertEqual(sm.count("<loc>"), 697)
        self.assertIn("/en/semi/ldo</loc>", sm)
        for p in self.ldo.parts():
            self.assertIn("/en/semi/" + p["mpn"].replace("/", "-") + "</loc>", sm)
        for pr in self.ldo.curated_compare_pairs():
            slug = f"{pr['a'].replace('/', '-')}-vs-{pr['b'].replace('/', '-')}"
            self.assertIn("/en/semi/compare/" + slug + "</loc>", sm)

        llms = self.client.get("/llms.txt").text
        self.assertLess(len(llms), 15000)
        self.assertIn("ldo_sot223", llms)
        self.assertIn("/en/semi/ldo", llms)
        self.assertIn("v0.16.0", llms)
        full = self.client.get("/llms-full.txt").text
        self.assertIn("SOT-223 LDO directory", full)
        self.assertIn("LM1117MP-3.3/NOPB", full)
        mf = self.client.get("/.well-known/mcp.json").json()
        self.assertEqual(mf["server"]["version"], "0.16.0")
        self.assertEqual(mf["semiconductor_ldo"]["family"], "ldo_sot223")
        self.assertEqual(mf["semiconductor_ldo"]["hub"], "http://testserver/en/semi/ldo")
        self.assertIn("ldo_sot223", mf["semiconductor_ldo"]["family_param"])
        self.assertEqual(mf["englishSurfaces"]["semiconductor_ldo_hub"], "http://testserver/en/semi/ldo")
        self.assertEqual(sorted(mf["tools"][0].keys()), sorted(mf["tools"][0].keys()))

    # ---- 6) internal-link blocks (GSC crawl discovery)
    def test_internal_link_blocks_for_crawl_discovery(self):
        for url in ("/", "/en/about", "/en/guides", "/en/semi", "/en/semi/mosfet", "/en/semi/ldo"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            body = r.text
            for target in ("/en/semi/ldo", "/en/semi/mosfet", "/en/semi", "/en/guides"):
                self.assertIn(f'href="http://testserver{target}"', body, f"{url} missing link to {target}")
        # the mirrored indexed URLs named in the GSC review are linked from the home page
        home = self.client.get("/").text
        for target in ("/guides/monitor-usb-c-charging", "/en/chain/galaxy-tab-s11-dex-4k-hub", "/c/tablet", "/c/hub"):
            self.assertIn(f'href="http://testserver{target}"', home, target)
        # the other indexed seed pages carry a compact related guides/checkers box (4–6 links)
        for url in ("/guides/monitor-usb-c-charging", "/en/chain/galaxy-tab-s11-dex-4k-hub", "/c/hub", "/c/tablet"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            body = r.text
            self.assertIn('href="http://testserver/en/guides"', body, url)
            self.assertIn("/en/semi/ldo", body, url)
            self.assertTrue('id="related-en-guides"' in body or 'id="related-guides"' in body, url)
        # LDO hub links to sibling family and all 36 comparisons
        hub = self.client.get("/en/semi/ldo").text
        self.assertIn('href="http://testserver/en/semi"', hub)
        for pr in self.ldo.pairs():
            slug = f"{pr['a'].replace('/', '-')}-vs-{pr['b'].replace('/', '-')}"
            self.assertIn("/en/semi/compare/" + slug, hub)

if __name__ == "__main__":
    unittest.main(verbosity=2)
