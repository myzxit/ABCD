"""전역 설정 저장소 (API 키, 사용자 환경설정)."""
from __future__ import annotations

import json
import threading
from typing import Any

from .paths import config_path

_LOCK = threading.RLock()

DEFAULTS: dict[str, Any] = {
    # 네이버 오픈 API (쇼핑 검색 / 데이터랩)
    "naver_client_id": "",
    "naver_client_secret": "",
    # 네이버 검색광고 API (키워드 조회수)
    "naver_ad_api_key": "",
    "naver_ad_secret_key": "",
    "naver_ad_customer_id": "",
    # 유튜브 데이터 API v3
    "youtube_api_key": "",
    # 회원 서버 (비어 있으면 로컬 DB 인증 사용)
    "auth_server_url": "",
    # 동작 설정
    "request_timeout": 15,
    "request_delay_ms": 350,
    "max_retry": 3,
    "theme": "dark",
    "remember_me": True,
    "auto_login": True,
    "export_open_after_save": True,
    "rank_track_pages": 10,
}


class Config:
    def __init__(self) -> None:
        self._data: dict[str, Any] = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        with _LOCK:
            p = config_path()
            if p.exists():
                try:
                    saved = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(saved, dict):
                        self._data.update(saved)
                except (json.JSONDecodeError, OSError):
                    pass

    def save(self) -> None:
        with _LOCK:
            config_path().write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    def get(self, key: str, default: Any = None) -> Any:
        with _LOCK:
            return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any) -> None:
        with _LOCK:
            self._data[key] = value

    def update(self, values: dict[str, Any]) -> None:
        with _LOCK:
            self._data.update(values)

    def as_dict(self) -> dict[str, Any]:
        with _LOCK:
            return dict(self._data)

    # --- 편의 확인자 -------------------------------------------------
    def has_naver_open_api(self) -> bool:
        return bool(self.get("naver_client_id") and self.get("naver_client_secret"))

    def has_naver_ad_api(self) -> bool:
        return bool(
            self.get("naver_ad_api_key")
            and self.get("naver_ad_secret_key")
            and self.get("naver_ad_customer_id")
        )

    def has_youtube_api(self) -> bool:
        return bool(self.get("youtube_api_key"))


config = Config()
