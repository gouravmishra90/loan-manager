# Feature: portfolio-centric-lending, Property 12: Unique ID sequential generation
"""
Property-based tests for unique ID sequential generation in id_sequence_service.

Property 12: Unique ID sequential generation
For any N portfolio creations, verify each generated Portfolio ID has format PUI#####
with strictly increasing numbers starting >= 10001.
For any N loan events, verify each generated Loan Event ID has format LI#### with
strictly increasing numbers starting >= 1001.

**Validates: Requirements 12.1, 12.2, 12.5, 12.6**
"""

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import re
import pytest
from sqlalchemy import text
from hypothesis import given, settings
from hypothesis.strategies import integers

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


def _reset_sequences():
    """Reset id_sequences to seed values (portfolio_id=10000, loan_event_id=1000)."""
    with engine.connect() as conn:
        conn.execute(text(
            "UPDATE id_sequences SET current_value = 10000 WHERE sequence_name = 'portfolio_id'"
        ))
        conn.execute(text(
            "UPDATE id_sequences SET current_value = 1000 WHERE sequence_name = 'loan_event_id'"
        ))
        conn.commit()


# Regex patterns for ID formats
PORTFOLIO_ID_PATTERN = re.compile(r"^PUI\d{5}$")
LOAN_EVENT_ID_PATTERN = re.compile(r"^LI\d{4}$")


class TestPortfolioIdSequentialGeneration:
    """Property tests for Portfolio ID generation — Property 12."""

    @given(n=integers(min_value=2, max_value=10))
    @settings(max_examples=50)
    def test_portfolio_ids_format_and_strictly_increasing(self, n: int):
        """
        Property 12: Unique ID sequential generation (Portfolio IDs)
        **Validates: Requirements 12.1, 12.2, 12.5, 12.6**

        For any N portfolio creations, each generated Portfolio ID has format
        'PUI' + exactly 5 digits, the numeric portions are strictly increasing,
        and the first generated number is >= 10001.
        """
        _reset_sequences()

        with engine.connect() as session:
            ids = [next_portfolio_display_id(session) for _ in range(n)]
            session.commit()

        # Verify format: each ID matches PUI followed by exactly 5 digits
        for pid in ids:
            assert PORTFOLIO_ID_PATTERN.match(pid), (
                f"Portfolio ID '{pid}' does not match format PUI##### (PUI + 5 digits)"
            )

        # Extract numeric portions
        numbers = [int(pid[3:]) for pid in ids]

        # First number must be >= 10001
        assert numbers[0] >= 10001, (
            f"First portfolio number {numbers[0]} is less than 10001"
        )

        # Numbers must be strictly increasing
        for i in range(1, len(numbers)):
            assert numbers[i] > numbers[i - 1], (
                f"Portfolio numbers not strictly increasing: "
                f"{numbers[i - 1]} -> {numbers[i]} at positions {i - 1}, {i}"
            )

        # All IDs must be unique
        assert len(set(ids)) == len(ids), (
            f"Duplicate portfolio IDs found in sequence: {ids}"
        )


class TestLoanEventIdSequentialGeneration:
    """Property tests for Loan Event ID generation — Property 12."""

    @given(n=integers(min_value=2, max_value=10))
    @settings(max_examples=50)
    def test_loan_event_ids_format_and_strictly_increasing(self, n: int):
        """
        Property 12: Unique ID sequential generation (Loan Event IDs)
        **Validates: Requirements 12.1, 12.2, 12.5, 12.6**

        For any N loan events, each generated Loan Event ID has format
        'LI' + exactly 4 digits, the numeric portions are strictly increasing,
        and the first generated number is >= 1001.
        """
        _reset_sequences()

        with engine.connect() as session:
            ids = [next_loan_event_display_id(session) for _ in range(n)]
            session.commit()

        # Verify format: each ID matches LI followed by exactly 4 digits
        for lid in ids:
            assert LOAN_EVENT_ID_PATTERN.match(lid), (
                f"Loan Event ID '{lid}' does not match format LI#### (LI + 4 digits)"
            )

        # Extract numeric portions
        numbers = [int(lid[2:]) for lid in ids]

        # First number must be >= 1001
        assert numbers[0] >= 1001, (
            f"First loan event number {numbers[0]} is less than 1001"
        )

        # Numbers must be strictly increasing
        for i in range(1, len(numbers)):
            assert numbers[i] > numbers[i - 1], (
                f"Loan event numbers not strictly increasing: "
                f"{numbers[i - 1]} -> {numbers[i]} at positions {i - 1}, {i}"
            )

        # All IDs must be unique
        assert len(set(ids)) == len(ids), (
            f"Duplicate loan event IDs found in sequence: {ids}"
        )
