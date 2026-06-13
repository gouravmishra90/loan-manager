# Implementation Plan: Loan Portfolio Enhancements

## Overview

This plan implements six interrelated enhancements to the Loan Management System: interest rate auto-population, add loan from portfolio page, loan deletion with recalculation, common maturity date rule, daily pro-rata compounded interest calculation, and monthly projection report. The implementation progresses from database schema changes through the calculation engine, service layer, API endpoints, and finally frontend components.

## Tasks

- [x] 1. Database schema and data access layer setup
  - [x] 1.1 Create accrual_ledger table and update borrowers schema
    - Add `accrual_ledger` table to `backend/data_access/schema.sql` with columns: ledger_id, borrower_id, period_start_date, period_end_date, opening_principal, daily_rate, days_in_period, accrued_interest, capitalized_amount, closing_principal, trigger_event, trigger_loan_id, created_at
    - Add indexes `idx_accrual_borrower` and `idx_accrual_dates`
    - Add `common_maturity_date DATE` column to borrowers table via ALTER TABLE
    - Update `backend/data_access/init_db.py` to include the new table creation and migration
    - _Requirements: 5.7, 4.4_

  - [x] 1.2 Implement accrual_ledger_repo.py
    - Create `backend/data_access/accrual_ledger_repo.py`
    - Implement `insert_period(session, borrower_id, period)` to persist an AccrualPeriod record
    - Implement `get_ledger(session, borrower_id)` to retrieve all periods for a borrower ordered by date
    - Implement `get_ledger_range(session, borrower_id, start, end)` to retrieve periods within a date range
    - Implement `delete_ledger(session, borrower_id)` to remove all ledger entries for a borrower
    - _Requirements: 5.7, 5.9_

  - [x] 1.3 Add common_maturity_date support to borrower_repo.py
    - Add function to update `common_maturity_date` on a borrower record
    - Add function to retrieve `common_maturity_date` for a borrower
    - Ensure existing `get_borrower` returns the new column
    - _Requirements: 4.4_

- [x] 2. Portfolio Calculation Engine (core computation)
  - [x] 2.1 Implement core calculation functions in portfolio_calc_engine.py
    - Create `backend/business_logic/portfolio_calc_engine.py`
    - Implement `AccrualPeriod` dataclass with fields: start_date, end_date, opening_principal, daily_rate, days, accrued_interest, capitalized_amount, closing_principal
    - Implement `compute_daily_rate(annual_rate_pct)` → returns annual_rate / 36500 with 10dp precision
    - Implement `compute_accrued_interest(principal, daily_rate, days)` → returns principal × daily_rate × days rounded 2dp HALF_UP
    - Implement `capitalize(principal, accrued_interest)` → returns principal + accrued_interest
    - Implement `compute_portfolio_future_value(current_principal, annual_rate_pct, from_date, to_date)` → daily compounding projection
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.8_

  - [ ]* 2.2 Write property tests for daily rate formula
    - **Property 7: Daily Rate Formula**
    - **Validates: Requirements 5.1**
    - Use Hypothesis to generate annual rates 0 < R ≤ 100 with up to 4 decimal places
    - Assert `compute_daily_rate(R)` equals R / 36500 to 10dp precision

  - [ ]* 2.3 Write property tests for accrued interest formula
    - **Property 8: Accrued Interest Formula**
    - **Validates: Requirements 5.2**
    - Use Hypothesis to generate principal > 0, daily_rate > 0, days ≥ 0
    - Assert result equals P × DR × D rounded to 2dp HALF_UP

  - [ ]* 2.4 Write property tests for balance mutation correctness
    - **Property 9: Balance Mutation Correctness**
    - **Validates: Requirements 5.3, 5.4**
    - Use Hypothesis to generate principal ≥ 0, accrued interest ≥ 0
    - Assert `capitalize(P, I)` returns P + I exactly

  - [ ]* 2.5 Write property test for same-day zero accrual
    - **Property 12: Same-Day Zero Accrual**
    - **Validates: Requirements 5.10**
    - Generate multiple transactions on same date
    - Assert accrual periods between them have days=0 and interest=0

  - [x] 2.6 Implement overpayment rejection logic
    - Add validation in portfolio_calc_engine that rejects repayments exceeding principal + accrued interest
    - Return error with maximum allowable repayment amount
    - _Requirements: 5.11_

  - [ ]* 2.7 Write property test for overpayment rejection
    - **Property 13: Overpayment Rejection**
    - **Validates: Requirements 5.11**
    - Generate principal P, interest I, repayment R > P + I
    - Assert rejection with correct max amount

