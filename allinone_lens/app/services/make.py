"""메이크렌즈 - 상품명/제목/태그 생성 및 썸네일 제작 백엔드."""
from __future__ import annotations

import itertools
import random
import re
import textwrap
from pathlib import Path
from typing import Any, Iterable

from ..paths import download_dir

MAX_SHOP_TITLE = 100  # 네이버 쇼핑 상품명 권장 최대 길이(byte 아님, 글자 기준)

TITLE_TEMPLATES = [
    "{브랜드} {핵심} {옵션} {수식}",
    "{수식} {브랜드} {핵심} {옵션}",
    "{핵심} {옵션} {브랜드} {수식}",
    "{브랜드} {수식} {핵심} {옵션}",
    "{핵심} {브랜드} {수식} {옵션}",
]

YT_TITLE_TEMPLATES = [
    "{핵심} {수식} | {포인트}",
    "[{수식}] {핵심} 총정리",
    "{핵심}, 이것만 알면 끝 ({포인트})",
    "{수식} {핵심} TOP {숫자}",
    "{핵심} 하는 법 | {포인트}",
    "아무도 안 알려주는 {핵심} {포인트}",
    "{핵심} 3분 정리 - {수식}",
    "{숫자}가지 {핵심} 꿀팁 ({수식})",
]

MODIFIERS = [
    "정품", "무료배송", "당일발송", "국내산", "인기", "베스트", "가성비",
    "프리미엄", "신상", "특가", "1+1", "선물용", "대용량",
]
YT_MODIFIERS = ["2025최신", "초보용", "실전", "완벽정리", "리얼후기", "핵심요약", "무료"]
YT_POINTS = ["직접 해봤습니다", "진짜 됩니다", "5분 완성", "따라만 하세요", "결과 공개"]


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,/]+", (text or "").strip()) if t]


# ----------------------------------------------------------------------
# 쇼핑 상품명 생성기
# ----------------------------------------------------------------------
def make_shop_titles(
    core: str,
    *,
    brand: str = "",
    options: str = "",
    modifiers: str = "",
    count: int = 20,
    max_length: int = MAX_SHOP_TITLE,
) -> list[dict[str, Any]]:
    """조합형 상품명 생성 (중복 단어 제거 + 길이 검증)."""
    cores = _tokens(core) or ["상품"]
    brands = _tokens(brand) or [""]
    opts = _tokens(options) or [""]
    mods = _tokens(modifiers) or MODIFIERS

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    combos = itertools.product(brands, cores, opts, mods, TITLE_TEMPLATES)
    for b, c, o, m, template in combos:
        title = template.format(브랜드=b, 핵심=c, 옵션=o, 수식=m)
        title = dedupe_words(re.sub(r"\s+", " ", title).strip())
        if not title or title in seen:
            continue
        if len(title) > max_length:
            continue
        seen.add(title)
        rows.append(
            {
                "상품명": title,
                "글자수": len(title),
                "단어수": len(title.split()),
                "바이트": len(title.encode("utf-8")),
                # 진단 기준(check_shop_title)과 동일하게 15자 이상을 적합으로 본다.
                "상태": "적합" if 15 <= len(title) <= max_length else "짧음(키워드 추가 권장)",
            }
        )
        if len(rows) >= count:
            break
    return rows


def dedupe_words(title: str) -> str:
    """같은 단어 반복 제거 (네이버 쇼핑 어뷰징 방지)."""
    seen: set[str] = set()
    out: list[str] = []
    for word in title.split():
        key = word.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(word)
    return " ".join(out)


