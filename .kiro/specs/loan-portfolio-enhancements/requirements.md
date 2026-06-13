# Requirements Document

## Introduction

This document specifies the requirements for enhancements to the Loan Management System's borrower portfolio capabilities. The enhancements address six areas: auto-population of interest rates for existing borrowers, adding loans directly from the portfolio page, loan deletion with automatic recalculation, maturity date alignment rules, a daily pro-rata compounded interest calculation model, and a monthly projection report for portfolio managers.

## Glossary

- **Loan_Management_System**: The full-stack application comprising a Python Flask backend, SQLite database, and vanilla JavaScript frontend that manages loan portfolios.
- **Borrower_Profile**: The master record in the `borrowers` table containing a borrower's name, contact details, and the latest interest rate used across their loans.
- **Interest_Rate_Field**: The form input on the Create New Loan or Add Loan screen where the annual or monthly interest rate percentage is entered.
- **Borrower_Portfolio_Page**: The UI view that displays a single borrower's details, portfolio statistics, Future Value, and a table of associated loans.
- **Portfolio_Calculation_Engine**: The backend service responsible for computing Future Value, outstanding principal, accrued interest, and other portfolio-level metrics.
- **Accrual_Period**: The number of calendar days between two consecutive borrower transactions (loan disbursement, repayment, adjustment, deletion, or reporting boundary).
- **Capitalization**: The process of adding accrued interest to the outstanding principal at the end of an accrual period.
- **Accrual_Ledger**: A persistent record of every accrual period, showing opening balance, days elapsed, daily rate applied, accrued interest, and closing balance after capitalization.
- **Common_Maturity_Date**: The single effective end date shared by all active loans within a borrower's portfolio.
- **Monthly_Projection_Report**: A month-wise statement showing opening balance, principal changes, interest accrued, interest capitalized, closing balance, and projected future value from the first loan date through portfolio maturity.
- **ADMIN**: A user role that grants full system access including loan deletion capabilities.
- **PORTFOLIO_MANAGER**: A user role that grants loan creation, editing, and access to monthly projection reports.
- **Daily_Rate**: The interest rate applied per day, calculated as `annual_rate / 36500` (using a 365-day year, rate expressed as percentage).
- **Future_Value**: The projected total value of the portfolio at maturity, computed using the daily pro-rata compounded model.
- **Soft_Delete**: The existing mechanism that marks a loan as deleted (`is_deleted = TRUE`) without removing the database record.

## Requirements

### Requirement 1: Interest Rate Auto-Population for Existing Borrowers

**User Story:** As a portfolio manager, I want the interest rate field to auto-populate with the borrower's latest stored rate when I select an existing borrower, so that I do not have to manually look up and re-enter the rate each time.

#### Acceptance Criteria

1. WHEN an existing borrower is selected during loan creation, THE Interest_Rate_Field SHALL auto-populate with the interest rate from the borrower's most recently created non-deleted loan (by `created_at` timestamp), and THE Interest_Rate_Frequency_Field SHALL auto-populate with the corresponding rate frequency (MONTHLY or ANNUAL) from that same loan.
2. WHILE the Interest_Rate_Field displays an auto-populated value, THE Loan_Management_System SHALL keep the field editable so the user can override the value.
3. WHEN a user modifies the auto-populated interest rate and submits the loan creation form, THE Loan_Management_System SHALL store the modified rate on the new loan record, which becomes the most recent loan used for future auto-population of that borrower's rate.
4. IF no non-deleted prior loans exist for the selected borrower, THEN THE Interest_Rate_Field SHALL remain empty and require manual entry.
5. WHEN an existing borrower is selected during loan creation, THE Interest_Rate_Field SHALL display the auto-populated value within 1 second of the borrower selection event.

### Requirement 2: Add Loan from Borrower Portfolio Page

**User Story:** As a portfolio manager, I want to add a new loan directly from a borrower's portfolio page, so that I can create additional loans without navigating away from the borrower context.

#### Acceptance Criteria

1. IF the authenticated user has the PORTFOLIO_MANAGER or ADMIN role, THEN THE Borrower_Portfolio_Page SHALL display an "Add Loan" action button. IF the authenticated user does not have the PORTFOLIO_MANAGER or ADMIN role, THEN THE Borrower_Portfolio_Page SHALL NOT display the "Add Loan" action button.
2. WHEN the user clicks "Add Loan" on the Borrower_Portfolio_Page, THE Loan_Management_System SHALL open the loan creation form in a modal with the borrower pre-selected and non-editable, and with all existing borrower details (name, email, phone, address, latest interest rate) auto-populated into the corresponding form fields.
3. WHEN a loan is successfully created via the "Add Loan" modal, THE Loan_Management_System SHALL close the modal, display a success confirmation message, and refresh the Borrower_Portfolio_Page's associated loans table and portfolio statistics without requiring a full page navigation.
4. THE "Add Loan" action on the Borrower_Portfolio_Page SHALL submit the loan creation request to the same API endpoint and produce an identical loan record to one created via the main Create New Loan workflow with the same borrower selected.
5. IF loan creation fails due to validation errors or a server error, THEN THE Loan_Management_System SHALL keep the modal open, display an error message indicating the reason for failure, and preserve the user's entered form data.

