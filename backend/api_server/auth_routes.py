"""
Authentication route handlers.

Mounted at /api/v1/auth by app.py.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.business_logic import auth_service
from backend.api_server.middleware import require_auth
from backend.data_access.db import get_db
from backend.data_access.user_repo import User
from backend.utils.jwt_utils import decode_token

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginRequest, session: Session = Depends(get_db)):
    """Authenticate user and return JWT token."""
    result = auth_service.login(session, body.username, body.password)
    session.commit()
    return {
        "success": True,
        "data": {
            "token": result.token,
            "expires_at": result.expires_at.isoformat(),
            "user": {
                "user_id": result.user.user_id,
                "username": result.user.username,
                "role": result.user.role,
            },
        },
    }


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Invalidate the current JWT by adding its JTI to the blocklist."""
    auth_header = request.headers.get("Authorization", "")
    token = auth_header[len("Bearer "):]
    payload = decode_token(token)

    jti = payload["jti"]
    exp_ts = payload["exp"]
    exp = datetime.fromtimestamp(exp_ts, tz=timezone.utc)

    auth_service.logout(session, jti, exp)
    session.commit()
    return {"success": True, "data": {"message": "Logged out successfully"}}


@router.get("/me")
def me(current_user: User = Depends(require_auth)):
    """Return the current authenticated user's profile."""
    return {
        "success": True,
        "data": {
            "user_id": current_user.user_id,
            "username": current_user.username,
            "role": current_user.role,
            "email": current_user.email,
        },
    }
