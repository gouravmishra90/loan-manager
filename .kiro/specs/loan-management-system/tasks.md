# Implementation Plan: Loan Management System

## Overview

Implement a modular web-based Loan Management System with a Python FastAPI backend and a vanilla ES6+ JavaScript frontend. Tasks are ordered so each step builds directly on the previous, with no orphaned code. The backend is implemented first (database → core → services → routes), followed by frontend scaffolding, then wiring. Property-based tests are placed close to the code they validate.

---

## Tasks

- [x] 1. Project scaffolding — directory structure and dependency files
  - [x] 1.1 Create backend directory tree
    - Create `backend/` with sub-folders: `api_server/`, `business_logic/`, `data_access/`, `utils/`
    - Add `backend/__init__.py` and sub-folder `__init__.py` stubs
    - Create `backend/requirements.txt` pinning: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `passlib[bcrypt]`, `python-jose[cryptography]`, `slowapi`, `openpyxl`, `python-dateutil`, `hypothesis`, `pytest`, `httpx`, `python-multipart`
    - _Requirements: 13.1, 13.2_

  - [x] 1.2 Create frontend directory tree
    - Create `src/` with sub-folders: `styles/`, `js/ui_components/shared/`, `js/api_client/`, `js/state_management/`, `js/utils/`
    - Add placeholder `index.html` with correct `<script type="module">` entry point
    - _Requirements: 13.1, 14.1_

- [x] 2. Database setup — schema, indexes, and seed data
  - [x] 2.1 Write `backend/data_access/db.py` — connection pool and session factory
    - Implement `get_engine(db_url)` using SQLAlchemy `create_engine` with connection pool settings
    - Implement `get_session()` context manager (auto-commit / auto-rollback)
    - Support `DATABASE_URL` env var with SQLite default for development
    - _Requirements: 11.1, 11.3, 10.6_

  - [x] 2.2 Write `backend/data_access/schema.sql` — full DDL
    - Include all `CREATE TABLE` statements from the design: `users`, `loans`, `amortization_schedule`, `payments`, `audit_logs`, `report_templates`, `system_config`
    - Include all indexes: `idx_loans_manager`, `idx_loans_status`, `idx_loans_next_pay`, `idx_amort_loan`, `idx_payments_loan`, `idx_audit_user`, `idx_audit_loan`, `idx_audit_time`
    - Include `INSERT INTO system_config` seed rows for the four default config keys
    - _Requirements: 11.1, 10.6, 15.1_

  - [x] 2.3 Write `backend/data_access/init_db.py` — schema initialisation script
    - Read and execute `schema.sql` against the configured database on first run
    - Provide a CLI entry point: `python -m backend.data_access.init_db`
    - _Requirements: 11.1, 11.2_

- [x] 3. Backend core — config loader and application factory
  - [x] 3.1 Write `backend/config.py` — configuration loader
    - Load settings from `config.yaml` (if present) and fall back to environment variables
    - Expose typed attributes: `DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRE_HOURS` (default 8), `RATE_LIMIT_PER_MIN` (default 100), `PORT` (default 8000)
    - _Requirements: 15.1, 15.2, 12.3_

  - [x] 3.2 Write `backend/app.py` — FastAPI application factory
    - Create `create_app()` that instantiates `FastAPI`, registers all routers (auth, loans, payments, reports, templates, config), attaches CORS middleware, and attaches `slowapi` rate-limiter middleware
    - Include OpenAPI metadata (title, version)
    - _Requirements: 13.4, 13.6, 13.7, 12.8_

- [x] 4. Backend utils — JWT, password, audit logger, error codes
  - [x] 4.1 Write `backend/utils/jwt_utils.py`
    - Implement `create_token(user_id, role) -> str` using HS256, `jti` claim, 8-hour expiry
    - Implement `decode_token(token) -> dict` raising typed exceptions on expiry or invalid signature
    - _Requirements: 1.4, 12.3_

  - [x] 4.2 Write `backend/utils/password_utils.py`
    - Implement `hash_password(plain) -> str` using `passlib` bcrypt with cost factor 12
    - Implement `verify_password(plain, stored_hash) -> bool`
    - _Requirements: 12.2_

  - [x] 4.3 Write `backend/utils/error_codes.py`
    - Define string constants for all error codes in the design taxonomy: `AUTH_INVALID_CREDENTIALS`, `AUTH_TOKEN_EXPIRED`, `AUTH_TOKEN_INVALID`, `AUTHZ_FORBIDDEN`, `VALIDATION_ERROR`, `NOT_FOUND`, `CONFLICT`, `STATUS_TRANSITION_INVALID`, `PAYMENT_EXCEEDS_BALANCE`, `RATE_LIMIT_EXCEEDED`, `INTERNAL_ERROR`
    - Implement `error_response(code, message, fields=None) -> dict` helper that returns the standard envelope
    - _Requirements: 9.4, 9.5, 9.6, 13.6_

  - [x] 4.4 Write `backend/utils/audit_logger.py`
    - Implement `log_action(session, user_id, action, entity_type, entity_id, old_value, new_value, ip_address, success)` that inserts into `audit_logs` within the current session transaction
    - _Requirements: 6.5, 11.5_

  - [ ]* 4.5 Write property test for JWT round-trip (Property 14)
    - **Property 14: JWT Authentication Round-Trip**
    - **Validates: Requirements 1.4, 1.7, 12.3**
    - Use `hypothesis` to generate valid user credential pairs; assert token passes signature verification, carries correct `role`/`user_id`, and has expiry exactly 8 hours from issuance; assert same token is rejected after logout
    - Tag: `# Feature: loan-management-system, Property 14`

