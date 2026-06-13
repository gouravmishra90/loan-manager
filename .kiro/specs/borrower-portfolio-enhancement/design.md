---
title: "Borrower Portfolio Enhancement - Design"
description: "Technical design for borrower portfolio model transformation"
created_at: 2026-06-07
status: draft
---

# Borrower Portfolio Enhancement - Technical Design

## Data Model

### New Table: `borrowers`
```sql
CREATE TABLE borrowers (
    borrower_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    borrower_name     VARCHAR(200) NOT NULL,
    email             VARCHAR(255),
    phone             VARCHAR(30),
    address           TEXT,
    total_principal   DECIMAL(15,2) DEFAULT 0,
    active_loan_count INTEGER DEFAULT 0,
    current_rate      DECIMAL(8,4),
    total_future_value DECIMAL(15,2) DEFAULT 0,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

### Modified Table: `loans`
**Add columns:**
```sql
ALTER TABLE loans ADD COLUMN borrower_id INTEGER REFERENCES borrowers(borrower_id);
ALTER TABLE loans ADD COLUMN interest_rate_frequency VARCHAR(10) 
    CHECK (interest_rate_frequency IN ('MONTHLY', 'ANNUAL')) DEFAULT 'ANNUAL';
```

**Rationale**: 
- Keeps denormalized borrower fields for backward compatibility
- Links to borrower master record for portfolio tracking
- Frequency enables accurate amortization calculations

---

## Backend Architecture

### 1. New Data Access Layer: `borrower_repo.py`
**Functions:**
- `create_borrower(session, data: dict) -> Borrower`
- `get_by_id(session, borrower_id: int) -> Optional[Borrower]`
- `get_by_name(session, name: str) -> Optional[Borrower]` (search)
- `list_borrowers(session, page=1, page_size=25) -> PagedResult`
- `update_portfolio_summary(session, borrower_id: int)` (recalculate FV)
- `search(session, query: str) -> List[Borrower]` (autocomplete)

### 2. New Service Layer: `borrower_service.py`
**Functions:**
- `create_new_borrower(session, payload) -> Borrower`
- `select_or_create_borrower(session, existing_id: int | None, new_data: dict) -> Borrower`
- `calculate_portfolio_stats(session, borrower_id: int) -> dict`
  - Returns: total_principal, active_loan_count, current_rate, future_value
- `calculate_future_value(principal, rate, frequency, months) -> Decimal`

### 3. Modified Loan Service (`loan_service.py`)
**Changes:**
- `CreateLoanDTO`: Add `borrower_id`, `interest_rate_frequency`
- `create_loan()`: 
  - Accept `borrower_id` (links to existing) or borrower data (create new)
  - Call `borrower_service.select_or_create_borrower()`
  - Update borrower portfolio summary after creation
- `EditLoanDTO`: Add `loan_term_months` editability check for PORTFOLIO_MANAGER

### 4. New User Service (`user_service.py`)
**Functions:**
- `create_user(session, username, email, password, role) -> User` (admin only)
- `list_users(session) -> List[User]` (admin only)
- `update_user_role(session, user_id, role) -> User` (admin only)

### 5. New API Routes: `users_routes.py`
**Endpoints:**
- `POST /api/v1/users` - Create new user (admin only)
- `GET /api/v1/users` - List users (admin only)
- `PUT /api/v1/users/{id}/role` - Update user role (admin only)

### 6. New API Routes: `borrower_routes.py`
**Endpoints:**
- `GET /api/v1/borrowers` - List borrowers with portfolio stats
- `GET /api/v1/borrowers/{id}` - Get borrower portfolio details
- `GET /api/v1/borrowers/search?q=term` - Search borrowers (autocomplete)
- `POST /api/v1/borrowers` - Create new borrower (portfolio manager)

---

## Frontend Architecture

### 1. State Management: `borrower_state.js`
**State Structure:**
```javascript
{
  borrowers: [],
  selectedBorrower: null,
  portfolioStats: {
    borrower_id: null,
    total_principal: 0,
    active_loan_count: 0,
    future_value: 0
  },
  loading: false,
  error: null
}
```

**Functions:**
- `getBorrowerState() -> state`
- `setBorrowers(borrowers, pagination) -> void`
- `subscribeBorrower(callback) -> unsubscribe`
- `setSelectedBorrower(borrower_id) -> void`

### 2. API Client: `borrower.js`
**Functions:**
- `listBorrowers(params) -> {data, error}`
- `getBorrower(id) -> {data, error}`
- `searchBorrowers(query) -> {data, error}`
- `createBorrower(data) -> {data, error}`

### 3. UI Components

#### A. `admin_user_onboarding.js`
- Modal form for creating new users
- Fields: username, email, password, role dropdown
- Admin-only access check
- Success/error handling

#### B. `borrower_selector.js`
- Two-tab component (Existing / New Borrower)
- Tab A: Searchable dropdown from borrower list
  - Auto-populate on selection
  - Allow field edits
- Tab B: Form for creating new borrower
- Integrated into loan_form.js

#### C. Enhanced `dashboard.js`
- Portfolio-level display instead of loan-level
- Each row = one borrower portfolio
- Columns: ID, Name, Contact, Total Principal, Active Loans, Rate, Start Date, End Date, FV
- Click to expand/view loans for that borrower
- FV displayed prominently

#### D. Modified `loan_form.js`
- Add `interest_rate_frequency` dropdown
- Replace single borrower_name input with `borrower_selector` component
- Populate borrower fields from selected record

### 4. Utilities
#### `formatters.js` (enhance)
- `formatCurrency(amount, currency='INR')` - Add INR formatting
- `formatFutureValue(fv)` - Display with FV label

#### `validators.js` (enhance)
- `validateInterestRateFrequency(value)` - Enum validation

---

## API Contract

### New Endpoints

#### User Creation (Admin Only)
```
POST /api/v1/users
Authorization: Bearer {token}
Content-Type: application/json

