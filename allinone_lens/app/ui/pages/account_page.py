"""내 계정 탭 - 프로필, 플랜, 사용량, 로그인 기록, 즐겨찾기, 관리자."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...auth import AuthError, auth_service
from ...auth.models import PLAN_LABELS, PLAN_LIMITS
from ...db import get_conn, tx
from ..widgets.common import Card, ResultTable, primary_button, title_label
from .base import BasePage, page_layout


class AccountPage(BasePage):
    logged_out = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = page_layout(self)
        layout.addWidget(title_label("👤 내 계정", "회원 정보, 이용 플랜, 사용 기록을 관리합니다."))

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_profile_tab(), "프로필 · 플랜")
        self.tabs.addTab(self._build_security_tab(), "보안")
        self.tabs.addTab(self._build_favorites_tab(), "즐겨찾기")
        self.tabs.addTab(self._build_usage_tab(), "사용 기록")
        self.admin_tab = self._build_admin_tab()
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.status)

    # ==================================================================
    def _build_profile_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        info_card = Card()
        grid = QGridLayout(info_card)
        grid.setContentsMargins(16, 14, 16, 14)
        self.lbl_username = QLabel("-")
        self.lbl_username.setObjectName("SectionTitle")
        self.lbl_plan = QLabel("-")
        self.lbl_plan.setObjectName("Badge")
        self.lbl_joined = QLabel("-")
        self.lbl_joined.setObjectName("Hint")
        self.lbl_quota = QLabel("-")
        self.lbl_expire = QLabel("-")
        self.lbl_expire.setObjectName("Hint")

        head = QHBoxLayout()
        head.addWidget(self.lbl_username)
        head.addWidget(self.lbl_plan)
        head.addStretch()
        grid.addLayout(head, 0, 0, 1, 2)
        grid.addWidget(self.lbl_joined, 1, 0, 1, 2)
        grid.addWidget(self.lbl_expire, 2, 0, 1, 2)
        grid.addWidget(self.lbl_quota, 3, 0, 1, 2)
        layout.addWidget(info_card)

        edit_group = QGroupBox("회원 정보 수정")
        form = QFormLayout(edit_group)
        self.in_display = QLineEdit()
        self.in_phone = QLineEdit()
        self.in_email = QLineEdit()
        save_btn = primary_button("저장")
        save_btn.clicked.connect(self.save_profile)
        form.addRow("이름", self.in_display)
        form.addRow("연락처", self.in_phone)
        form.addRow("이메일", self.in_email)
        form.addRow("", save_btn)
        layout.addWidget(edit_group)

        plan_group = QGroupBox("플랜별 제공 내역")
        pg = QVBoxLayout(plan_group)
        self.plan_table = ResultTable()
        self.plan_table.setMaximumHeight(160)
        self.plan_table.set_rows(
            [
                {
                    "플랜": PLAN_LABELS[name],
                    "일일 조회 한도": limits["daily_queries"],
                    "엑셀 내보내기": "가능" if limits["export"] else "불가",
                    "순위 추적 항목": limits["rank_targets"],
                }
                for name, limits in PLAN_LIMITS.items()
            ]
        )
        pg.addWidget(self.plan_table)
        layout.addWidget(plan_group)

        buttons = QHBoxLayout()
        logout_btn = QPushButton("로그아웃")
        logout_btn.clicked.connect(self.do_logout)
        delete_btn = QPushButton("회원 탈퇴")
        delete_btn.setObjectName("Danger")
        delete_btn.clicked.connect(self.do_delete)
        buttons.addStretch()
        buttons.addWidget(delete_btn)
        buttons.addWidget(logout_btn)
        layout.addLayout(buttons)
        layout.addStretch()
        return page

    def _build_security_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        group = QGroupBox("비밀번호 변경")
        form = QFormLayout(group)
        self.pw_old = QLineEdit()
        self.pw_old.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_new = QLineEdit()
        self.pw_new.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_new2 = QLineEdit()
        self.pw_new2.setEchoMode(QLineEdit.EchoMode.Password)
        change_btn = primary_button("비밀번호 변경")
        change_btn.clicked.connect(self.change_password)
        form.addRow("현재 비밀번호", self.pw_old)
        form.addRow("새 비밀번호", self.pw_new)
        form.addRow("새 비밀번호 확인", self.pw_new2)
        form.addRow("", change_btn)
        layout.addWidget(group)

        hist_group = QGroupBox("로그인 기록")
        hg = QVBoxLayout(hist_group)
        self.login_table = ResultTable()
        hg.addWidget(self.login_table)
        refresh = QPushButton("새로고침")
        refresh.clicked.connect(self.load_login_history)
        hg.addWidget(refresh)
        layout.addWidget(hist_group, 1)
        return page

    def _build_favorites_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        self.fav_table = ResultTable()
        layout.addWidget(self.fav_table, 1)
        row = QHBoxLayout()
        row.addStretch()
        delete = QPushButton("선택 삭제")
        delete.clicked.connect(self.delete_favorite)
        refresh = QPushButton("새로고침")
        refresh.clicked.connect(self.load_favorites)
        row.addWidget(delete)
        row.addWidget(refresh)
        layout.addLayout(row)
        return page

    def _build_usage_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        self.usage_table = ResultTable()
        layout.addWidget(self.usage_table, 1)
        refresh = QPushButton("새로고침")
        refresh.clicked.connect(self.load_usage)
        layout.addWidget(refresh)
        return page

    def _build_admin_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        card = Card()
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        self.adm_plan = QComboBox()
        self.adm_plan.addItems(PLAN_LABELS.keys())
        self.adm_days = QSpinBox()
        self.adm_days.setRange(0, 3650)
        self.adm_days.setValue(30)
        self.adm_days.setSuffix(" 일 (0=무기한)")
        apply_btn = primary_button("선택 회원 플랜 적용")
        apply_btn.clicked.connect(self.apply_plan)
        toggle_btn = QPushButton("활성/정지 전환")
        toggle_btn.clicked.connect(self.toggle_active)
        refresh = QPushButton("새로고침")
        refresh.clicked.connect(self.load_users)
        row.addWidget(QLabel("플랜"))
        row.addWidget(self.adm_plan)
        row.addWidget(self.adm_days)
        row.addStretch()
        row.addWidget(refresh)
        row.addWidget(toggle_btn)
        row.addWidget(apply_btn)
        layout.addWidget(card)

        self.users_table = ResultTable()
        layout.addWidget(self.users_table, 1)
        return page

    # ==================================================================
    def on_login(self) -> None:
        user = auth_service.refresh()
        if not user:
            return
        self.lbl_username.setText(f"{user.display_name} ({user.username})")
        self.lbl_plan.setText(user.plan_label)
        self.lbl_joined.setText(
            f"가입일 {user.created_at[:10]}   ·   최근 로그인 "
            f"{(user.last_login_at or '-')[:19].replace('T', ' ')}"
        )
        days = user.days_left()
        if user.plan == "free":
            self.lbl_expire.setText("무료 플랜 이용 중입니다.")
        elif days is None:
            self.lbl_expire.setText(f"{user.plan_label} 플랜 (무기한)")
        else:
            self.lbl_expire.setText(f"{user.plan_label} 플랜 · 남은 기간 {days}일")

        limits = PLAN_LIMITS[user.effective_plan()]
        used = auth_service.today_usage()
        self.lbl_quota.setText(
            f"오늘 사용량 {used:,} / {limits['daily_queries']:,}회   ·   "
            f"엑셀 내보내기 {'가능' if limits['export'] else '불가'}   ·   "
            f"순위추적 최대 {limits['rank_targets']}개"
        )

        self.in_display.setText(user.display_name)
        self.in_phone.setText(user.phone)
        self.in_email.setText(user.email)

        self.load_login_history()
        self.load_favorites()
        self.load_usage()

        has_admin = self.tabs.indexOf(self.admin_tab) >= 0
        if user.is_admin and not has_admin:
            self.tabs.addTab(self.admin_tab, "관리자")
        elif not user.is_admin and has_admin:
            self.tabs.removeTab(self.tabs.indexOf(self.admin_tab))
        if user.is_admin:
            self.load_users()

    def save_profile(self) -> None:
        try:
            auth_service.update_profile(
                self.in_display.text(), self.in_phone.text(), self.in_email.text()
            )
        except AuthError as exc:
            QMessageBox.warning(self, "오류", str(exc))
            return
        QMessageBox.information(self, "완료", "회원 정보가 저장되었습니다.")
        self.on_login()

    def change_password(self) -> None:
        try:
            auth_service.change_password(
                self.pw_old.text(), self.pw_new.text(), self.pw_new2.text()
            )
        except AuthError as exc:
            QMessageBox.warning(self, "오류", str(exc))
            return
        for field in (self.pw_old, self.pw_new, self.pw_new2):
            field.clear()
        QMessageBox.information(
            self, "완료", "비밀번호가 변경되었습니다. 다른 기기의 로그인은 해제되었습니다."
        )

    def do_logout(self) -> None:
        if QMessageBox.question(self, "로그아웃", "로그아웃 하시겠습니까?") != QMessageBox.StandardButton.Yes:
            return
        auth_service.log_out()
        self.logged_out.emit()

    def do_delete(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        pw, ok = QInputDialog.getText(
            self,
            "회원 탈퇴",
            "탈퇴하면 모든 데이터가 삭제되며 복구할 수 없습니다.\n비밀번호를 입력하세요.",
            QLineEdit.EchoMode.Password,
        )
        if not ok or not pw:
            return
        try:
            auth_service.delete_account(pw)
        except AuthError as exc:
            QMessageBox.warning(self, "오류", str(exc))
            return
        QMessageBox.information(self, "탈퇴 완료", "그동안 이용해 주셔서 감사합니다.")
        self.logged_out.emit()

    # ------------------------------------------------------------------
    def load_login_history(self) -> None:
        rows = auth_service.login_history()
        self.login_table.set_rows(
            [
                {
                    "시각": r["at"][:19].replace("T", " "),
                    "결과": "성공" if r["success"] else "실패",
                    "사유": r["reason"] or "-",
                }
                for r in rows
            ]
        )

    def load_favorites(self) -> None:
        user = auth_service.current_user
        if not user:
            return
        rows = get_conn().execute(
            "SELECT * FROM favorites WHERE user_id=? ORDER BY id DESC", (user.id,)
        ).fetchall()
        kinds = {"shopping_keyword": "쇼핑 키워드", "youtube_channel": "유튜브 채널"}
        self.fav_table.set_rows(
            [
                {
                    "ID": r["id"],
                    "종류": kinds.get(r["kind"], r["kind"]),
                    "값": r["value"],
                    "메모": r["memo"],
                    "추가일": r["at"][:10],
                }
                for r in rows
            ]
        )

    def delete_favorite(self) -> None:
        row = self.fav_table.current_row_data()
        if not row:
            return
        with tx() as conn:
            conn.execute("DELETE FROM favorites WHERE id=?", (row["ID"],))
        self.load_favorites()

    def load_usage(self) -> None:
        user = auth_service.current_user
        if not user:
            return
        rows = get_conn().execute(
            "SELECT * FROM usage_log WHERE user_id=? ORDER BY id DESC LIMIT 300", (user.id,)
        ).fetchall()
        self.usage_table.set_rows(
            [
                {
                    "시각": r["at"][:19].replace("T", " "),
                    "기능": r["feature"],
                    "상세": r["detail"],
                }
                for r in rows
            ]
        )

    # ------------------------------------------------------------------
    def load_users(self) -> None:
        users = auth_service.list_users()
        self.users_table.set_rows(
            [
                {
                    "ID": u.id,
                    "아이디": u.username,
                    "이메일": u.email,
                    "이름": u.display_name,
                    "플랜": u.plan_label,
                    "만료": (u.plan_expires or "무기한")[:10],
                    "상태": "정상" if u.is_active else "정지",
                    "권한": "관리자" if u.is_admin else "일반",
                    "가입일": u.created_at[:10],
                }
                for u in users
            ]
        )

    def apply_plan(self) -> None:
        row = self.users_table.current_row_data()
        if not row:
            QMessageBox.information(self, "안내", "회원을 선택하세요.")
            return
        days = self.adm_days.value() or None
        auth_service.set_plan(row["ID"], self.adm_plan.currentText(), days)
        self.load_users()
        self.info(f"{row['아이디']} 플랜을 변경했습니다.")

    def toggle_active(self) -> None:
        row = self.users_table.current_row_data()
        if not row:
            return
        auth_service.set_active(row["ID"], row["상태"] != "정상")
        self.load_users()