- [x] 3. Checkpoint - Ensure all calculation engine tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Monthly projection report generation
  - [x] 4.1 Implement monthly projection report logic in portfolio_calc_engine.py
    - Implement `MonthlyRow` dataclass with fields: month_year, opening_balance, principal_added, principal_removed, interest_accrued, interest_capitalized, closing_balance, projected_future_value, portfolio_maturity_date
    - Implement `generate_monthly_projection(borrower_id, accrual_ledger, loans, common_maturity_date, current_date, effective_annual_rate)` function
    - Handle historical months using accrual ledger data aggregation
    - Handle future months using daily pro-rata projection with no additional transactions assumed
    - Handle current month split (actual data through today, projection for remaining days)
    - _Requirements: 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9_

  - [ ]* 4.2 Write property test for monthly report row balance consistency
    - **Property 14: Monthly Report Row Balance Consistency**
    - **Validates: Requirements 6.4, 6.5**
    - Generate valid projection inputs
    - Assert row[0].opening_balance == 0 and row[i].opening_balance == row[i-1].closing_balance
    - Assert closing_balance == opening_balance + principal_added - principal_removed + interest_capitalized

  - [ ]* 4.3 Write property test for report projected future value
    - **Property 15: Report Projected Future Value**
    - **Validates: Requirements 6.6**
    - For each row with closing_balance > 0, assert projected_future_value equals CB × (1 + R/36500)^RD rounded 2dp

  - [ ]* 4.4 Write property test for future projection compounding
    - **Property 16: Future Projection Compounding**
    - **Validates: Requirements 6.8**
    - For future months, assert interest_capitalized equals daily pro-rata interest on opening_balance for the exact days in that month

  - [ ]* 4.5 Write property test for report date range correctness
    - **Property 17: Report Date Range Correctness**
    - **Validates: Requirements 6.2**
    - Assert report starts at first day of month containing min(start_date) across non-deleted loans
    - Assert report ends at last day of month containing common_maturity_date

  - [ ]* 4.6 Write property test for report row schema completeness
    - **Property 18: Report Row Schema Completeness**
    - **Validates: Requirements 6.3**
    - Assert every row contains all required fields

- [x] 5. Borrower service enhancements and common maturity logic
  - [x] 5.1 Implement get_latest_rate_for_borrower in borrower_service.py
    - Add function to retrieve interest_rate and interest_rate_frequency from the most recently created non-deleted loan for a borrower
    - Return None/empty dict if no non-deleted loans exist
    - _Requirements: 1.1, 1.4_

  - [ ]* 5.2 Write property test for latest rate retrieval
    - **Property 1: Latest Rate Retrieval**
    - **Validates: Requirements 1.1**
    - Generate N loans with distinct created_at timestamps
    - Assert returned rate matches the loan with max created_at

  - [x] 5.3 Implement common maturity date management in borrower_service.py
    - Implement `update_common_maturity_date(session, borrower_id, new_maturity)` to set common_maturity_date and propagate to all active loans
    - Implement `recalculate_common_maturity_after_deletion(session, borrower_id)` to recompute from remaining loans
    - Handle edge case: all loans deleted → set to NULL
    - Handle edge case: first loan for borrower → set from that loan
    - _Requirements: 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

  - [ ]* 5.4 Write property test for maturity date derivation
    - **Property 4: Maturity Date Derivation**
    - **Validates: Requirements 4.1**
    - Generate valid start_date and loan_term_months
    - Assert maturity_date equals start_date + T months (dateutil.relativedelta semantics)

  - [ ]* 5.5 Write property test for common maturity invariant
    - **Property 5: Common Maturity Invariant**
    - **Validates: Requirements 4.2, 4.3, 4.4**
    - After loan creation, assert all active loans share the same maturity_date matching borrower's common_maturity_date

  - [ ]* 5.6 Write property test for common maturity recalculation after deletion
    - **Property 6: Common Maturity Recalculation After Deletion**
    - **Validates: Requirements 4.5**
    - Generate N ≥ 2 loans, delete the one defining common maturity
    - Assert new common_maturity_date comes from most recently created remaining loan