{
  "username": "john_pm",
  "email": "john@company.com",
  "password": "SecurePass123",
  "role": "PORTFOLIO_MANAGER"
}

Response (201):
{
  "success": true,
  "data": {
    "user_id": 2,
    "username": "john_pm",
    "email": "john@company.com",
    "role": "PORTFOLIO_MANAGER",
    "created_at": "2026-06-07T10:00:00Z"
  }
}
```

#### Borrower Search (Autocomplete)
```
GET /api/v1/borrowers/search?q=john
Authorization: Bearer {token}

Response (200):
{
  "success": true,
  "data": [
    {
      "borrower_id": 1,
      "borrower_name": "John Doe",
      "email": "john@example.com",
      "phone": "+91-9876543210",
      "total_principal": 500000.00
    }
  ]
}
```

#### Get Borrower Portfolio
```
GET /api/v1/borrowers/{borrower_id}
Authorization: Bearer {token}

Response (200):
{
  "success": true,
  "data": {
    "borrower_id": 1,
    "borrower_name": "John Doe",
    "email": "john@example.com",
    "phone": "+91-9876543210",
    "address": "123 Main St",
    "total_principal": 500000.00,
    "active_loan_count": 2,
    "current_rate": 6.5,
    "total_future_value": 634885.48,
    "loans": [
      { "loan_id": 1, "principal": 300000, "status": "Active", ... },
      { "loan_id": 3, "principal": 200000, "status": "Approved", ... }
    ],
    "created_at": "2026-01-15T08:00:00Z",
    "updated_at": "2026-06-07T10:00:00Z"
  }
}
```

### Modified Endpoints

#### Create Loan (Enhanced)
```
POST /api/v1/loans
Authorization: Bearer {token}

{
  "borrower_id": 1,  // Link to existing borrower
  "principal": 100000.00,
  "interest_rate": 6.5,
  "interest_rate_frequency": "ANNUAL",  // NEW
  "loan_term_months": 60,
  "start_date": "2026-06-07",
  "notes": "Expansion loan"
}