def check_shop_title(title: str) -> dict[str, Any]:
    """상품명 품질 진단."""
    title = (title or "").strip()
    words = title.split()
    dup = len(words) - len({w.lower() for w in words})
    special = re.findall(r"[^\w\s가-힣]", title)
    issues: list[str] = []
    if len(title) > MAX_SHOP_TITLE:
        issues.append(f"길이 초과 ({len(title)}자 / 권장 {MAX_SHOP_TITLE}자)")
    if len(title) < 15:
        issues.append("너무 짧습니다. 검색 키워드를 더 넣으세요.")
    if dup:
        issues.append(f"중복 단어 {dup}개 - 검색 노출에 불리합니다.")
    if special:
        issues.append(f"특수문자 {len(special)}개 사용 - 제거를 권장합니다.")
    if re.search(r"(최저가|최고|1위|무조건|100%)", title):
        issues.append("과장 표현이 포함되어 있습니다 (검수 반려 가능).")
    score = max(0, 100 - len(issues) * 18 - dup * 5)
    return {
        "상품명": title,
        "글자수": len(title),
        "단어수": len(words),
        "중복단어": dup,
        "특수문자": len(special),
        "점수": score,
        "진단": issues or ["문제 없음"],
    }


# ----------------------------------------------------------------------
# 유튜브 제목 / 태그 / 설명 생성기
# ----------------------------------------------------------------------
def make_video_titles(core: str, *, count: int = 15, points: str = "") -> list[dict[str, Any]]:
    cores = _tokens(core) or ["주제"]
    pts = _tokens(points) or YT_POINTS
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    # 템플릿 × 수식어 × 포인트 × 숫자를 모두 조합해 요청한 개수를 채운다.
    combos = itertools.product(cores, YT_TITLE_TEMPLATES, YT_MODIFIERS, pts, (3, 5, 7, 10))
    for c, template, modifier, point, number in combos:
        title = re.sub(
            r"\s+",
            " ",
            template.format(핵심=c, 수식=modifier, 포인트=point, 숫자=number),
        ).strip()
        if title in seen:
            continue
        seen.add(title)
        rows.append(
            {
                "제목": title,
                "글자수": len(title),
                "상태": "적합" if len(title) <= 60 else "너무 김(60자 초과)",
            }
        )
        if len(rows) >= count:
            break

    random.shuffle(rows)
    return rows


def make_tags(keywords: str, *, extra: Iterable[str] = (), limit: int = 30) -> list[str]:
    """키워드 조합 태그 생성 (유튜브 500자 제한 고려)."""
    base = _tokens(keywords)
    tags: list[str] = []
    seen: set[str] = set()

    def add(tag: str) -> None:
        tag = tag.strip()
        if 1 < len(tag) <= 30 and tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)

    for word in base:
        add(word)
    for a, b in itertools.permutations(base, 2):
        add(f"{a}{b}")
        add(f"{a} {b}")
    for word in extra:
        add(word)

    out: list[str] = []
    total = 0
    for tag in tags[: limit * 2]:
        if total + len(tag) + 1 > 480 or len(out) >= limit:
            break
        out.append(tag)
        total += len(tag) + 1
    return out


def make_hashtags(keywords: str, limit: int = 15) -> list[str]:
    return [f"#{t.replace(' ', '')}" for t in make_tags(keywords, limit=limit)]


def make_description(
    title: str,
    keywords: str,
    *,
    channel: str = "",
    links: str = "",
    timestamps: str = "",
) -> str:
    """유튜브 설명란 템플릿 생성."""
    tags = make_hashtags(keywords, limit=10)
    parts = [
        title.strip(),
        "",
        f"{title.strip()}에 대해 핵심만 정리했습니다.",
        "영상이 도움이 되셨다면 구독과 좋아요 부탁드립니다!",
        "",
    ]
    if timestamps.strip():
        parts += ["📌 타임라인", timestamps.strip(), ""]
    if links.strip():
        parts += ["🔗 관련 링크", links.strip(), ""]
    if channel.strip():
        parts += [f"📺 채널: {channel.strip()}", ""]
    parts.append(" ".join(tags))
    return "\n".join(parts).strip()


# ----------------------------------------------------------------------
# 블로그 / 상세페이지 문구
# ----------------------------------------------------------------------
BLOG_TEMPLATE = """[{제목}]

안녕하세요! 오늘은 {핵심}에 대해 이야기해 보려고 합니다.

■ {핵심}, 왜 중요할까요?
{핵심}을(를) 찾는 분들이 정말 많습니다. 실제로 사용해 보니 아래 세 가지가 핵심이었습니다.

1) {포인트1}
2) {포인트2}
3) {포인트3}

■ 선택할 때 꼭 확인하세요
- 가격만 보지 말고 {핵심}의 상세 스펙을 비교하세요.
- 후기 수와 최근 후기 날짜를 함께 확인하세요.
- 배송/AS 조건도 중요한 기준입니다.

■ 정리
{핵심}, 오늘 알려드린 기준으로 고르면 실패 확률이 크게 줄어듭니다.
궁금한 점은 댓글로 남겨주세요!

{태그}
"""


