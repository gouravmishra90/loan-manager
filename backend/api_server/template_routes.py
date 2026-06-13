"""
Template route handlers.

Mounted at /api/v1/templates by app.py.
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_auth
from backend.business_logic import template_service
from backend.business_logic.template_service import CreateTemplateDTO
from backend.data_access.db import get_db
from backend.data_access.user_repo import User

router = APIRouter()


class CreateTemplateRequest(BaseModel):
    template_name: str
    template_type: str
    column_config: list


class UpdateTemplateRequest(BaseModel):
    template_name: Optional[str] = None
    template_type: Optional[str] = None
    column_config: Optional[list] = None


def _template_to_dict(template) -> dict:
    """Convert Template to a JSON-serialisable dict, parsing column_config."""
    config = template.column_config
    if isinstance(config, str):
        try:
            config = json.loads(config)
        except (json.JSONDecodeError, TypeError):
            pass
    return {
        "template_id": template.template_id,
        "creator_user_id": template.creator_user_id,
        "template_name": template.template_name,
        "template_type": template.template_type,
        "column_config": config,
        "created_at": str(template.created_at),
        "last_modified_at": str(template.last_modified_at),
    }


@router.get("/")
def list_templates(
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all templates visible to the current user."""
    templates = template_service.list_templates(session, current_user.user_id, current_user.role)
    return {"success": True, "data": {"items": [_template_to_dict(t) for t in templates]}}


@router.post("/", status_code=201)
def create_template(
    body: CreateTemplateRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Create a new report template."""
    dto = CreateTemplateDTO(
        template_name=body.template_name,
        template_type=body.template_type,
        column_config=body.column_config,
    )
    template = template_service.create_template(session, current_user.user_id, dto)
    session.commit()
    return {"success": True, "data": _template_to_dict(template)}


@router.get("/{template_id}")
def get_template(
    template_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get a single template by ID."""
    template = template_service.get_template(session, template_id, current_user.user_id, current_user.role)
    return {"success": True, "data": _template_to_dict(template)}


@router.patch("/{template_id}")
def update_template(
    template_id: int,
    body: UpdateTemplateRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Update an existing template."""
    payload = {}
    if body.template_name is not None:
        payload["template_name"] = body.template_name
    if body.template_type is not None:
        payload["template_type"] = body.template_type
    if body.column_config is not None:
        payload["column_config"] = body.column_config

    updated = template_service.update_template(
        session, template_id, current_user.user_id, current_user.role, payload
    )
    session.commit()
    return {"success": True, "data": _template_to_dict(updated)}


@router.delete("/{template_id}")
def delete_template(
    template_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Delete a template."""
    template_service.delete_template(session, template_id, current_user.user_id, current_user.role)
    session.commit()
    return {"success": True, "data": {"message": "Template deleted"}}
