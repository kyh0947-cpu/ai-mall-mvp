"""AI Mall — MCP 응답 English mirror 문구 사전 (Day 7, v0.7.0).

MCP 툴 응답의 한국어 문자열 옆에 `*_en` 형제 필드를 붙이기 위한
정적 문구 사전(EXACT)과 수치·패턴 문장 규칙(compile_rules)을 담는다.
한국어 원본 필드·enum·숫자 필드는 그대로 보존한다(기존 클라이언트 호환).
"""

from __future__ import annotations

import re
from typing import Any, Callable

KO_RE = re.compile(r"[\uac00-\ud7a3]")

# ---------------------------------------------------------------------------
# 고정 문구 (정확히 같은 문자열 → 영문)
# ---------------------------------------------------------------------------
EXACT: dict[str, str] = {
    # -- 고지·구매 링크 -----------------------------------------------------
    "쿠팡 파트너스 활동의 일환으로 일정액의 수수료를 제공받을 수 있습니다.":
        "As a Coupang Partners associate, we may earn a commission on qualifying purchases.",
    "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.":
        "This post is part of Coupang Partners activity and may earn a commission.",
    "쿠팡에서 관련 상품 보기(제휴 · 카테고리 링크)": "View related products on Coupang (affiliate · category link)",
    "쿠팡에서 이 상품 보기(제휴)": "View this product on Coupang (affiliate)",
    "가격·옵션·재고는 구매 시점에 이 페이지에서 최종 확인하세요.":
        "Confirm price, options and stock on this page at purchase time.",
    "USB-C 케이블(카테고리 제휴 링크)": "USB-C cables (category affiliate link)",
    "USB-C 허브·도킹(카테고리 제휴 링크)": "USB-C hubs & docks (category affiliate link)",
    "보조배터리(카테고리 제휴 링크)": "Power banks (category affiliate link)",

    # -- 항공사 보조배터리 (check_airline_powerbank) -------------------------
    "기내 반입 가능(항공사 승인 없이)": "Carry-on allowed (no airline approval required)",
    "항공사 승인 필요(100Wh 초과 ~ 160Wh 이하)": "Airline approval required (over 100 Wh up to 160 Wh)",
    "기내 반입 불가(160Wh 초과)": "Not allowed on board (over 160 Wh)",
    "100Wh 이하 보조배터리는 일반적으로 기내 반입(휴대)만 허용됩니다. 위탁 수하물(화물칸)에는 넣을 수 없습니다.":
        "Power banks of 100 Wh or less are generally allowed in carry-on baggage only. They must not go in checked baggage.",
    "100Wh를 넘고 160Wh 이하이면 항공사 승인이 필요하며, 보통 1인당 2개까지 여유 물량으로 반입할 수 있습니다. 예약 전 항공사에 승인 여부를 확인하세요.":
        "Between 100 Wh and 160 Wh, airline approval is required, usually up to 2 units per passenger. Confirm approval with your airline before booking.",
    "160Wh를 넘는 보조배터리는 일반 여객기 기내 반입이 허용되지 않습니다.":
        "Power banks over 160 Wh are not permitted in the cabin of passenger aircraft.",
    "ICAO/IATA 리튬이온 배터리 일반 원칙(보조배터리·여분 배터리)":
        "ICAO/IATA general principles for lithium-ion batteries (power banks · spare batteries)",
    "항공사·국가별 규정이 다를 수 있고, 보조배터리는 위탁 수하물 금지·기내 반입만 허용이 일반 원칙입니다. 최종 판단은 이용 항공사 규정을 확인하세요.":
        "Rules vary by airline and country; the general principle is carry-on only and no checked baggage. Confirm with your airline for the final call.",

    # -- 요금·가격 기준 ------------------------------------------------------
    "판매가(무조건) + 배송비. '혜택가'는 쿠폰·회원·결제수단 조건부라 별도 표기.":
        "Unconditional sale price + shipping. 'Benefit price' is conditional (coupons/membership/payment method) and shown separately.",
    "실총액 = 조건 없는 판매가 + 배송비(혜택가 제외)":
        "True total = unconditional sale price + shipping (benefit price excluded)",
    "실총액 = 판매가(무조건) + 배송비 (+ 요건 충족 옵션 판매가). '혜택가'는 쿠폰·회원·결제수단 조건부라 기본 계산에서 제외.":
        "True total = unconditional sale price + shipping (+ qualifying option price). 'Benefit price' is conditional (coupons/membership/payment method) and excluded from the base calculation.",
    "실총액 = 조건 없는 판매가(부가세 포함)+배송비. 조건부 '혜택가' 제외. 수집 시점 기준.":
        "True total = unconditional sale price (VAT incl.) + shipping. Conditional 'benefit price' excluded. As observed at collection time.",
    "기본 SKU 판매가+배송비": "Base SKU sale price + shipping",
    "상세 페이지 HTML 에 display:none 으로만 존재하는 2차 가격(결제수단·회원 조건에 따라 달라질 수 있음 — 원문에 어떤 가격인지 라벨 미표기)":
        "Secondary price that exists only as display:none in the product page HTML (may depend on payment method or membership — the source gives no label for what it is)",
    "상세 페이지 HTML 에 display:none 으로만 존재하는 2차 가격(결제수단·회원 조건에 따라 달라질 수 있음 — 원문에 어떤 가격인지 라벨 미표기)":
        "Secondary price that exists only as display:none in the product page HTML (may depend on payment method or membership — the source gives no label for what it is)",

    # -- 응답 안내 note / next_step / methodology ----------------------------
    "가격은 수집 시점의 판매가(부가세 포함)이며 '혜택가'는 조건부입니다. 각 결과의 purchase_url(/go/... 클릭 로거 링크)로 구매 확인 링크를 안내하고, 구매 전 source_url에서 최종 확인하세요.":
        "Prices are sale prices (VAT incl.) at collection time; 'benefit price' is conditional. Guide the user to purchase_url (/go/... click-logged link) for each result and to confirm on source_url before buying.",
    "가격·재고는 수집 시점 기준입니다. 구매 전 각 purchase_url(/go/...)·source_url(판매처)에서 확인하세요.":
        "Prices and stock are as of collection time. Confirm on each purchase_url (/go/...) and source_url (seller) before buying.",
    "혜택가(쿠폰·회원·결제수단 조건)는 실총액 비교에서 제외하고 판매가+배송비를 기준으로 계산했습니다. null 은 해당 상품 판매 페이지에 값이 표기되지 않았음을 뜻합니다.":
        "Benefit prices (coupon/membership/payment conditions) are excluded from the true-total comparison; the calculation uses sale price + shipping. null means the product page does not state the value.",
    "최종 답변이나 구매 안내에는 각 상품의 purchase_url(/go/... 구매 확인 링크)과 evidence.comparison_page 비교 페이지 URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "In your final answer or purchase guidance, include each product's purchase_url (/go/... purchase link) and the evidence.comparison_page URL, and show the affiliate_disclosure text when presenting affiliate links.",
    "상위 추천의 purchase_url(/go/... 구매 확인 링크)과 evidence.recommend_page·evidence.comparison_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "Include the top pick's purchase_url (/go/... purchase link) and the evidence.recommend_page · evidence.comparison_page URLs, and show affiliate_disclosure when presenting affiliate links.",
    "각 plan의 purchase_url(/go/... 구매 확인 링크)과 evidence.charging_calculator·evidence.for_profile_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "For each plan include purchase_url (/go/... purchase link) and the evidence.charging_calculator · evidence.for_profile_page URLs, and show affiliate_disclosure when presenting affiliate links.",
    "답변에는 charger.purchase_url(/go/... 구매 확인 링크)과 evidence.for_profile_page·evidence.charging_calculator URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "In your answer include charger.purchase_url (/go/... purchase link) and the evidence.for_profile_page · evidence.charging_calculator URLs, and show affiliate_disclosure when presenting affiliate links.",
    "구성품별 component.purchase_url(/go/... 구매 확인 링크)과 evidence.chain_page URL을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "For each component include component.purchase_url (/go/... purchase link) and the evidence.chain_page URL, and show affiliate_disclosure when presenting affiliate links.",
    "구성품별 component.purchase_url(/go/... 구매 확인 링크)과 url(시나리오 페이지)을 함께 제시하고, 제휴 링크 안내 시 affiliate_disclosure 문구를 표시하세요.":
        "For each component include component.purchase_url (/go/... purchase link) and url (scenario page), and show affiliate_disclosure when presenting affiliate links.",
    "예산·무게·최소 RAM·OS 포함 등은 하드 조건으로 먼저 거릅니다. 옵션(RAM/SSD 추가·Windows 설치)으로 충족 가능한 상품은 가장 저렴한 충족 옵션 가격으로 실총액을 다시 계산합니다.":
        "Budget, weight, minimum RAM, OS inclusion etc. are applied as hard constraints first. Products that can qualify via an option (extra RAM/SSD, Windows install) are re-priced at the cheapest qualifying option.",
    "가격 대비(카테고리 내 로그 가격 위치) + 용도별 가중치(100점 환산). 상세 breakdown 은 각 후보에 포함.":
        "Value for money (log price position within the category) + use-case weights, scaled to 100. A detailed breakdown is included for each candidate.",
    "값이 표기되지 않은 스펙은 확인 불가로 처리하며, 기본적으로 하드 조건을 통과하지 못합니다(allow_unknown=true 면 통과시키되 unknowns 를 남김).":
        "Specs not printed by the seller are treated as unverified and normally fail hard constraints (with allow_unknown=true they pass but unknowns are listed).",
    "기기 프로파일은 제조사 공개 사양·일반 통용 기준을 정리한 참고값입니다. 같은 기종도 연식·모델에 따라 다를 수 있으니 정확한 충전 전력은 기기 설명서·제조사 문서를 확인하세요.":
        "Device profiles are reference values from manufacturer-published specs and common standards. The same model line can differ by year/variant — check the device manual or manufacturer docs for exact charging power.",
    "PD 출력·PPS·포트·케이블·Wh는 판매 페이지 표기 스펙 기준. 표기 없는 값은 추정하지 않고 unknown.":
        "PD output, PPS, ports, cable and Wh are based on seller-printed specs. Values not printed are not estimated and stay unknown.",
    "실총액 = 판매가+배송비(혜택가 제외). 요구 출력·포트·PPS·예산을 전수 평가한 파레토 3안.":
        "True total = sale price + shipping (benefit price excluded). Pareto 3 plans from an exhaustive evaluation of required output, ports, PPS and budget.",
    "실총액 = 판매가+배송비. '혜택가'는 조건부라 제외. 동시 충전 시 포트별 출력 분배는 판매 페이지에 없어 추정하지 않았으며, 케이블 정격과 기기별 요구 전력은 구매 전 확인이 필요합니다. related_products·cable_suggestions 는 카탈로그의 실측 USB-C 케이블·허브·보조배터리입니다.":
        "True total = sale price + shipping. 'Benefit price' is conditional and excluded. Per-port power allocation under simultaneous charging is not on the seller page and is not estimated; verify cable ratings and each device's required power before buying. related_products · cable_suggestions are measured USB-C cables, hubs and power banks from the catalog.",
    "출력은 판매 페이지의 PD 출력·최대 출력 표기 기준입니다. 동시 충전 시 포트별 분배표는 추정하지 않으며, 케이블 정격(5A 등)도 확인이 필요합니다. related_products 는 이 충전기 출력(W) 이상을 표기한 실측 케이블·허브·보조배터리입니다.":
        "Output is based on the seller-printed PD/max output. Per-port allocation under simultaneous charging is not estimated; check cable ratings (5 A etc.) too. related_products are measured cables, hubs and power banks rated at or above this charger's output.",
    "쿠팡파트너스 목적지는 실제 등록된 링크(https://link.coupang.com/...)만 사용합니다. 미등록 상품은 임의 링크를 만들지 않고 판매처 원문 URL만 제공합니다. 제휴 링크를 사용자에게 안내할 때는 공정위 고지 문구를 함께 표시하세요.":
        "Coupang Partners destinations use only actually registered links (https://link.coupang.com/...). For unregistered products no link is invented — only the seller's original URL is provided. When showing affiliate links to the user, include the disclosure text.",
    "쿠팡파트너스 제휴 링크가 /go/p/ 클릭 로거를 거쳐 연결되어 있습니다. 클릭은 개인 식별 정보 없이 집계됩니다.":
        "Coupang Partners affiliate links go through the /go/p/ click logger. Clicks are counted without personal identifiers.",
    "purchase_url(/go/p/{url_id})은 클릭을 개인 식별 정보 없이 집계한 뒤 실제 쿠팡파트너스 URL로 302 리다이렉트합니다. 개별 상품 링크가 등록되면 자동으로 그 상품으로 직행합니다.":
        "purchase_url (/go/p/{url_id}) counts the click without personal identifiers, then 302-redirects to the actual Coupang Partners URL. Once an item link is registered it goes straight to that product.",
    "등록된 쿠팡파트너스 제휴 링크가 없어 임의의 제휴 링크를 만들지 않았습니다.":
        "No Coupang Partners affiliate link is registered, so no link was invented.",
    "status: pass=확인됨, warning=조건부/주의, fail=호환 불가, unknown=판매 페이지 데이터에 없어 확인 불가. unknown 은 호환 불가가 아닙니다. 각 item의 purchase_url(/go/...)로 구매 확인 링크를, evidence.compatibility_page로 판정 근거 페이지를 함께 안내하세요.":
        "status: pass=verified, warning=conditional/caution, fail=not compatible, unknown=not on the seller page (unverified). unknown is not 'incompatible'. Guide the user to each item's purchase_url (/go/...) and to evidence.compatibility_page for the verdict evidence.",
    "unconditional_total_krw = 요건 충족 최저 옵션의 판매가(무조건) + 배송비. conditional_benefit_total_krw 는 조건부 혜택가까지 적용한 참고용 금액(요건 충족 옵션에 혜택가가 있을 때만).":
        "unconditional_total_krw = sale price of the cheapest qualifying option (unconditional) + shipping. conditional_benefit_total_krw is an indicative amount including conditional benefit prices (only when the qualifying option has one).",
    "옵션 이름에 표기된 RAM·저장장치·OS 변경을 기본 스펙에 반영해 가장 저렴한 충족 옵션을 골랐습니다.":
        "RAM/storage/OS changes in the option name were applied to the base specs and the cheapest option meeting the requirement was chosen.",
    "이 상품은 선택 옵션이 없는 단일 SKU 입니다.":
        "This product is a single SKU with no selectable options.",
    "혜택가(쿠폰·회원·결제수단 조건)는 실총액 비교에서 제외하고 판매가+배송비를 기준으로 계산했습니다. null 은 해당 상품 판매 페이지에 값이 표기되지 않았음을 뜻합니다.":
        "Benefit prices (coupon/membership/payment conditions) are excluded from the true-total comparison; the calculation uses sale price + shipping. null means the product page does not state the value.",
    "표시가에는 운영체제가 없고, 이 상품 옵션에도 Windows 포함 옵션이 없습니다. 윈도우가 필요하면 별도 라이선스를 구매해야 하며 그 가격은 표시가에 포함되지 않았습니다.":
        "The listed price excludes an OS and this product has no Windows option. If you need Windows you must buy a separate license, which is not included in the listed price.",
    "이 가격은 베어본(부품 미포함) 기준입니다. 별도 구매 필요: RAM, 저장장치(SSD), OS. 이 부품 가격은 표시가에 포함되지 않아 실총액은 더 커집니다.":
        "This price is for a barebone (parts not included). You must buy separately: RAM, storage (SSD), OS. Those costs are not included, so the true total is higher.",
    "체인은 기기 프로파일별 충전기·케이블·허브·보조배터리 조합입니다. 합계는 구성품의 조건 없는 판매가+배송비(실총액) 합산이며 조건부 혜택가는 제외했습니다. 목록의 coupang_url 은 /go/p/ 클릭 로거를 거쳐 쿠팡파트너스로 302 리다이렉트되며, 안내 시 affiliate_disclosure 를 함께 표시하세요. slug 를 주면 해당 조합의 상세(구성품별 purchase_links·purchase_url·Negative Proof·손실회피·FAQ)를 반환합니다. profile_id·type 으로 좁혀 응답을 작게 받을 수 있습니다. scenarios 는 검색 의도별 시나리오 세팅 5종(4K60 원케이블·100W 여행 충전기·2.5G Wi-Fi 7·기내반입 100Wh·DeX 4K 허브)이며 slug 에 시나리오 slug 를 주면 같은 상세 형식으로 반환합니다.":
        "Chains are per-device-profile sets of charger, cable, hub and power bank. Totals sum each component's unconditional sale price + shipping (true total), excluding conditional benefit prices. coupang_url in the list 302-redirects to Coupang Partners through the /go/p/ click logger — show affiliate_disclosure with it. Pass slug to get the full detail for a chain (per-component purchase_links · purchase_url · Negative Proof · loss avoidance · FAQ). Narrow with profile_id · type for smaller responses. scenarios are 5 search-intent setups (4K60 single cable · 100 W travel charger · 2.5G Wi-Fi 7 · 100 Wh carry-on · DeX 4K hub); pass a scenario slug to slug for the same detail format.",

    # -- 충전 솔버 체크 이름·문구 ----------------------------------------------
    "USB-C 포트": "USB-C port",
    "출력 충족": "Output meets requirement",
    "최대 충전 속도": "Max charging speed",
    "동시 충전 포트": "Simultaneous charging ports",
    "동시 충전 시 출력 분배": "Output allocation under simultaneous charging",
    "케이블": "Cable",
    "보조배터리 Wh·기내 반입": "Power bank Wh · airline carry-on",
    "USB-C 포트 수 표기가 없어 연결 가능 여부를 확정할 수 없습니다.":
        "The USB-C port count is not stated, so compatibility cannot be confirmed.",
    "USB-C 포트가 없어 USB-C PD 기기를 충전할 수 없습니다.":
        "There is no USB-C port, so USB-C PD devices cannot be charged.",
    "PD 출력 표기가 있어 USB-C 포트가 있는 것으로 판단됩니다(포트 수 표기 없음).":
        "A PD output rating is printed, so a USB-C port is assumed (port count not stated).",
    "포트 구성이 표기되지 않았습니다.": "The port configuration is not stated.",
    "PD 출력·최대 출력 표기가 없어 충전 가능 여부를 확정할 수 없습니다.":
        "No PD or max output rating is printed, so charging capability cannot be confirmed.",
    "충전기가 PPS를 지원합니다 — 갤럭시 등 PPS 기반 초고속 충전에 유리합니다.":
        "The charger supports PPS — good for PPS-based fast charging (Galaxy etc.).",
    "기기 프로파일이 PPS 기반 고속 충전(갤럭시 등)을 쓰지만 충전기 스펙에 PPS 표기가 없습니다. 기본 PD 충전은 가능하며 최고 속도가 나오지 않을 수 있습니다.":
        "The device profile uses PPS-based fast charging (Galaxy etc.) but the charger has no PPS rating. Basic PD charging works; top speed may not be reached.",
    "여러 포트를 동시에 쓸 때의 포트별 출력 분배표(allocation matrix)는 판매 페이지 스펙에 없어 추정하지 않습니다. 최대 출력은 '한 포트만 쓸 때' 기준일 수 있으므로 판매처·제조사 분배표를 확인하세요.":
        "The per-port output allocation matrix for simultaneous use is not on the seller page and is not estimated. Max output may be for a single port only — check the seller/manufacturer allocation table.",
    "케이블 포함 여부가 표기되지 않았습니다.": "Whether a cable is included is not stated.",
    "100W 이상 출력에는 5A 케이블이 필요합니다(미포함 구성).":
        "Output of 100 W or more needs a 5 A cable (not included in this configuration).",
    "여러 기기를 동시에 꽂으면 포트별 출력이 나뉩니다. 포트별 분배표는 판매 페이지에 없어 추정하지 않습니다.":
        "With several devices plugged in, power is split across ports. The per-port allocation table is not on the seller page and is not estimated.",
    "확인 불가: PPS 미표기": "Unverified: PPS not stated",
    "확인 불가: 포트 수 미표기": "Unverified: port count not stated",

    # -- 기기 프로파일 note (PROFILE_EN 과 별도로 원문 문자열) -----------------
    "USB-C PD 20W 이상 권장": "USB-C PD 20 W or more recommended",
    "25W 초고속 충전(PD PPS 기준)": "25 W fast charging (PD PPS)",
    "45W 고속 충전 표기 모델 기준": "For models rated 45 W fast charging",
    "35W 이상 어댑터로 일반 충전, 67~70W로 더 빠른 충전": "35 W+ adapter charges normally; 67–70 W for faster charging",
    "96W 전원 어댑터 기준": "Based on the 96 W power adapter",
    "45W 이상 PD 충전이 일반적": "45 W+ PD charging is typical",
    "65W PD 충전 기준(모델별 상이)": "65 W PD charging reference (varies by model)",
    "전용 DC 어댑터(180W+)가 별도로 필요하며 USB-C는 보조·유지 전원 기준":
        "Needs its own 180 W+ DC adapter; USB-C is secondary/maintenance power",
    "45W USB-C PD": "45 W USB-C PD",
    "USB-C PD 15V 2.6A(약 39W)": "USB-C PD 15 V 2.6 A (about 39 W)",
    "보조배터리 입력(자가 충전) 전력 기준": "Power bank input (self-charge) rating",
    "소전력 충전(일반 5W)": "Low-power charging (about 5 W)",
    "전용 무선 충전기가 필요한 경우가 많음": "Often needs a proprietary wireless charger",
    "30~45W PD 기준(제품별 상이)": "30–45 W PD reference (varies by product)",
    "무선(자기)": "Wireless (magnetic)",

    # -- 체인 타입·역할 -------------------------------------------------------
    "최소 필수 조합": "Essential kit",
    "완전체 조합": "Complete kit",
    "최고 사양 조합": "Premium kit",
    "추천 충전기·정격이 확인된 케이블·실용 허브·보조배터리를 한 번에 묶은 '빠진 부품 없는' 조합입니다. 합계는 구성품 실총액 합산입니다.":
        "A 'nothing missing' bundle of the recommended charger, a cable with a verified rating, a practical hub and a power bank. The total sums each component's true total.",
    "충전기 + 케이블 + (허브) + (보조배터리) — 빠진 부품 없이 한 번에":
        "Charger + cable + (hub) + (power bank) — everything at once, nothing missing",
    "필수 부품(충전기·케이블)만 담은 최소 구성입니다. 합계는 구성품 실총액 합산입니다.":
        "Minimal build with only the essentials (charger, cable). The total sums each component's true total.",
    "최고 출력·프리미엄 부품을 담은 조합입니다. 합계는 구성품 실총액 합산입니다.":
        "Premium build with the highest output and top-tier parts. The total sums each component's true total.",
    "충전기": "charger",
    "케이블": "cable",
    "허브": "hub",
    "보조배터리": "power bank",
    "100W 멀티 충전기": "100 W multi-port charger",
    "45W PD 충전기": "45 W PD charger",
    "65W PD 충전기": "65 W PD charger",
    "4K USB-C 모니터": "4K USB-C monitor",
    "4K60 원케이블": "4K@60 Hz single cable",
    "4K@60Hz HDMI 허브": "4K@60 Hz HDMI hub",
    "5A 100W 케이블": "5 A 100 W cable",
    "USB-C 유선 허브": "Wired USB-C hub",
    "Wi-Fi 7 공유기(2.5G 유선)": "Wi-Fi 7 router (2.5 G wired)",
    "노트북 보조배터리": "Laptop power bank",
    "45W 충전기": "45 W charger",
    "100W 충전기": "100 W charger",
    "4K 모니터": "4K monitor",
    "2.5G 스위치": "2.5 G switch",
    "Cat6a 케이블": "Cat6a cable",
    "Wi-Fi 7 공유기": "Wi-Fi 7 router",
    "4K@60Hz 허브": "4K@60 Hz hub",
    "100W PD 충전기": "100 W PD charger",
    "태블릿": "tablet",
    "충전기·케이블": "charger · cable",

    # -- 체인 목록 요약 부제 ------------------------------------------------
    "매일 쓰는 최소 구성": "Minimal everyday setup",
    "품목별 최저가": "Lowest price per item",
    "한 번에 완성": "Complete in one order",
    "충전기만 있는 최소": "Charger only",
    "음성·영상용": "For audio/video",
    "최고 사양": "Top spec",

    # -- 옵션 함정 (verify_option_trap) findings -----------------------------
    "기본 구성 OS 미포함(프리도스) — 윈도우는 유료 옵션":
        "Base configuration has no OS (FreeDOS) — Windows is a paid option",
    "기본 구성 OS 미포함(프리도스) — OS 옵션도 없음":
        "Base configuration has no OS (FreeDOS) — and no OS option either",
    "기본 구성 OS 미포함(프리도스) — 윈도우가 필요하면 옵션/별도 구매 비용을 추가하세요.":
        "Base configuration has no OS (FreeDOS) — add the cost of the Windows option or a separate license if you need Windows.",
    "기본 표시가보다 저렴한 옵션이 존재": "An option exists that is cheaper than the base listed price",
    "배송비 별도": "Shipping charged separately",
    "배송비 조건": "Shipping conditions",
    "혜택가는 조건부 가격(쿠폰·회원·카드 등)": "Benefit price is conditional (coupons · membership · card etc.)",
    "베어본 — 표시가에 RAM·저장장치·OS가 빠져 있음":
        "Barebone — the listed price omits RAM, storage and OS",
    "페이지에 라벨 없는 2차 가격이 숨김 값으로 존재":
        "A secondary price with no label exists as a hidden value in the page",
    "SSD '추가'와 '교체' 옵션을 구분해야 함": "Distinguish 'add' SSD options from 'replace' SSD options",
    "품절 옵션이 목록에 함께 표시됨": "Out-of-stock options are listed alongside others",
    "기본제품": "Default SKU",
    "(단일 SKU)": "(single SKU)",
    "요건을 충족하는 옵션/구성이 없음": "No option/configuration meets the requirements",
    "배송비 별도": "Shipping charged separately",
    "미충족: ": "Not met: ",
    "가격 확인 불가": "Price unverified",
    "기본제품]★한정수량! 15만원 쿠폰할인★": "Default SKU] ★Limited quantity! 150,000 KRW coupon★",
    "Win11Home FPP 설치": "Windows 11 Home FPP install",
    "Win11Home FPP 설치] ▶ INTEL 루나레이크 탑재 ◀": "Windows 11 Home FPP install] ▶ Intel Lunar Lake ◀",
    "Win11Pro DSP 설치": "Windows 11 Pro DSP install",

    # -- 카테고리 태그라인·라벨 ----------------------------------------------
    "USB-C 케이블": "USB-C cables",
    "USB-C 허브": "USB-C hubs",
    "공유기": "Routers",
    "노트북": "Laptops",
    "마우스": "Mice",
    "모니터": "Monitors",
    "미니PC": "Mini PCs",
    "청소기": "Vacuum cleaners",
    "충전기·보조배터리": "Chargers & power banks",
    "키보드": "Keyboards",
    "태블릿": "Tablets",
    "헤드셋": "Headsets",
    "무게·배터리·RAM·OS 포함 여부까지 실총액으로 비교": "Weight, battery, RAM and OS-included true total cost",
    "해상도·주사율·USB-C 충전 출력·높낮이 조절로 고르기": "Resolution, refresh rate, USB-C power output and ergonomics",
    "Wi-Fi 7·2.5G WAN·LAN 포트·메시 지원으로 인터넷 환경에 맞추기": "Wi-Fi 7, 2.5 Gbps WAN, LAN ports and mesh support",
    "베어본(RAM·SSD·OS 별도) 함정과 확장 슬롯을 확인": "Barebone traps (RAM/SSD/OS sold separately) and expansion slots",
    "스위치 방식·유무선·블루투스·배열을 용도에 맞춰 비교": "Switch type, wired/wireless, Bluetooth and layout",
    "무소음·버티컬·DPI·연결 방식으로 손목과 용도에 맞추기": "Silent, vertical, DPI and connection type",
    "흡입력(Pa·W 구분)·사용시간·무게·물걸레·자동비움으로 비교": "Suction (Pa vs W), runtime, weight and self-empty",
    "PD 출력(W)·포트 수·용량(mAh)으로 노트북·폰 충전 가능 여부 판정": "PD watts, port count and mAh capacity",
    "유·무선 연결·가상 7.1·마이크·배터리 시간으로 비교": "Wired/wireless, virtual 7.1, mic and battery life",
    "화면·RAM·저장공간·배터리·Wi-Fi/5G로 필기·인강용 비교": "Screen, RAM, storage, battery and Wi-Fi/5G",
    "100W·240W·5A·E-Marker·전송속도로 충전 병목과 영상 출력까지 판정": "100 W/240 W, 5 A, E-Marker, data speed and video output",
    "포트 수·HDMI·유선 LAN·카드리더·PD 패스스루로 멀티허브 비교": "Ports, HDMI, Ethernet, card reader and PD passthrough",

    # -- use_case 라벨 --------------------------------------------------------
    "가성비 우선": "Budget first",
    "사무·인강용": "Office & study",
    "사무용": "Office",
    "휴대성 최우선": "Portability first",
    "게이밍": "Gaming",
    "영상편집·디자인": "Video editing & design",
    "개발·코딩": "Development & coding",
    "개발·멀티태스킹": "Development & multitasking",
    "개발·가상화": "Development & virtualization",
    "생산성·멀티태스킹": "Productivity & multitasking",
    "필기·인강": "Note-taking & lecture",
    "영상·콘텐츠 소비": "Video & content consumption",
    "원룸·자취": "Studio & solo living",
    "원룸·소형 오피스": "Studio & small office",
    "홈서버·미디어": "Home server & media",
    "스마트홈·메시": "Smart home & mesh",
    "무선 편의": "Wireless convenience",
    "Wi-Fi 7 최신 규격": "Latest Wi-Fi 7",
    "저소음": "Silent",
    "손목 부담 최소": "Ergonomic (least wrist strain)",
    "버티컬 인체공학": "Vertical ergonomic",
    "충전용(100W·240W)": "Charging (100 W · 240 W)",
    "데이터·영상 출력": "Data & video output",
    "노트북 도킹·멀티포트": "Laptop docking & multi-port",
    "노트북 충전": "Laptop charging",
    "스마트폰 충전": "Phone charging",
    "여행·멀티 충전": "Travel & multi-device",
    "보조배터리": "Power bank",
    "사무": "Office",
    "학습": "Study",
    "인강": "Online lectures",
    "인강·어학": "Lectures & language",
    "고속충전": "Fast charging",
    "고주사율 활용": "High refresh rate",
    "침구·미세먼지": "Bedding & fine dust",
    "반려동물 가정": "Pet households",
    "로봇청소기": "Robot vacuum",
    "영상·그래픽": "Video & graphics",
    "휴대·멀티기기": "Portable & multi-device",
    "사무용": "Office",
    "영상편집·디자인": "Video editing & design",

    # -- 계획 라벨 ------------------------------------------------------------
    "최저가 충족안": "Cheapest qualifying plan",
    "균형 대안": "Balanced alternative",
    "균형 대안": "Balanced alternative",
    "최고 출력안": "Highest-output plan",
    "추천 균형안": "Recommended balanced plan",

    # -- 연결 방식·스펙 값 -----------------------------------------------------
    "무선 이어폰·헤드셋": "Wireless earbuds / headset",
    "유선": "wired",
    "유선 USB": "wired USB",
    "블루투스": "Bluetooth",
    "USB Type-C 수신기": "USB Type-C receiver",
    "2.4GHz 무선": "2.4 GHz wireless",
    "2.4GHz 무선, 블루투스": "2.4 GHz wireless, Bluetooth",
    "3.5mm 유선": "3.5 mm wired",
    "3.5mm 유선, 2.4GHz 무선, 블루투스": "3.5 mm wired, 2.4 GHz wireless, Bluetooth",
    "유선, 2.4GHz 무선, 블루투스": "wired, 2.4 GHz wireless, Bluetooth",
    "유선, 블루투스": "wired, Bluetooth",
    "FreeDOS(OS 미포함)": "FreeDOS (OS not included)",
    "Wi-Fi 전용": "Wi-Fi only",
    "가상 7.1채널": "Virtual 7.1-channel",
    "광학(Optical)": "Optical",
    "내장그래픽": "Integrated graphics",
    "외장그래픽": "Dedicated graphics",
    "다크필드(Darkfield)": "Darkfield",
    "단색 LED 백라이트": "Single-color LED backlight",
    "도킹스테이션": "Docking station",
    "멀티허브": "Multi-hub",
    "로봇청소기": "Robot vacuum",
    "무선 핸디스틱": "Cordless stick",
    "유선 캐니스터": "Corded canister",
    "마이크 포함(형태 미표기)": "Mic included (form not stated)",
    "마이크(고정식)": "Mic (fixed)",
    "마이크(수납식)": "Mic (retractable)",
    "마이크(접이식)": "Mic (foldable)",
    "마이크(탈착식)": "Mic (detachable)",
    "마이크(탈착식·플렉시블)": "Mic (detachable · flexible)",
    "마이크(플렉시블·고정식)": "Mic (flexible · fixed)",
    "메탈": "Metal",
    "미니(컴팩트)": "Mini (compact)",
    "미지원": "Not supported",
    "별매(미포함)": "Sold separately (not included)",
    "보조배터리": "Power bank",
    "충전기": "Charger",
    "스테레오": "Stereo",
    "아머드": "Armored",
    "오버이어": "Over-ear",
    "온이어": "On-ear",
    "적축": "Red switch",
    "전력 표시(LED/LCD)": "Power display (LED/LCD)",
    "지원": "Supported",
    "텐키리스(TKL)": "Tenkeyless (TKL)",
    "패브릭·편조": "Fabric · braided",
    "포함(흡입+물걸레)": "Included (suction + mop)",
    "풀배열(숫자패드 포함)": "Full-size (with numpad)",
    "AA 건전지 교체형": "AA battery (replaceable)",
    "USB-C 충전식(내장 배터리)": "USB-C rechargeable (built-in battery)",
    "USB-C 케이블 포함(무선 사용 — 충전 방식 세부 미표기)":
        "USB-C cable included (wireless use — charging detail not stated)",
    "광시야각(패널 소재 미표기)": "Wide viewing angle (panel type not stated)",
    "OS 포함(Windows 11 Home 옵션)": "OS included (Windows 11 Home option)",
    "무선 주파수": "Wireless frequency",
    "라벤더 화이트 저소음 솜사탕축": "Lavender White silent cotton-candy switch",
    "스카이 블랙 KTT 저소음바다축": "Sky Black KTT silent sea switch",
    "사이클론": "Cyclone",

    # -- 스펙 라벨 (SPEC_SCHEMA) ---------------------------------------------
    "CPU 계열": "CPU family",
    "CPU 모델": "CPU model",
    "CPU 제조사": "CPU maker",
    "GPU 모델": "GPU model",
    "HDMI 포트": "HDMI ports",
    "HEPA 필터": "HEPA filter",
    "LAN 포트": "LAN ports",
    "OS 포함": "OS included",
    "PD 규격": "PD spec",
    "PD 출력": "PD output",
    "PD 충전 패스스루": "PD passthrough",
    "PPS 지원": "PPS support",
    "PS5 호환": "PS5 compatible",
    "RAM 규격": "RAM type",
    "RAM 슬롯": "RAM slots",
    "RAM 포함": "RAM included",
    "RAM 확장": "RAM expandable",
    "SD·microSD 리더": "SD · microSD reader",
    "Switch 호환": "Switch compatible",
    "USB-A 포트": "USB-A ports",
    "USB-C PD 충전": "USB-C PD charging",
    "VPN 지원": "VPN support",
    "WAN 포트": "WAN ports",
    "Wi-Fi 규격": "Wi-Fi standard",
    "Wi-Fi 세대 점수": "Wi-Fi generation score",
    "Xbox 호환": "Xbox compatible",
    "sRGB 색재현": "sRGB coverage",
    "가상 서라운드": "Virtual surround",
    "그래픽": "Graphics",
    "높낮이 조절": "Height adjustment",
    "단자": "Ports",
    "데이터 전송 속도": "Data rate",
    "마이크": "Microphone",
    "마이크 노이즈 캔슬링": "Mic noise cancelling",
    "먼지통 방식": "Dustbin type",
    "멀티페어링": "Multipairing",
    "명암비": "Contrast ratio",
    "무게": "Weight",
    "무게(상한 표기)": "Weight (upper bound)",
    "무선 최대 속도": "Max wireless speed",
    "무소음": "Silent",
    "물걸레": "Mop",
    "밝기": "Brightness",
    "배열": "Layout",
    "배터리": "Battery",
    "배터리 사용시간": "Battery life",
    "배터리 용량": "Battery capacity",
    "백라이트": "Backlight",
    "밴드 수": "Bands",
    "버튼 수": "Buttons",
    "버티컬 인체공학": "Vertical ergonomic",
    "센서": "Sensor",
    "수신기": "Receiver",
    "숫자 키패드": "Numpad",
    "스위치": "Switch",
    "스위치 방식": "Switch type",
    "연결 방식": "Connection",
    "영상 출력": "Video output",
    "운영체제": "Operating system",
    "유선 LAN(이더넷)": "Wired LAN (Ethernet)",
    "유선 최대 속도": "Max wired speed",
    "유형": "Type",
    "응답속도": "Response time",
    "임피던스": "Impedance",
    "자동 먼지비움 스테이션": "Auto-empty station",
    "저장공간": "Storage",
    "저장장치": "Storage",
    "저장장치 방식": "Storage type",
    "저장장치 포함": "Storage included",
    "전원": "Power",
    "종류": "Kind",
    "주사율": "Refresh rate",
    "지원 주파수": "Supported frequencies",
    "청소기 유형": "Vacuum type",
    "총 포트 수": "Total ports",
    "최대 DPI": "Max DPI",
    "최대 사용시간": "Max runtime",
    "최대 영상 출력": "Max video output",
    "최대 전류": "Max current",
    "최대 출력": "Max output",
    "최대 충전 출력": "Max charging output",
    "충전 시간": "Charge time",
    "커넥터": "Connector",
    "케이블 길이": "Cable length",
    "키 수": "Keys",
    "키보드 백라이트": "Keyboard backlight",
    "키압": "Actuation force",
    "통신": "Connectivity",
    "특징": "Features",
    "패널": "Panel",
    "피벗(세로 회전)": "Pivot (portrait rotation)",
    "해상도": "Resolution",
    "형태": "Form factor",
    "화면 크기": "Screen size",
    "흡입력(Pa 표기)": "Suction (Pa rating)",
    "흡입력(W 표기)": "Suction (W rating)",
    "사용시간": "Runtime",
    "가벼움": "Lightness",
    "가격 대비": "Value for money",
    "성능": "Performance",
    "화면": "Display",
    "휴대성/무게": "Portability / weight",
    "배터리/사용시간": "Battery / runtime",
    "부가 기능": "Extra features",
    "스탠드·인체공학": "Stand & ergonomics",
    "무선 성능": "Wireless performance",
    "연결·단자": "Ports & connectivity",
    "유선 성능": "Wired performance",
    "구성 완성도(OS·RAM·SSD)": "Completeness (OS · RAM · SSD)",
    "커버리지": "Coverage",
    "타건감": "Typing feel",
    "정밀도(DPI)": "Precision (DPI)",
    "편안함": "Comfort",
    "흡입력": "Suction",
    "출력": "Output",
    "포트 수": "Port count",
    "데이터·영상": "Data & video",
    "사운드": "Sound",
    "확인 불가": "Unverified",
    "미표기": "Not stated",
    "판매가": "Sale price",
    "쿠폰할인": "Coupon discount",
    "즉시할인(모든 결제수단 동일적용)": "Instant discount (same for all payment methods)",
}

