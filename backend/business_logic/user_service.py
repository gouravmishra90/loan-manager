"""
User service — business logic for user management (admin-only operations).

Handles user creation, listing, and role updates.
All functions accept an open SQLAlchemy session and do NOT commit.
"""

from dataclasses import dataclass
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.data_access.user_repo import User, _row_to_user
from backend.utils.error_codes import VALIDATION_ERROR
from backend.utils.password_utils import hash_password


# ── DTOs ──────────────────────────────────────────────────────────────────────

@dataclass
class CreateUserDTO:
    """Fields required to create a new user."""
    username: str
    email: str
    password: str
    role: str


# ── Validation ────────────────────────────────────────────────────────────────

VALID_ROLES = {"PORTFOLIO_MANAGER", "ADMIN"}


def _validate_create_user(payload: CreateUserDTO) -> dict:
    """Validate user creation fields. Returns dict of field errors (empty if valid)."""
    errors = {}

    if not payload.username or not payload.username.strip():
        errors["username"] = "Username is required"
    elif len(payload.username.strip()) < 3:
        errors["username"] = "Username must be at least 3 characters"

    if not payload.email or not payload.email.strip():
        errors["email"] = "Email is required"
    elif "@" not in payload.email:
        errors["email"] = "Invalid email format"

    if not payload.password:
        errors["password"] = "Password is required"
    elif len(payload.password) < 8:
        errors["password"] = "Password must be at least 8 characters"

    if payload.role not in VALID_ROLES:
        errors["role"] = f"Role must be one of: {', '.join(sorted(VALID_ROLES))}"

    return errors


# ── Public service functions ──────────────────────────────────────────────────

def create_user(session: Session, payload: CreateUserDTO) -> User:
    """
    Create a new user account.

    Validates input, checks for duplicate username/email, hashes password,
    and inserts the user record.

    Args:
        session: Active SQLAlchemy session.
        payload: CreateUserDTO with user details.

    Raises:
        HTTPException(400): on validation failure or duplicate username/email.

    Returns:
        The newly created User.
    """
    # Validate fields
    errors = _validate_create_user(payload)
    if errors:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "One or more fields failed validation",
                "fields": errors,
            },
        )

    # Check for duplicate username
    existing = session.execute(
        text("SELECT user_id FROM users WHERE username = :username"),
        {"username": payload.username.strip()},
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "Username already exists",
                "fields": {"username": "This username is already taken"},
            },
        )

    # Check for duplicate email
    existing_email = session.execute(
        text("SELECT user_id FROM users WHERE email = :email"),
        {"email": payload.email.strip()},
    ).fetchone()
    if existing_email:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "Email already exists",
                "fields": {"email": "This email is already registered"},
            },
        )

    # Hash password and insert
    password_hash = hash_password(payload.password)

    result = session.execute(
        text("""
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES (:username, :email, :password_hash, :role, TRUE)
        """),
        {
            "username": payload.username.strip(),
            "email": payload.email.strip(),
            "password_hash": password_hash,
            "role": payload.role,
        },
    )

    new_id = result.lastrowid

    # Re-fetch the user
    row = session.execute(
        text("SELECT * FROM users WHERE user_id = :user_id"),
        {"user_id": new_id},
    ).fetchone()

    return _row_to_user(row)


def list_users(session: Session) -> list:
    """
    List all users in the system.

    Returns list of User objects (without password_hash exposed in API).
    """
    rows = session.execute(
        text("SELECT * FROM users ORDER BY username ASC")
    ).fetchall()
    return [_row_to_user(r) for r in rows]


def update_user_role(session: Session, user_id: int, new_role: str) -> User:
    """
    Update a user's role.

    Args:
        session: Active SQLAlchemy session.
        user_id: ID of the user to update.
        new_role: New role value.

    Raises:
        HTTPException(400): if role is invalid.
        HTTPException(404): if user not found.

    Returns:
        The updated User.
    """
    if new_role not in VALID_ROLES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": f"Role must be one of: {', '.join(sorted(VALID_ROLES))}",
                "fields": {"role": "Invalid role"},
            },
        )

    row = session.execute(
        text("SELECT * FROM users WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="User not found")

    session.execute(
        text("UPDATE users SET role = :role WHERE user_id = :user_id"),
        {"role": new_role, "user_id": user_id},
    )

    updated_row = session.execute(
        text("SELECT * FROM users WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).fetchone()

    return _row_to_user(updated_row)
