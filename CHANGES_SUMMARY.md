# Total Investment Field Implementation - Change Summary

## Overview
Introduced a new **Total Investment** field on the Dashboard Page, displayed to the left of the Portfolio Value field. This field shows the sum of total principal of all borrowers managed by a Portfolio Manager, or all borrowers in the system for ADMIN users.

## Changes Made

### 1. Backend - Report Service (`backend/business_logic/report_service.py`)

**Modified PortfolioStats dataclass:**
- Added new field: `total_investment: float`
- This field is positioned after `total_portfolio_value` in the dataclass

**Modified portfolio_stats() function:**
- Added calculation logic to compute `total_investment`
- For ADMIN users: sums total principal of ALL borrowers in the system
- For PORTFOLIO_MANAGER users: sums total principal of only their managed borrowers
- Uses a SQL query that:
  - Sums the principal amounts from all non-deleted loans for each borrower
  - Respects the `managed_by` filter for PORTFOLIO_MANAGER role
  - Returns 0 if no borrowers or loans exist

**SQL Query Logic:**
```sql
SELECT COALESCE(SUM(
    COALESCE((SELECT SUM(l.principal) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE), 0)
), 0) AS total_investment
FROM borrowers b
[WHERE managed_by = :user_id]  -- Only for PORTFOLIO_MANAGER
```

### 2. Backend - Report Routes (`backend/api_server/report_routes.py`)

**Modified get_portfolio_stats() endpoint:**
- Updated response to include `total_investment` field
- The `/api/v1/reports/portfolio` endpoint now returns:
  - `total_portfolio_value`
  - `total_investment` (NEW)
  - `average_interest_rate`
  - `active_loan_count`
  - `delinquent_loan_count`
  - `total_payments_this_period`
  - `total_loan_count`

### 3. Frontend - Dashboard Component (`src/js/ui_components/dashboard.js`)

**Modified fetchStats() function:**
- Updated HTML rendering to display 4 stat cards instead of 3
- Total Investment card is displayed first (left), followed by Portfolio Value
- Uses existing `formatCurrency()` formatter for consistent INR formatting

**Layout Changes:**
- Changed grid layout from `grid-3` to `grid-4` (already supported by CSS)
- New card order: Total Investment → Portfolio Value → Active Loans → Delinquent

## Data Flow

### For ADMIN User:
1. Dashboard calls `/api/v1/reports/portfolio`
2. Backend calculates `total_investment` as SUM of all borrowers' principals
3. Frontend displays both Total Investment and Portfolio Value

### For PORTFOLIO_MANAGER User:
1. Dashboard calls `/api/v1/reports/portfolio`
2. Backend calculates `total_investment` as SUM of their managed borrowers' principals
3. Frontend displays their scoped Total Investment and Portfolio Value

## Key Differences: Total Investment vs Portfolio Value

- **Total Investment**: Sum of all outstanding principals (actual amounts lent)
- **Portfolio Value**: Current projected value of the portfolio, accounting for:
  - Accrued interest
  - Portfolio payments received
  - Time decay/daily compounding
  - Portfolio-level overrides

## Verification

✓ Database test confirms:
- Total Investment for ADMIN: Correctly sums all borrowers
- Total Investment for PORTFOLIO_MANAGER: Correctly filters by managed_by
- Calculation verified with real data (e.g., Diwakar Mishra: $2,000)

✓ Code diagnostics: No syntax or compilation errors

## Files Modified
1. `backend/business_logic/report_service.py` - Backend calculation logic
2. `backend/api_server/report_routes.py` - API endpoint response
3. `src/js/ui_components/dashboard.js` - Frontend display

## Backward Compatibility
- New field is added to the existing response
- Existing clients will receive the new field without breaking
- Dashboard automatically refreshes to show new metric
