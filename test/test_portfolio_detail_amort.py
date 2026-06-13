"""
Unit tests for get_portfolio_detail and get_portfolio_amortization
in portfolio_service.

Validates Requirements: 1.1, 1.5, 1.6, 5.1, 5.10, 13.4
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.business_logic.portfolio_service import (
    get_portfolio_detail,
    get_portfolio_amortization,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def session():
    """Create an in-memory SQLite database with required tables for testing."""
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)

    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE borrowers (
                borrower_id INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                address TEXT,
                portfolio_display_id TEXT,
                portfolio_interest_rate DECIMAL(8,4) DEFAULT 6.5,
                portfolio_start_date DATE,
                portfolio_end_date DATE,
                portfolio_status TEXT DEFAULT 'Active',
                outstanding_principal DECIMAL(15,2) DEFAULT 0.00,
                common_maturity_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE accrual_ledger (
                ledger_id INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_id INTEGER NOT NULL,
                period_start_date DATE NOT NULL,
                period_end_date DATE NOT NULL,
                opening_principal DECIMAL(15,2) NOT NULL,
                daily_rate DECIMAL(12,10) NOT NULL,
                days_in_period INTEGER NOT NULL,
                accrued_interest DECIMAL(15,2) NOT NULL,
                capitalized_amount DECIMAL(15,2) NOT NULL,
                closing_principal DECIMAL(15,2) NOT NULL,
                trigger_event TEXT,
                trigger_loan_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE portfolio_amortization (
                entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_id INTEGER NOT NULL,
                entry_type TEXT NOT NULL,
                entry_date DATE NOT NULL,
                opening_balance DECIMAL(15,2) NOT NULL,
                interest_amount DECIMAL(15,2) NOT NULL,
                principal_change DECIMAL(15,2) DEFAULT 0,
                closing_balance DECIMAL(15,2) NOT NULL,
                event_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()

    sess = Session()
    yield sess
    sess.close()


def _insert_borrower(session, borrower_id, principal, rate, start_date, end_date):
    """Helper to insert a borrower record with portfolio fields."""
    session.execute(
        text("""
            INSERT INTO borrowers (borrower_id, borrower_name, outstanding_principal,
                portfolio_interest_rate, portfolio_start_date, portfolio_end_date)
            VALUES (:id, :name, :principal, :rate, :start, :end)
        """),
        {
            "id": borrower_id,
            "name": "Test Borrower",
            "principal": str(principal),
            "rate": str(rate),
            "start": str(start_date) if start_date else None,
            "end": str(end_date) if end_date else None,
        },
    )
    session.commit()


def _insert_accrual_entry(session, borrower_id, period_end_date, closing_principal):
    """Helper to insert an accrual ledger entry."""
    session.execute(
        text("""
            INSERT INTO accrual_ledger (borrower_id, period_start_date, period_end_date,
                opening_principal, daily_rate, days_in_period, accrued_interest,
                capitalized_amount, closing_principal, trigger_event)
            VALUES (:bid, :start, :end, :opening, :rate, :days, :interest,
                :cap, :closing, :trigger)
        """),
        {
            "bid": borrower_id,
            "start": str(period_end_date),
            "end": str(period_end_date),
            "opening": str(closing_principal),
            "rate": "0.0001780822",
            "days": 0,
            "interest": "0.00",
            "cap": "0.00",
            "closing": str(closing_principal),
            "trigger": "DISBURSEMENT",
        },
    )
    session.commit()


def _insert_amort_entry(session, borrower_id, entry_type, entry_date, opening, interest, principal_change, closing):
    """Helper to insert a portfolio amortization entry."""
    session.execute(
        text("""
            INSERT INTO portfolio_amortization (borrower_id, entry_type, entry_date,
                opening_balance, interest_amount, principal_change, closing_balance)
            VALUES (:bid, :type, :date, :opening, :interest, :pc, :closing)
        """),
        {
            "bid": borrower_id,
            "type": entry_type,
            "date": str(entry_date),
            "opening": str(opening),
            "interest": str(interest),
            "pc": str(principal_change),
            "closing": str(closing),
        },
    )
    session.commit()


# ── Tests for get_portfolio_detail ─────────────────────────────────────────────

class TestGetPortfolioDetail:
    """Tests for get_portfolio_detail function."""

    def test_returns_none_for_nonexistent_borrower(self, session):
        """Should return None when borrower does not exist."""
        result = get_portfolio_detail(session, borrower_id=9999)
        assert result is None

    def test_includes_tenure_days(self, session):
        """Should compute tenure_days as (end_date - start_date).days."""
        start = date(2024, 1, 1)
        end = date(2024, 7, 1)
        _insert_borrower(session, 1, Decimal("10000.00"), Decimal("6.5"), start, end)

        result = get_portfolio_detail(session, borrower_id=1)

        expected_tenure = (end - start).days
        assert result["tenure_days"] == expected_tenure
        assert result["tenure_days"] == 182

    def test_tenure_days_none_when_start_date_missing(self, session):
        """Should return tenure_days=None when portfolio_start_date is None."""
        _insert_borrower(session, 2, Decimal("5000.00"), Decimal("6.5"), None, date(2025, 1, 1))

        result = get_portfolio_detail(session, borrower_id=2)
        assert result["tenure_days"] is None

    def test_tenure_days_none_when_end_date_missing(self, session):
        """Should return tenure_days=None when portfolio_end_date is None."""
        _insert_borrower(session, 3, Decimal("5000.00"), Decimal("6.5"), date(2024, 1, 1), None)

        result = get_portfolio_detail(session, borrower_id=3)
        assert result["tenure_days"] is None

    def test_future_value_zero_when_dates_missing(self, session):
        """Should return future_value=0.00 when start/end dates are None."""
        _insert_borrower(session, 4, Decimal("10000.00"), Decimal("6.5"), None, None)

        result = get_portfolio_detail(session, borrower_id=4)
        assert result["future_value"] == Decimal("0.00")

    def test_future_value_computed_when_end_in_future(self, session):
        """Should compute future_value using daily compounding when end_date is in the future."""
        today = date.today()
        future_end = today + timedelta(days=365)
        _insert_borrower(session, 5, Decimal("10000.00"), Decimal("6.5"), today - timedelta(days=30), future_end)

        result = get_portfolio_detail(session, borrower_id=5)

        # Future value should be greater than the principal
        assert result["future_value"] > Decimal("10000.00")

    def test_future_value_equals_principal_when_end_in_past(self, session):
        """Should return future_value=principal when end_date has already passed."""
        past_end = date.today() - timedelta(days=30)
        past_start = past_end - timedelta(days=365)
        _insert_borrower(session, 6, Decimal("10000.00"), Decimal("6.5"), past_start, past_end)

        result = get_portfolio_detail(session, borrower_id=6)
        assert result["future_value"] == Decimal("10000.00")

    def test_current_value_included(self, session):
        """Should include current_value in the response."""
        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=335)
        _insert_borrower(session, 7, Decimal("10000.00"), Decimal("6.5"), start, end)

        result = get_portfolio_detail(session, borrower_id=7)

        # current_value should exist and be >= principal
        assert "current_value" in result
        assert result["current_value"] >= Decimal("10000.00")

    def test_current_value_uses_last_accrual_entry_date(self, session):
        """Should use the last accrual ledger entry's period_end_date as last_event_date."""
        today = date.today()
        start = today - timedelta(days=60)
        end = today + timedelta(days=305)
        _insert_borrower(session, 8, Decimal("10000.00"), Decimal("6.5"), start, end)

        # Insert an accrual entry dated today (so current_value = principal with 0 days accrual)
        _insert_accrual_entry(session, 8, today, Decimal("10000.00"))

        result = get_portfolio_detail(session, borrower_id=8)

        # With last_event_date = today, days_since_last_event = 0,
        # so current_value should equal the outstanding principal
        assert result["current_value"] == Decimal("10000.00")

    def test_response_contains_all_expected_keys(self, session):
        """Should return a dict with all portfolio fields plus computed metrics."""
        start = date(2024, 1, 1)
        end = date(2025, 1, 1)
        _insert_borrower(session, 9, Decimal("10000.00"), Decimal("6.5"), start, end)

        result = get_portfolio_detail(session, borrower_id=9)

        expected_keys = {
            "borrower_id", "portfolio_interest_rate", "portfolio_start_date",
            "portfolio_end_date", "portfolio_status", "outstanding_principal",
            "tenure_days", "future_value", "current_value",
            "monthly_projection_url",
        }
        assert set(result.keys()) == expected_keys


