"""
User repository for the Loan Management System.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class User:
    user_id: int
    username: str
    email: str
    password_hash: str
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]


def _row_to_user(row) -> User:
    return User(
        user_id=row.user_id,
        username=row.username,
        email=row.email,
        password_hash=row.password_hash,
        role=row.role,
        is_active=bool(row.is_active),
        created_at=row.created_at,
        last_login=row.last_login,
    )


def get_by_username(session: Session, username: str) -> Optional[User]:
    """Look up an active user by username. Returns None if not found."""
    row = session.execute(
        text("SELECT * FROM users WHERE username = :username AND is_active = TRUE"),
        {"username": username},
    ).fetchone()
    return _row_to_user(row) if row else None


def get_by_id(session: Session, user_id: int) -> Optional[User]:
    """Look up a user by primary key. Returns None if not found."""
    row = session.execute(
        text("SELECT * FROM users WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).fetchone()
    return _row_to_user(row) if row else None


def update_last_login(session: Session, user_id: int) -> None:
    """Update last_login to the current UTC timestamp. Does NOT commit."""
    session.execute(
        text("UPDATE users SET last_login = :now WHERE user_id = :user_id"),
        {"now": datetime.now(timezone.utc), "user_id": user_id},
    )


def add_to_blocklist(session: Session, jti: str, exp: datetime) -> None:
    """Insert a JTI into the token_blocklist. Does NOT commit."""
    session.execute(
        text("""
            INSERT INTO token_blocklist (jti, expires_at)
            VALUES (:jti, :expires_at)
            ON CONFLICT(jti) DO NOTHING
        """),
        {"jti": jti, "expires_at": exp},
    )


def is_blocked(session: Session, jti: str) -> bool:
    """Return True if the JTI exists in token_blocklist, False otherwise."""
    row = session.execute(
        text("SELECT 1 FROM token_blocklist WHERE jti = :jti"),
        {"jti": jti},
    ).fetchone()
    return row is not None
