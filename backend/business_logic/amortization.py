"""
Amortization schedule generation engine.

Pure calculation module — no DB access. Uses decimal.Decimal with
ROUND_HALF_UP for all monetary arithmetic to prevent floating-point drift.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import List

from dateutil.relativedelta import relativedelta


@dataclass
class ScheduleRow:
    """A single row in the amortization schedule."""
    payment_number: int
    payment_date: date
    opening_balance: Decimal
    principal_payment: Decimal
    interest_payment: Decimal
    total_payment: Decimal
    closing_balance: Decimal
    is_paid: bool = False


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_schedule(
    principal,
    annual_rate,
    term_months: int,
    start_date: date,
    payment_due_day: int = 1,
) -> List[ScheduleRow]:
    """
    Generate a complete amortization schedule.

    Args:
        principal:       Loan principal amount (converted to Decimal).
        annual_rate:     Annual interest rate as a percentage (e.g. 6.5 for 6.5%).
        term_months:     Number of monthly payments.
        start_date:      Loan start date.
        payment_due_day: Day of month payments are due (default 1).

    Returns:
        List of ScheduleRow entries (one per payment period).

    Properties guaranteed:
        - closing_balance[i] == opening_balance[i+1] for all consecutive rows
        - Final closing_balance == Decimal("0.00")
        - Sum of all principal_payment == principal (within 0.01 tolerance)
        - All non-final total_payment values are equal (for non-zero rates)
    """
    P = Decimal(str(principal))
    r = Decimal(str(annual_rate)) / Decimal("1200")  # monthly rate
    n = term_months

    # Calculate fixed monthly payment
    if r == 0:
        M = _quantize(P / n)
    else:
        factor = (1 + r) ** n
        M = _quantize(P * r * factor / (factor - 1))

    schedule: List[ScheduleRow] = []
    balance = P

    # First payment date
    pay_date = start_date.replace(day=min(payment_due_day, 28))
    if pay_date <= start_date:
        pay_date += relativedelta(months=1)

    for i in range(1, n + 1):
        interest = _quantize(balance * r)
        is_last = (i == n)

        if is_last:
            # Final payment covers remaining balance + interest exactly
            principal_pmt = balance
            total = _quantize(balance + interest)
        else:
            principal_pmt = _quantize(M - interest)
            total = M

        closing = _quantize(balance - principal_pmt)

        schedule.append(ScheduleRow(
            payment_number=i,
            payment_date=pay_date,
            opening_balance=balance,
            interest_payment=interest,
            principal_payment=principal_pmt,
            total_payment=total,
            closing_balance=closing,
            is_paid=False,
        ))

        balance = closing
        pay_date += relativedelta(months=1)

    return schedule


def recalculate_remaining(
    current_balance,
    annual_rate,
    remaining_months: int,
    next_payment_date: date,
    payment_due_day: int = 1,
) -> List[ScheduleRow]:
    """
    Recalculate the remaining schedule from the current state.

    Used when a payment has been applied and the remaining schedule needs
    to be regenerated.

    Args:
        current_balance:    Current outstanding balance (Decimal-compatible).
        annual_rate:        Annual interest rate as percentage.
        remaining_months:   Number of remaining payment periods.
        next_payment_date:  Date of the next expected payment.
        payment_due_day:    Day of month for payments.

    Returns:
        List of ScheduleRow entries for the remaining term.
    """
    return generate_schedule(
        principal=current_balance,
        annual_rate=annual_rate,
        term_months=remaining_months,
        start_date=next_payment_date - relativedelta(months=1),
        payment_due_day=payment_due_day,
    )
