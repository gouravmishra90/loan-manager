# Design: Loan Creation Field Override Bug

## Overview

This design addresses two bugs in the loan creation flow:

1. **Interest rate/frequency override on tab switch** — When a user selects an existing borrower (auto-populating rate fields), then switches to the "New Borrower" tab, the stale auto-populated values persist in the shared form fields.
2. **End date lost during loan creation** — The frontend sends only `start_date` + `loan_term_months`; the backend re-derives `maturity_date` via month arithmetic, which can differ from the user's exact end date input.

Both bugs cause the created loan record to not reflect what the user actually entered.

## Components Affected

| File | Change Summary |
|------|----------------|
| `src/js/ui_components/borrower_selector.js` | Clear interest rate/frequency on tab switch to "New Borrower"; guard auto-populate to only write when "Existing Borrower" tab is active; track manual edits |
| `src/js/ui_components/loan_form.js` | Include `end_date` in the create loan API payload |
| `backend/api_server/loan_routes.py` | Add optional `end_date` field to `CreateLoanRequest`; pass it through to `CreateLoanDTO` |
| `backend/business_logic/loan_service.py` | Add optional `end_date` field to `CreateLoanDTO`; use it as `maturity_date` when provided |

## Detailed Design

### Bug 1: Interest Rate and Frequency Override on Tab Switch

**File:** `src/js/ui_components/borrower_selector.js`

#### 1a. Clear fields when switching to "New Borrower" tab

In the tab-switching event handler (the `click` listener on `.borrower-selector__tab` elements), add logic that fires when `targetTab === 'new'`:

```javascript
tab.addEventListener('click', () => {
    const targetTab = tab.dataset.tab;
    tabs.forEach(t => t.classList.remove('borrower-selector__tab--active'));
    panels.forEach(p => p.classList.remove('borrower-selector__panel--active'));
    tab.classList.add('borrower-selector__tab--active');
    container.querySelector(`[data-panel="${targetTab}"]`).classList.add('borrower-selector__panel--active');

    // ── Bug fix: clear auto-populated loan detail fields when switching to New Borrower ──
    if (targetTab === 'new') {
        if (!interestRateManuallyEdited) {
            const rateField = document.querySelector('#interest_rate');
            if (rateField) rateField.value = '';
        }
        if (!interestFreqManuallyEdited) {
            const freqField = document.querySelector('#interest_rate_frequency');
            if (freqField) freqField.value = 'ANNUAL';
        }
    }
});
```

#### 1b. Guard auto-populate to only write when "Existing Borrower" tab is active

In `fetchAndPopulateLatestRate`, before writing to `#interest_rate` and `#interest_rate_frequency`, check that the "Existing Borrower" tab is still the active tab:

```javascript
async function fetchAndPopulateLatestRate(borrowerId) {
    try {
        const { data, error } = await getLatestRate(borrowerId);
        if (error || !data) return;

        // Only auto-populate if the Existing Borrower tab is still active
        const activeTab = container.querySelector('.borrower-selector__tab--active');
        if (!activeTab || activeTab.dataset.tab !== 'existing') return;

        if (data.interest_rate != null) {
            const rateField = document.querySelector('#interest_rate');
            if (rateField) {
                rateField.value = data.interest_rate;
                rateField.removeAttribute('readonly');
            }
            // ... existing rate display update ...
        }

        if (data.interest_rate_frequency) {
            const freqField = document.querySelector('#interest_rate_frequency');
            if (freqField) {
                freqField.value = data.interest_rate_frequency;
                freqField.removeAttribute('disabled');
            }
        }
    } catch (err) {
        console.warn('Failed to fetch latest rate for borrower:', err);
    }
}
```

#### 1c. Track manual edits to avoid clearing user input

Add two boolean flags at the top of `createBorrowerSelector`, scoped inside the function closure:

```javascript
let interestRateManuallyEdited = false;
let interestFreqManuallyEdited = false;
```

After the form is built (after `container.innerHTML = ...`), attach `input`/`change` listeners to the main form fields from within the component setup. These listeners set the flags to `true` on user interaction:

```javascript
// Defer attachment until next tick so the form DOM is available
setTimeout(() => {
    const rateField = document.querySelector('#interest_rate');
    if (rateField) {
        rateField.addEventListener('input', () => { interestRateManuallyEdited = true; });
    }
    const freqField = document.querySelector('#interest_rate_frequency');
    if (freqField) {
        freqField.addEventListener('change', () => { interestFreqManuallyEdited = true; });
    }
}, 0);
```

When a new existing borrower is selected (inside `populateExistingBorrower`), reset these flags so auto-populate can operate normally:

