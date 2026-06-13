# Design Document: Portfolio-Centric Lending

## Overview

This feature transforms the existing loan-level financial system into a portfolio-centric model. Each borrower has exactly one Portfolio — identified by `borrower_id` (reused as `portfolio_id`). Individual loans become Portfolio Events that adjust the portfolio's principal balance. All interest accrual, amortization scheduling, and future value projections operate exclusively at the portfolio level using daily pro-rata compounding.

The system evolves the `/api/v1/borrowers` endpoint into the primary portfolio management API while downgrading `/api/v1/loans` to event-creation-only. The existing `portfolio_calc_engine.py` provides the mathematical foundation (daily rate, accrual, capitalization, future value, monthly projection) which is extended with portfolio-level amortization generation.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Routes                         │
│  /api/v1/borrowers (Portfolio API)                       │
│  /api/v1/loans     (Event Creation Only)                 │
└────────────────┬──────────────────────┬─────────────────┘
                 │                      │
    ┌────────────▼──────────┐  ┌───────▼──────────────┐
    │   portfolio_service   │  │   loan_service       │
    │   (metadata, schedule │  │   (event creation,   │
    │    regen, reports)    │  │    validation)       │
    └────────────┬──────────┘  └───────┬──────────────┘
                 │                      │
    ┌────────────▼──────────────────────▼─────────────┐
    │           portfolio_calc_engine                   │
    │  (daily rate, accrual, capitalize, FV,           │
    │   portfolio amortization, monthly projection)    │
    └────────────┬────────────────────────────────────┘
                 │
    ┌────────────▼─────────────────────────────────────┐
    │              Data Access Layer                     │
    │  borrower_repo │ loan_repo │ accrual_ledger_repo │
    │  portfolio_amort_repo │ portfolio_event_repo      │
    │  id_sequence_repo                                 │
    └──────────────────────────────────────────────────┘
                 │
    ┌────────────▼─────────────────────────────────────┐
    │           SQLite / PostgreSQL                      │
    │  borrowers │ loans │ accrual_ledger               │
    │  portfolio_amortization │ portfolio_events         │
    │  id_sequences                                     │
    └──────────────────────────────────────────────────┘
```

**Key Design Decisions:**

1. **Portfolio ID = Borrower ID**: No new `portfolios` table. The `borrowers` table gains portfolio-level columns. Reuses the existing 1:1 borrower-portfolio relationship.
2. **Additive Migration**: New columns and tables are added incrementally. Existing loan-level amortization remains for backward compatibility during transition. Deprecated endpoints return HTTP 410.
3. **Event Sourcing Lite**: Portfolio Events are recorded in a `portfolio_events` table. Each event triggers the accrual→capitalize→adjust→regenerate pipeline.
4. **Schedule Regeneration**: The portfolio amortization schedule is fully regenerated (delete + recreate) on any balance-changing event or metadata edit. Avoids complex partial-update logic.
5. **Calculation Purity**: `portfolio_calc_engine.py` remains a pure computation module with no DB or HTTP concerns.

## Components and Interfaces

### 1. Portfolio Service (`backend/business_logic/portfolio_service.py`)

Orchestrates portfolio operations. Primary entry point for all portfolio-level business logic.

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional, List

@dataclass
class PortfolioMetadataDTO:
    """Fields editable on a portfolio."""
    borrower_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    interest_rate: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

@dataclass
class PortfolioEventDTO:
    """Data required to record a portfolio event."""
    event_type: str   # DISBURSEMENT | REMOVAL | REPAYMENT | PRINCIPAL_ADJUSTMENT
    event_date: date
    amount: Decimal
    reference_loan_id: Optional[int] = None
    description: Optional[str] = None


def record_portfolio_event(
    session, borrower_id: int, user_id: int, event: PortfolioEventDTO
) -> dict:
    """
    Process a portfolio event through the accrual-capitalize-adjust pipeline.

    Steps:
        1. Compute accrued interest since last accrual period end
        2. Capitalize accrued interest (close current period)
        3. Apply event adjustment to outstanding principal
        4. Record the event in portfolio_events table
        5. Regenerate portfolio amortization schedule
        6. Update borrowers.outstanding_principal

    Returns dict with updated portfolio state.
    """
    ...


def update_portfolio_metadata(
    session, borrower_id: int, user_id: int, role: str, payload: PortfolioMetadataDTO
) -> dict:
    """
    Update portfolio metadata and trigger schedule regeneration if financial
    fields (interest_rate, start_date, end_date) change.

    Requires PORTFOLIO_MANAGER or ADMIN role.

    Auto-Refresh Behavior:
        When interest_rate, start_date, or end_date is changed, the response
        payload SHALL include the fully regenerated amortization schedule
        in the 'amortization_schedule' key. This allows the frontend (or any
        API consumer) to update the displayed schedule directly from the
        PATCH response without issuing a separate GET request or requiring
        a page reload. No WebSockets or polling are used — the updated
        schedule is returned synchronously as part of the metadata update
        response.

    Returns dict with updated portfolio state and, when financial fields
    changed, the regenerated amortization schedule.
    """
    ...


def get_portfolio_detail(session, borrower_id: int) -> dict:
    """Return full portfolio state including computed tenure, FV, and current_value."""
    ...


def get_dashboard_portfolios(session) -> dict:
    """
    Return all active portfolios with their current_value and the aggregate
    sum of all current_values.

    Returns dict with:
        - 'portfolios': list of portfolio dicts each including 'current_value'
        - 'total_current_value': Decimal sum of all portfolio current_values
    """
    ...


def get_portfolio_amortization(session, borrower_id: int) -> List[dict]:
    """Return the current portfolio-level amortization schedule."""
    ...
```

