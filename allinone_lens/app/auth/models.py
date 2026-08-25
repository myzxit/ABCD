"""회원 도메인 모델."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

PLAN_LABELS = {
    "free": "무료",
    "basic": "베이직",
    "pro": "프로",
    "premium": "프리미엄",
}

# 플랜별 일일 조회 한도 (인증키 등급 대체)
PLAN_LIMITS = {
    "free": {"daily_queries": 50, "export": False, "rank_targets": 3},
    "basic": {"daily_queries": 500, "export": True, "rank_targets": 20},
    "pro": {"daily_queries": 3000, "export": True, "rank_targets": 100},
    "premium": {"daily_queries": 100000, "export": True, "rank_targets": 1000},
}


@dataclass
class User:
    id: int
    username: str
    email: str
    display_name: str
    phone: str
    plan: str
    plan_expires: str | None
    is_admin: bool
    is_active: bool
    created_at: str
    last_login_at: str | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "User":
        return cls(
            id=row["id"],
            username=row["username"],
            email=row["email"],
            display_name=row["display_name"] or row["username"],
            phone=row["phone"] or "",
            plan=row["plan"] or "free",
            plan_expires=row["plan_expires"],
            is_admin=bool(row["is_admin"]),
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            last_login_at=row["last_login_at"],
        )

    @property
    def plan_label(self) -> str:
        return PLAN_LABELS.get(self.plan, self.plan)

    @property
    def limits(self) -> dict:
        return PLAN_LIMITS.get(self.plan, PLAN_LIMITS["free"])

    def plan_active(self) -> bool:
        if self.plan == "free":
            return True
        if not self.plan_expires:
            return True
        try:
            exp = datetime.fromisoformat(self.plan_expires)
        except ValueError:
            return True
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return exp > datetime.now(timezone.utc)

    def effective_plan(self) -> str:
        return self.plan if self.plan_active() else "free"

    def days_left(self) -> int | None:
        if not self.plan_expires:
            return None
        try:
            exp = datetime.fromisoformat(self.plan_expires)
        except ValueError:
            return None
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return max(0, (exp - datetime.now(timezone.utc)).days)
