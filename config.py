"""AI Mall MVP — 환경 설정(광고·제휴·경로)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LOGS_DIR = ROOT / "logs"
PRODUCTS_PATH = DATA_DIR / "products.json"
RAW_RECORDS_PATH = DATA_DIR / "raw_records.json"
COLLECTION_LOG_PATH = DATA_DIR / "collection_log.json"
GUIDES_PATH = DATA_DIR / "guides.json"
AFFILIATE_CONFIG_PATH = DATA_DIR / "affiliate_links.json"
INDEXNOW_CONFIG_PATH = ROOT / "indexnow.json"

# 운영자 Google AdSense 게시자 ID (M-24: pub-4753942266685279). 새 사이트는 AdSense 계정에
# 사이트를 추가·검토 요청해야 하며, ads.txt/meta 는 같은 게시자 ID 를 사용한다.
ADSENSE_CLIENT_ID_DEFAULT = "ca-pub-4753942266685279"

# 운영자 쿠팡파트너스 파트너 ID (M-26: AF2767320).
COUPANG_PARTNERS_ID_DEFAULT = "AF2767320"
# v0.12.0: 쿠팡파트너스 리포트에서 AI 몰 유입을 K-SpecHub과 구분하는 subId (URL 뒤 ?subId=aimall).
# link.coupang.com/a/... 간편 링크에 query 1개만 덧붙이며 기존 링크 자체는 저장소에서 바꾸지 않는다.
COUPANG_SUBID_DEFAULT = "aimall"
COUPANG_LINK_HOST = "link.coupang.com"
COUPANG_DISCLOSURE_HTML = (
    "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
)
COUPANG_DISCLOSURE_AI = "쿠팡 파트너스 활동의 일환으로 일정액의 수수료를 제공받을 수 있습니다."

# 글로벌(AliExpress Portals) 제휴 — Tracking ID ai_mall (2026-12-27 승인).
# 실제 발급 링크는 https://s.click.aliexpress.com/e/... 형식만 인정한다.
ALIEXPRESS_LINK_HOST = "s.click.aliexpress.com"
ALIEXPRESS_TRACKING_ID_DEFAULT = "ai_mall"
ALIEXPRESS_DISCLOSURE_HTML = "As an AliExpress Associate, we earn from qualifying purchases."
ALIEXPRESS_DISCLOSURE_KO = (
    "알리익스프레스 어소시에이트(제휴) 활동의 일환으로, 적격 구매 시 일정액의 수수료를 받습니다."
)


def _bool_env(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def is_coupang_affiliate_url(url: Any) -> bool:
    """실제 쿠팡파트너스 제휴 URL(https://link.coupang.com/...)만 인정한다."""
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or any(ch.isspace() for ch in u):
        return False
    try:
        p = urlparse(u)
    except ValueError:
        return False
    return (
        p.scheme == "https"
        and (p.hostname or "").lower() == COUPANG_LINK_HOST
        and bool(p.path.strip("/"))
    )


def is_aliexpress_affiliate_url(url: Any) -> bool:
    """실제 AliExpress Portals 제휴 URL(https://s.click.aliexpress.com/...)만 인정한다."""
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or any(ch.isspace() for ch in u):
        return False
    try:
        p = urlparse(u)
    except ValueError:
        return False
    return (
        p.scheme == "https"
        and (p.hostname or "").lower() == ALIEXPRESS_LINK_HOST
        and bool(p.path.strip("/"))
    )


def is_affiliate_url(url: Any) -> bool:
    """쿠팡파트너스 또는 AliExpress 제휴 URL인지."""
    return is_coupang_affiliate_url(url) or is_aliexpress_affiliate_url(url)


def normalize_affiliate_links(raw: Any) -> dict[str, Any]:
    """제휴 링크 설정 정규화 — 기존 쿠팡 URL 은 100% 그대로 보존하고, 글로벌(AliExpress)은
    별도 `global` 섹션({"categories": {...}, "keywords": {...}})으로 분리한다.

    입력 형식: {"items": {...}, "categories": {...}} (+ 선택 "global": {"categories": {...}, "keywords": {...}})
    또는 평탄 매핑. 쿠팡 호스트 링크만 items/categories 에, AliExpress 호스트 링크만 global 에 들어간다.
    """
    out: dict[str, Any] = {"items": {}, "categories": {}, "global": {"categories": {}, "keywords": {}}}
    if not isinstance(raw, dict):
        return out

    def put(bucket: str, key: Any, val: Any) -> None:
        if isinstance(key, str) and is_coupang_affiliate_url(val):
            out[bucket][key.strip()] = val.strip()

    for k, v in (raw.get("items") or {}).items() if isinstance(raw.get("items"), dict) else []:
        put("items", k, v)
    for k, v in (raw.get("categories") or {}).items() if isinstance(raw.get("categories"), dict) else []:
        put("categories", k, v)
    for k, v in raw.items():
        if k in ("items", "categories", "global", "aliexpress") or not isinstance(k, str):
            continue
        if not is_coupang_affiliate_url(v):
            continue
        if ":" in k:
            put("items", k, v)
        else:
            put("categories", k, v)

    ali = raw.get("global") if isinstance(raw.get("global"), dict) else (
        raw.get("aliexpress") if isinstance(raw.get("aliexpress"), dict) else {})
    for bucket in ("categories", "keywords"):
        vals = ali.get(bucket) if isinstance(ali.get(bucket), dict) else {}
        for k, v in vals.items():
            if isinstance(k, str) and is_aliexpress_affiliate_url(v):
                out["global"][bucket][k.strip()] = v.strip()
    return out


class Settings:
    """요청 시점의 환경변수를 반영한 읽기 전용 설정."""

    @property
    def adsense_client_id(self) -> str:
        v = os.environ.get("ADSENSE_CLIENT_ID", ADSENSE_CLIENT_ID_DEFAULT).strip()
        if not v:
            return ADSENSE_CLIENT_ID_DEFAULT
        if v.startswith("pub-"):
            v = "ca-" + v
        return v

    @property
    def adsense_pub_id(self) -> str:
        return self.adsense_client_id.replace("ca-", "", 1)

    @property
    def adsense_enabled(self) -> bool:
        """AdSense 스크립트를 사람용 HTML 에만 출력할지. ADSENSE_ENABLED=0 이면 끈다."""
        return _bool_env("ADSENSE_ENABLED", True) and bool(self.adsense_client_id)

    @property
    def adsense_slot_id(self) -> str:
        return os.environ.get("ADSENSE_SLOT_ID", "").strip()

    @property
    def coupang_partners_id(self) -> str:
        return os.environ.get("COUPANG_PARTNERS_ID", COUPANG_PARTNERS_ID_DEFAULT).strip()

    @property
    def aliexpress_tracking_id(self) -> str:
        return os.environ.get("ALIEXPRESS_TRACKING_ID", ALIEXPRESS_TRACKING_ID_DEFAULT).strip()

    @property
    def coupang_subid(self) -> str:
        """쿠팡파트너스 추적용 subId. 기본 `aimall`, `COUPANG_SUBID=""` 로 끌 수 있다."""
        v = os.environ.get("COUPANG_SUBID")
        if v is None:
            return COUPANG_SUBID_DEFAULT
        return v.strip()

    @property
    def coupang_banner_html(self) -> str:
        # 운영자가 환경변수로 설정한 배너 HTML 만 그대로 출력한다(임의 생성 금지).
        return os.environ.get("COUPANG_BANNER_HTML", "").strip()

    @property
    def coupang_affiliate_events(self) -> bool:
        return _bool_env("COUPANG_AFFILIATE_EVENTS", True)

    def coupon_enabled(self) -> bool:
        return _bool_env("COUPANG_AFFILIATE_EVENTS", True)

    @property
    def affiliate_links(self) -> dict[str, Any]:
        raw: Any = {}
        text = os.environ.get("COUPANG_AFFILIATE_LINKS", "").strip()
        if text:
            try:
                raw = json.loads(text)
            except json.JSONDecodeError:
                raw = {}
        if not raw and AFFILIATE_CONFIG_PATH.exists():
            try:
                raw = json.loads(AFFILIATE_CONFIG_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                raw = {}
        return normalize_affiliate_links(raw)

    @property
    def site_base_url(self) -> str:
        return os.environ.get("SITE_BASE_URL", "").strip().rstrip("/")

    @property
    def price_stale_days(self) -> float:
        return _float_env("PRICE_STALE_DAYS", 14.0)

    @property
    def contact_email(self) -> str:
        return os.environ.get("CONTACT_EMAIL", "").strip()

    @property
    def indexnow_key_env(self) -> str:
        """INDEXNOW_KEY 환경변수(있으면 indexnow.json 의 key 보다 우선)."""
        return os.environ.get("INDEXNOW_KEY", "").strip()


settings = Settings()