### 2. Portfolio Calculation Engine (additions to `portfolio_calc_engine.py`)

New pure functions added alongside existing daily accrual functions:

```python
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

    Interest for each sub-period: principal * daily_rate * days_in_sub_period
    """
    ...


def compute_tenure_days(start_date: date, end_date: date) -> int:
    """
    Compute portfolio tenure in days = (end_date - start_date).days.
    Raises ValueError if end_date < start_date.
    """
    ...


def compute_current_value(
    outstanding_principal: Decimal,
    annual_rate_pct: Decimal,
    last_event_date: date,
    today: date = None,
) -> Decimal:
    """
    Compute the current value of a portfolio as of today.
    
    Current_Value = outstanding_principal + (outstanding_principal × daily_rate × days_since_last_event)
    
    Where:
    - daily_rate = annual_rate_pct / 36500
    - days_since_last_event = (today - last_event_date).days
    
    Dynamically computed, never persisted.
    """
    ...
```

### 3. Portfolio Event Repository (`backend/data_access/portfolio_event_repo.py`)

```python
def insert_event(session, borrower_id: int, event_data: dict) -> int:
    """Insert a portfolio event record. Returns event_id."""
    ...

def list_events(session, borrower_id: int) -> List[dict]:
    """List all events for a portfolio ordered by (event_date, created_at)."""
    ...

def get_events_in_range(session, borrower_id: int, start: date, end: date) -> List[dict]:
    """Get events within a date range for schedule generation."""
    ...
```

### 4. Portfolio Amortization Repository (`backend/data_access/portfolio_amort_repo.py`)

```python
def replace_schedule(session, borrower_id: int, entries: List) -> None:
    """Delete existing entries and insert new schedule. Atomic operation."""
    ...

def get_schedule(session, borrower_id: int) -> List[dict]:
    """Retrieve current portfolio amortization schedule."""
    ...
```

### 5. API Route Extensions

**Borrower routes (portfolio API):**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/v1/borrowers/` | Dashboard listing: all portfolios with `current_value` per portfolio and `total_current_value` aggregate |
| GET | `/api/v1/borrowers/{id}` | Portfolio detail with FV, tenure, and `current_value` |
| PATCH | `/api/v1/borrowers/{id}/metadata` | Edit portfolio metadata fields; returns regenerated amortization schedule in response when financial fields change |
| GET | `/api/v1/borrowers/{id}/amortization` | Portfolio amortization schedule |
| GET | `/api/v1/borrowers/{id}/monthly-projection` | Monthly projection report |
| GET | `/api/v1/borrowers/{id}/monthly-projection/export/xlsx` | Export report as Excel |
| GET | `/api/v1/borrowers/{id}/monthly-projection/export/pdf` | Export report as PDF |

**Loan routes (event-creation only):**

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/v1/loans/` | Create loan + DISBURSEMENT event |
| DELETE | `/api/v1/loans/{id}` | Soft-delete + REMOVAL event |
| GET | `/api/v1/loans/{id}/amortization` | **DEPRECATED** → 410 Gone |

