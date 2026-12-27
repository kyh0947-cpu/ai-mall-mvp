"""AI Mall MVP — 원천(raw) 레코드 → 정규화 스펙·가격·옵션 레코드 변환.

원칙
- 공개 판매 페이지에 실제로 적힌 값만 사용한다. 추정·창작 금지.
- 확인할 수 없는 스펙 키는 값을 비우고 `null_reasons[key]` 에 사유를 남긴다.
- 단위가 다른 값(예: 흡입력 Pa vs W, 화면 15형 vs 15.6인치)은 섞지 않는다.
  환산이 필요한 경우(예: cm→인치)는 근거를 함께 표기한다.
"""

from __future__ import annotations

import re
from typing import Any

from taxonomy import SPEC_SCHEMA

# ---------------------------------------------------------------------------
# 공통 파싱 헬퍼
# ---------------------------------------------------------------------------

def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()


def _to_int(text: str | None) -> int | None:
    if text is None:
        return None
    m = re.search(r"(\d[\d,]*)", str(text))
    if not m:
        return None
    return int(m.group(1).replace(",", ""))


def _to_float(text: str | None) -> float | None:
    if text is None:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", str(text).replace(",", ""))
    return float(m.group(1)) if m else None


def _first(pattern: str, text: str, flags: int = re.I) -> str | None:
    m = re.search(pattern, text or "", flags)
    return m.group(1).strip() if m else None


def _all(pattern: str, text: str, flags: int = re.I) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(pattern, text or "", flags)]


def _max_num(pattern: str, text: str, cast=float) -> float | int | None:
    vals = []
    for m in re.finditer(pattern, text or "", re.I):
        raw = (m.group(1) or "").replace(",", "")
        try:
            vals.append(cast(float(raw)) if cast is int else float(raw))
        except ValueError:
            continue
    return max(vals) if vals else None


def _parse_weight_kg(text: str) -> tuple[float | None, float | None, float | None]:
    """(대표값, 최소, 최대) kg. '1.6~2kg' 같은 범위는 최대를 상한으로 둔다."""
    t = (text or "").replace(" ", "")
    m = re.search(r"(\d+(?:\.\d+)?)~(\d+(?:\.\d+)?)kg", t)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return round((lo + hi) / 2, 2), lo, hi
    m = re.search(r"~(\d+(?:\.\d+)?)kg", t)
    if m:
        hi = float(m.group(1))
        return hi, None, hi
    m = re.search(r"무게[:：]?(\d+(?:\.\d+)?)kg", t)
    if m:
        v = float(m.group(1))
        return v, v, v
    m = re.search(r"(\d+(?:\.\d+)?)kg", t)
    if m:
        v = float(m.group(1))
        return v, v, v
    return None, None, None


def _parse_inches(text: str) -> tuple[float | None, str | None]:
    """화면 크기(인치). 반환: (값, 환산 근거 메모)."""
    t = text or ""
    m = re.search(r"(\d+(?:\.\d+)?)\s*cm\s*\(\s*(\d+(?:\.\d+)?)\s*인치", t, re.I)
    if m:
        return float(m.group(2)), None
    m = re.search(r"(\d+(?:\.\d+)?)\s*인치", t)
    if m:
        return float(m.group(1)), None
    m = re.search(r"화면크기\s*[:：]?\s*(\d+(?:\.\d+)?)\s*mm", t)
    if m:
        mm = float(m.group(1))
        return round(mm / 25.4, 1), f"원문 표기 {mm:g}mm를 25.4로 나눠 인치로 환산"
    # '15형', '27형~31형', '32형 이상', '12형~' 같은 표기
    m = re.search(r"(\d{2})\s*형", t)
    if m:
        raw = int(m.group(1))
        mapping = {13: 13.3, 14: 14.0, 15: 15.6, 16: 16.0, 17: 17.3, 22: 21.5, 24: 23.8, 27: 27.0, 32: 31.5, 34: 34.0}
        return mapping.get(raw, float(raw)), f"원문 표기는 '{raw}형'(업계 통용 실제 대각선 기준으로 환산)"
    return None, None


def _parse_resolution(text: str) -> tuple[str | None, str | None]:
    t = text or ""
    m = re.search(r"(\d{3,4})\s*[xX×*]\s*(\d{3,4})", t)
    if m:
        return f"{m.group(1)}x{m.group(2)}", None
    # 숫자 없이 등급만 적힌 경우 — 등급 표기를 근거로 해상도 기록
    label_map = [
        (r"4K\s*UHD|3840\s*[x×]\s*2160", "3840x2160"),
        (r"WQXGA\+|2880\s*[x×]\s*1800", "2880x1800"),
        (r"WQXGA|2560\s*[x×]\s*1600", "2560x1600"),
        (r"QHD(?!\+)|WQHD|2560\s*[x×]\s*1440", "2560x1440"),
        (r"WUXGA", "1920x1200"),
        (r"FHD\+?", "1920x1080"),
    ]
    for pat, val in label_map:
        if re.search(pat, t, re.I):
            return val, "숫자 해상도 표기 없이 등급명만 표기되어 등급의 표준 해상도로 기록"
    return None, None


def resolution_tier(resolution: str | None) -> str | None:
    if not resolution or "x" not in resolution:
        return None
    try:
        w, h = [int(x) for x in resolution.lower().split("x")[:2]]
    except ValueError:
        return None
    if w >= 3840 or h >= 2160:
        return "4K"
    if w >= 2560 or h >= 1440:
        return "QHD"
    if w >= 1920:
        return "FHD"
    return "HD"
_RES_TIER_RANK = {"HD": 1, "FHD": 2, "QHD": 3, "4K": 4}


def _resolution_looks_truncated(res: str) -> bool:
    try:
        w, h = [int(x) for x in res.lower().split("x")[:2]]
    except ValueError:
        return False
    return w >= 1920 and h < 300


def _parse_refresh_hz(text: str) -> int | None:
    vals = []
    for m in re.finditer(r"(\d{2,3})\s*Hz", text or "", re.I):
        v = int(m.group(1))
        if 30 <= v <= 600:
            vals.append(v)
    return max(vals) if vals else None


def _parse_brightness(text: str) -> int | None:
    m = re.search(r"(\d{2,4})\s*(?:cd|nits?|nit)\b", text or "", re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{2,4})\s*(?:cd|nits?)\b", (text or "").replace(" ", ""), re.I)
    return int(m.group(1)) if m else None


def _parse_response_ms(text: str) -> tuple[float | None, str | None]:
    m = re.search(r"(\d+(?:\.\d+)?)\s*ms\s*(?:\(([^)]+)\))?", text or "", re.I)
    if not m:
        return None, None
    return float(m.group(1)), (m.group(2).strip() if m.group(2) else None)


def _bool_from(text: str, pos: list[str], neg: list[str] | None = None) -> bool | None:
    t = text or ""
    if neg:
        for n in neg:
            if re.search(n, t, re.I):
                return False
    for p in pos:
        if re.search(p, t, re.I):
            return True
    return None


def _norm_cpu_token(tok: str | None) -> str | None:
    if not tok:
        return None
    t = tok.strip()
    t = re.sub(r"^(Ultra|Core)(\d)", r"\1 \2", t)
    t = re.sub(r"^Ryzen(\d)", r"Ryzen \1", t)
    t = re.sub(r"\bR([3579])\b", r"Ryzen \1", t)
    return t


def _first_token_in_parens(title: str) -> str | None:
    """제목의 괄호 안 CPU 토큰(예: Ultra5-115U, i7-1355U, Ultra5 225H, Ryzen 5 125)을 꺼낸다."""
    for m in re.finditer(r"\(([^()]+)\)", title or ""):
        inner = m.group(1).strip()
        tok = inner.split("/")[0].strip() if "/" in inner else inner
        if re.search(r"^(Ultra|Core|Ryzen|i[3579]\b|R[3579]\b|N\d{2,4}\b)", tok, re.I) and re.search(r"\d", tok):
            return _norm_cpu_token(tok)
    return None


def _brand_from_title(title: str) -> str | None:
    m = re.match(r"\s*\[([^\]]+)\]", title or "")
    return m.group(1).strip() if m else None


_BRAND_ALIASES = {
    "EFM": None,  # 제목에 ipTIME 이 있으면 ipTIME 으로
    "로지텍": "로지텍",
    "LG전자": "LG전자",
    "삼성전자": "삼성전자",
    "스틸시리즈": "스틸시리즈",
    "RAZER": "RAZER",
    "Apple": "Apple",
    "애플": "Apple",
    "레노버": "레노버",
    "HP": "HP",
    "DELL": "DELL",
    "Dell": "DELL",
    "ASUS": "ASUS",
    "MSI": "MSI",
    "GIGABYTE": "GIGABYTE",
    "Ugreen": "Ugreen",
    "앤커": "앤커(Anker)",
    "Belkin": "Belkin",
    "dyson": "dyson",
    "Minix": "Minix",
    "Beelink": "Beelink",
    "AULA": "AULA",
    "ABKO": "ABKO",
    "COX": "COX",
    "터틀비치": "터틀비치",
    "아이리버": "아이리버",
    "신지모루": "신지모루",
    "맥도도": "맥도도",
    "NTY": "NTY",
    "크로스오버": "크로스오버",
    "알파스캔": "알파스캔",
    "한성컴퓨터": "한성컴퓨터",
    "테팔": "테팔",
    "에브리봇": "에브리봇",
    "비브르": "비브르",
    "아이닉": "아이닉",
    "드리미": "드리미",
    "디베아": "디베아",
}


def _brand(title: str) -> str | None:
    raw = _brand_from_title(title)
    if raw is None:
        return None
    if raw == "EFM" and ("iptime" in title.lower() or "아이피타임" in title):
        return "ipTIME"
    return _BRAND_ALIASES.get(raw, raw)


def clean_name(title: str) -> str:
    """제목에서 판촉 장식만 최소한으로 정리한다(모델명·스펙 표기는 유지)."""
    t = title or ""
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", t)
    t = re.sub(r"★[^★]*★", " ", t)
    t = re.sub(r"▶[^◀]*◀", " ", t)
    t = re.sub(r"\[\s*(기본제품|당일출고|한정수량|무료배송|CTO제품|기본 \d+)\s*\]", " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*\|\s*", " | ", t)
    return t.strip(" -_,|")


