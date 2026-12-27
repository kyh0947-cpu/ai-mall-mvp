"""AI Mall MVP — 카탈로그 로더와 공용 데이터 헬퍼."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import PRODUCTS_PATH
from normalizer import format_spec_value
from taxonomy import CATEGORIES, CATEGORY_ORDER, SPEC_SCHEMA


class Catalog:
    """products.json 로더 — 읽기 전용 인덱스."""

    def __init__(self, doc: dict[str, Any], path: Path | None = None):
        self.doc = doc
        self.path = path
        self.products: list[dict[str, Any]] = doc.get("products", [])
        self.generated_at: str | None = doc.get("generated_at")
        self.retrieved_at: str | None = doc.get("retrieved_at")
        self.source_note: str | None = doc.get("source_note")
        self.by_id: dict[str, dict[str, Any]] = {p["id"]: p for p in self.products}
        self.by_url_id: dict[str, dict[str, Any]] = {url_id(p): p for p in self.products}
        self.by_pno: dict[str, dict[str, Any]] = {p["product_no"]: p for p in self.products}
        self.by_category: dict[str, list[dict[str, Any]]] = {c: [] for c in CATEGORY_ORDER}
        for p in self.products:
            self.by_category.setdefault(p["category"], []).append(p)

    def find(self, key: str) -> dict[str, Any] | None:
        """product id('aimall:laptop:1327342'), url_id('laptop-1327342'), product_no('1327342') 모두 인식."""
        if not key:
            return None
        k = str(key).strip()
        if k in self.by_id:
            return self.by_id[k]
        if k in self.by_url_id:
            return self.by_url_id[k]
        if k in self.by_pno:
            return self.by_pno[k]
        # 대소문자/콜론 변형 허용
        low = k.lower()
        for p in self.products:
            if p["id"].lower() == low or url_id(p).lower() == low or p["product_no"] == k:
                return p
        return None


def url_id(p: dict[str, Any]) -> str:
    return f"{p['category']}-{p['product_no']}"


def load_catalog(path: Path | None = None) -> Catalog:
    path = path or PRODUCTS_PATH
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return Catalog(doc, path=path)


def product_url(p: dict[str, Any], base: str = "") -> str:
    return f"{base}/p/{url_id(p)}"


def category_url(category: str, base: str = "") -> str:
    return f"{base}/c/{category}"


def product_md_url(p: dict[str, Any], base: str = "") -> str:
    return f"{base}/p/{url_id(p)}.md"


def category_md_url(category: str, base: str = "") -> str:
    return f"{base}/c/{category}.md"


# ---------------------------------------------------------------------------
# 가격·스펙 표시 헬퍼
# ---------------------------------------------------------------------------

def won(v: int | float | None) -> str:
    if v is None:
        return "확인 불가"
    return f"{int(round(v)):,}원"


def spec_display(p: dict[str, Any], key: str) -> str | None:
    v = p["specs"].get(key)
    if v is None:
        return None
    return format_spec_value(p, key, v)


def key_specs(p: dict[str, Any], limit: int = 6) -> list[dict[str, str]]:
    """카드·응답용 핵심 스펙 요약."""
    out: list[dict[str, str]] = []
    for s in SPEC_SCHEMA.get(p["category"], []):
        val = spec_display(p, s["key"])
        if val in (None, ""):
            continue
        out.append({"key": s["key"], "label": s["label"], "value": val})
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# Schema.org JSON-LD
# ---------------------------------------------------------------------------

def _short_desc(p: dict[str, Any]) -> str:
    bits = []
    for s in SPEC_SCHEMA.get(p["category"], []):
        v = spec_display(p, s["key"])
        if v and len(bits) < 5:
            bits.append(f"{s['label']} {v}")
    price = p["prices"]
    price_txt = won(price.get("sale_price_krw"))
    base = f"{p['name_ko']} — {', '.join(bits)}" if bits else p["name_ko"]
    return f"{base}. 판매가 {price_txt}(부가세 포함, {p['source']['retrieved_at'][:10] if p['source'].get('retrieved_at') else '확인일 미상'} 확인)."


# Google Search Console '판매자 목록(Merchant listings)' 구조화된 데이터 검증 기준용 상수.
# (Google Merchant Listing 문서 2026-09-08 갱신본 + Google Product Taxonomy 2021-09-21판)
GOOGLE_PRODUCT_TAXONOMY_URL = "https://www.google.com/basepages/producttype/taxonomy-with-ids.en-US.txt"

# 카테고리 slug → (GPC ID, Google Product Taxonomy 영문 경로). 경로·ID 모두 공식 taxonomy 파일에서 그대로 가져왔다.
GOOGLE_PRODUCT_CATEGORY: dict[str, tuple[int, str]] = {
    "laptop": (328, "Electronics > Computers > Laptops"),
    "monitor": (305, "Electronics > Video > Computer Monitors"),
    "router": (5497, "Electronics > Networking > Bridges & Routers > Wireless Routers"),
    "mini-pc": (325, "Electronics > Computers > Desktop Computers"),
    "keyboard": (303, "Electronics > Electronics Accessories > Computer Components > Input Devices > Keyboards"),
    "mouse": (304, "Electronics > Electronics Accessories > Computer Components > Input Devices > Mice & Trackballs"),
    "vacuum": (619, "Home & Garden > Household Appliances > Vacuums"),
    "charger": (505295, "Electronics > Electronics Accessories > Power > Power Adapters & Chargers"),
    "headset": (543627, "Electronics > Audio > Audio Components > Headphones & Headsets > Headsets"),
    "tablet": (4745, "Electronics > Computers > Tablet Computers"),
    "cable": (500035, "Electronics > Electronics Accessories > Cables > Storage & Data Transfer Cables"),
    "hub": (311, "Electronics > Electronics Accessories > Computer Components > USB & FireWire Hubs"),
}


def _shipping_details(shipping_fee_krw: int | float | None) -> dict[str, Any]:
    """OfferShippingDetails — 배송비·배송지(KR)·배송기간(처리 0~1일, 운송 1~3일)."""
    fee = 0 if shipping_fee_krw == 0 else shipping_fee_krw
    return {
        "@type": "OfferShippingDetails",
        "shippingRate": {"@type": "MonetaryAmount", "value": fee, "currency": "KRW"},
        "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "KR"},
        "deliveryTime": {
            "@type": "ShippingDeliveryTime",
            "handlingTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 1, "unitCode": "DAY"},
            "transitTime": {"@type": "QuantitativeValue", "minValue": 1, "maxValue": 3, "unitCode": "DAY"},
        },
    }


def _return_policy() -> dict[str, Any]:
    """MerchantReturnPolicy — 국내(KR) 7일 청약철회, 반품 배송비 구매자 부담 기준."""
    return {
        "@type": "MerchantReturnPolicy",
        "applicableCountry": "KR",
        "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
        "merchantReturnDays": 7,
        "returnMethod": "https://schema.org/ReturnByMail",
        "returnFees": "https://schema.org/ReturnFeesCustomerResponsibility",
    }


def product_jsonld(p: dict[str, Any], base: str = "") -> dict[str, Any]:
    pr = p["prices"]
    _gpc_id, gpc_path = GOOGLE_PRODUCT_CATEGORY[p["category"]]
    offer: dict[str, Any] = {
        "@type": "Offer",
        "url": product_url(p, base),
        "priceCurrency": "KRW",
        "price": pr.get("sale_price_krw"),
        "availability": "https://schema.org/InStock",
        "itemCondition": "https://schema.org/NewCondition",
        "seller": {"@type": "Organization", "name": p["source"]["retailer"]},
        "shippingDetails": _shipping_details(pr.get("shipping_fee_krw")),
        "hasMerchantReturnPolicy": _return_policy(),
    }
    props: list[dict[str, Any]] = []
    for s in SPEC_SCHEMA.get(p["category"], []):
        v = spec_display(p, s["key"])
        if v:
            props.append({"@type": "PropertyValue", "name": s["label"], "value": v})
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": p["name_ko"],
        "description": _short_desc(p),
        "sku": p["product_no"],
        "mpn": p.get("model") or p["product_no"],
        "category": [
            {
                "@type": "CategoryCode",
                "inCodeSet": GOOGLE_PRODUCT_TAXONOMY_URL,
                "codeValue": gpc_path,
            }
        ],
        "url": product_url(p, base),
        "additionalProperty": props,
        "offers": offer,
        "isBasedOn": p["source"]["url"],
    }
    if p.get("brand"):
        data["brand"] = {"@type": "Brand", "name": p["brand"]}
    if p.get("image_url"):
        data["image"] = p["image_url"]
    if p.get("review_count"):
        data["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": p.get("rating") or 0,
            "reviewCount": p["review_count"],
        }
    return data


def category_jsonld(category: str, products: list[dict[str, Any]], base: str = "") -> dict[str, Any]:
    c = CATEGORIES[category]
    return {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"{c['name_ko']} 비교·추천 — AI Mall",
        "description": c["description"],
        "url": category_url(category, base),
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(products),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": p["name_ko"], "url": product_url(p, base)}
                for i, p in enumerate(products[:40])
            ],
        },
    }


def breadcrumb_jsonld(items: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(items)
        ],
    }


def website_jsonld(base: str = "") -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "AI Mall — AI가 계산하는 쇼핑 판단 엔진",
        "url": f"{base}/",
        "inLanguage": "ko-KR",
        "potentialAction": {
            "@type": "SearchAction",
            "target": {"@type": "EntryPoint", "urlTemplate": f"{base}/search?q={{search_term_string}}"},
            "query-input": "required name=search_term_string",
        },
    }
