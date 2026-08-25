"""올인원 렌즈 실행 진입점.

쇼핑렌즈 · 튜브렌즈 · 메이크렌즈를 하나로 합친 프로그램.
기존 인증키 방식 대신 회원가입 / 로그인으로 이용합니다.

실행:  python main.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app import APP_NAME, APP_VERSION  # noqa: E402
from app.auth import auth_service  # noqa: E402
from app.config import config  # noqa: E402
from app.db import init_db  # noqa: E402
from app.ui.login_window import LoginWindow  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.style import stylesheet  # noqa: E402


class Application:
    """로그인 → 메인 윈도우 흐름을 관리."""

    def __init__(self) -> None:
        self.app = QApplication(sys.argv)
        self.app.setApplicationName(APP_NAME)
        self.app.setApplicationVersion(APP_VERSION)
        self.app.setStyleSheet(stylesheet(config.get("theme", "dark")))
        self.window: MainWindow | None = None

    def run(self) -> int:
        init_db()

        # 자동 로그인 시도 (저장된 세션 토큰)
        if auth_service.try_auto_login() is None and not self.show_login():
            return 0

        self.show_main()
        return self.app.exec()

    def show_login(self) -> bool:
        login = LoginWindow()
        return login.exec() == QDialog.DialogCode.Accepted

    def show_main(self) -> None:
        self.window = MainWindow()
        self.window.logged_out.connect(self.restart_login)
        self.window.show()
        self.window.on_login()

    def restart_login(self) -> None:
        """로그아웃 후 다시 로그인 창으로."""
        self.window = None
        if self.show_login():
            self.show_main()
        else:
            self.app.quit()


def main() -> int:
    return Application().run()


if __name__ == "__main__":
    raise SystemExit(main())
