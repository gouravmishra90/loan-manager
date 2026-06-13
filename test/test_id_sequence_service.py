"""
Unit tests for id_sequence_service.py — formatted display ID generation
for portfolios and loan events.

Validates: Requirements 12.1, 12.2, 12.3, 12.4, 12.5, 12.6
"""

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from sqlalchemy import text

from backend.data_access.db import engine
from backend.data_access.init_db import init_db
from backend.business_logic.id_sequence_service import (
    next_portfolio_display_id,
    next_loan_event_display_id,
)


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


class TestNextPortfolioDisplayId:
    """Tests for next_portfolio_display_id."""

    def test_first_call_returns_pui10001(self, session):
        """First call with seed at 10000 returns PUI10001."""
        result = next_portfolio_display_id(session)
        assert result == "PUI10001"

    def test_format_is_pui_plus_five_digits(self, session):
        """Returned ID has PUI prefix and 5 zero-padded digits."""
        result = next_portfolio_display_id(session)
        assert result.startswith("PUI")
        assert len(result) == 8  # PUI + 5 digits
        assert result[3:].isdigit()

    def test_sequential_ids(self, session):
        """Multiple calls produce sequentially increasing IDs."""
        id1 = next_portfolio_display_id(session)
        id2 = next_portfolio_display_id(session)
        id3 = next_portfolio_display_id(session)
        assert id1 == "PUI10001"
        assert id2 == "PUI10002"
        assert id3 == "PUI10003"


class TestNextLoanEventDisplayId:
    """Tests for next_loan_event_display_id."""

    def test_first_call_returns_li1001(self, session):
        """First call with seed at 1000 returns LI1001."""
        result = next_loan_event_display_id(session)
        assert result == "LI1001"

    def test_format_is_li_plus_four_digits(self, session):
        """Returned ID has LI prefix and 4 zero-padded digits."""
        result = next_loan_event_display_id(session)
        assert result.startswith("LI")
        assert len(result) == 6  # LI + 4 digits
        assert result[2:].isdigit()

    def test_sequential_ids(self, session):
        """Multiple calls produce sequentially increasing IDs."""
        id1 = next_loan_event_display_id(session)
        id2 = next_loan_event_display_id(session)
        id3 = next_loan_event_display_id(session)
        assert id1 == "LI1001"
        assert id2 == "LI1002"
        assert id3 == "LI1003"


class TestIndependentSequences:
    """Test that portfolio and loan event sequences are independent."""

    def test_sequences_do_not_interfere(self, session):
        """Generating portfolio IDs should not affect loan event IDs."""
        p1 = next_portfolio_display_id(session)
        p2 = next_portfolio_display_id(session)
        l1 = next_loan_event_display_id(session)
        l2 = next_loan_event_display_id(session)

        assert p1 == "PUI10001"
        assert p2 == "PUI10002"
        assert l1 == "LI1001"
        assert l2 == "LI1002"
