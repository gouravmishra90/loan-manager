---
title: "Borrower Portfolio Enhancement - Tasks"
description: "Implementation tasks for borrower portfolio model"
created_at: 2026-06-07
---

# Borrower Portfolio Enhancement - Tasks

## Phase 1: Database & Backend Foundation

### Task 1.1: Create Borrowers Table & Migration
- [ ] Create `backend/data_access/borrower_repo.py` with SQLAlchemy models
- [ ] Update `schema.sql` to add borrowers table definition
- [ ] Add columns to loans table: `borrower_id` (FK), `interest_rate_frequency`
- [ ] Create migration script: `backend/data_access/migrate_borrowers.py`
  - For each existing loan, create borrower record with denormalized data
  - Update loans with new borrower_id references
- [ ] Verify: Run migration on test database, confirm all loans linked to borrowers
- **Estimated effort**: 2-3 hours

### Task 1.2: Implement Borrower Data Access Layer
- [ ] Create `BorrowerRepo` class in `borrower_repo.py` with functions:
  - `create(session, data: dict) -> Borrower`
  - `get_by_id(session, borrower_id: int) -> Optional[Borrower]`
  - `list_all(session, page=1, page_size=25) -> PagedResult`
  - `search(session, query: str) -> List[Borrower]`
  - `update(session, borrower_id: int, data: dict) -> Borrower`
- [ ] Add database tests
- **Estimated effort**: 2 hours

### Task 1.3: Implement Borrower Service Layer
- [ ] Create `backend/business_logic/borrower_service.py` with functions:
  - `create_new_borrower(session, payload) -> Borrower`
  - `select_or_create_borrower(session, borrower_id: int | None, new_data: dict) -> Borrower`
  - `calculate_portfolio_stats(session, borrower_id: int) -> dict`
  - `calculate_future_value(principal, annual_rate, frequency, term_months) -> Decimal`
  - `update_portfolio_summary(session, borrower_id: int) -> void`
- [ ] Add unit tests for FV calculation (test multiple frequencies, terms)
- [ ] Test edge cases: zero principal, high rates, long terms
- **Estimated effort**: 2.5 hours

### Task 1.4: Modify Loan Service for Borrower Integration
- [ ] Update `CreateLoanDTO` to include `borrower_id` and `interest_rate_frequency`
- [ ] Update `EditLoanDTO` to allow `loan_term_months` editing
- [ ] Modify `loan_service.create_loan()`:
  - Accept borrower_id OR borrower data (for new borrower)
  - Call `borrower_service.select_or_create_borrower()`
  - Update borrower portfolio summary after creation
- [ ] Modify `loan_service.edit_loan()`:
  - Allow `loan_term_months` edit for PORTFOLIO_MANAGER role (if loan not Active)
- [ ] Add integration tests
- **Estimated effort**: 2 hours

### Task 1.5: Create User Management Service
- [ ] Create `backend/business_logic/user_service.py` with functions:
  - `create_user(session, username, email, password, role) -> User`
  - `list_users(session) -> List[User]`
  - `update_user_role(session, user_id, role) -> User`
- [ ] Add auth checks (admin only for all operations)
- [ ] Add tests for permission enforcement
- **Estimated effort**: 1.5 hours

### Task 1.6: Add API Routes for Borrowers
- [ ] Create `backend/api_server/borrower_routes.py` with endpoints:
  - `GET /api/v1/borrowers` - List with pagination
  - `GET /api/v1/borrowers/{id}` - Get portfolio details
  - `GET /api/v1/borrowers/search?q=...` - Search (autocomplete)
  - `POST /api/v1/borrowers` - Create (portfolio manager)
- [ ] Add Pydantic request/response models
- [ ] Mount router in `app.py`
- [ ] Add integration tests
- **Estimated effort**: 2 hours

### Task 1.7: Add API Routes for User Management
- [ ] Create `backend/api_server/users_routes.py` with endpoints:
  - `POST /api/v1/users` - Create user (admin only)
  - `GET /api/v1/users` - List users (admin only)
  - `PUT /api/v1/users/{id}/role` - Update role (admin only)
- [ ] Add Pydantic models for requests
- [ ] Implement `@require_admin` decorator checks
- [ ] Mount router in `app.py`
- [ ] Add tests
- **Estimated effort**: 1.5 hours

### Task 1.8: Update Loan Routes for Borrower Support
- [ ] Modify `POST /api/v1/loans` request model to accept `borrower_id` or borrower data
- [ ] Update response to include new fields
- [ ] Test backward compatibility (existing loan creation still works)
- [ ] Add tests for both borrower selection and new borrower creation
- **Estimated effort**: 1.5 hours

