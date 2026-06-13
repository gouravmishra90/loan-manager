# Requirements Document

## Introduction

Transform the existing loan-centric calculator into a Portfolio-Centric Lending Platform. Under this model, the Borrower Portfolio becomes the primary financial entity. Individual loans are demoted to Portfolio Events that affect the portfolio's principal balance. All financial calculations (interest accrual, amortization, future value) are performed exclusively at the portfolio level using a daily pro-rata compounded interest model. The system starts fresh with no historical data migration.

## Glossary

- **Portfolio**: The single financial entity representing a borrower's aggregate lending position. Each borrower has exactly one Portfolio identified by a unique Portfolio ID.
- **Portfolio_Engine**: The calculation module responsible for interest accrual, capitalization, amortization schedule generation, future value projection, and monthly reporting at the portfolio level.
- **Portfolio_Event**: A recorded action that changes the Portfolio's principal balance. Types include: New Loan Disbursement, Loan Removal, Repayment, Principal Adjustment, and Interest Capitalization.
- **Amortization_Schedule**: The portfolio-level payment projection table using a hybrid frequency of monthly periods plus event-driven entries.
- **Accrual_Period**: A time interval between two consecutive Portfolio Events during which interest accrues daily on the opening principal.
- **Dashboard**: The primary UI view displaying borrower portfolios, their statuses, and aggregate metrics.
- **Monthly_Projection_Report**: A month-by-month tabular report showing historical actuals and forward projections from portfolio inception through maturity.
- **PORTFOLIO_MANAGER**: A system role authorized to manage portfolios, edit metadata, and access reports.
- **ADMIN**: A system role with elevated privileges including loan removal.
- **Capitalization**: The process of adding accrued interest to the outstanding principal at the end of each Accrual Period.
- **Daily_Rate**: The interest rate per day, computed as annual_rate_percentage / 36500.
- **Future_Value**: The projected portfolio balance at maturity using daily compounding from the current date.
- **Maturity_Date**: The Portfolio End Date representing when the portfolio tenure concludes.
- **Portfolio_ID**: The unique user-facing identifier for a Portfolio, following the format 'PUI' + 5-digit sequential number (e.g., PUI10001).
- **Loan_Event_ID**: The unique user-facing identifier for a Loan Event (Portfolio Event of type Loan), following the format 'LI' + 4-digit sequential number (e.g., LI1001).
- **Current_Value**: The dynamically computed present-day value of a Portfolio, defined as outstanding_principal plus accrued interest from the last event date to today's date. Calculated using the daily pro-rata model and not persisted in storage.

## Requirements

### Requirement 1: Portfolio as Primary Entity

**User Story:** As a Portfolio Manager, I want each borrower to have a single portfolio with unified financial attributes, so that all calculations and reporting are consolidated at the portfolio level.

#### Acceptance Criteria

1. THE Portfolio_Engine SHALL associate exactly one Portfolio with each borrower, identified by a unique Portfolio ID.
2. THE Portfolio_Engine SHALL store a Portfolio-level Interest Rate defaulting to 6.5% annually for each new Portfolio.
3. THE Portfolio_Engine SHALL store a single Portfolio Start Date representing the inception of the borrower's lending relationship.
4. THE Portfolio_Engine SHALL store a single Portfolio End Date (Maturity Date) representing the portfolio tenure conclusion.
5. THE Portfolio_Engine SHALL compute Tenure dynamically as the difference between Portfolio End Date and Portfolio Start Date.
6. THE Portfolio_Engine SHALL perform all financial calculations (interest accrual, amortization, future value) exclusively at the Portfolio level.
7. THE Portfolio_Engine SHALL retain individual loan records solely as Portfolio Events for audit and historical tracking purposes.

### Requirement 2: Portfolio Event Processing

**User Story:** As a Portfolio Manager, I want loans treated as events impacting the portfolio balance, so that the portfolio principal reflects all disbursements, removals, and adjustments.

#### Acceptance Criteria

