"""AI Mall MVP — 카테고리·스펙 스키마·제약조건·용도 정의.

사람이 매일 검색하는 대중형 고전환 품목 10개(노트북·모니터·공유기·미니PC·키보드·마우스·
청소기·충전기/보조배터리·헤드셋·태블릿)를 대상으로, AI 에이전트가 비교·추천·호환성 판정에
바로 쓸 수 있는 정규화 속성 키와 단위를 정의한다.
"""

from __future__ import annotations

from typing import Any

SITE_NAME = "AI Mall"
SITE_NAME_KO = "AI 몰"
SITE_TAGLINE = "AI가 스펙·실총액·호환성을 계산하는 쇼핑 판단 엔진"
SITE_DESCRIPTION = (
    "노트북·모니터·공유기·미니PC·키보드·마우스·청소기·충전기·헤드셋·태블릿의 실제 판매가와 "
    "정규화 스펙을 비교하고, 예산·용도·호환성 제약으로 추천하며, 옵션 함정과 배송비를 포함한 "
    "실총액을 계산하는 무료 AI 쇼핑 비교 허브. 사람용 HTML과 AI 에이전트용 MCP·마크다운을 함께 제공."
)

# ---------------------------------------------------------------------------
# 카테고리 메타
# ---------------------------------------------------------------------------
# key: 정규 카테고리 slug (URL /c/{key}, /c/{key}.md)
# compuzone: (BigDivNo, MediumDivNo) — 수집기(collector.py)가 사용하는 원천 카테고리 식별자.
CATEGORIES: dict[str, dict[str, Any]] = {
    "laptop": {
        "name_ko": "노트북",
        "emoji": "💻",
        "heading": "노트북",
        "tagline": "무게·배터리·RAM·OS 포함 여부까지 실총액으로 비교",
        "description": (
            "사무·인강용부터 게이밍·영상편집까지 노트북의 CPU·RAM·저장장치·화면·무게·배터리·"
            "프리도스(OS 미포함) 여부를 정규화해 비교합니다. 옵션으로 RAM·SSD·윈도우를 추가해야 "
            "하는 상품은 실제 결제 총액 기준으로 다시 계산합니다."
        ),
        "compuzone": {"big": 2, "medium": 1007, "page_type": "ProductList"},
        "search_intent": ["노트북 추천", "가성비 노트북", "대학생 노트북", "사무용 노트북", "가벼운 노트북"],
        "icon_bg": "#e8f1ff",
    },
    "monitor": {
        "name_ko": "모니터",
        "emoji": "🖥️",
        "heading": "모니터",
        "tagline": "해상도·주사율·USB-C 충전 출력·높낮이 조절로 고르기",
        "description": (
            "24·27·32인치 사무용·게이밍·4K 모니터를 해상도, 주사율, 패널, 밝기, 색재현, "
            "높낮이·피벗 조절, VESA 마운트, USB-C 충전 출력(PD W)까지 비교합니다. "
            "노트북과 연결해 '모니터 USB-C로 노트북을 충전할 수 있는지'도 판정합니다."
        ),
        "compuzone": {"big": 5, "medium": 1022, "page_type": "ProductList"},
        "search_intent": ["모니터 추천", "사무용 모니터", "게이밍 모니터", "4K 모니터", "USB-C 모니터"],
        "icon_bg": "#eef6ee",
    },
    "router": {
        "name_ko": "공유기",
        "emoji": "📶",
        "heading": "공유기",
        "tagline": "Wi-Fi 7·2.5G WAN·LAN 포트·메시 지원으로 인터넷 환경에 맞추기",
        "description": (
            "ipTIME·ASUS 등 유무선 공유기의 Wi-Fi 세대(Wi-Fi 5/6/6E/7), 밴드 구성, "
            "무선 속도, 유선 WAN/LAN 속도와 포트 수, VPN·메시 지원을 비교합니다. "
            "계약한 인터넷 속도와 유선 연결 기기 수에 맞는 공유기를 찾습니다."
        ),
        "compuzone": {"big": 12, "medium": 1057, "page_type": "ProductList"},
        "search_intent": ["공유기 추천", "WiFi7 공유기", "iptime 공유기", "원룸 공유기", "기가 공유기"],
        "icon_bg": "#f1ecff",
    },
    "mini-pc": {
        "name_ko": "미니PC",
        "emoji": "🧊",
        "heading": "미니PC",
        "tagline": "베어본(RAM·SSD·OS 별도) 함정과 확장 슬롯을 확인",
        "description": (
            "손바닥 크기 미니PC·NUC의 CPU, RAM·SSD 포함 여부(베어본 여부), OS, 무선랜·유선랜, "
            "HDMI/DP/USB-C 출력과 확장 슬롯을 비교합니다. 베어본 상품은 별도로 사야 할 부품과 "
            "비용이 빠진 가격임을 명확히 표시합니다."
        ),
        "compuzone": {"big": 1, "medium": 1005, "page_type": "ProductList"},
        "search_intent": ["미니PC 추천", "미니PC 베어본", "NUC 추천", "홈서버 미니PC", "인강용 미니PC"],
        "icon_bg": "#e9f7f7",
    },
    "keyboard": {
        "name_ko": "키보드",
        "emoji": "⌨️",
        "heading": "키보드",
        "tagline": "스위치 방식·유무선·블루투스·배열을 용도에 맞춰 비교",
        "description": (
            "사무용·가성비·게이밍·저소음 키보드를 기계식/멤브레인/팬타그래프/무접점 스위치, "
            "유선·2.4GHz 무선·블루투스 지원, 배열(풀배열/텐키리스), 백라이트, 충전·건전지 방식으로 비교합니다."
        ),
        "compuzone": {"big": 8, "medium": 1018, "page_type": "ProductList"},
        "search_intent": ["키보드 추천", "무선 키보드", "기계식 키보드", "사무용 키보드", "조용한 키보드"],
        "icon_bg": "#fff4e5",
    },
    "mouse": {
        "name_ko": "마우스",
        "emoji": "🖱️",
        "heading": "마우스",
        "tagline": "무소음·버티컬·DPI·연결 방식으로 손목과 용도에 맞추기",
        "description": (
            "사무용·가성비·게이밍·버티컬 마우스를 유선/무선/블루투스 지원, 최대 DPI, 버튼 수, "
            "무소음 여부, 버티컬 인체공학 형태, 충전·건전지 방식으로 비교합니다."
        ),
        "compuzone": {"big": 8, "medium": 1345, "page_type": "ProductList"},
        "search_intent": ["마우스 추천", "무소음 마우스", "버티컬 마우스", "게이밍 마우스", "무선 마우스"],
        "icon_bg": "#fdeef3",
    },
    "vacuum": {
        "name_ko": "청소기",
        "emoji": "🧹",
        "heading": "청소기",
        "tagline": "흡입력(Pa·W 구분)·사용시간·무게·물걸레·자동비움으로 비교",
        "description": (
            "무선 핸디스틱 청소기, 로봇청소기, 유선 캐니스터 청소기를 흡입력(Pa 또는 W — 단위를 섞지 않음), "
            "최대 사용시간, 무게, 먼지통·HEPA 필터, 물걸레 포함 여부, 올인원 스테이션(자동 먼지비움)으로 비교합니다."
        ),
        "compuzone": {"big": 13, "medium": 1352, "page_type": "ProductList"},
        "search_intent": ["무선청소기 추천", "로봇청소기 추천", "원룸 청소기", "가성비 청소기", "다이슨 대체"],
        "icon_bg": "#eef4ff",
    },
    "charger": {
        "name_ko": "충전기·보조배터리",
        "emoji": "🔌",
        "heading": "충전기 · 보조배터리",
        "tagline": "PD 출력(W)·포트 수·용량(mAh)으로 노트북·폰 충전 가능 여부 판정",
        "description": (
            "GaN 멀티 충전기와 보조배터리를 최대 출력(W), PD 출력(W), C/A 포트 수, PPS 지원, "
            "배터리 용량(mAh), 무게로 비교합니다. 노트북이 요구하는 PD 출력과 비교해 충전 가능 여부를 판정합니다."
        ),
        "compuzone": {"big": 88, "medium": 1185, "page_type": "ProductList"},
        "search_intent": ["충전기 추천", "GaN 충전기", "보조배터리 추천", "노트북 충전기", "PD 충전기"],
        "icon_bg": "#fff9db",
    },
    "headset": {
        "name_ko": "헤드셋",
        "emoji": "🎧",
        "heading": "헤드셋",
        "tagline": "유·무선 연결·가상 7.1·마이크·배터리 시간으로 비교",
        "description": (
            "게이밍 헤드셋과 인강·어학용 유선 헤드셋을 연결 방식(USB·3.5mm·2.4GHz 무선·블루투스), "
            "가상 7.1채널, 마이크 형태, 배터리 사용시간, 무게, 콘솔 호환(PS5/Switch/Xbox)으로 비교합니다."
        ),
        "compuzone": {"big": 7, "medium": 1163, "page_type": "ProductList"},
        "search_intent": ["헤드셋 추천", "게이밍 헤드셋", "무선 헤드셋", "인강 헤드셋", "가성비 헤드셋"],
        "icon_bg": "#f0f0ff",
    },
    "tablet": {
        "name_ko": "태블릿",
        "emoji": "📱",
        "heading": "태블릿",
        "tagline": "화면·RAM·저장공간·배터리·Wi-Fi/5G로 필기·인강용 비교",
        "description": (
            "갤럭시탭·레노버 태블릿을 화면 크기, 해상도, 패널, 주사율, RAM, 저장공간, "
            "배터리 용량, 무게, Wi-Fi/5G 여부로 비교합니다. 대학생 필기·인강·영상 시청 용도에 맞춰 추천합니다."
        ),
        "compuzone": {"big": 2, "medium": 1205, "page_type": "ProductList"},
        "search_intent": ["태블릿 추천", "대학생 태블릿", "갤럭시탭 추천", "가성비 태블릿", "인강 태블릿"],
        "icon_bg": "#eaf7ee",
    },
    "cable": {
        "name_ko": "USB-C 케이블",
        "emoji": "🔗",
        "heading": "USB-C 케이블",
        "tagline": "100W·240W·5A·E-Marker·전송속도로 충전 병목과 영상 출력까지 판정",
        "description": (
            "USB-C to USB-C 케이블을 최대 충전 출력(W), 최대 전류(A), 데이터 속도(Gbps), "
            "영상 출력, 길이, E-Marker 칩 표기로 비교합니다. 충전기가 100W·240W를 내도 케이블이 "
            "3A·60W급이면 병목이 되므로, 충전기 출력과 케이블 정격을 함께 확인하도록 돕습니다."
        ),
        "compuzone": {"search": "USB-C 케이블 100W", "page_type": "Search"},
        "search_intent": ["USB-C 케이블", "C to C 케이블 100W", "240W 케이블", "5A 케이블", "썬더볼트 케이블"],
        "icon_bg": "#eef2ff",
    },
    "hub": {
        "name_ko": "USB-C 허브",
        "emoji": "🧩",
        "heading": "USB-C 허브 · 도킹스테이션",
        "tagline": "포트 수·HDMI·유선 LAN·카드리더·PD 패스스루로 멀티허브 비교",
        "description": (
            "USB-C 멀티허브와 도킹스테이션을 총 포트 수, USB-A/USB-C 포트, HDMI 영상 출력, "
            "유선 LAN(이더넷), SD·microSD 리더, PD 충전 패스스루(W), USB 데이터 속도, "
            "전원 방식(무전원/유전원)으로 비교합니다. 노트북·태블릿을 한 번에 연결할 허브를 고릅니다."
        ),
        "compuzone": {"search": "USB-C 멀티허브", "page_type": "Search"},
        "search_intent": ["USB-C 허브", "USB 허브 추천", "멀티허브", "도킹스테이션", "노트북 허브"],
        "icon_bg": "#e8f6f3",
    },
}

