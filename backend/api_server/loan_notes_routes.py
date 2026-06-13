"""
Loan Notes API routes.
Allows adding and listing notes on individual loans.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.data_access.db import get_db
from backend.api_server.middleware import require_auth
from backend.data_access.user_repo import User

router = APIRouter(prefix="/loans", tags=["Loan Notes"])


class AddNoteRequest(BaseModel):
    note_text: str


@router.get("/{loan_id}/notes")
def list_loan_notes(
    loan_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all notes for a loan, ordered by most recent first."""
    rows = session.execute(
        text("""
            SELECT note_id, loan_id, added_by, added_by_name, note_text, created_at
            FROM loan_notes
            WHERE loan_id = :loan_id
            ORDER BY created_at DESC
        """),
        {"loan_id": loan_id},
    ).fetchall()

    notes = []
    for row in rows:
        notes.append({
            "note_id": row.note_id,
            "loan_id": row.loan_id,
            "added_by": row.added_by,
            "added_by_name": row.added_by_name,
            "note_text": row.note_text,
            "created_at": str(row.created_at) if row.created_at else None,
        })

    return {"success": True, "data": {"items": notes}}


@router.post("/{loan_id}/notes")
def add_loan_note(
    loan_id: int,
    body: AddNoteRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Add a note to a loan."""
    if not body.note_text or not body.note_text.strip():
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail={"message": "Note text is required"})

    session.execute(
        text("""
            INSERT INTO loan_notes (loan_id, added_by, added_by_name, note_text)
            VALUES (:loan_id, :added_by, :added_by_name, :note_text)
        """),
        {
            "loan_id": loan_id,
            "added_by": current_user.user_id,
            "added_by_name": current_user.username,
            "note_text": body.note_text.strip(),
        },
    )
    session.commit()

    return {"success": True, "data": {"message": "Note added successfully"}}
