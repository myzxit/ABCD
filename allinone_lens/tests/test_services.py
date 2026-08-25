"""세 렌즈 기능(비 GUI 로직) 테스트."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("ALLINONE_LENS_HOME", tempfile.mkdtemp(prefix="lens_svc_"))


class ShoppingTest(unittest.TestCase):
    def test_strip_tags(self) -> None:
        from app.services import shopping

        self.assertEqual(
            shopping.strip_tags("<b>무선</b> 이어폰 &amp; 케이스"), "무선 이어폰 & 케이스"
        )

    def test_competition_grade(self) -> None:
        from app.services import shopping

        self.assertTrue(shopping.grade_competition(0.2).startswith("S"))
        self.assertTrue(shopping.grade_competition(0.8).startswith("A"))
        self.assertTrue(shopping.grade_competition(2).startswith("B"))
        self.assertTrue(shopping.grade_competition(5).startswith("C"))
        self.assertTrue(shopping.grade_competition(50).startswith("D"))
        self.assertEqual(shopping.grade_competition(0), "-")

    def test_product_row_and_summary(self) -> None:
        from app.services import shopping

        items = [
            {
                "title": "<b>무선</b> 이어폰 화이트",
                "lprice": "29000",
                "hprice": "",
                "mallName": "A몰",
                "brand": "브랜드A",
                "maker": "제조사A",
                "productType": "1",
                "category1": "디지털",
                "category2": "음향기기",
                "productId": "123",
                "link": "http://example.com/1",
                "image": "http://example.com/1.jpg",
            },
            {
                "title": "블루투스 이어폰 블랙",
                "lprice": "51000",
                "hprice": "",
                "mallName": "B몰",
                "brand": "브랜드B",
                "maker": "",
                "productType": "2",
                "category1": "디지털",
                "productId": "456",
                "link": "http://example.com/2",
                "image": "",
            },
        ]
        rows = [shopping._product_row(i + 1, item) for i, item in enumerate(items)]
        self.assertEqual(rows[0]["상품명"], "무선 이어폰 화이트")
        self.assertEqual(rows[0]["가격"], 29000)
        self.assertEqual(rows[0]["순위"], 1)
        self.assertEqual(rows[0]["카테고리"], "디지털 > 음향기기")
        self.assertIn("가격비교", rows[0]["상품타입"])

        for r in rows:
            r["전체상품수"] = 1000
        summary = shopping.summarize(rows)
        self.assertEqual(summary["수집상품수"], 2)
        self.assertEqual(summary["최저가"], 29000)
        self.assertEqual(summary["최고가"], 51000)
        self.assertEqual(summary["평균가"], 40000)

    def test_title_keyword_frequency(self) -> None:
        from app.services import shopping

        rows = [
            {"상품명": "무선 이어폰 화이트 무료배송"},
            {"상품명": "무선 이어폰 블랙"},
            {"상품명": "유선 이어폰 화이트"},
        ]
        freq = dict(shopping.title_keyword_frequency(rows))
        self.assertEqual(freq["이어폰"], 3)
        self.assertEqual(freq["무선"], 2)
        self.assertNotIn("무료배송", freq, "불용어는 제외되어야 함")

    def test_parse_trend_result(self) -> None:
        from app.services import shopping

        data = {
            "results": [
                {
                    "title": "무선이어폰",
                    "data": [
                        {"period": "2025-01-01", "ratio": 55.5},
                        {"period": "2025-02-01", "ratio": 100},
                    ],
                }
            ]
        }
        rows = shopping.parse_trend_result(data)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["구분"], "무선이어폰")
        self.assertEqual(rows[1]["상대지수"], 100.0)


class NaverAdsTest(unittest.TestCase):
    def test_to_int_handles_lt_marker(self) -> None:
        from app.services import naver_ads

        self.assertEqual(naver_ads._to_int("< 10"), 10)
        self.assertEqual(naver_ads._to_int("1,234"), 1234)
        self.assertEqual(naver_ads._to_int(None), 0)
        self.assertEqual(naver_ads._to_int("없음"), 0)

    def test_signature_is_deterministic(self) -> None:
        from app.services import naver_ads

        sig1 = naver_ads._signature("1700000000000", "GET", "/keywordstool", "secret")
        sig2 = naver_ads._signature("1700000000000", "GET", "/keywordstool", "secret")
        sig3 = naver_ads._signature("1700000000001", "GET", "/keywordstool", "secret")
        self.assertEqual(sig1, sig2)
        self.assertNotEqual(sig1, sig3)


class YoutubeTest(unittest.TestCase):
    def test_parse_duration(self) -> None:
        from app.services import youtube

        self.assertEqual(youtube.parse_duration("PT1H2M3S"), 3723)
        self.assertEqual(youtube.parse_duration("PT45S"), 45)
        self.assertEqual(youtube.parse_duration("PT12M"), 720)
        self.assertEqual(youtube.parse_duration(""), 0)

    def test_format_duration(self) -> None:
        from app.services import youtube

        self.assertEqual(youtube.format_duration(3723), "1:02:03")
        self.assertEqual(youtube.format_duration(75), "1:15")
        self.assertEqual(youtube.format_duration(0), "-")

    def test_extract_ids(self) -> None:
        from app.services import youtube

        vid = "dQw4w9WgXcQ"
        for url in (
            f"https://www.youtube.com/watch?v={vid}",
            f"https://youtu.be/{vid}",
            f"https://www.youtube.com/shorts/{vid}",
            vid,
        ):
            self.assertEqual(youtube.extract_video_id(url), vid)
        self.assertEqual(youtube.extract_video_id("그냥 글자"), "")

        cid = "UCZkWtvxRTnmY_4Vqdb19v0Q"
        self.assertEqual(
            youtube.extract_channel_id(f"https://youtube.com/channel/{cid}"), cid
        )

    def test_video_row_and_performance(self) -> None:
        from app.services import youtube

        item = {
            "id": "abc12345678",
            "snippet": {
                "title": "테스트 영상",
                "channelTitle": "테스트채널",
                "channelId": "UC123",
                "publishedAt": "2025-01-01T00:00:00Z",
                "tags": ["태그1", "태그2"],
                "description": "설명",
                "thumbnails": {"high": {"url": "http://img/high.jpg"}},
            },
            "statistics": {"viewCount": "10000", "likeCount": "500", "commentCount": "100"},
            "contentDetails": {"duration": "PT45S"},
        }
        row = youtube._video_row(item)
        self.assertEqual(row["조회수"], 10000)
        self.assertEqual(row["형식"], "쇼츠")
        self.assertEqual(row["참여율(%)"], 6.0)
        self.assertEqual(row["태그수"], 2)
        self.assertEqual(row["썸네일"], "http://img/high.jpg")

        row["구독자수"] = 1000
        self.assertGreater(youtube.performance_index(row), 0)

    def test_filter_breakout(self) -> None:
        from app.services import youtube

        videos = [
            {"제목": "떡상", "기여도": 10.0, "구독자수": 1000, "경과일": 5},
            {"제목": "평범", "기여도": 0.5, "구독자수": 1000, "경과일": 5},
            {"제목": "대형채널", "기여도": 8.0, "구독자수": 5_000_000, "경과일": 5},
            {"제목": "오래됨", "기여도": 9.0, "구독자수": 2000, "경과일": 400},
        ]
        result = youtube.filter_breakout(videos, min_contribution=3.0, max_subscribers=100_000)
        titles = [v["제목"] for v in result]
        self.assertIn("떡상", titles)
        self.assertIn("오래됨", titles)
        self.assertNotIn("평범", titles)
        self.assertNotIn("대형채널", titles)

        recent = youtube.filter_breakout(
            videos, min_contribution=3.0, max_subscribers=100_000, max_days=30
        )
        self.assertEqual([v["제목"] for v in recent], ["떡상"])

    def test_extract_tags_and_summarize(self) -> None:
        from app.services import youtube

        videos = [
            {
                "태그": "홈트, 운동, 다이어트",
                "제목": "홈트 루틴 공개",
                "조회수": 1000,
                "참여율(%)": 5.0,
                "형식": "쇼츠",
                "제목길이": 9,
            },
            {
                "태그": "홈트, 스트레칭",
                "제목": "홈트 초보 가이드",
                "조회수": 3000,
                "참여율(%)": 3.0,
                "형식": "롱폼",
                "제목길이": 11,
            },
        ]
        tags = dict(youtube.extract_tags(videos))
        self.assertEqual(tags["홈트"], 2)

        titles = dict(youtube.title_keywords(videos))
        self.assertEqual(titles["홈트"], 2)

        summary = youtube.summarize(videos)
        self.assertEqual(summary["영상수"], 2)
        self.assertEqual(summary["평균조회수"], 2000)
        self.assertEqual(summary["쇼츠비율(%)"], 50.0)


class MakeTest(unittest.TestCase):
    def test_shop_titles_respect_length_and_dedupe(self) -> None:
        from app.services import make

        rows = make.make_shop_titles(
            "무선이어폰", brand="브랜드A", options="화이트", count=10, max_length=40
        )
        self.assertTrue(rows)
        self.assertLessEqual(len(rows), 10)
        for row in rows:
            self.assertLessEqual(row["글자수"], 40)
            words = row["상품명"].split()
            self.assertEqual(len(words), len(set(words)), "중복 단어가 없어야 함")
        self.assertEqual(len({r["상품명"] for r in rows}), len(rows), "상품명이 중복되면 안 됨")

    def test_dedupe_words(self) -> None:
        from app.services import make

        self.assertEqual(make.dedupe_words("무선 이어폰 무선 화이트"), "무선 이어폰 화이트")

    def test_check_shop_title(self) -> None:
        from app.services import make

        good = make.check_shop_title("브랜드A 무선 이어폰 블루투스 화이트 대용량 배터리")
        self.assertEqual(good["점수"], 100)
        self.assertEqual(good["진단"], ["문제 없음"])

        bad = make.check_shop_title("이어폰 이어폰 최저가!!! 1위")
        self.assertLess(bad["점수"], 100)
        self.assertGreater(bad["중복단어"], 0)
        self.assertTrue(any("과장" in msg for msg in bad["진단"]))

        too_long = make.check_shop_title("가" * 150)
        self.assertTrue(any("길이 초과" in msg for msg in too_long["진단"]))

    def test_video_titles(self) -> None:
        from app.services import make

        for count in (8, 20, 50):
            with self.subTest(count=count):
                rows = make.make_video_titles("홈트레이닝", count=count)
                self.assertEqual(len(rows), count, "요청한 개수만큼 생성되어야 함")
                self.assertEqual(len({r["제목"] for r in rows}), count, "제목 중복 없음")
                for row in rows:
                    self.assertIn("홈트레이닝", row["제목"])

    def test_font_lookup(self) -> None:
        from pathlib import Path

        from app.services import make

        found = make.find_korean_font()
        self.assertEqual(found is not None, make.has_korean_font())
        if found:
            self.assertTrue(Path(found).exists())

    def test_tags_within_youtube_limit(self) -> None:
        from app.services import make

        tags = make.make_tags("홈트레이닝 다이어트 운동", limit=30)
        self.assertTrue(tags)
        self.assertLessEqual(len(tags), 30)
        self.assertLessEqual(len(",".join(tags)), 500, "유튜브 태그 500자 제한")
        self.assertEqual(len(tags), len(set(tags)))

    def test_hashtags(self) -> None:
        from app.services import make

        tags = make.make_hashtags("홈트 다이어트", limit=5)
        self.assertTrue(all(t.startswith("#") for t in tags))
        self.assertTrue(all(" " not in t for t in tags))

    def test_description_and_templates(self) -> None:
        from app.services import make

        desc = make.make_description("홈트 3분 루틴", "홈트 다이어트", channel="테스트채널")
        self.assertIn("홈트 3분 루틴", desc)
        self.assertIn("#", desc)

        blog = make.make_blog_post("무선이어폰", points="가성비 음질 배터리")
        self.assertIn("무선이어폰", blog)
        self.assertIn("가성비", blog)

        detail = make.make_detail_page(
            "무선이어폰", brand="브랜드A", features="가성비 음질 배터리"
        )
        self.assertIn("브랜드A", detail)
        self.assertIn("음질", detail)

    def test_thumbnail_creation(self) -> None:
        import tempfile
        from pathlib import Path

        from app.services import make

        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow 미설치")

        out = Path(tempfile.mkdtemp()) / "thumb.png"
        path = make.make_thumbnail(
            "테스트 썸네일", sub_text="서브문구", theme="블루", out_path=out
        )
        self.assertTrue(Path(path).exists())
        self.assertGreater(Path(path).stat().st_size, 1000)

        from PIL import Image

        with Image.open(path) as img:
            self.assertEqual(img.size, (1280, 720))


class TranscriptTest(unittest.TestCase):
    def test_keyword_frequency(self) -> None:
        from app.services import transcript

        text = "홈트 운동 홈트 다이어트 홈트 운동 그리고 정말"
        freq = dict(transcript.keyword_frequency(text))
        self.assertEqual(freq["홈트"], 3)
        self.assertEqual(freq["운동"], 2)
        self.assertNotIn("그리고", freq, "불용어 제외")

    def test_time_format(self) -> None:
        from app.services import transcript

        self.assertEqual(transcript._fmt(75), "1:15")
        self.assertEqual(transcript._fmt(3661), "1:01:01")


class ExporterTest(unittest.TestCase):
    def test_csv_export(self) -> None:
        import tempfile
        from pathlib import Path

        from app.core import exporter

        path = Path(tempfile.mkdtemp()) / "out.csv"
        saved = exporter.to_csv(path, ["A", "B"], [[1, "가"], [2, "나"]])
        content = Path(saved).read_text(encoding="utf-8-sig")
        self.assertIn("A,B", content)
        self.assertIn("가", content)

    def test_excel_export(self) -> None:
        import tempfile
        from pathlib import Path

        from app.core import exporter

        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl 미설치")

        path = Path(tempfile.mkdtemp()) / "out.xlsx"
        saved = exporter.to_excel(path, ["키워드", "검색량"], [["무선이어폰", 12345]])
        wb = openpyxl.load_workbook(saved)
        ws = wb.active
        self.assertEqual(ws["A1"].value, "키워드")
        self.assertEqual(ws["B2"].value, 12345)


class ConfigTest(unittest.TestCase):
    def test_defaults_and_availability(self) -> None:
        from app.config import Config

        cfg = Config()
        self.assertFalse(cfg.has_naver_open_api())
        cfg.set("naver_client_id", "id")
        cfg.set("naver_client_secret", "secret")
        self.assertTrue(cfg.has_naver_open_api())
        self.assertEqual(cfg.get("request_timeout"), 15)


if __name__ == "__main__":
    unittest.main()