- [x] 5. Authentication — repository, service, routes, and middleware
  - [x] 5.1 Write `backend/data_access/user_repo.py`
    - Implement `get_by_username(session, username) -> User | None`
    - Implement `get_by_id(session, user_id) -> User | None`
    - Implement `update_last_login(session, user_id)`
    - Implement token blocklist table operations: `add_to_blocklist(session, jti, exp)`, `is_blocked(session, jti) -> bool`
    - _Requirements: 1.2, 1.7_

  - [x] 5.2 Write `backend/business_logic/auth_service.py`
    - Implement `login(session, username, password) -> LoginResult` — validates credentials, issues JWT, records last_login
    - Implement `logout(session, jti)` — adds JTI to blocklist
    - Implement `get_current_user(session, token) -> User` — decodes token, checks blocklist, returns user record
    - _Requirements: 1.2, 1.3, 1.4, 1.7_

  - [x] 5.3 Write `backend/api_server/middleware.py` — JWT validation and rate limiting
    - Implement FastAPI dependency `require_auth(request) -> User` that extracts `Authorization: Bearer` token, calls `auth_service.get_current_user`, raises `401` on failure
    - Implement `require_role(role)` dependency that raises `403` if user role does not match
    - Configure `slowapi` limiter: 100 req/min per authenticated user; 10 req/min per IP for `/auth/login`
    - _Requirements: 1.8, 1.9, 1.10, 12.4, 12.8_

  - [x] 5.4 Write `backend/api_server/auth_routes.py`
    - Implement `POST /api/v1/auth/login` — calls `auth_service.login`, returns token envelope
    - Implement `POST /api/v1/auth/logout` — calls `auth_service.logout`, returns 200
    - Implement `GET /api/v1/auth/me` — returns current user profile from `require_auth` dependency
    - _Requirements: 1.1, 1.2, 1.4, 1.7_

  - [ ]* 4.5 is already above; no duplicate needed here.

- [x] 6. Loan data access and core service
  - [x] 6.1 Write `backend/data_access/loan_repo.py`
    - Implement `list_loans(session, manager_id, role, filters, page, page_size, sort_by, sort_dir) -> PagedResult`
    - Implement `get_by_id(session, loan_id) -> Loan | None`
    - Implement `insert(session, loan_data) -> Loan`
    - Implement `update(session, loan_id, fields) -> Loan`
    - Implement `soft_delete(session, loan_id)` — set `is_deleted = TRUE` (add column if needed) rather than physical delete
    - All queries must use parameterized SQL; respect `idx_loans_manager`, `idx_loans_status`, `idx_loans_next_pay`
    - _Requirements: 4.4, 10.1, 10.6, 10.7, 11.6_

  - [x] 6.2 Write `backend/business_logic/status_machine.py`
    - Implement `VALID_TRANSITIONS` dict as specified in the design
    - Implement `is_valid_transition(from_status, to_status) -> bool`
    - _Requirements: 6.2, 6.3, 6.4_

  - [ ]* 6.3 Write property test for status transition enforcement (Property 6)
    - **Property 6: Status Transition Enforcement**
    - **Validates: Requirements 6.2, 6.3, 6.4**
    - Use `hypothesis.strategies.sampled_from` over all seven status strings; for every `(from, to)` pair not in `VALID_TRANSITIONS`, assert `is_valid_transition` returns `False` and a service-level call returns an error without mutating status
    - Tag: `# Feature: loan-management-system, Property 6`

  - [x] 6.4 Write `backend/business_logic/loan_service.py`
    - Implement `list_loans(user_id, role, filters, pagination) -> PagedResult[Loan]`
    - Implement `get_loan(loan_id, user_id, role) -> Loan`
    - Implement `create_loan(user_id, payload: CreateLoanDTO) -> Loan` — validates fields, delegates amortization generation, persists loan + schedule in a single transaction, writes audit log
    - Implement `edit_loan(loan_id, user_id, role, payload: EditLoanDTO) -> Loan` — enforces Active-loan field restriction, persists, writes audit log
    - Implement `change_status(loan_id, user_id, role, new_status) -> Loan` — calls `is_valid_transition`, persists, writes audit log
    - _Requirements: 4.2, 4.3, 4.4, 4.8, 4.9, 6.2, 6.3, 6.5, 11.3_

  - [ ]* 6.5 Write property test for edit restriction on Active loans (Property 8)
    - **Property 8: Edit Restriction on Active Loans**
    - **Validates: Requirements 4.8**
    - Use `hypothesis` to generate arbitrary field patches for loans with `status = Active`; assert that any patch containing a field outside `{notes, borrower_email, borrower_phone, borrower_address}` is rejected and the restricted field remains unchanged in the DB
    - Tag: `# Feature: loan-management-system, Property 8`

