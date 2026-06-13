"""
Report template repository.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from dataclasses import dataclass
from typing import Any, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Dataclass ──────────────────────────────────────────────────────────────────

@dataclass
class Template:
    template_id: int
    creator_user_id: int
    template_name: str
    template_type: str      # 'Public' | 'Private'
    column_config: str      # JSON string
    created_at: Any         # datetime | str
    last_modified_at: Any   # datetime | str


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_template(row) -> Template:
    """Map a SQLAlchemy Row to a Template dataclass."""
    return Template(
        template_id=row.template_id,
        creator_user_id=row.creator_user_id,
        template_name=row.template_name,
        template_type=row.template_type,
        column_config=row.column_config,
        created_at=row.created_at,
        last_modified_at=row.last_modified_at,
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def list_visible(session: Session, user_id: int, role: str) -> List[Template]:
    """
    List templates visible to the user based on role and ownership.

    Visibility rules:
      - Public templates are visible to all users.
      - Private templates are visible only to their creator.
      - ADMINs can see all templates regardless of type.
    """
    rows = session.execute(
        text("""
            SELECT * FROM report_templates
            WHERE template_type = 'Public'
               OR creator_user_id = :user_id
               OR :role = 'ADMIN'
            ORDER BY last_modified_at DESC
        """),
        {"user_id": user_id, "role": role},
    ).fetchall()
    return [_row_to_template(r) for r in rows]


def get_by_id(session: Session, template_id: int) -> Optional[Template]:
    """Fetch a template by primary key."""
    row = session.execute(
        text("SELECT * FROM report_templates WHERE template_id = :template_id"),
        {"template_id": template_id},
    ).fetchone()
    return _row_to_template(row) if row else None


def insert(session: Session, data: dict) -> Template:
    """
    Insert a new template. Does NOT commit.

    Expected data keys: creator_user_id, template_name, template_type, column_config.
    Returns the newly created Template (re-fetched by lastrowid).
    """
    result = session.execute(
        text("""
            INSERT INTO report_templates
                (creator_user_id, template_name, template_type, column_config)
            VALUES
                (:creator_user_id, :template_name, :template_type, :column_config)
        """),
        data,
    )
    new_id = result.lastrowid
    template = get_by_id(session, new_id)
    if template is None:
        raise RuntimeError(f"Failed to retrieve template (id={new_id})")
    return template


def update(session: Session, template_id: int, fields: dict) -> Template:
    """
    Update template fields. Always updates last_modified_at. Does NOT commit.

    Updatable fields: template_name, template_type, column_config.

    Raises:
        ValueError: if fields contains no recognised updatable keys.
        RuntimeError: if the template cannot be re-fetched after the update.
    """
    updatable = {"template_name", "template_type", "column_config"}
    safe_fields = {k: v for k, v in fields.items() if k in updatable}

    if not safe_fields:
        raise ValueError("No updatable fields provided")

    set_clauses = [f"{col} = :{col}" for col in safe_fields]
    set_clauses.append("last_modified_at = CURRENT_TIMESTAMP")
    set_sql = ", ".join(set_clauses)

    params = {**safe_fields, "template_id": template_id}
    session.execute(
        text(f"UPDATE report_templates SET {set_sql} WHERE template_id = :template_id"),  # noqa: S608
        params,
    )

    template = get_by_id(session, template_id)
    if template is None:
        raise RuntimeError(f"Template id={template_id} not found after update")
    return template


def delete(session: Session, template_id: int) -> None:
    """Physically delete a template. Does NOT commit."""
    session.execute(
        text("DELETE FROM report_templates WHERE template_id = :template_id"),
        {"template_id": template_id},
    )