1. WHEN a New Loan Disbursement event is recorded, THE Portfolio_Engine SHALL add the disbursed amount to the portfolio's outstanding principal.
2. WHEN a Loan Removal event is recorded, THE Portfolio_Engine SHALL subtract the removed loan's principal from the portfolio's outstanding balance.
3. WHEN a Repayment event is recorded, THE Portfolio_Engine SHALL reduce the portfolio's outstanding principal by the repayment amount.
4. WHEN a Principal Adjustment event is recorded, THE Portfolio_Engine SHALL modify the portfolio's outstanding principal by the adjustment amount.
5. WHEN an Interest Capitalization event occurs, THE Portfolio_Engine SHALL add the accrued interest to the portfolio's outstanding principal.
6. WHEN multiple Portfolio Events occur on the same calendar day, THE Portfolio_Engine SHALL process the events in creation timestamp order.
7. THE Portfolio_Engine SHALL support the following Portfolio Event types: New Loan Disbursement, Loan Removal, Repayment, Principal Adjustment, Interest Capitalization, and Portfolio Metadata Changes.

### Requirement 3: Interest Accrual and Capitalization

**User Story:** As a Portfolio Manager, I want interest calculated using a daily pro-rata compounded model with exact day counts between events, so that accrued interest is precise and capitalizes correctly.

#### Acceptance Criteria

1. THE Portfolio_Engine SHALL calculate interest using a Daily Pro-Rata Compounded Lending Model where Daily_Rate equals the annual rate percentage divided by 36500.
2. THE Portfolio_Engine SHALL compute interest using the exact number of days between consecutive Portfolio Events as the accrual period.
3. WHEN a Portfolio Event occurs, THE Portfolio_Engine SHALL execute the following sequence: calculate accrued interest for the elapsed period, capitalize the accrued interest, apply the event adjustment, then recalculate future projections.
4. THE Portfolio_Engine SHALL create a new Accrual Period each time a Portfolio Event is recorded.
5. THE Portfolio_Engine SHALL capitalize accrued interest at the end of each Accrual Period by adding the accrued amount to the outstanding principal.
6. THE Portfolio_Engine SHALL round all monetary calculations to 2 decimal places using ROUND_HALF_UP.
7. THE Portfolio_Engine SHALL compute daily rates to 10 decimal places of precision.

### Requirement 4: Portfolio Metadata Management

**User Story:** As a Portfolio Manager, I want to edit borrower and portfolio metadata fields, so that portfolio records remain accurate and up-to-date.

#### Acceptance Criteria

1. WHILE a user has the PORTFOLIO_MANAGER role, THE Dashboard SHALL permit editing of the following fields: Borrower Name, Email, Phone, Address, Interest Rate, Portfolio Start Date, and Portfolio End Date.
2. WHEN a metadata field is edited, THE Portfolio_Engine SHALL persist the change immediately.
3. WHEN the Interest Rate is edited, THE Portfolio_Engine SHALL regenerate the Amortization Schedule using the updated rate.
4. WHEN the Portfolio Start Date is edited, THE Portfolio_Engine SHALL regenerate the Amortization Schedule using the updated start date.
5. WHEN the Portfolio End Date is edited, THE Portfolio_Engine SHALL regenerate the Amortization Schedule using the updated end date.
6. WHEN the Interest Rate, Portfolio Start Date, or Portfolio End Date is edited, THE Dashboard SHALL automatically refresh the displayed Amortization Schedule without requiring manual page reload.

### Requirement 5: Portfolio-Level Amortization Schedule

**User Story:** As a Portfolio Manager, I want a single amortization schedule at the portfolio level using monthly periods plus event-driven entries, so that the schedule reflects both regular intervals and significant balance changes.

#### Acceptance Criteria

