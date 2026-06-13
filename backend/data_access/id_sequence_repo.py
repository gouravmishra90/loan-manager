"""
ID Sequence repository for the Loan Management System.

Manages the id_sequences table — provides atomic counter increments
for generating unique display IDs (Portfolio IDs and Loan Event IDs).

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from sqlalchemy import text
from sqlalchemy.orm import Session


def increment_and_get(session: Session, sequence_name: str) -> int:
    """
    Atomically increment the named sequence counter and return the new value.

    Performs an UPDATE to increment current_value by 1, then a SELECT to
    retrieve the new value. This is atomic within a SQLite transaction.

    Args:
        session: SQLAlchemy session (caller manages commit/rollback).
        sequence_name: The sequence identifier (e.g., 'portfolio_id', 'loan_event_id').

    Returns:
        The new (incremented) integer value of the sequence.

    Raises:
        ValueError: If the sequence_name does not exist in the id_sequences table.
    """
    session.execute(
        text("""
            UPDATE id_sequences
            SET current_value = current_value + 1
            WHERE sequence_name = :name
        """),
        {"name": sequence_name},
    )

    result = session.execute(
        text("""
            SELECT current_value FROM id_sequences
            WHERE sequence_name = :name
        """),
        {"name": sequence_name},
    ).fetchone()

    if result is None:
        raise ValueError(f"Unknown sequence: {sequence_name}")

    return int(result.current_value)
