"""
Validation Reference Generator for Portfolio-Centric Lending.

Generates sample portfolio amortization schedules as Excel files for
validation scenarios. Each sample demonstrates a specific portfolio event
pattern and includes event-driven entries at mid-month events.

Output files are written to test/interim/ directory.

Validates Requirements: 11.1, 11.2, 11.3, 11.4, 11.5
"""

import os
from datetime import date, datetime
from decimal import Decimal
from typing import List

from backend.business_logic.portfolio_calc_engine import (
    PortfolioAmortEntry,
    generate_portfolio_amortization,
)
from backend.utils.export_utils import to_xlsx


# ── Constants ──────────────────────────────────────────────────────────────────

_OUTPUT_DIR = os.path.join("test", "interim")

_COLUMNS = [
    "entry_type",
    "entry_date",
    "opening_balance",
    "interest_amount",
    "principal_change",
    "closing_balance",
]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _entries_to_rows(entries: List[PortfolioAmortEntry]) -> List[dict]:
    """Convert PortfolioAmortEntry objects to row dicts for export."""
    rows = []
    for entry in entries:
        rows.append({
            "entry_type": entry.entry_type,
            "entry_date": entry.entry_date.isoformat(),
            "opening_balance": str(entry.opening_balance),
            "interest_amount": str(entry.interest_amount),
            "principal_change": str(entry.principal_change),
            "closing_balance": str(entry.closing_balance),
        })
    return rows


def _write_xlsx(filename: str, entries: List[PortfolioAmortEntry]) -> None:
    """Write amortization entries to an xlsx file in the output directory."""
    os.makedirs(_OUTPUT_DIR, exist_ok=True)
    rows = _entries_to_rows(entries)
    xlsx_bytes = to_xlsx(rows, _COLUMNS)
    filepath = os.path.join(_OUTPUT_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(xlsx_bytes)


# ── Scenario Generators ────────────────────────────────────────────────────────

def _generate_single_loan_portfolio() -> None:
    """
    Generate single-loan portfolio scenario.

    Scenario:
    - Rate: 6.5% annual
    - Start: 2024-01-15
    - End: 2024-12-31
    - One DISBURSEMENT of $50,000 on 2024-01-15 (start date)

    Output: test/interim/single_loan_portfolio.xlsx
    """
    start = date(2024, 1, 15)
    end = date(2024, 12, 31)
    rate = Decimal("6.5")
    principal = Decimal("0")  # Portfolio starts at zero before disbursement

    events = [
        {
            "event_date": date(2024, 1, 15),
            "amount": Decimal("50000"),
            "event_id": 1,
            "created_at": datetime(2024, 1, 15, 9, 0, 0),
        },
    ]

    entries = generate_portfolio_amortization(
        start_date=start,
        end_date=end,
        current_principal=principal,
        annual_rate_pct=rate,
        events=events,
    )

    _write_xlsx("single_loan_portfolio.xlsx", entries)


def _generate_multi_loan_staggered() -> None:
    """
    Generate multi-loan staggered disbursement scenario.

    Scenario:
    - Rate: 6.5% annual
    - Start: 2024-01-15
    - End: 2024-12-31
    - DISBURSEMENT $30,000 on 2024-01-15
    - DISBURSEMENT $20,000 on 2024-03-10 (mid-month event)

    Output: test/interim/multi_loan_staggered.xlsx
    """
    start = date(2024, 1, 15)
    end = date(2024, 12, 31)
    rate = Decimal("6.5")
    principal = Decimal("0")

    events = [
        {
            "event_date": date(2024, 1, 15),
            "amount": Decimal("30000"),
            "event_id": 1,
            "created_at": datetime(2024, 1, 15, 9, 0, 0),
        },
        {
            "event_date": date(2024, 3, 10),
            "amount": Decimal("20000"),
            "event_id": 2,
            "created_at": datetime(2024, 3, 10, 10, 0, 0),
        },
    ]

    entries = generate_portfolio_amortization(
        start_date=start,
        end_date=end,
        current_principal=principal,
        annual_rate_pct=rate,
        events=events,
    )

    _write_xlsx("multi_loan_staggered.xlsx", entries)


def _generate_loan_removal_midterm() -> None:
    """
    Generate loan removal mid-term scenario.

    Scenario:
    - Rate: 6.5% annual
    - Start: 2024-01-15
    - End: 2024-12-31
    - DISBURSEMENT $50,000 on 2024-01-15
    - REMOVAL -$20,000 on 2024-04-15 (mid-month event)

    Output: test/interim/loan_removal_midterm.xlsx
    """
    start = date(2024, 1, 15)
    end = date(2024, 12, 31)
    rate = Decimal("6.5")
    principal = Decimal("0")

    events = [
        {
            "event_date": date(2024, 1, 15),
            "amount": Decimal("50000"),
            "event_id": 1,
            "created_at": datetime(2024, 1, 15, 9, 0, 0),
        },
        {
            "event_date": date(2024, 4, 15),
            "amount": Decimal("-20000"),
            "event_id": 2,
            "created_at": datetime(2024, 4, 15, 14, 0, 0),
        },
    ]

    entries = generate_portfolio_amortization(
        start_date=start,
        end_date=end,
        current_principal=principal,
        annual_rate_pct=rate,
        events=events,
    )

    _write_xlsx("loan_removal_midterm.xlsx", entries)


# ── Public Interface ───────────────────────────────────────────────────────────

def generate_validation_samples(session) -> None:
    """
    Generate sample amortization schedules for validation scenarios.

    Produces three Excel files in test/interim/:
    1. single_loan_portfolio.xlsx - Single disbursement scenario
    2. multi_loan_staggered.xlsx - Multiple disbursements at different dates
    3. loan_removal_midterm.xlsx - Disbursement followed by mid-term removal

    Each sample includes event-driven entries at mid-month events to validate
    that the portfolio amortization engine correctly handles hybrid scheduling.

    Args:
        session: Database session (kept for API compatibility; not used
                 since generation uses the pure calc engine directly).
    """
    _generate_single_loan_portfolio()
    _generate_multi_loan_staggered()
    _generate_loan_removal_midterm()
