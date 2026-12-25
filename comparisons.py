"""AI Mall — 1:1 비교(/vs) 대표 조합과 슬러그 파싱.

`/vs/{id_a}-{id_b}` 는 같은 카테고리의 두 상품을 정적·SSR 페이지로 비교한다.
검색 수요가 높은 대표 조합은 VS_PAIRS 에 큐레이션하고, 라우트 자체는 같은
카테고리의 임의 조합도 받는다(단, 한쪽이 없거나 카테고리가 다르면 404).
"""

from __future__ import annotations

from typing import Any

from schema import Catalog, url_id
from taxonomy import CATEGORIES, CATEGORY_ORDER

# 대표 1:1 비교 조합 — (id_a, id_b, 한 줄 설명). 같은 카테고리 상품만.
VS_PAIRS: list[dict[str, str]] = [
    {"a": "laptop-1327342", "b": "laptop-1346483", "reason": "140만원대 LG 그램북 vs 95만원대 MSI 모던 A15 — 프리도스 16GB 노트북"},
    {"a": "laptop-1129184", "b": "laptop-1130654", "reason": "갤럭시북4 i7·512GB vs i5·256GB — 10만원 차이"},
    {"a": "laptop-1362198", "b": "laptop-1346483", "reason": "99만원 윈도우 포함 HP 250R G9 vs 94만원 프리도스 MSI 모던 A15"},
    {"a": "laptop-1388256", "b": "laptop-1374551", "reason": "갤럭시북6(NT740VJQ) vs 갤럭시북5(NT750XHW) — 16GB·1.5~2.0kg"},
    {"a": "laptop-1338213", "b": "laptop-1349969", "reason": "RTX 5060 게이밍 노트북 LOQ 15 vs HyperX 오멘 15"},
    {"a": "monitor-1364783", "b": "monitor-1218771", "reason": "27인치 4K 60Hz vs 27인치 QHD 100Hz — 해상도와 주사율의 선택"},
    {"a": "monitor-1350196", "b": "monitor-1365574", "reason": "24인치 FHD 144Hz IPS — LG 24U411B vs 삼성 LS24HG310"},
    {"a": "monitor-1329747", "b": "monitor-1387529", "reason": "27인치 QHD 200Hz vs 144Hz IPS — 게이밍 모니터 비교"},
    {"a": "router-1397094", "b": "router-1324381", "reason": "ipTIME BE5100 PLUS(Wi-Fi 7·2.5G) vs AX3004R(Wi-Fi 6·1G)"},
    {"a": "router-1302707", "b": "router-1295721", "reason": "ipTIME BE9400QCA vs ROG GS-BE7200X — Wi-Fi 7 공유기"},
    {"a": "router-1227829", "b": "router-1060355", "reason": "ipTIME AX3000Q vs AX3000M — AX3000 Wi-Fi 6 공유기"},
    {"a": "mini-pc-1333200", "b": "mini-pc-1210815", "reason": "BRIX GB-BTIP-N150 vs NUC14MNK15 — N150 베어본 미니PC"},
    {"a": "mini-pc-1378230", "b": "mini-pc-1404419", "reason": "Z95(N95 완제품) vs 비링크 EQi13(i5-13420H·듀얼랜)"},
    {"a": "mini-pc-1218862", "b": "mini-pc-1387145", "reason": "NUC14MNK35(N355 베어본) vs R7H(R7-H255 완제품)"},
    {"a": "keyboard-187808", "b": "keyboard-955510", "reason": "로지텍 K270 vs Signature K650 — 무선 사무용 키보드"},
    {"a": "keyboard-1193315", "b": "keyboard-1376650", "reason": "독거미 F108 vs F108Pro LCD — 저소음 기계식"},
    {"a": "keyboard-1035493", "b": "keyboard-1209358", "reason": "MX Keys S vs MX Mechanical — 로지텍 MX 시리즈"},
    {"a": "mouse-426025", "b": "mouse-425700", "reason": "로지텍 M221 vs M331 — 무소음 무선 마우스"},
    {"a": "mouse-499297", "b": "mouse-1327929", "reason": "MX Vertical vs LIFT Vertical — 버티컬 마우스"},
    {"a": "mouse-676477", "b": "mouse-465364", "reason": "G102 유선 vs G304 무선 — 로지텍 G 시리즈"},
    {"a": "vacuum-1257310", "b": "vacuum-1229503", "reason": "삼성 코드제로 A7 vs A7 Core — 무선청소기"},
    {"a": "vacuum-1217091", "b": "vacuum-1393765", "reason": "다이슨 V15s 디텍트 서브마린 vs V12 디텍트 슬림"},
    {"a": "vacuum-1254222", "b": "vacuum-1396282", "reason": "코드제로 A9 올인원 vs DREAME X60 Ultra 로봇청소기"},
    {"a": "charger-1215877", "b": "charger-1403920", "reason": "GaN 65W 3포트 vs GaN 67W 2포트 멀티 충전기"},
    {"a": "charger-1236260", "b": "charger-1327423", "reason": "100W GaN 4포트 vs 100W 3포트 충전기"},
    {"a": "charger-1221060", "b": "charger-1077669", "reason": "삼성 45W vs 25W 초고속 충전기"},
    {"a": "charger-1125683", "b": "charger-1337873", "reason": "삼성 20,000mAh 45W vs 10,000mAh 25W 보조배터리"},
    {"a": "headset-1029663", "b": "headset-1146631", "reason": "블랙샤크 V2 Pro vs 아크티스 노바 5 — 무선 게이밍 헤드셋"},
    {"a": "headset-715451", "b": "headset-1292419", "reason": "로지텍 G733 vs G321 LIGHTSPEED"},
    {"a": "tablet-1281001", "b": "tablet-1228119", "reason": "갤럭시탭 S10 Lite vs S10 FE — 128GB Wi-Fi"},
    {"a": "tablet-1385574", "b": "tablet-1178052", "reason": "갤럭시탭 S12 Plus vs S10 Plus — 256GB Wi-Fi"},
    {"a": "tablet-1300927", "b": "tablet-1261635", "reason": "갤럭시탭 A11+ vs Idea Tab 11 — 보급형 태블릿"},
    {"a": "cable-1184476", "b": "cable-997575", "reason": "넷메이트 100W 10Gbps vs 코드웨이 100W LED — 100W 케이블"},
    {"a": "cable-1357298", "b": "cable-1380165", "reason": "강원전자 아머드 240W vs ATEN 240W — 240W EPR 케이블"},
    {"a": "cable-1087760", "b": "cable-1228561", "reason": "soopii 썬더볼트4 vs OWC 썬더볼트5 240W"},
    {"a": "hub-1371593", "b": "hub-1385864", "reason": "넥시 NX-8DOCK 8포트 vs NX-UC71MH 7in1 — 저가형 허브 비교"},
    {"a": "hub-1266307", "b": "hub-1352360", "reason": "ipTIME UC306HDMI-1G 6포트 vs UC305HDMI2 5포트"},
    {"a": "hub-1224164", "b": "hub-1209300", "reason": "Ugreen U-35999 vs U-35998 — 6in1 4K60 10Gbps 허브"},
]


