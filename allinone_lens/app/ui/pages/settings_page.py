"""설정 탭 - API 키, 동작 설정, 데이터 관리."""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...config import config
from ...core.http import ApiError
from ...paths import data_dir, download_dir, export_dir
from ...services import naver_ads, shopping, youtube
from ..widgets.common import primary_button, title_label
from .base import BasePage, page_layout


class SettingsPage(BasePage):
    theme_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = page_layout(self)
        layout.addWidget(
            title_label(
                "⚙️ 설정",
                "각 기능을 사용하려면 아래 오픈 API 키를 등록해야 합니다. 키는 이 PC에만 저장됩니다.",
            )
        )

        layout.addWidget(self._build_naver_group())
        layout.addWidget(self._build_ad_group())
        layout.addWidget(self._build_youtube_group())
        layout.addWidget(self._build_behavior_group())
        layout.addWidget(self._build_data_group())

        row = QHBoxLayout()
        row.addStretch()
        save = primary_button("설정 저장")
        save.clicked.connect(self.save_settings)
        row.addWidget(save)
        layout.addLayout(row)
        layout.addWidget(self.status)
        layout.addStretch()

        self.load_settings()

    # ------------------------------------------------------------------
    def _build_naver_group(self) -> QWidget:
        group = QGroupBox("네이버 오픈 API (쇼핑 검색 · 데이터랩)")
        form = QFormLayout(group)
        self.naver_id = QLineEdit()
        self.naver_secret = QLineEdit()
        self.naver_secret.setEchoMode(QLineEdit.EchoMode.Password)
        link = QPushButton("발급 페이지 열기")
        link.setObjectName("Link")
        link.clicked.connect(lambda: webbrowser.open("https://developers.naver.com/apps/#/register"))
        test = QPushButton("연결 테스트")
        test.clicked.connect(self.test_naver)
        row = QHBoxLayout()
        row.addWidget(link)
        row.addStretch()
        row.addWidget(test)
        form.addRow("Client ID", self.naver_id)
        form.addRow("Client Secret", self.naver_secret)
        form.addRow("", row)
        return group

    def _build_ad_group(self) -> QWidget:
        group = QGroupBox("네이버 검색광고 API (키워드 검색량)")
        form = QFormLayout(group)
        self.ad_key = QLineEdit()
        self.ad_secret = QLineEdit()
        self.ad_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.ad_customer = QLineEdit()
        link = QPushButton("발급 페이지 열기")
        link.setObjectName("Link")
        link.clicked.connect(lambda: webbrowser.open("https://manage.searchad.naver.com"))
        test = QPushButton("연결 테스트")
        test.clicked.connect(self.test_ads)
        row = QHBoxLayout()
        row.addWidget(link)
        row.addStretch()
        row.addWidget(test)
        form.addRow("액세스 라이선스", self.ad_key)
        form.addRow("비밀키", self.ad_secret)
        form.addRow("고객 ID", self.ad_customer)
        form.addRow("", row)
        return group

    def _build_youtube_group(self) -> QWidget:
        group = QGroupBox("유튜브 데이터 API v3")
        form = QFormLayout(group)
        self.yt_key = QLineEdit()
        self.yt_key.setEchoMode(QLineEdit.EchoMode.Password)
        link = QPushButton("발급 페이지 열기")
        link.setObjectName("Link")
        link.clicked.connect(lambda: webbrowser.open("https://console.cloud.google.com/apis/library/youtube.googleapis.com"))
        test = QPushButton("연결 테스트")
        test.clicked.connect(self.test_youtube)
        row = QHBoxLayout()
        row.addWidget(link)
        row.addStretch()
        row.addWidget(test)
        form.addRow("API Key", self.yt_key)
        form.addRow("", row)
        return group

    def _build_behavior_group(self) -> QWidget:
        group = QGroupBox("동작 설정")
        form = QFormLayout(group)
        self.timeout = QSpinBox()
        self.timeout.setRange(5, 120)
        self.timeout.setSuffix(" 초")
        self.delay = QSpinBox()
        self.delay.setRange(0, 3000)
        self.delay.setSingleStep(50)
        self.delay.setSuffix(" ms (요청 간격)")
        self.retry = QSpinBox()
        self.retry.setRange(1, 10)
        self.retry.setSuffix(" 회 재시도")
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light"])
        self.theme.currentTextChanged.connect(self.theme_changed.emit)
        self.auto_login = QCheckBox("자동 로그인 사용")
        form.addRow("요청 제한 시간", self.timeout)
        form.addRow("요청 간격", self.delay)
        form.addRow("재시도", self.retry)
        form.addRow("테마", self.theme)
        form.addRow("", self.auto_login)
        return group

    def _build_data_group(self) -> QWidget:
        group = QGroupBox("데이터 관리")
        layout = QHBoxLayout(group)
        info = QLabel(f"저장 위치: {data_dir()}")
        info.setObjectName("Hint")
        info.setWordWrap(True)
        open_data = QPushButton("데이터 폴더 열기")
        open_data.clicked.connect(lambda: webbrowser.open(data_dir().as_uri()))
        open_export = QPushButton("내보내기 폴더")
        open_export.clicked.connect(lambda: webbrowser.open(export_dir().as_uri()))
        open_download = QPushButton("다운로드 폴더")
        open_download.clicked.connect(lambda: webbrowser.open(download_dir().as_uri()))
        layout.addWidget(info, 1)
        layout.addWidget(open_download)
        layout.addWidget(open_export)
        layout.addWidget(open_data)
        return group

    # ------------------------------------------------------------------
    def load_settings(self) -> None:
        self.naver_id.setText(config.get("naver_client_id"))
        self.naver_secret.setText(config.get("naver_client_secret"))
        self.ad_key.setText(config.get("naver_ad_api_key"))
        self.ad_secret.setText(config.get("naver_ad_secret_key"))
        self.ad_customer.setText(str(config.get("naver_ad_customer_id")))
        self.yt_key.setText(config.get("youtube_api_key"))
        self.timeout.setValue(int(config.get("request_timeout")))
        self.delay.setValue(int(config.get("request_delay_ms")))
        self.retry.setValue(int(config.get("max_retry")))
        self.theme.setCurrentText(config.get("theme"))
        self.auto_login.setChecked(bool(config.get("auto_login")))

    def save_settings(self) -> None:
        config.update(
            {
                "naver_client_id": self.naver_id.text().strip(),
                "naver_client_secret": self.naver_secret.text().strip(),
                "naver_ad_api_key": self.ad_key.text().strip(),
                "naver_ad_secret_key": self.ad_secret.text().strip(),
                "naver_ad_customer_id": self.ad_customer.text().strip(),
                "youtube_api_key": self.yt_key.text().strip(),
                "request_timeout": self.timeout.value(),
                "request_delay_ms": self.delay.value(),
                "max_retry": self.retry.value(),
                "theme": self.theme.currentText(),
                "auto_login": self.auto_login.isChecked(),
            }
        )
        config.save()
        self.info("설정이 저장되었습니다.")
        QMessageBox.information(self, "저장 완료", "설정이 저장되었습니다.")

    # ------------------------------------------------------------------
    def test_naver(self) -> None:
        self.save_settings_quietly()
        try:
            shopping.search_products("테스트", pages=1)
        except ApiError as exc:
            QMessageBox.warning(self, "연결 실패", str(exc))
            return
        QMessageBox.information(self, "연결 성공", "네이버 오픈 API 정상 연결되었습니다.")

    def test_ads(self) -> None:
        self.save_settings_quietly()
        try:
            naver_ads.keyword_stats(["테스트"])
        except ApiError as exc:
            QMessageBox.warning(self, "연결 실패", str(exc))
            return
        QMessageBox.information(self, "연결 성공", "검색광고 API 정상 연결되었습니다.")

    def test_youtube(self) -> None:
        self.save_settings_quietly()
        try:
            youtube.trending_videos(max_results=1)
        except ApiError as exc:
            QMessageBox.warning(self, "연결 실패", str(exc))
            return
        QMessageBox.information(self, "연결 성공", "유튜브 API 정상 연결되었습니다.")

    def save_settings_quietly(self) -> None:
        config.update(
            {
                "naver_client_id": self.naver_id.text().strip(),
                "naver_client_secret": self.naver_secret.text().strip(),
                "naver_ad_api_key": self.ad_key.text().strip(),
                "naver_ad_secret_key": self.ad_secret.text().strip(),
                "naver_ad_customer_id": self.ad_customer.text().strip(),
                "youtube_api_key": self.yt_key.text().strip(),
            }
        )
        config.save()

    def on_login(self) -> None:
        pass