def extract_model(category: str, title: str, kw: str) -> str | None:
    """모델 코드 휴리스틱 추출 — 상품명에서 대문자·숫자·하이픈 코드 토큰을 우선 사용."""
    t = re.sub(r"^\s*\[[^\]]+\]\s*", "", title or "")
    t = re.sub(r"★[^★]*★", " ", t)
    t = re.sub(r"▶[^◀]*◀", " ", t)
    t = re.sub(r"\((?:[^()]*\d+GB[^()]*|[^()]*FD[^()]*|[^()]*Win[^()]*)\)", " ", t, flags=re.I)
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9\-+.]*", t)
    stop = {
        "FHD", "QHD", "UHD", "4K", "IPS", "OLED", "VA", "SSD", "RAM", "HDMI", "USB", "DP", "LAN",
        "WiFi", "WIFI", "WLAN", "RGB", "LED", "AI", "PC", "TV", "CPU", "DDR4", "DDR5", "NVMe",
        "WiFi6", "WIFI7", "WIN11", "Windows11", "IPS패널", "무선청소기", "노트북", "모니터",
    }
    cands = []
    for tok in tokens:
        up = tok.upper()
        if up in stop or len(tok) < 3:
            continue
        if not re.search(r"[0-9]", tok):
            continue
        if not re.search(r"[A-Za-z]", tok):
            continue
        cands.append(tok)
    if not cands:
        return None
    # 하이픈 포함 코드(15UD50U-GX5KK, NT750XGR-A71A, GS-BE7200X) 우선, 다음으로 길이순
    hyphen = [c for c in cands if "-" in c]
    pool = hyphen or cands
    pool.sort(key=lambda x: (len(x), x), reverse=True)
    return pool[0].strip(".,+")


# ---------------------------------------------------------------------------
# 카테고리별 스펙 파서
# ---------------------------------------------------------------------------

def parse_laptop(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}

    low = text.lower()
    sp["cpu_brand"] = "AMD" if ("amd" in low or "라이젠" in text or "ryzen" in low) else ("Intel" if ("인텔" in text or "intel" in low or re.search(r"\b(i[3579]|ultra|core)\b", low)) else None)

    fam = None
    for pat, val in [
        (r"코어\s*울트라\s*X7", "Core Ultra X7"), (r"코어\s*울트라\s*U?9", "Core Ultra 9"),
        (r"코어\s*울트라\s*U?7", "Core Ultra 7"), (r"코어\s*울트라\s*U?5", "Core Ultra 5"),
        (r"코어\s*i9", "Core i9"), (r"코어\s*i7", "Core i7"), (r"코어\s*i5", "Core i5"),
        (r"인텔\s*코어\s*9", "Core 9"), (r"인텔\s*코어\s*7", "Core 7"),
        (r"인텔\s*코어\s*5", "Core 5"), (r"인텔\s*코어\s*3", "Core 3"),
        (r"라이젠\s*AI\s*9", "Ryzen AI 9"), (r"라이젠\s*AI\s*7", "Ryzen AI 7"),
        (r"라이젠\s*AI\s*5", "Ryzen AI 5"), (r"라이젠\s*7", "Ryzen 7"), (r"라이젠\s*5", "Ryzen 5"),
        (r"라이젠\s*3", "Ryzen 3"),
    ]:
        if re.search(pat, text, re.I):
            fam = val
            break
    tok = _first_token_in_parens(title)
    if not tok:
        m = re.search(r"\b((?:Ultra|Core|i[3579]|R[3579])[A-Za-z0-9\- ]{1,14})\b", title)
        tok = m.group(1).strip() if m else None
    tok = _norm_cpu_token(tok)
    if not fam and tok:
        m = re.match(r"(Core Ultra \w+|Core \d|Core i\d|Ryzen AI \d|Ryzen \d)", tok)
        fam = m.group(1) if m else None
    sp["cpu_family"] = fam
    sp["cpu_model"] = tok

    cores = re.search(r"(\d+)\s*코어", text)
    sp["cpu_cores"] = int(cores.group(1)) if cores else None

    gpu_type = None
    gpu_model = None
    if re.search(r"GeForce|RTX\s*\d|Radeon\s*RX|외장그래픽", text, re.I):
        gpu_type = "외장그래픽"
        m = re.search(r"(?:GeForce\s*)?(RTX\s*\d{4}(?:\s*Ti)?)|(Radeon\s*RX\s*\w+)", text, re.I)
        if m:
            if m.group(1):
                gpu_model = "GeForce " + re.sub(r"\s+", " ", m.group(1).upper().replace("RTX", "RTX ")).strip()
            else:
                gpu_model = _clean_text(m.group(2))
    elif re.search(r"내장그래픽|Intel[®]?\s*(?:Graphics|Arc|UHD)|Iris\s*Xe|Radeon\s*(?:Graphics|\d{3}M)", text, re.I):
        gpu_type = "내장그래픽"
        m = re.search(r"((?:Intel[®]?\s*(?:Arc|UHD|Graphics|graphics)|Iris\s*Xe|Radeon\s*(?:Graphics|\d{3}M)))", text, re.I)
        if m:
            gm = _clean_text(m.group(1)).replace("®", "")
            gm = gm.replace("IntelUHD", "Intel UHD").replace("IntelGraphics", "Intel Graphics")
            gm = re.sub(r"\s+", " ", gm).strip()
            gpu_model = gm or None
    sp["gpu_type"] = gpu_type
    sp["gpu_model"] = gpu_model

    ram = None
    for pat in [r"(\d+)\s*GB\s*RAM", r"램\s*(?:\(RAM\))?\s*[:：]\s*(\d+)\s*GB", r"/\s*(\d+)\s*GB\s*/"]:
        m = re.search(pat, text, re.I)
        if m:
            ram = int(m.group(1))
            break
    sp["ram_gb"] = ram

    if re.search(r"RAM\s*업그레이드\s*불가|램\s*교체\s*[:：]?\s*불가능|램\s*교체\s*불가", text, re.I):
        sp["ram_expandable"] = False
    elif re.search(r"RAM\s*업그레이드\s*가능|램\s*교체\s*[:：]?\s*가능", text, re.I):
        sp["ram_expandable"] = True
    else:
        sp["ram_expandable"] = None

    sto = None
    m = re.search(r"(\d+)\s*(GB|TB)\s*SSD", text, re.I)
    if not m:
        m = re.search(r"용량\s*[:：]\s*(\d+)\s*(GB|TB)", text, re.I)
    if not m:
        m = re.search(r"M\.[2２]\s*\(NVMe\)\s*(\d+)\s*(GB|TB)", text, re.I)
    if m:
        sto = int(m.group(1)) * (1024 if m.group(2).upper() == "TB" else 1)
    if sto is None:
        # 제목 괄호 토큰 예: (Ultra5-115U/16GB/256GB/FD) — GB/TB 토큰이 2개 이상이면 두 번째가 저장장치
        for m in re.finditer(r"\(([^()]+)\)", title or ""):
            toks = [t.strip() for t in m.group(1).split("/")]
            sizes = [t for t in toks if re.fullmatch(r"\d+\s*(?:GB|TB)", t, re.I)]
            if len(sizes) >= 2:
                mm = re.fullmatch(r"(\d+)\s*(GB|TB)", sizes[1], re.I)
                if mm:
                    sto = int(mm.group(1)) * (1024 if mm.group(2).upper() == "TB" else 1)
                    break
    sp["storage_gb"] = sto

    inch, in_note = _parse_inches(text)
    sp["screen_inch"] = inch
    if in_note:
        notes["screen_inch"] = in_note
    res, res_note = _parse_resolution(text)
    sp["resolution"] = res
    if res_note:
        notes["resolution"] = res_note
    if res and _resolution_looks_truncated(res):
        notes["resolution"] = f"원문 표기 '{res}'의 세로 숫자가 비정상적으로 짧음(원문 그대로 기록)"
    sp["refresh_hz"] = _parse_refresh_hz(text)
    sp["brightness_nits"] = _parse_brightness(text)
    if re.search(r"OLED", text, re.I):
        sp["panel"] = "OLED"
    elif re.search(r"\bIPS\b", text, re.I):
        sp["panel"] = "IPS"
    elif "광시야각" in text:
        sp["panel"] = "광시야각(패널 소재 미표기)"
    else:
        sp["panel"] = None

    w_point, w_min, w_max = _parse_weight_kg(text)
    sp["weight_kg"] = w_point
    sp["weight_kg_max"] = w_max
    if w_min is not None and w_max is not None and w_max != w_point:
        notes["weight_kg"] = f"원문 무게 범위 {w_min:g}~{w_max:g}kg — 제약 판정은 상한 {w_max:g}kg 기준"
    if w_max is not None and w_min is None:
        notes["weight_kg"] = f"원문에 '~{w_max:g}kg'만 표기 — 상한 기준"

    m = re.search(r"(\d+(?:\.\d+)?)\s*Wh", text, re.I)
    sp["battery_wh"] = float(m.group(1)) if m else None

    os_val = None
    if re.search(r"Windows\s*11\s*Pro|Win11\s*Pro|WIN11\s*PRO", text, re.I):
        os_val = "Windows 11 Pro"
    elif re.search(r"Windows\s*11\s*Home|Win11\s*Home|윈도우\s*11\s*홈|Windows11\s*홈", text, re.I):
        os_val = "Windows 11 Home"
    elif re.search(r"Windows\s*11|Win11|윈도우\s*11", text, re.I):
        os_val = "Windows 11"
    elif re.search(r"운영체제\s*미포함|OS\s*미포함|프리도스|프리 도스|FreeDOS", text, re.I):
        os_val = "FreeDOS(OS 미포함)"
    elif re.search(r"(?:/|\()FD(?:/|\)|$)", title):
        os_val = "FreeDOS(OS 미포함)"
    sp["os"] = os_val
    sp["os_included"] = False if os_val and ("FreeDOS" in os_val) else (True if os_val else None)

    if re.search(r"PD\s*충전|USB-?PD", text, re.I):
        sp["usb_pd"] = True
    else:
        # PD 충전 표기가 없다고 해서 미지원으로 단정하지 않는다(단자 태그만 있고 PD 태그 누락 가능).
        sp["usb_pd"] = None
        if re.search(r"USB\s*Type-?C|USB\s*C타입|\bUSB-C\b", text, re.I):
            notes["usb_pd"] = "USB-C 단자는 표기되어 있으나 PD(전원 공급) 충전 지원 표기가 없음"
        elif re.search(r"HDMI|USB", text, re.I):
            notes["usb_pd"] = "스펙 키워드에 USB-C PD 충전 표기가 없음"
        else:
            notes["usb_pd"] = "판매 페이지 스펙 키워드에 단자·PD 관련 표기가 없음"

    ports: list[str] = []
    if re.search(r"HDMI", text, re.I):
        ports.append("hdmi")
    if re.search(r"DisplayPort|DP\s*포트|DP\s*단자|\bDP\b", text):
        ports.append("displayport")
    if re.search(r"USB\s*Type-?A|USB\s*A타입|\bUSB-A\b", text, re.I):
        ports.append("usb_a")
    if re.search(r"USB\s*Type-?C|USB\s*C타입|\bUSB-C\b", text, re.I):
        ports.append("usb_c")
    if re.search(r"THUNDERBOLT|썬더볼트", text, re.I):
        ports.append("thunderbolt")
        if "usb_c" not in ports:
            ports.append("usb_c")
    if re.search(r"\bLAN\b|RJ-?45", text):
        ports.append("lan")
    if re.search(r"SD\s*CARD|Micro\s*SD", text, re.I):
        ports.append("sd")
    sp["ports"] = ports or None
    sp["numpad"] = True if re.search(r"숫자키보드|숫자\s*키패드|넘패드", text, re.I) else (False if re.search(r"텐키리스|TKL", text, re.I) else None)
    sp["keyboard_backlight"] = True if re.search(r"키보드라이트|백라이트", text, re.I) else None
    m = re.search(r"웹캠\s*(FHD|HD)", text, re.I)
    sp["webcam"] = m.group(1).upper() if m else None
    sp["_bluetooth"] = bool(re.search(r"블루투스|Bluetooth", text, re.I))
    return {"specs": sp, "notes": notes}


