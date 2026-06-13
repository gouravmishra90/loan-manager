"""
Portfolio Calculation Engine for the Loan Management System.

Pure computation module — no HTTP or database concerns.
Implements daily pro-rata compounded interest logic, capitalization,
and portfolio metric computation using Python's Decimal type for precision.

All monetary amounts are rounded to 2 decimal places using ROUND_HALF_UP.
Daily rates are computed to 10 decimal places of precision.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session
import calendar


# ── Custom Exceptions ──────────────────────────────────────────────────────────

class OverpaymentError(Exception):
    """
    Raised when a repayment amount exceeds the outstanding principal plus accrued interest.

    Attributes:
        repayment_amount: The attempted repayment amount.
        max_allowable: The maximum allowable repayment (principal + accrued interest).
        message: Human-readable error message.
    """

    def __init__(
        self,
        repayment_amount: Decimal,
        max_allowable: Decimal,
        message: str = None,
    ):
        self.repayment_amount = repayment_amount
        self.max_allowable = max_allowable
        if message is None:
            message = (
                f"Repayment amount {repayment_amount} exceeds the maximum allowable "
                f"repayment of {max_allowable} (outstanding principal + accrued interest)."
            )
        self.message = message
        super().__init__(self.message)


# ── Constants ──────────────────────────────────────────────────────────────────

_DAYS_IN_YEAR = Decimal("36500")  # 365 * 100 (rate is percentage, so divide by 36500)
_DAILY_RATE_PRECISION = Decimal("0.0000000001")  # 10 decimal places
_MONETARY_PRECISION = Decimal("0.01")  # 2 decimal places


# ── Dataclasses ────────────────────────────────────────────────────────────────

@dataclass
class AccrualPeriod:
    """
    Represents a single accrual period in the interest calculation lifecycle.

    Compatible with accrual_ledger_repo.insert_period which expects attributes:
    start_date, end_date, opening_principal, daily_rate, days, accrued_interest,
    capitalized_amount, closing_principal.
    """
    start_date: date
    end_date: date
    opening_principal: Decimal
    daily_rate: Decimal
    days: int
    accrued_interest: Decimal
    capitalized_amount: Decimal
    closing_principal: Decimal


@dataclass
class LoanSummary:
    """
    Summary of a loan record used in monthly projection calculations.

    Contains the minimal set of loan fields needed to compute the monthly
    projection report without requiring full loan model access.
    """
    loan_id: int
    principal: Decimal
    start_date: date
    maturity_date: date
    interest_rate: Decimal
    created_at: date


@dataclass
class MonthlyRow:
    """
    Represents a single month in the Monthly Projection Report (legacy).

    Contains all fields required by Requirement 6.3: Month/Year, Opening Balance,
    Principal Added, Principal Removed/Repaid, Interest Accrued, Interest Capitalized,
    Closing Balance, Projected Future Value, and Portfolio Maturity Date.
    """
    month_year: str  # Format: "YYYY-MM" (e.g., "2024-01")
    opening_balance: Decimal
    principal_added: Decimal
    principal_removed: Decimal
    interest_accrued: Decimal
    interest_capitalized: Decimal
    closing_balance: Decimal
    projected_future_value: Decimal
    portfolio_maturity_date: date


@dataclass
class ProjectionPeriodRow:
    """
    Represents a single period in the Monthly Projection Report.

    Each period is bounded by either calendar month boundaries or event dates
    (DISBURSEMENT, REMOVAL, REPAYMENT). Interest is calculated uniformly
    using daily compounding for the exact number of days in the period.
    """
    period_start: date
    period_end: date
    opening_balance: Decimal
    principal_change: Decimal  # Positive for DISBURSEMENT, negative for REMOVAL/REPAYMENT
    balance_after_event: Decimal
    days: int
    interest_accrued: Decimal
    closing_balance: Decimal
    event_type: Optional[str]  # "DISBURSEMENT", "REPAYMENT", "REMOVAL", or None


# ── Core Calculation Functions ─────────────────────────────────────────────────

def compute_daily_rate(annual_rate_pct: Decimal) -> Decimal:
    """
    Compute the daily interest rate from an annual percentage rate.

    Formula: daily_rate = annual_rate_pct / 36500

    The annual rate is expressed as a percentage (e.g., 5.0 means 5%).
    Division by 36500 accounts for both the percentage-to-decimal conversion
    (÷100) and the 365-day year (÷365).

    Returns Decimal("0") if annual_rate_pct is 0 (no interest).
    Result is quantized to 10 decimal places.

    Args:
        annual_rate_pct: Annual interest rate as a percentage (e.g., 5.0 for 5%).

    Returns:
        Daily rate as a Decimal with 10 decimal places of precision.
    """
    annual_rate_pct = Decimal(str(annual_rate_pct))

    if annual_rate_pct == Decimal("0"):
        return Decimal("0").quantize(_DAILY_RATE_PRECISION)

    daily_rate = annual_rate_pct / _DAYS_IN_YEAR
    return daily_rate.quantize(_DAILY_RATE_PRECISION, rounding=ROUND_HALF_UP)


def compute_accrued_interest(
    principal: Decimal, daily_rate: Decimal, days: int
) -> Decimal:
    """
    Compute accrued interest for a given period.

    Formula: accrued_interest = principal × daily_rate × days

    Result is rounded to 2 decimal places using ROUND_HALF_UP.
    Negative principal is clamped to Decimal("0.00").

    Args:
        principal: The outstanding principal balance.
        daily_rate: The daily interest rate (from compute_daily_rate).
        days: Number of days in the accrual period.

    Returns:
        Accrued interest rounded to 2 decimal places.
    """
    principal = Decimal(str(principal))
    daily_rate = Decimal(str(daily_rate))

    # Clamp negative principal to zero
    if principal < Decimal("0"):
        principal = Decimal("0.00")

    if days <= 0:
        return Decimal("0.00")

    accrued = principal * daily_rate * days
    return accrued.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)


def capitalize(principal: Decimal, accrued_interest: Decimal) -> Decimal:
    """
    Capitalize accrued interest by adding it to the outstanding principal.

    Args:
        principal: Current outstanding principal.
        accrued_interest: Accrued interest to capitalize.

    Returns:
        New principal after capitalization (principal + accrued_interest).
    """
    principal = Decimal(str(principal))
    accrued_interest = Decimal(str(accrued_interest))

    result = principal + accrued_interest

    # Clamp negative result to zero (indicates logic error)
    if result < Decimal("0"):
        return Decimal("0.00")

    return result


def compute_portfolio_future_value(
    current_principal: Decimal,
    annual_rate_pct: Decimal,
    from_date: date,
    to_date: date,
) -> Decimal:
    """
    Project portfolio value forward using daily compounding.

    Formula: future_value = current_principal × (1 + daily_rate) ^ days

    Uses the daily pro-rata compounded model where interest compounds daily.

    Args:
        current_principal: Current principal balance to project from.
        annual_rate_pct: Annual interest rate as a percentage.
        from_date: Start date of projection (inclusive).
        to_date: End date of projection (inclusive).

    Returns:
        Projected future value rounded to 2 decimal places.

    Raises:
        ValueError: If to_date is before from_date.
    """
    current_principal = Decimal(str(current_principal))
    annual_rate_pct = Decimal(str(annual_rate_pct))

    # Clamp negative principal to zero
    if current_principal < Decimal("0"):
        current_principal = Decimal("0.00")

    # Validate date ordering
    if to_date < from_date:
        raise ValueError(
            f"to_date ({to_date}) must not be before from_date ({from_date})"
        )

    days = (to_date - from_date).days

    if days == 0:
        return current_principal.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    daily_rate = compute_daily_rate(annual_rate_pct)

    if daily_rate == Decimal("0"):
        return current_principal.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    # future_value = principal × (1 + daily_rate) ^ days
    growth_factor = (Decimal("1") + daily_rate) ** days
    future_value = current_principal * growth_factor

    return future_value.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)


def compute_tenure_days(start_date: date, end_date: date) -> int:
    """
    Compute the number of days between two dates (portfolio tenure).

    Returns the integer number of days from start_date to end_date.
    A tenure where end_date equals start_date returns 0.

    Args:
        start_date: The portfolio start date.
        end_date: The portfolio end date (maturity date).

    Returns:
        Number of days between start_date and end_date.

    Raises:
        ValueError: If end_date is before start_date.
    """
    if end_date < start_date:
        raise ValueError(
            f"end_date ({end_date}) must not be before start_date ({start_date})"
        )
    return (end_date - start_date).days


# ── Repayment Validation ───────────────────────────────────────────────────────

def validate_repayment(
    principal: Decimal, accrued_interest: Decimal, repayment_amount: Decimal
) -> None:
    """
    Validate that a repayment does not exceed outstanding principal + accrued interest.

    This implements Requirement 5.11: if the repayment amount exceeds the current
    outstanding principal plus accrued interest, the transaction is rejected with
    an error indicating the maximum allowable repayment amount.

    Args:
        principal: The current outstanding principal balance.
        accrued_interest: The accrued (uncapitalized) interest up to the repayment date.
        repayment_amount: The repayment amount to validate.

    Raises:
        OverpaymentError: If repayment_amount > principal + accrued_interest.
            The error includes the maximum allowable repayment amount.
    """
    principal = Decimal(str(principal))
    accrued_interest = Decimal(str(accrued_interest))
    repayment_amount = Decimal(str(repayment_amount))

    max_allowable = (principal + accrued_interest).quantize(
        _MONETARY_PRECISION, rounding=ROUND_HALF_UP
    )

    if repayment_amount > max_allowable:
        raise OverpaymentError(
            repayment_amount=repayment_amount,
            max_allowable=max_allowable,
        )


# ── Portfolio Metrics ──────────────────────────────────────────────────────────


def compute_current_value(
    outstanding_principal: Decimal,
    annual_rate_pct: Decimal,
    last_event_date: date,
    today: Optional[date] = None,
) -> Decimal:
    """
    Compute the current value of a portfolio as of today.

    Current_Value = outstanding_principal + (outstanding_principal × daily_rate × days_since_last_event)

    Where:
    - daily_rate = annual_rate_pct / 36500
    - days_since_last_event = (today - last_event_date).days

    Dynamically computed on each request, never persisted (Requirement 13.3).

    Args:
        outstanding_principal: The portfolio's outstanding principal balance.
        annual_rate_pct: Annual interest rate as a percentage (e.g., 6.5 for 6.5%).
        last_event_date: Date of the most recent portfolio event.
        today: The reference date for computation. Defaults to date.today() if None.

    Returns:
        Current value rounded to 2 decimal places using ROUND_HALF_UP.
    """
    outstanding_principal = Decimal(str(outstanding_principal))
    annual_rate_pct = Decimal(str(annual_rate_pct))

    # If outstanding_principal is 0 or negative, return 0.00
    if outstanding_principal <= Decimal("0"):
        return Decimal("0.00")

    # Default today to current date
    if today is None:
        today = date.today()

    # Compute days since last event
    days_since_last_event = (today - last_event_date).days

    # If days_since_last_event is 0 or negative, return principal rounded to 2dp
    if days_since_last_event <= 0:
        return outstanding_principal.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    # Compute daily rate and accrued interest using existing functions
    daily_rate = compute_daily_rate(annual_rate_pct)
    accrued_interest = compute_accrued_interest(
        outstanding_principal, daily_rate, days_since_last_event
    )

    # Current Value = outstanding_principal + accrued_interest
    current_value = outstanding_principal + accrued_interest
    return current_value.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)


@dataclass
class PortfolioMetrics:
    """
    Holds recalculated portfolio-level metrics for a borrower.

    Attributes:
        future_value: Projected portfolio value at the common maturity date.
        total_principal: Sum of principal amounts across all active loans.
        active_loan_count: Number of non-deleted loans for the borrower.
        weighted_rate: Principal-weighted average annual interest rate.
        maturity_date_range: Tuple of (earliest_start_date, latest_maturity_date)
                             or None when no active loans exist.
    """
    future_value: Decimal
    total_principal: Decimal
    active_loan_count: int
    weighted_rate: Decimal
    maturity_date_range: Optional[tuple]


def recalculate_portfolio_metrics(session: Session, borrower_id: int) -> PortfolioMetrics:
    """
    Recompute portfolio metrics for a borrower using only non-deleted loans.

    Computes: Future Value, total_principal, active_loan_count, weighted_rate,
    and maturity_date_range. When no active loans remain, all metrics are zeroed.

    Args:
        session: Active SQLAlchemy session.
        borrower_id: The borrower whose portfolio metrics should be recalculated.

    Returns:
        PortfolioMetrics dataclass with the recomputed values.
    """
    # Query all active (non-deleted) loans for the borrower
    rows = session.execute(
        text("""
            SELECT principal, interest_rate, start_date, maturity_date
            FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
        """),
        {"borrower_id": borrower_id},
    ).fetchall()

    # No active loans — return zero metrics
    if not rows:
        return PortfolioMetrics(
            future_value=Decimal("0.00"),
            total_principal=Decimal("0.00"),
            active_loan_count=0,
            weighted_rate=Decimal("0.00"),
            maturity_date_range=None,
        )

    # Compute total_principal and active_loan_count
    total_principal = Decimal("0")
    active_loan_count = len(rows)
    weighted_rate_numerator = Decimal("0")

    start_dates = []
    maturity_dates = []

    for row in rows:
        principal = Decimal(str(row.principal))
        rate = Decimal(str(row.interest_rate))

        total_principal += principal
        weighted_rate_numerator += principal * rate

        if row.start_date is not None:
            # Handle string dates from SQLite
            if isinstance(row.start_date, str):
                start_dates.append(date.fromisoformat(row.start_date))
            else:
                start_dates.append(row.start_date)

        if row.maturity_date is not None:
            if isinstance(row.maturity_date, str):
                maturity_dates.append(date.fromisoformat(row.maturity_date))
            else:
                maturity_dates.append(row.maturity_date)

    # Round total principal
    total_principal = total_principal.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    # Compute weighted average rate (weighted by principal)
    if total_principal > Decimal("0"):
        weighted_rate = (weighted_rate_numerator / total_principal).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
    else:
        weighted_rate = Decimal("0.00")

    # Determine maturity date range
    if start_dates and maturity_dates:
        maturity_date_range = (min(start_dates), max(maturity_dates))
    else:
        maturity_date_range = None

    # Compute Future Value using daily compounding from today to common_maturity_date
    # Use the borrower's common_maturity_date (latest maturity across active loans)
    today = date.today()
    if maturity_dates and max(maturity_dates) > today:
        common_maturity = max(maturity_dates)
        future_value = compute_portfolio_future_value(
            current_principal=total_principal,
            annual_rate_pct=weighted_rate,
            from_date=today,
            to_date=common_maturity,
        )
    else:
        # Maturity already passed or no maturity dates — FV equals current principal
        future_value = total_principal

    return PortfolioMetrics(
        future_value=future_value,
        total_principal=total_principal,
        active_loan_count=active_loan_count,
        weighted_rate=weighted_rate,
        maturity_date_range=maturity_date_range,
    )


# ── Accrual Ledger Integration ─────────────────────────────────────────────────

def create_and_persist_accrual_period(
    session: Session,
    borrower_id: int,
    event_date: date,
    trigger_event: str,
    trigger_loan_id: Optional[int] = None,
    annual_rate_pct: Optional[Decimal] = None,
) -> AccrualPeriod:
    """
    Create an AccrualPeriod for the interval since the last ledger entry and persist it.

    Retrieves the last ledger entry for the borrower to determine the opening state.
    Computes accrued interest from the last entry's end_date to event_date.
    Handles same-day transactions (days=0, accrued_interest=0).

    If no prior ledger entry exists (first event for borrower), creates a period
    starting and ending on event_date with zero accrual.

    The annual_rate_pct parameter is used to compute the daily rate. If not provided,
    a weighted rate is computed from the borrower's active loans.

    Args:
        session: Active SQLAlchemy session.
        borrower_id: The borrower whose ledger is being updated.
        event_date: The date of the capitalization event.
        trigger_event: Description of what triggered this period (e.g., "loan_creation",
                       "loan_deletion", "repayment", "report_generation").
        trigger_loan_id: Optional loan_id that triggered this event.
        annual_rate_pct: Optional annual rate to use. If None, computed from active loans.

    Returns:
        The created AccrualPeriod (already persisted to DB via accrual_ledger_repo).
    """
    from backend.data_access import accrual_ledger_repo

    # Retrieve the last ledger entry to determine opening state
    ledger = accrual_ledger_repo.get_ledger(session, borrower_id)

    if ledger:
        last_entry = ledger[-1]
        opening_principal = Decimal(str(last_entry.closing_principal))
        # Parse period_end_date (SQLite may return string)
        if isinstance(last_entry.period_end_date, str):
            period_start = date.fromisoformat(last_entry.period_end_date)
        else:
            period_start = last_entry.period_end_date
    else:
        # First entry for this borrower — start with zero principal
        # The caller should handle the initial principal setup separately
        opening_principal = Decimal("0.00")
        period_start = event_date

    # Determine the daily rate
    if annual_rate_pct is not None:
        daily_rate = compute_daily_rate(annual_rate_pct)
    else:
        # Compute weighted rate from active loans
        metrics = recalculate_portfolio_metrics(session, borrower_id)
        daily_rate = compute_daily_rate(metrics.weighted_rate)

    # Compute days in period
    days = max((event_date - period_start).days, 0)

    # Compute accrued interest
    accrued_interest = compute_accrued_interest(opening_principal, daily_rate, days)

    # Capitalized amount equals accrued interest (standard capitalization)
    capitalized_amount = accrued_interest

    # Closing principal = opening + capitalized
    closing_principal = capitalize(opening_principal, capitalized_amount)

    # Create the AccrualPeriod
    period = AccrualPeriod(
        start_date=period_start,
        end_date=event_date,
        opening_principal=opening_principal,
        daily_rate=daily_rate,
        days=days,
        accrued_interest=accrued_interest,
        capitalized_amount=capitalized_amount,
        closing_principal=closing_principal,
    )

    # Attach trigger metadata (used by accrual_ledger_repo.insert_period)
    period.trigger_event = trigger_event  # type: ignore[attr-defined]
    period.trigger_loan_id = trigger_loan_id  # type: ignore[attr-defined]

    # Persist
    accrual_ledger_repo.insert_period(session, borrower_id, period)

    return period


# ── Portfolio-Level Amortization ────────────────────────────────────────────────

@dataclass
class PortfolioAmortEntry:
    """A single entry in the portfolio-level amortization schedule."""
    entry_type: str          # 'MONTHLY' or 'EVENT'
    entry_date: date
    opening_balance: Decimal
    interest_amount: Decimal
    principal_change: Decimal
    closing_balance: Decimal
    event_id: Optional[int] = None


def generate_portfolio_amortization(
    start_date: date,
    end_date: date,
    current_principal: Decimal,
    annual_rate_pct: Decimal,
    events: List[dict],
) -> List[PortfolioAmortEntry]:
    """
    Generate a hybrid monthly + event-driven amortization schedule.

    Creates one MONTHLY entry per calendar month boundary, plus one EVENT
    entry for each portfolio event within a month. Events ordered by
    (event_date, created_at).

    Interest for each sub-period: principal × daily_rate × days_in_sub_period

    Args:
        start_date: Portfolio start date (schedule begins here).
        end_date: Portfolio end date (schedule ends here).
        current_principal: The opening principal balance at start_date.
        annual_rate_pct: Annual interest rate as a percentage (e.g., 6.5 for 6.5%).
        events: List of dicts with keys: event_date, amount, event_id, created_at.
                event_date is a date object, amount is the principal change (signed),
                event_id is int, created_at is used for same-day ordering.

    Returns:
        List of PortfolioAmortEntry objects ordered chronologically.
    """
    current_principal = Decimal(str(current_principal))
    annual_rate_pct = Decimal(str(annual_rate_pct))
    daily_rate = compute_daily_rate(annual_rate_pct)

    # Sort events by (event_date, created_at) for deterministic ordering
    sorted_events = sorted(
        events,
        key=lambda e: (e["event_date"], e["created_at"]),
    )

    # Build list of month boundaries from start_date to end_date
    month_boundaries: List[date] = []
    current_month = _next_month_start(start_date)
    while current_month <= end_date:
        month_boundaries.append(current_month)
        current_month = _next_month_start(current_month)

    # Merge month boundaries and event dates into a single timeline of "cut points"
    # Each cut point generates an entry. We process the schedule period by period.
    entries: List[PortfolioAmortEntry] = []
    balance = current_principal
    period_start = start_date

    # Build a unified timeline of (date, type, event_or_none) tuples
    # Month boundaries are at the first day of each month (represent end of previous month)
    timeline: List[tuple] = []

    for mb in month_boundaries:
        timeline.append((mb, "MONTHLY", None))

    for ev in sorted_events:
        timeline.append((ev["event_date"], "EVENT", ev))

    # Sort timeline by (date, type_priority) where EVENT comes before MONTHLY on same date
    # This ensures events are processed before the month-end entry on the same day
    def sort_key(item):
        d, entry_type, _ = item
        # Events before monthly on same date
        type_priority = 0 if entry_type == "EVENT" else 1
        # For events on same date, use created_at for sub-ordering (already sorted above)
        return (d, type_priority)

    timeline.sort(key=sort_key)

    # Filter out timeline entries outside the schedule range
    timeline = [(d, t, e) for d, t, e in timeline if start_date <= d <= end_date]

    # Process timeline to generate entries
    for item_date, item_type, event in timeline:
        # Calculate days elapsed since last period start
        days_elapsed = (item_date - period_start).days

        # Compute interest for this sub-period
        interest = compute_accrued_interest(balance, daily_rate, days_elapsed)

        if item_type == "MONTHLY":
            # MONTHLY entry: no principal change, interest accrues
            entry = PortfolioAmortEntry(
                entry_type="MONTHLY",
                entry_date=item_date,
                opening_balance=balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
                interest_amount=interest,
                principal_change=Decimal("0.00"),
                closing_balance=(balance + interest).quantize(
                    _MONETARY_PRECISION, rounding=ROUND_HALF_UP
                ),
                event_id=None,
            )
            entries.append(entry)
            balance = balance + interest
            period_start = item_date

        elif item_type == "EVENT" and event is not None:
            # EVENT entry: interest accrues, then principal changes
            principal_change = Decimal(str(event["amount"]))
            closing = balance + interest + principal_change

            entry = PortfolioAmortEntry(
                entry_type="EVENT",
                entry_date=item_date,
                opening_balance=balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
                interest_amount=interest,
                principal_change=principal_change.quantize(
                    _MONETARY_PRECISION, rounding=ROUND_HALF_UP
                ),
                closing_balance=closing.quantize(
                    _MONETARY_PRECISION, rounding=ROUND_HALF_UP
                ),
                event_id=event["event_id"],
            )
            entries.append(entry)
            balance = closing
            period_start = item_date

    # If the schedule doesn't end exactly on a month boundary or event,
    # generate a final MONTHLY entry at end_date if no entry exists for it
    if entries and entries[-1].entry_date < end_date:
        days_elapsed = (end_date - period_start).days
        interest = compute_accrued_interest(balance, daily_rate, days_elapsed)

        entry = PortfolioAmortEntry(
            entry_type="MONTHLY",
            entry_date=end_date,
            opening_balance=balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            interest_amount=interest,
            principal_change=Decimal("0.00"),
            closing_balance=(balance + interest).quantize(
                _MONETARY_PRECISION, rounding=ROUND_HALF_UP
            ),
            event_id=None,
        )
        entries.append(entry)
    elif not entries and start_date < end_date:
        # No events and no month boundaries within range — generate single entry at end_date
        days_elapsed = (end_date - start_date).days
        interest = compute_accrued_interest(balance, daily_rate, days_elapsed)

        entry = PortfolioAmortEntry(
            entry_type="MONTHLY",
            entry_date=end_date,
            opening_balance=balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            interest_amount=interest,
            principal_change=Decimal("0.00"),
            closing_balance=(balance + interest).quantize(
                _MONETARY_PRECISION, rounding=ROUND_HALF_UP
            ),
            event_id=None,
        )
        entries.append(entry)

    return entries


# ── Monthly Projection Report ─────────────────────────────────────────────────

def _first_day_of_month(d: date) -> date:
    """Return the first day of the month containing date d."""
    return d.replace(day=1)


def _last_day_of_month(d: date) -> date:
    """Return the last day of the month containing date d."""
    _, last_day = calendar.monthrange(d.year, d.month)
    return d.replace(day=last_day)


def _next_month_start(d: date) -> date:
    """Return the first day of the month following the month containing d."""
    if d.month == 12:
        return date(d.year + 1, 1, 1)
    return date(d.year, d.month + 1, 1)


def generate_monthly_projection(
    borrower_id: int,
    accrual_ledger: List[AccrualPeriod],
    loans: List[LoanSummary],
    common_maturity_date: date,
    current_date: date,
    effective_annual_rate: Decimal,
    portfolio_events: Optional[List[dict]] = None,
) -> List[MonthlyRow]:
    """
    Legacy monthly projection — delegates to generate_period_projection internally
    and aggregates back to monthly rows for backward compatibility.
    """
    period_rows = generate_period_projection(
        borrower_id=borrower_id,
        loans=loans,
        portfolio_end_date=common_maturity_date,
        effective_annual_rate=effective_annual_rate,
        portfolio_events=portfolio_events,
    )

    if not period_rows:
        return []

    # Aggregate period rows into monthly rows for legacy compatibility
    monthly_data: dict = {}
    for row in period_rows:
        month_key = f"{row.period_start.year}-{row.period_start.month:02d}"
        if month_key not in monthly_data:
            monthly_data[month_key] = {
                "opening_balance": row.opening_balance,
                "principal_added": Decimal("0"),
                "principal_removed": Decimal("0"),
                "interest_accrued": Decimal("0"),
                "closing_balance": row.closing_balance,
            }
        # Track principal changes
        if row.principal_change > Decimal("0"):
            monthly_data[month_key]["principal_added"] += row.principal_change
        elif row.principal_change < Decimal("0"):
            monthly_data[month_key]["principal_removed"] += abs(row.principal_change)
        # Sum interest
        monthly_data[month_key]["interest_accrued"] += row.interest_accrued
        # Last closing balance in the month
        monthly_data[month_key]["closing_balance"] = row.closing_balance

    effective_annual_rate = Decimal(str(effective_annual_rate))
    rows: List[MonthlyRow] = []
    for month_key in sorted(monthly_data.keys()):
        data = monthly_data[month_key]
        closing_balance = data["closing_balance"]

        # Projected Future Value
        year, month = int(month_key[:4]), int(month_key[5:7])
        month_end = _last_day_of_month(date(year, month, 1))
        if closing_balance > Decimal("0") and month_end < common_maturity_date:
            projected_future_value = compute_portfolio_future_value(
                closing_balance, effective_annual_rate, month_end, common_maturity_date
            )
        elif closing_balance > Decimal("0"):
            projected_future_value = closing_balance.quantize(
                _MONETARY_PRECISION, rounding=ROUND_HALF_UP
            )
        else:
            projected_future_value = Decimal("0.00")

        rows.append(MonthlyRow(
            month_year=month_key,
            opening_balance=data["opening_balance"].quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            principal_added=data["principal_added"].quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            principal_removed=data["principal_removed"].quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            interest_accrued=data["interest_accrued"].quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            interest_capitalized=data["interest_accrued"].quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            closing_balance=closing_balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            projected_future_value=projected_future_value.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            portfolio_maturity_date=common_maturity_date,
        ))

    return rows


def generate_period_projection(
    borrower_id: int,
    loans: List[LoanSummary],
    portfolio_end_date: date,
    effective_annual_rate: Decimal,
    portfolio_events: Optional[List[dict]] = None,
) -> List[ProjectionPeriodRow]:
    """
    Generate a period-level projection report from first loan through portfolio_end_date.

    The report spans from the earliest loan's exact start_date to portfolio_end_date.
    Periods are split at calendar month boundaries AND at event dates (DISBURSEMENT,
    REMOVAL, REPAYMENT). Interest is calculated uniformly for all periods using
    daily compounding.

    Algorithm:
    1. Date range: earliest loan start_date to portfolio_end_date
    2. Collect all events (DISBURSEMENT, REMOVAL, REPAYMENT) sorted by date
    3. For each calendar month, split into sub-periods at event boundaries
    4. For each period:
       - Apply principal change ON the event date (period_start)
       - Calculate interest on balance_after_event for remaining days
       - Days = (period_end - period_start).days (excludes start, includes end)
       - Closing balance = balance_after_event + interest_accrued

    Args:
        borrower_id: The borrower's ID (used for context).
        loans: List of LoanSummary records for the borrower's non-deleted loans.
        portfolio_end_date: The portfolio end date (from borrower metadata).
        effective_annual_rate: The borrower's effective annual interest rate (percentage).
        portfolio_events: Optional list of portfolio event dicts with keys:
            event_type, event_date, amount.

    Returns:
        List of ProjectionPeriodRow objects, one per period from inception to end.
    """
    if not loans:
        return []

    effective_annual_rate = Decimal(str(effective_annual_rate))
    daily_rate = compute_daily_rate(effective_annual_rate)

    # Step 1: Date range determination
    earliest_start = min(loan.start_date for loan in loans)
    report_start = earliest_start
    report_end = portfolio_end_date

    if report_end <= report_start:
        return []

    # Step 2: Collect and normalize events
    events_by_date: dict = {}  # date -> list of (event_type, amount)

    if portfolio_events:
        for ev in portfolio_events:
            ev_date = ev["event_date"]
            if isinstance(ev_date, str):
                ev_date = date.fromisoformat(ev_date)
            # Only include events within our date range
            if ev_date < report_start or ev_date > report_end:
                continue
            ev_amount = Decimal(str(ev["amount"])) if ev.get("amount") is not None else Decimal("0")
            ev_type = ev["event_type"]
            if ev_type in ("DISBURSEMENT", "REMOVAL", "REPAYMENT"):
                if ev_date not in events_by_date:
                    events_by_date[ev_date] = []
                events_by_date[ev_date].append((ev_type, abs(ev_amount)))
    else:
        # Fallback: use loan start dates as DISBURSEMENT events
        for loan in loans:
            if loan.start_date < report_start or loan.start_date > report_end:
                continue
            ev_date = loan.start_date
            if ev_date not in events_by_date:
                events_by_date[ev_date] = []
            events_by_date[ev_date].append(("DISBURSEMENT", Decimal(str(loan.principal))))

    # Step 3: Build period boundaries
    # Collect all boundary dates: month boundaries + event dates
    boundary_dates: set = set()

    # Add report_start as first boundary
    boundary_dates.add(report_start)

    # Add month boundaries (1st of each month) between start and end
    current_month_start = _next_month_start(report_start)
    while current_month_start <= report_end:
        boundary_dates.add(current_month_start)
        current_month_start = _next_month_start(current_month_start)

    # Add event dates as boundaries
    for ev_date in events_by_date:
        boundary_dates.add(ev_date)

    # Add report_end as final boundary
    boundary_dates.add(report_end)

    # Sort all boundary dates
    sorted_boundaries = sorted(boundary_dates)

    # Build periods as consecutive pairs of boundary dates
    periods: List[tuple] = []  # (period_start, period_end)
    for i in range(len(sorted_boundaries) - 1):
        period_start = sorted_boundaries[i]
        period_end = sorted_boundaries[i + 1]
        if period_start < period_end:  # Skip zero-length periods
            periods.append((period_start, period_end))

    # Step 4: Calculate each period
    rows: List[ProjectionPeriodRow] = []
    previous_closing_balance = Decimal("0")

    for period_start, period_end in periods:
        opening_balance = previous_closing_balance

        # Determine principal change and event type for this period
        principal_change = Decimal("0")
        event_type = None

        if period_start in events_by_date:
            # Process all events on this date
            event_types_seen: List[str] = []
            for ev_type, ev_amount in events_by_date[period_start]:
                if ev_type == "DISBURSEMENT":
                    principal_change += ev_amount
                elif ev_type in ("REMOVAL", "REPAYMENT"):
                    principal_change -= ev_amount
                event_types_seen.append(ev_type)

            # Determine display event_type
            unique_types = list(dict.fromkeys(event_types_seen))  # preserve order, dedupe
            if len(unique_types) == 1:
                event_type = unique_types[0]
            else:
                # Mixed events on same day — show combined label
                event_type = " + ".join(unique_types)

        # Balance after applying principal change
        balance_after_event = opening_balance + principal_change

        # Calculate days (excludes start date, includes end date)
        days = (period_end - period_start).days

        # Calculate interest on balance_after_event for the period days
        interest_accrued = Decimal("0")
        if balance_after_event > Decimal("0") and days > 0:
            interest_accrued = compute_accrued_interest(balance_after_event, daily_rate, days)

        # Closing balance
        closing_balance = balance_after_event + interest_accrued

        # Clamp to zero if negative
        if closing_balance < Decimal("0"):
            closing_balance = Decimal("0.00")

        row = ProjectionPeriodRow(
            period_start=period_start,
            period_end=period_end,
            opening_balance=opening_balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            principal_change=principal_change.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            balance_after_event=balance_after_event.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            days=days,
            interest_accrued=interest_accrued.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            closing_balance=closing_balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP),
            event_type=event_type,
        )

        rows.append(row)
        previous_closing_balance = closing_balance

    return rows
