"""튜브렌즈 - 유튜브 영상/채널 분석 백엔드 (YouTube Data API v3)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from ..config import config
from ..core.http import ApiError, get_bytes, get_json

API = "https://www.googleapis.com/youtube/v3"

PERIODS = {
    "전체": None,
    "최근 1일": 1,
    "최근 7일": 7,
    "최근 30일": 30,
    "최근 90일": 90,
    "최근 1년": 365,
}
ORDERS = {
    "관련도": "relevance",
    "조회수": "viewCount",
    "최신순": "date",
    "평점": "rating",
}
DURATIONS = {"전체": "any", "쇼츠(4분 미만)": "short", "중간(4~20분)": "medium", "롱폼(20분 초과)": "long"}


def _key() -> str:
    key = config.get("youtube_api_key")
    if not key:
        raise ApiError("유튜브 API 키가 설정되지 않았습니다. [설정] 탭에서 등록하세요.")
    return key


def _get(path: str, params: dict[str, Any]) -> dict[str, Any]:
    params = dict(params)
    params["key"] = _key()
    return get_json(f"{API}/{path}", params=params)


# ----------------------------------------------------------------------
# 영상 검색 + 분석
# ----------------------------------------------------------------------
def search_videos(
    query: str,
    *,
    max_results: int = 50,
    period: str = "전체",
    order: str = "관련도",
    duration: str = "전체",
    region: str = "KR",
    language: str = "ko",
    channel_id: str = "",
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """키워드로 영상을 검색하고 상세 통계까지 붙여서 반환."""
    query = (query or "").strip()
    if not query and not channel_id:
        raise ApiError("검색어 또는 채널을 입력하세요.")

    params: dict[str, Any] = {
        "part": "snippet",
        "type": "video",
        "maxResults": 50,
        "order": ORDERS.get(order, "relevance"),
        "regionCode": region,
        "relevanceLanguage": language,
    }
    if query:
        params["q"] = query
    if channel_id:
        params["channelId"] = channel_id
    if DURATIONS.get(duration, "any") != "any":
        params["videoDuration"] = DURATIONS[duration]
    days = PERIODS.get(period)
    if days:
        after = datetime.now(timezone.utc) - timedelta(days=days)
        params["publishedAfter"] = after.strftime("%Y-%m-%dT%H:%M:%SZ")

    video_ids: list[str] = []
    token: str | None = None
    while len(video_ids) < max_results:
        if is_cancelled and is_cancelled():
            break
        if token:
            params["pageToken"] = token
        data = _get("search", params)
        for item in data.get("items", []):
            vid = (item.get("id") or {}).get("videoId")
            if vid:
                video_ids.append(vid)
        token = data.get("nextPageToken")
        if progress:
            progress(int(min(60, len(video_ids) / max(1, max_results) * 60)), f"{len(video_ids)}개 검색")
        if not token:
            break

    video_ids = video_ids[:max_results]
    if not video_ids:
        return []

    videos = fetch_video_details(video_ids, is_cancelled=is_cancelled)
    if progress:
        progress(80, "채널 정보 조회 중")
    channel_ids = list({v["채널ID"] for v in videos if v["채널ID"]})
    channels = {c["채널ID"]: c for c in fetch_channels(channel_ids)}

    for v in videos:
        ch = channels.get(v["채널ID"], {})
        subs = ch.get("구독자수", 0)
        v["구독자수"] = subs
        v["채널영상수"] = ch.get("영상수", 0)
        v["기여도"] = round(v["조회수"] / subs, 2) if subs else 0.0
        v["성과지수"] = performance_index(v)
    if progress:
        progress(100, "완료")
    return videos


def fetch_video_details(
    video_ids: list[str], is_cancelled: Callable[[], bool] | None = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(0, len(video_ids), 50):
        if is_cancelled and is_cancelled():
            break
        chunk = video_ids[i : i + 50]
        data = _get(
            "videos",
            {"part": "snippet,statistics,contentDetails,status", "id": ",".join(chunk)},
        )
        for item in data.get("items", []):
            rows.append(_video_row(item))
    return rows


def _video_row(item: dict[str, Any]) -> dict[str, Any]:
    sn = item.get("snippet", {})
    st = item.get("statistics", {})
    cd = item.get("contentDetails", {})
    published = sn.get("publishedAt", "")
    views = int(st.get("viewCount") or 0)
    likes = int(st.get("likeCount") or 0)
    comments = int(st.get("commentCount") or 0)
    seconds = parse_duration(cd.get("duration", ""))
    days = days_since(published)
    return {
        "제목": sn.get("title", ""),
        "채널명": sn.get("channelTitle", ""),
        "채널ID": sn.get("channelId", ""),
        "조회수": views,
        "좋아요": likes,
        "댓글수": comments,
        "참여율(%)": round((likes + comments) / views * 100, 2) if views else 0.0,
        "일평균조회수": int(views / days) if days else views,
        "게시일": published[:10],
        "경과일": days,
        "길이": format_duration(seconds),
        "길이(초)": seconds,
        "형식": "쇼츠" if seconds and seconds <= 60 else "롱폼",
        "태그": ", ".join(sn.get("tags", []) or []),
        "태그수": len(sn.get("tags", []) or []),
        "설명": (sn.get("description", "") or "")[:500],
        "영상ID": item.get("id", ""),
        "링크": f"https://www.youtube.com/watch?v={item.get('id', '')}",
        "썸네일": _thumb(sn.get("thumbnails", {})),
        "카테고리ID": sn.get("categoryId", ""),
        "제목길이": len(sn.get("title", "")),
    }


def _thumb(thumbnails: dict[str, Any]) -> str:
    for size in ("maxres", "standard", "high", "medium", "default"):
        if size in thumbnails:
            return thumbnails[size].get("url", "")
    return ""


def performance_index(video: dict[str, Any]) -> float:
    """구독자 대비 조회수 + 참여율 + 최신성 가중 점수 (떡상 지수)."""
    subs = video.get("구독자수", 0) or 0
    views = video.get("조회수", 0)
    ratio = (views / subs) if subs else 0
    engagement = video.get("참여율(%)", 0)
    days = max(1, video.get("경과일", 1))
    recency = min(2.0, 30 / days)
    return round(ratio * 50 + engagement * 5 + recency * 10, 1)


# ----------------------------------------------------------------------
# 채널 분석
# ----------------------------------------------------------------------
def fetch_channels(channel_ids: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(0, len(channel_ids), 50):
        chunk = channel_ids[i : i + 50]
        if not chunk:
            continue
        data = _get(
            "channels",
            {"part": "snippet,statistics,contentDetails,brandingSettings", "id": ",".join(chunk)},
        )
        for item in data.get("items", []):
            rows.append(_channel_row(item))
    return rows


def _channel_row(item: dict[str, Any]) -> dict[str, Any]:
    sn = item.get("snippet", {})
    st = item.get("statistics", {})
    subs = int(st.get("subscriberCount") or 0)
    views = int(st.get("viewCount") or 0)
    videos = int(st.get("videoCount") or 0)
    published = sn.get("publishedAt", "")
    days = days_since(published)
    return {
        "채널명": sn.get("title", ""),
        "채널ID": item.get("id", ""),
        "구독자수": subs,
        "총조회수": views,
        "영상수": videos,
        "영상당평균조회수": int(views / videos) if videos else 0,
        "개설일": published[:10],
        "운영일수": days,
        "일평균조회수": int(views / days) if days else 0,
        "월평균업로드": round(videos / (days / 30), 1) if days else 0,
        "국가": sn.get("country", "-"),
        "설명": (sn.get("description", "") or "")[:500],
        "썸네일": _thumb(sn.get("thumbnails", {})),
        "업로드재생목록": (item.get("contentDetails", {}).get("relatedPlaylists", {}) or {}).get(
            "uploads", ""
        ),
        "링크": f"https://www.youtube.com/channel/{item.get('id', '')}",
    }


def search_channels(query: str, max_results: int = 25) -> list[dict[str, Any]]:
    data = _get(
        "search",
        {"part": "snippet", "type": "channel", "q": query, "maxResults": min(50, max_results)},
    )
    ids = [(i.get("id") or {}).get("channelId") for i in data.get("items", [])]
    return fetch_channels([i for i in ids if i])


def channel_videos(
    channel_id: str,
    *,
    max_results: int = 50,
    progress: Callable[[int, str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """채널의 최신 업로드 영상 목록 + 통계."""
    channels = fetch_channels([channel_id])
    if not channels:
        raise ApiError("채널을 찾을 수 없습니다.")
    playlist = channels[0]["업로드재생목록"]
    if not playlist:
        return []

    ids: list[str] = []
    token: str | None = None
    while len(ids) < max_results:
        if is_cancelled and is_cancelled():
            break
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
        if token:
            params["pageToken"] = token
        data = _get("playlistItems", params)
        for item in data.get("items", []):
            vid = (item.get("contentDetails") or {}).get("videoId")
            if vid:
                ids.append(vid)
        token = data.get("nextPageToken")
        if progress:
            progress(int(min(70, len(ids) / max(1, max_results) * 70)), f"{len(ids)}개 수집")
        if not token:
            break

    videos = fetch_video_details(ids[:max_results], is_cancelled=is_cancelled)
    subs = channels[0]["구독자수"]
    for v in videos:
        v["구독자수"] = subs
        v["채널영상수"] = channels[0]["영상수"]
        v["기여도"] = round(v["조회수"] / subs, 2) if subs else 0.0
        v["성과지수"] = performance_index(v)
    if progress:
        progress(100, "완료")
    return videos


# ----------------------------------------------------------------------
# 부가 기능
# ----------------------------------------------------------------------
def video_comments(video_id: str, max_results: int = 100) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    token: str | None = None
    while len(rows) < max_results:
        params: dict[str, Any] = {
            "part": "snippet",
            "videoId": video_id,
            "maxResults": 100,
            "order": "relevance",
            "textFormat": "plainText",
        }
        if token:
            params["pageToken"] = token
        data = _get("commentThreads", params)
        for item in data.get("items", []):
            sn = (item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {}))
            rows.append(
                {
                    "작성자": sn.get("authorDisplayName", ""),
                    "내용": sn.get("textDisplay", ""),
                    "좋아요": int(sn.get("likeCount") or 0),
                    "작성일": (sn.get("publishedAt", "") or "")[:10],
                    "답글수": int(item.get("snippet", {}).get("totalReplyCount") or 0),
                }
            )
        token = data.get("nextPageToken")
        if not token:
            break
    return rows[:max_results]


def trending_videos(region: str = "KR", category_id: str = "", max_results: int = 50) -> list[dict[str, Any]]:
    """인기 급상승 동영상."""
    params: dict[str, Any] = {
        "part": "snippet,statistics,contentDetails,status",
        "chart": "mostPopular",
        "regionCode": region,
        "maxResults": min(50, max_results),
    }
    if category_id:
        params["videoCategoryId"] = category_id
    data = _get("videos", params)
    rows = [_video_row(item) for item in data.get("items", [])]
    channels = {c["채널ID"]: c for c in fetch_channels(list({r["채널ID"] for r in rows}))}
    for r in rows:
        ch = channels.get(r["채널ID"], {})
        r["구독자수"] = ch.get("구독자수", 0)
        r["채널영상수"] = ch.get("영상수", 0)
        r["기여도"] = round(r["조회수"] / r["구독자수"], 2) if r["구독자수"] else 0.0
        r["성과지수"] = performance_index(r)
    return rows


def filter_breakout(
    videos: list[dict[str, Any]],
    *,
    min_contribution: float = 3.0,
    max_subscribers: int = 100_000,
    max_days: int = 0,
) -> list[dict[str, Any]]:
    """떡상·히든 영상 발굴.

    구독자 수는 적은데 조회수가 구독자 대비 몇 배 이상 나온 영상을 골라낸다.
    min_contribution: 기여도(조회수/구독자) 하한
    max_subscribers: 구독자 상한 (0 이면 제한 없음)
    max_days: 게시 경과일 상한 (0 이면 제한 없음)
    """
    out = []
    for v in videos:
        if v.get("기여도", 0) < min_contribution:
            continue
        if max_subscribers and v.get("구독자수", 0) > max_subscribers:
            continue
        if max_days and v.get("경과일", 0) > max_days:
            continue
        out.append(v)
    out.sort(key=lambda v: v.get("기여도", 0), reverse=True)
    return out


def extract_tags(videos: list[dict[str, Any]], top_n: int = 50) -> list[tuple[str, int]]:
    freq: dict[str, int] = {}
    for v in videos:
        for tag in (v.get("태그", "") or "").split(","):
            tag = tag.strip()
            if len(tag) >= 2:
                freq[tag] = freq.get(tag, 0) + 1
    return sorted(freq.items(), key=lambda x: x[1], reverse=True)[:top_n]


def title_keywords(videos: list[dict[str, Any]], top_n: int = 40) -> list[tuple[str, int]]:
    stop = {"영상", "구독", "좋아요", "the", "and", "for", "with", "vs"}
    freq: dict[str, int] = {}
    for v in videos:
        for token in re.split(r"[\s/,\[\]()|#\-_!?~.]+", v.get("제목", "")):
            token = token.strip().lower()
            if len(token) < 2 or token in stop or token.isdigit():
                continue
            freq[token] = freq.get(token, 0) + 1
    return sorted(freq.items(), key=lambda x: x[1], reverse=True)[:top_n]


def download_thumbnail(video: dict[str, Any], dest_dir) -> str:
    """썸네일 이미지 저장."""
    from pathlib import Path

    url = video.get("썸네일") or ""
    if not url:
        raise ApiError("썸네일 주소가 없습니다.")
    data = get_bytes(url)
    safe = re.sub(r'[\\/:*?"<>|]+', "_", video.get("제목", "thumb"))[:60]
    path = Path(dest_dir) / f"{safe}_{video.get('영상ID', '')}.jpg"
    path.write_bytes(data)
    return str(path)


def summarize(videos: list[dict[str, Any]]) -> dict[str, Any]:
    if not videos:
        return {}
    views = [v["조회수"] for v in videos]
    return {
        "영상수": len(videos),
        "총조회수": sum(views),
        "평균조회수": int(sum(views) / len(views)),
        "최고조회수": max(views),
        "평균참여율(%)": round(sum(v["참여율(%)"] for v in videos) / len(videos), 2),
        "쇼츠비율(%)": round(
            sum(1 for v in videos if v["형식"] == "쇼츠") / len(videos) * 100, 1
        ),
        "평균제목길이": round(sum(v["제목길이"] for v in videos) / len(videos), 1),
    }


# ----------------------------------------------------------------------
# 유틸
# ----------------------------------------------------------------------
_DUR_RE = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def parse_duration(iso: str) -> int:
    m = _DUR_RE.match(iso or "")
    if not m:
        return 0
    days, hours, minutes, seconds = (int(g or 0) for g in m.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def format_duration(seconds: int) -> str:
    if not seconds:
        return "-"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def days_since(iso_datetime: str) -> int:
    if not iso_datetime:
        return 0
    try:
        dt = datetime.fromisoformat(iso_datetime.replace("Z", "+00:00"))
    except ValueError:
        return 0
    return max(1, (datetime.now(timezone.utc) - dt).days)


def extract_video_id(url_or_id: str) -> str:
    text = (url_or_id or "").strip()
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", text)
    if m:
        return m.group(1)
    return text if re.fullmatch(r"[A-Za-z0-9_-]{11}", text) else ""


def extract_channel_id(url_or_id: str) -> str:
    text = (url_or_id or "").strip()
    m = re.search(r"channel/(UC[A-Za-z0-9_-]{22})", text)
    if m:
        return m.group(1)
    return text if text.startswith("UC") else ""


def is_available() -> bool:
    return config.has_youtube_api()