CATEGORY_ORDER = [
    "laptop", "monitor", "router", "mini-pc", "keyboard",
    "mouse", "vacuum", "charger", "headset", "tablet",
    "cable", "hub",
]

# ---------------------------------------------------------------------------
# 카테고리별 정규화 스펙 스키마
# (key, 라벨, 단위, 표시 형식 kind)
# kind: text | int | number | bool | list | enum | price_per
# ---------------------------------------------------------------------------
SPEC_SCHEMA: dict[str, list[dict[str, Any]]] = {
    "laptop": [
        {"key": "cpu_brand", "label": "CPU 제조사", "unit": "", "kind": "enum", "better": None},
        {"key": "cpu_family", "label": "CPU 계열", "unit": "", "kind": "text", "better": None},
        {"key": "cpu_model", "label": "CPU 모델", "unit": "", "kind": "text", "better": None},
        {"key": "cpu_cores", "label": "CPU 코어", "unit": "코어", "kind": "int", "better": "high"},
        {"key": "gpu_type", "label": "그래픽", "unit": "", "kind": "enum", "better": None},
        {"key": "gpu_model", "label": "GPU 모델", "unit": "", "kind": "text", "better": None},
        {"key": "ram_gb", "label": "RAM", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "ram_expandable", "label": "RAM 확장", "unit": "", "kind": "bool", "better": True},
        {"key": "storage_gb", "label": "저장장치", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "screen_inch", "label": "화면 크기", "unit": "인치", "kind": "number", "better": None},
        {"key": "resolution", "label": "해상도", "unit": "", "kind": "text", "better": None},
        {"key": "refresh_hz", "label": "주사율", "unit": "Hz", "kind": "int", "better": "high"},
        {"key": "panel", "label": "패널", "unit": "", "kind": "text", "better": None},
        {"key": "brightness_nits", "label": "밝기", "unit": "nit", "kind": "int", "better": "high"},
        {"key": "weight_kg", "label": "무게", "unit": "kg", "kind": "number", "better": "low"},
        {"key": "battery_wh", "label": "배터리", "unit": "Wh", "kind": "number", "better": "high"},
        {"key": "os", "label": "운영체제", "unit": "", "kind": "text", "better": None},
        {"key": "os_included", "label": "OS 포함", "unit": "", "kind": "bool", "better": True},
        {"key": "usb_pd", "label": "USB-C PD 충전", "unit": "", "kind": "bool", "better": True},
        {"key": "ports", "label": "단자", "unit": "", "kind": "list", "better": None},
        {"key": "numpad", "label": "숫자 키패드", "unit": "", "kind": "bool", "better": None},
        {"key": "keyboard_backlight", "label": "키보드 백라이트", "unit": "", "kind": "bool", "better": None},
        {"key": "webcam", "label": "웹캠", "unit": "", "kind": "text", "better": None},
        {"key": "weight_kg_max", "label": "무게(상한 표기)", "unit": "kg", "kind": "number", "better": "low"},
    ],
    "monitor": [
        {"key": "screen_inch", "label": "화면 크기", "unit": "인치", "kind": "number", "better": None},
        {"key": "resolution", "label": "해상도", "unit": "", "kind": "text", "better": None},
        {"key": "panel", "label": "패널", "unit": "", "kind": "text", "better": None},
        {"key": "refresh_hz", "label": "주사율", "unit": "Hz", "kind": "int", "better": "high"},
        {"key": "response_ms", "label": "응답속도", "unit": "ms", "kind": "number", "better": "low"},
        {"key": "brightness_nits", "label": "밝기", "unit": "nit", "kind": "int", "better": "high"},
        {"key": "contrast_ratio", "label": "명암비", "unit": "", "kind": "text", "better": None},
        {"key": "hdr", "label": "HDR", "unit": "", "kind": "text", "better": None},
        {"key": "srgb_pct", "label": "sRGB 색재현", "unit": "%", "kind": "int", "better": "high"},
        {"key": "height_adjustable", "label": "높낮이 조절", "unit": "", "kind": "bool", "better": True},
        {"key": "pivot", "label": "피벗(세로 회전)", "unit": "", "kind": "bool", "better": True},
        {"key": "vesa_mm", "label": "VESA 마운트", "unit": "mm", "kind": "text", "better": None},
        {"key": "usb_c", "label": "USB-C 단자", "unit": "", "kind": "bool", "better": True},
        {"key": "usb_c_pd_w", "label": "USB-C 충전 출력(PD)", "unit": "W", "kind": "int", "better": "high"},
        {"key": "hdmi_ports", "label": "HDMI 포트", "unit": "개", "kind": "int", "better": None},
        {"key": "dp_ports", "label": "DP 포트", "unit": "개", "kind": "int", "better": None},
        {"key": "dsub", "label": "D-SUB(VGA)", "unit": "", "kind": "bool", "better": None},
        {"key": "usb_hub", "label": "USB 허브", "unit": "", "kind": "bool", "better": True},
        {"key": "speakers", "label": "내장 스피커", "unit": "", "kind": "bool", "better": None},
        {"key": "curved", "label": "곡면", "unit": "", "kind": "bool", "better": None},
        {"key": "weight_kg", "label": "무게", "unit": "kg", "kind": "number", "better": "low"},
    ],
    "router": [
        {"key": "wifi_standard", "label": "Wi-Fi 규격", "unit": "", "kind": "enum", "better": None},
        {"key": "wifi_rank", "label": "Wi-Fi 세대 점수", "unit": "", "kind": "number", "better": "high"},
        {"key": "bands", "label": "밴드 수", "unit": "밴드", "kind": "int", "better": "high"},
        {"key": "band_names", "label": "지원 주파수", "unit": "", "kind": "list", "better": None},
        {"key": "wireless_speed_mbps", "label": "무선 최대 속도", "unit": "Mbps", "kind": "int", "better": "high"},
        {"key": "wired_speed_mbps", "label": "유선 최대 속도", "unit": "Mbps", "kind": "int", "better": "high"},
        {"key": "wan_ports", "label": "WAN 포트", "unit": "개", "kind": "int", "better": None},
        {"key": "lan_ports", "label": "LAN 포트", "unit": "개", "kind": "int", "better": "high"},
        {"key": "antennas", "label": "안테나", "unit": "개", "kind": "int", "better": None},
        {"key": "vpn", "label": "VPN 지원", "unit": "", "kind": "bool", "better": True},
        {"key": "mesh", "label": "메시(Easy Mesh)", "unit": "", "kind": "bool", "better": True},
        {"key": "usb_port", "label": "USB 포트", "unit": "", "kind": "bool", "better": None},
        {"key": "mu_mimo", "label": "MU-MIMO", "unit": "", "kind": "bool", "better": None},
    ],
    "mini-pc": [
        {"key": "cpu_brand", "label": "CPU 제조사", "unit": "", "kind": "enum", "better": None},
        {"key": "cpu_family", "label": "CPU 계열", "unit": "", "kind": "text", "better": None},
        {"key": "cpu_model", "label": "CPU 모델", "unit": "", "kind": "text", "better": None},
        {"key": "ram_gb", "label": "RAM 포함", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "ram_type", "label": "RAM 규격", "unit": "", "kind": "text", "better": None},
        {"key": "ram_slots", "label": "RAM 슬롯", "unit": "개", "kind": "int", "better": "high"},
        {"key": "storage_gb", "label": "저장장치 포함", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "storage_type", "label": "저장장치 방식", "unit": "", "kind": "text", "better": None},
        {"key": "os", "label": "운영체제", "unit": "", "kind": "text", "better": None},
        {"key": "os_included", "label": "OS 포함", "unit": "", "kind": "bool", "better": True},
        {"key": "barebone", "label": "베어본 여부", "unit": "", "kind": "bool", "better": False},
        {"key": "wifi_standard", "label": "무선랜", "unit": "", "kind": "text", "better": None},
        {"key": "lan_speed_mbps", "label": "유선랜", "unit": "Mbps", "kind": "int", "better": "high"},
        {"key": "dual_lan", "label": "듀얼 LAN", "unit": "", "kind": "bool", "better": None},
        {"key": "ports", "label": "단자", "unit": "", "kind": "list", "better": None},
        {"key": "thunderbolt", "label": "썬더볼트/USB4", "unit": "", "kind": "bool", "better": True},
        {"key": "vesa", "label": "VESA 마운트", "unit": "", "kind": "bool", "better": None},
    ],
    "keyboard": [
        {"key": "switch_type", "label": "스위치 방식", "unit": "", "kind": "enum", "better": None},
        {"key": "switch_name", "label": "스위치", "unit": "", "kind": "text", "better": None},
        {"key": "connectivity", "label": "연결 방식", "unit": "", "kind": "list", "better": None},
        {"key": "layout", "label": "배열", "unit": "", "kind": "text", "better": None},
        {"key": "key_count", "label": "키 수", "unit": "키", "kind": "int", "better": None},
        {"key": "battery_type", "label": "전원", "unit": "", "kind": "text", "better": None},
        {"key": "backlight", "label": "백라이트", "unit": "", "kind": "text", "better": None},
        {"key": "keycap", "label": "키캡", "unit": "", "kind": "text", "better": None},
        {"key": "actuation_g", "label": "키압", "unit": "g", "kind": "int", "better": None},
        {"key": "weight_g", "label": "무게", "unit": "g", "kind": "int", "better": "low"},
        {"key": "multi_pairing", "label": "멀티페어링", "unit": "", "kind": "bool", "better": True},
    ],
    "mouse": [
        {"key": "connectivity", "label": "연결 방식", "unit": "", "kind": "list", "better": None},
        {"key": "sensor", "label": "센서", "unit": "", "kind": "text", "better": None},
        {"key": "dpi_max", "label": "최대 DPI", "unit": "DPI", "kind": "int", "better": "high"},
        {"key": "buttons", "label": "버튼 수", "unit": "개", "kind": "int", "better": None},
        {"key": "battery_type", "label": "전원", "unit": "", "kind": "text", "better": None},
        {"key": "silent", "label": "무소음", "unit": "", "kind": "bool", "better": None},
        {"key": "vertical", "label": "버티컬 인체공학", "unit": "", "kind": "bool", "better": None},
        {"key": "multi_pairing", "label": "멀티페어링", "unit": "", "kind": "bool", "better": True},
        {"key": "receiver", "label": "수신기", "unit": "", "kind": "text", "better": None},
        {"key": "weight_g", "label": "무게", "unit": "g", "kind": "int", "better": "low"},
    ],
    "vacuum": [
        {"key": "vacuum_type", "label": "청소기 유형", "unit": "", "kind": "enum", "better": None},
        {"key": "corded", "label": "유선", "unit": "", "kind": "bool", "better": None},
        {"key": "suction_pa", "label": "흡입력(Pa 표기)", "unit": "Pa", "kind": "int", "better": "high"},
        {"key": "suction_w", "label": "흡입력(W 표기)", "unit": "W", "kind": "int", "better": "high"},
        {"key": "runtime_min", "label": "최대 사용시간", "unit": "분", "kind": "int", "better": "high"},
        {"key": "charge_time_min", "label": "충전 시간", "unit": "분", "kind": "int", "better": "low"},
        {"key": "weight_kg", "label": "무게", "unit": "kg", "kind": "number", "better": "low"},
        {"key": "mop", "label": "물걸레", "unit": "", "kind": "enum", "better": None},
        {"key": "auto_empty", "label": "자동 먼지비움 스테이션", "unit": "", "kind": "bool", "better": True},
        {"key": "hepa", "label": "HEPA 필터", "unit": "", "kind": "bool", "better": None},
        {"key": "dustbin_type", "label": "먼지통 방식", "unit": "", "kind": "text", "better": None},
        {"key": "battery_count", "label": "분리형 배터리", "unit": "개", "kind": "int", "better": "high"},
        {"key": "noise_dba", "label": "소음", "unit": "dBA", "kind": "number", "better": "low"},
        {"key": "threshold_cm", "label": "문턱 넘기", "unit": "cm", "kind": "number", "better": "high"},
        {"key": "cord_length_m", "label": "코드 길이", "unit": "m", "kind": "number", "better": "high"},
    ],
    "charger": [
        {"key": "device_type", "label": "종류", "unit": "", "kind": "enum", "better": None},
        {"key": "max_output_w", "label": "최대 출력", "unit": "W", "kind": "int", "better": "high"},
        {"key": "pd_output_w", "label": "PD 출력", "unit": "W", "kind": "int", "better": "high"},
        {"key": "ports_total", "label": "총 포트 수", "unit": "개", "kind": "int", "better": None},
        {"key": "usb_c_ports", "label": "USB-C 포트", "unit": "개", "kind": "int", "better": None},
        {"key": "usb_a_ports", "label": "USB-A 포트", "unit": "개", "kind": "int", "better": None},
        {"key": "pd_version", "label": "PD 규격", "unit": "", "kind": "text", "better": None},
        {"key": "pps", "label": "PPS 지원", "unit": "", "kind": "bool", "better": None},
        {"key": "gan", "label": "GaN", "unit": "", "kind": "bool", "better": None},
        {"key": "capacity_mah", "label": "배터리 용량", "unit": "mAh", "kind": "int", "better": "high"},
        {"key": "cable_included", "label": "케이블 포함", "unit": "", "kind": "text", "better": None},
        {"key": "weight_g", "label": "무게", "unit": "g", "kind": "number", "better": "low"},
    ],
    "headset": [
        {"key": "connectivity", "label": "연결 방식", "unit": "", "kind": "list", "better": None},
        {"key": "surround", "label": "가상 서라운드", "unit": "", "kind": "text", "better": None},
        {"key": "microphone", "label": "마이크", "unit": "", "kind": "text", "better": None},
        {"key": "battery_hours", "label": "배터리 사용시간", "unit": "시간", "kind": "number", "better": "high"},
        {"key": "weight_g", "label": "무게", "unit": "g", "kind": "int", "better": "low"},
        {"key": "earcup", "label": "형태", "unit": "", "kind": "text", "better": None},
        {"key": "impedance_ohm", "label": "임피던스", "unit": "Ω", "kind": "number", "better": None},
        {"key": "mic_noise_cancel", "label": "마이크 노이즈 캔슬링", "unit": "", "kind": "bool", "better": True},
        {"key": "ps5", "label": "PS5 호환", "unit": "", "kind": "bool", "better": None},
        {"key": "switch_compat", "label": "Switch 호환", "unit": "", "kind": "bool", "better": None},
        {"key": "xbox", "label": "Xbox 호환", "unit": "", "kind": "bool", "better": None},
    ],
    "tablet": [
        {"key": "screen_inch", "label": "화면 크기", "unit": "인치", "kind": "number", "better": None},
        {"key": "resolution", "label": "해상도", "unit": "", "kind": "text", "better": None},
        {"key": "panel", "label": "패널", "unit": "", "kind": "text", "better": None},
        {"key": "refresh_hz", "label": "주사율", "unit": "Hz", "kind": "int", "better": "high"},
        {"key": "ram_gb", "label": "RAM", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "storage_gb", "label": "저장공간", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "battery_mah", "label": "배터리 용량", "unit": "mAh", "kind": "int", "better": "high"},
        {"key": "weight_g", "label": "무게", "unit": "g", "kind": "int", "better": "low"},
        {"key": "charging_w", "label": "고속충전", "unit": "W", "kind": "int", "better": "high"},
        {"key": "network", "label": "통신", "unit": "", "kind": "text", "better": None},
        {"key": "wifi_standard", "label": "무선랜", "unit": "", "kind": "text", "better": None},
        {"key": "microsd_max_gb", "label": "microSD 최대", "unit": "GB", "kind": "int", "better": "high"},
        {"key": "water_resist", "label": "방수·방진", "unit": "", "kind": "text", "better": None},
        {"key": "thickness_mm", "label": "두께", "unit": "mm", "kind": "number", "better": "low"},
    ],
    "cable": [
        {"key": "connector", "label": "커넥터", "unit": "", "kind": "text", "better": None},
        {"key": "max_power_w", "label": "최대 충전 출력", "unit": "W", "kind": "int", "better": "high"},
        {"key": "max_current_a", "label": "최대 전류", "unit": "A", "kind": "number", "better": "high"},
        {"key": "data_rate_gbps", "label": "데이터 전송 속도", "unit": "Gbps", "kind": "number", "better": "high"},
        {"key": "video_output", "label": "영상 출력", "unit": "", "kind": "text", "better": None},
        {"key": "length_m", "label": "케이블 길이", "unit": "m", "kind": "number", "better": None},
        {"key": "e_marker", "label": "E-Marker 칩", "unit": "", "kind": "bool", "better": True},
        {"key": "feature", "label": "특징", "unit": "", "kind": "text", "better": None},
    ],
    "hub": [
        {"key": "hub_type", "label": "유형", "unit": "", "kind": "enum", "better": None},
        {"key": "ports_total", "label": "총 포트 수", "unit": "개", "kind": "int", "better": "high"},
        {"key": "usb_a_ports", "label": "USB-A 포트", "unit": "개", "kind": "int", "better": "high"},
        {"key": "usb_c_ports", "label": "USB-C 포트", "unit": "개", "kind": "int", "better": "high"},
        {"key": "hdmi_ports", "label": "HDMI 포트", "unit": "개", "kind": "int", "better": "high"},
        {"key": "ethernet", "label": "유선 LAN(이더넷)", "unit": "", "kind": "bool", "better": True},
        {"key": "card_reader", "label": "SD·microSD 리더", "unit": "", "kind": "bool", "better": True},
        {"key": "pd_input_w", "label": "PD 충전 패스스루", "unit": "W", "kind": "int", "better": "high"},
        {"key": "max_video", "label": "최대 영상 출력", "unit": "", "kind": "text", "better": None},
        {"key": "data_rate_gbps", "label": "USB 데이터 속도", "unit": "Gbps", "kind": "number", "better": "high"},
        {"key": "power_mode", "label": "전원 방식", "unit": "", "kind": "enum", "better": None},
    ],
}