### 6. Event Processing Pipeline

The canonical sequence executed for every portfolio event:

```python
def _process_event_pipeline(
    session,
    borrower_id: int,
    event_date: date,
    event_type: str,
    adjustment_amount: Decimal,
    user_id: int,
    reference_loan_id: Optional[int] = None,
) -> dict:
    """
    1. Retrieve last accrual period end date and closing principal
    2. Compute days_elapsed = (event_date - last_period_end).days
    3. Compute accrued_interest = principal * daily_rate * days_elapsed
    4. Capitalize: new_principal = principal + accrued_interest
    5. Apply adjustment: new_principal += adjustment_amount
    6. Record AccrualPeriod in accrual_ledger
    7. Record PortfolioEvent in portfolio_events
    8. Update borrowers.outstanding_principal = new_principal
    9. Regenerate portfolio amortization schedule
    10. Return updated portfolio state dict
    """
    ...
```

### 7. Validation Reference Generator

```python
def generate_validation_samples(session) -> None:
    """
    Generate sample schedules for validation:
    1. test/interim/single_loan_portfolio.xlsx
    2. test/interim/multi_loan_staggered.xlsx
    3. test/interim/loan_removal_midterm.xlsx

    Each includes event-driven entries at mid-month events.
    """
    ...
```

### 8. ID Sequence Service (`backend/business_logic/id_sequence_service.py`)

Manages the generation of user-facing display IDs for portfolios and loan events using the `id_sequences` counter table.

```python
def next_portfolio_display_id(session) -> str:
    """
    Atomically increment the 'portfolio_id' sequence and return the next
    Portfolio Display ID in format 'PUI' + 5-digit zero-padded number.

    Example: PUI10001, PUI10002, ...

    Uses SELECT ... FOR UPDATE (or equivalent) to ensure atomicity
    under concurrent access.
    """
    ...


def next_loan_event_display_id(session) -> str:
    """
    Atomically increment the 'loan_event_id' sequence and return the next
    Loan Event Display ID in format 'LI' + 4-digit zero-padded number.

    Example: LI1001, LI1002, ...

    Uses SELECT ... FOR UPDATE (or equivalent) to ensure atomicity
    under concurrent access.
    """
    ...
```

The sequence service is called during:
- `record_portfolio_event()` — when the event is a loan-type event, assigns a `loan_event_display_id`
- Portfolio creation (first disbursement) — assigns a `portfolio_display_id` to the borrower record

## Data Models

### Borrowers Table (Extended)

| Column | Type | Default | Description |
|--------|------|---------|-------------|
| borrower_id | INTEGER PK | auto | Also serves as portfolio_id |
| portfolio_display_id | VARCHAR(8) | NULL | User-facing ID format 'PUI' + 5-digit number (e.g., PUI10001) |
| borrower_name | VARCHAR(200) | — | Required |
| email | VARCHAR(255) | NULL | Optional contact |
| phone | VARCHAR(30) | NULL | Optional contact |
| address | TEXT | NULL | Optional |
| portfolio_interest_rate | DECIMAL(8,4) | 6.5 | Annual rate (%) |
| portfolio_start_date | DATE | NULL | Set on first disbursement |
| portfolio_end_date | DATE | NULL | Maturity date |
| portfolio_status | VARCHAR(20) | 'Active' | Active/Paid_Off/Closed/Matured |
| outstanding_principal | DECIMAL(15,2) | 0.00 | Current balance |
| common_maturity_date | DATE | NULL | Legacy — kept for compatibility |
| created_at | TIMESTAMP | now | Record creation |
| updated_at | TIMESTAMP | now | Last modification |

### Portfolio Events Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| event_id | INTEGER PK | auto | Unique event identifier |
| loan_event_display_id | VARCHAR(6) | NULL | User-facing ID format 'LI' + 4-digit number (e.g., LI1001). Set for loan-type events only. |
| borrower_id | INTEGER FK | NOT NULL | Links to portfolio |
| event_type | VARCHAR(30) | CHECK enum | Event classification |
| event_date | DATE | NOT NULL | When the event occurred |
| amount | DECIMAL(15,2) | NULL | Monetary impact (signed) |
| reference_loan_id | INTEGER FK | NULL | Source loan if applicable |
| description | TEXT | NULL | Human-readable note |
| created_by | INTEGER FK | NOT NULL | User who recorded event |
| created_at | TIMESTAMP | NOT NULL | Creation timestamp (ordering key) |

