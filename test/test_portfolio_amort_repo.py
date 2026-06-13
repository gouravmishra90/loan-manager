"""
Unit tests for portfolio_amort_repo.

Tests replace_schedule() and get_schedule() using an in-memory SQLite database.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from backend.data_access.db import engine, get_session
from backend.data_access.init_db import init_db


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    """Initialize in-memory DB with schema before tests run."""
    init_db()
    # Insert a borrower for FK constraints
    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO borrowers (borrower_id, borrower_name)
                VALUES (1, 'Test Borrower')
            """)
        )
        conn.execute(
            text("""
                INSERT INTO borrowers (borrower_id, borrower_name)
                VALUES (2, 'Other Borrower')
            """)
        )
        conn.commit()
    yield


@pytest.fixture
def session():
    """Provide a session that rolls back after each test for isolation."""
    with get_session() as sess:
        # Clean slate for each test
        sess.execute(text("DELETE FROM portfolio_amortization"))
        sess.commit()
        yield sess


class TestReplaceSchedule:
    """Tests for replace_schedule()."""

    def test_insert_entries_into_empty_table(self, session):
        """Should insert all entries when no existing schedule exists."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("55.07"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10055.07"),
                "event_id": None,
            },
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 2, 28),
                "opening_balance": Decimal("10055.07"),
                "interest_amount": Decimal("50.27"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10105.34"),
                "event_id": None,
            },
        ]

        replace_schedule(session, borrower_id=1, entries=entries)
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 2
        assert result[0]["entry_type"] == "MONTHLY"
        assert result[0]["entry_date"] is not None
        assert result[1]["entry_type"] == "MONTHLY"

    def test_replaces_existing_entries(self, session):
        """Should delete old entries and insert new ones atomically."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        # First schedule
        old_entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("5000.00"),
                "interest_amount": Decimal("27.40"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("5027.40"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=old_entries)
        session.commit()

        # Replace with new schedule
        new_entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 2, 28),
                "opening_balance": Decimal("8000.00"),
                "interest_amount": Decimal("40.00"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("8040.00"),
                "event_id": None,
            },
            {
                "entry_type": "EVENT",
                "entry_date": date(2025, 3, 15),
                "opening_balance": Decimal("8040.00"),
                "interest_amount": Decimal("16.52"),
                "principal_change": Decimal("2000.00"),
                "closing_balance": Decimal("10056.52"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=new_entries)
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 2
        # Verify old entry is gone
        assert all(r["opening_balance"] != 5000.00 for r in result)

    def test_replace_with_empty_list_clears_schedule(self, session):
        """Replacing with an empty list should delete all entries."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("55.07"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10055.07"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=entries)
        session.commit()

        replace_schedule(session, borrower_id=1, entries=[])
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 0

    def test_does_not_affect_other_borrowers(self, session):
        """replace_schedule for one borrower should not delete another's entries."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        entries_b1 = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("55.07"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10055.07"),
                "event_id": None,
            },
        ]
        entries_b2 = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("20000.00"),
                "interest_amount": Decimal("110.14"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("20110.14"),
                "event_id": None,
            },
        ]

        replace_schedule(session, borrower_id=1, entries=entries_b1)
        replace_schedule(session, borrower_id=2, entries=entries_b2)
        session.commit()

        # Replace borrower 1 with empty
        replace_schedule(session, borrower_id=1, entries=[])
        session.commit()

        # Borrower 2 should still have their entry
        result_b2 = get_schedule(session, borrower_id=2)
        assert len(result_b2) == 1

    def test_principal_change_defaults_to_zero(self, session):
        """If principal_change is omitted from entry dict, it should default to 0."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("55.07"),
                "closing_balance": Decimal("10055.07"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=entries)
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 1
        assert float(result[0]["principal_change"]) == 0.0


class TestGetSchedule:
    """Tests for get_schedule()."""

    def test_returns_empty_list_when_no_entries(self, session):
        """Should return an empty list when no schedule exists."""
        from backend.data_access.portfolio_amort_repo import get_schedule

        result = get_schedule(session, borrower_id=1)
        assert result == []

    def test_ordered_by_entry_date(self, session):
        """Results should be ordered by entry_date ascending."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        # Insert in reverse chronological order
        entries = [
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 3, 31),
                "opening_balance": Decimal("10200.00"),
                "interest_amount": Decimal("55.07"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10255.07"),
                "event_id": None,
            },
            {
                "entry_type": "MONTHLY",
                "entry_date": date(2025, 1, 31),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("55.07"),
                "principal_change": Decimal("0"),
                "closing_balance": Decimal("10055.07"),
                "event_id": None,
            },
            {
                "entry_type": "EVENT",
                "entry_date": date(2025, 2, 15),
                "opening_balance": Decimal("10055.07"),
                "interest_amount": Decimal("20.11"),
                "principal_change": Decimal("5000.00"),
                "closing_balance": Decimal("15075.18"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=entries)
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 3
        # Verify ascending date order
        dates = [r["entry_date"] for r in result]
        assert dates == sorted(dates)

    def test_returns_all_expected_fields(self, session):
        """Each returned dict should include all table columns."""
        from backend.data_access.portfolio_amort_repo import replace_schedule, get_schedule

        entries = [
            {
                "entry_type": "EVENT",
                "entry_date": date(2025, 1, 15),
                "opening_balance": Decimal("10000.00"),
                "interest_amount": Decimal("26.71"),
                "principal_change": Decimal("3000.00"),
                "closing_balance": Decimal("13026.71"),
                "event_id": None,
            },
        ]
        replace_schedule(session, borrower_id=1, entries=entries)
        session.commit()

        result = get_schedule(session, borrower_id=1)
        assert len(result) == 1
        entry = result[0]

        expected_keys = {
            "entry_id", "borrower_id", "entry_type", "entry_date",
            "opening_balance", "interest_amount", "principal_change",
            "closing_balance", "event_id", "created_at",
        }
        assert set(entry.keys()) == expected_keys
        assert entry["borrower_id"] == 1
        assert entry["entry_type"] == "EVENT"
