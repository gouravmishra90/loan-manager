"""
ID Sequence Service — generates user-facing display IDs for portfolios
and loan events.

Wraps the id_sequence_repo counter table to produce formatted identifiers:
- Portfolio Display ID: "PUI" + 5-digit zero-padded number (e.g., PUI10001)
- Loan Event Display ID: "LI" + 4-digit zero-padded number (e.g., LI1001)

Callers are responsible for session commit/rollback.
"""

from sqlalchemy.orm import Session

from backend.data_access.id_sequence_repo import increment_and_get


def next_portfolio_display_id(session) -> str:
    """
    Atomically increment the 'portfolio_id' sequence and return the next
    Portfolio Display ID in format 'PUI' + 5-digit zero-padded number.

    Example: PUI10001, PUI10002, ...

    Args:
        session: SQLAlchemy session (caller manages commit/rollback).

    Returns:
        Formatted portfolio display ID string.
    """
    value = increment_and_get(session, "portfolio_id")
    return f"PUI{value:05d}"


def next_loan_event_display_id(session) -> str:
    """
    Atomically increment the 'loan_event_id' sequence and return the next
    Loan Event Display ID in format 'LI' + 4-digit zero-padded number.

    Example: LI1001, LI1002, ...

    Args:
        session: SQLAlchemy session (caller manages commit/rollback).

    Returns:
        Formatted loan event display ID string.
    """
    value = increment_and_get(session, "loan_event_id")
    return f"LI{value:04d}"