- [x] 7. Amortization engine
  - [x] 7.1 Write `backend/business_logic/amortization.py`
    - Implement `generate_schedule(principal, annual_rate, term_months, start_date, payment_due_day) -> list[ScheduleRow]` using `decimal.Decimal` with `ROUND_HALF_UP` throughout
    - Handle zero-rate special case: `M = P / n`
    - Adjust final payment to equal remaining balance + accrued interest to eliminate rounding residual
    - Implement `recalculate_remaining(loan, payments_to_date) -> list[ScheduleRow]`
    - _Requirements: 7.1, 7.2, 7.3, 7.4_

  - [x] 7.2 Write `backend/data_access/amort_repo.py`
    - Implement `insert_schedule(session, loan_id, schedule: list[ScheduleRow])`
    - Implement `get_schedule(session, loan_id) -> list[ScheduleRow]`
    - Implement `mark_paid(session, schedule_id)`
    - _Requirements: 7.2, 7.6_

  - [ ]* 7.3 Write property test for amortization balance chain (Property 1)
    - **Property 1: Amortization Schedule Balance Chain**
    - **Validates: Requirements 7.2, 7.3, 7.4**
    - Use `hypothesis` with `st.decimals` and `st.integers` as shown in the design example; assert `closing_balance[i] == opening_balance[i+1]` for all rows and `abs(final_closing_balance) <= Decimal('0.01')`
    - Tag: `# Feature: loan-management-system, Property 1`

  - [ ]* 7.4 Write property test for principal conservation (Property 2)
    - **Property 2: Amortization Schedule Principal Conservation**
    - **Validates: Requirements 7.3, 7.4**
    - Assert `abs(sum(principal_payment for row in schedule) - principal) <= Decimal('0.01')`
    - Tag: `# Feature: loan-management-system, Property 2`

  - [ ]* 7.5 Write property test for equal non-final payments (Property 3)
    - **Property 3: Amortization Equal Non-Final Payments**
    - **Validates: Requirements 7.3**
    - For non-zero interest rate and term > 1, assert all non-final rows have equal `total_payment` (within $0.01 tolerance)
    - Tag: `# Feature: loan-management-system, Property 3`

- [x] 8. Checkpoint — amortization engine verified
  - Ensure all amortization property tests pass. Ask the user if questions arise.

- [x] 9. Payment processing
  - [x] 9.1 Write `backend/data_access/payment_repo.py`
    - Implement `insert(session, payment_data) -> Payment`
    - Implement `list_by_loan(session, loan_id) -> list[Payment]`
    - Implement `get_by_id(session, payment_id) -> Payment | None`
    - Generate `receipt_number` as `REC-{loan_id}-{uuid4_short}` ensuring uniqueness
    - _Requirements: 5.7, 5.8_

  - [x] 9.2 Write `backend/business_logic/payment_service.py`
    - Implement `record_payment(loan_id, user_id, payload: RecordPaymentDTO) -> Payment`
      - Validate `0 < amount <= current_balance`
      - Calculate accrued interest since `last_payment_date` using daily rate formula from design
      - Split payment into `interest_applied` + `principal_applied`
      - Update `loans.current_balance`, `loans.last_payment_date`, `loans.next_payment_date`
      - Mark corresponding amortization rows as paid
      - If `new_balance <= 0`, set `status = Paid_Off`
      - Insert payment record; write audit log entry — all in one DB transaction
    - _Requirements: 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 11.3_

  - [ ]* 9.3 Write property test for payment balance decomposition (Property 4)
    - **Property 4: Payment Application — Balance Reduction and Decomposition**
    - **Validates: Requirements 5.3, 5.5, 5.6**
    - Use `hypothesis` to generate loan states and valid payment amounts; assert `current_balance` strictly decreases and `principal_applied + interest_applied == amount` exactly
    - Tag: `# Feature: loan-management-system, Property 4`

  - [ ]* 9.4 Write property test for final payment triggers Paid-Off (Property 5)
    - **Property 5: Final Payment Triggers Paid-Off Status**
    - **Validates: Requirements 5.8, 7.4**
    - Assert that any payment bringing `current_balance` to ≤ 0 results in `status == 'Paid_Off'` and `current_balance == 0`
    - Tag: `# Feature: loan-management-system, Property 5`

  - [ ]* 9.5 Write property test for payment validation boundaries (Property 13)
    - **Property 13: Payment Validation Boundary Enforcement**
    - **Validates: Requirements 5.3, 5.4**
    - Use `hypothesis` to generate amounts ≤ 0 or > current_balance; assert all are rejected with an error and `current_balance` remains unchanged
    - Tag: `# Feature: loan-management-system, Property 13`