### Requirement 3: Loan Deletion with Portfolio Recalculation

**User Story:** As an administrator, I want to delete individual loans from a borrower's portfolio and have all portfolio metrics automatically recalculated, so that the portfolio always reflects accurate balances.

#### Acceptance Criteria

1. WHILE a user has the ADMIN role, THE Borrower_Portfolio_Page SHALL display a "Delete Loan" action for each loan record in the associated loans table.
2. WHEN an ADMIN user confirms deletion of a loan, THE Loan_Management_System SHALL soft-delete the loan by setting `is_deleted = TRUE` on the loan record.
3. WHEN a loan is soft-deleted, THE Portfolio_Calculation_Engine SHALL recalculate the affected borrower's portfolio metrics within 2 seconds of the deletion, including: Future Value, total outstanding principal, active loan count, current weighted interest rate, and portfolio maturity date range.
4. WHEN a loan is soft-deleted, THE Borrower_Portfolio_Page SHALL refresh to display the updated portfolio statistics and remove the deleted loan from the active loans table.
5. IF the user does not have the ADMIN role, THEN THE Loan_Management_System SHALL hide the "Delete Loan" action and return HTTP 403 if the deletion endpoint is called directly.
6. IF the ADMIN user attempts to delete a loan that does not exist or is already deleted, THEN THE Loan_Management_System SHALL return an error response indicating the loan was not found, without modifying any data.
7. WHEN an ADMIN user triggers the "Delete Loan" action, THE Borrower_Portfolio_Page SHALL display a confirmation dialog requiring explicit user approval before the deletion request is sent to the server.
8. WHEN all active loans for a borrower are soft-deleted, THE Portfolio_Calculation_Engine SHALL set the borrower's portfolio metrics to zero values (Future Value = 0, total principal = 0, active loan count = 0).

### Requirement 4: Maturity Date Derivation and Common End Date Rule

**User Story:** As a portfolio manager, I want all active loans for a borrower to share a single maturity date derived from the most recently specified end date, so that portfolio projections are consistent and aligned.

#### Acceptance Criteria

1. WHEN a new loan is created or added for a borrower, THE Loan_Management_System SHALL derive the maturity date from the end date entered by the user (calculated as `start_date + loan_term_months`).
2. WHEN a new loan is added with a maturity date that differs from the existing Common_Maturity_Date for the borrower, THE Loan_Management_System SHALL update the Common_Maturity_Date to the new loan's maturity date.
3. WHEN the Common_Maturity_Date is updated, THE Loan_Management_System SHALL update the `maturity_date` field on all other active (non-deleted) loans for the same borrower to match the new Common_Maturity_Date.
4. THE Loan_Management_System SHALL maintain exactly one effective Common_Maturity_Date per borrower at any point in time.
5. WHEN a loan is deleted and the deleted loan's maturity date was the Common_Maturity_Date, THE Loan_Management_System SHALL recalculate the Common_Maturity_Date as the maturity date of the most recently created remaining active loan for that borrower.
6. WHEN all active loans for a borrower are deleted, THE Loan_Management_System SHALL clear the Common_Maturity_Date for that borrower (set to NULL).
7. WHEN a new loan is created for a borrower with no existing active loans, THE Loan_Management_System SHALL set the Common_Maturity_Date to the new loan's maturity date.

### Requirement 5: Daily Pro-Rata Compounded Interest Calculation

**User Story:** As a portfolio manager, I want the system to calculate interest on a daily pro-rata compounded basis using the exact number of days between transactions, so that portfolio valuations are precise and auditable.

#### Acceptance Criteria

