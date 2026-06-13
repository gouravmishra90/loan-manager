# Loan Management System — Technical Design Document

## Overview

The Loan Management System (LMS) is a web-based application that enables Portfolio Managers and Admins to manage loan portfolios, process payments, generate amortization schedules, and produce configurable reports. The system follows a clean client-server architecture: a browser-based frontend communicates exclusively through a RESTful JSON API with a Python backend, backed by a relational database.

### Design Goals

- **Separation of concerns** — frontend and backend are independently deployable units with no shared code
- **Correctness** — financial calculations (amortization, balance updates) must be exact and auditable
- **Security** — JWT authentication, bcrypt password storage, parameterized queries, rate limiting
- **Maintainability** — each tier is organized into well-defined modules; no logic is scattered across layers
- **Performance** — indexed queries, server-side pagination, response caching

---

## Architecture

### System-Level Component Diagram

```mermaid
graph TB
    subgraph Browser
        UI[UI Components]
        AC[API Client]
        SM[State Management]
        UT[Utils]
    end

    subgraph Backend["Python Backend (Flask/FastAPI)"]
        AS[API Server / Routes]
        BL[Business Logic]
        DA[Data Access Layer]
        BU[Backend Utils]
    end

    subgraph Storage
        DB[(SQLite / PostgreSQL)]
        FS[File System\nConfig / Logs]
    end

    UI -->|calls| AC
    AC -->|reads/writes| SM
    SM -->|drives| UI
    UI -->|uses| UT

    AC -->|HTTPS REST/JSON| AS
    AS -->|delegates| BL
    BL -->|delegates| DA
    DA -->|SQL| DB
    BL -->|reads| FS
    AS -->|uses| BU
    BL -->|uses| BU
```

### Deployment Topology

```
┌───────────────────────────────────────────────┐
│  Browser (any modern browser)                  │
│  Static files served by a web server or CDN    │
│  index.html + CSS + JS modules (≤ 500 KB gz)   │
└────────────────┬──────────────────────────────┘
                 │  HTTPS (TLS 1.2+)
                 │  JSON REST API
┌────────────────▼──────────────────────────────┐
│  Python Backend  (Flask 3.x / FastAPI 0.x)     │
│  Listens on :8000 (or configured port)          │
│  Serves /api/v1/...                             │
└────────────────┬──────────────────────────────┘
                 │  SQL (via ORM/parameterized)
┌────────────────▼──────────────────────────────┐
│  Database  (SQLite for dev, PostgreSQL for prod)│
└───────────────────────────────────────────────┘
```

---

## Frontend Architecture

### Module Breakdown

The frontend JavaScript is organized into four top-level modules. Each module is a single ES6 module (`.js` file) or a small folder of sub-modules.

```
src/
├── index.html
├── styles/
│   ├── base.css
│   ├── components.css
│   └── layout.css
└── js/
    ├── main.js                  # Entry point — bootstraps app, registers routes
    ├── router.js                # Client-side hash/history router
    ├── ui_components/           # UI_Components module
    │   ├── dashboard.js
    │   ├── loan_detail.js
    │   ├── loan_form.js
    │   ├── payment_form.js
    │   ├── report_view.js
    │   ├── column_config.js
    │   ├── template_manager.js
    │   ├── login_form.js
    │   └── shared/
    │       ├── modal.js
    │       ├── table.js
    │       └── pagination.js
    ├── api_client/              # API_Client module
    │   ├── index.js             # Axios/fetch wrapper — injects JWT header
    │   ├── auth.js
    │   ├── loans.js
    │   ├── payments.js
    │   ├── reports.js
    │   └── templates.js
    ├── state_management/        # State_Management module
    │   ├── store.js             # Central reactive store (observer pattern)
    │   ├── auth_state.js
    │   ├── loan_state.js
    │   └── report_state.js
    └── utils/                   # Utils module
        ├── validators.js        # Client-side validation functions
        ├── formatters.js        # Currency, date formatting
        ├── drag_drop.js         # Column drag-and-drop helper
        └── error_handler.js
```

#### UI_Components

Responsible solely for rendering and capturing user events. Components read from the State_Management store and dispatch actions; they never call the API directly.

| Component | Responsibility |
|---|---|
| `dashboard.js` | Portfolio table, summary cards, filter/sort/pagination controls |
| `loan_detail.js` | Loan fields, amortization schedule table, payment history |
| `loan_form.js` | Create / edit form with client-side validation |
| `payment_form.js` | Record payment modal |
| `report_view.js` | Report table with export buttons |
| `column_config.js` | Drag-and-drop column picker |
| `template_manager.js` | Load/save/edit/delete template list |
| `login_form.js` | Login form and error display |

#### API_Client

All `fetch` / Axios calls are centralized here. Every function returns a `Promise<{ data, error }>` tuple — components never handle raw `Response` objects. The JWT token is read from `auth_state` and injected as `Authorization: Bearer <token>` automatically.

#### State_Management