- [x] 10. Loan and payment API routes
  - [x] 10.1 Write `backend/api_server/loan_routes.py`
    - Implement `GET /api/v1/loans` — paginated, filtered, sorted; query params: `page`, `page_size`, `status`, `sort_by`, `sort_dir`, `search`
    - Implement `POST /api/v1/loans` — create loan, validate all required fields, return 201 with loan envelope
    - Implement `GET /api/v1/loans/{id}` — return loan detail
    - Implement `PATCH /api/v1/loans/{id}` — edit loan; enforce Active-loan field restriction
    - Implement `DELETE /api/v1/loans/{id}` — Admin-only soft-delete
    - Implement `GET /api/v1/loans/{id}/amortization` — return full schedule
    - Implement `POST /api/v1/loans/{id}/status` — change status; enforce transition rules
    - All handlers: validate JWT via `require_auth`, write audit log, return standard envelope
    - _Requirements: 2.2, 4.2, 4.3, 4.4, 4.8, 4.9, 6.2, 6.3, 6.4, 7.5, 10.1, 10.2_

  - [x] 10.2 Write `backend/api_server/payment_routes.py`
    - Implement `GET /api/v1/loans/{id}/payments` — list payments
    - Implement `POST /api/v1/loans/{id}/payments` — record payment; return receipt detail
    - Implement `GET /api/v1/loans/{id}/payments/{pid}` — get payment receipt
    - _Requirements: 5.1, 5.2, 5.3, 5.7, 5.9, 10.3_

  - [ ]* 10.3 Write property test for audit log completeness (Property 7)
    - **Property 7: State-Changing Operations Produce Audit Log Entries**
    - **Validates: Requirements 6.5, 11.5**
    - Use `hypothesis` to generate create/update/delete/status-change payloads (including auth failures); assert every operation produces exactly one `audit_logs` row with correct `user_id`, `action`, `entity_type`, and `timestamp`
    - Tag: `# Feature: loan-management-system, Property 7`

  - [ ]* 10.4 Write property test for transaction atomicity (Property 15)
    - **Property 15: Transaction Atomicity**
    - **Validates: Requirements 9.7, 11.3**
    - Use `hypothesis` to inject failures at each step of loan-creation and payment-recording flows; assert no partial writes are visible after a rollback
    - Tag: `# Feature: loan-management-system, Property 15`

- [x] 11. Checkpoint — backend API core verified
  - Ensure auth, loan CRUD, and payment endpoint tests all pass. Ask the user if questions arise.

- [x] 12. Report service and export utils
  - [x] 12.1 Write `backend/utils/export_utils.py`
    - Implement `to_csv(rows: list[dict], columns: list[str]) -> bytes` using Python `csv` stdlib
    - Implement `to_xlsx(rows: list[dict], columns: list[str]) -> bytes` using `openpyxl` with column headers, correct data types, and basic cell styling (bold header row)
    - _Requirements: 8.4, 8.5, 8.7, 8.8, 8.10, 8.11_

  - [x] 12.2 Write `backend/business_logic/report_service.py`
    - Implement `portfolio_stats(user_id, role) -> PortfolioStats` — total portfolio value, avg interest rate, active count, delinquent count, total payments this period
    - Implement `export_csv(user_id, role, loan_ids, columns) -> bytes` — delegates to `export_utils.to_csv`
    - Implement `export_xlsx(user_id, role, loan_ids, columns) -> bytes` — delegates to `export_utils.to_xlsx`
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.7_

  - [x] 12.3 Write `backend/api_server/report_routes.py`
    - Implement `GET /api/v1/reports/portfolio` — return `PortfolioStats` JSON
    - Implement `GET /api/v1/reports/export/csv` — stream CSV with `Content-Disposition: attachment; filename=loans_export_{timestamp}.csv`
    - Implement `GET /api/v1/reports/export/xlsx` — stream XLSX with `Content-Disposition: attachment; filename=loans_export_{timestamp}.xlsx`
    - Accept query params: `loan_ids`, `template_id`, `columns`
    - _Requirements: 8.1, 8.2, 8.5, 8.6, 8.7, 8.9_

  - [ ]* 12.4 Write property test for export row count invariant (Property 12)
    - **Property 12: Report Export Row Count Invariant**
    - **Validates: Requirements 8.5, 8.8**
    - Use `hypothesis` to generate lists of loan records; assert both CSV and XLSX outputs contain exactly 1 header row + N data rows with no duplicates or omissions
    - Tag: `# Feature: loan-management-system, Property 12`

