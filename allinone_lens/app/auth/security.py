"""비밀번호 해싱 / 토큰 생성 유틸 (인증키 방식 대체)."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets

ITERATIONS = 200_000
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{4,20}$")


def new_salt() -> str:
    return secrets.token_hex(16)


def hash_password(password: str, salt: str, iterations: int = ITERATIONS) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
    )
    return dk.hex()


def verify_password(password: str, salt: str, expected: str, iterations: int) -> bool:
    return hmac.compare_digest(hash_password(password, salt, iterations), expected)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def validate_username(username: str) -> str | None:
    if not _USERNAME_RE.match(username or ""):
        return "아이디는 영문/숫자/밑줄 4~20자여야 합니다."
    return None


def validate_email(email: str) -> str | None:
    if not _EMAIL_RE.match(email or ""):
        return "올바른 이메일 형식이 아닙니다."
    return None


def password_strength(password: str) -> tuple[int, str]:
    """0~4 점수와 안내 문구."""
    pw = password or ""
    score = 0
    if len(pw) >= 8:
        score += 1
    if len(pw) >= 12:
        score += 1
    if re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw):
        score += 1
    if re.search(r"[^A-Za-z0-9]", pw):
        score += 1
    labels = ["매우 약함", "약함", "보통", "강함", "매우 강함"]
    return score, labels[score]


def validate_password(password: str) -> str | None:
    if len(password or "") < 8:
        return "비밀번호는 8자 이상이어야 합니다."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "비밀번호에 영문과 숫자를 모두 포함해야 합니다."
    return None
