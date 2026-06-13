# Design Document: Loan Portfolio Enhancements

## Overview

This design covers six interrelated enhancements to the Loan Management System that improve borrower portfolio management:

1. **Interest Rate Auto-Population** — When selecting an existing borrower during loan creation, the rate field is auto-filled from their most recent loan.
2. **Add Loan from Portfolio Page** — A contextual "Add Loan" button on the Borrower Portfolio Page opens a pre-filled loan creation modal.
3. **Loan Deletion with Recalculation** — ADMIN-only soft deletion of individual loans triggers automatic portfolio metric recalculation.
4. **Common Maturity Date Rule** — All active loans for a borrower share a single effective maturity date, updated whenever a new loan is added or the defining loan is deleted.
5. **Daily Pro-Rata Compounded Interest** — A precise interest engine that accrues interest daily based on actual calendar days between transactions, capitalizing at each event boundary.
6. **Monthly Projection Report** — A month-by-month portfolio statement from inception through maturity with export to Excel and PDF.

These enhancements share a common backend calculation engine (the Portfolio Calculation Engine) and directly modify the borrower portfolio view.

## Architecture

```mermaid
graph TD
    subgraph Frontend ["Frontend (Vanilla JS)"]
        BP[Borrower Portfolio Page]
        LF[Loan Form / Add Loan Modal]
        BS[Borrower Selector]
        MR[Monthly Report View]
    end

    subgraph API ["API Layer (FastAPI)"]
        BR[/api/v1/borrowers/]
        LR[/api/v1/loans/]
        RR[/api/v1/reports/]
    end

    subgraph Business ["Business Logic"]
        BServ[borrower_service.py]
        LServ[loan_service.py]
        PCE[portfolio_calc_engine.py - NEW]
        RServ[report_service.py]
    end

    subgraph Data ["Data Access"]
        BRepo[borrower_repo.py]
        LRepo[loan_repo.py]
        ALRepo[accrual_ledger_repo.py - NEW]
    end

    subgraph DB ["SQLite Database"]
        Loans[(loans)]
        Borrowers[(borrowers)]
        AccrualLedger[(accrual_ledger - NEW)]
    end

    BP --> BR
    BP --> LR
    LF --> LR
    BS --> BR
    MR --> RR

    BR --> BServ
    LR --> LServ
    RR --> RServ

    BServ --> BRepo
    BServ --> PCE
    LServ --> LRepo
    LServ --> PCE
    RServ --> PCE
    PCE --> ALRepo
    PCE --> LRepo

    BRepo --> Borrowers
    LRepo --> Loans
    ALRepo --> AccrualLedger
```

### Key Architectural Decisions

1. **New `portfolio_calc_engine.py` module** — Centralizes all daily pro-rata interest logic, capitalization, and portfolio metric computation. Separated from `borrower_service.py` to keep it pure and testable.
2. **Accrual Ledger table** — A new persistent table records every accrual period. This provides an audit trail and eliminates the need to recompute historical interest from scratch.
3. **Common Maturity Date stored on `borrowers` table** — A new `common_maturity_date` column avoids repeated computation and keeps the single-source-of-truth at the borrower level.
4. **Transaction-boundary capitalization** — Interest is capitalized at each borrower transaction (disbursement, repayment, deletion, report valuation). This is implemented as a service-layer hook invoked before balance mutations.

## Components and Interfaces

### 1. Portfolio Calculation Engine (`backend/business_logic/portfolio_calc_engine.py` — NEW)

Pure computation module. No HTTP concerns.

