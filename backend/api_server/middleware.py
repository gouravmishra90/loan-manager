"""
FastAPI authentication and authorisation dependencies.

Usage in route handlers:
    @router.get("/protected")
    def protected(current_user: User = Depends(require_auth)):
        ...

    @router.delete("/admin-only")
    def admin_only(current_user: User = Depends(require_admin)):
        ...
"""

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.business_logic import auth_service
from backend.data_access.db import get_db
from backend.data_access.user_repo import User
from backend.utils import error_codes


def require_auth(request: Request, session: Session = Depends(get_db)) -> User:
    """
    FastAPI dependency: extract and validate the Bearer JWT from the request.

    Raises 401 if the header is missing, malformed, expired, or revoked.
    Returns the authenticated User on success.
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail=error_codes.error_response(
                error_codes.AUTH_TOKEN_INVALID,
                "Missing or malformed Authorization header",
            ),
        )
    token = auth_header[len("Bearer "):]
    return auth_service.get_current_user(session, token)


def require_role(allowed_role: str):
    """
    Dependency factory: raises 403 if the authenticated user's role doesn't match.

    Usage:
        @router.delete("/admin-only")
        def admin_only(current_user: User = Depends(require_role("ADMIN"))):
            ...
    """
    def _dependency(current_user: User = Depends(require_auth)) -> User:
        if current_user.role != allowed_role:
            raise HTTPException(
                status_code=403,
                detail=error_codes.error_response(
                    error_codes.AUTHZ_FORBIDDEN,
                    f"Role '{allowed_role}' required",
                ),
            )
        return current_user
    return _dependency


# Convenience shortcuts
require_admin = require_role("ADMIN")
require_portfolio_manager = require_role("PORTFOLIO_MANAGER")
