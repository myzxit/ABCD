"""메인 윈도우 - 세 프로그램을 하나의 탭 구조로 통합."""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..auth import auth_service
from ..config import config
from ..services import naver_ads, youtube
from .pages.account_page import AccountPage
from .pages.make_page import MakePage
from .pages.settings_page import SettingsPage
from .pages.shopping_page import ShoppingPage
from .pages.tube_page import TubePage
from .style import stylesheet


class MainWindow(QMainWindow):
    logged_out = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1360, 860)
        self.setMinimumSize(1080, 700)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.shopping_page = ShoppingPage()
        self.tube_page = TubePage()
        self.make_page = MakePage()
        self.account_page = AccountPage()
        self.settings_page = SettingsPage()

        self.tabs.addTab(self.shopping_page, "🛒  쇼핑렌즈")
        self.tabs.addTab(self.tube_page, "▶️  튜브렌즈")
        self.tabs.addTab(self.make_page, "🎨  메이크렌즈")
        self.tabs.addTab(self.account_page, "👤  내 계정")
        self.tabs.addTab(self.settings_page, "⚙️  설정")
        self.setCentralWidget(self.tabs)

        self.account_page.logged_out.connect(self._handle_logout)
        self.settings_page.theme_changed.connect(self.apply_theme)

        self._build_menu()
        self._build_status_bar()

        self._quota_timer = QTimer(self)
        self._quota_timer.setInterval(30_000)
        self._quota_timer.timeout.connect(self.update_status)
        self._quota_timer.start()

    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("파일(&F)")
        logout = QAction("로그아웃", self)
        logout.triggered.connect(self._handle_logout_request)
        quit_action = QAction("종료", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(logout)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)

        view_menu = menubar.addMenu("보기(&V)")
        for idx, name in enumerate(["쇼핑렌즈", "튜브렌즈", "메이크렌즈", "내 계정", "설정"]):
            act = QAction(name, self)
            act.setShortcut(QKeySequence(f"Ctrl+{idx + 1}"))
            act.triggered.connect(lambda _=False, i=idx: self.tabs.setCurrentIndex(i))
            view_menu.addAction(act)
        view_menu.addSeparator()
        theme_action = QAction("테마 전환 (다크/라이트)", self)
        theme_action.triggered.connect(self.toggle_theme)
        view_menu.addAction(theme_action)

        help_menu = menubar.addMenu("도움말(&H)")
        guide = QAction("API 키 발급 안내", self)
        guide.triggered.connect(self.show_api_guide)
        about = QAction(f"{APP_NAME} 정보", self)
        about.triggered.connect(self.show_about)
        help_menu.addAction(guide)
        help_menu.addAction(about)

    def _build_status_bar(self) -> None:
        bar = QStatusBar()
        self.setStatusBar(bar)
        self.user_label = QLabel("")
        self.api_label = QLabel("")
        self.api_label.setObjectName("Hint")
        bar.addWidget(self.user_label, 1)
        bar.addPermanentWidget(self.api_label)

    # ------------------------------------------------------------------
    def on_login(self) -> None:
        """로그인 성공 후 각 페이지 초기화."""
        for page in (
            self.shopping_page,
            self.tube_page,
            self.make_page,
            self.account_page,
            self.settings_page,
        ):
            page.on_login()
        self.update_status()
        self.check_api_keys()

    def update_status(self) -> None:
        user = auth_service.current_user
        if not user:
            self.user_label.setText("로그인이 필요합니다.")
            return
        used = auth_service.today_usage()
        limit = user.limits["daily_queries"] if user.plan_active() else 50
        self.user_label.setText(
            f"{user.display_name}({user.username})  ·  {user.plan_label} 플랜  ·  "
            f"오늘 사용량 {used:,}/{limit:,}회"
        )
        states = []
        states.append("네이버쇼핑 " + ("✔" if config.has_naver_open_api() else "✖"))
        states.append("검색광고 " + ("✔" if naver_ads.is_available() else "✖"))
        states.append("유튜브 " + ("✔" if youtube.is_available() else "✖"))
        self.api_label.setText("  |  ".join(states))

    def check_api_keys(self) -> None:
        missing = []
        if not config.has_naver_open_api():
            missing.append("네이버 오픈 API (쇼핑렌즈 상품 검색)")
        if not naver_ads.is_available():
            missing.append("네이버 검색광고 API (키워드 검색량)")
        if not youtube.is_available():
            missing.append("유튜브 데이터 API (튜브렌즈)")
        if not missing:
            return
        QMessageBox.information(
            self,
            "API 키 등록 안내",
            "아래 API 키가 아직 등록되지 않았습니다.\n\n- "
            + "\n- ".join(missing)
            + "\n\n[설정] 탭에서 등록하면 해당 기능을 사용할 수 있습니다.\n"
            "(메이크렌즈는 API 키 없이 바로 사용 가능합니다.)",
        )
        self.tabs.setCurrentWidget(self.settings_page)

    # ------------------------------------------------------------------
    def apply_theme(self, theme: str) -> None:
        from PySide6.QtWidgets import QApplication

        config.set("theme", theme)
        config.save()
        app = QApplication.instance()
        if app:
            app.setStyleSheet(stylesheet(theme))

    def toggle_theme(self) -> None:
        current = config.get("theme", "dark")
        self.apply_theme("light" if current == "dark" else "dark")

    def show_api_guide(self) -> None:
        QMessageBox.information(
            self,
            "API 키 발급 안내",
            "1) 네이버 오픈 API\n"
            "   developers.naver.com → 애플리케이션 등록 → 검색 API 선택\n"
            "   Client ID / Client Secret 발급\n\n"
            "2) 네이버 검색광고 API\n"
            "   manage.searchad.naver.com → 도구 → API 사용관리\n"
            "   액세스 라이선스 / 비밀키 / 고객 ID 발급\n\n"
            "3) 유튜브 데이터 API v3\n"
            "   console.cloud.google.com → API 라이브러리 → YouTube Data API v3 사용 설정\n"
            "   사용자 인증 정보 → API 키 생성\n\n"
            "발급받은 키는 [설정] 탭에 입력 후 저장하세요. 키는 이 PC에만 저장됩니다.",
        )

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"{APP_NAME} 정보",
            f"<b>{APP_NAME}</b> v{APP_VERSION}<br><br>"
            "쇼핑렌즈 · 튜브렌즈 · 메이크렌즈를 하나로 합친 올인원 프로그램입니다.<br>"
            "인증키 입력 대신 <b>회원가입 / 로그인</b> 방식으로 이용합니다.<br><br>"
            "각 기능은 네이버 오픈 API, 네이버 검색광고 API, 유튜브 데이터 API를 사용합니다.<br>"
            "수집한 데이터는 각 API 제공사의 이용약관을 따릅니다.",
        )

    # ------------------------------------------------------------------
    def _handle_logout_request(self) -> None:
        if (
            QMessageBox.question(self, "로그아웃", "로그아웃 하시겠습니까?")
            == QMessageBox.StandardButton.Yes
        ):
            auth_service.log_out()
            self._handle_logout()

    def _handle_logout(self) -> None:
        self.logged_out.emit()
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 시그니처
        config.save()
        event.accept()