```python
@dataclass
class AccrualPeriod:
    start_date: date
    end_date: date
    opening_principal: Decimal
    daily_rate: Decimal
    days: int
    accrued_interest: Decimal
    capitalized_amount: Decimal
    closing_principal: Decimal

def compute_daily_rate(annual_rate_pct: Decimal) -> Decimal:
    """daily_rate = annual_rate / 36500"""
    ...

def compute_accrued_interest(
    principal: Decimal, daily_rate: Decimal, days: int
) -> Decimal:
    """accrued = principal × daily_rate × days, rounded to 2dp HALF_UP"""
    ...

def capitalize(principal: Decimal, accrued_interest: Decimal) -> Decimal:
    """Returns principal + accrued_interest"""
    ...

def compute_portfolio_future_value(
    current_principal: Decimal,
    annual_rate_pct: Decimal,
    from_date: date,
    to_date: date,
) -> Decimal:
    """Project forward using daily compounding from from_date to to_date."""
    ...

def generate_monthly_projection(
    borrower_id: int,
    accrual_ledger: List[AccrualPeriod],
    loans: List[LoanSummary],
    common_maturity_date: date,
    current_date: date,
    effective_annual_rate: Decimal,
) -> List[MonthlyRow]:
    """Generate month-wise projection from first loan through maturity."""
    ...

def recalculate_portfolio_metrics(
    session, borrower_id: int
) -> PortfolioMetrics:
    """Recompute FV, total principal, active count, weighted rate, maturity range."""
    ...
```

### 2. Accrual Ledger Repository (`backend/data_access/accrual_ledger_repo.py` — NEW)

```python
def insert_period(session, borrower_id: int, period: AccrualPeriod) -> None: ...
def get_ledger(session, borrower_id: int) -> List[AccrualPeriodRow]: ...
def get_ledger_range(session, borrower_id: int, start: date, end: date) -> List[AccrualPeriodRow]: ...
def delete_ledger(session, borrower_id: int) -> None: ...
```

### 3. Enhanced Borrower Service (`backend/business_logic/borrower_service.py`)

New/modified functions:

```python
def get_latest_rate_for_borrower(session, borrower_id: int) -> Optional[dict]:
    """Return {interest_rate, interest_rate_frequency} from most recent non-deleted loan."""
    ...

def update_common_maturity_date(session, borrower_id: int, new_maturity: date) -> None:
    """Set common_maturity_date on borrower and propagate to all active loans."""
    ...

def recalculate_common_maturity_after_deletion(session, borrower_id: int) -> None:
    """After loan deletion, recompute common_maturity_date from remaining loans."""
    ...
```

### 4. Enhanced Loan Service (`backend/business_logic/loan_service.py`)

Modified `create_loan`:
- After insertion, call `update_common_maturity_date` if the new loan's maturity differs from current.

New `delete_loan_with_recalculation`:
```python
def delete_loan_with_recalculation(
    session, loan_id: int, user_id: int, role: str
) -> dict:
    """Soft-delete loan, capitalize interest, recalculate portfolio metrics and common maturity."""
    ...
```

### 5. Frontend: Borrower Selector Enhancement (`src/js/ui_components/borrower_selector.js`)

- On borrower selection, call new API endpoint `GET /api/v1/borrowers/{id}/latest-rate`
- Auto-populate `interest_rate` and `interest_rate_frequency` fields
- Fields remain editable

### 6. Frontend: Portfolio Page Add Loan (`src/js/ui_components/borrower_portfolio.js`)

- Conditionally render "Add Loan" button for PORTFOLIO_MANAGER/ADMIN roles
- On click, open loan creation modal with borrower pre-selected and locked
- On success, refresh portfolio stats and loans table in-place

### 7. Frontend: Monthly Report View (`src/js/ui_components/monthly_report.js` — NEW)

- "View Monthly Report" button (PORTFOLIO_MANAGER only)
- Renders month-wise table with columns from Requirement 6.3
- Export to Excel/PDF buttons trigger download

### 8. API Endpoints (New/Modified)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/borrowers/{id}/latest-rate` | Returns latest interest rate for auto-population |
| DELETE | `/api/v1/loans/{id}` | Enhanced: triggers portfolio recalculation |
| GET | `/api/v1/reports/borrower/{id}/monthly-projection` | Generate monthly projection report |
| GET | `/api/v1/reports/borrower/{id}/monthly-projection/export/xlsx` | Export monthly projection as Excel |
| GET | `/api/v1/reports/borrower/{id}/monthly-projection/export/pdf` | Export monthly projection as PDF |

## Data Models

### New Table: `accrual_ledger`

