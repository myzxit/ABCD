"""튜브렌즈 탭 - 영상검색 / 채널분석 / 인기급상승 / 댓글·썸네일."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...auth import auth_service
from ...db import tx
from ...paths import download_dir
from ...services import transcript, youtube
from ..widgets.common import Card, ResultTable, SummaryBar, primary_button, title_label
from .base import BasePage, page_layout

VIDEO_HEADERS = [
    "제목", "채널명", "조회수", "구독자수", "기여도", "성과지수", "좋아요", "댓글수",
    "참여율(%)", "일평균조회수", "게시일", "경과일", "길이", "형식", "태그수", "링크",
]
CHANNEL_HEADERS = [
    "채널명", "구독자수", "총조회수", "영상수", "영상당평균조회수", "일평균조회수",
    "월평균업로드", "개설일", "운영일수", "국가", "링크",
]


class TubePage(BasePage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._all_videos: list[dict[str, Any]] = []
        layout = page_layout(self)
        layout.addWidget(
            title_label(
                "▶️ 튜브렌즈",
                "유튜브 영상·채널 분석, 떡상 지수, 태그 추출, 댓글 수집, 썸네일 다운로드.",
            )
        )

        tabs = QTabWidget()
        tabs.addTab(self._build_video_tab(), "영상 검색")
        tabs.addTab(self._build_channel_tab(), "채널 분석")
        tabs.addTab(self._build_trending_tab(), "인기 급상승")
        tabs.addTab(self._build_transcript_tab(), "자막 · 대본")
        tabs.addTab(self._build_tools_tab(), "댓글 · 썸네일")
        layout.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.progress, 1)
        layout.addLayout(bottom)

    # ==================================================================
    # 1) 영상 검색
    # ==================================================================
    def _build_video_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.v_query = QLineEdit()
        self.v_query.setPlaceholderText("검색어를 입력하세요 (예: 홈트레이닝 루틴)")
        self.v_query.returnPressed.connect(self.do_video_search)

        self.v_count = QSpinBox()
        self.v_count.setRange(10, 200)
        self.v_count.setValue(50)
        self.v_count.setSingleStep(10)
        self.v_count.setSuffix(" 개")

        self.v_period = QComboBox()
        self.v_period.addItems(youtube.PERIODS.keys())
        self.v_order = QComboBox()
        self.v_order.addItems(youtube.ORDERS.keys())
        self.v_duration = QComboBox()
        self.v_duration.addItems(youtube.DURATIONS.keys())
        self.v_region = QComboBox()
        self.v_region.addItems(["KR", "US", "JP", "GB", "IN", "VN"])

        self.v_btn = primary_button("검색")
        self.v_btn.clicked.connect(self.do_video_search)
        export = QPushButton("엑셀 저장")
        export.clicked.connect(lambda: self.v_table.export("튜브렌즈_영상검색"))
        tags_btn = QPushButton("태그/제목 키워드 추출")
        tags_btn.clicked.connect(self.extract_keywords)
        thumb_btn = QPushButton("선택 썸네일 저장")
        thumb_btn.clicked.connect(self.save_thumbnail)
        self.v_breakout = QPushButton("떡상 · 히든영상만 보기")
        self.v_breakout.setCheckable(True)
        self.v_breakout.toggled.connect(self.toggle_breakout)
        self.v_min_ratio = QSpinBox()
        self.v_min_ratio.setRange(1, 100)
        self.v_min_ratio.setValue(3)
        self.v_min_ratio.setPrefix("기여도 ")
        self.v_min_ratio.setSuffix("배 이상")
        self.v_max_subs = QSpinBox()
        self.v_max_subs.setRange(0, 100_000_000)
        self.v_max_subs.setSingleStep(10_000)
        self.v_max_subs.setValue(100_000)
        self.v_max_subs.setPrefix("구독자 ")
        self.v_max_subs.setSuffix("명 이하 (0=제한없음)")

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 1)
        grid.addWidget(QLabel("검색어"), 0, 0)
        grid.addWidget(self.v_query, 0, 1, 1, 5)
        grid.addWidget(self.v_btn, 0, 6)
        grid.addWidget(QLabel("개수"), 1, 0)
        grid.addWidget(self.v_count, 1, 1)
        grid.addWidget(QLabel("기간"), 1, 2)
        grid.addWidget(self.v_period, 1, 3)
        grid.addWidget(QLabel("정렬"), 1, 4)
        grid.addWidget(self.v_order, 1, 5)
        grid.addWidget(QLabel("길이"), 2, 0)
        grid.addWidget(self.v_duration, 2, 1)
        grid.addWidget(QLabel("국가"), 2, 2)
        grid.addWidget(self.v_region, 2, 3)
        row = QHBoxLayout()
        row.addStretch()
        for b in (thumb_btn, tags_btn, export):
            row.addWidget(b)
        grid.addLayout(row, 2, 4, 1, 3)

        breakout_row = QHBoxLayout()
        breakout_row.addWidget(QLabel("떡상 조건"))
        breakout_row.addWidget(self.v_min_ratio)
        breakout_row.addWidget(self.v_max_subs)
        breakout_row.addWidget(self.v_breakout)
        breakout_row.addStretch()
        grid.addLayout(breakout_row, 3, 0, 1, 7)
        layout.addWidget(card)

        self.v_summary = SummaryBar()
        layout.addWidget(self.v_summary)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.v_table = ResultTable()
        splitter.addWidget(self.v_table)
        self.v_keywords = QPlainTextEdit()
        self.v_keywords.setReadOnly(True)
        self.v_keywords.setPlaceholderText(
            "[태그/제목 키워드 추출] 을 누르면 상위 영상들의 태그와 제목 키워드 빈도를 보여줍니다."
        )
        self.v_keywords.setMaximumHeight(130)
        splitter.addWidget(self.v_keywords)
        splitter.setSizes([480, 130])
        layout.addWidget(splitter, 1)
        return page

    def do_video_search(self) -> None:
        self.run_task(
            youtube.search_videos,
            self.v_query.text(),
            max_results=self.v_count.value(),
            period=self.v_period.currentText(),
            order=self.v_order.currentText(),
            duration=self.v_duration.currentText(),
            region=self.v_region.currentText(),
            on_result=self._on_videos,
            feature="튜브_영상검색",
            busy_widgets=[self.v_btn],
        )

    def toggle_breakout(self, on: bool) -> None:
        """떡상·히든 영상만 걸러서 표시."""
        if not self._all_videos:
            self.v_breakout.setChecked(False)
            QMessageBox.information(self, "안내", "먼저 영상을 검색하세요.")
            return
        if on:
            rows = youtube.filter_breakout(
                self._all_videos,
                min_contribution=float(self.v_min_ratio.value()),
                max_subscribers=self.v_max_subs.value(),
            )
            self.v_table.set_rows(rows, VIDEO_HEADERS)
            self.info(
                f"떡상 조건에 맞는 영상 {len(rows)}개 "
                f"(전체 {len(self._all_videos)}개 중)"
            )
        else:
            self.v_table.set_rows(self._all_videos, VIDEO_HEADERS)
            self.info(f"전체 {len(self._all_videos)}개 영상 표시")

    def _on_videos(self, videos: list[dict[str, Any]]) -> None:
        self._all_videos = list(videos)
        self.v_breakout.setChecked(False)
        if not videos:
            self.info("검색 결과가 없습니다.")
            self.v_table.set_rows([])
            self.v_summary.set_items({})
            return
        videos.sort(key=lambda v: v.get("성과지수", 0), reverse=True)
        self.v_table.set_rows(videos, VIDEO_HEADERS)
        s = youtube.summarize(videos)
        self.v_summary.set_items(
            {
                "영상 수": s["영상수"],
                "평균 조회수": s["평균조회수"],
                "최고 조회수": s["최고조회수"],
                "평균 참여율": f"{s['평균참여율(%)']}%",
                "쇼츠 비율": f"{s['쇼츠비율(%)']}%",
                "평균 제목길이": s["평균제목길이"],
            }
        )
        self.info(f"{len(videos)}개 분석 완료 (성과지수 높은 순 정렬)")

    def extract_keywords(self) -> None:
        videos = self.v_table.rows()
        if not videos:
            QMessageBox.information(self, "안내", "먼저 영상을 검색하세요.")
            return
        tags = youtube.extract_tags(videos)
        titles = youtube.title_keywords(videos)
        text = "■ 자주 쓰인 태그\n" + "  |  ".join(f"{t} ({c})" for t, c in tags)
        text += "\n\n■ 제목 키워드\n" + "  |  ".join(f"{t} ({c})" for t, c in titles)
        self.v_keywords.setPlainText(text)

    def save_thumbnail(self) -> None:
        video = self.v_table.current_row_data()
        if not video:
            QMessageBox.information(self, "안내", "표에서 영상을 선택하세요.")
            return
        try:
            path = youtube.download_thumbnail(video, download_dir())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "오류", str(exc))
            return
        QMessageBox.information(self, "저장 완료", f"썸네일을 저장했습니다.\n{path}")

    # ==================================================================
    # 2) 채널 분석
    # ==================================================================
    def _build_channel_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.c_query = QLineEdit()
        self.c_query.setPlaceholderText("채널명 검색 또는 채널 URL/ID 입력")
        self.c_query.returnPressed.connect(self.do_channel_search)
        self.c_count = QSpinBox()
        self.c_count.setRange(10, 200)
        self.c_count.setValue(50)
        self.c_count.setSuffix(" 개 영상")

        self.c_btn = primary_button("채널 검색")
        self.c_btn.clicked.connect(self.do_channel_search)
        videos_btn = QPushButton("선택 채널 영상 분석")
        videos_btn.clicked.connect(self.do_channel_videos)
        fav_btn = QPushButton("채널 즐겨찾기")
        fav_btn.clicked.connect(self.add_favorite_channel)
        export = QPushButton("엑셀 저장")
        export.clicked.connect(lambda: self.c_table.export("튜브렌즈_채널분석"))

        grid.setColumnStretch(1, 3)
        grid.addWidget(QLabel("채널"), 0, 0)
        grid.addWidget(self.c_query, 0, 1, 1, 3)
        grid.addWidget(self.c_btn, 0, 4)
        grid.addWidget(self.c_count, 1, 1)
        row = QHBoxLayout()
        row.addStretch()
        for b in (fav_btn, export, videos_btn):
            row.addWidget(b)
        grid.addLayout(row, 1, 2, 1, 3)
        layout.addWidget(card)

        splitter = QSplitter(Qt.Orientation.Vertical)
        ch_group = QGroupBox("채널 목록")
        cg = QVBoxLayout(ch_group)
        self.c_table = ResultTable()
        cg.addWidget(self.c_table)
        splitter.addWidget(ch_group)

        vid_group = QGroupBox("채널 영상 목록")
        vg = QVBoxLayout(vid_group)
        self.c_videos = ResultTable()
        vg.addWidget(self.c_videos)
        splitter.addWidget(vid_group)
        splitter.setSizes([280, 320])
        layout.addWidget(splitter, 1)
        return page

    def do_channel_search(self) -> None:
        text = self.c_query.text().strip()
        channel_id = youtube.extract_channel_id(text)
        if channel_id:
            self.run_task(
                youtube.fetch_channels,
                [channel_id],
                on_result=self._on_channels,
                feature="튜브_채널조회",
                busy_widgets=[self.c_btn],
            )
        else:
            self.run_task(
                youtube.search_channels,
                text,
                on_result=self._on_channels,
                feature="튜브_채널검색",
                busy_widgets=[self.c_btn],
            )

    def _on_channels(self, channels: list[dict[str, Any]]) -> None:
        self.c_table.set_rows(channels, CHANNEL_HEADERS)
        self.info(f"{len(channels)}개 채널 조회 완료")

    def do_channel_videos(self) -> None:
        channel = self.c_table.current_row_data()
        if not channel:
            QMessageBox.information(self, "안내", "채널을 선택하세요.")
            return
        self.run_task(
            youtube.channel_videos,
            channel["채널ID"],
            max_results=self.c_count.value(),
            on_result=lambda rows: (
                self.c_videos.set_rows(rows, VIDEO_HEADERS),
                self.info(f"{channel['채널명']} - {len(rows)}개 영상 분석 완료"),
            ),
            feature="튜브_채널영상",
            busy_widgets=[self.c_btn],
        )

    def add_favorite_channel(self) -> None:
        channel = self.c_table.current_row_data()
        if not channel:
            return
        with tx() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO favorites (user_id, kind, value, memo, at) VALUES (?,?,?,?,?)",
                (
                    auth_service.current_user.id,
                    "youtube_channel",
                    channel["채널ID"],
                    channel["채널명"],
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
        self.info(f"'{channel['채널명']}' 즐겨찾기에 추가했습니다.")

    # ==================================================================
    # 3) 인기 급상승
    # ==================================================================
    def _build_trending_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        self.tr_region = QComboBox()
        self.tr_region.addItems(["KR", "US", "JP", "GB", "IN", "VN"])
        self.tr_category = QComboBox()
        self.tr_category.addItems(
            ["전체", "1 영화/애니", "10 음악", "17 스포츠", "20 게임", "22 인물/블로그",
             "23 코미디", "24 엔터테인먼트", "26 노하우/스타일", "28 과학/기술"]
        )
        self.tr_btn = primary_button("인기 급상승 조회")
        self.tr_btn.clicked.connect(self.do_trending)
        export = QPushButton("엑셀 저장")
        export.clicked.connect(lambda: self.tr_table.export("튜브렌즈_인기급상승"))
        row.addWidget(QLabel("국가"))
        row.addWidget(self.tr_region)
        row.addWidget(QLabel("카테고리"))
        row.addWidget(self.tr_category)
        row.addStretch()
        row.addWidget(export)
        row.addWidget(self.tr_btn)
        layout.addWidget(card)

        self.tr_table = ResultTable()
        layout.addWidget(self.tr_table, 1)
        return page

    def do_trending(self) -> None:
        cat = self.tr_category.currentText()
        category_id = "" if cat == "전체" else cat.split()[0]
        self.run_task(
            youtube.trending_videos,
            self.tr_region.currentText(),
            category_id,
            on_result=lambda rows: (
                self.tr_table.set_rows(rows, VIDEO_HEADERS),
                self.info(f"{len(rows)}개 인기 영상 조회 완료"),
            ),
            feature="튜브_인기급상승",
            busy_widgets=[self.tr_btn],
        )

    # ==================================================================
    # 4) 자막 · 대본
    # ==================================================================
    def _build_transcript_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.ts_video = QLineEdit()
        self.ts_video.setPlaceholderText("영상 URL 또는 영상 ID")
        self.ts_video.returnPressed.connect(self.do_transcript)
        self.ts_lang = QComboBox()
        self.ts_lang.addItems(["한국어 우선", "영어 우선", "한국어만", "영어만"])

        self.ts_btn = primary_button("자막 추출")
        self.ts_btn.clicked.connect(self.do_transcript)
        batch_btn = QPushButton("[영상 검색] 결과 자막 일괄수집")
        batch_btn.clicked.connect(self.do_batch_transcripts)
        kw_btn = QPushButton("자막 키워드 추출")
        kw_btn.clicked.connect(self.extract_transcript_keywords)
        copy_btn = QPushButton("대본 복사")
        copy_btn.clicked.connect(self.copy_transcript)
        save_btn = QPushButton("대본 저장")
        save_btn.clicked.connect(self.save_transcript)
        export_btn = QPushButton("엑셀 저장")
        export_btn.clicked.connect(lambda: self.ts_table.export("튜브렌즈_자막"))

        grid.setColumnStretch(1, 3)
        grid.addWidget(QLabel("영상"), 0, 0)
        grid.addWidget(self.ts_video, 0, 1, 1, 3)
        grid.addWidget(self.ts_lang, 0, 4)
        grid.addWidget(self.ts_btn, 0, 5)
        row = QHBoxLayout()
        row.addWidget(batch_btn)
        row.addStretch()
        for b in (kw_btn, copy_btn, save_btn, export_btn):
            row.addWidget(b)
        grid.addLayout(row, 1, 0, 1, 6)
        layout.addWidget(card)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.ts_table = ResultTable()
        splitter.addWidget(self.ts_table)
        self.ts_text = QPlainTextEdit()
        self.ts_text.setPlaceholderText(
            "추출한 대본 전문이 여기에 표시됩니다. 자동 생성 자막까지 받으려면 "
            "youtube-transcript-api 패키지를 설치하세요."
        )
        splitter.addWidget(self.ts_text)
        splitter.setSizes([300, 260])
        layout.addWidget(splitter, 1)
        return page

    def _langs(self) -> list[str]:
        choice = self.ts_lang.currentText()
        return {
            "한국어 우선": ["ko", "ko-KR", "en", "en-US"],
            "영어 우선": ["en", "en-US", "ko", "ko-KR"],
            "한국어만": ["ko", "ko-KR"],
            "영어만": ["en", "en-US"],
        }[choice]

    def do_transcript(self) -> None:
        vid = youtube.extract_video_id(self.ts_video.text())
        if not vid:
            QMessageBox.information(self, "안내", "올바른 영상 URL 또는 ID를 입력하세요.")
            return
        self.run_task(
            transcript.fetch_transcript,
            vid,
            self._langs(),
            on_result=self._on_transcript,
            feature="튜브_자막추출",
            busy_widgets=[self.ts_btn],
        )

    def _on_transcript(self, rows: list[dict[str, Any]]) -> None:
        self.ts_table.set_rows(rows, ["시작", "길이", "내용"])
        full = " ".join(r["내용"] for r in rows)
        self.ts_text.setPlainText(full)
        self.info(f"{len(rows)}개 구간 · 총 {len(full):,}자 추출 완료")

    def do_batch_transcripts(self) -> None:
        videos = self.v_table.rows()
        if not videos:
            QMessageBox.information(
                self, "안내", "[영상 검색] 탭에서 먼저 영상을 검색하세요."
            )
            return
        if len(videos) > 30 and QMessageBox.question(
            self,
            "확인",
            f"{len(videos)}개 영상의 자막을 수집합니다. 시간이 오래 걸릴 수 있습니다. 계속할까요?",
        ) != QMessageBox.StandardButton.Yes:
            return
        self.run_task(
            transcript.fetch_many,
            videos,
            languages=self._langs(),
            on_result=self._on_batch_transcripts,
            feature="튜브_자막일괄수집",
            busy_widgets=[self.ts_btn],
        )

    def _on_batch_transcripts(self, rows: list[dict[str, Any]]) -> None:
        self.ts_table.set_rows(rows, ["제목", "채널명", "조회수", "글자수", "상태", "링크"])
        self._batch_rows = rows
        ok = sum(1 for r in rows if r["상태"] == "성공")
        self.ts_text.setPlainText(
            "\n\n".join(f"■ {r['제목']}\n{r['대본']}" for r in rows if r["대본"])
        )
        self.info(f"{len(rows)}개 중 {ok}개 자막 수집 완료")

    def extract_transcript_keywords(self) -> None:
        text = self.ts_text.toPlainText()
        if not text.strip():
            QMessageBox.information(self, "안내", "먼저 자막을 추출하세요.")
            return
        freq = transcript.keyword_frequency(text)
        self.ts_text.setPlainText(
            "■ 자막 핵심 키워드\n"
            + "  |  ".join(f"{k} ({c})" for k, c in freq)
            + "\n\n■ 대본 전문\n"
            + text
        )

    def copy_transcript(self) -> None:
        from PySide6.QtGui import QGuiApplication

        text = self.ts_text.toPlainText()
        if not text.strip():
            return
        QGuiApplication.clipboard().setText(text)
        self.info("대본을 클립보드에 복사했습니다.")

    def save_transcript(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        text = self.ts_text.toPlainText()
        if not text.strip():
            QMessageBox.information(self, "안내", "저장할 대본이 없습니다.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "대본 저장", str(download_dir() / "대본.txt"), "텍스트 (*.txt)"
        )
        if path:
            Path(path).write_text(text, encoding="utf-8")
            QMessageBox.information(self, "저장 완료", path)

    # ==================================================================
    # 5) 댓글 / 썸네일
    # ==================================================================
    def _build_tools_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        self.cm_video = QLineEdit()
        self.cm_video.setPlaceholderText("영상 URL 또는 영상 ID")
        self.cm_count = QSpinBox()
        self.cm_count.setRange(20, 500)
        self.cm_count.setValue(100)
        self.cm_count.setSuffix(" 개")
        self.cm_btn = primary_button("댓글 수집")
        self.cm_btn.clicked.connect(self.do_comments)
        thumb_btn = QPushButton("썸네일 저장")
        thumb_btn.clicked.connect(self.download_video_thumbnail)
        export = QPushButton("엑셀 저장")
        export.clicked.connect(lambda: self.cm_table.export("튜브렌즈_댓글"))
        row.addWidget(QLabel("영상"))
        row.addWidget(self.cm_video, 1)
        row.addWidget(self.cm_count)
        row.addWidget(thumb_btn)
        row.addWidget(export)
        row.addWidget(self.cm_btn)
        layout.addWidget(card)

        self.cm_table = ResultTable()
        layout.addWidget(self.cm_table, 1)
        return page

    def do_comments(self) -> None:
        vid = youtube.extract_video_id(self.cm_video.text())
        if not vid:
            QMessageBox.information(self, "안내", "올바른 영상 URL 또는 ID를 입력하세요.")
            return
        self.run_task(
            youtube.video_comments,
            vid,
            self.cm_count.value(),
            on_result=lambda rows: (
                self.cm_table.set_rows(rows),
                self.info(f"{len(rows)}개 댓글 수집 완료"),
            ),
            feature="튜브_댓글수집",
            busy_widgets=[self.cm_btn],
        )

    def download_video_thumbnail(self) -> None:
        vid = youtube.extract_video_id(self.cm_video.text())
        if not vid:
            QMessageBox.information(self, "안내", "올바른 영상 URL 또는 ID를 입력하세요.")
            return

        def job():
            details = youtube.fetch_video_details([vid])
            if not details:
                raise RuntimeError("영상 정보를 찾을 수 없습니다.")
            return youtube.download_thumbnail(details[0], download_dir())

        self.run_task(
            job,
            on_result=lambda path: QMessageBox.information(
                self, "저장 완료", f"썸네일을 저장했습니다.\n{path}"
            ),
            feature="튜브_썸네일저장",
        )

    def on_login(self) -> None:
        pass