1. THE Portfolio_Engine SHALL generate the Amortization Schedule exclusively at the Portfolio level with no loan-level schedules.
2. THE Portfolio_Engine SHALL use a hybrid frequency consisting of monthly period entries plus additional entries at each date where a Portfolio Event has been recorded.
3. WHEN the Interest Rate changes, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
4. WHEN the Portfolio Start Date changes, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
5. WHEN the Portfolio End Date changes, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
6. WHEN a New Loan Disbursement event is recorded, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
7. WHEN a Loan Removal event is recorded, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
8. WHEN a Principal Adjustment event is recorded, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
9. WHEN a Repayment event is recorded, THE Portfolio_Engine SHALL regenerate the Amortization Schedule.
10. WHEN the Interest Rate, Portfolio Start Date, or Portfolio End Date is changed, THE Dashboard SHALL automatically refresh the displayed Amortization Schedule without requiring manual page reload or any other user intervention.

### Requirement 6: Dashboard Behavior

**User Story:** As a Portfolio Manager, I want the dashboard to reflect accurate portfolio states including removed loans and closed portfolios, so that I have a clear view of all lending positions.

#### Acceptance Criteria

1. WHEN a loan is removed from a portfolio, THE Dashboard SHALL remove the loan from the displayed list immediately.
2. WHEN a loan is removed from a portfolio, THE Portfolio_Engine SHALL recalculate the portfolio's outstanding balance immediately.
3. WHILE a portfolio has a status of Paid Off, Closed, or Matured, THE Dashboard SHALL continue to display the portfolio with the corresponding status label.
4. THE Dashboard SHALL display only active (non-removed) loans within each portfolio's detail view.

### Requirement 7: Monthly Portfolio Projection Report

**User Story:** As a Portfolio Manager, I want a monthly projection report showing historical actuals and forward projections, so that I can track portfolio performance and forecast future values.

#### Acceptance Criteria

1. WHILE a user has the PORTFOLIO_MANAGER role, THE Dashboard SHALL provide access to view the Monthly Projection Report for each portfolio.
2. THE Monthly_Projection_Report SHALL span from the first day of the month containing the Portfolio Start Date through the last day of the month containing the Portfolio End Date.
3. THE Monthly_Projection_Report SHALL include the following fields for each month: Month/Year, Opening Balance, Principal Added, Principal Removed, Interest Accrued, Interest Capitalized, Closing Balance, Future Value, and Maturity Date.
4. WHILE a report month falls on or before the current date, THE Monthly_Projection_Report SHALL use actual Portfolio Event data to compute field values.
5. WHILE a report month falls after the current date, THE Monthly_Projection_Report SHALL project values using daily pro-rata compounding with no additional Portfolio Events assumed.
6. THE Monthly_Projection_Report SHALL support export to Excel (.xlsx) format.
7. THE Monthly_Projection_Report SHALL support export to PDF format.

### Requirement 8: Portfolio Interest Rate Default and Override

**User Story:** As a Portfolio Manager, I want new portfolios to default to 6.5% annual interest while allowing manual adjustment per portfolio, so that I have a sensible starting point with full override capability.

#### Acceptance Criteria

1. WHEN a new Portfolio is created, THE Portfolio_Engine SHALL set the Portfolio Interest Rate to 6.5% annually as the system default.
2. WHILE a user has the PORTFOLIO_MANAGER role, THE Dashboard SHALL allow manual adjustment of each portfolio's Interest Rate.
3. WHEN the Portfolio Interest Rate is manually adjusted, THE Portfolio_Engine SHALL use the updated rate for all subsequent interest calculations and schedule regeneration.

### Requirement 9: Same-Day Event Ordering

**User Story:** As a Portfolio Manager, I want multiple events on the same day processed in a deterministic order, so that the portfolio balance is calculated consistently regardless of when events are entered.

#### Acceptance Criteria

1. WHEN multiple Portfolio Events share the same calendar date, THE Portfolio_Engine SHALL process the events in ascending order of their creation timestamp.
2. WHEN multiple Portfolio Events share the same calendar date, THE Portfolio_Engine SHALL create a separate Accrual Period for each event even when the accrual days equal zero.
3. WHEN a zero-day Accrual Period is created, THE Portfolio_Engine SHALL record zero accrued interest for that period.

### Requirement 10: API Architecture Evolution

**User Story:** As a developer, I want the API to evolve so that the borrowers endpoint serves as the portfolio API and the loans endpoint handles event creation only, so that the system's interfaces align with the portfolio-centric model.