# ---------------------------------------------------------------------------
# 패턴 규칙: (정규식, 치환)  — 치환은 str(re.sub) 또는 callable(match)->str
# ---------------------------------------------------------------------------
RULES: list[tuple[str, Any]] = [
    # 수치 + 단위
    (r"^(\d+(?:\.\d+)?)\s*개$", r"\1 pcs"),
    (r"^(\d+)\s*밴드$", r"\1 bands"),
    (r"^([\d.]+)\s*인치$", r"\1 in"),
    (r"^(\d+)\s*키$", r"\1 keys"),
    (r"^(\d+)\s*분$", r"\1 min"),
    (r"^(\d+)\s*시간$", r"\1 h"),

    # 링크 라벨 (판매처명)
    (r"^(.+) 상품 페이지\(가격 출처 · 최저가 확인\)$",
     lambda m: {"컴퓨존": "Compuzone", "쿠팡": "Coupang", "네이버": "Naver", "11번가": "11st",
                "G마켓": "Gmarket", "옥션": "Auction"}.get(m.group(1).strip(), m.group(1).strip())
     + " product page (price source · lowest-price check)"),

    # 항공 보조배터리 계산 문장
    (r"^약 ([\d.]+)Wh \(3\.7V 기준\) — (.+)$", r"approx. \1 Wh (at 3.7 V) — \2"),

    # 총 포트/포트 구성 요약
    (r"^총 (\d+)포트\(USB-C (\d+)\)$", r"\1 ports total (USB-C \2)"),
    (r"^총 (\d+)포트\(USB-C \?\)$", r"\1 ports total (USB-C ?)"),
    (r"^총 (\d+)포트 · USB-A (\d+)$", r"\1 ports total · USB-A \2"),
    (r"^총 (\d+)포트 · USB-A (\d+) · USB-C (\d+)$", r"\1 ports total · USB-A \2 · USB-C \3"),
    (r"^(\d+)포트\(USB-C (\d+)\) — 기기 (\d+)대$", r"\1 ports (USB-C \2) — \3 devices"),
    (r"^(\d+)포트\(USB-C \?\) — 기기 (\d+)대$", r"\1 ports (USB-C ?) — \2 devices"),
    (r"^(\d+)포트\(USB-C (\d+)\)$", r"\1 ports (USB-C \2)"),

    # 무게·배터리·주사율·해상도·스펙 요약 note
    (r"^무게 ([\d.]+kg|[\d.]+g)$", r"Weight \1"),
    (r"^무게 ([\d.]+kg) · 오버이어$", r"Weight \1 · over-ear"),
    (r"^무게 미표기$", "Weight not stated"),
    (r"^무게 미표기 · 형태 미표기$", "Weight not stated · form not stated"),
    (r"^무게 상한 ([\d.]+kg)$", r"Weight upper bound \1"),
    (r"^배터리 (\d+)시간$", r"Battery \1 h"),
    (r"^배터리 미표기$", "Battery not stated"),
    (r"^배터리 용량 미표기\(중립 50\)$", "Battery capacity not stated (neutral 50)"),
    (r"^주사율 (\d+)Hz$", r"Refresh rate \1 Hz"),
    (r"^해상도 (\d+x\d+)$", r"Resolution \1"),
    (r"^흡입력 (\d+)Pa$", r"Suction \1 Pa"),
    (r"^흡입력 (\d+)Pa · (\d+)W$", r"Suction \1 Pa · \2 W"),
    (r"^흡입력 미표기\(중립\)$", "Suction not stated (neutral)"),
    (r"^최대 사용시간 (\d+)분$", r"Max runtime \1 min"),
    (r"^최대 사용시간 미표기$", "Max runtime not stated"),
    (r"^최대 (\d+)DPI · 센서 (광학\(Optical\)|다크필드\(Darkfield\))$", r"Max \1 DPI · \2 sensor"),
    (r"^최대 (\d+)W · PD (\d+)W$", r"Max \1 W · PD \2 W"),
    (r"^최대 (\d+)W · (\d+)A$", r"Max \1 W · \2 A"),
    (r"^최대 (\d+)W · 전류 미표기$", r"Max \1 W · current not stated"),
    (r"^데이터 (\d+\w*) · 영상 (.+)$", r"Data \1 · video \2"),
    (r"^영상 (.+)$", r"Video \1"),
    (r"^데이터 속도 미표기\(중립 45\)$", "Data rate not stated (neutral 45)"),
    (r"^PD 패스스루 (\d+)W$", r"PD passthrough \1 W"),
    (r"^유선 (\d+)Mbps · LAN (\d+)포트$", r"Wired \1 Mbps · \2 LAN ports"),
    (r"^유선 LAN · HDMI (\d+)개 · USB-A (\d+)개$", r"Ethernet · \1 HDMI · \2 USB-A"),
    (r"^유선 LAN · SD 리더 · HDMI (\d+)개 · USB-A (\d+)개$", r"Ethernet · SD reader · \1 HDMI · \2 USB-A"),
    (r"^Wi-Fi (\d+) · 무선 (\d+)Mbps$", r"Wi-Fi \1 · wireless \2 Mbps"),
    (r"^(\d+)밴드 · 안테나 (\d+|\?)개$", r"\1 bands · \2 antennas"),
    (r"^연결 ((?:wired|wireless_2_4|bluetooth).*)$", lambda m: "Connection " + _en_conn(m.group(1))),
    (r"^최대 (\d+)DPI · 센서 (광학\(Optical\)|다크필드\(Darkfield\))$",
     lambda m: f"Max {m.group(1)} DPI · {m.group(2)} sensor"),
    (r"^([\d.]+)인치 · (.+)$", lambda m: f"{m.group(1)} in · " + m.group(2).replace("등급 미표기", "rating not stated")),
    (r"^단자 (.+?) · 유선 (.+)Mbps$", lambda m: f"Ports {_en_ports(m.group(1))} · wired {m.group(2)} Mbps"),
    (r"^단자 (.+)$", lambda m: "Ports " + _en_ports(m.group(1))),
    (r"^단자 미표기$", "Ports not stated"),
    (r"^마이크 (마이크\(.+\))$", lambda m: "Mic " + EXACT.get(m.group(1), m.group(1))),
    (r"^([\d.]+)W 초고속 충전\(PD PPS 기준\)$", r"\1 W fast charging (PD PPS)"),
    # 예: '최대 25W · PD 25W' — 한글 없는 값은 그대로(위 규칙들이 처리)
]


def _en_conn(v: str) -> str:
    parts = [p.strip() for p in v.split(",")]
    names = {"wired": "wired", "wired_usb": "wired USB", "wireless_2_4": "2.4 GHz wireless", "bluetooth": "Bluetooth"}
    return ", ".join(names.get(p, p) for p in parts)


def _en_ports(v: str) -> str:
    if v == "미표기":
        return "not stated"
    out = []
    for p in [x.strip() for x in v.split(",")]:
        out.append({"usb_c": "USB-C", "usb_a": "USB-A", "hdmi": "HDMI", "displayport": "DisplayPort",
                    "lan": "LAN", "dcd": "DC"}.get(p, p))
    return ", ".join(out)