A lightweight observable store (no external framework). Components subscribe to slices of state. Actions update state then trigger re-renders. Persists auth token to `sessionStorage`; all other state is in-memory.

#### Utils

Pure functions only — no side effects. `validators.js` mirrors backend validation rules so errors appear instantly in the UI before any network round-trip.

---

## Backend Architecture

### Module Breakdown

```
backend/
├── app.py                  # Application factory — creates Flask/FastAPI app
├── config.py               # Loads settings from config.yaml / env vars
├── api_server/             # API_Server module (routes only)
│   ├── auth_routes.py
│   ├── loan_routes.py
│   ├── payment_routes.py
│   ├── report_routes.py
│   ├── template_routes.py
│   ├── config_routes.py
│   └── middleware.py       # JWT validation, rate limiting, CORS
├── business_logic/         # Business_Logic module
│   ├── auth_service.py
│   ├── loan_service.py
│   ├── payment_service.py
│   ├── amortization.py     # Pure calculation engine
│   ├── report_service.py
│   ├── template_service.py
│   └── status_machine.py   # Loan status transition validator
├── data_access/            # Data_Access module
│   ├── db.py               # Connection pool / session factory
│   ├── user_repo.py
│   ├── loan_repo.py
│   ├── payment_repo.py
│   ├── audit_repo.py
│   └── template_repo.py
└── utils/                  # Backend Utils
    ├── jwt_utils.py
    ├── password_utils.py
    ├── audit_logger.py
    ├── error_codes.py
    └── export_utils.py     # CSV / Excel (openpyxl) serialization
```

#### API_Server

Route handlers validate that a valid JWT is present (via middleware), extract request data, call the corresponding Business_Logic service, then serialize the response to JSON. Route handlers contain no business logic.

#### Business_Logic

Stateless service classes / functions. Orchestrate Data_Access calls, enforce domain rules (status transitions, edit restrictions on active loans), and perform all financial calculations. This is the only layer that "knows" what a loan is.

#### Data_Access

Thin repository layer. Each repository exposes CRUD methods that emit parameterized SQL. No business logic here — only queries. Returns plain dataclass/TypedDict objects.

#### Utils (Backend)

Pure helpers shared across modules: JWT signing/verification, password hashing, structured audit logging, and export serialization.

---

## Data Models

### Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ LOANS : "manages"
    USERS ||--o{ PAYMENTS : "records"
    USERS ||--o{ AUDIT_LOGS : "actor"
    USERS ||--o{ REPORT_TEMPLATES : "creates"
    LOANS ||--o{ AMORTIZATION_SCHEDULE : "has"
    LOANS ||--o{ PAYMENTS : "receives"
    LOANS ||--o{ AUDIT_LOGS : "subject"

    USERS {
        integer user_id PK
        varchar username UK
        varchar email UK
        varchar password_hash
        varchar role
        boolean is_active
        timestamp created_at
        timestamp last_login
    }

    LOANS {
        integer loan_id PK
        integer portfolio_manager_id FK
        varchar borrower_name
        varchar borrower_email
        varchar borrower_phone
        varchar borrower_address
        decimal principal
        decimal interest_rate
        integer loan_term_months
        date start_date
        date maturity_date
        decimal current_balance
        varchar status
        date next_payment_date
        date last_payment_date
        text notes
        timestamp created_at
        timestamp updated_at
    }

    AMORTIZATION_SCHEDULE {
        integer schedule_id PK
        integer loan_id FK
        integer payment_number
        date payment_date
        decimal opening_balance
        decimal principal_payment
        decimal interest_payment
        decimal total_payment
        decimal closing_balance
        boolean is_paid
    }

    PAYMENTS {
        integer payment_id PK
        integer loan_id FK
        integer recorded_by FK
        decimal amount
        decimal principal_applied
        decimal interest_applied
        date payment_date
        varchar payment_method
        varchar receipt_number UK
        timestamp recorded_at
    }

    AUDIT_LOGS {
        integer log_id PK
        integer user_id FK
        integer loan_id FK
        varchar action
        varchar entity_type
        integer entity_id
        text old_value
        text new_value
        varchar ip_address
        timestamp timestamp
        boolean success
    }

    REPORT_TEMPLATES {
        integer template_id PK
        integer creator_user_id FK
        varchar template_name
        varchar template_type
        text column_config
        timestamp created_at
        timestamp last_modified_at
    }

    SYSTEM_CONFIG {
        integer config_id PK
        varchar config_key UK
        text config_value
        varchar data_type
        text description
        integer modified_by FK
        timestamp modified_at
    }
```

### Database Schema (SQL)

```sql
-- Users
CREATE TABLE users (
    user_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username         VARCHAR(50)  NOT NULL UNIQUE,
    email            VARCHAR(255) NOT NULL UNIQUE,
    password_hash    VARCHAR(255) NOT NULL,
    role             VARCHAR(20)  NOT NULL CHECK (role IN ('PORTFOLIO_MANAGER','ADMIN')),
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login       TIMESTAMP
);

-- Loans
CREATE TABLE loans (
    loan_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_manager_id    INTEGER NOT NULL REFERENCES users(user_id),
    borrower_name           VARCHAR(200) NOT NULL,
    borrower_email          VARCHAR(255),
    borrower_phone          VARCHAR(30),
    borrower_address        TEXT,
    principal               DECIMAL(15,2) NOT NULL CHECK (principal > 0),
    interest_rate           DECIMAL(8,4)  NOT NULL CHECK (interest_rate >= 0),
    loan_term_months        INTEGER       NOT NULL CHECK (loan_term_months > 0),
    start_date              DATE          NOT NULL,
    maturity_date           DATE          NOT NULL,
    current_balance         DECIMAL(15,2) NOT NULL,
    status                  VARCHAR(20)   NOT NULL DEFAULT 'Pending'
                                CHECK (status IN ('Pending','Approved','Active','Delinquent','Default','Paid_Off','Rejected')),
    next_payment_date       DATE,
    last_payment_date       DATE,
    notes                   TEXT,
    created_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_loans_manager   ON loans(portfolio_manager_id);
CREATE INDEX idx_loans_status    ON loans(status);
CREATE INDEX idx_loans_next_pay  ON loans(next_payment_date);

-- Amortization Schedule
CREATE TABLE amortization_schedule (
    schedule_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id          INTEGER NOT NULL REFERENCES loans(loan_id) ON DELETE CASCADE,
    payment_number   INTEGER NOT NULL,
    payment_date     DATE    NOT NULL,
    opening_balance  DECIMAL(15,2) NOT NULL,
    principal_payment DECIMAL(15,2) NOT NULL,
    interest_payment  DECIMAL(15,2) NOT NULL,
    total_payment     DECIMAL(15,2) NOT NULL,
    closing_balance   DECIMAL(15,2) NOT NULL,
    is_paid           BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (loan_id, payment_number)
);

CREATE INDEX idx_amort_loan ON amortization_schedule(loan_id);

-- Payments
CREATE TABLE payments (
    payment_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id          INTEGER NOT NULL REFERENCES loans(loan_id),
    recorded_by      INTEGER NOT NULL REFERENCES users(user_id),
    amount           DECIMAL(15,2) NOT NULL CHECK (amount > 0),
    principal_applied DECIMAL(15,2) NOT NULL,
    interest_applied  DECIMAL(15,2) NOT NULL,
    payment_date     DATE      NOT NULL,
    payment_method   VARCHAR(20) NOT NULL
                        CHECK (payment_method IN ('Cash','Check','Bank_Transfer','Credit_Card')),
    receipt_number   VARCHAR(50) NOT NULL UNIQUE,
    recorded_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_payments_loan ON payments(loan_id);

-- Audit Logs
CREATE TABLE audit_logs (
    log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER REFERENCES users(user_id),
    loan_id      INTEGER REFERENCES loans(loan_id),
    action       VARCHAR(50) NOT NULL,
    entity_type  VARCHAR(50),
    entity_id    INTEGER,
    old_value    TEXT,
    new_value    TEXT,
    ip_address   VARCHAR(45),
    timestamp    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    success      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX idx_audit_user  ON audit_logs(user_id);
CREATE INDEX idx_audit_loan  ON audit_logs(loan_id);
CREATE INDEX idx_audit_time  ON audit_logs(timestamp);

-- Report Templates
CREATE TABLE report_templates (
    template_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_user_id   INTEGER NOT NULL REFERENCES users(user_id),
    template_name     VARCHAR(100) NOT NULL,
    template_type     VARCHAR(10)  NOT NULL CHECK (template_type IN ('Public','Private')),
    column_config     TEXT NOT NULL,   -- JSON array: [{key, label, order, visible}]
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_modified_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- System Configuration
CREATE TABLE system_config (
    config_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    config_key   VARCHAR(100) NOT NULL UNIQUE,
    config_value TEXT         NOT NULL,
    data_type    VARCHAR(20)  NOT NULL,
    description  TEXT,
    modified_by  INTEGER REFERENCES users(user_id),
    modified_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO system_config (config_key, config_value, data_type, description) VALUES
    ('DEFAULT_INTEREST_RATE',      '5.0',  'float',   'Default annual interest rate (%)'),
    ('PAYMENT_DUE_DAY',            '1',    'integer', 'Day of month payments are due'),
    ('DEFAULT_LOAN_TERM_MONTHS',   '60',   'integer', 'Default loan term in months'),
    ('DELINQUENCY_THRESHOLD_DAYS', '30',   'integer', 'Days past due before marking Delinquent');
```

---

## API Endpoint Design

All endpoints are prefixed `/api/v1`. All responses return `Content-Type: application/json`. Authenticated endpoints require `Authorization: Bearer <jwt>`.

### Consistent Response Envelope

**Success:**
```json
{ "success": true, "data": { ... } }
```

**Error:**
```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "...", "fields": { "principal": "Must be greater than 0" } } }
```

### Authentication

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/auth/login` | Authenticate user, return JWT |
| POST | `/api/v1/auth/logout` | Invalidate token (server-side blocklist) |
| GET  | `/api/v1/auth/me` | Return current user profile |
| POST | `/api/v1/auth/refresh` | Issue new token before expiry |

**Login request / response:**
```json
// POST /api/v1/auth/login
// Request
{ "username": "jane.doe", "password": "s3cr3t" }

// Response 200
{
  "success": true,
  "data": {
    "token": "<jwt>",
    "expires_at": "2025-07-01T15:00:00Z",
    "user": { "user_id": 1, "username": "jane.doe", "role": "PORTFOLIO_MANAGER" }
  }
}
```

### Loans

| Method | Path | Auth | Description |
|---|---|---|---|
| GET    | `/api/v1/loans` | Any | List loans (paginated, filtered, sorted) |
| POST   | `/api/v1/loans` | Any | Create new loan |
| GET    | `/api/v1/loans/{id}` | Any | Get loan detail |
| PATCH  | `/api/v1/loans/{id}` | Any | Edit loan fields |
| DELETE | `/api/v1/loans/{id}` | Admin | Soft-delete loan |
| GET    | `/api/v1/loans/{id}/amortization` | Any | Get amortization schedule |
| POST   | `/api/v1/loans/{id}/status` | Any | Change loan status |

**GET /api/v1/loans query params:**

| Param | Type | Description |
|---|---|---|
| `page` | int | Page number (default 1) |
| `page_size` | int | Results per page (10/25/50, default 25) |
| `status` | string | Filter by status |
| `sort_by` | string | Column name |
| `sort_dir` | `asc`/`desc` | Sort direction |
| `search` | string | Borrower name substring |

**Loan creation request:**
```json
// POST /api/v1/loans
{
  "borrower_name": "Acme Corp",
  "borrower_email": "billing@acme.com",
  "borrower_phone": "+1-555-0100",
  "principal": 100000.00,
  "interest_rate": 6.5,
  "loan_term_months": 60,
  "start_date": "2025-07-01",
  "notes": "Equipment financing"
}
```

**PATCH /api/v1/loans/{id}** — Active loan restricts fields:
- `status = Active`: only `notes`, `borrower_email`, `borrower_phone`, `borrower_address` accepted
- Other statuses: all fields except `loan_id`, `created_at`

### Payments

| Method | Path | Description |
|---|---|---|
| GET  | `/api/v1/loans/{id}/payments` | List payments for a loan |
| POST | `/api/v1/loans/{id}/payments` | Record a new payment |
| GET  | `/api/v1/loans/{id}/payments/{pid}` | Get payment receipt detail |

**Payment request:**
```json
{
  "amount": 1923.50,
  "payment_date": "2025-07-01",
  "payment_method": "Bank_Transfer"
}
```

### Reports

| Method | Path | Description |
|---|---|---|
| GET  | `/api/v1/reports/portfolio` | Aggregate portfolio statistics |
| GET  | `/api/v1/reports/export/csv` | Stream CSV export |
| GET  | `/api/v1/reports/export/xlsx` | Stream Excel export |

**Export query params:** `loan_ids` (comma-separated, optional), `template_id` (optional), `columns` (comma-separated column keys, optional)

### Report Templates

| Method | Path | Description |
|---|---|---|
| GET    | `/api/v1/templates` | List visible templates |
| POST   | `/api/v1/templates` | Create template |
| GET    | `/api/v1/templates/{id}` | Get template detail |
| PATCH  | `/api/v1/templates/{id}` | Edit template |
| DELETE | `/api/v1/templates/{id}` | Delete template |

### System Configuration

| Method | Path | Auth | Description |
|---|---|---|---|
| GET    | `/api/v1/config` | Any | List all config keys |
| PATCH  | `/api/v1/config/{key}` | Admin | Update a config value |

### HTTP Status Codes Used

| Code | Meaning |
|---|---|
| 200 | OK |
| 201 | Created |
| 400 | Bad Request / Validation Error |
| 401 | Unauthenticated |
| 403 | Forbidden |
| 404 | Not Found |
| 409 | Conflict (duplicate) |
| 422 | Unprocessable Entity |
| 429 | Rate Limit Exceeded |
| 500 | Internal Server Error |

---

## Key Algorithms

### Amortization Schedule Generation

Standard fixed-payment (annuity) amortization. All monetary values are calculated using Python's `decimal.Decimal` with `ROUND_HALF_UP` to avoid floating-point drift in financial calculations.

**Monthly payment formula:**

```
M = P × [r(1+r)^n] / [(1+r)^n - 1]

Where:
  P = principal
  r = monthly_rate = annual_rate / 12 / 100
  n = loan_term_months
```

**Special cases:**
- If `r == 0` (zero-interest loan): `M = P / n`
- Final payment is adjusted to equal `closing_balance + accrued_interest` to eliminate rounding residual

**Python pseudocode (`amortization.py`):**

```python
from decimal import Decimal, ROUND_HALF_UP
from dateutil.relativedelta import relativedelta

def generate_schedule(principal, annual_rate, term_months, start_date, payment_due_day):
    P = Decimal(str(principal))
    r = Decimal(str(annual_rate)) / Decimal('1200')  # monthly rate
    n = term_months

    if r == 0:
        M = (P / n).quantize(Decimal('0.01'), ROUND_HALF_UP)
    else:
        factor = (1 + r) ** n
        M = (P * r * factor / (factor - 1)).quantize(Decimal('0.01'), ROUND_HALF_UP)

    schedule = []
    balance = P
    pay_date = start_date.replace(day=payment_due_day)
    if pay_date <= start_date:
        pay_date += relativedelta(months=1)

    for i in range(1, n + 1):
        interest = (balance * r).quantize(Decimal('0.01'), ROUND_HALF_UP)
        is_last = (i == n)
        if is_last:
            principal_pmt = balance
            total = balance + interest
        else:
            principal_pmt = M - interest
            total = M
        closing = balance - principal_pmt

        schedule.append({
            'payment_number':   i,
            'payment_date':     pay_date,
            'opening_balance':  balance,
            'interest_payment': interest,
            'principal_payment': principal_pmt,
            'total_payment':    total,
            'closing_balance':  closing,
            'is_paid':          False,
        })
        balance = closing
        pay_date += relativedelta(months=1)

    return schedule
```

**Payment application algorithm (`payment_service.py`):**

```python
def apply_payment(loan, amount, payment_date):
    # 1. Calculate interest accrued since last payment date
    days_elapsed = (payment_date - loan.last_payment_date).days
    daily_rate = loan.interest_rate / Decimal('36500')
    accrued_interest = (loan.current_balance * daily_rate * days_elapsed)
                        .quantize(Decimal('0.01'), ROUND_HALF_UP)

    interest_applied  = min(accrued_interest, amount)
    principal_applied = amount - interest_applied

    new_balance = loan.current_balance - principal_applied

    # 2. Update loan balance and dates
    # 3. Mark schedule rows as paid
    # 4. If new_balance <= 0: set status = Paid_Off
    # 5. Emit audit log entry
```

### Loan Status Transition State Machine

The valid transitions are encoded as a directed graph. `status_machine.py` exposes a single function `is_valid_transition(from_status, to_status) -> bool`.

```mermaid
stateDiagram-v2
    [*] --> Pending : loan created
    Pending --> Approved : approve
    Pending --> Rejected : reject
    Approved --> Active : activate
    Active --> Delinquent : missed payment
    Active --> Paid_Off : final payment
    Active --> Default : declare default
    Delinquent --> Active : payment received
    Delinquent --> Default : escalate
    Rejected --> [*]
    Paid_Off --> [*]
    Default --> [*]
```

```python
VALID_TRANSITIONS = {
    'Pending':    {'Approved', 'Rejected'},
    'Approved':   {'Active'},
    'Active':     {'Delinquent', 'Default', 'Paid_Off'},
    'Delinquent': {'Active', 'Default'},
    'Rejected':   set(),
    'Paid_Off':   set(),
    'Default':    set(),
}

def is_valid_transition(from_status: str, to_status: str) -> bool:
    return to_status in VALID_TRANSITIONS.get(from_status, set())
```

---

## Components and Interfaces

### Business Logic Service Interfaces

```python
# loan_service.py
class LoanService:
    def list_loans(user_id, role, filters, pagination) -> PagedResult[Loan]
    def get_loan(loan_id, user_id, role) -> Loan
    def create_loan(user_id, payload: CreateLoanDTO) -> Loan
    def edit_loan(loan_id, user_id, role, payload: EditLoanDTO) -> Loan
    def change_status(loan_id, user_id, role, new_status: str) -> Loan

# payment_service.py
class PaymentService:
    def record_payment(loan_id, user_id, payload: RecordPaymentDTO) -> Payment

# amortization.py (pure functions — no DB access)
def generate_schedule(principal, annual_rate, term_months, start_date, payment_due_day) -> list[ScheduleRow]
def recalculate_remaining(loan, payments_to_date) -> list[ScheduleRow]

# report_service.py
class ReportService:
    def portfolio_stats(user_id, role) -> PortfolioStats
    def export_csv(user_id, role, loan_ids, columns) -> bytes
    def export_xlsx(user_id, role, loan_ids, columns) -> bytes

# template_service.py
class TemplateService:
    def list_templates(user_id, role) -> list[Template]
    def create_template(user_id, payload: CreateTemplateDTO) -> Template
    def update_template(template_id, user_id, role, payload) -> Template
    def delete_template(template_id, user_id, role) -> None
    def get_template(template_id, user_id, role) -> Template
```

### Data Transfer Objects (DTOs)

```python
@dataclass
class CreateLoanDTO:
    borrower_name: str
    borrower_email: Optional[str]
    borrower_phone: Optional[str]
    principal: Decimal
    interest_rate: Decimal
    loan_term_months: int
    start_date: date
    notes: Optional[str]

@dataclass
class RecordPaymentDTO:
    amount: Decimal
    payment_date: date
    payment_method: str   # 'Cash' | 'Check' | 'Bank_Transfer' | 'Credit_Card'

@dataclass
class CreateTemplateDTO:
    template_name: str
    template_type: str    # 'Public' | 'Private'
    column_config: list[ColumnConfigItem]

@dataclass
class ColumnConfigItem:
    key: str
    label: str
    order: int
    visible: bool
```

---

## Report Template Storage Design

Templates are stored in the `report_templates` table. The `column_config` column stores a JSON array:

```json
[
  { "key": "loan_id",        "label": "Loan ID",        "order": 0, "visible": true },
  { "key": "borrower_name",  "label": "Borrower",       "order": 1, "visible": true },
  { "key": "principal",      "label": "Principal",      "order": 2, "visible": true },
  { "key": "interest_rate",  "label": "Rate (%)",       "order": 3, "visible": false },
  { "key": "current_balance","label": "Balance",        "order": 4, "visible": true },
  { "key": "status",         "label": "Status",         "order": 5, "visible": true },
  { "key": "next_payment_date","label": "Next Payment", "order": 6, "visible": true }
]
```

**Access control logic** (`template_service.py`):

```python
def can_view(user_id, role, template) -> bool:
    if role == 'ADMIN':
        return True
    if template.template_type == 'Public':
        return True
    # Private: only creator
    return template.creator_user_id == user_id

def can_modify(user_id, role, template) -> bool:
    if role == 'ADMIN':
        return True
    return template.creator_user_id == user_id
```

The `GET /api/v1/templates` query filters at the SQL level for efficiency:

```sql
SELECT * FROM report_templates
WHERE template_type = 'Public'
   OR creator_user_id = :user_id
   OR :role = 'ADMIN'
ORDER BY last_modified_at DESC;
```

---

## Security Design

### Authentication Flow

```
Browser                    Backend
  │                           │
  │  POST /auth/login         │
  │  {username, password} ──► │  1. Look up user by username
  │                           │  2. bcrypt.verify(password, hash)
  │                           │  3. If valid: sign JWT (HS256 or RS256)
  │                           │     payload: {sub: user_id, role, exp}
  │  ◄── {token, expires_at} ─│  4. Store token metadata in blocklist table
  │                           │
  │  (subsequent requests)    │
  │  Authorization: Bearer T ►│  5. Verify JWT signature + expiry
  │                           │  6. Check token NOT in blocklist
  │                           │  7. Attach user context to request
```

### JWT Configuration

| Parameter | Value | Rationale |
|---|---|---|
| Algorithm | HS256 (or RS256 for multi-service) | Industry standard |
| Expiry | 8 hours | Balances security and usability |
| Claims | `sub`, `role`, `jti`, `iat`, `exp` | `jti` enables token revocation |
| Secret | 256-bit random, from env var `JWT_SECRET` | Never committed to source |

### Password Storage

```python
import bcrypt

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=12)).decode()

def verify_password(plain: str, stored_hash: str) -> bool:
    return bcrypt.checkpw(plain.encode(), stored_hash.encode())
```

### Rate Limiting

Token bucket algorithm, tracked per `user_id` (authenticated) or `ip` (unauthenticated). Implementation via `Flask-Limiter` or `slowapi` (FastAPI):

- **Authenticated endpoints**: 100 req/min per user
- **Login endpoint**: 10 attempts/min per IP (brute-force protection)

### Input Sanitization and SQL Injection Prevention

- All SQL uses parameterized queries (SQLAlchemy ORM or raw `cursor.execute(sql, params)` — never string interpolation)
- All string inputs are stripped of leading/trailing whitespace before validation
- Output encoding handled by JSON serializer (no raw HTML injection vector from API)
- Frontend uses `textContent` / `innerText` assignments (never `innerHTML`) for user-supplied data

### Sensitive Data Handling

- Passwords, tokens, and full card numbers are never logged
- Audit log stores action descriptions, not raw credential values
- `SYSTEM_CONFIG` values for sensitive keys masked in API responses

---

## Error Handling

### Error Code Taxonomy

| Code | HTTP Status | Meaning |
|---|---|---|
| `AUTH_INVALID_CREDENTIALS` | 401 | Wrong username or password |
| `AUTH_TOKEN_EXPIRED` | 401 | JWT has expired |
| `AUTH_TOKEN_INVALID` | 401 | JWT signature invalid or revoked |
| `AUTHZ_FORBIDDEN` | 403 | Valid user, insufficient permissions |
| `VALIDATION_ERROR` | 400 | Input validation failed (with `fields` map) |
| `NOT_FOUND` | 404 | Requested resource does not exist |
| `CONFLICT` | 409 | Duplicate unique constraint (e.g., template name) |
| `STATUS_TRANSITION_INVALID` | 422 | Attempted illegal loan status change |
| `PAYMENT_EXCEEDS_BALANCE` | 422 | Payment amount > current balance |
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests |
| `INTERNAL_ERROR` | 500 | Unhandled server error (includes `error_id` for support) |

### Transaction Rollback

All loan creation, payment processing, and status updates execute within a database transaction:

```python
with db.session.begin():
    loan_repo.update(loan)
    amort_repo.mark_paid(schedule_id)
    audit_repo.log(...)
    payment_repo.insert(payment)
# Auto-commit on success, auto-rollback on exception
```

---

## Technology Stack

| Component | Choice | Rationale |
|---|---|---|
| Frontend language | Vanilla ES6+ JS modules | No framework overhead; keeps bundle ≤ 500 KB gzipped |
| CSS | Plain CSS with custom properties | Consistent theming without preprocessor tooling |
| Backend framework | FastAPI (Python 3.11+) | Async support, auto-generates OpenAPI/Swagger docs, type-annotated |
| ORM / DB access | SQLAlchemy 2.x Core (not ORM) | Parameterized queries, dialect-agnostic, explicit control |
| Database (dev) | SQLite 3 | Zero-config, file-based, sufficient for development |
| Database (prod) | PostgreSQL 15+ | ACID, connection pooling, index support at scale |
| Password hashing | bcrypt (via `passlib`) | Industry standard, configurable cost factor |
| JWT | `python-jose` or `PyJWT` | Lightweight, well-audited |
| Rate limiting | `slowapi` | FastAPI-native, Redis-optional |
| Excel export | `openpyxl` | Already in project dependencies; .xlsx native |
| CSV export | Python `csv` stdlib | No extra dependency |
| Decimal arithmetic | Python `decimal.Decimal` | Avoids IEEE 754 drift in financial calculations |
| Date arithmetic | `python-dateutil` | Reliable relativedelta for monthly payment dates |
| API documentation | OpenAPI (built into FastAPI) | Auto-generated, no manual maintenance |
| Testing (backend) | `pytest` + `hypothesis` | hypothesis for property-based tests |
| Testing (frontend) | Manual + browser console | Sufficient for vanilla JS; no build toolchain needed |

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Amortization Schedule Balance Chain

*For any* valid loan (principal > 0, interest rate ≥ 0, term ≥ 1 month), the closing balance of each schedule row must equal the opening balance of the next row, and the closing balance of the final row must equal exactly $0.00 (within $0.01 rounding tolerance).

**Validates: Requirements 7.2, 7.3, 7.4**

### Property 2: Amortization Schedule Principal Conservation

*For any* valid loan, the sum of all `principal_payment` values across the generated amortization schedule must equal the original `principal` (within $0.01 rounding tolerance).

**Validates: Requirements 7.3, 7.4**

### Property 3: Amortization Equal Non-Final Payments

*For any* loan with a non-zero interest rate and term > 1 month, all rows except the final row of the generated amortization schedule must have equal `total_payment` values (within $0.01 tolerance).

**Validates: Requirements 7.3**

### Property 4: Payment Application — Balance Reduction and Decomposition

*For any* active loan with positive current balance, applying a valid payment (0 < amount ≤ current_balance) must strictly decrease current_balance, and the payment's `principal_applied` plus `interest_applied` must equal the payment `amount` exactly.

**Validates: Requirements 5.3, 5.5, 5.6**

### Property 5: Final Payment Triggers Paid-Off Status

*For any* loan, when a payment brings `current_balance` to zero or below, the loan `status` must automatically transition to `Paid_Off` and no further balance must remain.

**Validates: Requirements 5.8, 7.4**

### Property 6: Status Transition Enforcement

*For any* loan status `S` and any target status `T`, if `(S, T)` is not in the defined valid transition set, then the backend must reject the transition request with an error response and the loan status must remain `S` unchanged.

**Validates: Requirements 6.2, 6.3, 6.4**

### Property 7: State-Changing Operations Produce Audit Log Entries

*For any* create, update, delete, or status-change operation on a loan or template — whether it succeeds or fails authentication/authorization — an audit log entry must be written capturing the user, action, entity, and timestamp.

**Validates: Requirements 6.5, 11.5**

### Property 8: Edit Restriction on Active Loans

*For any* loan with `status = Active`, a PATCH request that includes any field other than `notes`, `borrower_email`, `borrower_phone`, or `borrower_address` must be rejected with an error, and the restricted field value must remain unchanged in the database.

**Validates: Requirements 4.8**

### Property 9: Private Template Access Control

*For any* private template created by user A, any authenticated user B who (a) does not have role `ADMIN` and (b) is not user A must receive an empty result (template not included) from `GET /api/v1/templates` and a 403 Forbidden from `GET /api/v1/templates/{id}`, `PATCH /api/v1/templates/{id}`, and `DELETE /api/v1/templates/{id}`.

**Validates: Requirements 16.14, 16.15, 16.28**

### Property 10: Admin Template Full Access

*For any* report template in the system — Public or Private, any creator — a user with role `ADMIN` must receive it in the template list and must be able to retrieve, edit, and delete it without a 403 response.

**Validates: Requirements 16.16, 16.24**

### Property 11: Template Column Config Round-Trip

*For any* column configuration (any ordered subset of available columns, any visibility flags), saving it as a template and retrieving that template must return an identical `column_config` array (same keys, same order, same visibility values).

**Validates: Requirements 16.11, 16.21**

### Property 12: Report Export Row Count Invariant

*For any* set of loans selected for export, both CSV and XLSX exports must contain exactly one header row plus one data row per selected loan — no missing loans and no duplicate rows.

**Validates: Requirements 8.5, 8.8**

### Property 13: Payment Validation Boundary Enforcement

*For any* loan and any payment amount that is ≤ 0 or > current_balance, the backend must reject the payment with an error response and the loan's current_balance must remain unchanged.

**Validates: Requirements 5.3, 5.4**

### Property 14: JWT Authentication Round-Trip

*For any* valid user credential pair, a successful login must produce a JWT that (a) passes signature verification, (b) carries the correct `role` and `user_id`, and (c) has an expiry exactly 8 hours from issuance. After logout, the same token must be rejected on any authenticated endpoint.

**Validates: Requirements 1.4, 1.7, 12.3**

### Property 15: Transaction Atomicity

*For any* multi-step operation (loan creation + schedule generation, payment recording + balance update + receipt creation), if any step fails, the database must roll back to the state before the operation began — no partial writes visible to subsequent reads.

**Validates: Requirements 9.7, 11.3**

---

## Testing Strategy

### Dual Testing Approach

The testing strategy combines property-based tests for the financial calculation engine and business rules, plus example-based unit tests for specific scenarios and integration tests for API endpoints.

### Property-Based Testing

**Library:** `hypothesis` (Python)  
**Configuration:** minimum 100 iterations per test (`settings(max_examples=100)`)  
**Tag format:** `# Feature: loan-management-system, Property N: <property_text>`

**Properties 1–3** target the pure `generate_schedule()` function in `amortization.py`. These are ideal for hypothesis: input variation (principal, rate, term) meaningfully exercises edge cases — very short terms (1 month), zero-rate loans, large principals, odd rounding scenarios.

**Properties 4–5** target `payment_service.apply_payment()`. Hypothesis generates random loan states and payment amounts.

**Property 6** targets `status_machine.is_valid_transition()`. Hypothesis generates all status string combinations from a fixed enum.

**Property 7** tests that audit entries are written for every operation — hypothesis generates random operation payloads.

**Properties 8–10** target access-control logic in `template_service.py`. Hypothesis generates random user/role/template ownership combinations.

**Property 11** is a JSON round-trip test on `column_config` serialization.

**Properties 12–15** test export counting, payment boundary validation, JWT lifecycle, and transaction atomicity — hypothesis generates random loan lists, amounts, and credentials.

**Example test structure:**

```python
from hypothesis import given, settings
from hypothesis import strategies as st
from decimal import Decimal
from datetime import date

# Feature: loan-management-system, Property 1: amortization schedule balance chain
@given(
    principal   = st.decimals(min_value='100.00', max_value='10000000.00', places=2),
    annual_rate = st.decimals(min_value='0.00',   max_value='50.00',       places=4),
    term_months = st.integers(min_value=1, max_value=360),
)
@settings(max_examples=200)
def test_amortization_balance_chain(principal, annual_rate, term_months):
    schedule = generate_schedule(principal, annual_rate, term_months,
                                  date(2025, 1, 1), payment_due_day=1)
    for i in range(len(schedule) - 1):
        assert schedule[i]['closing_balance'] == schedule[i+1]['opening_balance']
    assert abs(schedule[-1]['closing_balance']) <= Decimal('0.01')

# Feature: loan-management-system, Property 6: status transition enforcement
@given(
    from_status = st.sampled_from(['Pending','Approved','Active','Delinquent','Default','Paid_Off','Rejected']),
    to_status   = st.sampled_from(['Pending','Approved','Active','Delinquent','Default','Paid_Off','Rejected']),
)
@settings(max_examples=200)
def test_invalid_transitions_rejected(from_status, to_status):
    if not is_valid_transition(from_status, to_status):
        result = loan_service.change_status(loan_id=..., new_status=to_status)
        assert result.error is not None
        assert loan_repo.get_status(loan_id=...) == from_status
```

### Unit Tests

- Specific amortization examples with known correct values (cross-validated against Excel PMT function)
- Each valid status transition and each invalid transition
- JWT generation and expiry validation
- bcrypt round-trip password verification
- Template visibility edge cases (creator vs. non-creator, Admin override)
- Payment validation boundary conditions (amount = 0, amount > balance, amount = exact balance)

### Integration Tests

- Full API flow: create loan → record payment → verify balance update
- Export endpoints: verify CSV/XLSX response headers and row counts
- Rate limiting: exceed 100 req/min threshold and verify 429 response
- Auth: expired token returns 401; revoked token returns 401

### Frontend Testing

- Manual smoke tests for all pages across the three supported viewports (desktop, tablet, mobile)
- Browser developer tools used to verify JWT is not stored in `localStorage` (must be `sessionStorage`)
- Manual drag-and-drop column reordering verification