- [x] 13. Report templates — data access, service, and routes
  - [x] 13.1 Write `backend/data_access/template_repo.py`
    - Implement `list_visible(session, user_id, role) -> list[Template]` using the filtered SQL from the design
    - Implement `get_by_id(session, template_id) -> Template | None`
    - Implement `insert(session, data) -> Template`
    - Implement `update(session, template_id, fields) -> Template`
    - Implement `delete(session, template_id)`
    - _Requirements: 16.11, 16.12, 16.13, 16.14_

  - [x] 13.2 Write `backend/business_logic/template_service.py`
    - Implement `can_view(user_id, role, template) -> bool` and `can_modify(user_id, role, template) -> bool` from the design
    - Implement `list_templates`, `create_template`, `get_template`, `update_template`, `delete_template` enforcing access control and writing audit log entries
    - Persist `column_config` as a JSON string; parse on retrieval
    - _Requirements: 16.11, 16.12, 16.13, 16.14, 16.15, 16.16, 16.26, 16.27, 16.28_

  - [x] 13.3 Write `backend/api_server/template_routes.py`
    - Implement all five template endpoints: `GET /api/v1/templates`, `POST /api/v1/templates`, `GET /api/v1/templates/{id}`, `PATCH /api/v1/templates/{id}`, `DELETE /api/v1/templates/{id}`
    - Return 403 for unauthorized access; return 404 for not found; return 422 for invalid `column_config`
    - _Requirements: 16.11, 16.17, 16.19, 16.22, 16.23, 16.24, 16.28_

  - [ ]* 13.4 Write property test for private template access control (Property 9)
    - **Property 9: Private Template Access Control**
    - **Validates: Requirements 16.14, 16.15, 16.28**
    - Use `hypothesis` to generate user pairs (A creator, B non-admin non-creator); assert B receives empty list from `GET /api/v1/templates` for the private template and 403 from GET/PATCH/DELETE `{id}`
    - Tag: `# Feature: loan-management-system, Property 9`

  - [ ]* 13.5 Write property test for admin template full access (Property 10)
    - **Property 10: Admin Template Full Access**
    - **Validates: Requirements 16.16, 16.24**
    - Use `hypothesis` to generate templates of any type and any creator; assert admin user receives all templates in list and can retrieve, edit, and delete each without 403
    - Tag: `# Feature: loan-management-system, Property 10`

  - [ ]* 13.6 Write property test for column config round-trip (Property 11)
    - **Property 11: Template Column Config Round-Trip**
    - **Validates: Requirements 16.11, 16.21**
    - Use `hypothesis` to generate arbitrary `column_config` arrays (any subset of available columns, any order, any visibility flags); assert save-then-retrieve returns identical array
    - Tag: `# Feature: loan-management-system, Property 11`

- [x] 14. System configuration routes
  - [x] 14.1 Write `backend/api_server/config_routes.py`
    - Implement `GET /api/v1/config` — return all `system_config` rows (any authenticated user)
    - Implement `PATCH /api/v1/config/{key}` — Admin-only; validate new value against `data_type`; persist; write audit log; return updated config
    - _Requirements: 15.1, 15.3, 15.4, 15.5, 15.6_

- [x] 15. Integration tests — backend API flows
  - [x] 15.1 Write `test/test_integration_auth.py`
    - Test full login → use token → logout → token rejected flow
    - Test invalid credentials return 401 within 500 ms
    - Test rate-limiting: exceed 10 login attempts/min → expect 429
    - _Requirements: 1.2, 1.3, 1.4, 1.7, 12.8_

  - [x] 15.2 Write `test/test_integration_loans.py`
    - Test full loan lifecycle: create → list (paginated/filtered) → detail → edit → status change → soft-delete
    - Test Active-loan edit restriction rejects disallowed fields
    - Test illegal status transitions return 422
    - _Requirements: 2.2, 4.2, 4.8, 6.2, 6.3_

  - [x] 15.3 Write `test/test_integration_payments.py`
    - Test record payment → verify balance decreases → verify amortization row marked paid
    - Test final payment → verify status becomes `Paid_Off`
    - Test payment amount > balance → 422 response, balance unchanged
    - _Requirements: 5.3, 5.5, 5.8_

  - [x] 15.4 Write `test/test_integration_reports.py`
    - Test portfolio stats endpoint returns correct structure
    - Test CSV export: verify `Content-Disposition` header and correct row count
    - Test XLSX export: verify response content-type and downloadable file
    - _Requirements: 8.2, 8.5, 8.7_

- [x] 16. Checkpoint — full backend test suite passes
  - Run `pytest test/` (excluding frontend). Ensure all property tests and integration tests pass. Ask the user if questions arise.

