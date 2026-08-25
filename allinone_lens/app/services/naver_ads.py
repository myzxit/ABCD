"""네이버 검색광고 API - 키워드 검색량/경쟁도 조회."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any

from ..config import config
from ..core.http import ApiError, get_json

BASE_URL = "https://api.searchad.naver.com"
KEYWORD_TOOL = "/keywordstool"


def _signature(timestamp: str, method: str, uri: str, secret: str) -> str:
    message = f"{timestamp}.{method}.{uri}"
    digest = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _headers(method: str, uri: str) -> dict[str, str]:
    api_key = config.get("naver_ad_api_key")
    secret = config.get("naver_ad_secret_key")
    customer = config.get("naver_ad_customer_id")
    if not (api_key and secret and customer):
        raise ApiError(
            "네이버 검색광고 API 키가 설정되지 않았습니다. [설정] 탭에서 등록하세요."
        )
    ts = str(int(time.time() * 1000))
    return {
        "X-Timestamp": ts,
        "X-API-KEY": api_key,
        "X-Customer": str(customer),
        "X-Signature": _signature(ts, method, uri, secret),
        "Content-Type": "application/json; charset=UTF-8",
    }


def _to_int(value: Any) -> int:
    """'< 10' 같은 값도 숫자로 변환."""
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).replace("<", "").replace(",", "").strip()
    try:
        return int(float(text))
    except ValueError:
        return 0


COMP_LABEL = {"높음": "높음", "중간": "중간", "낮음": "낮음"}


def keyword_stats(keywords: list[str], include_related: bool = True) -> list[dict[str, Any]]:
    """키워드별 월간 검색수/클릭수/경쟁정도 조회.

    keywords: 최대 5개씩 나눠서 호출된다.
    """
    cleaned = [k.strip().replace(" ", "") for k in keywords if k.strip()]
    if not cleaned:
        return []

    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i in range(0, len(cleaned), 5):
        chunk = cleaned[i : i + 5]
        data = get_json(
            BASE_URL + KEYWORD_TOOL,
            headers=_headers("GET", KEYWORD_TOOL),
            params={"hintKeywords": ",".join(chunk), "showDetail": "1"},
        )
        for item in data.get("keywordList", []):
            kw = item.get("relKeyword", "")
            if not kw or kw in seen:
                continue
            if not include_related and kw not in chunk:
                continue
            seen.add(kw)
            pc = _to_int(item.get("monthlyPcQcCnt"))
            mo = _to_int(item.get("monthlyMobileQcCnt"))
            results.append(
                {
                    "키워드": kw,
                    "PC검색량": pc,
                    "모바일검색량": mo,
                    "총검색량": pc + mo,
                    "PC클릭수": round(float(item.get("monthlyAvePcClkCnt") or 0), 1),
                    "모바일클릭수": round(float(item.get("monthlyAveMobileClkCnt") or 0), 1),
                    "PC클릭률": round(float(item.get("monthlyAvePcCtr") or 0), 2),
                    "모바일클릭률": round(float(item.get("monthlyAveMobileCtr") or 0), 2),
                    "경쟁정도": item.get("compIdx", "-"),
                    "월평균노출광고수": _to_int(item.get("plAvgDepth")),
                    "씨드키워드": kw in chunk,
                }
            )
    results.sort(key=lambda r: r["총검색량"], reverse=True)
    return results


def is_available() -> bool:
    return config.has_naver_ad_api()