1. THE Portfolio_Calculation_Engine SHALL calculate interest using the Daily_Rate formula: `daily_rate = annual_interest_rate / 36500`, where the annual_interest_rate is expressed as a percentage value with up to 4 decimal places of precision (e.g., 5.0 means 5%).
2. THE Portfolio_Calculation_Engine SHALL compute accrued interest for each Accrual_Period as: `accrued_interest = outstanding_principal × daily_rate × number_of_days_in_period`, rounding the result to 2 decimal places using ROUND_HALF_UP.
3. WHEN an Accrual_Period ends (triggered by a borrower transaction: loan disbursement, repayment, adjustment, loan deletion, or a portfolio valuation report date), THE Portfolio_Calculation_Engine SHALL capitalize accrued interest by adding the accrued amount to the outstanding principal.
4. WHEN a new loan disbursement occurs after capitalization, THE Portfolio_Calculation_Engine SHALL add the disbursement amount to the post-capitalization principal balance before computing subsequent interest.
5. THE Portfolio_Calculation_Engine SHALL use the latest capitalized principal as the base for all subsequent interest calculations.
6. THE Portfolio_Calculation_Engine SHALL count the number of days in each Accrual_Period as the difference between the period end date (exclusive) and the period start date (inclusive), ensuring every calendar day between consecutive transactions is counted exactly once with no gaps or overlaps.
7. THE Loan_Management_System SHALL persist a complete Accrual_Ledger recording each accrual period with: period start date, period end date, opening principal, daily rate applied, days in period, accrued interest, capitalized amount, and closing principal.
8. THE Portfolio_Calculation_Engine SHALL use the daily pro-rata compounded model for computing all portfolio-level metrics: Future Value, Outstanding Principal, Accrued Interest, Maturity Value, and Portfolio Summary totals.
9. FOR ALL valid Accrual_Ledger entries, parsing then printing then parsing the ledger SHALL produce an equivalent set of records (round-trip property for ledger serialization), where equivalence means all numeric fields match to 2 decimal places and all date fields are identical.
10. IF two or more borrower transactions occur on the same date, THEN THE Portfolio_Calculation_Engine SHALL process them in chronological order of recording, treating each transaction as a separate Accrual_Period boundary with zero days accrued and zero accrued interest for intervening periods.
11. IF a repayment amount exceeds the current outstanding principal plus accrued interest, THEN THE Portfolio_Calculation_Engine SHALL reject the transaction and return an error indicating the maximum allowable repayment amount.
12. WHEN computing portfolio-level metrics for a specific valuation date, THE Portfolio_Calculation_Engine SHALL use that valuation date as the Accrual_Period end boundary and include all accrued but uncapitalized interest up to and including the day before the valuation date in the reported totals.

### Requirement 6: Portfolio-Level Monthly Projection and Maturity Report

**User Story:** As a portfolio manager, I want to view a monthly projection report for each borrower portfolio from the first loan date through maturity, so that I can track portfolio growth and forecast maturity values.

#### Acceptance Criteria

1. WHILE a user has the PORTFOLIO_MANAGER role, THE Borrower_Portfolio_Page SHALL display a "View Monthly Report" action button.
2. WHEN the "View Monthly Report" action is triggered, THE Loan_Management_System SHALL generate a month-wise portfolio statement from the first day of the month containing the borrower's earliest loan start_date through the last day of the month containing the Common_Maturity_Date, with each row representing one calendar month.
3. THE Monthly_Projection_Report SHALL include the following columns for each monthly row: Month/Year, Opening Balance, Principal Added, Principal Removed/Repaid, Interest Accrued, Interest Capitalized, Closing Balance, Projected Future Value, and Portfolio Maturity Date.
4. THE Monthly_Projection_Report SHALL compute Opening Balance as the previous month's Closing Balance; for the first row, Opening Balance SHALL be zero.
5. THE Monthly_Projection_Report SHALL compute Closing Balance as: Opening Balance + Principal Added − Principal Removed/Repaid + Interest Capitalized.
6. THE Monthly_Projection_Report SHALL compute Projected Future Value for each row as the projected closing balance at the Common_Maturity_Date, calculated by compounding the current row's Closing Balance forward using the daily pro-rata interest model defined in Requirement 5 over the remaining days from the row's month-end to the Common_Maturity_Date.
7. FOR historical periods (months ending on or before the current date), THE Monthly_Projection_Report SHALL use actual recorded borrower transactions from the Accrual_Ledger, aggregating all accrual periods that fall within each calendar month.
8. FOR future periods (months starting after the current date), THE Monthly_Projection_Report SHALL project portfolio growth by applying the borrower's current effective annual interest rate using the daily pro-rata compounded model, assuming no additional contributions, disbursements, repayments, or adjustments beyond those already recorded.
9. IF the current month contains both historical and future days, THEN THE Monthly_Projection_Report SHALL use actual Accrual_Ledger data through today and project the remaining days of the month using the daily pro-rata compounded model.
10. THE Borrower_Portfolio_Page SHALL provide "Export to Excel" and "Export to PDF" actions for the Monthly_Projection_Report.
11. WHEN "Export to Excel" is triggered, THE Loan_Management_System SHALL generate a downloadable `.xlsx` file containing the full monthly projection data with all columns specified in criterion 3.
12. WHEN "Export to PDF" is triggered, THE Loan_Management_System SHALL generate a downloadable PDF document containing the full monthly projection data with all columns specified in criterion 3.
13. IF a user without the PORTFOLIO_MANAGER role attempts to access the Monthly_Projection_Report, THEN THE Loan_Management_System SHALL deny access and return HTTP 403.
14. IF the borrower has no active (non-deleted) loans, THEN THE Loan_Management_System SHALL not generate the report and SHALL display a message indicating that no active loans exist for the borrower.
