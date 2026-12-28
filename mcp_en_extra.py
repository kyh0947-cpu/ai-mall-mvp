"""AI Mall — MCP English mirror 보충 사전 (Day 7): 제약조건·용도·체크·체인 문구."""
from __future__ import annotations

EXTRA_EXACT: dict[str, str] = {
    # -- 상태 라벨 -----------------------------------------------------------
    "통과": "Pass", "주의": "Warning", "불가": "Fail", "확인 불가": "Unverified", "참고": "Note",
    "호환 — 충전에 충분": "Compatible — enough to charge",
    "호환(주의 사항 있음)": "Compatible with caveats",
    "호환 불가": "Not compatible",
    "호환(주의)": "Compatible with cautions",

    # -- 케이블 구성 ---------------------------------------------------------
    "미포함(분리형)": "Cable not included",
    "일체형(케이블 포함)": "Built-in cable",
    "케이블 동봉(분리형)": "Cable included (detachable)",
    "동봉": "Included",
    "포함": "Included",
    "미포함": "Not included",

    # -- 단위 ----------------------------------------------------------------
    "인치": "in",

    # -- 호환성 체크 이름 -----------------------------------------------------
    "영상 연결(단자)": "Video connection (ports)",
    "케이블 영상 출력": "Cable video output",
    "모니터 해상도·주사율": "Monitor resolution & refresh rate",
    "모니터 USB-C 단자": "Monitor USB-C port",
    "모니터 USB-C PD 출력": "Monitor USB-C PD output",
    "허브 영상 출력": "Hub video output",
    "허브 PD 패스스루": "Hub PD passthrough",
    "보조배터리 Wh·기내 기준": "Power bank Wh · airline limit",
    "Wi-Fi 하위 호환": "Wi-Fi backward compatibility",
    "인터넷 회선 속도 대응": "Internet line speed match",
    "유선 LAN 포트 수": "Wired LAN port count",
    "공유기 요구사항": "Router requirements",
    "충전 출력": "Charging output",
    "연결 방식": "Connection method",
    "2.4GHz 무선(USB 동글)": "2.4 GHz wireless (USB dongle)",
    "2.4GHz 무선(USB 수신기)": "2.4 GHz wireless (USB receiver)",
    "3.5mm 단자": "3.5 mm jack",
    "USB 유선": "USB wired",
    "범용 호환성": "General compatibility",
    "미니PC 구성 완성도": "Mini PC completeness",
    "고주사율 활용": "High refresh rate usage",
    "USB-C 충전": "USB-C charging",
    "단일 상품 단독": "Single product only",
    "호환성 판정 대상": "Compatibility targets",
    "요건 충족": "Requirements met",

    # -- 제약조건 설명 (taxonomy.CONSTRAINTS) ---------------------------------
    "총예산 상한(원). 배송비·필수 옵션(OS 등) 포함 실총액 기준으로 필터링합니다.":
        "Maximum total budget (KRW). Filters on the true total including shipping and required options (OS etc.).",
    "최대 무게(kg). 노트북은 표기 범위의 상한, 청소기·모니터 등은 표기 무게 기준.":
        "Maximum weight (kg). For laptops the upper bound of the listed range; for vacuums/monitors the stated weight.",
    "최소 RAM(GB). 옵션으로 RAM 추가가 가능한 상품은 가장 저렴한 충족 옵션 가격으로 총액을 재계산합니다.":
        "Minimum RAM (GB). If RAM is available as an option, the total is recalculated at the cheapest qualifying option price.",
    "최소 저장장치(GB). SSD 업그레이드 옵션이 있으면 충족 옵션 가격으로 재계산합니다.":
        "Minimum storage (GB). If an SSD upgrade option exists, recalculated at the qualifying option price.",
    "최소 화면 크기(인치).": "Minimum screen size (inch).",
    "최대 화면 크기(인치).": "Maximum screen size (inch).",
    "운영체제 포함 필수. 'windows'면 프리도스(OS 미포함) 상품은 OS 포함 옵션/동급 SKU 가격으로 재계산하거나 제외합니다.":
        "OS must be included. With 'windows', FreeDOS (no OS) products are recalculated at the OS-included option / equivalent SKU price or excluded.",
    "노트북의 USB-C PD 충전 지원 필수.": "Laptop must support USB-C PD charging.",
    "'dedicated' 외장그래픽 필수, 'rtx_50' RTX 50xx(5060 등) 필수.":
        "'dedicated' dedicated graphics required, 'rtx_50' RTX 50-series (5060 etc.) required.",
    "노트북 배터리 최소 용량(Wh).": "Minimum laptop battery capacity (Wh).",
    "필수 단자 목록(모두 있어야 함).": "Required port list (all must be present).",
    "최소 주사율(Hz).": "Minimum refresh rate (Hz).",
    "최소 해상도 등급(QHD=2560x1440 이상, 4K=3840x2160 이상).":
        "Minimum resolution tier (QHD = 2560x1440 or higher, 4K = 3840x2160 or higher).",
    "모니터 높낮이(엘리베이션)·피벗 조절 필수.": "Monitor height adjustment (elevation) and pivot required.",
    "모니터 USB-C 단자 필수.": "Monitor USB-C port required.",
    "모니터 USB-C 충전 출력 최소 W(PD).": "Minimum monitor USB-C charging output W (PD).",
    "VESA 마운트(모니터암·벽걸이) 필수.": "VESA mount (arm / wall) required.",
    "HDR 지원 필수.": "HDR support required.",
    "공유기 최소 Wi-Fi 세대.": "Minimum router Wi-Fi generation.",
    "공유기 최소 유선 LAN 포트 수.": "Minimum router wired LAN ports.",
    "공유기 최소 유선 속도(Mbps). 2500=2.5G WAN/LAN 요구.": "Minimum router wired speed (Mbps). 2500 = 2.5G WAN/LAN required.",
    "공유기 VPN 지원 필수.": "Router VPN support required.",
    "공유기 Easy Mesh/메시 지원 필수.": "Router Easy Mesh support required.",
    "true면 RAM·스토리지·OS가 없는 베어본 미니PC를 제외합니다.":
        "If true, exclude barebone mini PCs without RAM, storage or OS.",
    "키보드·마우스·헤드셋 무선(2.4GHz/블루투스) 지원 필수.": "Wireless (2.4 GHz/Bluetooth) support required for keyboard/mouse/headset.",
    "유선 연결 필수(USB·3.5mm 포함).": "Wired connection required (USB, 3.5 mm included).",
    "블루투스 지원 필수.": "Bluetooth support required.",
    "무소음/저소음 키보드·마우스 필수.": "Silent/low-noise keyboard or mouse required.",
    "버티컬(인체공학) 마우스 필수.": "Vertical (ergonomic) mouse required.",
    "기계식(또는 자기축·무접점) 키보드 필수.": "Mechanical (or magnetic/optical-switch) keyboard required.",
    "숫자 키패드(풀배열) 포함 필수.": "Numpad (full-size layout) required.",
    "청소기 유형 필수: 스틱/핸디, 로봇, 유선 캐니스터.": "Vacuum type required: stick/handheld, robot, corded canister.",
    "물걸레 흡입구 포함(또는 물걸레 겸용) 필수.": "Mop suction head (or mop combo) required.",
    "자동 먼지비움 스테이션(올인원타워) 필수.": "Auto-empty dust station (all-in-one tower) required.",
    "최소 흡입력(Pa 표기 상품만 비교).": "Minimum suction (only products rated in Pa compared).",
    "최소 최대 사용시간(분).": "Minimum max runtime (minutes).",
    "충전기·보조배터리 최소 최대 출력(W).": "Minimum max output (W) for chargers/power banks.",
    "최소 PD 출력(W).": "Minimum PD output (W).",
    "충전기·USB 허브 최소 총 포트 수.": "Minimum total ports for chargers/USB hubs.",
    "USB-C 케이블 최소 최대 충전 출력(W). 100W=5A·20V, 240W=EPR 케이블.":
        "Minimum max charging output (W) for USB-C cables. 100 W = 5 A · 20 V, 240 W = EPR cable.",
    "USB-C 케이블 최소 데이터 속도(Gbps). 10Gbps=USB 3.2 Gen2, 40Gbps=USB4·썬더볼트.":
        "Minimum data rate (Gbps) for USB-C cables. 10 Gbps = USB 3.2 Gen2, 40 Gbps = USB4/Thunderbolt.",
    "USB-C 케이블 E-Marker 칩 표기 필수(100W 이상 5A 케이블 판별).":
        "USB-C cable must list an E-Marker chip (identifies 5 A cables rated 100 W+).",
    "USB-C 허브 PD 충전 패스스루 최소 W(노트북 충전 겸용).": "Minimum USB-C hub PD passthrough W (for laptop charging).",
    "USB-C 허브 HDMI 포트 최소 개수.": "Minimum USB-C hub HDMI ports.",
    "USB-C 허브 유선 LAN(이더넷) 포트 필수.": "USB-C hub wired LAN (Ethernet) port required.",
    "true면 보조배터리만, false면 충전기만.": "If true only power banks; if false only chargers.",
    "보조배터리 최소 용량(mAh).": "Minimum power bank capacity (mAh).",
    "헤드셋 최소 배터리 사용시간(시간).": "Minimum headset battery life (hours).",
    "가상 7.1채널 등 서라운드 사운드 필수.": "Surround sound such as virtual 7.1 required.",
    "마이크 포함 필수.": "Microphone required.",
    "태블릿 필기(스타일러스) 적합 모델 — S펜/전용펜 지원 표기가 있는 상품. 확인 불가 상품은 탈락 사유를 함께 표시합니다.":
        "Tablet stylus-ready models — products listing S Pen / dedicated pen support. Unverifiable products are shown with a rejection reason.",
    "태블릿 5G/셀룰러(또는 Wi-Fi 전용=false) 구분.": "Distinguish tablet 5G/cellular (or false = Wi-Fi only).",

    # -- use_case 라벨 (taxonomy.USE_CASES) -----------------------------------
    "디자인·색정확도": "Design & color accuracy",
    "게이밍·저지연": "Gaming, low latency",
    "휴대·멀티기기": "Portable multi-device",
    "영상·그래픽": "Video & graphics",
    "휴대·멀티허브": "Portable multi-hub",
    "노트북 도킹·멀티포트": "Laptop docking & multi-port",
    "데이터·영상 출력": "Data & video output",
    "충전용(100W·240W)": "Charging (100 W · 240 W)",
    "인강·어학": "Lectures & language",
    "사무·인강용": "Office & study",
    "사무용": "Office",
    "가성비 우선": "Budget first",
    "휴대성 최우선": "Portability first",
    "원룸·소형 오피스": "Studio & small office",
    "원룸·자취": "Studio living",
    "개발·가상화": "Development & virtualization",
    "개발·멀티태스킹": "Development & multitasking",
    "개발·코딩": "Development & coding",
    "생산성·멀티태스킹": "Productivity & multitasking",
    "필기·인강": "Note-taking & lectures",
    "영상·콘텐츠 소비": "Video & content",
    "홈서버·미디어": "Home server & media",
    "스마트홈·메시": "Smart home & mesh",
    "무선 편의": "Wireless convenience",
    "Wi-Fi 7 최신 규격": "Latest Wi-Fi 7",
    "저소음": "Silent",
    "손목 부담 최소": "Ergonomics first",
    "침구·미세먼지": "Bedding & fine dust",
    "반려동물 가정": "Pet households",
    "로봇청소기": "Robot vacuum",
    "스마트폰 충전": "Phone charging",
    "노트북 충전": "Laptop charging",
    "여행·멀티 충전": "Travel & multi-charging",

    # -- 체인 타입 설명 (chains.CHAIN_TYPES) ----------------------------------
    "충전기(+동봉되지 않았으면 케이블)만 — 가장 낮은 실총액으로 '일단 충전되게'":
        "Charger only (+ cable if not bundled) — lowest true total just to get charging",
    "기기 요구 출력을 충족하는 충전기 중 실총액이 가장 낮은 구성과, 케이블이 미포함일 때만 최저가 케이블을 붙인 최소 구성입니다.":
        "Minimal build: the lowest-true-total charger meeting the device's required output, plus the cheapest cable only when the charger does not include one.",
    "최대 출력·최고 규격 우선 — 출력·속도·확장에 여유를 둔 구성":
        "Max output and top spec first — headroom in power, speed and expansion",
    "요구 전력을 크게 웃도는 최대 출력 충전기, 최고 규격 케이블, 상위 허브·대용량 보조배터리로 짠 '예산 여유형' 조합입니다. 과잉 사양일 수 있다는 경고를 함께 표시합니다.":
        "A headroom build with a max-output charger well above the required power, a top-spec cable, a higher-tier hub and a large power bank. Carries a warning that specs may be overkill.",
    "이 조합 합계는 충전기·케이블·허브·보조배터리(액세서리)만의 실총액입니다. 기기 본체는 별도입니다.":
        "This total covers only the accessories (charger, cable, hub, power bank). The device itself is separate.",
    "조건부 '혜택가'를 빼고 조건 없는 판매가+배송비(실총액)로 합산했습니다 — 결제 단계에서 금액이 오르는 함정을 미리 반영한 숫자입니다.":
        "Benefit prices are excluded: components are summed at unconditional sale price + shipping (true total) — reflecting the checkout-price trap in advance.",
    "구성 없음": "No build",

    # -- 체인 Negative Proof 본문 ---------------------------------------------
    "게이밍 노트북은 전용 DC 어댑터(180W+)가 따로 필요합니다. 이 조합의 충전기는 USB-C 보조 충전·유지 전원용이며, 게임 중 전원은 DC 어댑터를 쓰세요.":
        "Gaming laptops need a dedicated DC adapter (180 W+). This build's charger is for USB-C secondary/maintenance power; use the DC adapter while gaming.",
    "허브의 HDMI·영상 출력은 노트북·태블릿·휴대용 게임기가 USB-C DisplayPort Alt Mode를 지원할 때만 동작합니다.":
        "Hub HDMI/video output works only when the laptop/tablet/handheld supports USB-C DisplayPort Alt Mode.",
    "노트북은 프리도스(OS 미포함)·RAM/SSD 옵션 상품이 많아 표시가와 실결제가가 다릅니다. 아래 '기기 후보'의 프리도스 표시를 확인하고, 구매 전 옵션 검증(/verify)을 거치세요.":
        "Many laptops are FreeDOS (no OS) or have RAM/SSD options, so the listed price differs from what you pay. Check the FreeDOS flag on the device candidates below and run option verification (/verify) before buying.",
    "닌텐도 스위치는 USB-C PD 15V/2.6A(약 39W)가 필요합니다. USB-A 충전기·저출력 어댑터로는 독 모드·충전이 느리거나 안 됩니다.":
        "Nintendo Switch needs USB-C PD 15 V 2.6 A (about 39 W). USB-A chargers or low-power adapters charge it slowly or not at all in dock mode.",
    "스팀 덱은 45W USB-C PD가 기준입니다. 허브 사용 시 PD 패스스루 출력이 충분한지 확인하세요.":
        "Steam Deck uses 45 W USB-C PD as its baseline. When using a hub, check that PD passthrough output is enough.",
    "멀티 포트 충전기의 포트별 출력 분배표(allocation matrix)는 판매 페이지에 없어 추정하지 않습니다. 최대 출력은 '한 포트만 쓸 때' 기준일 수 있으므로, 노트북과 폰을 함께 꽂으면 출력이 나뉠 수 있습니다.":
        "The per-port output allocation matrix for multi-port chargers is not on the seller page and is not estimated. Max output may be for a single port only, so power may split when a laptop and phone are plugged in together.",
    "USB-C 포트가 1개뿐이라 한 번에 기기 1대만 충전합니다.":
        "Only one USB-C port, so it charges one device at a time.",
    "100W 이상 출력에는 5A·E-Marker(또는 240W EPR) 케이블이 필요합니다. 3A급 케이블에 물리면 60W로 제한될 수 있습니다.":
        "Output of 100 W or more needs a 5 A · E-Marker (or 240 W EPR) cable. A 3 A cable may cap it at 60 W.",
    "책상 뒤·거치대·침대 옆처럼 조금 떨어져 쓰면 길이가 부족할 수 있습니다.":
        "May be too short if used a little farther away (behind a desk, on a stand, by the bed).",
    "데이터 전송 속도·영상 출력 표기가 없습니다. 충전 전용 케이블로 보세요(파일 전송 시 별도 확인).":
        "No data-rate or video-output rating. Treat it as a charge-only cable (check separately for file transfer).",
    "허브의 PD 입력 W가 표기되지 않았거나 패스스루 스펙이 없어, 노트북에 실제로 공급되는 W를 추정하지 않습니다. 100W 입력이 그대로 노트북에 전달된다고 보장할 수 없습니다.":
        "The hub's PD input W is not stated or there is no passthrough spec, so actual W delivered to the laptop is not estimated. A 100 W input is not guaranteed to pass through unchanged.",
    "HDMI 포트 유무와 무관하게 해상도·주사율(=4K@60Hz 등) 표기가 없습니다. 고주사율·고해상도 모니터는 판매처·제조사 스펙을 확인하세요.":
        "No resolution/refresh-rate rating (e.g. 4K@60 Hz), regardless of HDMI ports. Check seller/manufacturer specs for high-refresh or high-resolution monitors.",
    "유선 인터넷이 필요하면 이더넷 포트가 있는 허브를 골라야 합니다.":
        "If you need wired internet, choose a hub with an Ethernet port.",
    "영상 출력이 없는 USB 확장 허브일 수 있습니다.": "It may be a USB-only expansion hub with no video output.",
    "보조배터리로는 기기 최대 속도까지 충전되지 않습니다. 정상 충전은 가능합니다.":
        "The power bank will not reach the device's top charging speed. Normal charging works.",
    "이 조합은 보조배터리(입력 45~100W)를 다시 충전하는 용도입니다. 보조배터리 본체는 포함되지 않습니다.":
        "This build is for recharging the power bank itself (input 45–100 W). The power bank itself is not included.",
    "무선 이어폰·헤드셋은 5W급이면 충분합니다. 고출력 충전기는 과잉이며, 일부 구형 이어폰은 고출력 어댑터에서 충전이 안 될 수 있습니다.":
        "Wireless earbuds/headsets only need about 5 W. High-output chargers are overkill; some older earbuds may not charge from a high-power adapter.",
    "100Wh를 넘어 160Wh 이하이므로 항공사 승인이 필요합니다. 보조배터리는 위탁 수하물 금지·기내 반입이 일반 원칙입니다.":
        "Over 100 Wh and up to 160 Wh, airline approval is required. Power banks are generally carry-on only and forbidden in checked baggage.",
    "100Wh 이하 보조배터리는 항공사 승인 없이 기내 반입할 수 있습니다(위탁 수하물 금지). 항공사·국가별 규정을 확인하세요.":
        "Power banks of 100 Wh or less can be carried on without airline approval (checked baggage forbidden). Check airline and country rules.",
    "특별한 주의 사항은 없습니다. 다만 기기 프로파일은 참고값이므로 정확한 충전 전력은 기기 설명서를 확인하세요.":
        "No special cautions. Note that device profiles are reference values — check the device manual for exact charging power.",
    "이 조합에 들어간 구성품은 무엇인가요?": "What components are in this build?",
    "이 조합에서 특히 주의할 점은?": "What should I watch out for in this build?",
    "표기: ": "Rated: ",
    "PD 입력 ": "PD input ",
    "약 ": "approx. ",
    "출력 미표기": "Output not stated",
    "포트 미표기": "Ports not stated",
    "PPS 미표기": "PPS not stated",
    "정격 미표기": "Rating not stated",
    "전류 미표기": "Current not stated",
    "데이터 미표기": "Data not stated",
    "E-Marker 미표기": "E-Marker not stated",
    "포트 수 미표기": "Port count not stated",
    "HDMI 미표기": "HDMI not stated",
    "유선 LAN 없음": "No wired LAN",
    "PD 출력 미표기": "PD output not stated",
    "USB 속도 미표기": "USB speed not stated",
    "용량 미표기": "Capacity not stated",
    "케이블 미표기": "Cable not stated",
    "영상 미표기": "Video not stated",
    "유선 LAN": "Wired LAN",
    "듀얼": "Dual",
    "PPS 미표기 — 갤럭시 초고속 충전 제한": "PPS not stated — limits Galaxy fast charging",
    "100W+ 케이블 5A·E-Marker 미표기": "100 W+ cable 5 A · E-Marker not stated",
    "허브 PD 패스스루 출력 미표기": "Hub PD passthrough output not stated",
    "허브 영상 출력 스펙 미표기": "Hub video output spec not stated",
    "유선 LAN(이더넷) 포트 없음": "No wired LAN (Ethernet) port",
    "HDMI 포트 미표기": "HDMI port not stated",
    "포트 수 적음": "Few ports",
    "프리도스(OS 미포함)": "FreeDOS (OS not included)",
    "베어본": "Barebone",
    "옵션 상품": "Option item",
    "충전기+케이블+허브+보조배터리": "Charger + cable + hub + power bank",
    "35~70W PD 기준": "35–70 W PD reference",
    "45W 충전 표기 태블릿": "Tablet rated 45 W charging",
    "2.5G 유선 LAN": "2.5G wired LAN",
    "Cat6a 랜케이블": "Cat6a Ethernet cable",
    "2.5G 스위치(허브)": "2.5G switch (hub)",
    "충전기 W만 보면 안 되는 이유": "Why charger W alone isn't enough",
    "PD·PPS·5A·Wh 정리": "PD · PPS · 5A · Wh guide",
    "맥북 에어 완전체 체인": "MacBook Air complete chain",
    "맥북 에어 충전 조합(/for)": "MacBook Air charging set (/for)",
    "충전기·케이블·허브·보조배터리 조합": "Charger, cable, hub and power bank set",
    "노트북": "Laptop",
    "2.5G 인터넷 + Wi-Fi 7 공유기 + Cat6a 유선 체인": "2.5G internet + Wi-Fi 7 router + Cat6a wired chain",
    "2.5G 회선을 살리려면 공유기의 '유선 포트 2.5G' 표기부터. Wi-Fi 7 2.5G 공유기 최저가와 Cat6a·스위치 기준을 정리했습니다.":
        "To use a 2.5G line, start with a router that lists '2.5G wired port'. Cheapest Wi-Fi 7 2.5G router plus Cat6a and switch criteria.",
    "맥북 에어 M5 4K 60Hz 원케이블 세팅": "MacBook Air M5 4K@60 Hz single-cable setup",
    "USB-C 케이블 1개로 4K 60Hz 영상·데이터. 충전은 모니터 PD 출력이 표기되지 않아 65W 충전기로 따로 보장합니다.":
        "One USB-C cable for 4K@60 Hz video and data. The monitor's PD output isn't listed, so a 65 W charger covers charging separately.",
    "맥북 + 갤럭시 S25 100W 출장·여행 1충전기 세팅": "MacBook + Galaxy S25 100 W travel one-charger setup",
    "PD 100W·PPS·4포트 충전기 하나 + 5A 100W 케이블 = 맥북 에어와 갤럭시 S25를 출장·여행지에서 같이 충전.":
        "One 100 W PD · PPS · 4-port charger + 5 A 100 W cable = charge a MacBook Air and Galaxy S25 together on business trips and travel.",
    "기내반입 100Wh 미만 노트북 보조배터리 + 케이블 조합": "Sub-100 Wh carry-on laptop power bank + cable set",
    "20,000mAh = 약 74Wh → 100Wh 이하 기내 반입 가능. PD 45W로 맥북 에어 충전, 5A 케이블까지 세트로.":
        "20,000 mAh = about 74 Wh → carry-on allowed (under 100 Wh). 45 W PD charges a MacBook Air; 5 A cable included in the set.",
    "갤럭시탭 S11 DeX 4K 출력 허브·케이블 조합": "Galaxy Tab S11 DeX 4K output hub & cable set",
    "DeX 4K 60Hz는 4K@60Hz 표기 허브 + PD 패스스루 + 45W 충전기. 4K@30Hz 허브(14,000원)와 헷갈리지 마세요.":
        "DeX 4K@60 Hz needs a hub rated 4K@60 Hz + PD passthrough + a 45 W charger. Don't confuse it with a 4K@30 Hz hub (₩14,000).",

    # -- 스펙 note·값 보충 -----------------------------------------------------
    "유선(케이블 전원)": "Wired (corded power)",
    "높낮이·피벗·VESA": "Height · pivot · VESA",
    "RAM 포함, 저장장치 포함, OS 포함": "RAM included, storage included, OS included",
    "VESA/확장 슬롯/듀얼랜 등": "VESA / expansion slot / dual LAN etc.",
    "서라운드 가상 7.1채널": "Surround virtual 7.1-channel",
    "USB 5.0Gbps · 무전원": "USB 5 Gbps · unpowered",
    "저소음 표기": "Silent-rated",
    "백라이트 미표기 · 멀티페어링 미표기": "Backlight not stated · multipairing not stated",
    "백라이트 RGB LED · 멀티페어링 지원": "RGB LED backlight · multipairing supported",
    "GaN PPS PD 3.0 미포함(분리형)": "GaN PPS PD 3.0 · cable not included (detachable)",
    "GaN PPS PD 3.0 케이블 동봉(분리형)": "GaN PPS PD 3.0 · cable included (detachable)",
    "RAM 8GB · 저장장치 128GB": "RAM 8GB · storage 128GB",
    "RAM 12GB · 저장장치 256GB": "RAM 12GB · storage 256GB",
    "OS 포함, USB-C PD, RAM 확장 가능": "OS included, USB-C PD, RAM expandable",
    "OS 포함, 숫자키패드, 키보드 백라이트": "OS included, numpad, keyboard backlight",
    "OS 미포함(프리도스), RAM 확장 가능, 숫자키패드, 키보드 백라이트": "OS not included (FreeDOS), RAM expandable, numpad, keyboard backlight",
    "VPN, 메시, MU-MIMO": "VPN, mesh, MU-MIMO",
    "스위치 membrane": "Switch membrane",
    "membrane 스위치 특성": "Membrane switch type",
    "버티컬 7버튼": "Vertical 7-button",
    "버티컬 무소음 7버튼": "Vertical silent 7-button",
    "무소음 8버튼": "Silent 8-button",
    "무소음 멀티페어링 AA 건전지 교체형": "Silent multipairing, AA battery (replaceable)",
    "무소음 멀티페어링 USB-C 충전식(내장 배터리)": "Silent multipairing, USB-C rechargeable (built-in battery)",
    "멀티페어링 USB-C 충전식(내장 배터리)": "Multipairing, USB-C rechargeable (built-in battery)",
    "물걸레 별매(미포함) · 자동비움 지원 · HEPA 지원": "Mop sold separately · auto-empty supported · HEPA supported",
    "물걸레 미표기 · 자동비움 미지원/미표기 · HEPA 지원": "Mop not stated · auto-empty not supported/stated · HEPA supported",
    "물걸레 별매(미포함) · 자동비움 미지원/미표기 · HEPA 미표기": "Mop sold separately · auto-empty not supported/stated · HEPA not stated",
    "스위치 mechanical · 스카이 블랙 KTT 저소음바다축": "Switch mechanical · Sky Black KTT silent-sea switch",
    "스위치 mechanical · 라벤더 화이트 저소음 솜사탕축": "Switch mechanical · Lavender White silent cotton-candy switch",
    "무게 320g · 오버이어": "Weight 320 g · over-ear",
    "전력 표시(LED/LCD) · 0.4m": "Power display (LED/LCD) · 0.4 m",
    "아머드 · 0.5m": "Armored · 0.5 m",
    "카탈로그(컴퓨존 수집 252종)에 랜케이블이 없어 링크하지 않습니다. 구매 기준: Cat6a(500MHz·10Gbps·최대 100m) 또는 2.5G만 필요하면 Cat5e 이상.":
        "The catalog (252 Compuzone items) has no LAN cable, so it is not linked. Buying guide: Cat6a (500 MHz · 10 Gbps · up to 100 m), or Cat5e+ if only 2.5G is needed.",
    "카탈로그에 2.5G 스위치가 없습니다. 유선 기기가 3대 이상이면 2.5G 스위치(포트 수·전원 어댑터·팬 유무 확인)를 별도로 고르세요.":
        "The catalog has no 2.5G switch. With 3+ wired devices, pick a 2.5G switch separately (check port count, power adapter, fan).",
    "2.5G LAN 미니PC": "2.5G LAN mini PC",
    "갤럭시탭": "Galaxy Tab",
    "갤럭시탭 S11": "Galaxy Tab S11",
    "그래픽 정보 미표기(중립 45)": "Graphics not stated (neutral 45)",
    "등급 미표기": "rating not stated",
    "백라이트 미표기": "Backlight not stated",
    "멀티페어링 미표기": "multipairing not stated",
    "내장그래픽 Intel UHD": "integrated graphics Intel UHD",
    "내장그래픽 Radeon Graphics": "integrated graphics Radeon Graphics",
    "판매 페이지 스펙 키워드에 단자·PD 관련 표기가 없음": "The seller page spec keywords have no port/PD statement",
    "판매 페이지의 공개 스펙 키워드·고시 정보에 해당 값이 표기되지 않음":
        "The value is not stated in the seller page's public spec keywords or disclosure table",
    "USB-C PD 출력": "USB-C PD output",
    "PD 출력": "PD output",
}

