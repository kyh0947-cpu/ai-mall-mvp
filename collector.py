"""AI Mall MVP — 실데이터 수집기 (컴퓨존 공개 상품 페이지).

- 카테고리 목록(추천순 상위)에서 후보를 확인하고, `data/selection.json` 에 큐레이션한
  실제 상품번호 252개(노트북·모니터·공유기·미니PC·키보드·마우스·청소기·충전기·헤드셋·태블릿·USB-C 케이블·USB-C 허브)의
  공개 상세 페이지에서 상품명·정규 스펙 키워드·가격(판매가/혜택가/정가/배송비)·옵션 목록을 수집한다.
- 허위 가격·스펙을 만들지 않는다. 보이지 않는 값은 normalizer 가 null_reason 으로 남긴다.
- 수집 시각(KSI ISO 8601), 원문 SHA-256, 원문 URL 을 모든 레코드에 기록한다.

실행:
  python3 collector.py                # 목록 + 상세 수집 → data/raw_records.json, data/products.json
  python3 collector.py --from-cache   # 저장된 raw_records.json 으로 products.json 만 재정규화
  python3 collector.py --only laptop  # 특정 카테고리만 갱신
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

from config import DATA_DIR, COLLECTION_LOG_PATH, PRODUCTS_PATH, RAW_RECORDS_PATH
from normalizer import clean_name, normalize_record
from taxonomy import CATEGORIES, CATEGORY_ORDER, SPEC_SCHEMA

KST = timezone(timedelta(hours=9))
BASE = "https://www.compuzone.co.kr"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
SELECTION_PATH = DATA_DIR / "selection.json"


def now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("\u00a0", " ")).strip()


def _to_int(text: Any) -> int | None:
    m = re.search(r"(\d[\d,]*)", str(text or ""))
    return int(m.group(1).replace(",", "")) if m else None


# ---------------------------------------------------------------------------
# 목록(추천순) 수집 — 선택 상품의 카테고리 내 순위와 목록 표기를 함께 남긴다.
# ---------------------------------------------------------------------------
def fetch_search_listing(query: str, session: requests.Session, pages: int = 1) -> list[dict[str, Any]]:
    """컴퓨존 검색(search_list.php AJAX) 결과를 목록으로 수집한다 — 케이블·허브처럼
    카테고리 DivNo 필터가 맞지 않는 품목에 사용한다."""
    out: list[dict[str, Any]] = []
    for page in range(1, pages + 1):
        params = {
            "actype": "list", "SearchType": "", "SearchText": query, "PreOrder": "recommand",
            "PageCount": "60", "StartNum": str((page - 1) * 60), "PageNum": str(page), "ListType": "",
            "BigDivNo": "", "MediumDivNo": "", "DivNo": "", "MinPrice": "", "MaxPrice": "",
            "WhereQueryr": "", "MidArray": "", "SearchBottom": "", "SchMakerNo": "", "SearchMaker": "",
            "MakerOrder": "", "SearchPrdMaker": "", "stock_check_N": "", "evt_check": "",
            "freight_check": "", "compuzone_delivery": "", "quick_pickup": "",
        }
        headers = {
            "Referer": f"{BASE}/search/search.htm?SearchProductKey={quote(query)}",
            "X-Requested-With": "XMLHttpRequest",
        }
        r = session.get(f"{BASE}/search/search_list.php", params=params, headers=headers, timeout=30)
        r.raise_for_status()
        s = BeautifulSoup(r.content.decode("euc-kr", errors="ignore"), "lxml")
        for li in s.select("li.li-obj"):
            pno = (li.get("id") or "").replace("li-pno-", "").strip()
            a = li.select_one("a.prd_info_name") or li.select_one(".prd_info_name")
            pr = li.select_one(".prd_price")
            if pno and pno not in {x["product_no"] for x in out}:
                out.append({
                    "product_no": pno,
                    "list_rank": len(out) + 1,
                    "list_name": _clean(a.get_text(" ", strip=True)) if a else "",
                    "list_price_text": _clean(pr.get_text(" ", strip=True)) if pr else "",
                })
        time.sleep(0.3)
    return out


def fetch_category_listing(cat: str, session: requests.Session, pages: int = 2) -> list[dict[str, Any]]:
    meta = CATEGORIES[cat]["compuzone"]
    if meta.get("search"):
        return fetch_search_listing(meta["search"], session, pages=1)
    big, med = meta["big"], meta["medium"]
    out: list[dict[str, Any]] = []
    for page in range(1, pages + 1):
        data = {
            "actype": "getList", "BigDivNo": str(big), "MediumDivNo": str(med), "DivNo": "0",
            "PageCount": "20", "PageNum": str(page), "PreOrder": "recommand", "lvm": "T", "ps_po": "P",
            "ScrollPage": str(page), "ProductType": "list", "PageType": meta.get("page_type", "ProductList"),
            "IsProductGroupView": "",
        }
        headers = {
            "Referer": f"{BASE}/product/product_list.htm?BigDivNo={big}&MediumDivNo={med}",
            "X-Requested-With": "XMLHttpRequest",
        }
        r = session.post(f"{BASE}/product/product_list.php", data=data, headers=headers, timeout=30)
        r.raise_for_status()
        s = BeautifulSoup(r.content.decode("euc-kr", errors="ignore"), "lxml")
        for li in s.select("li.li-obj"):
            pno = (li.get("id") or "").replace("li-pno-", "").strip()
            a = li.select_one("a.prd_info_name")
            pr = li.select_one(".prd_price")
            if pno:
                out.append({
                    "product_no": pno,
                    "list_rank": len(out) + 1,
                    "list_name": _clean(a.get_text(" ", strip=True)) if a else "",
                    "list_price_text": _clean(pr.get_text(" ", strip=True)) if pr else "",
                })
        time.sleep(0.3)
    return out


# ---------------------------------------------------------------------------
# 상세 페이지 수집
# ---------------------------------------------------------------------------
def parse_detail_html(raw_bytes: bytes, cat: str, product_no: str, retrieved_at: str) -> dict[str, Any]:
    h = raw_bytes.decode("euc-kr", errors="ignore")
    s = BeautifulSoup(h, "lxml")
    source_url = f"{BASE}/product/product_detail.htm?ProductNo={product_no}"

    title = s.title.get_text(strip=True) if s.title else ""
    title = re.sub(r"\s*:\s*컴퓨존$", "", title).strip()
    kw_tag = s.find("meta", attrs={"name": "keywords"})
    keywords = _clean(kw_tag.get("content")) if kw_tag and kw_tag.get("content") else ""
    og = s.find("meta", attrs={"property": "og:image"})
    image_url = og.get("content") if og and og.get("content") else None

    # --- 상품정보 제공고시 표 ---
    gosi: dict[str, str] = {}
    saju = ""
    for tb in s.find_all("table"):
        t = tb.get_text(" ", strip=True)
        if "품명 및 모델명" in t or "주요사양" in t:
            for tr in tb.find_all("tr"):
                cells = tr.find_all(["th", "td"])
                vals = [_clean(c.get_text(" ", strip=True)) for c in cells]
                for i in range(0, len(vals) - 1, 2):
                    gosi[vals[i]] = vals[i + 1]
            saju = gosi.get("주요사양", "")
            if saju in ("제품 상세정보에서 확인가능", "해당없음"):
                saju = ""
            break

    # --- 가격 ---
    price: dict[str, Any] = {
        "list_price_krw": None, "sale_price_krw": None, "benefit_price_krw": None,
        "hidden_price_krw": None, "hidden_price_note": None,
        "benefit_breakdown": [], "benefit_breakdown_text": None, "benefit_notes": [],
        "shipping_fee_krw": None, "shipping_text": None, "shipping_note": None,
    }
    ori = s.select_one(".price_ori del")
    if ori:
        price["list_price_krw"] = _to_int(ori.get_text())
    pr = s.select_one(".price_real")
    if pr:
        hidden = pr.find("div", style=re.compile(r"display\s*:\s*none"))
        hidden_val = _to_int(hidden.get_text()) if hidden else None
        if hidden:
            hidden.decompose()
        price["sale_price_krw"] = _to_int(pr.get_text())
        if hidden_val and hidden_val != price["sale_price_krw"]:
            price["hidden_price_krw"] = hidden_val
            price["hidden_price_note"] = (
                "상세 페이지 HTML 에 display:none 으로만 존재하는 2차 가격(결제수단·회원 조건에 따라 달라질 수 있음 — "
                "원문에 어떤 가격인지 라벨 미표기)"
            )

    ben = s.select_one(".custom_price_inner .txt")
    if ben:
        first = re.search(r"([\d,]+)", ben.get_text(" ", strip=True))
        price["benefit_price_krw"] = _to_int(first.group(1)) if first else None
    elif s.select_one(".coupondis .price b"):
        price["benefit_price_krw"] = _to_int(s.select_one(".coupondis .price b").get_text())

    layer = s.select_one("#custom_price")
    if layer:
        breakdown = []
        for dl in layer.select("dl.list"):
            dt = dl.find("dt")
            dd = dl.find("dd")
            if dt and dd:
                amt = _to_int(re.sub(r"^-", "", dd.get_text(strip=True)))
                breakdown.append({
                    "label": _clean(dt.get_text(" ", strip=True)),
                    "amount_krw": amt,
                    "display": _clean(dd.get_text(" ", strip=True)),
                })
        price["benefit_breakdown"] = breakdown
        total = layer.select_one(".total_price .price")
        if total and price["benefit_price_krw"] is None:
            price["benefit_price_krw"] = _to_int(total.get_text())
        price["benefit_notes"] = [_clean(li.get_text(" ", strip=True)) for li in layer.select("ul li")][:6]
        price["benefit_breakdown_text"] = _clean(layer.get_text(" ", strip=True))[:1200]

    # --- 배송비 ---
    dl_el = s.select_one(".delivery_price_inner")
    if dl_el:
        txt_el = dl_el.select_one(".txt")
        ship_text = _clean(txt_el.get_text(" ", strip=True)) if txt_el else _clean(dl_el.get_text(" ", strip=True))
        price["shipping_text"] = ship_text
        if "무료" in ship_text and "원" not in ship_text:
            price["shipping_fee_krw"] = 0
        else:
            m = re.search(r"(\d[\d,]*)\s*원", ship_text)
            fee = int(m.group(1).replace(",", "")) if m else None
            price["shipping_fee_krw"] = fee
            if fee and "택배무료 안내" in ship_text:
                layer_txt = _clean(dl_el.select_one("#deliveryInfoLayer").get_text(" ", strip=True)) if dl_el.select_one("#deliveryInfoLayer") else ""
                m2 = re.search(r"비회원·일반\s*([\d]+)만원\s*이상\s*구매\s*시", layer_txt)
                threshold = int(m2.group(1)) * 10000 if m2 else None
                price["shipping_note"] = (
                    f"1박스당 {fee:,}원 표기. " +
                    (f"비회원·일반 회원 기준 {threshold:,}원 이상 구매 시 택배 무료(회원 등급별 기준 상이). " if threshold else "") +
                    f"기본 구성(판매가 {price['sale_price_krw']:,}원)이 기준금액 이상이면 배송비 0원으로 계산."
                )
                if threshold and price["sale_price_krw"] and price["sale_price_krw"] >= threshold:
                    price["shipping_fee_krw"] = 0
            elif fee:
                price["shipping_note"] = f"원문 표기 배송비: {ship_text}"
        if price["shipping_fee_krw"] is None:
            # 금액 표기가 없는 텍스트(예: '택배' 등)는 무료로 단정하지 않는다
            price["shipping_note"] = f"배송비 원문: {ship_text} — 금액 확인 불가"

    # --- 옵션 ---
    options: list[dict[str, Any]] = []
    opt_area = s.select_one(".select__option__area")
    if opt_area:
        for li in opt_area.select("li.SubProductDetailLayer"):
            pno = (li.get("productno") or "").strip()
            nm_el = li.select_one(".pdtl_txt")
            if nm_el:
                # '업그레이드/추가' 배지 span 을 제외한 이름
                badge = nm_el.select_one(".evtIco_obj")
                badge_txt = _clean(badge.get_text(" ", strip=True)) if badge else ""
                if badge:
                    badge.extract()
                opt_name = _clean(nm_el.get_text(" ", strip=True))
                opt_name = re.sub(r"^\[|\]$", "", opt_name).strip()
            else:
                badge_txt, opt_name = "", ""
            pr_el = li.select_one(".price")
            ben_el = li.select_one(".benefit span")
            onclick = li.find("a") or li.find("span", onclick=True)
            onclick_txt = ""
            el_on = li.find(attrs={"onclick": re.compile("Add_Order_server")})
            if el_on:
                onclick_txt = el_on.get("onclick", "")
            is_default = bool(re.search(r"['\"]Y['\"]\s*\)\s*;?\s*$", onclick_txt)) or opt_name == "기본제품"
            options.append({
                "product_no": pno,
                "name": opt_name,
                "badge": badge_txt,
                "sale_price_krw": _to_int(pr_el.get_text()) if pr_el else None,
                "benefit_price_krw": _to_int(ben_el.get_text()) if ben_el else None,
                "is_default": is_default,
            })
    if options:
        # 기본옵션이 하나도 표시되지 않으면 첫 항목을 기본으로 둔다
        if not any(o["is_default"] for o in options):
            options[0]["is_default"] = True
        for o in options:
            if o["benefit_price_krw"] is None:
                continue
        if price["sale_price_krw"] is None and options[0].get("sale_price_krw"):
            price["sale_price_krw"] = options[0]["sale_price_krw"]

    # --- 평점/리뷰 ---
    rating = review_count = None
    body_txt = _clean(s.get_text(" ", strip=True))
    m = re.search(r"상품평\s*([0-5](?:\.\d+)?)\s*\(\s*(\d[\d,]*)\s*건\s*\)", body_txt)
    if m:
        rating = float(m.group(1))
        review_count = int(m.group(2).replace(",", ""))

    return {
        "category": cat,
        "product_no": product_no,
        "source_url": source_url,
        "source_title": title,
        "keywords": keywords,
        "saju": saju,
        "gosi": gosi,
        "price": price,
        "options": options,
        "image_url": image_url,
        "rating": rating,
        "review_count": review_count,
        "retrieved_at": retrieved_at,
        "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "raw_byte_size": len(raw_bytes),
    }


def fetch_detail(cat: str, product_no: str, session: requests.Session) -> bytes:
    url = f"{BASE}/product/product_detail.htm?ProductNo={product_no}"
    last: Exception | None = None
    for attempt in range(3):
        try:
            r = session.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 50_000:
                return r.content
            last = RuntimeError(f"HTTP {r.status_code} ({len(r.content)} bytes)")
        except requests.RequestException as e:  # noqa: PERF203
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"상세 수집 실패 {product_no}: {last}")


def load_selection() -> dict[str, list[str]]:
    if not SELECTION_PATH.exists():
        raise SystemExit(f"selection.json 이 없습니다: {SELECTION_PATH}")
    return json.loads(SELECTION_PATH.read_text(encoding="utf-8"))


def run_collect(only: list[str] | None = None, use_cache: bool = False,
                delay: float = 0.35) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    full_selection = load_selection()
    selection = full_selection
    if only:
        selection = {k: v for k, v in selection.items() if k in only}

    raw_doc: dict[str, Any] = {"schema_version": "1.0", "source": "compuzone_public_pages"}
    if RAW_RECORDS_PATH.exists():
        try:
            raw_doc = json.loads(RAW_RECORDS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    raw_records: dict[str, dict[str, Any]] = raw_doc.get("records", {})
    listings: dict[str, list[dict[str, Any]]] = raw_doc.get("listings", {})

    started_at = now_kst()
    if not use_cache:
        session = requests.Session()
        session.headers.update({
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9",
        })
        for cat, pnos in selection.items():
            print(f"[list] {cat} ...", flush=True)
            try:
                listings[cat] = fetch_category_listing(cat, session)
            except Exception as e:  # noqa: BLE001
                print(f"  listing 실패: {e}", flush=True)
            lmap = {x["product_no"]: x for x in listings.get(cat, [])}
            for i, pno in enumerate(pnos, 1):
                try:
                    raw_bytes = fetch_detail(cat, pno, session)
                    rec = parse_detail_html(raw_bytes, cat, pno, now_kst())
                    if pno in lmap:
                        rec["list_rank"] = lmap[pno]["list_rank"]
                        rec["list_name"] = lmap[pno]["list_name"]
                        rec["list_price_text"] = lmap[pno]["list_price_text"]
                    raw_records[pno] = rec
                    print(f"  [{cat} {i}/{len(pnos)}] {pno} {rec['source_title'][:48]}", flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"  [{cat} {i}/{len(pnos)}] {pno} 실패: {e}", flush=True)
                time.sleep(delay)

    raw_doc.update({
        "schema_version": "1.0",
        "source": "compuzone_public_pages",
        "updated_at": now_kst(),
        "listings": listings,
        "records": raw_records,
    })
    RAW_RECORDS_PATH.write_text(json.dumps(raw_doc, ensure_ascii=False, indent=1), encoding="utf-8")

    products = build_products(raw_doc, full_selection)
    PRODUCTS_PATH.write_text(json.dumps(products, ensure_ascii=False, indent=1), encoding="utf-8")

    log = {
        "started_at": started_at,
        "finished_at": now_kst(),
        "mode": "cache" if use_cache else "network",
        "categories": {
            cat: {
                "selected": len(pnos),
                "collected": sum(1 for p in pnos if p in raw_records),
            } for cat, pnos in full_selection.items()
        },
        "total_products": len(products["products"]),
        "missing_field_counts": _missing_counts(products["products"]),
    }
    COLLECTION_LOG_PATH.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    return log


def _missing_counts(items: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for cat in CATEGORY_ORDER:
        rows = [p for p in items if p["category"] == cat]
        if not rows:
            continue
        out[cat] = {}
        for s in SPEC_SCHEMA[cat]:
            k = s["key"]
            out[cat][k] = sum(1 for r in rows if r["specs"].get(k) is None)
    return out


def build_products(raw_doc: dict[str, Any], selection: dict[str, list[str]]) -> dict[str, Any]:
    raw_records: dict[str, dict[str, Any]] = raw_doc.get("records", {})
    items: list[dict[str, Any]] = []
    for cat in CATEGORY_ORDER:
        for pno in selection.get(cat, []):
            rec = raw_records.get(pno)
            if not rec or rec.get("category") != cat:
                continue
            items.append(normalize_record(rec))
    retrieved = [p["source"]["retrieved_at"] for p in items if p["source"].get("retrieved_at")]
    generated_at = max(retrieved) if retrieved else now_kst()
    cat_counts = {c: sum(1 for p in items if p["category"] == c) for c in CATEGORY_ORDER}
    return {
        "schema_version": "1.0",
        "name": "AI Mall",
        "description": (
            "한국 소비자 전자제품(노트북·모니터·공유기·미니PC·키보드·마우스·청소기·충전기·헤드셋·태블릿·USB-C 케이블·USB-C 허브)의 "
            "공개 판매 페이지 실측 가격·스펙·옵션 정규화 카탈로그. 확인 불가 스펙은 null_reason 으로 표기."
        ),
        "generated_at": generated_at,
        "retrieved_at": generated_at,
        "currency": "KRW",
        "vat_included": True,
        "source_note": (
            "출처: 컴퓨존(compuzone.co.kr) 공개 상품 상세 페이지. 가격은 수집 시점의 페이지 표시가(부가세 포함)이며 "
            "쿠폰·카드·회원 조건에 따라 달라질 수 있음. '혜택가'는 조건부 가격으로 판매가와 분리 표기. "
            "가격·재고는 구매 시점에 판매처에서 다시 확인해야 함."
        ),
        "source_retailer": {"id": "compuzone", "name": "컴퓨존", "url": BASE},
        "stats": {
            "total_products": len(items),
            "by_category": cat_counts,
            "with_options": sum(1 for p in items if p["flags"].get("has_options")),
            "with_benefit_price": sum(1 for p in items if p["flags"].get("has_benefit_price")),
            "free_shipping": sum(1 for p in items if p["flags"].get("free_shipping")),
        },
        "products": items,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI Mall MVP 실데이터 수집기")
    ap.add_argument("--from-cache", action="store_true", help="저장된 raw_records.json으로 products.json만 재생성")
    ap.add_argument("--only", nargs="*", help="특정 카테고리만 수집")
    ap.add_argument("--delay", type=float, default=0.35, help="요청 간 대기(초)")
    args = ap.parse_args(argv)
    log = run_collect(only=args.only, use_cache=args.from_cache, delay=args.delay)
    print(json.dumps(log["categories"], ensure_ascii=False, indent=1))
    print("total_products:", log["total_products"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
