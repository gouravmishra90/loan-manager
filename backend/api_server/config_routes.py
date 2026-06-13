"""
System configuration route handlers.

Mounted at /api/v1/config by app.py.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_admin, require_auth
from backend.data_access.db import get_db
from backend.data_access.user_repo import User
from backend.utils import audit_logger
from backend.utils.error_codes import NOT_FOUND, VALIDATION_ERROR

router = APIRouter()


class UpdateConfigRequest(BaseModel):
    value: str


def _validate_value(value: str, data_type: str) -> bool:
    """Validate that value can be parsed as the expected data_type."""
    try:
        if data_type == "integer":
            int(value)
        elif data_type == "float":
            float(value)
        elif data_type == "boolean":
            if value.lower() not in ("true", "false"):
                return False
        elif data_type == "string":
            if not value.strip():
                return False
        return True
    except (ValueError, TypeError):
        return False


@router.get("/")
def list_config(
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all system configuration entries."""
    rows = session.execute(
        text("SELECT * FROM system_config ORDER BY config_key ASC")
    ).fetchall()

    items = [
        {
            "config_key": row.config_key,
            "config_value": row.config_value,
            "data_type": row.data_type,
            "description": row.description,
            "modified_by": row.modified_by,
            "modified_at": str(row.modified_at) if row.modified_at else None,
        }
        for row in rows
    ]
    return {"success": True, "data": {"items": items}}


@router.patch("/{key}")
def update_config(
    key: str,
    body: UpdateConfigRequest,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_db),
):
    """Update a system configuration value (Admin only)."""
    row = session.execute(
        text("SELECT * FROM system_config WHERE config_key = :key"),
        {"key": key},
    ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    # Validate value against data_type
    if not _validate_value(body.value, row.data_type):
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": f"Value '{body.value}' is not valid for data_type '{row.data_type}'",
                "fields": {"value": f"Must be a valid {row.data_type}"},
            },
        )

    old_value = row.config_value

    # Update
    session.execute(
        text("""
            UPDATE system_config
            SET config_value = :value, modified_by = :user_id, modified_at = CURRENT_TIMESTAMP
            WHERE config_key = :key
        """),
        {"value": body.value, "user_id": current_user.user_id, "key": key},
    )

    # Audit log
    audit_logger.log_action(
        session, current_user.user_id, "UPDATE_CONFIG", "system_config", None,
        {"config_key": key, "value": old_value},
        {"config_key": key, "value": body.value},
        None, True,
    )

    session.commit()

    # Re-fetch updated row
    updated = session.execute(
        text("SELECT * FROM system_config WHERE config_key = :key"),
        {"key": key},
    ).fetchone()

    return {
        "success": True,
        "data": {
            "config_key": updated.config_key,
            "config_value": updated.config_value,
            "data_type": updated.data_type,
            "description": updated.description,
            "modified_by": updated.modified_by,
            "modified_at": str(updated.modified_at) if updated.modified_at else None,
        },
    }