// OR create with new borrower:
{
  "borrower_name": "New Borrower",
  "borrower_email": "new@example.com",
  "borrower_phone": "+91-9876543210",
  "principal": 100000.00,
  "interest_rate": 6.5,
  "interest_rate_frequency": "MONTHLY",  // NEW
  "loan_term_months": 60,
  "start_date": "2026-06-07"
}
```

---

## Future Value Calculation Logic

### Python Implementation (business_logic/borrower_service.py)
```python
def calculate_future_value(
    principal: Decimal,
    annual_rate: Decimal,
    frequency: str,  # "MONTHLY" or "ANNUAL"
    term_months: int
) -> Decimal:
    """
    Calculate compound future value.
    
    Args:
        principal: Loan amount
        annual_rate: Annual interest rate (as percentage, e.g., 6.5)
        frequency: "MONTHLY" or "ANNUAL"
        term_months: Loan duration in months
    
    Returns:
        Future value (Decimal)
    
    Formula: FV = P × (1 + r/n)^(n×t)
    where:
      P = principal
      r = annual_rate / 100 (convert percentage to decimal)
      n = compounding frequency (12 for monthly, 1 for annual)
      t = time in years (term_months / 12)
    """
    from decimal import Decimal, ROUND_HALF_UP
    
    r = annual_rate / Decimal(100)  # Convert percentage
    n = Decimal(12 if frequency == "MONTHLY" else 1)
    t = Decimal(term_months) / Decimal(12)
    
    # FV = P × (1 + r/n)^(n×t)
    rate_factor = (1 + r / n) ** (n * t)
    fv = principal * rate_factor
    
    return fv.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

### JavaScript Calculation (utils/formatters.js)
```javascript
function calculateFutureValue(principal, annualRate, frequency, termMonths) {
  const r = annualRate / 100;
  const n = frequency === "MONTHLY" ? 12 : 1;
  const t = termMonths / 12;
  
  const rateFactor = Math.pow(1 + r / n, n * t);
  const fv = principal * rateFactor;
  
  return Math.round(fv * 100) / 100;
}
```

---

## Database Migration Strategy

1. **Non-destructive**: Add new columns/tables without altering existing data
2. **Backward Compatible**: Existing loans continue to work without borrower_id
3. **Optional Fields**: `borrower_id` nullable initially, becomes optional FK
4. **Gradual Adoption**: New loans use borrower_id; old loans keep data in denormalized fields

**Migration Script** (backend/data_access/migrate_borrowers.py):
1. Create `borrowers` table
2. Add `borrower_id` and `interest_rate_frequency` columns to `loans`
3. For existing loans: auto-create borrower records from loan borrower data
4. Update loan records with new borrower_id FK references

---

## Frontend Header Enhancement

### Nav Bar Addition
```
Dashboard | Reports | [Admin: New User] | Logout
```

**Logic:**
- Only render "New User" option if `current_user.role === "ADMIN"`
- Click opens `admin_user_onboarding` modal

---

## Session State Persistence

### localStorage Keys
- `borrower_portfolio_filters` - Current filter/sort state
- `last_selected_borrower` - For dashboard navigation

---

## Testing Strategy

### Backend
- Unit tests for `borrower_service.calculate_future_value()`
- Integration tests for borrower creation/selection
- Auth tests for user creation (admin only)

### Frontend
- Component tests for borrower_selector (both tabs)
- Unit tests for FV calculation
- E2E: Create loan with new borrower, verify portfolio display

---

## Rollout Plan

**Phase 1** (Day 1): Database & Backend
- Create borrowers table
- Implement borrower service & repos
- Add borrower API routes
- Migration script for existing data

**Phase 2** (Day 2): Loan Integration
- Modify loan service for borrower selection
- Update loan routes with borrower_id support
- Implement user creation endpoint

**Phase 3** (Day 3): Frontend UI
- Build borrower_selector component
- Enhance dashboard with portfolio view
- Add user onboarding modal
- Update formatters for INR/FV

**Phase 4** (Day 4): Testing & Polish
- End-to-end tests
- UI refinement
- Documentation
- Soft launch to test environment

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| Breaking existing loans | Keep borrower fields in loans table; borrower_id optional |
| Complex FV calculations | Pre-calculate and store in DB; lazy update on access |
| Admin user spam | Rate limit user creation endpoint; require email verification (future) |
| UI complexity | Two-tab approach is familiar; clear labels on new fields |

---

## Success Metrics

✅ All new loans created with borrower_id  
✅ Dashboard displays portfolio cards with accurate FV  
✅ Admin can onboard new users via UI  
✅ All amounts display in INR  
✅ Existing loans continue to function  
✅ Load time <2s for portfolio page
