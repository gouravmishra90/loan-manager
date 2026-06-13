# Implementation Plan: Portfolio-Centric Lending

## Overview

Transform the loan-centric calculator into a Portfolio-Centric Lending Platform. Implementation follows an additive migration approach: extend the borrowers table with portfolio columns, introduce portfolio_events and portfolio_amortization tables, create the Portfolio Service as the orchestration layer, extend the calc engine with amortization generation, evolve API routes, and deprecate loan-level calculation endpoints. All work uses FastAPI + SQLAlchemy + SQLite with Python's Decimal for precision.

## Tasks

- [x] 1. Database schema extensions and new repositories
  - [x] 1.1 Extend borrowers table and create new tables in schema.sql
    - Add columns to borrowers: `portfolio_interest_rate` (DECIMAL(8,4) DEFAULT 6.5), `portfolio_start_date` (DATE), `portfolio_end_date` (DATE), `portfolio_status` (VARCHAR(20) DEFAULT 'Active'), `outstanding_principal` (DECIMAL(15,2) DEFAULT 0.00)
    - Create `portfolio_events` table with columns: event_id, borrower_id, event_type, event_date, amount, reference_loan_id, description, created_by, created_at
    - Create `portfolio_amortization` table with columns: entry_id, borrower_id, entry_type, entry_date, opening_balance, interest_amount, principal_change, closing_balance, event_id, created_at
    - Add CHECK constraint on event_type: DISBURSEMENT, REMOVAL, REPAYMENT, PRINCIPAL_ADJUSTMENT, INTEREST_CAPITALIZATION, METADATA_CHANGE
    - Add CHECK constraint on entry_type: MONTHLY, EVENT
    - Add indexes on borrower_id for both new tables
    - Update `init_db.py` to apply the new schema additions
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.7, 2.7_

  - [x] 1.2 Create portfolio_event_repo.py
    - Implement `insert_event(session, borrower_id, event_data) -> int` — inserts a portfolio event record and returns event_id
    - Implement `list_events(session, borrower_id) -> List[dict]` — returns all events ordered by (event_date, created_at)
    - Implement `get_events_in_range(session, borrower_id, start, end) -> List[dict]` — events within a date range for schedule generation
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 9.1_

  - [x] 1.3 Create portfolio_amort_repo.py
    - Implement `replace_schedule(session, borrower_id, entries) -> None` — atomic delete + insert of amortization schedule
    - Implement `get_schedule(session, borrower_id) -> List[dict]` — retrieve current portfolio amortization schedule ordered by entry_date
    - _Requirements: 5.1, 5.2, 5.10_

  - [x] 1.4 Extend borrower_repo.py with portfolio fields
    - Add helper to read/write new portfolio columns (portfolio_interest_rate, portfolio_start_date, portfolio_end_date, portfolio_status, outstanding_principal)
    - Implement `update_portfolio_fields(session, borrower_id, fields_dict) -> None`
    - Implement `get_portfolio_state(session, borrower_id) -> dict` — returns all portfolio-level fields
    - _Requirements: 1.2, 1.3, 1.4, 4.2_

  - [x] 1.5 Create id_sequences table and id_sequence_repo.py
    - Create `id_sequences` table with columns: sequence_name (VARCHAR(50) PK), current_value (INTEGER NOT NULL)
    - Seed initial rows: ('portfolio_id', 10000) and ('loan_event_id', 1000)
    - Add `portfolio_display_id` (VARCHAR(8)) column to borrowers table
    - Add `loan_event_display_id` (VARCHAR(6)) column to portfolio_events table
    - Implement `id_sequence_repo.py` with function `increment_and_get(session, sequence_name) -> int` that atomically increments current_value and returns the new value
    - _Requirements: 12.1, 12.2, 12.5, 12.6_

