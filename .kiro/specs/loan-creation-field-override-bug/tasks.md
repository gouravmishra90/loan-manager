# Tasks

## Task 1 - Write bug condition exploration property test [bugfix-exploration]

### Sub-tasks:
- [x] 1.1 Create property-based test at `test/test_prop_loan_creation_end_date_bug.py`
- [x] 1.2 The test should use hypothesis to generate random `start_date` and `end_date` pairs where `end_date > start_date` and the dates do NOT align to exact month boundaries
- [x] 1.3 The property: for any valid `(start_date, end_date)` pair, compute `loan_term_months` using the same integer month arithmetic as the frontend (`(end_year - start_year) * 12 + (end_month - start_month)`), then call `create_loan()` with those values, and assert that the resulting loan's `maturity_date == end_date`
- [x] 1.4 This test is EXPECTED TO FAIL on unfixed code (proving the bug: `maturity_date` gets recomputed as `start_date + relativedelta(months=loan_term_months)` rather than preserving the user's exact `end_date`)

## Task 2 - Fix backend to accept and use end_date field

### Sub-tasks:
- [x] 2.1 Add `end_date: Optional[date] = None` to `CreateLoanDTO` in `backend/business_logic/loan_service.py` (after `interest_rate_frequency`)
- [x] 2.2 Add `end_date: Optional[date] = None` to `CreateLoanRequest` in `backend/api_server/loan_routes.py` (after `start_date`)
- [x] 2.3 Pass `end_date=body.end_date` from the route handler to the DTO in the `create_loan` endpoint
- [x] 2.4 In `create_loan()` function in `loan_service.py`, change the maturity date derivation: if `payload.end_date` is provided, use it directly as `maturity_date`; otherwise fall back to `start_date + relativedelta(months=loan_term_months)`

## Task 3 - Fix frontend to send end_date in create loan payload

### Sub-tasks:
- [x] 3.1 In `src/js/ui_components/loan_form.js`, in `attachCreateFormHandler`, add `end_date: formData.end_date` to the payload object (alongside `start_date`)

## Task 4 - Fix borrower selector to clear auto-populated fields on tab switch

### Sub-tasks:
- [x] 4.1 In `src/js/ui_components/borrower_selector.js`, add `interestRateManuallyEdited` and `interestFreqManuallyEdited` boolean flags (initialized to `false`) inside the `createBorrowerSelector` function closure
- [x] 4.2 After the container HTML is built, attach `input` listener on `#interest_rate` to set `interestRateManuallyEdited = true` and `change` listener on `#interest_rate_frequency` to set `interestFreqManuallyEdited = true` (using `setTimeout` to defer until form DOM is available)
- [x] 4.3 In `populateExistingBorrower`, reset both flags to `false` before fetching the latest rate
- [x] 4.4 In the tab-switch click handler, when `targetTab === 'new'`: clear `#interest_rate` value to empty (if not manually edited) and reset `#interest_rate_frequency` to `"ANNUAL"` (if not manually edited)
- [x] 4.5 In `fetchAndPopulateLatestRate`, add a guard at the top: check that the "Existing Borrower" tab is still active (`activeTab.dataset.tab === 'existing'`); if not, return early without writing to fields

## Task 5 - Verify the fix with property-based and regression tests [verification]

### Sub-tasks:
- [x] 5.1 Run the exploration test from Task 1 (`test/test_prop_loan_creation_end_date_bug.py`) — it should now PASS (maturity_date matches the user's exact end_date)
- [x] 5.2 Write a regression test in the same file confirming backward compatibility: when `end_date` is NOT provided in the DTO, the backend still computes `maturity_date` from `start_date + relativedelta(months=loan_term_months)`
- [x] 5.3 Ensure existing test suite still passes (`pytest test/` with no new failures)