- [x] 17. Frontend scaffolding — HTML, CSS, and JS entry point
  - [x] 17.1 Write `src/index.html`
    - Include `<head>` with `<link>` to all three CSS files, viewport meta, and CSP meta tag
    - Include `<body>` with `<div id="app">` mount point
    - Include `<script type="module" src="js/main.js">` as sole script tag
    - _Requirements: 14.1, 12.1, 13.1_

  - [x] 17.2 Write `src/styles/base.css`
    - Define CSS custom properties (variables) for color palette, typography scale, spacing
    - Reset browser defaults; set `box-sizing: border-box` globally
    - _Requirements: 14.7_

  - [x] 17.3 Write `src/styles/components.css`
    - Style reusable elements: buttons (`.btn`, `.btn-primary`, `.btn-danger`), form inputs, tables, cards, badges for loan status
    - _Requirements: 14.5, 14.6, 14.7_

  - [x] 17.4 Write `src/styles/layout.css`
    - Implement responsive grid/flexbox layout for header, sidebar, main content
    - Include media queries for 1920×1080 desktop, 768×1024 tablet, 375×667 mobile
    - _Requirements: 14.1, 14.8_

  - [x] 17.5 Write `src/js/main.js` and `src/js/router.js`
    - `router.js`: hash-based client-side router that maps `#/` → dashboard, `#/loans/:id` → loan detail, `#/login` → login, `#/reports` → reports
    - `main.js`: imports router, initialises auth state from `sessionStorage`, bootstraps the app
    - _Requirements: 13.1, 14.4_

- [x] 18. Frontend utils
  - [x] 18.1 Write `src/js/utils/validators.js`
    - Mirror all backend validation rules: `validatePrincipal`, `validateInterestRate`, `validateLoanTerm`, `validatePaymentAmount`, `validateTemplateName`
    - Each function returns `{ valid: bool, message: string }`
    - _Requirements: 9.1, 9.2, 13.1_

  - [x] 18.2 Write `src/js/utils/formatters.js`
    - `formatCurrency(amount, locale='en-US', currency='USD') -> string`
    - `formatDate(isoString) -> string` (locale-aware)
    - `formatPercent(rate) -> string`
    - _Requirements: 14.3_

  - [x] 18.3 Write `src/js/utils/error_handler.js`
    - Parse API error envelopes `{ success: false, error: { code, message, fields } }`
    - Expose `displayFieldErrors(formEl, fields)` to show per-field messages next to inputs
    - Expose `displayGlobalError(message)` to show a toast/banner
    - _Requirements: 9.2, 9.8_

  - [x] 18.4 Write `src/js/utils/drag_drop.js`
    - Implement `enableDragDrop(listEl, onReorder)` using native HTML5 drag-and-drop API
    - Calls `onReorder(newOrderArray)` after a successful drop
    - _Requirements: 16.4, 16.5_

- [x] 19. Frontend state management
  - [x] 19.1 Write `src/js/state_management/store.js`
    - Implement lightweight observable store: `createStore(initialState)` returning `{ getState, setState, subscribe }`
    - `subscribe(listener)` calls listener whenever state changes; returns `unsubscribe` function
    - _Requirements: 13.1_

  - [x] 19.2 Write `src/js/state_management/auth_state.js`
    - State slice: `{ token, user, isAuthenticated }`
    - `setAuth(token, user)` — persists token to `sessionStorage`
    - `clearAuth()` — removes token from `sessionStorage` and clears state
    - _Requirements: 1.5, 1.6, 12.9_

  - [x] 19.3 Write `src/js/state_management/loan_state.js`
    - State slice: `{ loans, currentLoan, pagination, filters, sortBy, sortDir, loading, error }`
    - Actions: `setLoans`, `setCurrentLoan`, `setPagination`, `setFilters`, `setSort`, `setLoading`, `setError`
    - _Requirements: 2.3, 2.4, 2.5, 2.6_

  - [x] 19.4 Write `src/js/state_management/report_state.js`
    - State slice: `{ portfolioStats, columnConfig, templates, activeTemplate, loading }`
    - Actions: `setStats`, `setColumnConfig`, `setTemplates`, `setActiveTemplate`
    - _Requirements: 8.3, 16.7_