def parse_monitor(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    inch, in_note = _parse_inches(text)
    sp["screen_inch"] = inch
    if in_note:
        notes["screen_inch"] = in_note
    res, res_note = _parse_resolution(text)
    sp["resolution"] = res
    if res_note:
        notes["resolution"] = res_note
    panel = None
    for pat, val in [(r"Nano\s*IPS", "Nano IPS"), (r"\bOLED\b", "OLED"), (r"\bVA\b", "VA"), (r"\bIPS\b|IPS\s*계열|IPS\s*패널", "IPS"), (r"TFT", "TFT")]:
        if re.search(pat, text, re.I):
            panel = val
            break
    sp["panel"] = panel
    sp["refresh_hz"] = _parse_refresh_hz(text)
    resp, resp_type = _parse_response_ms(text)
    sp["response_ms"] = resp
    if resp_type:
        notes["response_ms"] = f"원문 표기 {resp:g}ms({resp_type})"
    sp["brightness_nits"] = _parse_brightness(text)
    m = re.search(r"([\d,]{3,})\s*:\s*1(?!\d)", text)
    contrast = m.group(1).replace(",", "") if m else ""
    sp["contrast_ratio"] = f"{contrast}:1" if contrast.isdigit() and len(contrast) >= 3 else None
    m = re.search(r"(HDR\s*10\+|HDR\s*10|DisplayHDR\s*(?:True\s*Black\s*)?\d+)", text, re.I)
    if m:
        hdr = _clean_text(m.group(1)).replace("HDR 10", "HDR10")
        hdr = re.sub(r"^displayhdr", "DisplayHDR", hdr, flags=re.I)
        hdr = re.sub(r"true\s*black", "True Black", hdr, flags=re.I)
        sp["hdr"] = hdr
    else:
        sp["hdr"] = None
    m = re.search(r"sRGB\s*[:：]?\s*(\d+)\s*%", text, re.I)
    if not m:
        m = re.search(r"(\d+)\s*%\s*~\s*(\d+)\s*%.*?sRGB", text, re.I)
    sp["srgb_pct"] = None
    m2 = re.search(r"sRGB\s*[:：]?\s*(\d+)\s*%\s*~\s*(\d+)\s*%", text, re.I)
    if m2:
        sp["srgb_pct"] = int(m2.group(2))
    elif m:
        sp["srgb_pct"] = int(m.group(1))

    stand_mentioned = bool(re.search(r"틸트|피벗|엘리베이션|높낮이|스위블|베사", text, re.I))
    sp["height_adjustable"] = bool(re.search(r"엘리베이션|높낮이|높이\s*(?:조절|스위블|틸트|피벗|지원)", text, re.I)) if stand_mentioned else None
    sp["pivot"] = bool(re.search(r"피벗", text, re.I)) if stand_mentioned else None
    sp["_swivel"] = bool(re.search(r"스위블|좌우\s*조절", text, re.I)) if stand_mentioned else None
    sp["_tilt"] = bool(re.search(r"틸트|상하\s*조절", text, re.I)) if stand_mentioned else None

    vesa = None
    m = re.search(r"(\d{2,3})\s*[x×]\s*(\d{2,3})\s*mm", text, re.I)
    if m and ("베사" in text or "VESA" in text.upper()):
        vesa = f"{m.group(1)}x{m.group(2)}"
    elif re.search(r"베사홀\s*지원|베사\s*지원|VESA", text, re.I):
        notes["vesa_mm"] = "VESA 마운트 지원으로 표기되나 구멍 규격(mm)은 키워드에 미표기"
    sp["vesa_mm"] = vesa

    usb_c = bool(re.search(r"USB\s*C타입|USB\s*Type-?C|\bUSB-C\b", text, re.I))
    sp["usb_c"] = usb_c
    pd_w = None
    m = re.search(r"PD\s*충전\s*[:：]?\s*최대\s*(\d+)\s*W", text, re.I)
    if not m:
        m = re.search(r"(\d+)\s*W\s*(?:PD|역?충전)", text, re.I)
    if not m:
        m = re.search(r"USB[^/]{0,20}?(\d+)\s*W", text, re.I)
    if m:
        pd_w = int(m.group(1))
    sp["usb_c_pd_w"] = pd_w

    m = re.search(r"HDMI\s*x\s*(\d+)", text, re.I)
    sp["hdmi_ports"] = int(m.group(1)) if m else None
    m = re.search(r"DP\s*x\s*(\d+)", text, re.I)
    sp["dp_ports"] = int(m.group(1)) if m else None
    sp["_hdmi"] = bool(re.search(r"HDMI", text, re.I))
    sp["_dp"] = bool(re.search(r"\bDP\b|DisplayPort", text, re.I))
    sp["dsub"] = bool(re.search(r"D-?SUB|D-Sub|VGA", text, re.I))
    sp["usb_hub"] = bool(re.search(r"USB\s*허브|USB허브|USB\s*허브/포트", text, re.I))
    sp["speakers"] = bool(re.search(r"스피커\s*내장|내장\s*스피커|스피커", text, re.I)) if re.search(r"스피커", text) else None
    sp["curved"] = True if re.search(r"곡면|커브드", text, re.I) else False
    sp["_ultrawide"] = bool(re.search(r"울트라와이드|UltraWide", text, re.I))
    m = re.search(r"(\d+(?:\.\d+)?)\s*kg", text, re.I)
    sp["weight_kg"] = float(m.group(1)) if m else None
    return {"specs": sp, "notes": notes}


def parse_router(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    low = text.lower()
    if re.search(r"802\.11be|wifi\s*7|wi-fi\s*7|wifi7", low):
        std, rank = "Wi-Fi 7", 7.0
    elif re.search(r"6e\b|6e\s*\)|wi-?fi\s*6e|wifi\s*6e", low) and re.search(r"ax|wifi\s*6|wi-fi\s*6|6e", low):
        std, rank = "Wi-Fi 6E", 6.5
    elif re.search(r"802\.11ax|wifi\s*6|wi-fi\s*6", low):
        std, rank = "Wi-Fi 6", 6.0
    elif re.search(r"802\.11ac", low):
        std, rank = "Wi-Fi 5", 5.0
    elif re.search(r"802\.11n|\b11n\b", low):
        std, rank = "Wi-Fi 4", 4.0
    else:
        std, rank = None, None
    sp["wifi_standard"] = std
    sp["wifi_rank"] = rank

    band_names = []
    for label, pat in [("2.4GHz", r"2\.4\s*GHz"), ("5GHz", r"(?<![\d.])5\s*GHz"), ("6GHz", r"(?<![\d.])6\s*GHz")]:
        if re.search(pat, text, re.I):
            band_names.append(label)
    sp["band_names"] = band_names or None
    m = re.search(r"(트라이|쿼드|듀얼)\s*[- ]?\s*밴드|(Tri-band|Quad-band|Dual\s*band)", text, re.I)
    bands = None
    if m:
        tok = (m.group(1) or m.group(2) or "").lower()
        bands = 3 if "트라이" in tok or "tri" in tok else (4 if "쿼드" in tok or "quad" in tok else 2)
    if bands is None and band_names:
        bands = len(band_names)
    if bands and len(band_names) > bands:
        # 밴드 수 표기와 주파수 태그가 어긋나면 우선순위(2.4·5GHz → 6GHz)로 맞춤
        band_names = [b for b in band_names if b != "6GHz"][:bands] if bands <= 2 else band_names[:bands]
        sp["band_names"] = band_names or None
        notes["band_names"] = "밴드 수 표기와 주파수 태그 수가 달라 밴드 수에 맞춰 정리(원문 태그 혼선 가능)"
    sp["bands"] = bands

    speeds = []
    for m in re.finditer(r"무선\s*([\d,]+)\s*Mbps", text, re.I):
        speeds.append(int(m.group(1).replace(",", "")))
    if not speeds and std in ("Wi-Fi 5", "Wi-Fi 6", "Wi-Fi 6E", "Wi-Fi 7"):
        # 명시적 속도 표기가 없을 때만 모델명(AX3000·BE9400 등)에서 총속도 추정
        for m in re.finditer(r"(?<![A-Z0-9])(?:AX|BE|AC)(\d{3,5})", title, re.I):
            speeds.append(int(m.group(1)))
    sp["wireless_speed_mbps"] = max(speeds) if speeds else None

    wired = []
    for m in re.finditer(r"유선\s*([\d.]+)\s*(Gbps|Mbps)", text, re.I):
        val = float(m.group(1)) * (1000 if m.group(2).lower() == "gbps" else 1)
        wired.append(int(val))
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*Gbps", text, re.I):
        wired.append(int(float(m.group(1)) * 1000))
    sp["wired_speed_mbps"] = max(wired) if wired else None

    m = re.search(r"(\d+)\s*포트\s*\+\s*(\d+)\s*WAN", text, re.I)
    if m:
        sp["lan_ports"] = int(m.group(1))
        sp["wan_ports"] = int(m.group(2))
    else:
        sp["lan_ports"] = None
        m = re.search(r"(\d+)\s*WAN\b", text, re.I)
        sp["wan_ports"] = int(m.group(1)) if m else None
    ants = []
    m = re.search(r"안테나\s*(\d+)\s*개", text, re.I)
    if m:
        ants.append(int(m.group(1)))
    m = re.search(r"(\d+)\s*ANT\b", text, re.I)
    if m:
        ants.append(int(m.group(1)))
    sp["antennas"] = max(ants) if ants else None
    # 긍정 표기가 없으면 미지원으로 단정하지 않고 확인 불가(None)로 둔다.
    sp["vpn"] = True if re.search(r"\bVPN\b", text, re.I) else None
    sp["mesh"] = True if re.search(r"메시|Mesh", text, re.I) else None
    sp["usb_port"] = True if re.search(r"USB\s*포트|USB\s*3\.0\s*포트|USB포트", text, re.I) else None
    sp["mu_mimo"] = True if re.search(r"MU-?MIMO", text, re.I) else None
    return {"specs": sp, "notes": notes}


def parse_mini_pc(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    low = text.lower()
    sp["cpu_brand"] = "AMD" if ("amd" in low or "라이젠" in text or "ryzen" in low) else ("Intel" if re.search(r"인텔|intel|\bN\d{3}\b|코어", text, re.I) else None)
    fam = None
    for pat, val in [
        (r"라이젠\s*AI\s*9", "Ryzen AI 9"), (r"라이젠\s*AI\s*7", "Ryzen AI 7"), (r"라이젠\s*5", "Ryzen 5"), (r"라이젠\s*7", "Ryzen 7"),
        (r"코어\s*울트라\s*9", "Core Ultra 9"), (r"코어\s*울트라\s*7", "Core Ultra 7"), (r"코어\s*울트라\s*5", "Core Ultra 5"),
        (r"코어\s*i7", "Core i7"), (r"코어\s*i5", "Core i5"), (r"인텔\s*코어\s*3", "Core 3"), (r"인텔\s*N시리즈|N\d{3}", "Intel N-series"),
    ]:
        if re.search(pat, text, re.I):
            fam = val
            break
    tok = _first_token_in_parens(title)
    if not tok:
        m = re.search(r"\b((?:Ultra|Ryzen|Core|i[357]|R[357]|N)\s?\d{0,4}[A-Za-z0-9]{0,4})\b", title)
        tok = m.group(1).strip() if m else None
    tok = _norm_cpu_token(tok)
    if not fam and tok:
        m = re.match(r"(Core Ultra \w+|Core \d|Core i\d|Ryzen AI \d|Ryzen \d)", tok)
        fam = m.group(1) if m else None
    sp["cpu_family"] = fam
    sp["cpu_model"] = tok

    bare_tag = bool(re.search(r"베어본", title + " " + kw, re.I))
    ram_missing = bool(re.search(r"메모리\s*미포함|RAM\s*미포함|메모리\s*없음", text, re.I))
    if ram_missing:
        sp["ram_gb"] = None
    else:
        ram = None
        m = re.search(r"(?:DDR\d[A-Za-z0-9]*)\s*(?:[/:：]\s*)?(\d+)\s*GB(?!\s*지원)", text, re.I)
        if m:
            ram = int(m.group(1))
        if ram is None:
            m = re.search(r"(\d+)\s*GB\s*RAM", text, re.I)
            if m:
                ram = int(m.group(1))
        if ram is None:
            # 키워드 토큰 예: 'AMD/기타/16GB/NVMe 256GB/…' — RAM 용량대(4~64GB) 토큰만 RAM으로 본다
            for tok in re.split(r"\s*/\s*|\s+", kw):
                mm = re.fullmatch(r"(\d+)\s*GB", tok.strip(), re.I)
                if mm and int(mm.group(1)) in (4, 8, 12, 16, 24, 32, 48, 64):
                    ram = int(mm.group(1))
                    break
        if ram is None:
            for m in re.finditer(r"\(([^()]+)\)", title or ""):
                toks = [t.strip() for t in m.group(1).split("/")]
                sizes = [t for t in toks if re.fullmatch(r"\d+\s*(?:GB|TB)", t, re.I)]
                if len(sizes) >= 2:
                    ram = int(re.match(r"(\d+)", sizes[0]).group(1))
                    break
        sp["ram_gb"] = ram
    m = re.search(r"(DDR\d[A-Za-z0-9]*)", text, re.I)
    sp["ram_type"] = m.group(1).upper() if m else None
    m = re.search(r"RAM\s*슬롯\s*(\d+)\s*개", text, re.I)
    if m:
        sp["ram_slots"] = int(m.group(1))
    elif re.search(r"RAM\s*슬롯\s*없음", text, re.I):
        sp["ram_slots"] = 0
    else:
        sp["ram_slots"] = None

    sto_missing = bool(re.search(r"저장장치\s*미포함|저장장치미포함", text, re.I))
    sto = None
    if not sto_missing:
        m = re.search(r"NVMe\s*(\d+)\s*(GB|TB)", text, re.I)
        if not m:
            m = re.search(r"(\d+)\s*(GB|TB)\s*(?:NVMe|M\.2|SSD)", text, re.I)
        if m:
            sto = int(m.group(1)) * (1024 if m.group(2).upper() == "TB" else 1)
        if sto is None:
            for m in re.finditer(r"\(([^()]+)\)", title or ""):
                toks = [t.strip() for t in m.group(1).split("/")]
                sizes = [t for t in toks if re.fullmatch(r"\d+\s*(?:GB|TB)", t, re.I)]
                if len(sizes) >= 2:
                    mm = re.fullmatch(r"(\d+)\s*(GB|TB)", sizes[1], re.I)
                    if mm:
                        sto = int(mm.group(1)) * (1024 if mm.group(2).upper() == "TB" else 1)
                        break
                elif len(sizes) == 1:
                    mm = re.fullmatch(r"(\d+)\s*(GB|TB)", sizes[0], re.I)
                    if mm and int(mm.group(1)) >= 64:
                        sto = int(mm.group(1)) * (1024 if mm.group(2).upper() == "TB" else 1)
                        break
    sp["storage_gb"] = sto
    sp["storage_type"] = "M.2 NVMe" if re.search(r"NVMe|M\.2", text, re.I) else None

    os_val = None
    if re.search(r"Windows\s*11\s*Pro|Win11\s*Pro", text, re.I):
        os_val = "Windows 11 Pro"
    elif re.search(r"Windows\s*11\s*Home|Win11\s*Home|윈도우\s*11\s*홈", text, re.I):
        os_val = "Windows 11 Home"
    elif re.search(r"Windows\s*11|Win11", text, re.I):
        os_val = "Windows 11"
    elif re.search(r"운영체제\s*미포함|OS\s*미포함|프리도스|미포함", text, re.I) and re.search(r"운영체제|OS", text, re.I):
        os_val = "FreeDOS(OS 미포함)"
    sp["os"] = os_val
    sp["os_included"] = False if os_val and "FreeDOS" in os_val else (True if os_val else None)
    # '기본베어본'은 컴퓨존 카테고리 태그로 구성품 포함 모델에도 붙는다. 실제 구성(RAM·저장장치·OS 미포함)으로 판정한다.
    sp["barebone"] = bool(sp["ram_gb"] is None and sp["storage_gb"] is None and sp["os_included"] is not True)
    if sp["barebone"]:
        notes["barebone"] = "판매 페이지에 RAM·저장장치·OS가 구성품으로 표기되지 않아 베어본으로 분류(별도 구매 필요)"
        if bare_tag:
            notes["barebone"] += " — 원문 키워드에 '베어본' 표기"
    elif bare_tag:
        notes["barebone"] = "원문 키워드에 '기본베어본' 태그가 있으나 RAM·저장장치·OS 구성이 명시되어 완제품 구성으로 분류"

    w = None
    for pat, val in [(r"802\.11be|Wi-?Fi\s*7", "Wi-Fi 7"), (r"6E", "Wi-Fi 6E"), (r"802\.11ax|Wi-?Fi\s*6", "Wi-Fi 6"), (r"802\.11ac|Wi-?Fi\s*5", "Wi-Fi 5")]:
        if re.search(pat, text, re.I):
            w = val
            break
    sp["wifi_standard"] = w
    lan = []
    # 유선랜 문맥만 취한다(USB 3.x의 Gbps 를 유선랜 속도로 오인하지 않도록).
    for m in re.finditer(r"([\d.]+)\s*Gbps\s*유선(?:랜)?", text, re.I):
        lan.append(int(float(m.group(1)) * 1000))
    for m in re.finditer(r"유선(?:랜)?\s*[:：]?\s*([\d.]+)\s*Gbps", text, re.I):
        lan.append(int(float(m.group(1)) * 1000))
    for m in re.finditer(r"(\d+)\s*Mbps\s*유선", text, re.I):
        lan.append(int(m.group(1)))
    sp["lan_speed_mbps"] = max(lan) if lan else None
    sp["dual_lan"] = bool(re.search(r"듀얼\s*(?:유선)?랜|2\.5G\s*듀얼", text, re.I))

    ports: list[str] = []
    if re.search(r"HDMI", text, re.I):
        ports.append("hdmi")
    if re.search(r"DP\s*포트|DisplayPort|\bDP\b", text):
        ports.append("displayport")
    if re.search(r"USB\s*Type-?A|USB\s*A타입|\bUSB-A\b", text, re.I):
        ports.append("usb_a")
    if re.search(r"USB\s*Type-?C|USB\s*C타입|\bUSB-C\b", text, re.I):
        ports.append("usb_c")
    if re.search(r"썬더볼트|USB\s*4\.0|USB4", text, re.I):
        ports.append("thunderbolt")
        if "usb_c" not in ports:
            ports.append("usb_c")
    if re.search(r"\bLAN\b|RJ-?45|듀얼\s*(?:유선)?랜", text):
        ports.append("lan")
    sp["ports"] = ports or None
    sp["thunderbolt"] = bool(re.search(r"썬더볼트|USB\s*4\.0|USB4", text, re.I))
    sp["vesa"] = True if re.search(r"베사", text, re.I) else None
    sp["_bluetooth"] = bool(re.search(r"블루투스|Bluetooth", text, re.I))
    return {"specs": sp, "notes": notes}


def _connectivity(text: str) -> list[str]:
    conn: list[str] = []
    if re.search(r"블루투스|Bluetooth", text, re.I):
        conn.append("bluetooth")
    if re.search(r"무선\s*2\.4\s*GHz|2\.4GHz\s*무선|USB\s*동글|라이트스피드|LIGHTSPEED|로지볼트|유니파잉|무선\s*수신|2\.4\s*GHz", text, re.I):
        conn.append("wireless_2_4")
    # '유선'과 '유,무선' 구분 — 유선 단독이거나 유·무선 겸용이면 wired 포함
    if re.search(r"(?<![,·])\b유선\b|유선\s*기계식|유선/?무선|유,?\s*무선", text):
        conn.append("wired")
    if re.search(r"3\.5\s*mm", text, re.I):
        conn.append("wired_3_5mm")
    if re.search(r"USB\s*연결|USB\s*방식|유선\s*\(\s*USB\s*\)|\bUSB\s*유선|\[USB\]", text, re.I):
        conn.append("wired_usb")
    # 순서 정리
    order = ["wired", "wired_usb", "wired_3_5mm", "wireless_2_4", "bluetooth"]
    return sorted(set(conn), key=lambda x: order.index(x) if x in order else 99)


def _connectivity_v2(title: str, text: str, kind: str) -> list[str] | None:
    """키보드·마우스·헤드셋 연결 방식 — 상품명의 표기를 우선하고 키워드의 명시적 단서를 보탠다."""
    t = title or ""
    conn: list[str] = []
    if re.search(r"무선(?!\s*충전)", t) or re.search(
        r"2\.4\s*GHz|USB\s*동글|라이트스피드|LIGHTSPEED|유니파잉|로지볼트|Type-?C\s*수신기|무선\s*수신", text, re.I
    ):
        conn.append("wireless_2_4")
    if re.search(r"블루투스|Bluetooth", text, re.I):
        conn.append("bluetooth")
    wired_title = bool(re.search(r"유선(?!\s*[,./]?\s*무선)", t)) or bool(re.search(r"유\s*[,./]\s*무선", t))
    if kind == "headset":
        if re.search(r"3\.5\s*mm", text, re.I):
            conn.append("wired_3_5mm")
        usb_wired = bool(re.search(
            r"유선\s*\(\s*USB\s*\)|USB\s*방식|USB\s*연결|유선\s*PC\s*헤드셋|유선\s*헤드셋\s*[/\s]*USB", text, re.I
        )) or bool(re.search(r"\[USB\]|유선.*\[USB\]", t))
        if usb_wired:
            conn.append("wired_usb")
        if wired_title and not any(c.startswith("wired_") for c in conn):
            conn.append("wired")
    elif wired_title:
        conn.append("wired")
    order = ["wired", "wired_usb", "wired_3_5mm", "wireless_2_4", "bluetooth"]
    conn = sorted(set(conn), key=lambda x: order.index(x) if x in order else 99)
    return conn or None


def parse_keyboard(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    if re.search(r"무접점|정전용량|정전식", text):
        sw = "capacitive"
    elif re.search(r"자석축|OmniPoint|하이퍼마그네틱|래피드\s*트리거", text, re.I):
        sw = "magnetic"
    elif re.search(r"혼합\s*[-·]?\s*멤브레인", text):
        sw = "hybrid"
    elif re.search(r"기계식", text):
        sw = "mechanical"
    elif re.search(r"펜타그래프", text, re.I):
        sw = "pantograph"
    elif re.search(r"멤브레인", text, re.I):
        sw = "membrane"
    else:
        sw = None
    sp["switch_type"] = sw
    m = re.search(r"([가-힣A-Za-z0-9\s]+축\(?[가-힣]*\)?|GX\s*\w+|OmniPoint\s*[\d.]*)", text)
    sp["switch_name"] = _clean_text(m.group(1)).rstrip(")").strip()[:60] if m and sw == "mechanical" else None

    conn = _connectivity_v2(title, text, "keyboard") or []
    sp["connectivity"] = conn or None

    keys = None
    m = re.search(r"(\d+)\s*키", text)
    if m:
        keys = int(m.group(1))
    sp["key_count"] = keys
    if re.search(r"텐키리스|TKL|텐키\s*리스", text, re.I):
        sp["layout"] = "텐키리스(TKL)"
    elif keys and keys >= 100:
        sp["layout"] = "풀배열(숫자패드 포함)"
    elif re.search(r"미니\s*키보드|미니키보드|미니\s*키", text):
        sp["layout"] = "미니(컴팩트)"
    else:
        sp["layout"] = None

    if re.search(r"내장\s*배터리|Type-?C\s*충전|충전식", text, re.I):
        sp["battery_type"] = "USB-C 충전식(내장 배터리)"
    elif re.search(r"AA\s*건전지|AA\s*건전지\s*교체", text, re.I):
        sp["battery_type"] = "AA 건전지 교체형"
    elif "wired" in conn and not any(c in conn for c in ("wireless_2_4", "bluetooth")):
        sp["battery_type"] = "유선(케이블 전원)"
    elif re.search(r"Type-?C\s*(?:\(|\[)?\s*케이블\s*포함", text, re.I):
        sp["battery_type"] = "USB-C 케이블 포함(무선 사용 — 충전 방식 세부 미표기)"
    else:
        sp["battery_type"] = None

    if re.search(r"RGB", text, re.I):
        sp["backlight"] = "RGB LED"
    elif re.search(r"백라이트|LED", text, re.I):
        sp["backlight"] = "단색 LED 백라이트"
    else:
        sp["backlight"] = None
    sp["keycap"] = "PBT" if re.search(r"\bPBT\b", text) else ("이중 사출" if "이중 사출" in text else None)
    m = re.search(r"키압\s*[:：]?\s*(\d+)\s*[gG]\b", text)
    sp["actuation_g"] = int(m.group(1)) if m else None
    m = re.search(r"(\d{3,4})\s*g\b", text)
    sp["weight_g"] = int(m.group(1)) if m else None
    sp["multi_pairing"] = True if re.search(r"멀티페어링|멀티\s*페어링|이지스위치|Easy-?Switch", text, re.I) else None
    sp["_quiet"] = bool(re.search(r"저소음|무소음", title + " " + kw))
    sp["_tkl"] = bool(re.search(r"텐키리스|TKL", text, re.I))
    return {"specs": sp, "notes": notes}


def parse_mouse(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    conn = _connectivity_v2(title, text, "mouse") or []
    sp["connectivity"] = conn or None

    sensor = None
    if re.search(r"\bHERO\b", text):
        sensor = "HERO"
    elif re.search(r"다크필드", text):
        sensor = "다크필드(Darkfield)"
    elif re.search(r"광마우스|광\s|옵티컬|Optical", text, re.I):
        sensor = "광학(Optical)"
    sp["sensor"] = sensor
    dpi = _max_num(r"([\d,]+)\s*dpi", text, int)
    sp["dpi_max"] = int(dpi) if dpi else None
    m = re.search(r"(\d+)\s*버튼", text)
    sp["buttons"] = int(m.group(1)) if m else None
    if re.search(r"충전식", text):
        sp["battery_type"] = "USB-C 충전식(내장 배터리)"
    elif re.search(r"AA\s*건전지", text, re.I):
        sp["battery_type"] = "AA 건전지 교체형"
    elif re.search(r"AAA\s*건전지", text, re.I):
        sp["battery_type"] = "AAA 건전지 교체형"
    elif conn and conn == ["wired"]:
        sp["battery_type"] = "유선(케이블 전원)"
    else:
        sp["battery_type"] = None
    sp["silent"] = True if re.search(r"무소음|저소음", text) else None
    sp["vertical"] = True if re.search(r"버티컬|Vertical", text, re.I) else False
    sp["multi_pairing"] = True if re.search(r"멀티페어링|이지스위치|Easy-?Switch|로지텍FLOW", text, re.I) else None
    rec = None
    if re.search(r"로지볼트", text):
        rec = "Logi Bolt"
    elif re.search(r"유니파잉", text):
        rec = "Unifying"
    elif re.search(r"LIGHTSPEED|라이트스피드", text, re.I):
        rec = "LIGHTSPEED 2.4GHz"
    elif re.search(r"Type-?C\s*수신기", text):
        rec = "USB Type-C 수신기"
    sp["receiver"] = rec
    m = re.search(r"무게\s*[:：]?\s*(\d+)\s*g", text)
    sp["weight_g"] = int(m.group(1)) if m else None
    sp["_gaming"] = bool(re.search(r"게이밍|Lightspeed|SUPERLIGHT|SUPERSTRIKE|Viper|DeathAdder|G\s?\d{3}", title, re.I))
    return {"specs": sp, "notes": notes}


def parse_vacuum(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    if re.search(r"로봇청소기", text):
        vtype = "로봇청소기"
    elif re.search(r"핸디스틱|핸디\+스틱|무선청소기|핸디형|핸디청소기", text):
        vtype = "무선 핸디스틱"
    elif re.search(r"캐니스터|유선\s*진공|진공청소기", text) and re.search(r"유선|코드길이", text):
        vtype = "유선 캐니스터"
    elif re.search(r"진공청소기", text):
        vtype = "진공청소기"
    else:
        vtype = None
    sp["vacuum_type"] = vtype
    sp["corded"] = False if re.search(r"무선|로봇", text) and not re.search(r"유선진공청소기", title) else (True if re.search(r"유선|코드길이", text) else None)

    # 흡입력: Pa(먼지 흡입력)와 W(모터/소비전력 기반 표기)를 구분해 각각 기록
    pa = _max_num(r"흡입력\s*[:：]?\s*(?:[^/]{0,20}?)([\d,]+)\s*Pa", text, int)
    if pa is None:
        pa = _max_num(r"([\d,]+)\s*Pa", text, int)
    sp["suction_pa"] = int(pa) if pa else None
    m = re.search(r"흡입력\s*[:：]?\s*(\d+)\s*W", text)
    if not m:
        m = re.search(r"최대\s*흡입력\s*(\d+)\s*W", text)
    sp["suction_w"] = int(m.group(1)) if m else None

    runtime = None
    for m in re.finditer(r"사용\s*시간\s*[:：]?\s*(?:(\d+)\s*시간\s*)?(\d+)\s*분", text):
        hours = int(m.group(1)) if m.group(1) else 0
        runtime = max(runtime or 0, hours * 60 + int(m.group(2)))
    for m in re.finditer(r"사용\s*시간\s*[:：]?\s*(\d+)\s*시간(?!\s*\d+\s*분)", text):
        runtime = max(runtime or 0, int(m.group(1)) * 60)
    for m in re.finditer(r"최대\s*(?:(\d+)\s*시간\s*)?(\d+)\s*분", text):
        hours = int(m.group(1)) if m.group(1) else 0
        runtime = max(runtime or 0, hours * 60 + int(m.group(2)))
    if runtime is None:
        m = re.search(r"최대\s*(\d+)\s*분", text)
        if m:
            runtime = int(m.group(1))
    sp["runtime_min"] = runtime
    m = re.search(r"충전\s*(\d+)\s*분", text)
    sp["charge_time_min"] = int(m.group(1)) if m else None
    w_point, w_min, w_max = _parse_weight_kg(text)
    if w_point is None:
        m = re.search(r"무게\s*[:：]?\s*(\d+(?:\.\d+)?)\s*kg", text)
        if m:
            w_point = w_max = float(m.group(1))
    sp["weight_kg"] = w_point
    sp["weight_kg_max"] = w_max

    if re.search(r"물걸레[^/]{0,12}미포함", text):
        mop = "미포함"
    elif re.search(r"물걸레\s*[:：]?\s*별매", text):
        mop = "별매(미포함)"
    elif re.search(r"물걸레\s*흡입구\s*포함|흡입\+물걸레|흡입\+걸레|물걸레\s*[:：]?\s*포함", text):
        mop = "포함(흡입+물걸레)"
    else:
        mop = None
    sp["mop"] = mop

    if re.search(r"(?:올인원타워|오브제스테이션|자동\s*먼지비움|스테이션)[^.]{0,12}(?:미포함|안\s*됨)|자동\s*먼지비움\s*안\s*됨", text):
        auto = False
    elif re.search(r"먼지비움|올인원타워|오브제스테이션|힌든스테이션|히든스테이션|All-?in-?one", text, re.I):
        auto = True
    elif re.search(r"올인원", title):
        auto = True
    else:
        auto = False if ("무선 핸디스틱" == vtype or vtype == "유선 캐니스터") else None
    sp["auto_empty"] = auto
    sp["hepa"] = True if re.search(r"헤파|HEPA", text, re.I) else None
    sp["dustbin_type"] = "사이클론" if "싸이클론" in text or "사이클론" in text else ("먼지통" if "먼지통" in text else None)
    m = re.search(r"(?:분리형\s*\()?(\d+)\s*개\)?", text)
    if re.search(r"분리형\s*\(\s*(\d+)\s*개\s*\)", text):
        sp["battery_count"] = int(re.search(r"분리형\s*\(\s*(\d+)\s*개\s*\)", text).group(1))
    elif re.search(r"리튬이온\s*(\d+)\s*개", text):
        sp["battery_count"] = int(re.search(r"리튬이온\s*(\d+)\s*개", text).group(1))
    else:
        sp["battery_count"] = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*dBA", text, re.I)
    sp["noise_dba"] = float(m.group(1)) if m else None
    m = re.search(r"문턱\s*넘기\s*[:：]?\s*(\d+(?:\.\d+)?)\s*cm", text)
    sp["threshold_cm"] = float(m.group(1)) if m else None
    m = re.search(r"코드\s*길이\s*[:：]?\s*(\d+(?:\.\d+)?)\s*m", text)
    sp["cord_length_m"] = float(m.group(1)) if m else None
    sp["_robot"] = vtype == "로봇청소기"
    sp["_corded"] = sp["corded"] is True
    return {"specs": sp, "notes": notes}


def parse_charger(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    sp["device_type"] = "보조배터리" if re.search(r"보조배터리|파워뱅크", text) else ("충전기" if re.search(r"충전기", text) else None)

    out = None
    m = re.search(r"충전\s*최대\s*출력\s*[:：]?\s*(\d+)\s*W", text)
    if not m:
        m = re.search(r"최대\s*출력\s*[:：]?\s*(\d+)\s*W", text)
    if m:
        out = int(m.group(1))
    if out is None:
        cands = [int(x) for x in re.findall(r"(\d{2,3})\s*W\b", title)]
        cands = [c for c in cands if 15 <= c <= 500]
        if cands:
            out = max(cands)
    sp["max_output_w"] = out

    pd = None
    m = re.search(r"PD\s*출력\s*[:：]?\s*(\d+)\s*W", text)
    if m:
        pd = int(m.group(1))
    elif re.search(r"\bPD\b", text) and out:
        pd = out
        notes["pd_output_w"] = "원문에 'PD 지원'만 표기되어 최대 출력과 동일하게 기록"
    sp["pd_output_w"] = pd

    total = None
    m = re.search(r"총\s*[:：]?\s*(\d+)\s*포트", text)
    if not m:
        m = re.search(r"(?:^|/|\s)(\d+)\s*포트(?!\s*수)", text)
    if m:
        total = int(m.group(1))
    sp["ports_total"] = total
    m = re.search(r"C\s*포트\s*수\s*[:：]?\s*(\d+)\s*개", text)
    if not m:
        m = re.search(r"C타입\s*(\d+)\s*포트", text)
    sp["usb_c_ports"] = int(m.group(1)) if m else None
    m = re.search(r"A\s*포트\s*수\s*[:：]?\s*(\d+)\s*개", text)
    sp["usb_a_ports"] = int(m.group(1)) if m else None
    m = re.search(r"PD\s*(\d\.\d)", text)
    sp["pd_version"] = f"PD {m.group(1)}" if m else None
    sp["pps"] = bool(re.search(r"\bPPS\b", text))
    sp["gan"] = bool(re.search(r"\bGaN\b|GaN소재", text, re.I))
    cap = _max_num(r"(?<!~)(?<!~ )([\d,]+)\s*mAh", title, int)
    if cap is None:
        cap = _max_num(r"(?<!~)(?<!~ )([\d,]+)\s*mAh", text, int)
    sp["capacity_mah"] = int(cap) if cap else None
    if re.search(r"케이블\s*일체형|일체형", title):
        sp["cable_included"] = "일체형(케이블 포함)"
    elif re.search(r"케이블\s*미포함|케이블분리형|케이블\s*별도", text):
        sp["cable_included"] = "미포함(분리형)"
        if re.search(r"케이블\s*포함", title):
            sp["cable_included"] = "케이블 동봉(분리형)"
            notes["cable_included"] = "상품명 '[케이블 포함]' vs 스펙 키워드 '케이블분리형' — 본체와 분리된 케이블이 동봉된 구성으로 해석"
    elif re.search(r"케이블\s*포함", title):
        sp["cable_included"] = "케이블 동봉(분리형)"
    else:
        sp["cable_included"] = None
    # 상품명 W 표기와 스펙 키워드 최대출력이 다르면 사실을 남기고 키워드를 사용한다
    if out is not None:
        tm = re.search(r"(\d{2,3})\s*W\b", title)
        if tm and int(tm.group(1)) != out:
            notes["max_output_w"] = f"상품명 표기 '{tm.group(1)}W' vs 스펙 키워드 최대출력 {out}W — 키워드 값 사용"
    m = re.search(r"무게\s*[:：]?\s*(\d+(?:\.\d+)?)\s*g", text)
    sp["weight_g"] = float(m.group(1)) if m else None
    sp["_powerbank"] = sp["device_type"] == "보조배터리"
    sp["_grounded"] = bool(re.search(r"접지", text))
    return {"specs": sp, "notes": notes}


def parse_headset(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    conn = _connectivity_v2(title, text, "headset") or []
    sp["connectivity"] = conn or None

    m = re.search(r"가상\s*7\.1(?:\s*채널)?|7\.1\s*ch", text, re.I)
    sp["surround"] = "가상 7.1채널" if m else ("스테레오" if re.search(r"스테레오", text) else None)
    mic_parts = []
    if re.search(r"수납식\s*마이크|수납식마이크", text):
        mic_parts.append("수납식")
    if re.search(r"탈착식\s*마이크|탈착형", text):
        mic_parts.append("탈착식")
    if re.search(r"플렉시블", text):
        mic_parts.append("플렉시블")
    if re.search(r"고정식\s*마이크|고정식마이크", text):
        mic_parts.append("고정식")
    if re.search(r"접이식", text):
        mic_parts.append("접이식")
    sp["microphone"] = ("마이크(" + "·".join(dict.fromkeys(mic_parts)) + ")") if mic_parts else ("마이크 포함(형태 미표기)" if re.search(r"마이크|MIC", text, re.I) else None)

    hours = None
    for m in re.finditer(r"사용\s*시간\s*[:：]?", text):
        seg = text[m.end():m.end() + 70]
        vals = [int(x) for x in re.findall(r"(\d+)\s*시간", seg)]
        if vals:
            hours = max(hours or 0, max(vals))
    sp["battery_hours"] = hours
    m = re.search(r"무게\s*[:：]?\s*(\d+)\s*g", text)
    if not m:
        m = re.search(r"(\d{3})\s*g\b", text)
    sp["weight_g"] = int(m.group(1)) if m else None
    sp["earcup"] = "오버이어" if re.search(r"오버이어", text) else ("온이어" if re.search(r"온이어", text) else None)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:Ω|Ω|ohm\b)", text, re.I)
    sp["impedance_ohm"] = float(m.group(1)) if m else None
    sp["mic_noise_cancel"] = bool(re.search(r"노이즈캔슬링\s*\[\s*마이크\s*\]|노이즈\s*캔슬링\s*마이크", text))
    sp["ps5"] = bool(re.search(r"PS5\s*호환", text))
    sp["switch_compat"] = bool(re.search(r"SWITCH\s*호환", text, re.I))
    sp["xbox"] = bool(re.search(r"XBOX\s*호환", text, re.I))
    sp["_gaming"] = bool(re.search(r"게이밍|가상\s*7\.1", text, re.I))
    return {"specs": sp, "notes": notes}


def parse_tablet(title: str, kw: str) -> dict[str, Any]:
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    inch, in_note = _parse_inches(text)
    sp["screen_inch"] = inch
    if in_note:
        notes["screen_inch"] = in_note
    res, res_note = _parse_resolution(text)
    sp["resolution"] = res
    if res_note:
        notes["resolution"] = res_note
    panel = None
    for pat, val in [(r"AMOLED", "AMOLED"), (r"OLED", "OLED"), (r"TFT-?LCD", "TFT-LCD"), (r"\bIPS", "IPS")]:
        if re.search(pat, text, re.I):
            panel = val
            break
    sp["panel"] = panel
    sp["refresh_hz"] = _parse_refresh_hz(text)
    m = re.search(r"램\s*\(RAM\)\s*[:：]?\s*(\d+)\s*GB", text, re.I)
    if not m:
        m = re.search(r"(\d+)\s*GB\s*RAM", text, re.I)
    if not m:
        m = re.search(r"(\d+)\s*GB\s*RAM", text, re.I)
    ram = int(m.group(1)) if m else None
    sizes_tokens = [int(x) for x in re.findall(r"(\d+)\s*GB\b", text)]
    if ram is None:
        small = [x for x in sizes_tokens if x in (4, 6, 8, 12, 16)]
        if small:
            ram = min(small)
    sp["ram_gb"] = ram
    sto = None
    for pat in [r"내장\s*메모리\s*[:：]?\s*(\d+)\s*GB", r"SDD\s*[:：]?\s*(\d+)\s*GB", r"\bSSD\s*[:：]?\s*(\d+)\s*GB", r"\[(\d+)\s*GB\]", r"(\d+)\s*GB\s*/\s*(?:8|12|16|6|4)GB"]:
        m = re.search(pat, text, re.I)
        if m:
            sto = int(m.group(1))
            break
    if sto is None:
        big = [x for x in sizes_tokens if x >= 32]
        if big:
            sto = max(big)
    sp["storage_gb"] = sto
    m = re.search(r"배터리\s*용량\s*[:：]?\s*([\d,]+)\s*mAh", text, re.I)
    sp["battery_mah"] = int(m.group(1).replace(",", "")) if m else None
    m = re.search(r"무게\s*[:：]?\s*(\d+)\s*g", text, re.I)
    sp["weight_g"] = int(m.group(1)) if m else None
    m = re.search(r"고속\s*충전\s*(\d+)\s*W", text)
    sp["charging_w"] = int(m.group(1)) if m else None
    if re.search(r"5G", title):
        sp["network"] = "5G(셀룰러)"
    elif re.search(r"Wi-?Fi\s*전용|WIFI", text, re.I) or re.search(r"(?:^|[\s/])Wi-?Fi\s*/", text, re.I):
        sp["network"] = "Wi-Fi 전용"
    elif re.search(r"LTE", text, re.I):
        sp["network"] = "LTE(셀룰러)"
    else:
        sp["network"] = None
    m = re.search(r"Wi-?Fi\s*(6E|7|6|5)", text, re.I)
    sp["wifi_standard"] = f"Wi-Fi {m.group(1).upper()}" if m else None
    m = re.search(r"최대\s*(\d+)\s*(TB|GB)", text, re.I)
    if m:
        sp["microsd_max_gb"] = int(m.group(1)) * (1024 if m.group(2).upper() == "TB" else 1)
    else:
        sp["microsd_max_gb"] = None
    m = re.search(r"(IP\d{2})", text)
    sp["water_resist"] = m.group(1) if m else None
    m = re.search(r"두께\s*[:：]?\s*(\d+(?:\.\d+)?)\s*mm", text, re.I)
    sp["thickness_mm"] = float(m.group(1)) if m else None
    sp["_pen_hint"] = bool(re.search(r"전용펜|S펜|스타일러스|에이아이노트", text, re.I))
    return {"specs": sp, "notes": notes}


def _parse_video_output(text: str) -> str | None:
    """'8K/60Hz', '4K (3,840 x 2,160@30Hz)', 'HDMI 8K30', '4K 60Hz' 등에서 최대 영상 출력을 읽는다."""
    t = text or ""
    rank = {"4K": 4, "8K": 8}
    best: tuple[str, int | None, bool] | None = None
    for m in re.finditer(r"(8K|4K)", t, re.I):
        res = m.group(1).upper()
        window = t[m.end():m.end() + 60]
        hz = None
        hm = re.search(r"(?:@\s*|[,/(\s]x?\s*)(\d{2,3})\s*Hz", window, re.I)
        if hm:
            hz = int(hm.group(1))
        else:
            hm2 = re.search(r"(\d{2,3})\s*Hz", window[:30], re.I)
            if hm2:
                hz = int(hm2.group(1))
            else:
                # "8K 240W" 처럼 해상도 뒤에 오는 전력(W) 표기를 주사율(Hz)로 오인하지 않는다
                cm = re.match(r"\s*[/(]?\s*(\d{2,3})(?!\d)(?!\s*(?:W|V|A|G|Gbps|Mbps|Wh|mAh)\b)", window)
                if cm:
                    hz = int(cm.group(1))
        if hz is not None and not (20 <= hz <= 240):
            hz = None
        # '듀얼'/'dual'은 해상도 표기 바로 앞에 있을 때만 듀얼 출력 표기로 본다
        # (뒤 문장의 "듀얼모니터 지원" 같은 별도 문구를 듀얼 해상도로 오인하지 않는다)
        dual = bool(re.search(r"듀얼|dual", t[max(0, m.start() - 44): m.start()], re.I))
        if best is None or rank[res] > rank[best[0]] or (res == best[0] and (hz or 0) > (best[1] or 0)):
            best = (res, hz, dual)
    if best is None:
        return None
    res, hz, dual = best
    label = f"{res}@{hz}Hz" if hz else res
    return ("듀얼 " + label) if dual and hz else label


def parse_cable(title: str, kw: str) -> dict[str, Any]:
    """USB-C 케이블: 커넥터·최대 출력(W)·전류(A)·데이터(Gbps)·영상·길이·E-Marker·특징."""
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}
    low = text.lower()

    connector = None
    if re.search(r"c\s*to\s*c|c타입\s*to\s*c타입|c타입to ?c타입|type-?c to type-?c|usb-?c to usb-?c|usb-?c-?usb-?c|cm-?cm|c타입\s*-\s*c", low):
        connector = "USB-C to USB-C"
    elif re.search(r"cm-?cf|c to a|c타입\s*to\s*a|usb-?c to usb-?a", low):
        connector = "USB-C to USB-A"
    sp["connector"] = connector

    powers = [int(x) for x in re.findall(r"(\d{2,3})\s*W\b", text, re.I)]
    powers = [p for p in powers if 15 <= p <= 300]
    sp["max_power_w"] = max(powers) if powers else None

    amps = [float(x) for x in re.findall(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*A\b", text)]
    amps = [a for a in amps if 1 <= a <= 10]
    sp["max_current_a"] = max(amps) if amps else None

    gbps = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*Gbps", text, re.I)]
    if gbps:
        rate: float | None = max(gbps)
    else:
        mbps = [float(x) for x in re.findall(r"(\d+)\s*Mbps", text, re.I)]
        rate = round(max(mbps) / 1000.0, 2) if mbps else None
    sp["data_rate_gbps"] = rate

    sp["video_output"] = _parse_video_output(text)

    length: float | None = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*m\b", title, re.I)
    if m and 0.05 <= float(m.group(1)) <= 10:
        length = float(m.group(1))
    if length is None:
        m = re.search(r"(?:형태\s*)?길이\s*[:：]?\s*(\d+(?:\.\d+)?)\s*m\b", text, re.I)
        if m:
            length = float(m.group(1))
    if length is None:
        m = re.search(r"(\d+(?:\.\d+)?)\s*cm\b", text, re.I)
        if m:
            length = round(float(m.group(1)) / 100.0, 2)
    if length is None:
        m = re.search(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*[mM](?=\s*(?:/|$))", kw)
        if m and 0.05 <= float(m.group(1)) <= 10:
            length = float(m.group(1))
    sp["length_m"] = (int(length) if length is not None and float(length).is_integer() else length)

    sp["e_marker"] = True if re.search(r"E-?Marker|이마커|이-?마커", text, re.I) else None

    feats: list[str] = []
    if re.search(r"꺾임|ㄱ자|ㄱ형|90도", text):
        feats.append("꺾임(90도)")
    if re.search(r"전력표시|디지털\s*디스플레이|PD LCD|LCD", text, re.I):
        feats.append("전력 표시(LED/LCD)")
    elif re.search(r"\bLED\b", text):
        feats.append("LED")
    if re.search(r"편조|패브릭|브레이드|braided", text, re.I):
        feats.append("패브릭·편조")
    if re.search(r"아머드|armored", text, re.I):
        feats.append("아머드")
    if re.search(r"2in1|2 in 1", text, re.I):
        feats.append("2in1")
    if re.search(r"PPS", text):
        feats.append("PPS")
    if re.search(r"플랫", text):
        feats.append("플랫")
    if re.search(r"메탈", text):
        feats.append("메탈")
    if re.search(r"과전류\s*차단", text):
        feats.append("과전류 차단")
    sp["feature"] = "·".join(dict.fromkeys(feats)) or None
    return {"specs": sp, "notes": notes}


def _hub_title_ports_total(title: str, text: str) -> int | None:
    m = re.search(r"/(\d+)\s*포트(?:/|\)|\]|\s|$)", title)
    if not m:
        m = re.search(r"USB(?:허브|멀티허브|도킹스테이션)[^0-9]{0,10}(\d+)\s*포트", title)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*[- ]?in[- ]?1", title, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*[- ]?in[- ]?1", text, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*포트", text)
    return int(m.group(1)) if m else None


def _hub_usb_a_ports(text: str, ports_total: int | None) -> int | None:
    patterns = [
        r"USB[\s-]?A[^/]{0,25}?(?:×|X)\s*(\d+)",
        r"(?<![A-Za-z])A타입\s*(?:확장\s*)?(\d+)\s*개",
        r"USB\s*\d(?:\.\d)?\s*A타입\s*(\d+)\s*개",
        r"USB-?A\s+\d(?:\.\d)?\s+(\d+)\s*포트",
        r"(?<![A-Za-z])A\s*\(\s*(\d+)\s*포트",
        r"A포트\s*(\d+)\s*개",
        r"USB\s*(?:A타입\s*)?(?:확장\s*[-–]\s*)?(?:\d(?:\.\d)?\s+)?(\d+)\s*포트",
        r"USB\s*\d(?:\.\d)?\s*(\d+)\s*P\b",
    ]
    for pat in patterns:
        vals = [int(x) for x in re.findall(pat, text, re.I)]
        if vals:
            # 스펙 키워드와 고시 표에 같은 블록이 두 번 적힌 상품 — 반복 구간을 한 번만 센다
            if len(vals) >= 2 and len(vals) % 2 == 0 and vals[: len(vals) // 2] == vals[len(vals) // 2:]:
                vals = vals[: len(vals) // 2]
            # "USB 7포트"처럼 전체 포트 수를 반복 표기한 값이 섞이면 제외한다
            if len(vals) >= 2 and ports_total in vals:
                filtered = [v for v in vals if v != ports_total]
                if filtered:
                    vals = filtered
            if len(vals) == 1 and ports_total is not None and vals[0] == ports_total:
                return None  # 총 포트 수 표기만 있고 USB-A 개수인지 구분 불가
            return sum(vals)
    return None


def _hub_usb_c_ports(text: str) -> int | None:
    patterns = [
        r"USB-?C[^/]{0,25}?(?:×|X)\s*(\d+)",
        r"USB-?C\s*\(\s*(\d+)\s*포트",
        r"USB3\.\d-C\s*\(\s*(\d+)\s*포트",
        r"USB-?C\s+\d(?:\.\d)?\s+(\d+)\s*포트",
        r"USB-?C\s+(\d+)\s*포트",
        r"USB\s*C\s+(\d+)\s*P\b",
        r"C포트\s*(\d+)\s*개",
        r"C타입\s*(\d+)\s*포트",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return int(m.group(1))
    return None


def parse_hub(title: str, kw: str) -> dict[str, Any]:
    """USB-C 멀티허브·도킹스테이션: 유형·포트 수·HDMI·LAN·카드리더·PD·영상·USB 속도·전원 방식."""
    text = f"{title} {kw}"
    sp: dict[str, Any] = {}
    notes: dict[str, str] = {}

    sp["hub_type"] = "도킹스테이션" if re.search(r"도킹스테이션|도킹/|/도킹|DOCK\b", title, re.I) else "멀티허브"
    sp["ports_total"] = _hub_title_ports_total(title, text)
    sp["usb_a_ports"] = _hub_usb_a_ports(text, sp["ports_total"])
    sp["usb_c_ports"] = _hub_usb_c_ports(text)

    hdmi = None
    m = re.search(r"HDMI\s*V?[\d.]*\s*\(\s*[x×]\s*(\d+)\s*\)", text, re.I)
    if not m:
        m = re.search(r"HDMI[^/]{0,12}?(?:×|X)\s*(\d+)P?", text, re.I)
    if not m:
        m = re.search(r"HDMI\s*\(?\s*(\d+)\s*포트\s*\)?", text, re.I)
    if not m:
        m = re.search(r"HDMI\s*V?[\d.]*\s*\*\s*(\d+)\s*포트", text, re.I)
    if m:
        hdmi = int(m.group(1))
    elif re.search(r"듀얼\s*HDMI|HDMI\s*(?:2\.0\s*)?듀얼", text, re.I):
        hdmi = 2
    elif re.search(r"HDMI", text, re.I):
        hdmi = 1
    sp["hdmi_ports"] = hdmi

    sp["ethernet"] = bool(re.search(
        r"RJ-?45|이더넷|기가비트\s*(?:이더넷|LAN|랜)|기가랜|Gigabit\s*(?:Ethernet|LAN)|1000\s*기가랜|랜\s*포트|LAN\s*포트|유선\s*LAN|HDMI-?1G\b",
        text, re.I))
    sp["card_reader"] = bool(re.search(
        r"Micro\s*SD|MicroSD|MICRO-?SD|마이크로\s*SD|SD\s*카드|SD\s*/\s*Micro|SD\s*슬롯|카드리더", text, re.I))

    pds: list[int] = []
    for pat in [r"PD[^/]{0,25}?(\d{2,3})\s*W", r"최대\s*(\d{2,3})\s*W\s*(?:전력지원|입력|충전)",
                r"충전\s*[:：]?\s*최대\s*(\d{2,3})\s*W", r"(\d{2,3})\s*W\s*PD"]:
        pds += [int(x) for x in re.findall(pat, text, re.I)]
    pds = [x for x in pds if 15 <= x <= 240]
    sp["pd_input_w"] = max(pds) if pds else None

    sp["max_video"] = _parse_video_output(text)

    rates = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*Gbps", text, re.I)]
    sp["data_rate_gbps"] = max(rates) if rates else None

    pm = None
    m = re.search(r"\[(유·무전원|무전원|유전원)", title)
    if m:
        pm = m.group(1)
    elif re.search(r"유·무전원", text):
        pm = "유·무전원"
    elif re.search(r"유전원", text):
        pm = "유전원"
    elif re.search(r"무전원", text):
        pm = "무전원"
    sp["power_mode"] = pm
    if pm == "무전원" and re.search(r"유전원", kw) and not re.search(r"유·무전원", kw):
        notes["power_mode"] = "상품명 표기 '무전원' vs 스펙 키워드 '유전원' — 상품명 우선 기록"
    return {"specs": sp, "notes": notes}


PARSERS = {
    "laptop": parse_laptop,
    "monitor": parse_monitor,
    "router": parse_router,
    "mini-pc": parse_mini_pc,
    "keyboard": parse_keyboard,
    "mouse": parse_mouse,
    "vacuum": parse_vacuum,
    "charger": parse_charger,
    "headset": parse_headset,
    "tablet": parse_tablet,
    "cable": parse_cable,
    "hub": parse_hub,
}


# ---------------------------------------------------------------------------
# 레코드 조립
# ---------------------------------------------------------------------------
DEFAULT_NULL_REASON = "판매 페이지의 공개 스펙 키워드·고시 정보에 해당 값이 표기되지 않음"


def format_inline(v: Any) -> str:
    if isinstance(v, bool):
        return "지원" if v else "미지원"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return str(v)


def normalize_record(raw: dict[str, Any]) -> dict[str, Any]:
    cat = raw["category"]
    title = raw.get("source_title", "")
    kw = raw.get("keywords", "") or ""
    saju = raw.get("saju", "") or ""
    # 1차: 판매 페이지 스펙 키워드로 파싱. 2차: 고시 표의 '주요사양'이 실제 스펙이면
    #       빠진 키만 보완하고, 두 표기가 충돌하면 키워드를 우선하되 충돌 사실을 note에 남긴다.
    parsed = PARSERS[cat](title, kw)
    specs: dict[str, Any] = dict(parsed["specs"])
    notes: dict[str, str] = dict(parsed.get("notes", {}))
    spec_text_kw = kw
    has_saju = bool(saju and "확인가능" not in saju and "해당없음" not in saju and saju not in kw)
    if has_saju:
        spec_text_kw = (kw + " / " + saju).strip(" /")
        parsed2 = PARSERS[cat](title, spec_text_kw)
        for s in SPEC_SCHEMA[cat]:
            k = s["key"]
            a = specs.get(k)
            b = parsed2["specs"].get(k)
            if a is None and b is not None:
                specs[k] = b
                notes[k] = (notes.get(k) + " · " if k in notes else "") + "판매 페이지 고시(주요사양) 표에서 보완"
            elif a is not None and b is not None and a != b:
                if isinstance(a, str) and "미표기" in a and "미표기" not in str(b):
                    specs[k] = b
                    notes[k] = f"스펙 키워드는 '{format_inline(a)}'만 표기, 고시 주요사양의 '{format_inline(b)}' 채택"
                elif isinstance(a, list) and isinstance(b, list) and set(a) < set(b):
                    # 키워드가 빠뜨린 단자를 고시 표가 보완한 경우(부분집합)엔 합집합으로
                    specs[k] = b
                    notes[k] = (
                        f"고시 주요사양 표가 단자를 보완(키워드='{format_inline(a)}' → 합집합='{format_inline(b)}')"
                    )
                else:
                    notes[k] = (
                        f"원문 내 표기 불일치: 스펙 키워드='{format_inline(a)}' vs 고시 주요사양='{format_inline(b)}' — 키워드 우선 기록"
                    )
    internal = {k: v for k, v in specs.items() if k.startswith("_")}
    public_specs = {k: v for k, v in specs.items() if not k.startswith("_")}

    # 스키마에 있는데 값이 없는 키 → null_reason
    null_reasons: dict[str, str] = {}
    for s in SPEC_SCHEMA[cat]:
        k = s["key"]
        if public_specs.get(k) is None:
            null_reasons[k] = notes.get(k, DEFAULT_NULL_REASON)

    brand = _brand(title)
    name = clean_name(title)
    model = extract_model(cat, title, spec_text_kw)

    # 가격 — 판매가(무조건) / 혜택가(조건부) / 정가 분리
    price = raw.get("price", {}) or {}
    sale = price.get("sale_price_krw")
    benefit = price.get("benefit_price_krw")
    list_price = price.get("list_price_krw")
    ship = price.get("shipping_fee_krw")
    effective = (sale or 0) + (ship or 0) if sale else None

    # 옵션 (기본 SKU + 업그레이드/추가 옵션)
    # 컴퓨존은 'Add_Order_server(...,Y)' 플래그를 여러 옵션에 붙이므로 Y 를 기본표시로 쓰지 않는다.
    # 이 페이지의 상품번호(ProductNo)와 일치하는 옵션이 곧 현재 판매 SKU(기본 선택)다.
    options = [dict(o) for o in (raw.get("options") or [])]
    for o in options:
        o["is_default"] = (str(o.get("product_no")) == str(raw["product_no"]))
    if options and not any(o["is_default"] for o in options):
        by_name = next((o for o in options if "기본" in (o.get("name") or "")), None)
        (by_name or options[0])["is_default"] = True
    default_opt = next((o for o in options if o.get("is_default")), None)

    flags: dict[str, Any] = {
        "has_options": len(options) > 1,
        "option_count": len(options),
        "has_benefit_price": bool(benefit and sale and benefit < sale),
        "has_list_price": bool(list_price and sale and list_price > sale),
        "free_shipping": ship == 0,
        "os_missing": (public_specs.get("os_included") is False) if cat in ("laptop", "mini-pc") else None,
        "barebone": bool(public_specs.get("barebone")) if cat == "mini-pc" else None,
        "requires_extra_parts": bool(public_specs.get("barebone")) if cat == "mini-pc" else False,
    }
    if cat == "laptop":
        flags["needs_os_option"] = bool(public_specs.get("os_included") is False and any(re.search(r"Win|윈도우", o.get("name", ""), re.I) for o in options))
    if cat == "router":
        flags["has_wired_ports"] = bool(public_specs.get("lan_ports"))
    if cat == "vacuum" and internal.get("_robot"):
        flags["robot"] = True

    record = {
        "schema_version": "1.0",
        "id": f"aimall:{cat}:{raw['product_no']}",
        "product_no": raw["product_no"],
        "category": cat,
        "name_ko": name,
        "source_title": title,
        "brand": brand,
        "model": model,
        "image_url": raw.get("image_url"),
        "source": {
            "retailer": "컴퓨존",
            "retailer_id": "compuzone",
            "product_no": raw["product_no"],
            "url": raw.get("source_url") or f"https://www.compuzone.co.kr/product/product_detail.htm?ProductNo={raw['product_no']}",
            "retrieved_at": raw.get("retrieved_at"),
            "raw_sha256": raw.get("raw_sha256"),
        },
        "prices": {
            "currency": "KRW",
            "vat_included": True,
            "list_price_krw": list_price,
            "sale_price_krw": sale,
            "benefit_price_krw": benefit if (benefit and sale and benefit < sale) else None,
            "hidden_price_krw": price.get("hidden_price_krw") if price.get("hidden_price_krw") not in (None, sale) else None,
            "hidden_price_note": price.get("hidden_price_note"),
            "benefit_breakdown": price.get("benefit_breakdown") or [],
            "benefit_breakdown_text": price.get("benefit_breakdown_text"),
            "shipping_fee_krw": ship,
            "shipping_text": price.get("shipping_text"),
            "effective_price_krw": effective,
            "price_observed_at": raw.get("retrieved_at"),
            "price_type": "retail_listed_vat_incl",
            "price_note": "판매 페이지 표시가(부가세 포함). 쿠폰·카드 조건에 따른 '혜택가'는 조건부 가격으로 분리 표기.",
        },
        "specs": public_specs,
        "spec_internal": internal,
        "spec_notes": notes,
        "null_reasons": null_reasons,
        "spec_text_ko": _clean_text(spec_text_kw)[:1500],
        "options": options,
        "default_option_product_no": default_opt.get("product_no") if default_opt else raw["product_no"],
        "flags": flags,
        "rating": raw.get("rating"),
        "review_count": raw.get("review_count"),
    }
    if not record["source"]["retrieved_at"]:
        record["source"]["retrieved_at"] = None
    return record


def format_spec_value(spec: dict[str, Any], key: str, value: Any) -> str:
    """사람·AI 공통 표시용 스펙 값 포맷."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "지원" if value else "미지원"
    if isinstance(value, list):
        labels = {
            "hdmi": "HDMI", "displayport": "DisplayPort", "usb_a": "USB-A", "usb_c": "USB-C",
            "thunderbolt": "썬더볼트/USB4", "lan": "LAN", "sd": "SD카드", "audio": "오디오",
            "wired": "유선", "wireless_2_4": "2.4GHz 무선", "bluetooth": "블루투스",
            "wired_usb": "유선 USB", "wired_3_5mm": "3.5mm 유선",
        }
        return ", ".join(labels.get(str(x), str(x)) for x in value)
    if key in ("wifi_standard", "wifi_rank", "resolution_tier"):
        return str(value)
    unit = ""
    for s in SPEC_SCHEMA.get(spec.get("category", ""), []):
        if s["key"] == key:
            unit = s.get("unit", "")
            break
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}{(' ' + unit) if unit and unit not in ('',) else ''}".strip()
