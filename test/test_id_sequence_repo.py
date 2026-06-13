"""
Unit tests for id_sequence_repo.py — atomic counter increments for
generating unique Portfolio and Loan Event display IDs.

Validates: Requirements 12.1, 12.2, 12.5, 12.6
"""

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from sqlalchemy import text

from backend.data_access.db import engine
from backend.data_access.init_db import init_db
from backend.data_access import id_sequence_repo


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    """Initialize the in-memory database once for this module."""
    init_db()


@pytest.fixture()
def session():
    """Provide a session that rolls back after each test."""
    with engine.connect() as conn:
        # Reset sequences to known state before each test
        conn.execute(text(
            "UPDATE id_sequences SET current_value = 10000 WHERE sequence_name = 'portfolio_id'"
        ))
        conn.execute(text(
            "UPDATE id_sequences SET current_value = 1000 WHERE sequence_name = 'loan_event_id'"
        ))
        conn.commit()
    with engine.connect() as conn:
        yield conn
        conn.commit()


class TestIncrementAndGet:
    """Tests for id_sequence_repo.increment_and_get."""

    def test_increments_portfolio_id_sequence(self, session):
        """First call returns 10001 (seed is 10000, increments by 1)."""
        result = id_sequence_repo.increment_and_get(session, "portfolio_id")
        assert result == 10001

    def test_increments_loan_event_id_sequence(self, session):
        """First call returns 1001 (seed is 1000, increments by 1)."""
        result = id_sequence_repo.increment_and_get(session, "loan_event_id")
        assert result == 1001

    def test_sequential_increments(self, session):
        """Multiple calls return sequential values."""
        first = id_sequence_repo.increment_and_get(session, "portfolio_id")
        second = id_sequence_repo.increment_and_get(session, "portfolio_id")
        third = id_sequence_repo.increment_and_get(session, "portfolio_id")
        assert first == 10001
        assert second == 10002
        assert third == 10003

    def test_raises_for_unknown_sequence(self, session):
        """Raises ValueError for a non-existent sequence name."""
        with pytest.raises(ValueError, match="Unknown sequence"):
            id_sequence_repo.increment_and_get(session, "nonexistent_sequence")

    def test_independent_sequences(self, session):
        """portfolio_id and loan_event_id sequences are independent."""
        p1 = id_sequence_repo.increment_and_get(session, "portfolio_id")
        l1 = id_sequence_repo.increment_and_get(session, "loan_event_id")
        p2 = id_sequence_repo.increment_and_get(session, "portfolio_id")
        l2 = id_sequence_repo.increment_and_get(session, "loan_event_id")

        assert p1 == 10001
        assert l1 == 1001
        assert p2 == 10002
        assert l2 == 1002
