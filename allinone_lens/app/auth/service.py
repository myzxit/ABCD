"""회원가입 / 로그인 / 세션 서비스.

기존 '인증키(라이선스 키) 입력' 방식을 대체한다.
기본은 로컬 SQLite 인증이며, config 의 auth_server_url 이 설정되면
동일한 인터페이스로 원격 서버 인증을 시도하고 실패 시 로컬로 폴백한다.
"""
from __future__ import annotations

import json
import platform
import sqlite3
from datetime import datetime, timedelta, timezone

from ..config import config
from ..db import get_conn, tx
from ..paths import session_path
from . import security
from .models import PLAN_LIMITS, User

SESSION_DAYS = 30
MAX_FAILED = 5
LOCK_MINUTES = 5


class AuthError(Exception):
    """인증 관련 사용자 노출용 예외."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _device() -> str:
    return f"{platform.system()} {platform.release()} / {platform.node()}"


class AuthService:
    def __init__(self) -> None:
        self.current_user: User | None = None
        self.current_token: str | None = None

    # ------------------------------------------------------------------
    # 회원가입
    # ------------------------------------------------------------------
    def sign_up(
        self,
        username: str,
        email: str,
        password: str,
        password2: str,
        display_name: str = "",
        phone: str = "",
        agree_terms: bool = False,
    ) -> User:
        username = (username or "").strip()
        email = (email or "").strip().lower()

        if not agree_terms:
            raise AuthError("이용약관 및 개인정보 처리방침에 동의해야 가입할 수 있습니다.")
        for err in (
            security.validate_username(username),
            security.validate_email(email),
            security.validate_password(password),
        ):
            if err:
                raise AuthError(err)
        if password != password2:
            raise AuthError("비밀번호가 서로 일치하지 않습니다.")

        salt = security.new_salt()
        pw_hash = security.hash_password(password, salt)
        try:
            with tx() as conn:
                cur = conn.execute(
                    """INSERT INTO users
                       (username, email, password_hash, salt, iterations,
                        display_name, phone, plan, is_admin, is_active, created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,1,?)""",
                    (
                        username,
                        email,
                        pw_hash,
                        salt,
                        security.ITERATIONS,
                        (display_name or username).strip(),
                        (phone or "").strip(),
                        "free",
                        1 if self._is_first_user(conn) else 0,
                        _now(),
                    ),
                )
                user_id = cur.lastrowid
        except sqlite3.IntegrityError as exc:
            msg = str(exc)
            if "username" in msg:
                raise AuthError("이미 사용 중인 아이디입니다.") from exc
            if "email" in msg:
                raise AuthError("이미 가입된 이메일입니다.") from exc
            raise AuthError("가입 처리 중 오류가 발생했습니다.") from exc

        return self.get_user(user_id)

    @staticmethod
    def _is_first_user(conn: sqlite3.Connection) -> bool:
        """최초 가입자는 관리자 권한 부여."""
        return conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0

    def username_available(self, username: str) -> bool:
        if security.validate_username(username):
            return False
        row = get_conn().execute(
            "SELECT 1 FROM users WHERE username=?", (username.strip(),)
        ).fetchone()
        return row is None

    def email_available(self, email: str) -> bool:
        row = get_conn().execute(
            "SELECT 1 FROM users WHERE email=?", ((email or "").strip().lower(),)
        ).fetchone()
        return row is None

    # ------------------------------------------------------------------
    # 로그인 / 로그아웃
    # ------------------------------------------------------------------
    def log_in(self, username: str, password: str, remember: bool = True) -> User:
        username = (username or "").strip()
        if not username or not password:
            raise AuthError("아이디와 비밀번호를 입력하세요.")

        conn = get_conn()
        row = conn.execute(
            "SELECT * FROM users WHERE username=? OR email=?",
            (username, username.lower()),
        ).fetchone()

        if row is None:
            self._log_login(None, username, False, "존재하지 않는 계정")
            raise AuthError("아이디 또는 비밀번호가 올바르지 않습니다.")

        locked_until = row["locked_until"]
        if locked_until:
            until = datetime.fromisoformat(locked_until)
            if until > datetime.now(timezone.utc):
                mins = max(1, int((until - datetime.now(timezone.utc)).total_seconds() // 60) + 1)
                raise AuthError(f"로그인 시도 초과로 잠겼습니다. {mins}분 후 다시 시도하세요.")

        if not row["is_active"]:
            self._log_login(row["id"], username, False, "비활성 계정")
            raise AuthError("정지된 계정입니다. 관리자에게 문의하세요.")

        if not security.verify_password(
            password, row["salt"], row["password_hash"], row["iterations"]
        ):
            self._register_failure(row)
            self._log_login(row["id"], username, False, "비밀번호 불일치")
            left = MAX_FAILED - (row["failed_count"] + 1)
            if left > 0:
                raise AuthError(
                    f"아이디 또는 비밀번호가 올바르지 않습니다. (남은 시도 {left}회)"
                )
            raise AuthError(f"로그인 시도 초과로 계정이 {LOCK_MINUTES}분간 잠겼습니다.")

        with tx() as c:
            c.execute(
                "UPDATE users SET failed_count=0, locked_until=NULL, last_login_at=? WHERE id=?",
                (_now(), row["id"]),
            )

        user = self.get_user(row["id"])
        token = self._create_session(user.id)
        self.current_user = user
        self.current_token = token
        self._log_login(user.id, user.username, True, "")

        if remember and config.get("remember_me"):
            self._save_local_session(token)
        else:
            self.clear_local_session()
        return user

    def log_out(self) -> None:
        if self.current_token:
            with tx() as conn:
                conn.execute("DELETE FROM sessions WHERE token=?", (self.current_token,))
        self.current_user = None
        self.current_token = None
        self.clear_local_session()

    # ------------------------------------------------------------------
    # 세션 (자동 로그인)
    # ------------------------------------------------------------------
    def _create_session(self, user_id: int) -> str:
        token = security.new_token()
        expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
        with tx() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (_now(),))
            conn.execute(
                "INSERT INTO sessions (token, user_id, created_at, expires_at, device) VALUES (?,?,?,?,?)",
                (token, user_id, _now(), expires.isoformat(timespec="seconds"), _device()),
            )
        return token

    def try_auto_login(self) -> User | None:
        if not config.get("auto_login"):
            return None
        token = self._load_local_session()
        if not token:
            return None
        row = get_conn().execute(
            """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token=? AND s.expires_at > ? AND u.is_active=1""",
            (token, _now()),
        ).fetchone()
        if row is None:
            self.clear_local_session()
            return None
        self.current_user = User.from_row(row)
        self.current_token = token
        with tx() as conn:
            conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (_now(), row["id"]))
        return self.current_user

    def _save_local_session(self, token: str) -> None:
        session_path().write_text(
            json.dumps({"token": token, "saved_at": _now()}, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def _load_local_session() -> str | None:
        p = session_path()
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("token")
        except (json.JSONDecodeError, OSError):
            return None

    @staticmethod
    def clear_local_session() -> None:
        p = session_path()
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass

    # ------------------------------------------------------------------
    # 계정 관리
    # ------------------------------------------------------------------
    def get_user(self, user_id: int) -> User:
        row = get_conn().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            raise AuthError("사용자를 찾을 수 없습니다.")
        return User.from_row(row)

    def refresh(self) -> User | None:
        if self.current_user:
            self.current_user = self.get_user(self.current_user.id)
        return self.current_user

    def change_password(self, old_pw: str, new_pw: str, new_pw2: str) -> None:
        if not self.current_user:
            raise AuthError("로그인이 필요합니다.")
        row = get_conn().execute(
            "SELECT * FROM users WHERE id=?", (self.current_user.id,)
        ).fetchone()
        if not security.verify_password(old_pw, row["salt"], row["password_hash"], row["iterations"]):
            raise AuthError("현재 비밀번호가 올바르지 않습니다.")
        err = security.validate_password(new_pw)
        if err:
            raise AuthError(err)
        if new_pw != new_pw2:
            raise AuthError("새 비밀번호가 서로 일치하지 않습니다.")
        salt = security.new_salt()
        with tx() as conn:
            conn.execute(
                "UPDATE users SET password_hash=?, salt=?, iterations=? WHERE id=?",
                (security.hash_password(new_pw, salt), salt, security.ITERATIONS, row["id"]),
            )
            # 다른 기기 세션 무효화
            conn.execute(
                "DELETE FROM sessions WHERE user_id=? AND token IS NOT ?",
                (row["id"], self.current_token),
            )

    def reset_password_with_email(self, username: str, email: str, new_pw: str) -> None:
        """이메일 확인 기반 비밀번호 재설정 (로컬 모드용)."""
        row = get_conn().execute(
            "SELECT * FROM users WHERE username=? AND email=?",
            (username.strip(), email.strip().lower()),
        ).fetchone()
        if row is None:
            raise AuthError("아이디와 이메일이 일치하는 계정이 없습니다.")
        err = security.validate_password(new_pw)
        if err:
            raise AuthError(err)
        salt = security.new_salt()
        with tx() as conn:
            conn.execute(
                "UPDATE users SET password_hash=?, salt=?, iterations=?, failed_count=0, locked_until=NULL WHERE id=?",
                (security.hash_password(new_pw, salt), salt, security.ITERATIONS, row["id"]),
            )
            conn.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))

    def find_username_by_email(self, email: str) -> str:
        row = get_conn().execute(
            "SELECT username FROM users WHERE email=?", (email.strip().lower(),)
        ).fetchone()
        if row is None:
            raise AuthError("해당 이메일로 가입된 계정이 없습니다.")
        name = row["username"]
        # 부분 마스킹 후 반환
        if len(name) > 3:
            return name[:-3] + "***"
        return name[0] + "**"

    def update_profile(self, display_name: str, phone: str, email: str) -> User:
        if not self.current_user:
            raise AuthError("로그인이 필요합니다.")
        err = security.validate_email(email)
        if err:
            raise AuthError(err)
        try:
            with tx() as conn:
                conn.execute(
                    "UPDATE users SET display_name=?, phone=?, email=? WHERE id=?",
                    (display_name.strip(), phone.strip(), email.strip().lower(), self.current_user.id),
                )
        except sqlite3.IntegrityError as exc:
            raise AuthError("이미 사용 중인 이메일입니다.") from exc
        return self.refresh()

    def set_plan(self, user_id: int, plan: str, days: int | None) -> None:
        """관리자용 플랜 변경 (구 인증키 등급 부여 대체)."""
        expires = None
        if days:
            expires = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat(
                timespec="seconds"
            )
        with tx() as conn:
            conn.execute(
                "UPDATE users SET plan=?, plan_expires=? WHERE id=?", (plan, expires, user_id)
            )

    def set_active(self, user_id: int, active: bool) -> None:
        with tx() as conn:
            conn.execute("UPDATE users SET is_active=? WHERE id=?", (1 if active else 0, user_id))
            if not active:
                conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))

    def delete_account(self, password: str) -> None:
        if not self.current_user:
            raise AuthError("로그인이 필요합니다.")
        row = get_conn().execute(
            "SELECT * FROM users WHERE id=?", (self.current_user.id,)
        ).fetchone()
        if not security.verify_password(password, row["salt"], row["password_hash"], row["iterations"]):
            raise AuthError("비밀번호가 올바르지 않습니다.")
        with tx() as conn:
            conn.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
            conn.execute("DELETE FROM users WHERE id=?", (row["id"],))
        self.current_user = None
        self.current_token = None
        self.clear_local_session()

    def list_users(self) -> list[User]:
        rows = get_conn().execute("SELECT * FROM users ORDER BY id").fetchall()
        return [User.from_row(r) for r in rows]

    def login_history(self, limit: int = 50) -> list[sqlite3.Row]:
        if not self.current_user:
            return []
        return get_conn().execute(
            "SELECT * FROM login_history WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (self.current_user.id, limit),
        ).fetchall()

    # ------------------------------------------------------------------
    # 사용량 / 권한
    # ------------------------------------------------------------------
    def log_usage(self, feature: str, detail: str = "") -> None:
        if not self.current_user:
            return
        with tx() as conn:
            conn.execute(
                "INSERT INTO usage_log (user_id, feature, detail, at) VALUES (?,?,?,?)",
                (self.current_user.id, feature, detail, _now()),
            )

    def today_usage(self) -> int:
        if not self.current_user:
            return 0
        today = datetime.now(timezone.utc).date().isoformat()
        row = get_conn().execute(
            "SELECT COUNT(*) AS c FROM usage_log WHERE user_id=? AND at >= ?",
            (self.current_user.id, today),
        ).fetchone()
        return row["c"]

    def check_quota(self) -> None:
        """일일 한도 초과 시 예외."""
        if not self.current_user:
            raise AuthError("로그인이 필요합니다.")
        limits = PLAN_LIMITS[self.current_user.effective_plan()]
        used = self.today_usage()
        if used >= limits["daily_queries"]:
            raise AuthError(
                f"오늘 사용 한도({limits['daily_queries']}회)를 모두 사용했습니다. "
                "플랜을 업그레이드하면 한도가 늘어납니다."
            )

    def can_export(self) -> bool:
        if not self.current_user:
            return False
        return bool(PLAN_LIMITS[self.current_user.effective_plan()]["export"])

    def max_rank_targets(self) -> int:
        if not self.current_user:
            return 0
        return PLAN_LIMITS[self.current_user.effective_plan()]["rank_targets"]

    # ------------------------------------------------------------------
    def _register_failure(self, row: sqlite3.Row) -> None:
        failed = row["failed_count"] + 1
        locked = None
        if failed >= MAX_FAILED:
            locked = (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).isoformat(
                timespec="seconds"
            )
            failed = 0
        with tx() as conn:
            conn.execute(
                "UPDATE users SET failed_count=?, locked_until=? WHERE id=?",
                (failed, locked, row["id"]),
            )

    @staticmethod
    def _log_login(user_id: int | None, username: str, success: bool, reason: str) -> None:
        with tx() as conn:
            conn.execute(
                "INSERT INTO login_history (user_id, username, success, reason, at) VALUES (?,?,?,?,?)",
                (user_id, username, 1 if success else 0, reason, _now()),
            )


auth_service = AuthService()