- [x] 2. Portfolio Calculation Engine extensions
  - [x] 2.1 Implement generate_portfolio_amortization in portfolio_calc_engine.py
    - Add `PortfolioAmortEntry` dataclass with fields: entry_type, entry_date, opening_balance, interest_amount, principal_change, closing_balance, event_id
    - Implement `generate_portfolio_amortization(start_date, end_date, current_principal, annual_rate_pct, events) -> List[PortfolioAmortEntry]`
    - Generate MONTHLY entries at each calendar month boundary from start_date to end_date
    - Insert EVENT entries at each portfolio event date, splitting monthly periods into sub-periods
    - Calculate interest for each sub-period using daily_rate × days_in_sub_period
    - Order events by (event_date, created_at) for same-day processing
    - _Requirements: 5.1, 5.2, 2.6, 9.1_

  - [x] 2.2 Implement compute_tenure_days in portfolio_calc_engine.py
    - Add `compute_tenure_days(start_date, end_date) -> int` that returns (end_date - start_date).days
    - Raise ValueError if end_date < start_date
    - _Requirements: 1.5_

  - [x] 2.6 Implement compute_current_value in portfolio_calc_engine.py
    - Add `compute_current_value(outstanding_principal, annual_rate_pct, last_event_date, today=None) -> Decimal`
    - Formula: outstanding_principal + (outstanding_principal × daily_rate × days_since_last_event)
    - Where daily_rate = annual_rate_pct / 36500, days_since_last_event = (today - last_event_date).days
    - If today is None, use date.today()
    - Round to 2 decimal places using ROUND_HALF_UP
    - _Requirements: 13.1, 13.2, 13.3_

  - [x] 2.7 Write property test for Current Value computation (Property 13)
    - **Property 13: Current Value computation correctness**
    - For any P >= 0, R >= 0, and N days >= 0 since last event, verify Current_Value == P + (P × (R / 36500) × N) rounded to 2dp
    - **Validates: Requirements 13.1, 13.2, 13.3**

  - [x] 2.3 Write property test for daily rate computation precision (Property 1)
    - **Property 1: Daily rate computation precision**
    - For any annual rate R >= 0, verify compute_daily_rate(R) == R / 36500 quantized to 10dp
    - **Validates: Requirements 3.1, 3.7**

  - [x] 2.4 Write property test for interest accrual formula (Property 2)
    - **Property 2: Interest accrual formula correctness**
    - For any P >= 0, D, N >= 0, verify compute_accrued_interest(P, D, N) == P × D × N rounded to 2dp; when N=0 result is 0.00
    - **Validates: Requirements 3.2, 3.6, 9.3**

  - [x] 2.5 Write property test for tenure computation (Property 10)
    - **Property 10: Portfolio tenure computation**
    - For any dates S, E where E >= S, verify compute_tenure_days(S, E) == (E - S).days; when E < S, verify ValueError raised
    - **Validates: Requirements 1.5**

- [x] 3. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Portfolio Service implementation
  - [x] 4.1 Create portfolio_service.py with event processing pipeline
    - Implement `_process_event_pipeline(session, borrower_id, event_date, event_type, adjustment_amount, user_id, reference_loan_id)` — the canonical pipeline: retrieve last accrual → compute days elapsed → accrue interest → capitalize → apply adjustment → record accrual period → record portfolio event → update outstanding_principal → regenerate schedule
    - Implement `record_portfolio_event(session, borrower_id, user_id, event: PortfolioEventDTO) -> dict`
    - Validate event_type is one of the allowed enum values
    - Validate amount > 0 for DISBURSEMENT, amount > 0 for REPAYMENT
    - For REPAYMENT: validate amount does not exceed outstanding_principal + accrued_interest (use existing validate_repayment)
    - For REMOVAL: validate resulting principal does not go negative
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 3.3, 3.4, 3.5, 9.1, 9.2, 9.3_

  - [x] 4.2 Implement portfolio metadata update in portfolio_service.py
    - Implement `update_portfolio_metadata(session, borrower_id, user_id, role, payload: PortfolioMetadataDTO) -> dict`
    - Require PORTFOLIO_MANAGER or ADMIN role
    - Persist changes to borrower_repo portfolio fields
    - If interest_rate, start_date, or end_date changes, regenerate amortization schedule
    - When interest_rate, start_date, or end_date changes, include the regenerated amortization schedule in the response payload (auto-refresh behavior)
    - Record METADATA_CHANGE event when financial fields change
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.10, 8.2, 8.3_

  - [x] 4.3 Implement portfolio detail and amortization retrieval in portfolio_service.py
    - Implement `get_portfolio_detail(session, borrower_id) -> dict` — returns portfolio state with computed tenure (via compute_tenure_days), future value (via compute_portfolio_future_value), and current_value (via compute_current_value)
    - Implement `get_portfolio_amortization(session, borrower_id) -> List[dict]` — wraps portfolio_amort_repo.get_schedule
    - Include `current_value` in the get_portfolio_detail response payload
    - _Requirements: 1.1, 1.5, 1.6, 5.1, 5.10, 13.4_

  - [x] 4.4 Write property test for capitalize-then-adjust invariant (Property 3)
    - **Property 3: Event processing preserves the capitalize-then-adjust invariant**
    - For any opening principal P, accrued interest I, and adjustment A, verify closing = (P + I) + A
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 3.3, 3.5**

  - [x] 4.5 Write property test for same-day events zero interest (Property 5)
    - **Property 5: Same-day events produce zero-interest accrual periods**
    - For N events on same date, verify N accrual periods created; periods after first have days=0 and accrued_interest=0.00; ordered by creation timestamp
    - **Validates: Requirements 2.6, 9.1, 9.2, 9.3**

  - [x] 4.6 Write property test for default interest rate (Property 4)
    - **Property 4: Default interest rate on portfolio creation**
    - For any new portfolio (first disbursement), verify portfolio_interest_rate == 6.5
    - **Validates: Requirements 1.2, 8.1**

  - [x] 4.7 Create id_sequence_service.py
    - Implement `next_portfolio_display_id(session) -> str` — calls increment_and_get('portfolio_id'), returns f"PUI{value:05d}"
    - Implement `next_loan_event_display_id(session) -> str` — calls increment_and_get('loan_event_id'), returns f"LI{value:04d}"
    - Wire into portfolio creation (first disbursement assigns portfolio_display_id) and loan event recording (assigns loan_event_display_id)
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6_

  - [x] 4.9 Implement dashboard portfolio listing with Current Value
    - Add `get_dashboard_portfolios(session) -> dict` to portfolio_service.py
    - Return list of all active portfolios each including: portfolio_display_id, borrower_name, outstanding_principal, current_value, portfolio_status
    - Compute current_value dynamically for each portfolio using compute_current_value
    - Include `total_current_value` as sum of all portfolio current_values
    - _Requirements: 13.5, 13.6, 13.7_

  - [x] 4.8 Write property test for unique ID sequential generation (Property 12)
    - **Property 12: Unique ID sequential generation**
    - For any N portfolio creations, verify each generated Portfolio ID has format PUI##### with strictly increasing numbers starting >= 10001
    - For any N loan events, verify each generated Loan Event ID has format LI#### with strictly increasing numbers starting >= 1001
    - **Validates: Requirements 12.1, 12.2, 12.5, 12.6**