```sql
CREATE TABLE IF NOT EXISTS accrual_ledger (
    ledger_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    borrower_id       INTEGER NOT NULL REFERENCES borrowers(borrower_id),
    period_start_date DATE NOT NULL,
    period_end_date   DATE NOT NULL,
    opening_principal DECIMAL(15,2) NOT NULL,
    daily_rate        DECIMAL(12,10) NOT NULL,
    days_in_period    INTEGER NOT NULL,
    accrued_interest  DECIMAL(15,2) NOT NULL,
    capitalized_amount DECIMAL(15,2) NOT NULL,
    closing_principal DECIMAL(15,2) NOT NULL,
    trigger_event     VARCHAR(50) NOT NULL,
    trigger_loan_id   INTEGER REFERENCES loans(loan_id),
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_accrual_borrower ON accrual_ledger(borrower_id);
CREATE INDEX IF NOT EXISTS idx_accrual_dates ON accrual_ledger(borrower_id, period_start_date, period_end_date);
```

### Schema Modification: `borrowers` table

```sql
ALTER TABLE borrowers ADD COLUMN common_maturity_date DATE;
```

### Data Integrity Constraints

- `accrual_ledger.period_end_date > period_start_date` (except same-day transactions where days_in_period = 0)
- `accrual_ledger.closing_principal = opening_principal + capitalized_amount`
- `accrual_ledger.capitalized_amount = accrued_interest` (for standard capitalization events)
- `borrowers.common_maturity_date` is NULL when no active loans exist

### Existing Table Modifications

The `loans` table already supports `is_deleted` (soft delete) and `maturity_date`. No schema change needed there beyond the existing structure — the Common Maturity Date rule updates `maturity_date` on all sibling loans via the service layer.



## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Latest Rate Retrieval

*For any* borrower with N non-deleted loans (N ≥ 1), each having a distinct `created_at` timestamp, `get_latest_rate_for_borrower` SHALL return the `interest_rate` and `interest_rate_frequency` from the loan with the maximum `created_at` value.

**Validates: Requirements 1.1**

### Property 2: Rate Override Round-Trip

*For any* valid interest rate value R (0 ≤ R ≤ 100, up to 4 decimal places) and any valid frequency F ∈ {MONTHLY, ANNUAL}, creating a loan with rate R and frequency F SHALL result in the persisted loan record having `interest_rate = R` and `interest_rate_frequency = F`.

**Validates: Requirements 1.3**

### Property 3: Portfolio Recalculation After Deletion

*For any* borrower with N active loans (N ≥ 2), when one loan with principal P is soft-deleted, the borrower's recalculated `total_principal` SHALL equal the sum of principals of the remaining (N-1) non-deleted loans, `active_loan_count` SHALL equal N-1, and `future_value` SHALL be computed exclusively from the remaining loans using the daily pro-rata compounded model.

**Validates: Requirements 3.3**

### Property 4: Maturity Date Derivation

*For any* valid `start_date` D and positive integer `loan_term_months` T, the derived `maturity_date` SHALL equal D + T calendar months (using dateutil.relativedelta semantics).

**Validates: Requirements 4.1**

### Property 5: Common Maturity Invariant

*For any* borrower with one or more active (non-deleted) loans, after any loan creation operation, ALL active loans for that borrower SHALL have the same `maturity_date` value, which equals the `common_maturity_date` stored on the borrower record, which equals the maturity date of the most recently created loan.

**Validates: Requirements 4.2, 4.3, 4.4**

### Property 6: Common Maturity Recalculation After Deletion

*For any* borrower with N active loans (N ≥ 2), when the loan that defined the current `common_maturity_date` is soft-deleted, the new `common_maturity_date` SHALL equal the `maturity_date` derived from the most recently created (by `created_at`) remaining active loan, and all remaining active loans SHALL have their `maturity_date` updated to this new value.

**Validates: Requirements 4.5**

### Property 7: Daily Rate Formula

*For any* annual interest rate R (where 0 < R ≤ 100, expressed as a percentage with up to 4 decimal places), `compute_daily_rate(R)` SHALL return R / 36500 with at least 10 decimal places of precision.

