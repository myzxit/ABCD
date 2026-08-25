"""로그인 창 (기존 인증키 입력창 대체)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION
from ..auth import AuthError, auth_service
from ..config import config
from .signup_dialog import SignupDialog
from .widgets.common import Card, hline, link_button, primary_button


class LoginWindow(QDialog):
    logged_in = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} 로그인")
        self.setFixedSize(420, 560)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._build()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 28, 28, 24)
        outer.setSpacing(14)

        logo = QLabel("🔍")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("font-size: 44px;")
        outer.addWidget(logo)

        title = QLabel(APP_NAME)
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(title)

        subtitle = QLabel("쇼핑렌즈 · 튜브렌즈 · 메이크렌즈 올인원")
        subtitle.setObjectName("Subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(subtitle)

        outer.addSpacing(6)

        card = Card()
        form = QVBoxLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(10)

        self.username = QLineEdit()
        self.username.setPlaceholderText("아이디 또는 이메일")
        self.username.returnPressed.connect(self._focus_password)

        self.password = QLineEdit()
        self.password.setPlaceholderText("비밀번호")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.returnPressed.connect(self.do_login)

        show_pw = QCheckBox("비밀번호 표시")
        show_pw.toggled.connect(
            lambda on: self.password.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )

        self.remember = QCheckBox("자동 로그인")
        self.remember.setChecked(bool(config.get("remember_me")))

        form.addWidget(self.username)
        form.addWidget(self.password)
        row = QHBoxLayout()
        row.addWidget(show_pw)
        row.addStretch()
        row.addWidget(self.remember)
        form.addLayout(row)

        self.error = QLabel("")
        self.error.setObjectName("Error")
        self.error.setWordWrap(True)
        self.error.hide()
        form.addWidget(self.error)

        self.login_btn = primary_button("로그인")
        self.login_btn.setMinimumHeight(40)
        self.login_btn.clicked.connect(self.do_login)
        form.addWidget(self.login_btn)

        outer.addWidget(card)

        signup_btn = QPushButton("회원가입")
        signup_btn.setMinimumHeight(38)
        signup_btn.clicked.connect(self.open_signup)
        outer.addWidget(signup_btn)

        outer.addWidget(hline())

        helper = QHBoxLayout()
        find_id = link_button("아이디 찾기")
        find_id.clicked.connect(self.find_id)
        find_pw = link_button("비밀번호 재설정")
        find_pw.clicked.connect(self.reset_password)
        helper.addStretch()
        helper.addWidget(find_id)
        helper.addWidget(QLabel("|"))
        helper.addWidget(find_pw)
        helper.addStretch()
        outer.addLayout(helper)

        outer.addStretch()
        ver = QLabel(f"v{APP_VERSION}   ·   인증키 없이 회원 계정으로 이용합니다")
        ver.setObjectName("Hint")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(ver)

        self.username.setFocus()

    # ------------------------------------------------------------------
    def _focus_password(self) -> None:
        self.password.setFocus()

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()

    def do_login(self) -> None:
        self.error.hide()
        self.login_btn.setEnabled(False)
        try:
            config.set("remember_me", self.remember.isChecked())
            config.set("auto_login", self.remember.isChecked())
            config.save()
            user = auth_service.log_in(
                self.username.text(), self.password.text(), remember=self.remember.isChecked()
            )
        except AuthError as exc:
            self._show_error(str(exc))
            self.password.selectAll()
            self.password.setFocus()
            return
        except Exception as exc:  # noqa: BLE001
            self._show_error(f"로그인 처리 중 오류: {exc}")
            return
        finally:
            self.login_btn.setEnabled(True)

        self.logged_in.emit(user)
        self.accept()

    def open_signup(self) -> None:
        dialog = SignupDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.created_username:
            self.username.setText(dialog.created_username)
            self.password.setFocus()
            QMessageBox.information(
                self, "가입 완료", "회원가입이 완료되었습니다. 로그인해 주세요."
            )

    def find_id(self) -> None:
        dialog = _FindIdDialog(self)
        dialog.exec()

    def reset_password(self) -> None:
        dialog = _ResetPasswordDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            QMessageBox.information(self, "완료", "비밀번호가 변경되었습니다. 다시 로그인해 주세요.")


class _FindIdDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("아이디 찾기")
        self.setFixedWidth(360)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(QLabel("가입 시 사용한 이메일을 입력하세요."))
        self.email = QLineEdit()
        self.email.setPlaceholderText("example@mail.com")
        layout.addWidget(self.email)
        self.result = QLabel("")
        self.result.setObjectName("Success")
        layout.addWidget(self.result)
        btn = primary_button("찾기")
        btn.clicked.connect(self._find)
        layout.addWidget(btn)

    def _find(self) -> None:
        try:
            masked = auth_service.find_username_by_email(self.email.text())
        except AuthError as exc:
            self.result.setObjectName("Error")
            self.result.setStyleSheet("color:#FF6B6B;")
            self.result.setText(str(exc))
            return
        self.result.setStyleSheet("color:#3ECF8E;")
        self.result.setText(f"회원님의 아이디: {masked}")


class _ResetPasswordDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("비밀번호 재설정")
        self.setFixedWidth(380)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        info = QLabel("아이디와 가입 이메일이 일치하면 새 비밀번호로 변경됩니다.")
        info.setObjectName("Hint")
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.username = QLineEdit()
        self.email = QLineEdit()
        self.new_pw = QLineEdit()
        self.new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pw2 = QLineEdit()
        self.new_pw2.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("아이디", self.username)
        form.addRow("이메일", self.email)
        form.addRow("새 비밀번호", self.new_pw)
        form.addRow("새 비밀번호 확인", self.new_pw2)
        layout.addLayout(form)

        self.error = QLabel("")
        self.error.setObjectName("Error")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)

        btn = primary_button("변경하기")
        btn.clicked.connect(self._reset)
        layout.addWidget(btn)

    def _reset(self) -> None:
        if self.new_pw.text() != self.new_pw2.text():
            self.error.setText("새 비밀번호가 서로 일치하지 않습니다.")
            return
        try:
            auth_service.reset_password_with_email(
                self.username.text(), self.email.text(), self.new_pw.text()
            )
        except AuthError as exc:
            self.error.setText(str(exc))
            return
        self.accept()