def make_blog_post(core: str, title: str = "", points: str = "") -> str:
    pts = _tokens(points)
    while len(pts) < 3:
        pts.append(["가성비", "내구성", "사용 편의성"][len(pts) % 3])
    return BLOG_TEMPLATE.format(
        제목=title.strip() or f"{core} 완벽 정리",
        핵심=core.strip(),
        포인트1=pts[0],
        포인트2=pts[1],
        포인트3=pts[2],
        태그=" ".join(make_hashtags(core, limit=8)),
    )


DETAIL_TEMPLATE = """━━━━━━━━━━━━━━━━━━━━
 {상품명}
━━━━━━━━━━━━━━━━━━━━

✔ 이런 분께 추천합니다
 - {대상}

✔ 제품 특징
 - {특징1}
 - {특징2}
 - {특징3}

✔ 상품 정보
 - 브랜드 : {브랜드}
 - 구성   : {구성}
 - 배송   : {배송}

※ 모니터 환경에 따라 실제 색상과 차이가 있을 수 있습니다.
"""


def make_detail_page(
    product: str,
    *,
    brand: str = "",
    target: str = "",
    features: str = "",
    composition: str = "",
    shipping: str = "무료배송 / 오후 2시 이전 주문 시 당일 출고",
) -> str:
    feats = _tokens(features)
    while len(feats) < 3:
        feats.append(["튼튼한 마감", "합리적인 가격", "간편한 사용"][len(feats) % 3])
    return DETAIL_TEMPLATE.format(
        상품명=product.strip(),
        대상=target.strip() or f"{product.strip()}을(를) 처음 구매하시는 분",
        특징1=feats[0],
        특징2=feats[1],
        특징3=feats[2],
        브랜드=brand.strip() or "-",
        구성=composition.strip() or "본품 1개",
        배송=shipping,
    )


# ----------------------------------------------------------------------
# 썸네일 이미지 제작
# ----------------------------------------------------------------------
THUMB_PRESETS = {
    "유튜브 썸네일 (1280x720)": (1280, 720),
    "쇼츠/릴스 (1080x1920)": (1080, 1920),
    "인스타 정사각 (1080x1080)": (1080, 1080),
    "블로그 대표 (900x600)": (900, 600),
    "상품 대표 (1000x1000)": (1000, 1000),
}

COLOR_THEMES = {
    "레드": ("#E23E3E", "#FFFFFF", "#FFE600"),
    "블루": ("#1F5FE0", "#FFFFFF", "#7DF9FF"),
    "블랙": ("#101010", "#FFFFFF", "#FFC400"),
    "화이트": ("#F5F5F5", "#101010", "#E23E3E"),
    "그라데이션": ("#2B2D6E", "#FFFFFF", "#FF7A00"),
}


