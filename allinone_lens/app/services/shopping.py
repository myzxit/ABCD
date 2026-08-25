"""쇼핑렌즈 - 네이버 쇼핑 상품/키워드 분석 백엔드."""
from __future__ import annotations

import html
import re
import statistics
from datetime import date, datetime, timedelta
from typing import Any, Callable

from ..config import config
from ..core.http import ApiError, get_json, post_json
from . import naver_ads

SHOP_API = "https://openapi.naver.com/v1/search/shop.json"
DATALAB_SHOPPING = "https://openapi.naver.com/v1/datalab/shopping/categories"
DATALAB_SEARCH = "https://openapi.naver.com/v1/datalab/search"

MAX_DISPLAY = 100
MAX_START = 1000  # 네이버 쇼핑 API 는 1000번째 결과까지만 제공


def _headers() -> dict[str, str]:
    cid = config.get("naver_client_id")
    secret = config.get("naver_client_secret")
    if not (cid and secret):
        raise ApiError("네이버 오픈API 키가 설정되지 않았습니다. [설정] 탭에서 등록하세요.")
    return {
        "X-Naver-Client-Id": cid,
        "X-Naver-Client-Secret": secret,
        "Content-Type": "application/json",
    }


def strip_tags(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


# ----------------------------------------------------------------------
# 상품 검색
# ----------------------------------------------------------------------
def search_products(
    keyword: str,
    *,
    pages: int = 1,
    sort: str = "sim",
    filter_type: str = "",
    exclude: str = "",
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """키워드로 상품을 검색해 순위와 함께 반환.

    sort: sim(정확도) | date(날짜) | asc(가격오름) | dsc(가격내림)
    filter_type: '' | naverpay
    exclude: 'used:rental:cbshop' 형태
    """
    keyword = (keyword or "").strip()
    if not keyword:
        raise ApiError("키워드를 입력하세요.")

    rows: list[dict[str, Any]] = []
    total = 0
    for page in range(pages):
        if is_cancelled and is_cancelled():
            break
        start = page * MAX_DISPLAY + 1
        if start > MAX_START:
            break
        params: dict[str, Any] = {
            "query": keyword,
            "display": MAX_DISPLAY,
            "start": start,
            "sort": sort,
        }
        if filter_type:
            params["filter"] = filter_type
        if exclude:
            params["exclude"] = exclude

        data = get_json(SHOP_API, headers=_headers(), params=params)
        total = data.get("total", 0)
        items = data.get("items", [])
        if not items:
            break
        for offset, item in enumerate(items):
            rank = start + offset
            rows.append(_product_row(rank, item))
        if progress:
            progress(int((page + 1) / max(1, pages) * 100), f"{len(rows)}개 수집")
        if len(items) < MAX_DISPLAY:
            break

    for row in rows:
        row["전체상품수"] = total
    return rows


def _product_row(rank: int, item: dict[str, Any]) -> dict[str, Any]:
    title = strip_tags(item.get("title", ""))
    price = int(item.get("lprice") or 0)
    return {
        "순위": rank,
        "페이지": (rank - 1) // 40 + 1,
        "상품명": title,
        "가격": price,
        "최고가": int(item.get("hprice") or 0),
        "쇼핑몰": item.get("mallName", ""),
        "브랜드": item.get("brand", ""),
        "제조사": item.get("maker", ""),
        "상품타입": _product_type(item.get("productType")),
        "카테고리": " > ".join(
            [c for c in (
                item.get("category1"), item.get("category2"),
                item.get("category3"), item.get("category4"),
            ) if c]
        ),
        "상품ID": item.get("productId", ""),
        "링크": item.get("link", ""),
        "이미지": item.get("image", ""),
        "제목길이": len(title),
        "키워드수": len(title.split()),
    }


PRODUCT_TYPES = {
    "1": "일반(가격비교 매칭)",
    "2": "일반(가격비교 비매칭)",
    "3": "일반(가격비교 매칭 상품)",
    "4": "중고(매칭)",
    "5": "중고(비매칭)",
    "6": "중고(매칭 상품)",
    "7": "단종(매칭)",
    "8": "단종(비매칭)",
    "9": "단종(매칭 상품)",
    "10": "판매예정(매칭)",
    "11": "판매예정(비매칭)",
    "12": "판매예정(매칭 상품)",
}


def _product_type(value: Any) -> str:
    return PRODUCT_TYPES.get(str(value), str(value or "-"))


# ----------------------------------------------------------------------
# 키워드 분석 (검색량 + 상품수 = 경쟁강도)
# ----------------------------------------------------------------------
def analyze_keywords(
    keywords: list[str],
    *,
    include_related: bool = True,
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """키워드별 검색량·상품수·경쟁강도·시장규모 분석."""
    stats = naver_ads.keyword_stats(keywords, include_related=include_related)
    if not stats:
        raise ApiError("검색량 데이터를 가져오지 못했습니다.")

    rows: list[dict[str, Any]] = []
    for idx, stat in enumerate(stats):
        if is_cancelled and is_cancelled():
            break
        kw = stat["키워드"]
        try:
            data = get_json(
                SHOP_API,
                headers=_headers(),
                params={"query": kw, "display": 40, "start": 1, "sort": "sim"},
            )
        except ApiError:
            data = {"total": 0, "items": []}

        total = int(data.get("total") or 0)
        items = data.get("items", [])
        prices = [int(i.get("lprice") or 0) for i in items if int(i.get("lprice") or 0) > 0]
        search = stat["총검색량"]
        competition = round(total / search, 2) if search else 0.0
        avg_price = int(statistics.median(prices)) if prices else 0

        rows.append(
            {
                "키워드": kw,
                "총검색량": search,
                "PC검색량": stat["PC검색량"],
                "모바일검색량": stat["모바일검색량"],
                "상품수": total,
                "경쟁강도": competition,
                "경쟁등급": grade_competition(competition),
                "광고경쟁": stat["경쟁정도"],
                "평균가(중앙값)": avg_price,
                "최저가": min(prices) if prices else 0,
                "최고가": max(prices) if prices else 0,
                "예상시장규모": search * avg_price // 100,  # 검색 대비 추정 거래액
                "클릭률(모바일)": stat["모바일클릭률"],
                "씨드": "O" if stat.get("씨드키워드") else "",
            }
        )
        if progress:
            progress(int((idx + 1) / len(stats) * 100), f"{kw} 분석 완료")

    rows.sort(key=lambda r: r["총검색량"], reverse=True)
    return rows


def grade_competition(value: float) -> str:
    """경쟁강도 등급 (낮을수록 진입 유리)."""
    if value <= 0:
        return "-"
    if value < 0.5:
        return "S (매우좋음)"
    if value < 1:
        return "A (좋음)"
    if value < 3:
        return "B (보통)"
    if value < 10:
        return "C (나쁨)"
    return "D (매우나쁨)"


# ----------------------------------------------------------------------
# 순위 추적
# ----------------------------------------------------------------------
def find_rank(
    keyword: str,
    *,
    product_id: str = "",
    mall_name: str = "",
    title_contains: str = "",
    max_pages: int = 10,
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any] | None:
    """특정 상품의 키워드 노출 순위를 찾는다."""
    for page in range(max_pages):
        if is_cancelled and is_cancelled():
            break
        start = page * MAX_DISPLAY + 1
        if start > MAX_START:
            break
        data = get_json(
            SHOP_API,
            headers=_headers(),
            params={"query": keyword, "display": MAX_DISPLAY, "start": start, "sort": "sim"},
        )
        items = data.get("items", [])
        for offset, item in enumerate(items):
            rank = start + offset
            if product_id and str(item.get("productId")) == str(product_id):
                return _product_row(rank, item)
            if mall_name and item.get("mallName", "") == mall_name:
                return _product_row(rank, item)
            if title_contains and title_contains in strip_tags(item.get("title", "")):
                return _product_row(rank, item)
        if progress:
            progress(int((page + 1) / max_pages * 100), f"{start + len(items) - 1}위까지 확인")
        if len(items) < MAX_DISPLAY:
            break
    return None


# ----------------------------------------------------------------------
# 데이터랩 트렌드
# ----------------------------------------------------------------------
def search_trend(
    keywords: list[str],
    *,
    months: int = 12,
    time_unit: str = "month",
    device: str = "",
    gender: str = "",
    ages: list[str] | None = None,
) -> dict[str, Any]:
    """네이버 데이터랩 검색어 트렌드."""
    groups = [
        {"groupName": kw.strip(), "keywords": [kw.strip()]}
        for kw in keywords[:5]
        if kw.strip()
    ]
    if not groups:
        raise ApiError("키워드를 입력하세요.")

    end = date.today()
    start = end - timedelta(days=30 * months)
    body: dict[str, Any] = {
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "timeUnit": time_unit,
        "keywordGroups": groups,
    }
    if device:
        body["device"] = device
    if gender:
        body["gender"] = gender
    if ages:
        body["ages"] = ages
    return post_json(DATALAB_SEARCH, headers=_headers(), json_body=body)


def category_trend(
    category_pairs: list[tuple[str, str]],
    *,
    months: int = 12,
    time_unit: str = "month",
) -> dict[str, Any]:
    """쇼핑인사이트 분야별 트렌드. category_pairs: [(이름, 카테고리코드)]"""
    if not category_pairs:
        raise ApiError("카테고리를 선택하세요.")
    end = date.today()
    start = end - timedelta(days=30 * months)
    body = {
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "timeUnit": time_unit,
        "category": [
            {"name": name, "param": [code]} for name, code in category_pairs[:3]
        ],
    }
    return post_json(DATALAB_SHOPPING, headers=_headers(), json_body=body)


# ----------------------------------------------------------------------
# 요약 통계
# ----------------------------------------------------------------------
def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {}
    prices = [r["가격"] for r in rows if r["가격"] > 0]
    malls: dict[str, int] = {}
    brands: dict[str, int] = {}
    for r in rows:
        if r["쇼핑몰"]:
            malls[r["쇼핑몰"]] = malls.get(r["쇼핑몰"], 0) + 1
        if r["브랜드"]:
            brands[r["브랜드"]] = brands.get(r["브랜드"], 0) + 1
    top_malls = sorted(malls.items(), key=lambda x: x[1], reverse=True)[:5]
    top_brands = sorted(brands.items(), key=lambda x: x[1], reverse=True)[:5]
    return {
        "수집상품수": len(rows),
        "전체상품수": rows[0].get("전체상품수", 0),
        "최저가": min(prices) if prices else 0,
        "최고가": max(prices) if prices else 0,
        "평균가": int(statistics.mean(prices)) if prices else 0,
        "중앙값": int(statistics.median(prices)) if prices else 0,
        "평균제목길이": round(statistics.mean([r["제목길이"] for r in rows]), 1),
        "상위몰": top_malls,
        "상위브랜드": top_brands,
    }


def title_keyword_frequency(rows: list[dict[str, Any]], top_n: int = 40) -> list[tuple[str, int]]:
    """상위 노출 상품명에서 자주 쓰인 키워드 추출."""
    stop = {"무료배송", "정품", "당일발송", "본품", "세트", "개", "1+1", "무료", "택배"}
    freq: dict[str, int] = {}
    for row in rows:
        for token in re.split(r"[\s/,\[\]()]+", row["상품명"]):
            token = token.strip()
            if len(token) < 2 or token in stop or token.isdigit():
                continue
            freq[token] = freq.get(token, 0) + 1
    return sorted(freq.items(), key=lambda x: x[1], reverse=True)[:top_n]


def parse_trend_result(data: dict[str, Any]) -> list[dict[str, Any]]:
    """데이터랩 응답을 표 형태로 변환."""
    rows: list[dict[str, Any]] = []
    for group in data.get("results", []):
        name = group.get("title") or group.get("name", "")
        for point in group.get("data", []):
            rows.append(
                {
                    "구분": name,
                    "기간": point.get("period", ""),
                    "상대지수": round(float(point.get("ratio") or 0), 2),
                }
            )
    return rows


def now_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