# ---------------------------------------------------------------------------
# 용도(use case) 프리셋 — 추천 점수 가중치 및 설명
# 가중치 키: value(가격 대비), performance(성능), display(화면), portability(휴대/무게),
#           battery(배터리/사용시간), features(용도별 핵심 기능), expandability(확장성),
#           quiet(소음), output(출력), capacity(용량)
# ---------------------------------------------------------------------------
USE_CASES: dict[str, dict[str, dict[str, Any]]] = {
    "laptop": {
        "office_study": {"label": "사무·인강용", "weights": {"value": 28, "performance": 22, "display": 12, "portability": 20, "battery": 10, "features": 8}},
        "portable": {"label": "휴대성 최우선", "weights": {"value": 14, "performance": 18, "display": 10, "portability": 40, "battery": 14, "features": 4}},
        "gaming": {"label": "게이밍", "weights": {"value": 18, "performance": 46, "display": 18, "portability": 4, "battery": 2, "features": 12}},
        "creator": {"label": "영상편집·디자인", "weights": {"value": 14, "performance": 32, "display": 26, "portability": 10, "battery": 6, "features": 12}},
        "coding": {"label": "개발·코딩", "weights": {"value": 18, "performance": 30, "display": 14, "portability": 14, "battery": 12, "features": 12}},
        "budget": {"label": "가성비 우선", "weights": {"value": 50, "performance": 18, "display": 10, "portability": 10, "battery": 6, "features": 6}},
    },
    "monitor": {
        "office": {"label": "사무·인강용", "weights": {"value": 30, "display": 34, "ergonomics": 20, "refresh": 8, "connectivity": 8}},
        "gaming": {"label": "게이밍", "weights": {"value": 18, "display": 14, "ergonomics": 8, "refresh": 42, "connectivity": 18}},
        "design": {"label": "디자인·색정확도", "weights": {"value": 16, "display": 46, "ergonomics": 16, "refresh": 6, "connectivity": 16}},
        "coding": {"label": "개발·멀티태스킹", "weights": {"value": 22, "display": 30, "ergonomics": 24, "refresh": 6, "connectivity": 18}},
        "budget": {"label": "가성비 우선", "weights": {"value": 52, "display": 24, "ergonomics": 10, "refresh": 6, "connectivity": 8}},
    },
    "router": {
        "studio": {"label": "원룸·소형 오피스", "weights": {"value": 30, "wifi": 26, "wired": 20, "features": 14, "coverage": 10}},
        "wifi7": {"label": "Wi-Fi 7 최신 규격", "weights": {"value": 12, "wifi": 48, "wired": 22, "features": 12, "coverage": 6}},
        "gaming": {"label": "게이밍·저지연", "weights": {"value": 16, "wifi": 32, "wired": 26, "features": 20, "coverage": 6}},
        "smarthome": {"label": "스마트홈·메시", "weights": {"value": 22, "wifi": 28, "wired": 16, "features": 24, "coverage": 10}},
        "budget": {"label": "가성비 우선", "weights": {"value": 50, "wifi": 20, "wired": 14, "features": 10, "coverage": 6}},
    },
    "mini-pc": {
        "office_study": {"label": "사무·인강용", "weights": {"value": 30, "performance": 24, "completeness": 26, "connectivity": 12, "features": 8}},
        "media_server": {"label": "홈서버·미디어", "weights": {"value": 20, "performance": 22, "completeness": 14, "connectivity": 26, "features": 18}},
        "coding": {"label": "개발·가상화", "weights": {"value": 14, "performance": 34, "completeness": 14, "connectivity": 16, "features": 22}},
        "creator": {"label": "영상·그래픽", "weights": {"value": 12, "performance": 44, "completeness": 18, "connectivity": 14, "features": 12}},
        "budget": {"label": "가성비 우선", "weights": {"value": 46, "performance": 18, "completeness": 20, "connectivity": 10, "features": 6}},
    },
    "keyboard": {
        "office": {"label": "사무용", "weights": {"value": 30, "quiet": 22, "feel": 18, "connectivity": 18, "features": 12}},
        "silent": {"label": "저소음", "weights": {"value": 22, "quiet": 38, "feel": 16, "connectivity": 14, "features": 10}},
        "gaming": {"label": "게이밍", "weights": {"value": 18, "quiet": 6, "feel": 30, "connectivity": 16, "features": 30}},
        "portable": {"label": "휴대·멀티기기", "weights": {"value": 18, "quiet": 14, "feel": 12, "connectivity": 36, "features": 20}},
        "budget": {"label": "가성비 우선", "weights": {"value": 52, "quiet": 12, "feel": 14, "connectivity": 12, "features": 10}},
    },
    "mouse": {
        "office": {"label": "사무용", "weights": {"value": 30, "comfort": 26, "connectivity": 20, "precision": 10, "features": 14}},
        "ergonomic": {"label": "손목 부담 최소", "weights": {"value": 18, "comfort": 44, "connectivity": 16, "precision": 8, "features": 14}},
        "gaming": {"label": "게이밍", "weights": {"value": 16, "comfort": 16, "connectivity": 14, "precision": 36, "features": 18}},
        "portable": {"label": "휴대·멀티기기", "weights": {"value": 20, "comfort": 16, "connectivity": 36, "precision": 10, "features": 18}},
        "budget": {"label": "가성비 우선", "weights": {"value": 52, "comfort": 16, "connectivity": 12, "precision": 10, "features": 10}},
    },
    "vacuum": {
        "one_room": {"label": "원룸·자취", "weights": {"value": 30, "suction": 20, "runtime": 14, "lightness": 20, "features": 16}},
        "pet": {"label": "반려동물 가정", "weights": {"value": 18, "suction": 30, "runtime": 12, "lightness": 10, "features": 30}},
        "robot": {"label": "로봇청소기", "weights": {"value": 18, "suction": 26, "runtime": 10, "lightness": 4, "features": 42}},
        "bedding": {"label": "침구·미세먼지", "weights": {"value": 24, "suction": 26, "runtime": 12, "lightness": 12, "features": 26}},
        "budget": {"label": "가성비 우선", "weights": {"value": 52, "suction": 18, "runtime": 12, "lightness": 10, "features": 8}},
    },
    "charger": {
        "phone": {"label": "스마트폰 충전", "weights": {"value": 30, "power": 24, "ports": 18, "portability": 20, "features": 8}},
        "laptop": {"label": "노트북 충전", "weights": {"value": 20, "power": 46, "ports": 16, "portability": 8, "features": 10}},
        "travel": {"label": "여행·멀티 충전", "weights": {"value": 18, "power": 26, "ports": 30, "portability": 16, "features": 10}},
        "powerbank": {"label": "보조배터리", "weights": {"value": 22, "power": 28, "ports": 12, "portability": 16, "features": 22}},
        "budget": {"label": "가성비 우선", "weights": {"value": 52, "power": 18, "ports": 12, "portability": 12, "features": 6}},
    },
    "headset": {
        "gaming": {"label": "게이밍", "weights": {"value": 20, "sound": 24, "mic": 16, "battery": 10, "comfort": 14, "connectivity": 16}},
        "class": {"label": "인강·어학", "weights": {"value": 34, "sound": 16, "mic": 28, "battery": 4, "comfort": 18, "connectivity": 10}},
        "wireless": {"label": "무선 편의", "weights": {"value": 16, "sound": 20, "mic": 14, "battery": 30, "comfort": 12, "connectivity": 18}},
        "budget": {"label": "가성비 우선", "weights": {"value": 54, "sound": 14, "mic": 12, "battery": 4, "comfort": 10, "connectivity": 6}},
    },
    "tablet": {
        "study": {"label": "필기·인강", "weights": {"value": 26, "display": 22, "performance": 20, "battery": 16, "portability": 16}},
        "media": {"label": "영상·콘텐츠 소비", "weights": {"value": 24, "display": 36, "performance": 12, "battery": 18, "portability": 10}},
        "work": {"label": "생산성·멀티태스킹", "weights": {"value": 14, "display": 22, "performance": 32, "battery": 14, "portability": 18}},
        "budget": {"label": "가성비 우선", "weights": {"value": 54, "display": 18, "performance": 10, "battery": 10, "portability": 8}},
    },
    "cable": {
        "charging": {"label": "충전용(100W·240W)", "weights": {"value": 28, "power": 48, "data": 10, "features": 14}},
        "data_video": {"label": "데이터·영상 출력", "weights": {"value": 20, "power": 24, "data": 40, "features": 16}},
        "budget": {"label": "가성비 우선", "weights": {"value": 54, "power": 26, "data": 10, "features": 10}},
    },
    "hub": {
        "laptop_dock": {"label": "노트북 도킹·멀티포트", "weights": {"value": 16, "ports": 22, "video": 18, "connectivity": 24, "power": 14, "features": 6}},
        "travel": {"label": "휴대·멀티허브", "weights": {"value": 22, "ports": 18, "video": 14, "connectivity": 14, "power": 8, "features": 12, "portability": 12}},
        "budget": {"label": "가성비 우선", "weights": {"value": 54, "ports": 16, "video": 10, "connectivity": 10, "power": 5, "features": 5}},
    },
}

