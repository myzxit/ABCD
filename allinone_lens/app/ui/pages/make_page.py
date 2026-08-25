"""메이크렌즈 탭 - 상품명/제목/태그 생성, 썸네일 제작, 문구 작성."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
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

from ...paths import download_dir
from ...services import make
from ..widgets.common import Card, ResultTable, primary_button, title_label
from .base import BasePage, page_layout


class MakePage(BasePage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._thumb_path: str = ""
        layout = page_layout(self)
        layout.addWidget(
            title_label(
                "🎨 메이크렌즈",
                "상품명·영상 제목·태그 자동 생성, 썸네일 제작, 상세페이지/블로그 문구 작성.",
            )
        )

        tabs = QTabWidget()
        tabs.addTab(self._build_shop_title_tab(), "상품명 생성")
        tabs.addTab(self._build_video_title_tab(), "영상 제목 · 태그")
        tabs.addTab(self._build_thumbnail_tab(), "썸네일 제작")
        tabs.addTab(self._build_copy_tab(), "상세페이지 · 블로그")
        layout.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.progress, 1)
        layout.addLayout(bottom)

    # ==================================================================
    # 1) 상품명 생성 + 진단
    # ==================================================================
    def _build_shop_title_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.st_core = QLineEdit()
        self.st_core.setPlaceholderText("핵심 키워드 (공백으로 여러 개, 예: 무선이어폰 블루투스이어폰)")
        self.st_brand = QLineEdit()
        self.st_brand.setPlaceholderText("브랜드 (선택)")
        self.st_option = QLineEdit()
        self.st_option.setPlaceholderText("옵션/속성 (예: 화이트 대용량)")
        self.st_modifier = QLineEdit()
        self.st_modifier.setPlaceholderText("수식어 (비우면 기본 수식어 사용)")
        self.st_count = QSpinBox()
        self.st_count.setRange(5, 200)
        self.st_count.setValue(30)
        self.st_count.setSuffix(" 개 생성")
        self.st_maxlen = QSpinBox()
        self.st_maxlen.setRange(20, 200)
        self.st_maxlen.setValue(make.MAX_SHOP_TITLE)
        self.st_maxlen.setSuffix(" 자 이내")

        gen_btn = primary_button("상품명 생성")
        gen_btn.clicked.connect(self.gen_shop_titles)
        copy_btn = QPushButton("선택 복사")
        copy_btn.clicked.connect(lambda: self._copy_from(self.st_table, "상품명"))
        export_btn = QPushButton("엑셀 저장")
        export_btn.clicked.connect(lambda: self.st_table.export("메이크렌즈_상품명"))

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("핵심 키워드"), 0, 0)
        grid.addWidget(self.st_core, 0, 1, 1, 3)
        grid.addWidget(QLabel("브랜드"), 1, 0)
        grid.addWidget(self.st_brand, 1, 1)
        grid.addWidget(QLabel("옵션"), 1, 2)
        grid.addWidget(self.st_option, 1, 3)
        grid.addWidget(QLabel("수식어"), 2, 0)
        grid.addWidget(self.st_modifier, 2, 1)
        grid.addWidget(self.st_count, 2, 2)
        grid.addWidget(self.st_maxlen, 2, 3)
        row = QHBoxLayout()
        row.addStretch()
        for b in (copy_btn, export_btn, gen_btn):
            row.addWidget(b)
        grid.addLayout(row, 3, 0, 1, 4)
        layout.addWidget(card)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.st_table = ResultTable()
        splitter.addWidget(self.st_table)

        check_group = QGroupBox("상품명 품질 진단")
        cg = QVBoxLayout(check_group)
        check_row = QHBoxLayout()
        self.st_check_input = QLineEdit()
        self.st_check_input.setPlaceholderText("진단할 상품명을 붙여넣으세요")
        check_btn = QPushButton("진단하기")
        check_btn.clicked.connect(self.check_title)
        check_row.addWidget(self.st_check_input, 1)
        check_row.addWidget(check_btn)
        cg.addLayout(check_row)
        self.st_check_result = QPlainTextEdit()
        self.st_check_result.setReadOnly(True)
        self.st_check_result.setMaximumHeight(110)
        cg.addWidget(self.st_check_result)
        splitter.addWidget(check_group)
        splitter.setSizes([400, 180])
        layout.addWidget(splitter, 1)
        return page

    def gen_shop_titles(self) -> None:
        if not self.st_core.text().strip():
            QMessageBox.information(self, "안내", "핵심 키워드를 입력하세요.")
            return
        rows = make.make_shop_titles(
            self.st_core.text(),
            brand=self.st_brand.text(),
            options=self.st_option.text(),
            modifiers=self.st_modifier.text(),
            count=self.st_count.value(),
            max_length=self.st_maxlen.value(),
        )
        self.st_table.set_rows(rows)
        self.info(f"{len(rows)}개 상품명을 생성했습니다.")

    def check_title(self) -> None:
        result = make.check_shop_title(self.st_check_input.text())
        lines = [
            f"점수: {result['점수']}점 / 100",
            f"글자수 {result['글자수']}자 · 단어수 {result['단어수']}개 · "
            f"중복단어 {result['중복단어']}개 · 특수문자 {result['특수문자']}개",
            "진단: " + " / ".join(result["진단"]),
        ]
        self.st_check_result.setPlainText("\n".join(lines))

    # ==================================================================
    # 2) 영상 제목 / 태그
    # ==================================================================
    def _build_video_title_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.vt_core = QLineEdit()
        self.vt_core.setPlaceholderText("영상 주제 키워드 (예: 홈트레이닝)")
        self.vt_points = QLineEdit()
        self.vt_points.setPlaceholderText("강조 포인트 (선택, 공백 구분)")
        self.vt_count = QSpinBox()
        self.vt_count.setRange(5, 100)
        self.vt_count.setValue(20)
        self.vt_count.setSuffix(" 개")

        gen_btn = primary_button("제목 생성")
        gen_btn.clicked.connect(self.gen_video_titles)
        tag_btn = QPushButton("태그 생성")
        tag_btn.clicked.connect(self.gen_tags)
        desc_btn = QPushButton("설명란 생성")
        desc_btn.clicked.connect(self.gen_description)
        copy_btn = QPushButton("선택 제목 복사")
        copy_btn.clicked.connect(lambda: self._copy_from(self.vt_table, "제목"))

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("주제"), 0, 0)
        grid.addWidget(self.vt_core, 0, 1, 1, 3)
        grid.addWidget(QLabel("포인트"), 1, 0)
        grid.addWidget(self.vt_points, 1, 1)
        grid.addWidget(self.vt_count, 1, 2)
        row = QHBoxLayout()
        row.addStretch()
        for b in (copy_btn, desc_btn, tag_btn, gen_btn):
            row.addWidget(b)
        grid.addLayout(row, 2, 0, 1, 4)
        layout.addWidget(card)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.vt_table = ResultTable()
        splitter.addWidget(self.vt_table)
        self.vt_output = QPlainTextEdit()
        self.vt_output.setPlaceholderText("생성된 태그와 설명란이 여기에 표시됩니다.")
        splitter.addWidget(self.vt_output)
        splitter.setSizes([320, 260])
        layout.addWidget(splitter, 1)

        copy_out = QPushButton("아래 내용 복사")
        copy_out.clicked.connect(
            lambda: QGuiApplication.clipboard().setText(self.vt_output.toPlainText())
        )
        layout.addWidget(copy_out, alignment=Qt.AlignmentFlag.AlignRight)
        return page

    def gen_video_titles(self) -> None:
        if not self.vt_core.text().strip():
            QMessageBox.information(self, "안내", "주제 키워드를 입력하세요.")
            return
        rows = make.make_video_titles(
            self.vt_core.text(), count=self.vt_count.value(), points=self.vt_points.text()
        )
        self.vt_table.set_rows(rows)
        self.info(f"{len(rows)}개 제목을 생성했습니다.")

    def gen_tags(self) -> None:
        keywords = self.vt_core.text() + " " + self.vt_points.text()
        tags = make.make_tags(keywords, limit=30)
        hashtags = make.make_hashtags(keywords, limit=12)
        self.vt_output.setPlainText(
            "■ 유튜브 태그 (쉼표 구분, 500자 이내)\n"
            + ", ".join(tags)
            + "\n\n■ 해시태그\n"
            + " ".join(hashtags)
        )

    def gen_description(self) -> None:
        selected = self.vt_table.current_row_data()
        title = selected["제목"] if selected else self.vt_core.text()
        text = make.make_description(title, self.vt_core.text() + " " + self.vt_points.text())
        self.vt_output.setPlainText(text)

    # ==================================================================
    # 3) 썸네일 제작
    # ==================================================================
    def _build_thumbnail_tab(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        card = Card()
        form = QVBoxLayout(card)
        form.setContentsMargins(14, 14, 14, 14)
        form.setSpacing(9)
        card.setMaximumWidth(340)

        self.th_main = QLineEdit()
        self.th_main.setPlaceholderText("메인 문구")
        self.th_sub = QLineEdit()
        self.th_sub.setPlaceholderText("서브 문구 (선택)")
        self.th_preset = QComboBox()
        self.th_preset.addItems(make.THUMB_PRESETS.keys())
        self.th_theme = QComboBox()
        self.th_theme.addItems(make.COLOR_THEMES.keys())
        self.th_bg = QLineEdit()
        self.th_bg.setPlaceholderText("배경 이미지 (선택)")
        bg_btn = QPushButton("찾아보기")
        bg_btn.clicked.connect(self.pick_background)
        self.th_font = QLineEdit()
        self.th_font.setPlaceholderText("폰트 파일 (선택, .ttf)")
        font_btn = QPushButton("폰트 선택")
        font_btn.clicked.connect(self.pick_font)

        self.th_font_warning = QLabel("")
        self.th_font_warning.setWordWrap(True)
        found_font = make.find_korean_font()
        if found_font:
            self.th_font.setPlaceholderText(f"자동 감지: {Path(found_font).name}")
            self.th_font_warning.setObjectName("Hint")
            self.th_font_warning.setText(f"한글 폰트 자동 감지됨: {Path(found_font).name}")
        else:
            self.th_font_warning.setObjectName("Error")
            self.th_font_warning.setText(
                "⚠ 시스템에서 한글 폰트를 찾지 못했습니다. 한글이 네모(□)로 표시됩니다.\n"
                "나눔고딕 등 한글 폰트를 설치하거나 아래에서 .ttf 파일을 직접 지정하세요."
            )

        make_btn = primary_button("썸네일 만들기")
        make_btn.clicked.connect(self.gen_thumbnail)
        save_btn = QPushButton("다른 이름으로 저장")
        save_btn.clicked.connect(self.save_thumbnail_as)
        open_btn = QPushButton("저장 폴더 열기")
        open_btn.clicked.connect(self.open_download_dir)

        form.addWidget(QLabel("메인 문구"))
        form.addWidget(self.th_main)
        form.addWidget(QLabel("서브 문구"))
        form.addWidget(self.th_sub)
        form.addWidget(QLabel("크기"))
        form.addWidget(self.th_preset)
        form.addWidget(QLabel("색상 테마"))
        form.addWidget(self.th_theme)
        form.addWidget(QLabel("배경 이미지"))
        bg_row = QHBoxLayout()
        bg_row.addWidget(self.th_bg)
        bg_row.addWidget(bg_btn)
        form.addLayout(bg_row)
        form.addWidget(QLabel("폰트"))
        font_row = QHBoxLayout()
        font_row.addWidget(self.th_font)
        font_row.addWidget(font_btn)
        form.addLayout(font_row)
        form.addWidget(self.th_font_warning)
        form.addSpacing(6)
        form.addWidget(make_btn)
        form.addWidget(save_btn)
        form.addWidget(open_btn)
        form.addStretch()
        layout.addWidget(card)

        preview_group = QGroupBox("미리보기")
        pv = QVBoxLayout(preview_group)
        self.th_preview = QLabel("썸네일을 만들면 여기에 미리보기가 표시됩니다.")
        self.th_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.th_preview.setMinimumHeight(360)
        self.th_preview.setObjectName("Hint")
        pv.addWidget(self.th_preview)
        layout.addWidget(preview_group, 1)
        return page

    def pick_background(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "배경 이미지 선택", "", "이미지 (*.png *.jpg *.jpeg *.webp)"
        )
        if path:
            self.th_bg.setText(path)

    def pick_font(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "폰트 선택", "", "폰트 (*.ttf *.otf *.ttc)")
        if path:
            self.th_font.setText(path)

    def gen_thumbnail(self) -> None:
        if not self.th_main.text().strip():
            QMessageBox.information(self, "안내", "메인 문구를 입력하세요.")
            return
        try:
            path = make.make_thumbnail(
                self.th_main.text(),
                sub_text=self.th_sub.text(),
                preset=self.th_preset.currentText(),
                theme=self.th_theme.currentText(),
                font_path=self.th_font.text().strip(),
                background_image=self.th_bg.text().strip(),
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "오류", str(exc))
            return
        self._thumb_path = path
        pixmap = QPixmap(path)
        self.th_preview.setPixmap(
            pixmap.scaled(
                self.th_preview.width() or 600,
                self.th_preview.height() or 360,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.info(f"썸네일 저장: {path}")

    def save_thumbnail_as(self) -> None:
        if not self._thumb_path:
            QMessageBox.information(self, "안내", "먼저 썸네일을 만드세요.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "저장", str(download_dir() / Path(self._thumb_path).name), "PNG (*.png)"
        )
        if path:
            Path(path).write_bytes(Path(self._thumb_path).read_bytes())
            QMessageBox.information(self, "저장 완료", path)

    def open_download_dir(self) -> None:
        import webbrowser

        webbrowser.open(download_dir().as_uri())

    # ==================================================================
    # 4) 상세페이지 / 블로그
    # ==================================================================
    def _build_copy_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 12, 14, 12)

        self.cp_product = QLineEdit()
        self.cp_product.setPlaceholderText("상품명 또는 주제")
        self.cp_brand = QLineEdit()
        self.cp_brand.setPlaceholderText("브랜드 (선택)")
        self.cp_target = QLineEdit()
        self.cp_target.setPlaceholderText("추천 대상 (선택)")
        self.cp_features = QLineEdit()
        self.cp_features.setPlaceholderText("특징 3가지 (공백 구분)")
        self.cp_composition = QLineEdit()
        self.cp_composition.setPlaceholderText("구성 (선택)")

        detail_btn = primary_button("상세페이지 문구 생성")
        detail_btn.clicked.connect(self.gen_detail)
        blog_btn = QPushButton("블로그 글 생성")
        blog_btn.clicked.connect(self.gen_blog)
        copy_btn = QPushButton("전체 복사")
        copy_btn.clicked.connect(
            lambda: QGuiApplication.clipboard().setText(self.cp_output.toPlainText())
        )
        save_btn = QPushButton("텍스트로 저장")
        save_btn.clicked.connect(self.save_copy)

        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 2)
        grid.addWidget(QLabel("상품/주제"), 0, 0)
        grid.addWidget(self.cp_product, 0, 1)
        grid.addWidget(QLabel("브랜드"), 0, 2)
        grid.addWidget(self.cp_brand, 0, 3)
        grid.addWidget(QLabel("대상"), 1, 0)
        grid.addWidget(self.cp_target, 1, 1)
        grid.addWidget(QLabel("특징"), 1, 2)
        grid.addWidget(self.cp_features, 1, 3)
        grid.addWidget(QLabel("구성"), 2, 0)
        grid.addWidget(self.cp_composition, 2, 1)
        row = QHBoxLayout()
        row.addStretch()
        for b in (save_btn, copy_btn, blog_btn, detail_btn):
            row.addWidget(b)
        grid.addLayout(row, 3, 0, 1, 4)
        layout.addWidget(card)

        self.cp_output = QPlainTextEdit()
        self.cp_output.setPlaceholderText("생성된 문구가 여기에 표시됩니다. 자유롭게 수정하세요.")
        layout.addWidget(self.cp_output, 1)
        return page

    def gen_detail(self) -> None:
        if not self.cp_product.text().strip():
            QMessageBox.information(self, "안내", "상품명을 입력하세요.")
            return
        self.cp_output.setPlainText(
            make.make_detail_page(
                self.cp_product.text(),
                brand=self.cp_brand.text(),
                target=self.cp_target.text(),
                features=self.cp_features.text(),
                composition=self.cp_composition.text(),
            )
        )

    def gen_blog(self) -> None:
        if not self.cp_product.text().strip():
            QMessageBox.information(self, "안내", "주제를 입력하세요.")
            return
        self.cp_output.setPlainText(
            make.make_blog_post(self.cp_product.text(), points=self.cp_features.text())
        )

    def save_copy(self) -> None:
        text = self.cp_output.toPlainText()
        if not text.strip():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "저장", str(download_dir() / "문구.txt"), "텍스트 (*.txt)"
        )
        if path:
            Path(path).write_text(text, encoding="utf-8")
            QMessageBox.information(self, "저장 완료", path)

    # ==================================================================
    def _copy_from(self, table: ResultTable, key: str) -> None:
        row = table.current_row_data()
        if not row:
            QMessageBox.information(self, "안내", "표에서 항목을 선택하세요.")
            return
        QGuiApplication.clipboard().setText(str(row.get(key, "")))
        self.info("클립보드에 복사했습니다.")

    def on_login(self) -> None:
        pass
