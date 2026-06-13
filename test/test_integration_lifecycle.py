"""
Integration tests for full portfolio lifecycle.

Tests:
1. Create portfolio → add multiple loans → remove one → verify balance and schedule
2. Edit metadata (rate change) → verify schedule regeneration with new rate
3. Monthly projection returns correct historical vs projected split

Requirements: 1.1, 2.1, 2.2, 4.3, 5.3, 7.4, 7.5
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date, timedelta
from decimal import Decimal
from dateutil.relativedelta import relativedelta

from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo
from backend.data_access import portfolio_event_repo
from backend.data_access import portfolio_amort_repo
from backend.data_access import accrual_ledger_repo
from backend.business_logic.loan_service import create_loan, delete_loan_with_recalculation, CreateLoanDTO
from backend.business_logic.portfolio_service import (
    update_portfolio_metadata,
    get_portfolio_amortization,
    PortfolioMetadataDTO,
)
from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    LoanSummary,
    AccrualPeriod,
)


# ── Test setup ─────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for this module."""
    init_db()
    # Seed a test user (ADMIN role) for created_by FK and authorization
    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'admin_lifecycle', 'admin_lc@example.com', 'fakehash', 'ADMIN', TRUE)
            """)
        )
        conn.commit()
    yield


@pytest.fixture()
def session():
    """Provide a fresh session for each test."""
    sess = SessionLocal()
    try:
        yield sess
    finally:
        sess.close()


def _create_borrower(session, name: str = "Lifecycle Test Borrower") -> int:
    """Create a borrower and return the borrower_id."""
    borrower = borrower_repo.create(session, {"borrower_name": name})
    session.commit()
    return borrower.borrower_id


# ── Test 1: Full lifecycle (create → add loans → remove → verify) ─────────────


class TestFullLifecycle:
    """
    Validates: Requirements 1.1, 2.1, 2.2, 5.3

    Creates a portfolio with two loans, verifies combined state,
    then removes one loan and verifies the updated state.
    """

    def test_create_add_loans_remove_verify(self, session):
        """
        Full lifecycle:
        1. Create a borrower
        2. Create loan1 ($30,000, 12 months, start=2025-01-01)
        3. Create loan2 ($20,000, 24 months, start=2025-01-01)
        4. Verify: outstanding_principal = $50,000, 2 DISBURSEMENT events, schedule has entries
        5. Delete loan1
        6. Verify: outstanding_principal decreased, 1 REMOVAL event, schedule still has entries
        """
        # Step 1: Create borrower
        borrower_id = _create_borrower(session, "Full Lifecycle Borrower")

        # Step 2: Create loan1
        payload1 = CreateLoanDTO(
            borrower_name="Full Lifecycle Borrower",
            principal=Decimal("30000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 1, 1),
            borrower_id=borrower_id,
        )
        loan1 = create_loan(session, user_id=1, payload=payload1)
        session.commit()

        # Step 3: Create loan2
        payload2 = CreateLoanDTO(
            borrower_name="Full Lifecycle Borrower",
            principal=Decimal("20000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=24,
            start_date=date(2025, 1, 1),
            borrower_id=borrower_id,
        )
        loan2 = create_loan(session, user_id=1, payload=payload2)
        session.commit()

        # Step 4: Verify combined state
        portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
        outstanding = Decimal(str(portfolio_state["outstanding_principal"]))

        # Since both loans are on the same day, outstanding should be $50,000
        # (second loan same-day means zero interest for first period)
        assert outstanding == Decimal("50000.00"), (
            f"Expected outstanding_principal ~$50,000, got {outstanding}"
        )

        # Verify 2 DISBURSEMENT events
        events = portfolio_event_repo.list_events(session, borrower_id)
        disbursement_events = [e for e in events if e["event_type"] == "DISBURSEMENT"]
        assert len(disbursement_events) == 2, (
            f"Expected 2 DISBURSEMENT events, got {len(disbursement_events)}"
        )

        # Verify schedule has entries
        schedule = portfolio_amort_repo.get_schedule(session, borrower_id)
        assert len(schedule) > 0, "Expected amortization schedule entries"

        # Step 5: Delete loan1
        delete_loan_with_recalculation(
            session, loan_id=loan1.loan_id, user_id=1, role="ADMIN"
        )
        session.commit()

        # Step 6: Verify after removal
        portfolio_state_after = borrower_repo.get_portfolio_state(session, borrower_id)
        outstanding_after = Decimal(str(portfolio_state_after["outstanding_principal"]))

        # outstanding_principal should have decreased (removal of $30,000 principal)
        assert outstanding_after < outstanding, (
            f"Expected outstanding to decrease after removal. "
            f"Before: {outstanding}, After: {outstanding_after}"
        )

        # There should be around $20,000 remaining (the second loan's principal)
        # With possible interest capitalization, it could be slightly above $20,000
        assert outstanding_after >= Decimal("20000.00"), (
            f"Expected at least $20,000 remaining (loan2 principal), got {outstanding_after}"
        )
        assert outstanding_after < Decimal("30000.00"), (
            f"Expected less than $30,000 after removing $30,000 loan, got {outstanding_after}"
        )

        # Verify 1 REMOVAL event
        events_after = portfolio_event_repo.list_events(session, borrower_id)
        removal_events = [e for e in events_after if e["event_type"] == "REMOVAL"]
        assert len(removal_events) == 1, (
            f"Expected 1 REMOVAL event, got {len(removal_events)}"
        )

        # Verify schedule still has entries (loan2 is still active)
        schedule_after = portfolio_amort_repo.get_schedule(session, borrower_id)
        assert len(schedule_after) > 0, (
            "Expected amortization schedule entries after removal (loan2 still active)"
        )


# ── Test 2: Rate change → schedule regeneration ──────────────────────────────


class TestRateChangeScheduleRegeneration:
    """
    Validates: Requirements 4.3, 5.3

    Changes the portfolio interest rate via metadata update and
    verifies that the amortization schedule is regenerated with the new rate.
    """

    def test_rate_change_regenerates_schedule(self, session):
        """
        1. Create borrower and loan ($50,000, rate 6.5%, start=2025-01-01, 12 months)
        2. Get schedule entries (rate = 6.5%)
        3. Change rate to 8.0% via update_portfolio_metadata
        4. Get schedule entries again
        5. Verify: schedule entries changed (different interest amounts), new entries use 8% rate
        """
        # Step 1: Create borrower and loan
        borrower_id = _create_borrower(session, "Rate Change Borrower")

        payload = CreateLoanDTO(
            borrower_name="Rate Change Borrower",
            principal=Decimal("50000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 1, 1),
            borrower_id=borrower_id,
        )
        loan = create_loan(session, user_id=1, payload=payload)
        session.commit()

        # Step 2: Get schedule at original rate (6.5%)
        schedule_before = get_portfolio_amortization(session, borrower_id)
        assert len(schedule_before) > 0, "Expected schedule entries after loan creation"

        # Capture interest amounts from original schedule
        interest_amounts_before = [
            Decimal(str(entry["interest_amount"])) for entry in schedule_before
            if Decimal(str(entry["interest_amount"])) > 0
        ]

        # Step 3: Change rate to 8.0%
        metadata_payload = PortfolioMetadataDTO(interest_rate=Decimal("8.0"))
        result = update_portfolio_metadata(
            session, borrower_id, user_id=1, role="ADMIN", payload=metadata_payload
        )
        session.commit()

        # Verify response indicates financial fields changed
        assert result["financial_fields_changed"] is True
        assert "amortization_schedule" in result

        # Step 4: Get schedule at new rate (8.0%)
        schedule_after = get_portfolio_amortization(session, borrower_id)
        assert len(schedule_after) > 0, "Expected schedule entries after rate change"

        # Capture interest amounts from new schedule
        interest_amounts_after = [
            Decimal(str(entry["interest_amount"])) for entry in schedule_after
            if Decimal(str(entry["interest_amount"])) > 0
        ]

        # Step 5: Verify schedule changed
        # With a higher rate (8% vs 6.5%), interest amounts should generally be higher
        assert len(interest_amounts_before) > 0, "Original schedule should have interest entries"
        assert len(interest_amounts_after) > 0, "New schedule should have interest entries"

        # Compare the first interest entry - 8% rate should produce higher interest
        # than 6.5% for the same principal and time period
        assert interest_amounts_after[0] > interest_amounts_before[0], (
            f"Expected higher interest with 8% rate. "
            f"Before (6.5%): {interest_amounts_before[0]}, "
            f"After (8.0%): {interest_amounts_after[0]}"
        )

        # Verify the portfolio_interest_rate was updated
        portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
        stored_rate = Decimal(str(portfolio_state["portfolio_interest_rate"]))
        assert stored_rate == Decimal("8.0") or stored_rate == Decimal("8.0000"), (
            f"Expected stored rate to be 8.0, got {stored_rate}"
        )


# ── Test 3: Monthly projection historical vs projected split ──────────────────


class TestMonthlyProjectionHistoricalVsProjected:
    """
    Validates: Requirements 7.4, 7.5

    Verifies that the monthly projection correctly splits between
    historical months (using actual accrual data) and future months
    (using projected compounding).
    """

    def test_monthly_projection_split(self, session):
        """
        1. Create borrower and loan ($50,000, start=2 months ago, 12 months)
        2. Get monthly projection via generate_monthly_projection
        3. Identify past months vs future months
        4. Verify: there are both historical and future months in the result
        5. Verify: future months have projected growth (closing > opening when no removal events)
        """
        # Step 1: Create borrower and loan (start 2 months ago)
        today = date.today()
        start_date = today - relativedelta(months=2)
        # Ensure start_date is the 1st of the month for cleaner boundaries
        start_date = date(start_date.year, start_date.month, 1)

        borrower_id = _create_borrower(session, "Projection Split Borrower")

        payload = CreateLoanDTO(
            borrower_name="Projection Split Borrower",
            principal=Decimal("50000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=start_date,
            borrower_id=borrower_id,
        )
        loan = create_loan(session, user_id=1, payload=payload)
        session.commit()

        # Step 2: Generate monthly projection
        # Get accrual ledger for the borrower
        ledger_rows = accrual_ledger_repo.get_ledger(session, borrower_id)
        accrual_ledger = []
        for row in ledger_rows:
            start_dt = row.period_start_date
            if isinstance(start_dt, str):
                start_dt = date.fromisoformat(start_dt)
            end_dt = row.period_end_date
            if isinstance(end_dt, str):
                end_dt = date.fromisoformat(end_dt)

            accrual_ledger.append(AccrualPeriod(
                start_date=start_dt,
                end_date=end_dt,
                opening_principal=row.opening_principal,
                daily_rate=row.daily_rate,
                days=row.days_in_period,
                accrued_interest=row.accrued_interest,
                capitalized_amount=row.capitalized_amount,
                closing_principal=row.closing_principal,
            ))

        # Build loan summary
        maturity_date = start_date + relativedelta(months=12)
        loans = [LoanSummary(
            loan_id=loan.loan_id,
            principal=Decimal("50000.00"),
            start_date=start_date,
            maturity_date=maturity_date,
            interest_rate=Decimal("6.5"),
            created_at=start_date,
        )]

        # Get portfolio events for event-based tracking
        events = portfolio_event_repo.list_events(session, borrower_id)

        # Generate projection
        rows = generate_monthly_projection(
            borrower_id=borrower_id,
            accrual_ledger=accrual_ledger,
            loans=loans,
            common_maturity_date=maturity_date,
            current_date=today,
            effective_annual_rate=Decimal("6.5"),
            portfolio_events=events,
        )

        # Step 3 & 4: Identify historical vs future months
        assert len(rows) > 0, "Expected monthly projection rows"

        historical_months = []
        future_months = []

        for row in rows:
            # Parse the month_year to determine if it's historical or future
            year, month = row.month_year.split("-")
            month_start = date(int(year), int(month), 1)

            # A month is historical if its last day is on or before today
            if month_start.month == 12:
                next_month_start = date(month_start.year + 1, 1, 1)
            else:
                next_month_start = date(month_start.year, month_start.month + 1, 1)
            month_end = next_month_start - timedelta(days=1)

            if month_end <= today:
                historical_months.append(row)
            elif month_start > today:
                future_months.append(row)
            # else: current month (split between historical and future)

        # There should be at least 1 historical month (we started 2 months ago)
        assert len(historical_months) >= 1, (
            f"Expected at least 1 historical month, got {len(historical_months)}. "
            f"Start date: {start_date}, today: {today}"
        )

        # There should be future months (loan has 12 months total, only 2 elapsed)
        assert len(future_months) >= 1, (
            f"Expected at least 1 future month, got {len(future_months)}. "
            f"Start date: {start_date}, today: {today}, maturity: {maturity_date}"
        )

        # Step 5: Verify future months have projected growth
        # For future months with no events, closing_balance > opening_balance
        # because daily compounding adds interest
        for row in future_months:
            if row.opening_balance > Decimal("0") and row.principal_removed == Decimal("0"):
                assert row.closing_balance >= row.opening_balance, (
                    f"Future month {row.month_year}: closing_balance ({row.closing_balance}) "
                    f"should be >= opening_balance ({row.opening_balance}) "
                    f"due to compounding interest"
                )
                # When there's a positive opening balance and no removals,
                # interest should accrue making closing > opening
                if row.principal_added == Decimal("0"):
                    assert row.closing_balance > row.opening_balance, (
                        f"Future month {row.month_year}: expected growth from compounding. "
                        f"Opening: {row.opening_balance}, Closing: {row.closing_balance}"
                    )
