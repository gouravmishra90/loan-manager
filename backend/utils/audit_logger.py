"""
Audit logging utility for the Loan Management System.

Writes structured audit entries to the audit_logs table.
The caller is responsible for committing the session transaction.
"""

import json
from typing import Any, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session


def _serialize(value: Any) -> Optional[str]:
    """Serialize a value to a JSON string for storage, or return None."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, default=str)
    except (TypeError, ValueError):
        return str(value)


def log_action(
    session: Session,
    user_id: Optional[int],
    action: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    old_value: Any = None,
    new_value: Any = None,
    ip_address: Optional[str] = None,
    success: bool = True,
) -> None:
    """
    Insert an audit log entry into the audit_logs table within the current session.

    The session is NOT committed here — the caller manages the transaction.
    If entity_type is 'loan', entity_id is also stored in the loan_id column.

    Args:
        session:     Active SQLAlchemy session (within an open transaction).
        user_id:     ID of the user performing the action (None for system actions).
        action:      Action label (e.g. 'CREATE_LOAN', 'CHANGE_STATUS', 'LOGIN').
        entity_type: Type of entity affected (e.g. 'loan', 'payment', 'template').
        entity_id:   Primary key of the affected entity.
        old_value:   Previous state (dict, list, str, or None).
        new_value:   New state (dict, list, str, or None).
        ip_address:  Remote IP address of the request.
        success:     Whether the operation succeeded (default True).
    """
    loan_id = entity_id if entity_type == "loan" else None

    session.execute(
        text("""
            INSERT INTO audit_logs
                (user_id, loan_id, action, entity_type, entity_id,
                 old_value, new_value, ip_address, success)
            VALUES
                (:user_id, :loan_id, :action, :entity_type, :entity_id,
                 :old_value, :new_value, :ip_address, :success)
        """),
        {
            "user_id":     user_id,
            "loan_id":     loan_id,
            "action":      action,
            "entity_type": entity_type,
            "entity_id":   entity_id,
            "old_value":   _serialize(old_value),
            "new_value":   _serialize(new_value),
            "ip_address":  ip_address,
            "success":     success,
        },
    )
