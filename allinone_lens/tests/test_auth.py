"""회원가입 / 로그인 / 플랜 로직 테스트."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path


class AuthTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.mkdtemp(prefix="lens_test_")
        os.environ["ALLINONE_LENS_HOME"] = cls.tmp

        from app.db import init_db

        init_db()

    def setUp(self) -> None:
        from app.auth import auth_service
        from app.db import tx

        with tx() as conn:
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM users")
            conn.execute("DELETE FROM usage_log")
            conn.execute("DELETE FROM login_history")
        auth_service.current_user = None
        auth_service.current_token = None
        auth_service.clear_local_session()

    # ------------------------------------------------------------------
    def test_signup_and_login(self) -> None:
        from app.auth import auth_service

        user = auth_service.sign_up(
            "tester01", "tester@example.com", "pass1234", "pass1234", agree_terms=True
        )
        self.assertEqual(user.username, "tester01")
        self.assertEqual(user.plan, "free")
        self.assertTrue(user.is_admin, "최초 가입자는 관리자여야 함")

        logged = auth_service.log_in("tester01", "pass1234", remember=False)
        self.assertEqual(logged.id, user.id)
        self.assertIsNotNone(auth_service.current_token)

    def test_login_with_email(self) -> None:
        from app.auth import auth_service

        auth_service.sign_up(
            "tester02", "mail@example.com", "pass1234", "pass1234", agree_terms=True
        )
        user = auth_service.log_in("mail@example.com", "pass1234", remember=False)
        self.assertEqual(user.username, "tester02")

    def test_password_is_hashed(self) -> None:
        from app.auth import auth_service
        from app.db import get_conn

        auth_service.sign_up(
            "tester03", "h@example.com", "pass1234", "pass1234", agree_terms=True
        )
        row = get_conn().execute(
            "SELECT password_hash, salt FROM users WHERE username='tester03'"
        ).fetchone()
        self.assertNotIn("pass1234", row["password_hash"])
        self.assertEqual(len(row["password_hash"]), 64)
        self.assertTrue(row["salt"])

    def test_duplicate_rejected(self) -> None:
        from app.auth import AuthError, auth_service

        auth_service.sign_up(
            "dupuser", "dup@example.com", "pass1234", "pass1234", agree_terms=True
        )
        with self.assertRaises(AuthError):
            auth_service.sign_up(
                "dupuser", "other@example.com", "pass1234", "pass1234", agree_terms=True
            )
        with self.assertRaises(AuthError):
            auth_service.sign_up(
                "otheruser", "dup@example.com", "pass1234", "pass1234", agree_terms=True
            )

    def test_validation_rules(self) -> None:
        from app.auth import AuthError, auth_service

        cases = [
            ("ab", "v@example.com", "pass1234", "pass1234", True),      # 짧은 아이디
            ("validid", "not-an-email", "pass1234", "pass1234", True),  # 이메일 형식
            ("validid", "v@example.com", "short1", "short1", True),     # 짧은 비밀번호
            ("validid", "v@example.com", "onlyletters", "onlyletters", True),  # 숫자 없음
            ("validid", "v@example.com", "pass1234", "pass9999", True), # 불일치
            ("validid", "v@example.com", "pass1234", "pass1234", False),# 약관 미동의
        ]
        for username, email, pw, pw2, agree in cases:
            with self.subTest(username=username, email=email):
                with self.assertRaises(AuthError):
                    auth_service.sign_up(username, email, pw, pw2, agree_terms=agree)

    def test_wrong_password_and_lockout(self) -> None:
        from app.auth import AuthError, auth_service

        auth_service.sign_up(
            "locktest", "l@example.com", "pass1234", "pass1234", agree_terms=True
        )
        for _ in range(5):
            with self.assertRaises(AuthError):
                auth_service.log_in("locktest", "wrongpw1", remember=False)
        # 잠금 상태에서는 올바른 비밀번호도 거부
        with self.assertRaises(AuthError) as ctx:
            auth_service.log_in("locktest", "pass1234", remember=False)
        self.assertIn("잠", str(ctx.exception))

    def test_auto_login_session(self) -> None:
        from app.auth import auth_service
        from app.config import config

        config.set("auto_login", True)
        config.set("remember_me", True)
        auth_service.sign_up(
            "sesstest", "s@example.com", "pass1234", "pass1234", agree_terms=True
        )
        auth_service.log_in("sesstest", "pass1234", remember=True)

        auth_service.current_user = None
        auth_service.current_token = None
        restored = auth_service.try_auto_login()
        self.assertIsNotNone(restored)
        self.assertEqual(restored.username, "sesstest")

        auth_service.log_out()
        self.assertIsNone(auth_service.try_auto_login())

    def test_change_password(self) -> None:
        from app.auth import AuthError, auth_service

        auth_service.sign_up(
            "pwchange", "p@example.com", "pass1234", "pass1234", agree_terms=True
        )
        auth_service.log_in("pwchange", "pass1234", remember=False)
        auth_service.change_password("pass1234", "newpass99", "newpass99")

        with self.assertRaises(AuthError):
            auth_service.log_in("pwchange", "pass1234", remember=False)
        user = auth_service.log_in("pwchange", "newpass99", remember=False)
        self.assertEqual(user.username, "pwchange")

    def test_reset_password(self) -> None:
        from app.auth import AuthError, auth_service

        auth_service.sign_up(
            "resetme", "r@example.com", "pass1234", "pass1234", agree_terms=True
        )
        with self.assertRaises(AuthError):
            auth_service.reset_password_with_email("resetme", "wrong@example.com", "newpass11")
        auth_service.reset_password_with_email("resetme", "r@example.com", "newpass11")
        self.assertTrue(auth_service.log_in("resetme", "newpass11", remember=False))

    def test_plan_limits_and_quota(self) -> None:
        from app.auth import AuthError, auth_service

        user = auth_service.sign_up(
            "quota", "q@example.com", "pass1234", "pass1234", agree_terms=True
        )
        auth_service.log_in("quota", "pass1234", remember=False)

        self.assertFalse(auth_service.can_export(), "무료 플랜은 내보내기 불가")
        auth_service.check_quota()  # 한도 내에서는 통과

        for _ in range(50):
            auth_service.log_usage("테스트")
        with self.assertRaises(AuthError):
            auth_service.check_quota()

        auth_service.set_plan(user.id, "pro", 30)
        auth_service.refresh()
        self.assertTrue(auth_service.can_export())
        auth_service.check_quota()  # 프로 플랜 한도로 다시 통과

    def test_expired_plan_falls_back_to_free(self) -> None:
        from datetime import datetime, timedelta, timezone

        from app.auth import auth_service
        from app.db import tx

        user = auth_service.sign_up(
            "expired", "e@example.com", "pass1234", "pass1234", agree_terms=True
        )
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
        with tx() as conn:
            conn.execute(
                "UPDATE users SET plan='pro', plan_expires=? WHERE id=?", (past, user.id)
            )
        auth_service.log_in("expired", "pass1234", remember=False)
        self.assertFalse(auth_service.current_user.plan_active())
        self.assertEqual(auth_service.current_user.effective_plan(), "free")
        self.assertFalse(auth_service.can_export())

    def test_inactive_account_blocked(self) -> None:
        from app.auth import AuthError, auth_service

        user = auth_service.sign_up(
            "banned", "b@example.com", "pass1234", "pass1234", agree_terms=True
        )
        auth_service.set_active(user.id, False)
        with self.assertRaises(AuthError):
            auth_service.log_in("banned", "pass1234", remember=False)

    def test_delete_account(self) -> None:
        from app.auth import AuthError, auth_service

        auth_service.sign_up(
            "byebye", "d@example.com", "pass1234", "pass1234", agree_terms=True
        )
        auth_service.log_in("byebye", "pass1234", remember=False)
        with self.assertRaises(AuthError):
            auth_service.delete_account("wrongpw1")
        auth_service.delete_account("pass1234")
        self.assertIsNone(auth_service.current_user)
        with self.assertRaises(AuthError):
            auth_service.log_in("byebye", "pass1234", remember=False)

    def test_find_username_masked(self) -> None:
        from app.auth import auth_service

        auth_service.sign_up(
            "findmyid", "f@example.com", "pass1234", "pass1234", agree_terms=True
        )
        masked = auth_service.find_username_by_email("f@example.com")
        self.assertTrue(masked.endswith("***"))
        self.assertTrue(masked.startswith("find"))


if __name__ == "__main__":
    unittest.main()