# ---------------------------------------------------------------------------
# 추천 제약조건 레지스트리 — MCP inputSchema 와 엔진이 공유한다.
# ---------------------------------------------------------------------------
# {key: {"type": ..., "description": ..., "categories": [...], "spec": "비교할 정규 스펙 키"}}
CONSTRAINTS: dict[str, dict[str, Any]] = {
    "budget_krw": {
        "type": "integer", "description": "총예산 상한(원). 배송비·필수 옵션(OS 등) 포함 실총액 기준으로 필터링합니다.",
        "categories": CATEGORY_ORDER, "kind": "budget",
    },
    "max_weight_kg": {
        "type": "number", "description": "최대 무게(kg). 노트북은 표기 범위의 상한, 청소기·모니터 등은 표기 무게 기준.",
        "categories": ["laptop", "monitor", "vacuum"], "spec": "weight_kg_max",
    },
    "min_ram_gb": {
        "type": "integer", "description": "최소 RAM(GB). 옵션으로 RAM 추가가 가능한 상품은 가장 저렴한 충족 옵션 가격으로 총액을 재계산합니다.",
        "categories": ["laptop", "mini-pc", "tablet"], "spec": "ram_gb",
    },
    "min_storage_gb": {
        "type": "integer", "description": "최소 저장장치(GB). SSD 업그레이드 옵션이 있으면 충족 옵션 가격으로 재계산합니다.",
        "categories": ["laptop", "mini-pc", "tablet"], "spec": "storage_gb",
    },
    "min_screen_inch": {
        "type": "number", "description": "최소 화면 크기(인치).", "categories": ["laptop", "monitor", "tablet"], "spec": "screen_inch",
    },
    "max_screen_inch": {
        "type": "number", "description": "최대 화면 크기(인치).", "categories": ["laptop", "monitor", "tablet"], "spec": "screen_inch",
    },
    "require_os": {
        "type": "string", "enum": ["windows", "any_os"], "description": "운영체제 포함 필수. 'windows'면 프리도스(OS 미포함) 상품은 OS 포함 옵션/동급 SKU 가격으로 재계산하거나 제외합니다.",
        "categories": ["laptop", "mini-pc"], "kind": "os",
    },
    "require_usb_pd": {
        "type": "boolean", "description": "노트북의 USB-C PD 충전 지원 필수.", "categories": ["laptop"], "spec": "usb_pd",
    },
    "require_gpu": {
        "type": "string", "enum": ["dedicated", "rtx_50"], "description": "'dedicated' 외장그래픽 필수, 'rtx_50' RTX 50xx(5060 등) 필수.",
        "categories": ["laptop", "mini-pc"], "kind": "gpu",
    },
    "min_battery_wh": {
        "type": "number", "description": "노트북 배터리 최소 용량(Wh).", "categories": ["laptop"], "spec": "battery_wh",
    },
    "require_ports": {
        "type": "array", "items": {"type": "string", "enum": ["hdmi", "displayport", "usb_a", "usb_c", "thunderbolt", "lan", "sd"]},
        "description": "필수 단자 목록(모두 있어야 함).", "categories": ["laptop", "mini-pc"], "kind": "ports_all",
    },
    "min_refresh_hz": {
        "type": "integer", "description": "최소 주사율(Hz).", "categories": ["monitor", "laptop", "tablet"], "spec": "refresh_hz",
    },
    "min_resolution_tier": {
        "type": "string", "enum": ["FHD", "QHD", "4K"], "description": "최소 해상도 등급(QHD=2560x1440 이상, 4K=3840x2160 이상).",
        "categories": ["monitor", "laptop", "tablet"], "kind": "resolution_tier",
    },
    "require_height_adjust": {
        "type": "boolean", "description": "모니터 높낮이(엘리베이션)·피벗 조절 필수.", "categories": ["monitor"], "spec": "height_adjustable",
    },
    "require_usb_c": {
        "type": "boolean", "description": "모니터 USB-C 단자 필수.", "categories": ["monitor"], "spec": "usb_c",
    },
    "min_usb_c_pd_w": {
        "type": "integer", "description": "모니터 USB-C 충전 출력 최소 W(PD).", "categories": ["monitor"], "spec": "usb_c_pd_w",
    },
    "require_vesa": {
        "type": "boolean", "description": "VESA 마운트(모니터암·벽걸이) 필수.", "categories": ["monitor", "mini-pc"], "kind": "vesa",
    },
    "require_hdr": {
        "type": "boolean", "description": "HDR 지원 필수.", "categories": ["monitor"], "kind": "hdr",
    },
    "min_wifi_gen": {
        "type": "string", "enum": ["Wi-Fi 5", "Wi-Fi 6", "Wi-Fi 6E", "Wi-Fi 7"], "description": "공유기 최소 Wi-Fi 세대.",
        "categories": ["router"], "kind": "wifi_gen",
    },
    "min_lan_ports": {
        "type": "integer", "description": "공유기 최소 유선 LAN 포트 수.", "categories": ["router"], "spec": "lan_ports",
    },
    "min_wired_speed_mbps": {
        "type": "integer", "description": "공유기 최소 유선 속도(Mbps). 2500=2.5G WAN/LAN 요구.", "categories": ["router"], "spec": "wired_speed_mbps",
    },
    "require_vpn": {
        "type": "boolean", "description": "공유기 VPN 지원 필수.", "categories": ["router"], "spec": "vpn",
    },
    "require_mesh": {
        "type": "boolean", "description": "공유기 Easy Mesh/메시 지원 필수.", "categories": ["router"], "spec": "mesh",
    },
    "require_barebone_excluded": {
        "type": "boolean", "description": "true면 RAM·스토리지·OS가 없는 베어본 미니PC를 제외합니다.",
        "categories": ["mini-pc"], "kind": "barebone_excluded",
    },
    "require_wireless": {
        "type": "boolean", "description": "키보드·마우스·헤드셋 무선(2.4GHz/블루투스) 지원 필수.", "categories": ["keyboard", "mouse", "headset"], "kind": "wireless",
    },
    "require_wired": {
        "type": "boolean", "description": "유선 연결 필수(USB·3.5mm 포함).", "categories": ["keyboard", "mouse", "headset"], "kind": "wired",
    },
    "require_bluetooth": {
        "type": "boolean", "description": "블루투스 지원 필수.", "categories": ["keyboard", "mouse", "headset"], "kind": "bluetooth",
    },
    "require_silent": {
        "type": "boolean", "description": "무소음/저소음 키보드·마우스 필수.", "categories": ["mouse", "keyboard"], "kind": "silent",
    },
    "require_vertical": {
        "type": "boolean", "description": "버티컬(인체공학) 마우스 필수.", "categories": ["mouse"], "kind": "vertical",
    },
    "require_mechanical": {
        "type": "boolean", "description": "기계식(또는 자기축·무접점) 키보드 필수.", "categories": ["keyboard"], "kind": "mechanical",
    },
    "require_numpad": {
        "type": "boolean", "description": "숫자 키패드(풀배열) 포함 필수.", "categories": ["keyboard"], "kind": "numpad",
    },
    "require_vacuum_type": {
        "type": "string", "enum": ["stick", "robot", "canister"], "description": "청소기 유형 필수: 스틱/핸디, 로봇, 유선 캐니스터.",
        "categories": ["vacuum"], "kind": "vacuum_type",
    },
    "require_mop": {
        "type": "boolean", "description": "물걸레 흡입구 포함(또는 물걸레 겸용) 필수.", "categories": ["vacuum"], "kind": "mop",
    },
    "require_auto_empty": {
        "type": "boolean", "description": "자동 먼지비움 스테이션(올인원타워) 필수.", "categories": ["vacuum"], "spec": "auto_empty",
    },
    "min_suction_pa": {
        "type": "integer", "description": "최소 흡입력(Pa 표기 상품만 비교).", "categories": ["vacuum"], "spec": "suction_pa",
    },
    "min_runtime_min": {
        "type": "integer", "description": "최소 최대 사용시간(분).", "categories": ["vacuum"], "spec": "runtime_min",
    },
    "min_output_w": {
        "type": "integer", "description": "충전기·보조배터리 최소 최대 출력(W).", "categories": ["charger"], "spec": "max_output_w",
    },
    "min_pd_w": {
        "type": "integer", "description": "최소 PD 출력(W).", "categories": ["charger"], "spec": "pd_output_w",
    },
    "min_ports": {
        "type": "integer", "description": "충전기·USB 허브 최소 총 포트 수.", "categories": ["charger", "hub"], "spec": "ports_total",
    },
    "min_power_w": {
        "type": "integer", "description": "USB-C 케이블 최소 최대 충전 출력(W). 100W=5A·20V, 240W=EPR 케이블.",
        "categories": ["cable"], "spec": "max_power_w",
    },
    "min_data_rate_gbps": {
        "type": "number", "description": "USB-C 케이블 최소 데이터 속도(Gbps). 10Gbps=USB 3.2 Gen2, 40Gbps=USB4·썬더볼트.",
        "categories": ["cable"], "spec": "data_rate_gbps",
    },
    "require_e_marker": {
        "type": "boolean", "description": "USB-C 케이블 E-Marker 칩 표기 필수(100W 이상 5A 케이블 판별).",
        "categories": ["cable"], "spec": "e_marker",
    },
    "min_hub_pd_w": {
        "type": "integer", "description": "USB-C 허브 PD 충전 패스스루 최소 W(노트북 충전 겸용).",
        "categories": ["hub"], "spec": "pd_input_w",
    },
    "min_hdmi_ports": {
        "type": "integer", "description": "USB-C 허브 HDMI 포트 최소 개수.", "categories": ["hub"], "spec": "hdmi_ports",
    },
    "require_ethernet": {
        "type": "boolean", "description": "USB-C 허브 유선 LAN(이더넷) 포트 필수.",
        "categories": ["hub"], "spec": "ethernet",
    },
    "require_powerbank": {
        "type": "boolean", "description": "true면 보조배터리만, false면 충전기만.",
        "categories": ["charger"], "kind": "powerbank",
    },
    "min_capacity_mah": {
        "type": "integer", "description": "보조배터리 최소 용량(mAh).", "categories": ["charger"], "spec": "capacity_mah",
    },
    "min_battery_hours": {
        "type": "number", "description": "헤드셋 최소 배터리 사용시간(시간).", "categories": ["headset"], "spec": "battery_hours",
    },
    "require_surround": {
        "type": "boolean", "description": "가상 7.1채널 등 서라운드 사운드 필수.", "categories": ["headset"], "kind": "surround",
    },
    "require_mic": {
        "type": "boolean", "description": "마이크 포함 필수.", "categories": ["headset"], "kind": "mic",
    },
    "require_stylus_ready": {
        "type": "boolean", "description": "태블릿 필기(스타일러스) 적합 모델 — S펜/전용펜 지원 표기가 있는 상품. 확인 불가 상품은 탈락 사유를 함께 표시합니다.",
        "categories": ["tablet"], "kind": "stylus",
    },
    "require_cellular": {
        "type": "boolean", "description": "태블릿 5G/셀룰러(또는 Wi-Fi 전용=false) 구분.", "categories": ["tablet"], "kind": "cellular",
    },
}


def category_label(slug: str) -> str:
    c = CATEGORIES.get(slug)
    return c["name_ko"] if c else slug


def spec_label(category: str, key: str) -> str:
    for s in SPEC_SCHEMA.get(category, []):
        if s["key"] == key:
            return s["label"]
    return key


def spec_schema_keys(category: str) -> list[str]:
    return [s["key"] for s in SPEC_SCHEMA.get(category, [])]


def constraints_for(category: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for k, v in CONSTRAINTS.items():
        if category in v.get("categories", []):
            out[k] = v
    return out


def describe_constraints(category: str | None = None) -> dict[str, Any]:
    """MCP inputSchema 에 넣을 제약조건 JSON Schema 객체."""
    props: dict[str, Any] = {}
    for k, v in CONSTRAINTS.items():
        if category and category not in v.get("categories", []):
            continue
        p: dict[str, Any] = {"type": v["type"], "description": v["description"]}
        if "enum" in v:
            p["enum"] = v["enum"]
        if "items" in v:
            p["items"] = v["items"]
        props[k] = p
    return props
