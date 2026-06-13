"""
JWT utilities for the Loan Management System.

Uses python-jose for HS256 token creation and verification.
"""

import uuid
from datetime import datetime, timezone, timedelta
from jose import jwt, JWTError, ExpiredSignatureError

from backend.config import settings


class TokenExpiredError(Exception):
    """Raised when a JWT token has expired."""


class TokenInvalidError(Exception):
    """Raised when a JWT token is invalid or malformed."""


def create_token(user_id: int, role: str) -> str:
    """
    Create a signed JWT for the given user.

    Claims:
      sub  — user_id (str)
      role — user role string
      jti  — unique token ID (UUID4) for revocation support
      iat  — issued-at timestamp
      exp  — expiry timestamp (iat + JWT_EXPIRE_HOURS)
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub":  str(user_id),
        "role": role,
        "jti":  str(uuid.uuid4()),
        "iat":  now,
        "exp":  now + timedelta(hours=settings.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT token.

    Returns the payload dict on success.
    Raises TokenExpiredError if the token has expired.
    Raises TokenInvalidError if the token is invalid or malformed.
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        return payload
    except ExpiredSignatureError:
        raise TokenExpiredError("Token has expired")
    except JWTError as exc:
        raise TokenInvalidError(f"Token is invalid: {exc}") from exc