- [x] 20. Frontend API client
  - [x] 20.1 Write `src/js/api_client/index.js` — fetch wrapper
    - Implement `apiRequest(method, path, body)` that injects `Authorization: Bearer <token>` from `auth_state`, handles 401 by redirecting to login, and returns `{ data, error }` tuple
    - _Requirements: 1.5, 13.3_

  - [x] 20.2 Write `src/js/api_client/auth.js`
    - `login(username, password) -> Promise<{data, error}>`
    - `logout() -> Promise<{data, error}>`
    - `getMe() -> Promise<{data, error}>`
    - _Requirements: 1.1, 1.2, 1.7_

  - [x] 20.3 Write `src/js/api_client/loans.js`
    - `listLoans(params) -> Promise<{data, error}>`
    - `getLoan(id) -> Promise<{data, error}>`
    - `createLoan(payload) -> Promise<{data, error}>`
    - `editLoan(id, payload) -> Promise<{data, error}>`
    - `deleteLoan(id) -> Promise<{data, error}>`
    - `getAmortization(id) -> Promise<{data, error}>`
    - `changeLoanStatus(id, newStatus) -> Promise<{data, error}>`
    - _Requirements: 2.2, 4.2, 4.7, 6.1_

  - [x] 20.4 Write `src/js/api_client/payments.js`
    - `listPayments(loanId) -> Promise<{data, error}>`
    - `recordPayment(loanId, payload) -> Promise<{data, error}>`
    - _Requirements: 5.1, 5.9_

  - [x] 20.5 Write `src/js/api_client/reports.js`
    - `getPortfolioStats() -> Promise<{data, error}>`
    - `exportCSV(params) -> Promise<Blob>` — triggers browser download
    - `exportXLSX(params) -> Promise<Blob>` — triggers browser download
    - _Requirements: 8.1, 8.4, 8.6, 8.7, 8.9_

  - [x] 20.6 Write `src/js/api_client/templates.js`
    - `listTemplates() -> Promise<{data, error}>`
    - `createTemplate(payload) -> Promise<{data, error}>`
    - `getTemplate(id) -> Promise<{data, error}>`
    - `updateTemplate(id, payload) -> Promise<{data, error}>`
    - `deleteTemplate(id) -> Promise<{data, error}>`
    - _Requirements: 16.11, 16.18, 16.25_

- [x] 21. Frontend shared UI components
  - [x] 21.1 Write `src/js/ui_components/shared/table.js`
    - Implement `renderTable(containerEl, columns, rows)` that builds a `<table>` with sortable column headers (click to cycle asc/desc)
    - Emit `sort-change` custom event with `{ column, direction }` on header click
    - _Requirements: 2.3_

  - [x] 21.2 Write `src/js/ui_components/shared/pagination.js`
    - Implement `renderPagination(containerEl, { page, totalPages, pageSizes }, onChange)`
    - Render page size selector (10/25/50) and prev/next/page-number buttons
    - _Requirements: 2.5_

  - [x] 21.3 Write `src/js/ui_components/shared/modal.js`
    - Implement `openModal(contentEl)` / `closeModal()` using a CSS-driven overlay
    - Trap focus within modal; close on Escape key
    - _Requirements: 14.3_

- [x] 22. Frontend page components
  - [x] 22.1 Write `src/js/ui_components/login_form.js`
    - Render username/password form; on submit, call `validators.js` then `api_client/auth.login`
    - On success: call `setAuth` and navigate to `#/`; on failure: display error via `error_handler.displayFieldErrors`
    - _Requirements: 1.1, 1.5, 9.1, 9.2_

  - [x] 22.2 Write `src/js/ui_components/dashboard.js`
    - Subscribe to `loan_state`; render summary cards (total portfolio value, active count, delinquent count)
    - Render sortable, filterable, paginated loan table using `shared/table.js` and `shared/pagination.js`
    - Status filter dropdown (All / Active / Pending / Approved / Paid_Off / Default / Delinquent)
    - On row click: navigate to `#/loans/:id`
    - Dispatch `setFilters`, `setSort`, `setPagination` actions then call `api_client/loans.listLoans`
    - _Requirements: 2.1, 2.3, 2.4, 2.5, 2.6, 2.7_

  - [x] 22.3 Write `src/js/ui_components/loan_detail.js`
    - Subscribe to `loan_state.currentLoan`; render all loan fields, amortization schedule table (sortable), and payment history table
    - Show status dropdown with valid next transitions only; on change call `api_client/loans.changeLoanStatus`
    - Show "Record Payment" button that opens `payment_form.js` in a modal
    - Show "Edit" button that opens `loan_form.js` in a modal
    - Show "Back" button to return to `#/`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.6, 6.1, 6.7, 7.5_

  - [x] 22.4 Write `src/js/ui_components/loan_form.js`
    - Render create/edit form pre-populated from `loan_state.currentLoan` when editing
    - Disable restricted fields when `status = Active` (only notes and contact fields enabled)
    - Client-side validation using `validators.js`; submit via `api_client/loans.createLoan` or `editLoan`
    - On success: dispatch `setCurrentLoan`, close modal, show confirmation message
    - _Requirements: 4.1, 4.2, 4.3, 4.6, 4.7, 4.8, 9.1, 9.2_

  - [x] 22.5 Write `src/js/ui_components/payment_form.js`
    - Render payment form with Payment_Amount, Payment_Date, Payment_Method fields
    - Validate amount > 0 and ≤ current_balance client-side
    - Submit via `api_client/payments.recordPayment`; on success display confirmation with receipt number; close modal and refresh loan detail
    - _Requirements: 5.1, 5.2, 5.3, 5.9, 9.1_

  - [x] 22.6 Write `src/js/ui_components/report_view.js`
    - Subscribe to `report_state`; render portfolio stats cards and report data table
    - Show "Generate Report", "Export to CSV", and "Export to Excel" buttons
    - CSV/XLSX exports trigger browser download via `api_client/reports.exportCSV` / `exportXLSX`
    - Show "Customize Columns" button that opens `column_config.js` panel
    - Show "Save as Template" and "Load Template" buttons that open `template_manager.js`
    - _Requirements: 8.1, 8.3, 8.4, 8.6, 8.7, 8.9, 16.1, 16.8, 16.18_

  - [x] 22.7 Write `src/js/ui_components/column_config.js`
    - Render list of all available columns with checkboxes and drag handles
    - Use `drag_drop.js` for reordering; update live preview on drag
    - "Apply" button dispatches `setColumnConfig` to `report_state`; "Reset" restores defaults
    - Persist current config in session via `report_state` (not `localStorage`)
    - _Requirements: 16.2, 16.3, 16.4, 16.5, 16.6, 16.7_

  - [x] 22.8 Write `src/js/ui_components/template_manager.js`
    - Render filterable list of accessible templates (filtered by access in `api_client/templates.listTemplates`)
    - Show Template_Name, Template_Type, Creator_Name (public), Creation_Date columns
    - "Load" applies template column config to `report_state`; "Edit" opens inline edit form; "Delete" calls `api_client/templates.deleteTemplate` with confirmation prompt
    - "Save as Template" form: Template_Name input (max 100 chars) + Public/Private radio — calls `createTemplate`
    - Show Edit/Delete only when user owns the template or is Admin
    - _Requirements: 16.9, 16.10, 16.17, 16.19, 16.20, 16.21, 16.23, 16.24, 16.25_