**Validates: Requirements 5.1**

### Property 8: Accrued Interest Formula

*For any* outstanding principal P > 0, daily rate DR > 0, and number of days D ≥ 0, `compute_accrued_interest(P, DR, D)` SHALL return `P × DR × D` rounded to 2 decimal places using ROUND_HALF_UP.

**Validates: Requirements 5.2**

### Property 9: Balance Mutation Correctness

*For any* opening principal P ≥ 0 and accrued interest I ≥ 0, `capitalize(P, I)` SHALL return P + I. Furthermore, for any post-capitalization principal C and disbursement amount D > 0, the new principal SHALL equal C + D.

**Validates: Requirements 5.3, 5.4**

### Property 10: Accrual Ledger Continuity

*For any* sequence of N consecutive accrual periods for a borrower (N ≥ 2), period[i].`closing_principal` SHALL equal period[i+1].`opening_principal`, and period[i].`period_end_date` SHALL equal period[i+1].`period_start_date`, ensuring no gaps or overlaps in time or balance.

**Validates: Requirements 5.5, 5.6**

### Property 11: Accrual Ledger Serialization Round-Trip

*For any* valid AccrualPeriod record, serializing it to the database storage format and then deserializing it back SHALL produce an equivalent record where all numeric fields match to 2 decimal places (daily_rate to 10 decimal places) and all date fields are identical.

**Validates: Requirements 5.7, 5.9**

### Property 12: Same-Day Zero Accrual

*For any* two or more borrower transactions occurring on the same calendar date, the accrual periods created between them SHALL have `days_in_period = 0` and `accrued_interest = 0`.

**Validates: Requirements 5.10**

### Property 13: Overpayment Rejection

*For any* outstanding principal P and accrued interest I, and any repayment amount R where R > P + I, the Portfolio Calculation Engine SHALL reject the transaction with an error indicating the maximum allowable repayment amount (P + I).

**Validates: Requirements 5.11**

### Property 14: Monthly Report Row Balance Consistency

*For any* generated Monthly Projection Report with N rows (N ≥ 1), row[0].`opening_balance` SHALL equal 0, and for all i > 0, row[i].`opening_balance` SHALL equal row[i-1].`closing_balance`. Additionally, for every row, `closing_balance` SHALL equal `opening_balance + principal_added - principal_removed + interest_capitalized`.

**Validates: Requirements 6.4, 6.5**

### Property 15: Report Projected Future Value

*For any* monthly report row with `closing_balance` CB > 0, an effective annual rate R, and remaining days RD from the row's month-end to the `common_maturity_date`, the row's `projected_future_value` SHALL equal CB × (1 + R/36500)^RD, rounded to 2 decimal places.

**Validates: Requirements 6.6**

### Property 16: Future Projection Compounding

*For any* future month in the Monthly Projection Report (months entirely after the current date), given no additional contributions or repayments, the month's `interest_capitalized` SHALL equal the daily pro-rata compounded interest on the `opening_balance` for the exact number of days in that calendar month.

**Validates: Requirements 6.8**

### Property 17: Report Date Range Correctness

*For any* borrower with active loans, the generated Monthly Projection Report SHALL start at the first day of the month containing min(start_date) across all the borrower's non-deleted loans, and SHALL end at the last day of the month containing the borrower's `common_maturity_date`.

**Validates: Requirements 6.2**

### Property 18: Report Row Schema Completeness

*For any* row in a generated Monthly Projection Report, the row SHALL contain all required fields: month_year, opening_balance, principal_added, principal_removed, interest_accrued, interest_capitalized, closing_balance, projected_future_value, and portfolio_maturity_date.

**Validates: Requirements 6.3**

## Error Handling

### Backend Error Scenarios

