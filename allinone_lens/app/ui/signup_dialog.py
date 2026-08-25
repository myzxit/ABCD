"""회원가입 창."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..auth import AuthError, auth_service
from ..auth import security
from .widgets.common import hline, primary_button

TERMS = """[이용약관 요약]
1. 본 프로그램은 회원 계정으로 로그인하여 이용합니다. (별도의 인증키 불필요)
2. 계정 공유 및 양도는 금지되며, 적발 시 이용이 제한될 수 있습니다.
3. 수집한 데이터는 각 오픈 API 제공사의 정책을 따르며, 상업적 재배포를 금지합니다.

[개인정보 처리방침 요약]
1. 수집 항목: 아이디, 이메일, 비밀번호(단방향 암호화), 선택 항목(이름, 연락처)
2. 이용 목적: 회원 식별, 로그인, 이용 한도 관리
3. 보관 위치: 사용자 PC 로컬 데이터베이스 (원격 서버 미설정 시)
4. 회원 탈퇴 시 즉시 파기됩니다.
"""


class SignupDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("회원가입")
        self.setFixedWidth(440)
        self.created_username: str | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel("회원가입")
        title.setObjectName("Title")
        layout.addWidget(title)
        hint = QLabel("가입 후 바로 무료 플랜으로 모든 기능을 체험할 수 있습니다.")
        hint.setObjectName("Subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addWidget(hline())

        form = QFormLayout()
        form.setSpacing(9)

        self.username = QLineEdit()
        self.username.setPlaceholderText("영문/숫자/밑줄 4~20자")
        self.username.textChanged.connect(self._check_username)
        self.username_hint = QLabel("")
        self.username_hint.setObjectName("Hint")

        self.email = QLineEdit()
        self.email.setPlaceholderText("example@mail.com")
        self.email.textChanged.connect(self._check_email)
        self.email_hint = QLabel("")
        self.email_hint.setObjectName("Hint")

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("8자 이상, 영문+숫자 포함")
        self.password.textChanged.connect(self._check_strength)

        self.strength = QProgressBar()
        self.strength.setRange(0, 4)
        self.strength.setValue(0)
        self.strength.setTextVisible(False)
        self.strength.setFixedHeight(6)
        self.strength_label = QLabel("")
        self.strength_label.setObjectName("Hint")

        self.password2 = QLineEdit()
        self.password2.setEchoMode(QLineEdit.EchoMode.Password)
        self.password2.textChanged.connect(self._check_match)
        self.match_hint = QLabel("")
        self.match_hint.setObjectName("Hint")

        self.display_name = QLineEdit()
        self.display_name.setPlaceholderText("선택 사항")
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("선택 사항 (예: 010-0000-0000)")

        form.addRow("아이디 *", self.username)
        form.addRow("", self.username_hint)
        form.addRow("이메일 *", self.email)
        form.addRow("", self.email_hint)
        form.addRow("비밀번호 *", self.password)
        form.addRow("", self.strength)
        form.addRow("", self.strength_label)
        form.addRow("비밀번호 확인 *", self.password2)
        form.addRow("", self.match_hint)
        form.addRow("이름", self.display_name)
        form.addRow("연락처", self.phone)
        layout.addLayout(form)

        self.agree = QCheckBox("이용약관 및 개인정보 처리방침에 동의합니다 (필수)")
        terms_btn = QPushButton("전문 보기")
        terms_btn.setObjectName("Link")
        terms_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        terms_btn.clicked.connect(self._show_terms)
        agree_row = QHBoxLayout()
        agree_row.addWidget(self.agree)
        agree_row.addWidget(terms_btn)
        agree_row.addStretch()
        layout.addLayout(agree_row)

        self.error = QLabel("")
        self.error.setObjectName("Error")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)

        buttons = QHBoxLayout()
        cancel = QPushButton("취소")
        cancel.clicked.connect(self.reject)
        submit = primary_button("가입하기")
        submit.setMinimumHeight(38)
        submit.clicked.connect(self._submit)
        buttons.addWidget(cancel)
        buttons.addWidget(submit, 2)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------
    def _check_username(self, text: str) -> None:
        err = security.validate_username(text)
        if err:
            self._set_hint(self.username_hint, err, ok=False)
        elif auth_service.username_available(text):
            self._set_hint(self.username_hint, "사용 가능한 아이디입니다.", ok=True)
        else:
            self._set_hint(self.username_hint, "이미 사용 중인 아이디입니다.", ok=False)

    def _check_email(self, text: str) -> None:
        err = security.validate_email(text)
        if err:
            self._set_hint(self.email_hint, err if text else "", ok=False)
        elif auth_service.email_available(text):
            self._set_hint(self.email_hint, "사용 가능한 이메일입니다.", ok=True)
        else:
            self._set_hint(self.email_hint, "이미 가입된 이메일입니다.", ok=False)

    def _check_strength(self, text: str) -> None:
        score, label = security.password_strength(text)
        self.strength.setValue(score)
        colors = {0: "#FF6B6B", 1: "#FF6B6B", 2: "#F0A93B", 3: "#3ECF8E", 4: "#3ECF8E"}
        self.strength.setStyleSheet(
            f"QProgressBar::chunk {{ background: {colors[score]}; border-radius:3px; }}"
        )
        self.strength_label.setText(f"보안 강도: {label}" if text else "")
        if self.password2.text():
            self._check_match(self.password2.text())

    def _check_match(self, text: str) -> None:
        if not text:
            self.match_hint.setText("")
            return
        if text == self.password.text():
            self._set_hint(self.match_hint, "비밀번호가 일치합니다.", ok=True)
        else:
            self._set_hint(self.match_hint, "비밀번호가 일치하지 않습니다.", ok=False)

    @staticmethod
    def _set_hint(label: QLabel, message: str, ok: bool) -> None:
        label.setText(message)
        label.setStyleSheet("color:#3ECF8E; font-size:12px;" if ok else "color:#FF6B6B; font-size:12px;")

    def _show_terms(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        box = QMessageBox(self)
        box.setWindowTitle("이용약관 / 개인정보 처리방침")
        box.setText(TERMS)
        box.exec()

    def _submit(self) -> None:
        self.error.setText("")
        try:
            user = auth_service.sign_up(
                self.username.text(),
                self.email.text(),
                self.password.text(),
                self.password2.text(),
                display_name=self.display_name.text(),
                phone=self.phone.text(),
                agree_terms=self.agree.isChecked(),
            )
        except AuthError as exc:
            self.error.setText(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.error.setText(f"가입 처리 중 오류: {exc}")
            return
        self.created_username = user.username
        self.accept()