def make_thumbnail(
    main_text: str,
    *,
    sub_text: str = "",
    preset: str = "유튜브 썸네일 (1280x720)",
    theme: str = "레드",
    font_path: str = "",
    background_image: str = "",
    out_path: str | Path | None = None,
) -> str:
    """PIL 로 썸네일 이미지를 생성한다."""
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "썸네일 제작에는 Pillow 가 필요합니다. `pip install Pillow` 후 사용하세요."
        ) from exc

    width, height = THUMB_PRESETS.get(preset, (1280, 720))
    bg, fg, accent = COLOR_THEMES.get(theme, COLOR_THEMES["레드"])

    if background_image and Path(background_image).exists():
        img = Image.open(background_image).convert("RGB")
        img = _cover_resize(img, width, height)
        img = img.filter(ImageFilter.GaussianBlur(3))
        overlay = Image.new("RGB", (width, height), bg)
        img = Image.blend(img, overlay, 0.45)
    else:
        img = Image.new("RGB", (width, height), bg)
        if theme == "그라데이션":
            img = _gradient(width, height, bg, accent)

    draw = ImageDraw.Draw(img)
    main_size = int(height * 0.16)
    sub_size = int(height * 0.075)
    main_font = _load_font(font_path, main_size)
    sub_font = _load_font(font_path, sub_size)

    wrap_width = max(6, int(width / (main_size * 0.62)))
    lines = textwrap.wrap(main_text.strip() or "제목", width=wrap_width)[:3]
    total_h = len(lines) * main_size * 1.2 + (sub_size * 1.6 if sub_text else 0)
    y = (height - total_h) / 2

    for line in lines:
        w = draw.textlength(line, font=main_font)
        x = (width - w) / 2
        # 외곽선
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2)):
            draw.text((x + dx, y + dy), line, font=main_font, fill="#000000")
        draw.text((x, y), line, font=main_font, fill=fg)
        y += main_size * 1.2

    if sub_text.strip():
        y += sub_size * 0.35  # 메인 문구와 겹치지 않도록 간격
        w = draw.textlength(sub_text, font=sub_font)
        x = (width - w) / 2
        pad = int(sub_size * 0.35)
        draw.rectangle(
            [x - pad, y - pad // 2, x + w + pad, y + sub_size + pad // 2], fill=accent
        )
        draw.text((x, y), sub_text, font=sub_font, fill="#101010")

    path = Path(out_path) if out_path else download_dir() / f"thumb_{abs(hash(main_text)) % 10**8}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=95)
    return str(path)


def _cover_resize(img, width: int, height: int):
    from PIL import Image

    ratio = max(width / img.width, height / img.height)
    resized = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def _gradient(width: int, height: int, start: str, end: str):
    from PIL import Image

    base = Image.new("RGB", (width, height), start)
    top = Image.new("RGB", (width, height), end)
    mask = Image.linear_gradient("L").resize((width, height))
    base.paste(top, (0, 0), mask)
    return base


# 한글이 포함된 문구를 그리려면 CJK 글리프가 있는 폰트가 필요하다.
FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgunbd.ttf",
    "C:/Windows/Fonts/malgun.ttf",
    "C:/Windows/Fonts/NanumGothicBold.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/Library/Fonts/AppleGothic.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]

# 한글 글리프가 없는 최후의 폴백 (영문 전용)
FALLBACK_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

FONT_SEARCH_DIRS = [
    "C:/Windows/Fonts",
    "/System/Library/Fonts",
    "/Library/Fonts",
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    str(Path.home() / ".fonts"),
    str(Path.home() / "Library/Fonts"),
]
KOREAN_FONT_HINTS = ("malgun", "nanum", "notosanscjk", "notoserifcjk", "applegothic",
                     "applesdgothic", "sourcehansans", "spoqa", "pretendard", "gulim",
                     "batang", "dotum", "cjkkr", "korean")


def find_korean_font() -> str | None:
    """시스템에서 한글을 그릴 수 있는 폰트를 찾는다."""
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return path
    for directory in FONT_SEARCH_DIRS:
        base = Path(directory)
        if not base.is_dir():
            continue
        try:
            for file in base.rglob("*"):
                if file.suffix.lower() not in (".ttf", ".otf", ".ttc"):
                    continue
                name = file.name.lower().replace(" ", "").replace("-", "").replace("_", "")
                if any(hint in name for hint in KOREAN_FONT_HINTS):
                    return str(file)
        except OSError:
            continue
    return None


def has_korean_font() -> bool:
    return find_korean_font() is not None


def _load_font(font_path: str, size: int):
    from PIL import ImageFont

    candidates: list[str] = []
    if font_path:
        candidates.append(font_path)
    found = find_korean_font()
    if found:
        candidates.append(found)
    candidates.extend(FALLBACK_FONTS)

    for path in candidates:
        try:
            if path and Path(path).exists():
                return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def available_fonts() -> list[str]:
    found = find_korean_font()
    fonts = [p for p in FONT_CANDIDATES if Path(p).exists()]
    if found and found not in fonts:
        fonts.insert(0, found)
    return fonts
