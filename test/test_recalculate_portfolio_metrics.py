"""
Unit tests for recalculate_portfolio_metrics in portfolio_calc_engine.

Validates Requirements 3.3 and 3.8:
- 3.3: After deletion, recalculate borrower's portfolio metrics including
        Future Value, total principal, active loan count, weighted rate, maturity range.
- 3.8: When all active loans are deleted, metrics set to zero.
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.business_logic.portfolio_calc_engine import (
    recalculate_portfolio_metrics,
    PortfolioMetrics,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def session():
    """Create an in-memory SQLite database with the loans table for testing."""
    engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)

    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE loans (
                loan_id INTEGER PRIMARY KEY AUTOINCREMENT,
                portfolio_manager_id INTEGER DEFAULT 1,
                borrower_id INTEGER,
                borrower_name TEXT NOT NULL,
                borrower_email TEXT,
                borrower_phone TEXT,
                borrower_address TEXT,
                principal DECIMAL(15,2) NOT NULL,
                interest_rate DECIMAL(8,4) NOT NULL,
                interest_rate_frequency TEXT DEFAULT 'ANNUAL',
                loan_term_months INTEGER NOT NULL,
                start_date DATE,
                maturity_date DATE,
                current_balance DECIMAL(15,2) NOT NULL,
                status TEXT DEFAULT 'Active',
                next_payment_date DATE,
                last_payment_date DATE,
                notes TEXT,
                is_deleted BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()

    sess = Session()
    yield sess
    sess.close()


def _insert_loan(session, borrower_id, principal, interest_rate, start_date, maturity_date, is_deleted=False):
    """Helper to insert a loan row."""
    session.execute(
        text("""
            INSERT INTO loans (borrower_id, borrower_name, principal, interest_rate,
                             loan_term_months, start_date, maturity_date, current_balance, is_deleted)
            VALUES (:borrower_id, :name, :principal, :rate, :term, :start, :maturity, :balance, :deleted)
        """),
        {
            "borrower_id": borrower_id,
            "name": "Test Borrower",
            "principal": float(principal),
            "rate": float(interest_rate),
            "term": 12,
            "start": start_date.isoformat(),
            "maturity": maturity_date.isoformat(),
            "balance": float(principal),
            "deleted": is_deleted,
        },
    )
    session.commit()


# ── Tests ──────────────────────────────────────────────────────────────────────


class TestRecalculatePortfolioMetrics:
    """Tests for recalculate_portfolio_metrics function."""

    def test_no_active_loans_returns_zero_metrics(self, session):
        """Requirement 3.8: When no active loans remain, all metrics are zero."""
        # Borrower has no loans at all
        result = recalculate_portfolio_metrics(session, borrower_id=999)

        assert result.future_value == Decimal("0.00")
        assert result.total_principal == Decimal("0.00")
        assert result.active_loan_count == 0
        assert result.weighted_rate == Decimal("0.00")
        assert result.maturity_date_range is None

    def test_all_loans_deleted_returns_zero_metrics(self, session):
        """Requirement 3.8: All deleted loans → zero metrics."""
        today = date.today()
        _insert_loan(session, 1, Decimal("10000"), Decimal("5.0"),
                     today, today + timedelta(days=365), is_deleted=True)
        _insert_loan(session, 1, Decimal("5000"), Decimal("4.0"),
                     today, today + timedelta(days=365), is_deleted=True)

        result = recalculate_portfolio_metrics(session, borrower_id=1)

        assert result.future_value == Decimal("0.00")
        assert result.total_principal == Decimal("0.00")
        assert result.active_loan_count == 0
        assert result.weighted_rate == Decimal("0.00")
        assert result.maturity_date_range is None

    def test_single_active_loan_metrics(self, session):
        """Single active loan: metrics reflect that loan's values."""
        today = date.today()
        maturity = today + timedelta(days=365)
        _insert_loan(session, 2, Decimal("10000"), Decimal("6.0"), today, maturity)

        result = recalculate_portfolio_metrics(session, borrower_id=2)

        assert result.total_principal == Decimal("10000.00")
        assert result.active_loan_count == 1
        assert result.weighted_rate == Decimal("6.0000")
        assert result.maturity_date_range == (today, maturity)
        # Future value should be > principal (positive rate, future maturity)
        assert result.future_value > Decimal("10000.00")

    def test_multiple_active_loans_weighted_rate(self, session):
        """Multiple loans: weighted_rate is principal-weighted average."""
        today = date.today()
        maturity = today + timedelta(days=365)

        # Loan 1: principal=10000, rate=5.0
        # Loan 2: principal=20000, rate=8.0
        # Weighted rate = (10000*5 + 20000*8) / 30000 = (50000 + 160000) / 30000 = 7.0
        _insert_loan(session, 3, Decimal("10000"), Decimal("5.0"), today, maturity)
        _insert_loan(session, 3, Decimal("20000"), Decimal("8.0"), today, maturity)

        result = recalculate_portfolio_metrics(session, borrower_id=3)

        assert result.total_principal == Decimal("30000.00")
        assert result.active_loan_count == 2
        assert result.weighted_rate == Decimal("7.0000")

    def test_deleted_loans_excluded_from_calculation(self, session):
        """Requirement 3.3: Only non-deleted loans used in recalculation."""
        today = date.today()
        maturity = today + timedelta(days=365)

        # Active loan
        _insert_loan(session, 4, Decimal("15000"), Decimal("6.5"), today, maturity)
        # Deleted loan — should be excluded
        _insert_loan(session, 4, Decimal("5000"), Decimal("10.0"),
                     today, maturity, is_deleted=True)

        result = recalculate_portfolio_metrics(session, borrower_id=4)

        assert result.total_principal == Decimal("15000.00")
        assert result.active_loan_count == 1
        assert result.weighted_rate == Decimal("6.5000")

    def test_maturity_date_range_uses_min_start_max_maturity(self, session):
        """maturity_date_range returns (earliest start, latest maturity)."""
        start1 = date(2024, 1, 1)
        start2 = date(2024, 6, 1)
        maturity1 = date(2025, 1, 1)
        maturity2 = date(2026, 6, 1)

        _insert_loan(session, 5, Decimal("10000"), Decimal("5.0"), start1, maturity1)
        _insert_loan(session, 5, Decimal("10000"), Decimal("5.0"), start2, maturity2)

        result = recalculate_portfolio_metrics(session, borrower_id=5)

        assert result.maturity_date_range == (start1, maturity2)

    def test_future_value_zero_when_maturity_in_past(self, session):
        """When maturity is in the past, future_value equals total_principal."""
        past_start = date(2020, 1, 1)
        past_maturity = date(2021, 1, 1)

        _insert_loan(session, 6, Decimal("10000"), Decimal("5.0"), past_start, past_maturity)

        result = recalculate_portfolio_metrics(session, borrower_id=6)

        assert result.total_principal == Decimal("10000.00")
        assert result.future_value == Decimal("10000.00")

    def test_returns_portfolio_metrics_dataclass(self, session):
        """Function returns a PortfolioMetrics instance."""
        result = recalculate_portfolio_metrics(session, borrower_id=999)
        assert isinstance(result, PortfolioMetrics)
