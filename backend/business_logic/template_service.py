"""
Template service — business logic for report template management.

Enforces access control (Public/Private visibility) and writes audit log entries.
"""

import json
from dataclasses import dataclass
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.data_access import template_repo
from backend.data_access.template_repo import Template
from backend.utils import audit_logger
from backend.utils.error_codes import AUTHZ_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR


# ── Access control ────────────────────────────────────────────────────────────

def can_view(user_id: int, role: str, template: Template) -> bool:
    if role == "ADMIN":
        return True
    if template.template_type == "Public":
        return True
    return template.creator_user_id == user_id


def can_modify(user_id: int, role: str, template: Template) -> bool:
    if role == "ADMIN":
        return True
    return template.creator_user_id == user_id


# ── DTO ───────────────────────────────────────────────────────────────────────

@dataclass
class CreateTemplateDTO:
    template_name: str
    template_type: str          # 'Public' | 'Private'
    column_config: list         # list of dicts [{key, label, order, visible}]


# ── Public API ────────────────────────────────────────────────────────────────

def list_templates(session: Session, user_id: int, role: str) -> List[Template]:
    return template_repo.list_visible(session, user_id, role)


def create_template(session: Session, user_id: int, payload: CreateTemplateDTO) -> Template:
    # Validate
    errors = {}
    if not payload.template_name or not payload.template_name.strip():
        errors["template_name"] = "Template name is required"
    elif len(payload.template_name) > 100:
        errors["template_name"] = "Template name must not exceed 100 characters"

    if payload.template_type not in ("Public", "Private"):
        errors["template_type"] = "Must be 'Public' or 'Private'"

    if not payload.column_config or not isinstance(payload.column_config, list):
        errors["column_config"] = "Must be a non-empty list"

    if errors:
        raise HTTPException(
            status_code=400,
            detail={"code": VALIDATION_ERROR, "message": "Validation failed", "fields": errors},
        )

    data = {
        "creator_user_id": user_id,
        "template_name": payload.template_name.strip(),
        "template_type": payload.template_type,
        "column_config": json.dumps(payload.column_config),
    }
    template = template_repo.insert(session, data)

    audit_logger.log_action(
        session, user_id, "CREATE_TEMPLATE", "template", template.template_id,
        None, {"template_name": template.template_name}, None, True,
    )
    return template


def get_template(session: Session, template_id: int, user_id: int, role: str) -> Template:
    template = template_repo.get_by_id(session, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not can_view(user_id, role, template):
        raise HTTPException(status_code=403, detail=AUTHZ_FORBIDDEN)
    return template


def update_template(
    session: Session, template_id: int, user_id: int, role: str, payload: dict
) -> Template:
    template = template_repo.get_by_id(session, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not can_modify(user_id, role, template):
        raise HTTPException(status_code=403, detail=AUTHZ_FORBIDDEN)

    fields = {}
    if "template_name" in payload and payload["template_name"] is not None:
        name = payload["template_name"]
        if not name.strip() or len(name) > 100:
            raise HTTPException(
                status_code=400,
                detail={"code": VALIDATION_ERROR, "message": "Invalid template name"},
            )
        fields["template_name"] = name.strip()

    if "template_type" in payload and payload["template_type"] is not None:
        if payload["template_type"] not in ("Public", "Private"):
            raise HTTPException(
                status_code=422,
                detail={"code": VALIDATION_ERROR, "message": "template_type must be Public or Private"},
            )
        fields["template_type"] = payload["template_type"]

    if "column_config" in payload and payload["column_config"] is not None:
        if not isinstance(payload["column_config"], list) or len(payload["column_config"]) == 0:
            raise HTTPException(
                status_code=422,
                detail={"code": VALIDATION_ERROR, "message": "column_config must be a non-empty list"},
            )
        fields["column_config"] = json.dumps(payload["column_config"])

    if not fields:
        return template  # nothing to update

    updated = template_repo.update(session, template_id, fields)

    audit_logger.log_action(
        session, user_id, "UPDATE_TEMPLATE", "template", template_id,
        {"template_name": template.template_name},
        {"template_name": updated.template_name},
        None, True,
    )
    return updated


def delete_template(session: Session, template_id: int, user_id: int, role: str) -> None:
    template = template_repo.get_by_id(session, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not can_modify(user_id, role, template):
        raise HTTPException(status_code=403, detail=AUTHZ_FORBIDDEN)

    template_repo.delete(session, template_id)

    audit_logger.log_action(
        session, user_id, "DELETE_TEMPLATE", "template", template_id,
        {"template_name": template.template_name}, None, None, True,
    )
