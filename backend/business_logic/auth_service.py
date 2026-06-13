"""
Authentication business logic for the Loan Management System.
"""

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.config import settings
from backend.data_access import user_repo
from backend.data_access.user_repo import User
from backend.utils import error_codes
from backend.utils.jwt_utils import create_token, decode_token, TokenExpiredError, TokenInvalidError
from backend.utils.password_utils import verify_password


@dataclass
class LoginResult:
    token: str
    expires_at: datetime
    user: User


def login(session: Session, username: str, password: str) -> LoginResult:
    user = user_repo.get_by_username(session, username)
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_INVALID_CREDENTIALS,
                "Invalid username or password",
            ),
        )

    token = create_token(user.user_id, user.role)
    user_repo.update_last_login(session, user.user_id)

    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    return LoginResult(token=token, expires_at=expires_at, user=user)


def logout(session: Session, jti: str, exp: datetime) -> None:
    user_repo.add_to_blocklist(session, jti, exp)


def get_current_user(session: Session, token: str) -> User:
    try:
        payload = decode_token(token)
    except TokenExpiredError:
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_TOKEN_EXPIRED, "Token has expired"
            ),
        )
    except TokenInvalidError:
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_TOKEN_INVALID, "Token is invalid"
            ),
        )

    jti = payload.get("jti")
    if jti and user_repo.is_blocked(session, jti):
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_TOKEN_INVALID, "Token has been revoked"
            ),
        )

    user_id = int(payload["sub"])
    user = user_repo.get_by_id(session, user_id)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_TOKEN_INVALID, "User not found"
            ),
        )
    return user