- [x] 5. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. API route extensions
  - [x] 6.1 Add portfolio metadata PATCH endpoint to borrower_routes.py
    - Add `PATCH /api/v1/borrowers/{borrower_id}/metadata` endpoint
    - Accept PortfolioMetadataRequest (borrower_name, email, phone, address, interest_rate, start_date, end_date — all optional)
    - Call portfolio_service.update_portfolio_metadata
    - When financial fields change, response SHALL include 'amortization_schedule' key with the full regenerated schedule (enables frontend auto-refresh without separate GET or page reload)
    - Return updated portfolio state
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.10, 8.2, 8.3, 10.1_

  - [x] 6.2 Add portfolio amortization endpoint to borrower_routes.py
    - Add `GET /api/v1/borrowers/{borrower_id}/amortization` endpoint
    - Call portfolio_service.get_portfolio_amortization
    - Return schedule entries as JSON array
    - _Requirements: 5.1, 5.10, 10.3_

  - [x] 6.3 Add monthly projection and export endpoints to borrower_routes.py
    - Add `GET /api/v1/borrowers/{borrower_id}/monthly-projection` — returns projection report JSON
    - Add `GET /api/v1/borrowers/{borrower_id}/monthly-projection/export/xlsx` — returns Excel file
    - Add `GET /api/v1/borrowers/{borrower_id}/monthly-projection/export/pdf` — returns PDF file
    - Leverage existing generate_monthly_projection from portfolio_calc_engine and export utilities
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 10.4_

  - [x] 6.4 Deprecate loan-level amortization endpoint in loan_routes.py
    - Change `GET /api/v1/loans/{loan_id}/amortization` to return HTTP 410 Gone
    - Response body: `{"code": "DEPRECATED_ENDPOINT", "message": "This endpoint is deprecated. Use GET /api/v1/borrowers/{portfolio_id}/amortization for portfolio-level amortization."}`
    - _Requirements: 10.2, 10.5_

  - [x] 6.5 Wire loan creation and deletion to portfolio event pipeline
    - In loan_routes.py POST handler (or loan_service.create_loan): after creating the loan, also call `portfolio_service.record_portfolio_event` with event_type=DISBURSEMENT
    - Set portfolio_start_date on first disbursement, update portfolio_end_date to latest maturity
    - Set portfolio_interest_rate to 6.5 on first disbursement if not already set
    - In loan deletion: call `portfolio_service.record_portfolio_event` with event_type=REMOVAL
    - _Requirements: 2.1, 2.2, 1.2, 1.3, 1.4, 8.1_

  - [x] 6.8 Add current_value to API responses
    - Ensure GET `/api/v1/borrowers/{id}` response includes `current_value` field (from get_portfolio_detail)
    - Add/update GET `/api/v1/borrowers/` endpoint to return dashboard listing with `current_value` per portfolio and `total_current_value` aggregate
    - _Requirements: 13.4, 13.5, 13.6, 13.7_

  - [x] 6.6 Write property test for schedule regeneration (Property 6)
    - **Property 6: Schedule regeneration reflects current portfolio state**
    - After any event or metadata change, verify first schedule entry's opening_balance == outstanding_principal; interest uses current rate
    - **Validates: Requirements 4.3, 4.4, 4.5, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9**

  - [x] 6.7 Write property test for deprecated endpoints (Property 11)
    - **Property 11: Deprecated endpoints return 410 Gone**
    - For any valid loan_id, GET /api/v1/loans/{loan_id}/amortization returns 410 with redirect message
    - **Validates: Requirements 10.5**

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Monthly projection and reporting
  - [x] 8.1 Enhance monthly projection report integration with portfolio service
    - Wire `get_portfolio_detail` to include monthly projection report generation
    - Ensure historical months use actual accrual ledger data, future months use daily compounding projections
    - Integrate with portfolio_event_repo for principal_added/removed per month
    - _Requirements: 7.2, 7.3, 7.4, 7.5_

  - [x] 8.2 Write property test for monthly projection date span (Property 7)
    - **Property 7: Monthly projection report date span**
    - For any start date S and end date E, verify report contains exactly the correct number of calendar months
    - **Validates: Requirements 7.2**

  - [x] 8.3 Write property test for future month compounding (Property 8)
    - **Property 8: Future month projection uses daily compounding**
    - For future months with opening balance B > 0 and D days, verify closing = B × (1 + daily_rate)^D rounded to 2dp
    - **Validates: Requirements 7.5**

