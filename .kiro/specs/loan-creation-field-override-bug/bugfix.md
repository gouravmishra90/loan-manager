# Bugfix Requirements Document

## Introduction

When creating a new loan for a new borrower on the Dashboard page, two fields are incorrectly overridden:

1. **Interest rate defaults to 6.5%** — If the user previously selected an existing borrower (which triggers `fetchAndPopulateLatestRate`), switching to the "New Borrower" tab does not clear the auto-populated interest rate and frequency values from the shared loan form fields. The stale values persist and override whatever the user enters.

2. **End date resets automatically** — The frontend computes `loan_term_months` from the user's start and end dates using integer month arithmetic, then sends only `start_date` and `loan_term_months` to the backend. The backend re-derives the maturity date via `start_date + relativedelta(months=loan_term_months)`, which loses the user's exact end date (e.g., start=2024-01-15, end=2024-07-20 becomes maturity=2024-07-15).

Both issues result in the created loan record not reflecting the values the user actually entered in the form.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a user selects an existing borrower on the "Existing Borrower" tab (triggering `fetchAndPopulateLatestRate`) and then switches to the "New Borrower" tab THEN the system retains the auto-populated interest rate (e.g., 6.5%) in the shared `#interest_rate` field, overriding whatever value the user intended to enter

1.2 WHEN a user selects an existing borrower on the "Existing Borrower" tab (triggering `fetchAndPopulateLatestRate`) and then switches to the "New Borrower" tab THEN the system retains the auto-populated `interest_rate_frequency` value in the shared `#interest_rate_frequency` select, overriding the user's intended selection

1.3 WHEN a user enters a start date and end date that do not align to exact month boundaries (e.g., start=2024-01-15, end=2024-07-20) THEN the system computes `loan_term_months = 6` and the backend derives maturity_date as 2024-07-15 instead of the user's intended 2024-07-20

1.4 WHEN a user creates a loan with any start date and end date THEN the system does not send the `end_date` field to the backend, causing all maturity dates to be re-derived from month arithmetic rather than using the user's exact input

### Expected Behavior (Correct)

2.1 WHEN a user switches from the "Existing Borrower" tab to the "New Borrower" tab THEN the system SHALL clear the `#interest_rate` field to empty so the user can enter their own rate

2.2 WHEN a user switches from the "Existing Borrower" tab to the "New Borrower" tab THEN the system SHALL clear the `#interest_rate_frequency` field to its default state so the user can select their own frequency

2.3 WHEN a user enters a start date and end date in the loan creation form THEN the system SHALL preserve the user's exact end date as the loan's maturity date without re-deriving it from month arithmetic

2.4 WHEN a user submits the loan creation form THEN the system SHALL send the `end_date` field directly in the API payload and the backend SHALL use it as the maturity date

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a user selects an existing borrower and remains on the "Existing Borrower" tab THEN the system SHALL CONTINUE TO auto-populate the interest rate and frequency from the borrower's latest loan

3.2 WHEN a user creates a loan using the "Existing Borrower" tab with the auto-populated rate THEN the system SHALL CONTINUE TO submit the auto-populated interest rate correctly

3.3 WHEN a user manually edits the interest rate field after it has been auto-populated (while staying on the Existing Borrower tab) THEN the system SHALL CONTINUE TO submit the manually edited value

3.4 WHEN a user creates a loan where the start date and end date happen to align to exact month boundaries (e.g., start=2024-01-01, end=2024-07-01) THEN the system SHALL CONTINUE TO produce the same maturity date as before

3.5 WHEN a user edits an existing loan THEN the system SHALL CONTINUE TO compute loan_term_months from the start and end dates for the edit payload (edit flow is unaffected)

3.6 WHEN a user creates a loan with all valid fields on the "New Borrower" tab without having previously visited the "Existing Borrower" tab THEN the system SHALL CONTINUE TO create the loan with user-entered values as before
