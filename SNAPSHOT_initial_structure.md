# Loan Calculator - Initial Structure Snapshot
**Date**: June 7, 2026  
**Time**: 2026-06-07

---

## Project Overview
A full-stack Loan Management System with:
- **Backend**: FastAPI (Python) with SQLAlchemy ORM
- **Frontend**: Vanilla JavaScript with HTML/CSS
- **Database**: SQLite (development), PostgreSQL-ready (production)

---

## Technology Stack

### Backend
- **Framework**: FastAPI 0.111.0
- **Server**: Uvicorn 0.29.0
- **ORM**: SQLAlchemy 2.0.50
- **Authentication**: JWT with python-jose, bcrypt for passwords
- **Database**: SQLite (default)

### Frontend
- **Framework**: Vanilla JavaScript (no build tool)
- **Styling**: CSS
- **API Client**: Fetch API

---

## Directory Structure

```
loan calculator/
├── backend/
│   ├── app.py                    # FastAPI app setup
│   ├── config.py                 # Configuration loader
│   ├── run.py                    # Entry point
│   ├── requirements.txt           # Python dependencies
│   ├── api_server/               # Route handlers
│   │   ├── auth_routes.py
│   │   ├── loan_routes.py
│   │   ├── payment_routes.py
│   │   ├── report_routes.py
│   │   ├── template_routes.py
│   │   ├── config_routes.py
│   │   └── middleware.py
│   ├── business_logic/           # Service layer
│   │   ├── auth_service.py
│   │   ├── loan_service.py
│   │   ├── payment_service.py
│   │   ├── report_service.py
│   │   ├── template_service.py
│   │   ├── amortization.py
│   │   └── status_machine.py
│   ├── data_access/              # Database layer
│   │   ├── db.py
│   │   ├── schema.sql
│   │   ├── init_db.py
│   │   ├── user_repo.py
│   │   ├── loan_repo.py
│   │   ├── payment_repo.py
│   │   ├── amort_repo.py
│   │   └── template_repo.py
│   └── utils/                    # Utilities
│       ├── jwt_utils.py
│       ├── password_utils.py
│       ├── error_codes.py
│       ├── audit_logger.py
│       └── export_utils.py
├── src/                          # Frontend
│   ├── index.html
│   ├── js/
│   │   ├── main.js
│   │   ├── router.js
│   │   ├── api_client/           # API communication
│   │   ├── state_management/     # State management
│   │   └── ui_components/        # UI components
│   └── styles/                   # CSS
├── test/                         # Test suite
├── config.yaml                   # Configuration file
└── loan_management.db            # SQLite database (auto-created)
```

---

## Database Schema

### Key Tables
1. **users** - User accounts with roles
   - Roles: `PORTFOLIO_MANAGER`, `ADMIN`
   - Fields: user_id, username, email, password_hash, role, is_active, created_at, last_login

2. **loans** - Loan records
   - Managed by portfolio managers
   - Status: Pending, Approved, Active, Delinquent, Default, Paid_Off, Rejected
   - Tracks principal, interest rate, term, balances

3. **amortization_schedule** - Payment schedules
   - Auto-generated per loan
   - Tracks payment number, dates, principal/interest breakdown

4. **payments** - Payment records
   - Records actual payments made
   - Links to loans and payment methods

5. **audit_logs** - Audit trail
   - All user actions tracked

6. **report_templates** - Custom report configurations
   - Public or private templates

---

## Running the Project

### Backend
```powershell
cd d:\projects\loan calculator
python -m backend.run
```
- Runs on `http://localhost:8000`
- API Docs: `http://localhost:8000/docs`

### Frontend
```powershell
cd d:\projects\loan calculator\src
python -m http.server 3000
```
- Runs on `http://localhost:3000`

---

## Authentication & Authorization

### User Roles
- **PORTFOLIO_MANAGER**: Can manage loans, record payments, view reports
- **ADMIN**: Full system access, user management, configuration

### Auth Flow
1. User logs in with username/password → `/api/v1/auth/login`
2. Backend returns JWT token (8-hour expiry)
3. Frontend stores token, includes in Authorization header
4. Backend validates token on protected endpoints
5. User can logout, token added to blocklist

---

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Current user profile

### Loans
- `GET /api/v1/loans` - List loans
- `POST /api/v1/loans` - Create loan
- `GET /api/v1/loans/{id}` - Loan details
- `PUT /api/v1/loans/{id}` - Update loan

### Payments
- `GET /api/v1/payments` - List payments
- `POST /api/v1/payments` - Record payment

### Reports
- `GET /api/v1/reports` - Generate reports
- `GET /api/v1/templates` - List templates

### Configuration
- `GET /api/v1/config` - System settings

---

## User Onboarding

### Current Status
- No self-registration endpoint
- Users must be added directly to database

### To Add a User
```python
from backend.data_access.db import engine
from backend.utils.password_utils import hash_password
from sqlalchemy import text

password_hash = hash_password("SecurePassword123")

with engine.connect() as conn:
    conn.execute(
        text("""
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES (:username, :email, :password_hash, :role, TRUE)
        """),
        {
            "username": "john_doe",
            "email": "john@example.com",
            "password_hash": password_hash,
            "role": "PORTFOLIO_MANAGER",
        }
    )
    conn.commit()
```

---

## Configuration

### config.yaml
```yaml
DATABASE_URL: "sqlite:///./loan_management.db"
JWT_SECRET: "change-me-in-production"
JWT_EXPIRE_HOURS: 8
RATE_LIMIT_PER_MIN: 100
PORT: 8000
DEBUG: false
CORS_ORIGINS:
  - "http://localhost:3000"
  - "http://localhost:8000"
```

### Environment Variables
All config values can be overridden via environment variables with the same name.

---

## Key Features Implemented

✅ User authentication with JWT  
✅ Role-based access control  
✅ Loan management (CRUD)  
✅ Amortization schedule generation  
✅ Payment tracking  
✅ Audit logging  
✅ Custom report templates  
✅ Token blocklist for logout  
✅ Rate limiting  
✅ Error handling  
✅ CORS support  

---

## Development Notes

### Database Initialization
```powershell
python -m backend.data_access.init_db
```

### Running Tests
```powershell
pytest test/
```

### Password Hashing
- Uses bcrypt with salt rounds
- `hash_password(plain_text)` - Hash a password
- `verify_password(plain_text, hash)` - Verify a password

### JWT Token Structure
- Subject: user_id
- Role: user role
- JTI: unique token identifier (for blocklist)
- Expiry: 8 hours

---

## Next Steps / TODO

- [ ] Implement user registration endpoint (admin-only)
- [ ] Add more detailed loan analytics
- [ ] Implement bulk payment import
- [ ] Add email notifications
- [ ] Create comprehensive frontend UI
- [ ] Add API rate limiting per user
- [ ] Implement two-factor authentication

---

**Snapshot Created**: 2026-06-07  
**Project Status**: Initial setup complete, backend running, database functional