- [x] 23. Final wiring — connect all modules and end-to-end smoke test
  - [x] 23.1 Wire router to page components in `main.js`
    - Import all page components and register route handlers: `#/login` → `login_form`, `#/` → `dashboard`, `#/loans/:id` → `loan_detail`, `#/reports` → `report_view`
    - On app init: check `auth_state.isAuthenticated`; redirect to `#/login` if false
    - On `#/` and `#/reports` load: dispatch data-fetch actions through `loan_state` / `report_state` → `api_client`
    - _Requirements: 1.6, 13.1, 13.5_

  - [x] 23.2 Implement session-expiry redirect in `api_client/index.js`
    - On any 401 response, call `clearAuth()` and navigate to `#/login`
    - _Requirements: 1.6_

  - [x] 23.3 Write `test/test_integration_smoke.py`
    - Use `httpx` to run end-to-end: login → create loan → record payment → verify balance → change status → export CSV → logout
    - Assert each step returns expected HTTP status codes and response shapes
    - _Requirements: 1.4, 4.4, 5.5, 6.3, 8.5_

- [x] 24. Final checkpoint — all tests pass
  - Run full `pytest test/` suite. Verify bundle size stays within 500 KB by summing JS and CSS file sizes. Ask the user if questions arise.

---

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Property tests (Properties 1–15) use `hypothesis` with `@settings(max_examples=200)` as specified in the design
- All monetary arithmetic in the backend must use `decimal.Decimal` with `ROUND_HALF_UP` — never `float`
- The frontend must never store the JWT in `localStorage`; use `sessionStorage` only
- All SQL must use parameterized queries — string interpolation is forbidden
- Checkpoints exist to validate incremental correctness before building on top

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["2.1", "17.1", "17.2", "17.3", "17.4"] },
    { "id": 2, "tasks": ["2.2", "17.5", "18.1", "18.2", "18.3", "18.4"] },
    { "id": 3, "tasks": ["2.3", "3.1", "19.1", "19.2", "19.3", "19.4"] },
    { "id": 4, "tasks": ["3.2", "4.1", "4.2", "4.3", "4.4", "20.1"] },
    { "id": 5, "tasks": ["4.5", "5.1", "20.2", "20.3", "20.4", "20.5", "20.6"] },
    { "id": 6, "tasks": ["5.2", "5.3", "6.1", "21.1", "21.2", "21.3"] },
    { "id": 7, "tasks": ["5.4", "6.2", "7.1", "22.1"] },
    { "id": 8, "tasks": ["6.3", "6.4", "7.2", "22.2"] },
    { "id": 9, "tasks": ["6.5", "7.3", "7.4", "7.5", "9.1", "10.1", "22.3"] },
    { "id": 10, "tasks": ["9.2", "10.2", "12.1", "13.1", "22.4", "22.5"] },
    { "id": 11, "tasks": ["9.3", "9.4", "9.5", "10.3", "10.4", "12.2", "13.2", "22.6"] },
    { "id": 12, "tasks": ["12.3", "13.3", "14.1", "22.7", "22.8"] },
    { "id": 13, "tasks": ["12.4", "13.4", "13.5", "13.6", "15.1", "15.2", "15.3", "15.4"] },
    { "id": 14, "tasks": ["23.1", "23.2"] },
    { "id": 15, "tasks": ["23.3"] }
  ]
}
```