- [x] 6. Loan service enhancements (deletion with recalculation)
  - [x] 6.1 Implement delete_loan_with_recalculation in loan_service.py
    - Soft-delete the loan (set is_deleted = TRUE)
    - Capitalize any outstanding accrued interest up to deletion date
    - Call `recalculate_portfolio_metrics` to update borrower portfolio stats
    - Call `recalculate_common_maturity_after_deletion` to update maturity dates
    - Verify ADMIN role before proceeding, return 403 otherwise
    - Handle loan not found / already deleted with 404
    - _Requirements: 3.2, 3.3, 3.5, 3.6, 3.8_

  - [x] 6.2 Modify create_loan to integrate common maturity and rate auto-population
    - After loan insertion, derive maturity_date from start_date + loan_term_months
    - Call `update_common_maturity_date` if new maturity differs from current
    - Ensure newly created loan becomes the source for future auto-population
    - _Requirements: 1.3, 4.1, 4.2, 4.3, 4.7_

  - [x] 6.3 Implement recalculate_portfolio_metrics in portfolio_calc_engine.py
    - Recompute: Future Value, total_principal, active_loan_count, weighted_rate, maturity_date_range
    - Use only non-deleted loans in calculations
    - Set metrics to zero when no active loans remain
    - _Requirements: 3.3, 3.8_

  - [ ]* 6.4 Write property test for portfolio recalculation after deletion
    - **Property 3: Portfolio Recalculation After Deletion**
    - **Validates: Requirements 3.3**
    - Generate N ≥ 2 loans, delete one with principal P
    - Assert total_principal == sum of remaining loans' principals, active_loan_count == N-1

  - [ ]* 6.5 Write property test for rate override round-trip
    - **Property 2: Rate Override Round-Trip**
    - **Validates: Requirements 1.3**
    - Generate valid rate R (0-100, 4dp) and frequency F
    - Create loan with those values, assert persisted record matches

- [x] 7. Checkpoint - Ensure all business logic tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Accrual ledger integration and continuity
  - [x] 8.1 Wire accrual ledger into portfolio calculation engine
    - On each capitalization event (loan creation, repayment, deletion, report generation), create and persist an AccrualPeriod via accrual_ledger_repo
    - Ensure ledger entries chain correctly: closing_principal[i] == opening_principal[i+1]
    - Handle same-day transactions with zero-day periods
    - _Requirements: 5.5, 5.6, 5.7, 5.10_

  - [ ]* 8.2 Write property test for accrual ledger continuity
    - **Property 10: Accrual Ledger Continuity**
    - **Validates: Requirements 5.5, 5.6**
    - Generate sequence of N ≥ 2 periods
    - Assert period[i].closing_principal == period[i+1].opening_principal
    - Assert period[i].period_end_date == period[i+1].period_start_date

  - [ ]* 8.3 Write property test for accrual ledger serialization round-trip
    - **Property 11: Accrual Ledger Serialization Round-Trip**
    - **Validates: Requirements 5.7, 5.9**
    - Generate valid AccrualPeriod, serialize to DB format, deserialize back
    - Assert numeric fields match to 2dp (daily_rate to 10dp) and dates are identical

