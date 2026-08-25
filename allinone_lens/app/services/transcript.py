"""튜브렌즈 - 유튜브 자막(대본) 추출 및 일괄 수집.

`youtube-transcript-api` 가 설치되어 있으면 그것을 사용하고,
없으면 공개 timedtext 엔드포인트로 폴백한다.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from ..core.http import ApiError, get_bytes
from . import youtube

PREFERRED_LANGS = ["ko", "ko-KR", "en", "en-US"]


class TranscriptError(ApiError):
    """자막을 가져오지 못했을 때."""


def _via_library(video_id: str, languages: list[str]) -> list[dict[str, Any]] | None:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return None
    try:
        raw = YouTubeTranscriptApi.get_transcript(video_id, languages=languages)
    except Exception as exc:  # noqa: BLE001 - 라이브러리 예외 종류가 다양함
        raise TranscriptError(f"자막을 가져오지 못했습니다: {exc}") from exc
    return [
        {
            "시작": _fmt(item.get("start", 0)),
            "초": round(float(item.get("start", 0)), 1),
            "길이": round(float(item.get("duration", 0)), 1),
            "내용": (item.get("text") or "").replace("\n", " ").strip(),
        }
        for item in raw
    ]


def _via_timedtext(video_id: str, languages: list[str]) -> list[dict[str, Any]]:
    """라이브러리가 없을 때의 폴백 (자동 생성 자막은 제한될 수 있음)."""
    last_error = ""
    for lang in languages:
        url = f"https://www.youtube.com/api/timedtext?lang={lang}&v={video_id}"
        try:
            body = get_bytes(url).decode("utf-8", errors="ignore")
        except ApiError as exc:
            last_error = str(exc)
            continue
        if not body.strip():
            continue
        rows = []
        for m in re.finditer(
            r'<text start="([\d.]+)"(?: dur="([\d.]+)")?[^>]*>(.*?)</text>', body, re.S
        ):
            start = float(m.group(1))
            rows.append(
                {
                    "시작": _fmt(start),
                    "초": round(start, 1),
                    "길이": round(float(m.group(2) or 0), 1),
                    "내용": _unescape(m.group(3)),
                }
            )
        if rows:
            return rows
    raise TranscriptError(
        "자막을 찾을 수 없습니다. 자동 생성 자막까지 받으려면 "
        "`pip install youtube-transcript-api` 를 설치하세요. " + last_error
    )


def fetch_transcript(video_id: str, languages: list[str] | None = None) -> list[dict[str, Any]]:
    """영상 하나의 자막을 구간별로 반환."""
    vid = youtube.extract_video_id(video_id) or video_id
    if not vid:
        raise TranscriptError("올바른 영상 ID가 아닙니다.")
    langs = languages or PREFERRED_LANGS
    rows = _via_library(vid, langs)
    if rows is not None:
        return rows
    return _via_timedtext(vid, langs)


def transcript_text(video_id: str, languages: list[str] | None = None) -> str:
    """자막 전체를 하나의 글(대본)로 반환."""
    return " ".join(r["내용"] for r in fetch_transcript(video_id, languages) if r["내용"])


def fetch_many(
    videos: list[dict[str, Any]],
    *,
    languages: list[str] | None = None,
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """여러 영상의 자막을 한 번에 수집 (자막 일괄수집)."""
    rows: list[dict[str, Any]] = []
    for idx, video in enumerate(videos):
        if is_cancelled and is_cancelled():
            break
        vid = video.get("영상ID", "")
        try:
            text = transcript_text(vid, languages)
            status = "성공"
        except (TranscriptError, ApiError) as exc:
            text = ""
            status = str(exc)[:60]
        rows.append(
            {
                "제목": video.get("제목", ""),
                "채널명": video.get("채널명", ""),
                "조회수": video.get("조회수", 0),
                "상태": status,
                "글자수": len(text),
                "대본": text,
                "링크": video.get("링크", ""),
            }
        )
        if progress:
            progress(int((idx + 1) / len(videos) * 100), f"{idx + 1}/{len(videos)} 자막 수집")
    return rows


def keyword_frequency(text: str, top_n: int = 40) -> list[tuple[str, int]]:
    """자막에서 핵심 키워드 빈도 추출."""
    stop = {
        "그리고", "그래서", "하지만", "이런", "저런", "그런", "정말", "진짜", "우리",
        "너무", "그냥", "지금", "여기", "there", "this", "that", "with", "have",
        "것을", "것이", "합니다", "있습니다", "때문에", "하는", "해서",
    }
    freq: dict[str, int] = {}
    for token in re.split(r"[^\w가-힣]+", text or ""):
        token = token.strip().lower()
        if len(token) < 2 or token in stop or token.isdigit():
            continue
        freq[token] = freq.get(token, 0) + 1
    return sorted(freq.items(), key=lambda x: x[1], reverse=True)[:top_n]


def _fmt(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _unescape(text: str) -> str:
    import html

    return html.unescape(html.unescape(re.sub(r"<[^>]+>", "", text))).replace("\n", " ").strip()
