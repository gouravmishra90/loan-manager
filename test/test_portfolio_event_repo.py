"""
Unit tests for portfolio_event_repo.

Tests insert_event, list_events, and get_events_in_range against
an in-memory SQLite database with seeded test data.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from datetime import date

import pytest
from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import portfolio_event_repo


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    """Initialize schema and seed a borrower + user for FK constraints."""
    init_db()
    with engine.connect() as conn:
        # Seed a borrower
        conn.execute(
            text("""
                INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name)
                VALUES (1, 'Test Borrower')
            """)
        )
        # Seed a user (for created_by FK)
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'testuser', 'test@example.com', 'hash', 'PORTFOLIO_MANAGER', TRUE)
            """)
        )
        conn.commit()


@pytest.fixture()
def session():
    """Provide a transactional session that rolls back after each test."""
    sess = SessionLocal()
    try:
        yield sess
    finally:
        sess.rollback()
        sess.close()


class TestInsertEvent:
    """Tests for insert_event."""

    def test_returns_event_id(self, session):
        event_data = {
            "event_type": "DISBURSEMENT",
            "event_date": date(2025, 3, 1),
            "amount": 10000.00,
            "created_by": 1,
        }
        event_id = portfolio_event_repo.insert_event(session, borrower_id=1, event_data=event_data)
        assert isinstance(event_id, int)
        assert event_id > 0

    def test_optional_fields_default_to_none(self, session):
        event_data = {
            "event_type": "REPAYMENT",
            "event_date": date(2025, 4, 1),
            "created_by": 1,
        }
        event_id = portfolio_event_repo.insert_event(session, borrower_id=1, event_data=event_data)
        assert event_id > 0

        # Verify the record
        row = session.execute(
            text("SELECT * FROM portfolio_events WHERE event_id = :eid"),
            {"eid": event_id},
        ).fetchone()
        assert row.amount is None
        assert row.reference_loan_id is None
        assert row.description is None

    def test_stores_all_provided_fields(self, session):
        event_data = {
            "event_type": "REMOVAL",
            "event_date": date(2025, 5, 15),
            "amount": 5000.00,
            "reference_loan_id": None,
            "description": "Removed loan #42",
            "created_by": 1,
        }
        event_id = portfolio_event_repo.insert_event(session, borrower_id=1, event_data=event_data)

        row = session.execute(
            text("SELECT * FROM portfolio_events WHERE event_id = :eid"),
            {"eid": event_id},
        ).fetchone()
        assert row.event_type == "REMOVAL"
        assert row.description == "Removed loan #42"


class TestListEvents:
    """Tests for list_events."""

    def test_returns_empty_list_for_new_borrower(self, session):
        # borrower_id=1 may have events from other tests, so use a fresh borrower
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (99, 'Empty Borrower')")
        )
        events = portfolio_event_repo.list_events(session, borrower_id=99)
        assert events == []

    def test_returns_events_ordered_by_date_then_created_at(self, session):
        # Insert events out of date order
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (2, 'Ordered Borrower')")
        )
        for evt in [
            {"event_type": "DISBURSEMENT", "event_date": date(2025, 3, 15), "amount": 1000, "created_by": 1},
            {"event_type": "DISBURSEMENT", "event_date": date(2025, 1, 10), "amount": 2000, "created_by": 1},
            {"event_type": "REPAYMENT", "event_date": date(2025, 2, 20), "amount": 500, "created_by": 1},
        ]:
            portfolio_event_repo.insert_event(session, borrower_id=2, event_data=evt)

        events = portfolio_event_repo.list_events(session, borrower_id=2)
        dates = [e["event_date"] for e in events]
        # Should be sorted ascending by event_date
        assert dates == sorted(dates)

    def test_returns_dicts_with_all_columns(self, session):
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (3, 'Dict Borrower')")
        )
        portfolio_event_repo.insert_event(session, borrower_id=3, event_data={
            "event_type": "DISBURSEMENT",
            "event_date": date(2025, 6, 1),
            "amount": 7500.00,
            "description": "Initial loan",
            "created_by": 1,
        })
        events = portfolio_event_repo.list_events(session, borrower_id=3)
        assert len(events) >= 1
        event = events[0]
        expected_keys = {
            "event_id", "borrower_id", "event_type", "event_date",
            "amount", "reference_loan_id", "description", "created_by", "created_at",
        }
        assert set(event.keys()) == expected_keys


class TestGetEventsInRange:
    """Tests for get_events_in_range."""

    def test_returns_only_events_within_range(self, session):
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (4, 'Range Borrower')")
        )
        dates_and_types = [
            (date(2025, 1, 5), "DISBURSEMENT"),
            (date(2025, 2, 10), "DISBURSEMENT"),
            (date(2025, 3, 15), "REPAYMENT"),
            (date(2025, 4, 20), "PRINCIPAL_ADJUSTMENT"),
        ]
        for d, t in dates_and_types:
            portfolio_event_repo.insert_event(session, borrower_id=4, event_data={
                "event_type": t,
                "event_date": d,
                "amount": 1000,
                "created_by": 1,
            })

        # Query range Feb–Mar
        events = portfolio_event_repo.get_events_in_range(
            session, borrower_id=4,
            start=date(2025, 2, 1), end=date(2025, 3, 31),
        )
        assert len(events) == 2
        assert all(
            date(2025, 2, 1) <= (e["event_date"] if isinstance(e["event_date"], date) else date.fromisoformat(e["event_date"]))
            <= date(2025, 3, 31)
            for e in events
        )

    def test_inclusive_boundaries(self, session):
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (5, 'Boundary Borrower')")
        )
        portfolio_event_repo.insert_event(session, borrower_id=5, event_data={
            "event_type": "DISBURSEMENT",
            "event_date": date(2025, 6, 1),
            "amount": 3000,
            "created_by": 1,
        })
        portfolio_event_repo.insert_event(session, borrower_id=5, event_data={
            "event_type": "REPAYMENT",
            "event_date": date(2025, 6, 30),
            "amount": 500,
            "created_by": 1,
        })

        # Exact boundary dates
        events = portfolio_event_repo.get_events_in_range(
            session, borrower_id=5,
            start=date(2025, 6, 1), end=date(2025, 6, 30),
        )
        assert len(events) == 2

    def test_empty_range_returns_empty_list(self, session):
        session.execute(
            text("INSERT OR IGNORE INTO borrowers (borrower_id, borrower_name) VALUES (6, 'No Events Borrower')")
        )
        events = portfolio_event_repo.get_events_in_range(
            session, borrower_id=6,
            start=date(2025, 1, 1), end=date(2025, 12, 31),
        )
        assert events == []