# 시나리오 keywords(검색어) 영문 — i18n_en.SCENARIO_EN 에 없는 항목이라 별도 표로 둔다
KW_EN: dict[str, list[str]] = {
    "macbook-air-m5-4k60-one-cable": ["MacBook Air 4K@60 Hz", "MacBook Air single cable", "Thunderbolt 4 cable 4K@60 Hz",
                                     "USB-C 4K monitor", "MacBook Air external monitor"],
    "macbook-galaxy-s25-100w-travel": ["MacBook Galaxy 100 W charger", "one travel charger",
                                       "100 W PPS 4-port charger", "5 A cable 100 W", "Galaxy S25 fast charger"],
    "2-5g-internet-wifi7-cat6a-chain": ["2.5G router", "Wi-Fi 7 router 2.5G", "Cat6a LAN cable",
                                        "2.5G internet router pick", "ipTIME BE5100 PLUS"],
    "flight-100wh-laptop-powerbank": ["carry-on power bank 100 Wh", "20000 mAh Wh", "laptop power bank airplane",
                                      "45 W power bank MacBook", "power bank airline rules"],
    "galaxy-tab-s11-dex-4k-hub": ["Galaxy Tab S11 DeX", "DeX 4K@60 Hz hub", "Galaxy Tab hub pick",
                                   "4K@60 Hz HDMI hub PD", "Galaxy Tab 45 W charger"],
}