---

## Phase 2: Frontend State & API Client

### Task 2.1: Create Borrower State Management
- [ ] Create `src/js/state_management/borrower_state.js` with:
  - State schema: borrowers list, selected borrower, portfolio stats, loading, error
  - Getter: `getBorrowerState()`
  - Setter: `setBorrowers(borrowers, pagination)`
  - Subscriber: `subscribeBorrower(callback) -> unsubscribe`
  - Action: `setSelectedBorrower(borrower_id)`
- [ ] Follow same patterns as existing loan_state.js
- [ ] Add localStorage persistence
- **Estimated effort**: 1 hour

### Task 2.2: Create Borrower API Client
- [ ] Create `src/js/api_client/borrowers.js` with functions:
  - `listBorrowers(params) -> {data, error}`
  - `getBorrower(id) -> {data, error}`
  - `searchBorrowers(query) -> {data, error}`
  - `createBorrower(data) -> {data, error}`
- [ ] Handle errors and timeouts
- [ ] Test with backend endpoints
- **Estimated effort**: 1 hour

### Task 2.3: Create User Management API Client
- [ ] Create `src/js/api_client/users.js` with functions:
  - `createUser(data) -> {data, error}`
  - `listUsers() -> {data, error}`
- [ ] Test with backend endpoints
- **Estimated effort**: 45 minutes

### Task 2.4: Enhance Loan API Client
- [ ] Update loan creation model to support `borrower_id` and `interest_rate_frequency`
- [ ] Test bidirectional compatibility
- **Estimated effort**: 30 minutes

### Task 2.5: Enhance Formatters for INR & Future Value
- [ ] Update `src/js/utils/formatters.js`:
  - `formatCurrency(amount, currency='INR')` - Add INR symbol (₹), comma separators
  - `formatFutureValue(fv)` - Display with "Future Value" label
  - `formatPercent(value, label='Annual')` - Include frequency label
- [ ] Test formatting with various amounts
- **Estimated effort**: 1 hour

### Task 2.6: Add Validators for New Fields
- [ ] Update `src/js/utils/validators.js`:
  - `validateInterestRateFrequency(value)` - Enum check
- [ ] Test validators
- **Estimated effort**: 30 minutes

---

## Phase 3: Frontend Components

### Task 3.1: Create Borrower Selector Component
- [ ] Create `src/js/ui_components/borrower_selector.js`:
  - Two-tab interface: "Existing Borrower" | "New Borrower"
  - **Tab A (Existing)**:
    - Searchable dropdown with borrower list
    - Auto-populate: name, email, phone, interest_rate
    - Allow modification of all fields
    - Return: { borrower_id, ...modified_data }
  - **Tab B (New)**:
    - Form: name, email, phone, address
    - Return: { borrower_name, email, phone, address }
  - Integrate with borrower API client for search/list
- [ ] Test both tabs functionality
- **Estimated effort**: 2.5 hours

### Task 3.2: Create Admin User Onboarding Modal
- [ ] Create `src/js/ui_components/admin_user_onboarding.js`:
  - Modal form for creating users
  - Fields: username, email, password, role dropdown
  - Admin-only check (hide if user role != "ADMIN")
  - Error handling and field validation
  - Success message
- [ ] Test access control (admin vs portfolio manager)
- **Estimated effort**: 1.5 hours

### Task 3.3: Enhance Loan Form Component
- [ ] Update `src/js/ui_components/loan_form.js`:
  - Replace single borrower_name input with `borrower_selector` component
  - Add `interest_rate_frequency` dropdown (MONTHLY / ANNUAL)
  - Update form submission to support both borrower selection paths
  - Test field population from selected borrower
- [ ] Ensure backward compatibility (edit existing loans)
- **Estimated effort**: 2 hours

### Task 3.4: Enhance Dashboard for Portfolio View
- [ ] Update `src/js/ui_components/dashboard.js`:
  - Change from loan-list to borrower-portfolio view
  - Display columns: Borrower ID, Name, Contact, Total Principal, Active Loans, Rate, Start Date, End Date, Future Value
  - Each row = one borrower portfolio
  - Click row to expand/view loans for that borrower (or navigate to portfolio detail view)
  - Update stats cards to show portfolio-level metrics
  - Add borrower search/filter
- [ ] Update formatters in render (use INR, FV labels)
- [ ] Test pagination and sorting
- **Estimated effort**: 3 hours