# ── Tests for get_portfolio_amortization ───────────────────────────────────────

class TestGetPortfolioAmortization:
    """Tests for get_portfolio_amortization function."""

    def test_returns_empty_list_when_no_schedule(self, session):
        """Should return an empty list when no amortization entries exist."""
        _insert_borrower(session, 10, Decimal("0.00"), Decimal("6.5"), None, None)
        result = get_portfolio_amortization(session, borrower_id=10)
        assert result == []

    def test_returns_stored_schedule_entries(self, session):
        """Should return the schedule entries from portfolio_amortization table."""
        _insert_borrower(session, 11, Decimal("10000.00"), Decimal("6.5"),
                         date(2024, 1, 1), date(2024, 12, 31))

        _insert_amort_entry(session, 11, "MONTHLY", date(2024, 2, 1),
                            Decimal("10000.00"), Decimal("54.79"), Decimal("0.00"), Decimal("10054.79"))
        _insert_amort_entry(session, 11, "MONTHLY", date(2024, 3, 1),
                            Decimal("10054.79"), Decimal("51.87"), Decimal("0.00"), Decimal("10106.66"))

        result = get_portfolio_amortization(session, borrower_id=11)

        assert len(result) == 2
        assert result[0]["entry_type"] == "MONTHLY"
        assert result[1]["entry_type"] == "MONTHLY"

    def test_schedule_ordered_by_date(self, session):
        """Should return entries ordered by entry_date ascending."""
        _insert_borrower(session, 12, Decimal("10000.00"), Decimal("6.5"),
                         date(2024, 1, 1), date(2024, 6, 30))

        # Insert in reverse order
        _insert_amort_entry(session, 12, "MONTHLY", date(2024, 3, 1),
                            Decimal("10054.79"), Decimal("51.87"), Decimal("0.00"), Decimal("10106.66"))
        _insert_amort_entry(session, 12, "EVENT", date(2024, 2, 15),
                            Decimal("10027.40"), Decimal("27.40"), Decimal("5000.00"), Decimal("15054.80"))
        _insert_amort_entry(session, 12, "MONTHLY", date(2024, 2, 1),
                            Decimal("10000.00"), Decimal("54.79"), Decimal("0.00"), Decimal("10054.79"))

        result = get_portfolio_amortization(session, borrower_id=12)

        assert len(result) == 3
        # Entries should be sorted by date
        dates = [r["entry_date"] for r in result]
        assert dates == sorted(dates)
