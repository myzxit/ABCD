"""공통 HTTP 클라이언트 (재시도 + 요청 간격 제어)."""
from __future__ import annotations

import threading
import time
from typing import Any

import requests

from ..config import config

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)

_LOCK = threading.Lock()
_last_call = 0.0


class ApiError(Exception):
    """외부 API 호출 실패."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def _throttle() -> None:
    """API 차단 방지를 위한 최소 요청 간격."""
    global _last_call
    delay = max(0, int(config.get("request_delay_ms", 350))) / 1000
    with _LOCK:
        elapsed = time.monotonic() - _last_call
        if elapsed < delay:
            time.sleep(delay - elapsed)
        _last_call = time.monotonic()


def request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    timeout: int | None = None,
) -> Any:
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    timeout = timeout or int(config.get("request_timeout", 15))
    retries = max(1, int(config.get("max_retry", 3)))

    last_exc: Exception | None = None
    for attempt in range(retries):
        _throttle()
        try:
            resp = requests.request(
                method, url, headers=hdrs, params=params, json=json_body, timeout=timeout
            )
        except requests.RequestException as exc:
            last_exc = ApiError(f"네트워크 오류: {exc}")
            time.sleep(1.5 * (attempt + 1))
            continue

        if resp.status_code == 429:
            time.sleep(2.0 * (attempt + 1))
            last_exc = ApiError("요청이 너무 많습니다. 잠시 후 다시 시도하세요.", 429)
            continue
        if 500 <= resp.status_code < 600:
            last_exc = ApiError(f"서버 오류({resp.status_code})", resp.status_code)
            time.sleep(1.5 * (attempt + 1))
            continue
        if resp.status_code >= 400:
            raise ApiError(_error_message(resp), resp.status_code)
        try:
            return resp.json()
        except ValueError as exc:
            raise ApiError("응답을 해석할 수 없습니다.") from exc

    raise last_exc or ApiError("알 수 없는 오류")


def get_json(url: str, **kwargs: Any) -> Any:
    return request_json("GET", url, **kwargs)


def post_json(url: str, **kwargs: Any) -> Any:
    return request_json("POST", url, **kwargs)


def get_bytes(url: str, timeout: int | None = None) -> bytes:
    _throttle()
    resp = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=timeout or int(config.get("request_timeout", 15)),
    )
    if resp.status_code >= 400:
        raise ApiError(f"다운로드 실패({resp.status_code})", resp.status_code)
    return resp.content


def _error_message(resp: requests.Response) -> str:
    status = resp.status_code
    try:
        data = resp.json()
    except ValueError:
        data = {}
    if isinstance(data, dict):
        err = data.get("error")
        nested = err.get("message") if isinstance(err, dict) else err
        detail = data.get("errorMessage") or data.get("message") or nested
        if detail:
            return f"{detail} ({status})"
    if status in (401, 403):
        return f"API 인증에 실패했습니다. 설정에서 API 키를 확인하세요. ({status})"
    if status == 404:
        return "요청한 자원을 찾을 수 없습니다. (404)"
    return f"요청 실패 ({status})"