### Task 3.5: Create Borrower Portfolio Detail View
- [ ] Create `src/js/ui_components/borrower_portfolio.js`:
  - Display borrower details
  - Show all associated loans
  - Portfolio stats: total principal, active count, FV
  - Link to edit borrower info (portfolio manager)
- [ ] Test navigation from dashboard
- **Estimated effort**: 2 hours

### Task 3.6: Add User Management UI in Header
- [ ] Update `src/js/ui_components/dashboard.js` header:
  - Add conditional "New User" button (visible only for ADMIN role)
  - On click, open `admin_user_onboarding` modal
- [ ] Update `src/js/ui_components/login_form.js` if needed (user role available on login)
- [ ] Test visibility based on role
- **Estimated effort**: 1 hour

---

## Phase 4: Testing & Integration

### Task 4.1: End-to-End Workflow Test
- [ ] Test: Admin creates portfolio manager user
- [ ] Test: PM logs in, creates new borrower + loan
- [ ] Test: Dashboard shows borrower portfolio card with FV
- [ ] Test: PM selects existing borrower for second loan
- [ ] Test: Portfolio updates with new loan
- **Estimated effort**: 1.5 hours

### Task 4.2: Backward Compatibility Verification
- [ ] Test existing loans still display correctly
- [ ] Test edit/delete on pre-migration loans
- [ ] Verify audit logs capture all new fields
- **Estimated effort**: 1 hour

### Task 4.3: UI/UX Polish
- [ ] Verify all amounts show in INR with correct formatting
- [ ] Check responsive design on mobile
- [ ] Test error messages for edge cases
- [ ] Verify accessibility (labels, ARIA)
- **Estimated effort**: 1.5 hours

### Task 4.4: Documentation & README Update
- [ ] Update MAIN_PROJECT_README.html with new features
- [ ] Add API documentation for new endpoints
- [ ] Document admin onboarding workflow
- [ ] Update database schema documentation
- **Estimated effort**: 1 hour

---

## Summary

| Phase | Tasks | Estimated Hours |
|-------|-------|-----------------|
| 1: Backend | 1.1 - 1.8 | ~16 hours |
| 2: Frontend State/API | 2.1 - 2.6 | ~5 hours |
| 3: Frontend Components | 3.1 - 3.6 | ~12 hours |
| 4: Testing | 4.1 - 4.4 | ~5 hours |
| **Total** | | **~38 hours** |

**Recommended Timeline**: 4-5 days at 8-10 hours/day

---

## Priority & Sequencing

**Must complete in order:**
1. Phase 1 (Backend foundation must be ready before frontend calls it)
2. Tasks 2.1-2.4 (State/API client needed by components)
3. Tasks 3.1-3.6 (UI components can be built in parallel after 2.x)
4. Phase 4 (Testing at end)

**Parallelizable:**
- Task 1.2 and 1.3 can start while 1.1 is finalizing
- Tasks 2.1-2.6 can run in parallel
- Most of Phase 3 can run in parallel once Phase 2 is complete

---

## Blockers & Dependencies

| Task | Depends On |
|------|-----------|
| 1.2-1.8 | 1.1 (schema & migration) |
| 2.1-2.6 | 1.6-1.8 (API endpoints live) |
| 3.1-3.6 | 2.1-2.6 (state & API client) |
| 4.1 | All Phase 1-3 tasks complete |

---

## Acceptance Criteria by Task

### 1.1: Migration Complete
- ✅ borrowers table created
- ✅ loans.borrower_id populated for all existing loans
- ✅ No data loss
- ✅ Backward compatible

### 1.2-1.3: Business Logic Ready
- ✅ All functions implemented
- ✅ Tests pass (unit & integration)
- ✅ FV calculations accurate
- ✅ Error handling in place

### 1.4-1.8: API Functional
- ✅ All endpoints return correct responses
- ✅ Auth checks enforced
- ✅ Request/response models valid
- ✅ Integration tests pass

### 2.1-2.6: Frontend Plumbing Ready
- ✅ State management works
- ✅ API calls successful
- ✅ Formatters apply correctly
- ✅ No console errors

### 3.1-3.6: UI Components Complete
- ✅ All components render
- ✅ User interactions work
- ✅ Proper error display
- ✅ INR formatting applied everywhere

### 4.1-4.4: Integration & Polish
- ✅ Full workflow end-to-end working
- ✅ No regression in existing features
- ✅ UI/UX meets design spec
- ✅ Documentation current
