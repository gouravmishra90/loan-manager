# Feature: portfolio-centric-lending, Property 9: Metadata edit round-trip persistence
"""
Property-based tests for metadata round-trip persistence.

**Validates: Requirements 4.2**

Property 9: Metadata edit round-trip persistence
For any valid portfolio metadata field (borrower_name, email, phone, address,
interest_rate, start_date, end_date) and any valid value V, writing V and
immediately reading the field back SHALL return V.
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date
from decimal import Decimal
from hypothesis import given, settings, assume
from hypothesis.strategies import (
    text,
    characters,
    decimals,
    dates,
    composite,
)

from sqlalchemy import text as sql_text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo
from backend.business_logic.portfolio_service import (
    update_portfolio_metadata,
    PortfolioMetadataDTO,
)


# ── Test setup ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for this module."""
    init_db()
    # Seed a test user for created_by FK
    with engine.connect() as conn:
        conn.execute(
            sql_text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'testuser', 'test@example.com', 'fakehash', 'PORTFOLIO_MANAGER', TRUE)
            """)
        )
        conn.commit()
    yield


def _create_borrower(session, name: str = "Test Borrower") -> int:
    """Create a borrower with initial portfolio fields and return the borrower_id."""
    borrower = borrower_repo.create(session, {"borrower_name": name})
    session.flush()
    borrower_id = borrower.borrower_id
    # Set portfolio dates so schedule regeneration can succeed
    borrower_repo.update_portfolio_fields(session, borrower_id, {
        "portfolio_start_date": "2024-01-01",
        "portfolio_end_date": "2025-12-31",
        "portfolio_interest_rate": "6.5",
        "outstanding_principal": "10000.00",
    })
    session.commit()
    return borrower_id


# ── Strategies ─────────────────────────────────────────────────────────────────

# Borrower name: non-empty text with letters, numbers, spaces
borrower_name_strategy = text(
    min_size=1,
    max_size=100,
    alphabet=characters(whitelist_categories=('L', 'N', 'Zs')),
)

# Phone: digits only, 1-20 chars
phone_strategy = text(
    min_size=1,
    max_size=20,
    alphabet=characters(whitelist_categories=('N',)),
)

# Interest rate: positive decimal between 0.01 and 50 with up to 4 decimal places
interest_rate_strategy = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("50"),
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

# Dates within a reasonable range
date_strategy = dates(
    min_value=date(2020, 1, 1),
    max_value=date(2030, 12, 31),
)


# ── Property Tests ─────────────────────────────────────────────────────────────

class TestMetadataRoundTrip:
    """Property 9: Metadata edit round-trip persistence."""

    @given(rate=interest_rate_strategy)
    @settings(max_examples=30)
    def test_interest_rate_roundtrip(self, rate):
        """
        For any valid interest_rate V, writing V via update_portfolio_metadata
        then reading back via get_portfolio_state SHALL return V.

        **Validates: Requirements 4.2**
        """
        session = SessionLocal()
        try:
            borrower_id = _create_borrower(session, "Rate-RT")

            payload = PortfolioMetadataDTO(interest_rate=rate)
            update_portfolio_metadata(
                session, borrower_id, user_id=1, role="PORTFOLIO_MANAGER", payload=payload
            )
            session.commit()

            # Read back
            state = borrower_repo.get_portfolio_state(session, borrower_id)
            read_rate = Decimal(str(state["portfolio_interest_rate"]))

            # Compare: the stored rate should match the written rate
            assert read_rate == rate, (
                f"Interest rate round-trip failed: wrote {rate}, read back {read_rate}"
            )

        finally:
            session.rollback()
            session.execute(
                sql_text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()

    @given(start=date_strategy)
    @settings(max_examples=30)
    def test_start_date_roundtrip(self, start):
        """
        For any valid start_date V, writing V via update_portfolio_metadata
        then reading back via get_portfolio_state SHALL return V.

        **Validates: Requirements 4.2**
        """
        session = SessionLocal()
        try:
            borrower_id = _create_borrower(session, "StartDate-RT")

            # Ensure end_date is always after start_date
            end_date = date(2030, 12, 31)
            payload = PortfolioMetadataDTO(start_date=start, end_date=end_date)
            update_portfolio_metadata(
                session, borrower_id, user_id=1, role="PORTFOLIO_MANAGER", payload=payload
            )
            session.commit()

            # Read back
            state = borrower_repo.get_portfolio_state(session, borrower_id)
            read_start = state["portfolio_start_date"]

            # Handle string vs date from SQLite
            if isinstance(read_start, str):
                read_start = date.fromisoformat(read_start)

            assert read_start == start, (
                f"Start date round-trip failed: wrote {start}, read back {read_start}"
            )

        finally:
            session.rollback()
            session.execute(
                sql_text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()

    @given(end=date_strategy)
    @settings(max_examples=30)
    def test_end_date_roundtrip(self, end):
        """
        For any valid end_date V, writing V via update_portfolio_metadata
        then reading back via get_portfolio_state SHALL return V.

        **Validates: Requirements 4.2**
        """
        session = SessionLocal()
        try:
            borrower_id = _create_borrower(session, "EndDate-RT")

            # Ensure start_date is always before end_date
            start_date = date(2020, 1, 1)
            payload = PortfolioMetadataDTO(start_date=start_date, end_date=end)
            update_portfolio_metadata(
                session, borrower_id, user_id=1, role="PORTFOLIO_MANAGER", payload=payload
            )
            session.commit()

            # Read back
            state = borrower_repo.get_portfolio_state(session, borrower_id)
            read_end = state["portfolio_end_date"]

            # Handle string vs date from SQLite
            if isinstance(read_end, str):
                read_end = date.fromisoformat(read_end)

            assert read_end == end, (
                f"End date round-trip failed: wrote {end}, read back {read_end}"
            )

        finally:
            session.rollback()
            session.execute(
                sql_text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()

    @given(name=borrower_name_strategy)
    @settings(max_examples=30)
    def test_borrower_name_roundtrip(self, name):
        """
        For any valid borrower_name V, writing V via update_portfolio_metadata
        then reading back via get_by_id SHALL return V.

        **Validates: Requirements 4.2**
        """
        session = SessionLocal()
        try:
            borrower_id = _create_borrower(session, "Name-RT")

            payload = PortfolioMetadataDTO(borrower_name=name)
            update_portfolio_metadata(
                session, borrower_id, user_id=1, role="PORTFOLIO_MANAGER", payload=payload
            )
            session.commit()

            # Read back via get_by_id
            borrower = borrower_repo.get_by_id(session, borrower_id)
            assert borrower is not None
            assert borrower.borrower_name == name, (
                f"Borrower name round-trip failed: wrote {name!r}, "
                f"read back {borrower.borrower_name!r}"
            )

        finally:
            session.rollback()
            session.execute(
                sql_text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()

    @given(phone=phone_strategy)
    @settings(max_examples=30)
    def test_phone_roundtrip(self, phone):
        """
        For any valid phone number V, writing V via update_portfolio_metadata
        then reading back via get_by_id SHALL return V.

        **Validates: Requirements 4.2**
        """
        session = SessionLocal()
        try:
            borrower_id = _create_borrower(session, "Phone-RT")

            payload = PortfolioMetadataDTO(phone=phone)
            update_portfolio_metadata(
                session, borrower_id, user_id=1, role="PORTFOLIO_MANAGER", payload=payload
            )
            session.commit()

            # Read back via get_by_id
            borrower = borrower_repo.get_by_id(session, borrower_id)
            assert borrower is not None
            assert borrower.phone == phone, (
                f"Phone round-trip failed: wrote {phone!r}, "
                f"read back {borrower.phone!r}"
            )

        finally:
            session.rollback()
            session.execute(
                sql_text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                sql_text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()
