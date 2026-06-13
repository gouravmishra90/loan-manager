"""
User management route handlers.

Mounted at /api/v1/users by app.py.
All endpoints are admin-only.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_admin
from backend.business_logic import user_service
from backend.business_logic.user_service import CreateUserDTO
from backend.data_access.db import get_db
from backend.data_access.user_repo import User

router = APIRouter()


# ── Pydantic request bodies ───────────────────────────────────────────────────


class CreateUserRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str


class UpdateRoleRequest(BaseModel):
    role: str


# ── Helpers ────────────────────────────────────────────────────────────────────


def _user_to_dict(user: User) -> dict:
    """Convert a User to a JSON-serialisable dict (excludes password_hash)."""
    return {
        "user_id": user.user_id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": str(user.created_at) if user.created_at else None,
        "last_login": str(user.last_login) if user.last_login else None,
    }


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/", status_code=201)
def create_user(
    body: CreateUserRequest,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_db),
):
    """Create a new user (admin only)."""
    dto = CreateUserDTO(
        username=body.username,
        email=body.email,
        password=body.password,
        role=body.role,
    )

    new_user = user_service.create_user(session, dto)
    session.commit()

    return {"success": True, "data": _user_to_dict(new_user)}


@router.get("/")
def list_users(
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_db),
):
    """List all users (admin only)."""
    users = user_service.list_users(session)
    return {
        "success": True,
        "data": [_user_to_dict(u) for u in users],
    }


@router.put("/{user_id}/role")
def update_user_role(
    user_id: int,
    body: UpdateRoleRequest,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_db),
):
    """Update a user's role (admin only)."""
    updated_user = user_service.update_user_role(session, user_id, body.role)
    session.commit()
    return {"success": True, "data": _user_to_dict(updated_user)}