def vs_slug(a: dict[str, Any], b: dict[str, Any]) -> str:
    return f"{url_id(a)}-{url_id(b)}"


def parse_vs_pair(catalog: Catalog, slug: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """`{id_a}-{id_b}` 슬러그에서 두 상품을 찾는다(같은 카테고리일 때만)."""
    s = (slug or "").strip().strip("/")
    if not s or "~" in s:
        return None
    for p in sorted(catalog.by_url_id.values(), key=lambda x: -len(url_id(x))):
        aid = url_id(p)
        if s.startswith(aid + "-"):
            q = catalog.by_url_id.get(s[len(aid) + 1:])
            if q and q["category"] == p["category"] and q["id"] != p["id"]:
                return p, q
    return None


def curated_pairs(catalog: Catalog, top_n: int = 5) -> list[dict[str, Any]]:
    """큐레이션 대표 조합 + 카테고리별 상위 top_n(수집 목록 순위 기준) 상품의 모든 1:1 조합.

    top_n=5면 카테고리당 10쌍 × 12카테고리 = 120쌍이 기본으로 잡힌다(G-18: /vs 120~180 URL).
    """
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in VS_PAIRS:
        a = catalog.find(item["a"])
        b = catalog.find(item["b"])
        if not a or not b or a["category"] != b["category"]:
            continue
        slug = vs_slug(a, b)
        if slug in seen:
            continue
        seen.add(slug)
        out.append({"a": a, "b": b, "slug": slug, "reason": item.get("reason", ""),
                    "category": a["category"], "curated": True})
    for c in CATEGORY_ORDER:
        rows = catalog.by_category.get(c, [])[:top_n]
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                slug = vs_slug(a, b)
                if slug in seen:
                    continue
                seen.add(slug)
                out.append({
                    "a": a, "b": b, "slug": slug, "category": c, "curated": False,
                    "reason": f"{CATEGORIES[c]['name_ko']} 인기 상품 비교 — {a['name_ko'][:38]} vs {b['name_ko'][:38]}",
                })
    return out


def pairs_for_category(catalog: Catalog, category: str) -> list[dict[str, Any]]:
    return [x for x in curated_pairs(catalog) if x["category"] == category]