**Event types:** `DISBURSEMENT`, `REMOVAL`, `REPAYMENT`, `PRINCIPAL_ADJUSTMENT`, `INTEREST_CAPITALIZATION`, `METADATA_CHANGE`

### Portfolio Amortization Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| entry_id | INTEGER PK | auto | Row identifier |
| borrower_id | INTEGER FK | NOT NULL | Links to portfolio |
| entry_type | VARCHAR(10) | CHECK (MONTHLY/EVENT) | Schedule entry kind |
| entry_date | DATE | NOT NULL | Date for this entry |
| opening_balance | DECIMAL(15,2) | NOT NULL | Balance at period start |
| interest_amount | DECIMAL(15,2) | NOT NULL | Interest for this sub-period |
| principal_change | DECIMAL(15,2) | DEFAULT 0 | Net principal change |
| closing_balance | DECIMAL(15,2) | NOT NULL | Balance at period end |
| event_id | INTEGER FK | NULL | Linked event (EVENT type only) |
| created_at | TIMESTAMP | NOT NULL | Generation timestamp |

### ID Sequences Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| sequence_name | VARCHAR(50) PK | NOT NULL | Identifier for the sequence (e.g., 'portfolio_id', 'loan_event_id') |
| current_value | INTEGER | NOT NULL | The last assigned number for this sequence |

**Initial seed data:**
- `('portfolio_id', 10000)` — next generated Portfolio ID will be PUI10001
- `('loan_event_id', 1000)` — next generated Loan Event ID will be LI1001

The `id_sequences` table acts as a counter/sequence store. To generate the next ID, the service atomically increments `current_value` by 1 and uses the new value to construct the display ID string.

### Existing Tables (Unchanged)

- **loans**: Retained as-is for event audit trail. `is_deleted` marks removed loans.
- **accrual_ledger**: Continues to record per-period interest calculations.
- **payments**: Payment records linked to portfolio events via loan_id.

## Error Handling

| Scenario | HTTP Status | Error Code | Message |
|----------|-------------|------------|---------|
| Portfolio not found | 404 | NOT_FOUND | Borrower/portfolio with given ID not found |
| Unauthorized metadata edit | 403 | AUTHZ_FORBIDDEN | Insufficient permissions |
| Invalid event type | 400 | VALIDATION_ERROR | Event type must be one of: ... |
| Repayment exceeds balance | 422 | PAYMENT_EXCEEDS_BALANCE | Amount exceeds outstanding principal + accrued |
| Negative resulting principal | 400 | VALIDATION_ERROR | Operation would result in negative balance |
| Deprecated endpoint called | 410 | DEPRECATED_ENDPOINT | Use /api/v1/borrowers/{id}/amortization |
| Invalid date range (end < start) | 400 | VALIDATION_ERROR | End date must be >= start date |
| Invalid amount (≤ 0 for disbursement) | 400 | VALIDATION_ERROR | Disbursement amount must be > 0 |

All errors follow the existing response structure:
```python
{
    "code": "ERROR_CODE",
    "message": "Human-readable description",
    "fields": {"field_name": "field-specific error"}  # optional
}
```

## Testing Strategy

### Unit Tests (Example-Based)

- Portfolio creation defaults (rate = 6.5%, status = Active)
- Each event type processes correctly with known inputs
- Deprecated endpoint returns 410 with correct redirect message
- Authorization checks for PORTFOLIO_MANAGER vs other roles
- Export generates valid XLSX/PDF files
- Validation reference samples produce expected output files

### Property-Based Tests

Property-based tests validate universal invariants across randomly generated inputs (minimum 100 iterations per property). Each property references its design document property number.

**Test areas:**
- Daily rate computation: random rates → verify formula
- Accrual formula: random (principal, rate, days) → verify P×D×N
- Event pipeline: random events → verify capitalize-then-adjust invariant
- Same-day events: random same-day sequences → verify zero-interest periods
- Monthly projection span: random start/end dates → verify correct month count
- Future month compounding: random balances and days → verify growth factor
- Metadata round-trip: random valid values → write then read back
- Tenure computation: random date pairs → verify day count

### Integration Tests