- [x] 9. API endpoints
  - [x] 9.1 Implement GET /api/v1/borrowers/{id}/latest-rate endpoint
    - Create route in `backend/api_server/borrower_routes.py`
    - Return `{interest_rate, interest_rate_frequency}` or empty object if no prior loans
    - Include appropriate error handling for invalid borrower ID
    - _Requirements: 1.1, 1.4, 1.5_

  - [x] 9.2 Implement enhanced DELETE /api/v1/loans/{id} endpoint
    - Create or modify route in `backend/api_server/loan_routes.py`
    - Validate ADMIN role, return 403 for non-admin
    - Call `delete_loan_with_recalculation` from loan_service
    - Return updated portfolio metrics in response
    - _Requirements: 3.1, 3.2, 3.5, 3.6_

  - [x] 9.3 Implement GET /api/v1/reports/borrower/{id}/monthly-projection endpoint
    - Create route in `backend/api_server/report_routes.py`
    - Validate PORTFOLIO_MANAGER role, return 403 otherwise
    - Validate borrower has active loans, return 400 if none
    - Call `generate_monthly_projection` and return JSON response
    - _Requirements: 6.1, 6.2, 6.13, 6.14_

  - [x] 9.4 Implement export endpoints for monthly projection
    - Implement `GET /api/v1/reports/borrower/{id}/monthly-projection/export/xlsx` for Excel export
    - Implement `GET /api/v1/reports/borrower/{id}/monthly-projection/export/pdf` for PDF export
    - Validate PORTFOLIO_MANAGER role on both endpoints
    - Return proper content-type headers and file downloads
    - _Requirements: 6.10, 6.11, 6.12, 6.13_

- [x] 10. Checkpoint - Ensure all API endpoint tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Frontend: Interest rate auto-population
  - [x] 11.1 Enhance borrower_selector.js for rate auto-population
    - On borrower selection, call `GET /api/v1/borrowers/{id}/latest-rate`
    - Auto-populate `interest_rate` and `interest_rate_frequency` form fields with response data
    - Keep fields editable after auto-population
    - If API returns empty (no prior loans), leave fields blank for manual entry
    - Ensure auto-population completes within 1 second of selection
    - _Requirements: 1.1, 1.2, 1.4, 1.5_

- [x] 12. Frontend: Add Loan from Portfolio Page
  - [x] 12.1 Implement Add Loan button and modal on borrower_portfolio.js
    - Conditionally render "Add Loan" button for PORTFOLIO_MANAGER and ADMIN roles
    - On click, open loan creation modal with borrower pre-selected and locked (non-editable)
    - Pre-fill all borrower details (name, email, phone, address, latest interest rate)
    - On successful creation, close modal, show success message, refresh portfolio stats and loans table without full page navigation
    - On failure, keep modal open, display error message, preserve form data
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

- [x] 13. Frontend: Loan deletion UI
  - [x] 13.1 Implement loan deletion UI on borrower_portfolio.js
    - Display "Delete Loan" action button for each loan row only for ADMIN users
    - On click, show confirmation dialog requiring explicit approval
    - On confirmation, call DELETE /api/v1/loans/{id}
    - On success, refresh portfolio stats and remove loan from table
    - Hide action for non-ADMIN users
    - _Requirements: 3.1, 3.4, 3.5, 3.7_

- [x] 14. Frontend: Monthly Report View
  - [x] 14.1 Create monthly_report.js component
    - Create `src/js/ui_components/monthly_report.js`
    - Display "View Monthly Report" button on portfolio page for PORTFOLIO_MANAGER role only
    - On click, call GET /api/v1/reports/borrower/{id}/monthly-projection
    - Render month-wise table with columns: Month/Year, Opening Balance, Principal Added, Principal Removed, Interest Accrued, Interest Capitalized, Closing Balance, Projected Future Value, Portfolio Maturity Date
    - Add "Export to Excel" and "Export to PDF" buttons that trigger file downloads
    - Handle no-active-loans case with appropriate message
    - _Requirements: 6.1, 6.3, 6.10, 6.11, 6.12, 6.14_

- [x] 15. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- The Portfolio Calculation Engine (task 2) is the foundational component — most other features depend on it
- Frontend tasks (11-14) are independent of each other and can proceed in parallel after API endpoints are ready

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["2.1", "5.1"] },
    { "id": 2, "tasks": ["2.2", "2.3", "2.4", "2.5", "2.6", "5.2", "5.3"] },
    { "id": 3, "tasks": ["2.7", "4.1", "5.4", "5.5", "6.1", "6.2", "6.3"] },
    { "id": 4, "tasks": ["4.2", "4.3", "4.4", "4.5", "4.6", "5.6", "6.4", "6.5", "8.1"] },
    { "id": 5, "tasks": ["8.2", "8.3", "9.1", "9.2", "9.3", "9.4"] },
    { "id": 6, "tasks": ["11.1", "12.1", "13.1", "14.1"] }
  ]
}
```
