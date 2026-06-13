# Loan Management System

A full-stack Loan Management System built around a **borrower portfolio-centric model**. Each borrower has a single master profile with multiple loans linked to it. The dashboard displays portfolio-level statistics including Future Value (FV) calculations.

All monetary values are displayed in **Indian Rupees (₹)**.

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12+, FastAPI 0.111, SQLAlchemy 2.0 |
| Server | Uvicorn |
| Database | SQLite (development), PostgreSQL-ready (production) |
| Auth | JWT (python-jose), bcrypt passwords |
| Frontend | Vanilla JavaScript, HTML, CSS (no build tool required) |

---

## Prerequisites

- **Python 3.12+** installed and available on PATH
- **pip** (Python package manager)
- A modern web browser

---

## Installation

### 1. Clone the repository

```bash
cd d:\projects
git clone <repository-url> "loan calculator"
cd "loan calculator"
```

### 2. Install Python dependencies

```bash
pip install -r backend/requirements.txt
```

### 3. Initialize the database

```bash
python -m backend.data_access.init_db
```

This creates the `loan_management.db` SQLite file in the project root with all required tables.

### 4. Run the migration (if upgrading from an older version)

```bash
python -m backend.data_access.migrate_borrowers
```

This adds the `borrowers` table, links existing loans to borrower records, and adds the `interest_rate_frequency` column.

---

## Running the Application

### Start the Backend API Server

```bash
cd "d:\projects\loan calculator"
python -m backend.run
```

The API server starts at: **http://localhost:8000**

- API Documentation (Swagger): http://localhost:8000/api/docs
- Health Check: http://localhost:8000/health

### Start the Frontend

```bash
cd "d:\projects\loan calculator\src"
python -m http.server 3000
```

The frontend is available at: **http://localhost:3000**

---

## Configuration

Configuration is loaded from `config.yaml` at the project root. All values can be overridden via environment variables.

| Key | Default | Description |
|-----|---------|-------------|
| `DATABASE_URL` | `sqlite:///./loan_management.db` | Database connection string |
| `JWT_SECRET` | `change-me-in-production` | Secret key for JWT token signing |
| `JWT_EXPIRE_HOURS` | `8` | Token expiry time in hours |
| `RATE_LIMIT_PER_MIN` | `100` | API rate limit per IP per minute |
| `PORT` | `8000` | Backend server port |
| `DEBUG` | `false` | Enable debug mode |
| `CORS_ORIGINS` | `localhost:3000, localhost:8000` | Allowed CORS origins |

---

## User Roles

| Role | Permissions |
|------|------------|
| **ADMIN** | Full system access, user management, create/edit/delete loans |
| **PORTFOLIO_MANAGER** | Manage own loans, record payments, view reports, edit loan term |

---

## Creating the First User

Since there is no self-registration, the first user must be created via script:

```bash
python -c "
from backend.data_access.db import engine
from backend.utils.password_utils import hash_password
from sqlalchemy import text

pw = hash_password('YourSecurePassword123')
with engine.connect() as conn:
    conn.execute(text('''
        INSERT INTO users (username, email, password_hash, role, is_active)
        VALUES ('admin', 'admin@company.com', :pw, 'ADMIN', TRUE)
    '''), {'pw': pw})
    conn.commit()
print('Admin user created.')
"
```

After the first ADMIN user is created, additional users can be onboarded via the **New User** button in the application UI (visible to admins only).

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/login` | Login, returns JWT token |
| POST | `/api/v1/auth/logout` | Logout, invalidates token |
| GET | `/api/v1/auth/me` | Current user profile |

### Users (Admin Only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/users/` | Create new user |
| GET | `/api/v1/users/` | List all users |
| PUT | `/api/v1/users/{id}/role` | Update user role |

### Borrowers
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/borrowers/` | List borrower portfolios with stats & FV |
| GET | `/api/v1/borrowers/{id}` | Borrower portfolio detail with loans |
| GET | `/api/v1/borrowers/search?q=name` | Search borrowers (autocomplete) |
| POST | `/api/v1/borrowers/` | Create new borrower |

### Loans
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/loans/` | List loans (paginated, filterable) |
| POST | `/api/v1/loans/` | Create loan (links to borrower) |
| GET | `/api/v1/loans/{id}` | Loan details |
| PATCH | `/api/v1/loans/{id}` | Edit loan |
| DELETE | `/api/v1/loans/{id}` | Soft-delete loan (admin only) |
| POST | `/api/v1/loans/{id}/status` | Change loan status |
| GET | `/api/v1/loans/{id}/amortization` | Amortization schedule |

### Payments
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/loans/{id}/payments` | List payments for loan |
| POST | `/api/v1/loans/{id}/payments` | Record a payment |

### Reports
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/reports/portfolio` | Portfolio summary stats |
| GET | `/api/v1/reports/export/csv` | Export loans as CSV |
| GET | `/api/v1/reports/export/xlsx` | Export loans as Excel |

---

## Key Features

### Borrower Portfolio Model
- One master record per borrower (unique Borrower ID)
- Multiple loans linked to a single borrower
- Portfolio-level dashboard with aggregated statistics

### Loan Creation
- **Existing Borrower**: Searchable dropdown, auto-populates fields, allows modifications
- **New Borrower**: Standard form, auto-creates borrower record
- **Interest Rate Frequency**: Choose between Monthly or Annual rate

### Future Value Calculation
Displayed on the dashboard for each borrower portfolio:

```
FV = Principal × (1 + Rate / n)^(n × Time)
```

Where:
- Principal = Loan amount
- Rate = Annual interest rate (converted if monthly)
- n = Compounding frequency (12 for monthly)
- Time = Loan duration in years

### Currency
All amounts displayed in **₹ (INR)** with Indian numbering format (e.g., ₹1,00,000.00).

### User Management
Admins can onboard new users directly from the application UI without database access.

---

## Running Tests

```bash
python -m pytest test/ -v
```

All tests use an in-memory SQLite database and do not affect production data.

---

## Project Structure

```
loan calculator/
├── backend/
│   ├── app.py                      # FastAPI application factory
│   ├── config.py                   # Configuration loader
│   ├── run.py                      # Entry point (uvicorn)
│   ├── requirements.txt            # Python dependencies
│   ├── api_server/                 # Route handlers
│   │   ├── auth_routes.py          # Authentication endpoints
│   │   ├── borrower_routes.py      # Borrower portfolio endpoints
│   │   ├── loan_routes.py          # Loan CRUD endpoints
│   │   ├── payment_routes.py       # Payment endpoints
│   │   ├── report_routes.py        # Report/export endpoints
│   │   ├── users_routes.py         # User management (admin)
│   │   └── middleware.py           # Auth/role dependencies
│   ├── business_logic/             # Service layer
│   │   ├── amortization.py         # Amortization schedule engine
│   │   ├── auth_service.py         # Authentication logic
│   │   ├── borrower_service.py     # Borrower portfolio + FV calc
│   │   ├── loan_service.py         # Loan CRUD + status machine
│   │   ├── payment_service.py      # Payment processing
│   │   ├── user_service.py         # User management logic
│   │   └── status_machine.py       # Loan status transitions
│   ├── data_access/                # Database layer
│   │   ├── db.py                   # Engine + session management
│   │   ├── schema.sql              # Database schema
│   │   ├── init_db.py              # Schema initialization
│   │   ├── migrate_borrowers.py    # Migration: add borrower model
│   │   ├── borrower_repo.py        # Borrower queries
│   │   ├── loan_repo.py            # Loan queries
│   │   ├── payment_repo.py         # Payment queries
│   │   └── user_repo.py            # User queries
│   └── utils/                      # Utilities
│       ├── jwt_utils.py            # JWT encode/decode
│       ├── password_utils.py       # bcrypt hashing
│       ├── error_codes.py          # Standardized error codes
│       ├── audit_logger.py         # Audit trail logging
│       └── export_utils.py         # CSV/XLSX export helpers
├── src/                            # Frontend
│   ├── index.html                  # Entry HTML
│   ├── js/
│   │   ├── main.js                 # App bootstrap + routes
│   │   ├── router.js               # Hash-based SPA router
│   │   ├── api_client/             # API communication
│   │   │   ├── index.js            # Fetch wrapper
│   │   │   ├── borrowers.js        # Borrower API
│   │   │   ├── loans.js            # Loans API
│   │   │   ├── users.js            # User management API
│   │   │   └── ...
│   │   ├── state_management/       # Reactive state stores
│   │   │   ├── store.js            # Observable store factory
│   │   │   ├── auth_state.js       # Auth token/user state
│   │   │   ├── borrower_state.js   # Borrower portfolio state
│   │   │   └── loan_state.js       # Loan list state
│   │   ├── ui_components/          # UI components
│   │   │   ├── dashboard.js        # Portfolio dashboard
│   │   │   ├── borrower_portfolio.js # Borrower detail view
│   │   │   ├── borrower_selector.js  # Existing/New borrower tabs
│   │   │   ├── admin_user_onboarding.js # Admin user creation
│   │   │   ├── loan_form.js        # Loan create/edit modal
│   │   │   ├── loan_detail.js      # Loan detail page
│   │   │   └── shared/             # Reusable components
│   │   └── utils/                  # Frontend utilities
│   │       ├── formatters.js       # INR currency, dates, FV
│   │       ├── validators.js       # Client-side validation
│   │       └── error_handler.js    # Toast/field error display
│   └── styles/                     # CSS
│       ├── base.css                # Variables, reset
│       ├── components.css          # Buttons, forms, cards
│       └── layout.css              # Page layout
├── test/                           # Test suite
├── config.yaml                     # Application configuration
└── loan_management.db              # SQLite database (auto-created)
```

---

## Database Schema

### Key Tables

| Table | Purpose |
|-------|---------|
| `borrowers` | Master record per unique borrower |
| `users` | User accounts (ADMIN, PORTFOLIO_MANAGER) |
| `loans` | Loan records linked to borrowers |
| `amortization_schedule` | Payment schedules per loan |
| `payments` | Actual payment records |
| `audit_logs` | Complete audit trail |
| `token_blocklist` | Revoked JWT tokens |

### Loan Status Flow

```
Pending → Approved → Active → Paid_Off
                  ↘ Rejected    ↘ Delinquent → Default
```

---

## Troubleshooting

### "Module not found" errors
Ensure you're running commands from the project root directory (`d:\projects\loan calculator`).

### Database locked
Stop any running instances of the backend before running migrations.

### Frontend not loading
Make sure both backend (port 8000) and frontend (port 3000) servers are running. Check browser console for CORS errors.

### Token expired
JWT tokens expire after 8 hours. Re-login to get a new token.

---

## License

Internal project — all rights reserved.