| Scenario | HTTP Code | Error Code | Description |
|----------|-----------|------------|-------------|
| Borrower not found | 404 | NOT_FOUND | Borrower ID doesn't exist |
| Loan not found / already deleted | 404 | NOT_FOUND | Loan ID invalid or soft-deleted |
| Non-admin deletion attempt | 403 | AUTHZ_FORBIDDEN | Non-ADMIN user attempts loan deletion |
| Non-PM report access | 403 | AUTHZ_FORBIDDEN | Non-PORTFOLIO_MANAGER accesses monthly report |
| Overpayment | 422 | PAYMENT_EXCEEDS_BALANCE | Repayment exceeds principal + accrued interest |
| Invalid rate | 400 | VALIDATION_ERROR | Interest rate < 0 or > 100 |
| No active loans for report | 400 | VALIDATION_ERROR | Cannot generate report for borrower with no active loans |
| Same-day transaction ordering conflict | 400 | VALIDATION_ERROR | Transaction ordering ambiguity within same timestamp |

### Frontend Error Handling

- **Network failures**: Display a toast notification with retry option. Preserve form state.
- **Validation errors (400)**: Highlight invalid fields with error messages from the `fields` object in the response.
- **Authorization errors (403)**: Display "Access denied" message and hide the triggering action.
- **Not found (404)**: Navigate back to dashboard with a "Resource not found" notification.
- **Server errors (500)**: Display generic "Something went wrong" message with a unique error reference.

### Calculation Engine Error Handling

- Division by zero in rate calculation: Return `Decimal("0")` when annual_rate is 0 (no interest).
- Negative principal after operations: Clamp to `Decimal("0.00")` — this indicates a logic error that should be logged.
- Date ordering errors (end_date < start_date): Raise `ValueError` with descriptive message — this is a programming error, not a user error.

## Testing Strategy

### Property-Based Tests (using Hypothesis for Python)

The portfolio calculation engine contains pure computational logic ideal for property-based testing. Each property from the Correctness Properties section maps to a Hypothesis test.

**Configuration:**
- Minimum 100 iterations per property test (Hypothesis default: 100 examples)
- Each test tagged with: `# Feature: loan-portfolio-enhancements, Property {N}: {title}`
- Testing library: **Hypothesis** (Python)

**Property test targets:**
- `portfolio_calc_engine.compute_daily_rate` — Property 7
- `portfolio_calc_engine.compute_accrued_interest` — Property 8
- `portfolio_calc_engine.capitalize` — Property 9
- `portfolio_calc_engine.generate_monthly_projection` — Properties 14, 15, 16, 17, 18
- `accrual_ledger_repo` (insert/read) — Properties 10, 11
- `borrower_service.get_latest_rate_for_borrower` — Property 1
- `loan_service.create_loan` (maturity derivation) — Property 4
- Common maturity propagation — Properties 5, 6
- Deletion with recalculation — Property 3
- Same-day handling — Property 12
- Overpayment rejection — Property 13
- Rate round-trip — Property 2

### Unit Tests (using pytest)

**Example-based tests for:**
- UI role-based visibility (Requirements 2.1, 3.1, 3.5, 6.1, 6.13)
- Add Loan modal behavior (Requirements 2.2, 2.3, 2.4, 2.5)
- Confirmation dialog (Requirement 3.7)
- Export endpoint response format (Requirements 6.11, 6.12)

**Edge case tests for:**
- Borrower with no prior loans → empty rate (Requirement 1.4)
- Already-deleted loan → error on re-delete (Requirement 3.6)
- All loans deleted → zero metrics (Requirement 3.8)
- All loans deleted → NULL common maturity (Requirement 4.6)
- First loan for borrower → sets common maturity (Requirement 4.7)
- Current month split historical/future (Requirement 6.9)
- No active loans → report not generated (Requirement 6.14)

### Integration Tests

- Full loan creation flow with auto-population verification
- Loan deletion triggering accrual ledger update and metric recalculation
- Monthly projection report generation with known test data
- Export endpoints returning valid file formats
- Performance: auto-population < 1 second (Requirement 1.5)
- Performance: recalculation < 2 seconds (Requirement 3.3)

### Frontend Tests (Jest or Vitest with JSDOM)

- Borrower selector auto-population flow
- Add Loan modal pre-filling behavior
- Delete confirmation dialog flow
- Monthly report table rendering
- Export button click triggers download