- [x] 9. Metadata round-trip and validation reference generator
  - [x] 9.1 Implement validation reference generator
    - Create `backend/business_logic/validation_reference_generator.py`
    - Implement `generate_validation_samples(session) -> None`
    - Generate single-loan portfolio scenario → `test/interim/single_loan_portfolio.xlsx`
    - Generate multi-loan staggered disbursement scenario → `test/interim/multi_loan_staggered.xlsx`
    - Generate loan removal mid-term scenario → `test/interim/loan_removal_midterm.xlsx`
    - Each sample includes event-driven entries at mid-month events
    - Use existing export utilities for Excel generation
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5_

  - [x] 9.2 Write property test for metadata round-trip (Property 9)
    - **Property 9: Metadata edit round-trip persistence**
    - For any valid metadata field and value V, writing V then reading back returns V
    - **Validates: Requirements 4.2**

- [x] 10. Integration wiring and final verification
  - [x] 10.1 End-to-end integration: ensure event pipeline flows correctly
    - Verify creating a loan triggers DISBURSEMENT event and updates outstanding_principal
    - Verify deleting a loan triggers REMOVAL event and updates outstanding_principal
    - Verify schedule regeneration happens automatically after events
    - Verify dashboard queries (list_borrower_portfolios) reflect updated portfolio state
    - Add/update integration tests covering the full pipeline
    - _Requirements: 1.6, 2.1, 2.2, 5.6, 5.7, 6.1, 6.2_

  - [x] 10.2 Dashboard portfolio status handling
    - Ensure portfolios with status Paid_Off, Closed, or Matured continue to appear in dashboard listings with appropriate status labels
    - Ensure removed loans are excluded from portfolio detail view (only active loans shown)
    - _Requirements: 6.3, 6.4_

  - [x] 10.3 Write integration tests for full portfolio lifecycle
    - Test: create portfolio → add multiple loans → remove one → verify balance and schedule
    - Test: edit metadata (rate change) → verify schedule regeneration with new rate
    - Test: monthly projection returns correct historical vs projected split
    - _Requirements: 1.1, 2.1, 2.2, 4.3, 5.3, 7.4, 7.5_

- [x] 11. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- The existing `portfolio_calc_engine.py` already implements daily rate, accrual, capitalize, future value, and monthly projection — these are extended, not rewritten
- Existing accrual_ledger_repo and borrower_repo are reused and extended rather than replaced
- The additive migration approach means existing loan-level functionality continues working during transition

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3", "1.4", "1.5"] },
    { "id": 2, "tasks": ["2.1", "2.2", "2.6"] },
    { "id": 3, "tasks": ["2.3", "2.4", "2.5", "2.7"] },
    { "id": 4, "tasks": ["4.1"] },
    { "id": 5, "tasks": ["4.2", "4.3", "4.7", "4.9"] },
    { "id": 6, "tasks": ["4.4", "4.5", "4.6", "4.8"] },
    { "id": 7, "tasks": ["6.1", "6.2", "6.4"] },
    { "id": 8, "tasks": ["6.3", "6.5", "6.8"] },
    { "id": 9, "tasks": ["6.6", "6.7"] },
    { "id": 10, "tasks": ["8.1"] },
    { "id": 11, "tasks": ["8.2", "8.3"] },
    { "id": 12, "tasks": ["9.1", "9.2"] },
    { "id": 13, "tasks": ["10.1", "10.2"] },
    { "id": 14, "tasks": ["10.3"] }
  ]
}
```