```javascript
async function populateExistingBorrower(borrower) {
    interestRateManuallyEdited = false;
    interestFreqManuallyEdited = false;
    // ... rest of existing logic ...
}
```

---

### Bug 2: End Date Lost During Loan Creation

#### 2a. Frontend: Include `end_date` in payload

**File:** `src/js/ui_components/loan_form.js`

In `attachCreateFormHandler`, after computing `loan_term_months`, add the user's raw `end_date` to the payload:

```javascript
// Build payload
const payload = {
    borrower_name: borrowerData.borrower_name,
    principal: parseFloat(formData.principal),
    interest_rate: parseFloat(formData.interest_rate),
    interest_rate_frequency: formData.interest_rate_frequency,
    loan_term_months: Math.max(termMonths, 1),
    start_date: formData.start_date,
    end_date: formData.end_date,  // ← NEW: send exact end date
};
```

#### 2b. Backend route: Accept `end_date`

**File:** `backend/api_server/loan_routes.py`

Add the field to `CreateLoanRequest`:

```python
class CreateLoanRequest(BaseModel):
    borrower_name: str
    principal: Decimal
    interest_rate: Decimal
    loan_term_months: int
    start_date: date
    end_date: Optional[date] = None          # ← NEW
    borrower_id: Optional[int] = None
    interest_rate_frequency: str = "ANNUAL"
    borrower_email: Optional[str] = None
    borrower_phone: Optional[str] = None
    borrower_address: Optional[str] = None
    notes: Optional[str] = None
```

Pass it through when constructing the DTO:

```python
dto = CreateLoanDTO(
    borrower_name=body.borrower_name,
    principal=body.principal,
    interest_rate=body.interest_rate,
    loan_term_months=body.loan_term_months,
    start_date=body.start_date,
    end_date=body.end_date,              # ← NEW
    borrower_id=body.borrower_id,
    interest_rate_frequency=body.interest_rate_frequency,
    borrower_email=body.borrower_email,
    borrower_phone=body.borrower_phone,
    borrower_address=body.borrower_address,
    notes=body.notes,
)
```

#### 2c. Backend service: Use `end_date` as `maturity_date`

**File:** `backend/business_logic/loan_service.py`

Add the field to `CreateLoanDTO`:

```python
@dataclass
class CreateLoanDTO:
    """Fields required to create a new loan."""
    borrower_name: str
    principal: Decimal
    interest_rate: Decimal
    loan_term_months: int
    start_date: date
    borrower_id: Optional[int] = None
    interest_rate_frequency: str = "ANNUAL"
    end_date: Optional[date] = None          # ← NEW
    borrower_email: Optional[str] = None
    borrower_phone: Optional[str] = None
    borrower_address: Optional[str] = None
    notes: Optional[str] = None
```

In `create_loan`, change the maturity date derivation:

```python
# ── Derived fields ────────────────────────────────────────────────────────
if payload.end_date is not None:
    maturity_date: date = payload.end_date
else:
    maturity_date: date = payload.start_date + relativedelta(months=payload.loan_term_months)
```

This preserves backward compatibility — if `end_date` is not provided (e.g., from older clients or the edit flow), the existing month arithmetic still applies.

## Validation

### Test Scenarios for Bug 1

| # | Scenario | Expected Result |
|---|----------|-----------------|
| T1 | Select existing borrower → verify rate auto-populates → switch to "New Borrower" tab | `#interest_rate` is cleared to empty; `#interest_rate_frequency` resets to "ANNUAL" |
| T2 | Select existing borrower → manually type a rate → switch to "New Borrower" tab | `#interest_rate` retains the manually-entered value (manual edit flag prevents clearing) |
| T3 | Go directly to "New Borrower" tab without visiting "Existing Borrower" | Fields remain empty/default — no side effects |
| T4 | Select existing borrower → stay on "Existing Borrower" tab → submit | Auto-populated rate submits correctly (regression check) |
| T5 | Select borrower A → switch to "New Borrower" → switch back to "Existing" → select borrower B | Rate re-populates from borrower B's latest loan; manual edit flags are reset |

### Test Scenarios for Bug 2

| # | Scenario | Expected Result |
|---|----------|-----------------|
| T6 | Create loan with start=2024-01-15, end=2024-07-20 | Loan record has `maturity_date = 2024-07-20` (exact user input preserved) |
| T7 | Create loan with start=2024-01-01, end=2024-07-01 (month-aligned) | Loan record has `maturity_date = 2024-07-01` (same result as before) |
| T8 | API call without `end_date` field (backward compat) | Backend falls back to `start_date + relativedelta(months=loan_term_months)` |
| T9 | Edit an existing loan's end date | Edit flow continues to use `loan_term_months` computation (unchanged behavior) |