- Full event pipeline: create portfolio → add loans → remove loan → verify final state
- Schedule regeneration: change rate → verify schedule reflects new rate
- Monthly projection: verify historical months use actuals, future months use projections
- API endpoint smoke tests for all new routes

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Daily rate computation precision

*For any* annual interest rate R (where R >= 0), the computed daily rate SHALL equal R / 36500, quantized to exactly 10 decimal places using ROUND_HALF_UP.

**Validates: Requirements 3.1, 3.7**

### Property 2: Interest accrual formula correctness

*For any* principal P >= 0, daily rate D, and number of days N >= 0, the accrued interest SHALL equal P × D × N, rounded to exactly 2 decimal places using ROUND_HALF_UP. When N = 0, accrued interest SHALL be 0.00.

**Validates: Requirements 3.2, 3.6, 9.3**

### Property 3: Event processing preserves the capitalize-then-adjust invariant

*For any* portfolio event with opening principal P, accrued interest I (computed from elapsed days), and adjustment amount A, the resulting closing principal SHALL equal (P + I) + A. This holds for all event types: disbursement (A > 0), removal (A < 0), repayment (A < 0), and adjustment (A positive or negative).

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 3.3, 3.5**

### Property 4: Default interest rate on portfolio creation

*For any* newly created portfolio (triggered by the first loan disbursement for a borrower), the portfolio interest rate SHALL be 6.5% annually.

**Validates: Requirements 1.2, 8.1**

### Property 5: Same-day events produce zero-interest accrual periods

*For any* sequence of N portfolio events sharing the same calendar date, the system SHALL create N accrual periods. All periods after the first SHALL have days = 0 and accrued_interest = 0.00. Events SHALL be ordered by ascending creation timestamp.

**Validates: Requirements 2.6, 9.1, 9.2, 9.3**

### Property 6: Schedule regeneration reflects current portfolio state

*For any* portfolio event or metadata change that alters financial state (balance, rate, start date, or end date), the regenerated amortization schedule's first entry SHALL have an opening balance equal to the portfolio's current outstanding principal, and all interest calculations SHALL use the portfolio's current interest rate.

**Validates: Requirements 4.3, 4.4, 4.5, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9**

### Property 7: Monthly projection report date span

*For any* portfolio with start date S and end date E, the monthly projection report SHALL contain exactly the number of calendar months spanning from (first day of month containing S) through (last day of month containing E), inclusive.

**Validates: Requirements 7.2**

### Property 8: Future month projection uses daily compounding

*For any* future month in the projection report with opening balance B > 0 and D days in the month, the closing balance SHALL equal B × (1 + daily_rate)^D, rounded to 2 decimal places (when no events occur in that month).

**Validates: Requirements 7.5**

### Property 9: Metadata edit round-trip persistence

*For any* valid portfolio metadata field (borrower_name, email, phone, address, interest_rate, start_date, end_date) and any valid value V, writing V and immediately reading the field back SHALL return V.

**Validates: Requirements 4.2**

### Property 10: Portfolio tenure computation

*For any* portfolio with start date S and end date E where E >= S, the computed tenure SHALL equal (E - S).days. When E < S, the computation SHALL raise a ValueError.

**Validates: Requirements 1.5**

### Property 11: Deprecated endpoints return 410 Gone

*For any* request to a deprecated loan-level calculation endpoint (e.g., GET /api/v1/loans/{id}/amortization), the system SHALL respond with HTTP status 410 and a body containing a message directing to the portfolio-level equivalent.

**Validates: Requirements 10.5**

### Property 12: Unique ID sequential generation

*For any* newly created portfolio, the generated Portfolio ID SHALL follow the format 'PUI' + 5-digit number where the number is strictly greater than all previously assigned portfolio numbers. Similarly, *for any* newly recorded loan event, the generated Loan Event ID SHALL follow the format 'LI' + 4-digit number where the number is strictly greater than all previously assigned loan event numbers. Both sequences start at 10001 and 1001 respectively.

**Validates: Requirements 12.1, 12.2, 12.5, 12.6**

### Property 13: Current Value computation correctness

*For any* outstanding principal P >= 0, annual rate R >= 0, and days N >= 0 since last event, the Current_Value SHALL equal P + (P × (R / 36500) × N), rounded to 2 decimal places using ROUND_HALF_UP.

**Validates: Requirements 13.1, 13.2, 13.3**