#### Acceptance Criteria

1. THE Dashboard SHALL expose portfolio management operations through the /api/v1/borrowers endpoint family.
2. THE Dashboard SHALL limit the /api/v1/loans endpoint to Portfolio Event creation operations only.
3. THE Dashboard SHALL expose portfolio-level amortization schedule retrieval through the /api/v1/borrowers/{portfolio_id}/amortization endpoint.
4. THE Dashboard SHALL expose Monthly Projection Report retrieval through the /api/v1/borrowers/{portfolio_id}/monthly-projection endpoint.
5. IF a request attempts to use a deprecated loan-level calculation endpoint, THEN THE Dashboard SHALL return an HTTP 410 Gone response with a message directing the caller to the portfolio-level equivalent.

### Requirement 11: Validation Reference Output

**User Story:** As a developer, I want sample portfolio-level amortization schedules generated for validation scenarios, so that calculation correctness can be verified against known outputs.

#### Acceptance Criteria

1. THE Portfolio_Engine SHALL generate a sample amortization schedule demonstrating a single-loan portfolio scenario.
2. THE Portfolio_Engine SHALL generate a sample amortization schedule demonstrating a multi-loan portfolio scenario with staggered disbursements.
3. THE Portfolio_Engine SHALL generate a sample amortization schedule demonstrating a loan removal mid-term scenario.
4. THE Portfolio_Engine SHALL save each sample schedule as an Excel (.xlsx) file in the test/interim/ directory.
5. THE Portfolio_Engine SHALL include event-driven entries in sample schedules wherever a Portfolio Event alters the balance within a monthly period.

### Requirement 12: Unique ID Nomenclature

**User Story:** As a Portfolio Manager, I want portfolios and loan events to have clearly formatted unique identifiers, so that I can easily reference and distinguish them in the interface and reports.

#### Acceptance Criteria

1. WHEN a new Portfolio is created, THE Portfolio_Engine SHALL auto-generate a unique Portfolio ID following the nomenclature 'PUI' followed by a 5-digit number starting at 10001 and incrementing sequentially (e.g., PUI10001, PUI10002, PUI10003).
2. WHEN a new Portfolio Event of type Loan is recorded, THE Portfolio_Engine SHALL auto-generate a unique Loan Event ID following the nomenclature 'LI' followed by a 4-digit number starting at 1001 and incrementing sequentially (e.g., LI1001, LI1002, LI1003).
3. THE Dashboard SHALL display the Portfolio ID (PUI#####) as the user-facing identifier for portfolios in all views and reports.
4. THE Dashboard SHALL display the Loan Event ID (LI####) as the user-facing identifier for loan events in all views and reports.
5. THE Portfolio_Engine SHALL ensure each generated Portfolio ID is unique across all portfolios in the system.
6. THE Portfolio_Engine SHALL ensure each generated Loan Event ID is unique across all loan events in the system.

### Requirement 13: Current Value

**User Story:** As a Portfolio Manager, I want to see the current value of each portfolio reflecting today's outstanding principal plus accrued interest, so that I have an accurate real-time view of portfolio positions on the dashboard and portfolio detail pages.

#### Acceptance Criteria

1. THE Portfolio_Engine SHALL compute Current_Value as outstanding_principal plus accrued interest from the last event date to today's date, using the formula: principal × daily_rate × days_since_last_event + outstanding_principal.
2. THE Portfolio_Engine SHALL calculate Current_Value using the daily pro-rata model where daily_rate equals the annual rate percentage divided by 36500.
3. THE Portfolio_Engine SHALL compute Current_Value dynamically on each request without persisting the calculated value in storage.
4. THE Dashboard SHALL display the Current_Value for the portfolio on the Portfolio detail page.
5. THE Dashboard SHALL display the Current_Value for each individual portfolio record in the dashboard listing.
6. THE Dashboard SHALL display the sum of all portfolio Current_Values as an aggregate metric on the dashboard page.
7. WHEN a page is loaded, THE Portfolio_Engine SHALL recalculate Current_Value in real-time to reflect the most up-to-date accrued interest.
