---
title: "Borrower Portfolio Enhancement - Requirements"
description: "Transform from loan-centric to borrower portfolio-centric model"
created_at: 2026-06-07
status: draft
---

# Borrower Portfolio Enhancement - Requirements & Design

## Executive Summary

Transform the Loan Calculator from a **loan-centric model** to a **borrower portfolio-centric model** where:
- Each borrower has a single master profile with a unique **Borrower ID**
- Multiple loans can be associated with the same borrower over time
- Dashboard reporting centers around borrower portfolios
- All amounts display in **INR (Indian Rupees)**

---

## Requirements

### R1: Borrower Portfolio Model
- **New Borrower Entity**: Create `borrowers` table with:
  - Unique `borrower_id` (primary key)
  - Personal info: name, email, phone, address
  - Portfolio summary fields: total_principal, active_loan_count, current_rate, total_future_value
  - Audit fields: created_at, updated_at

- **Loan-to-Borrower Relationship**: Modify `loans` table:
  - Add `borrower_id` foreign key
  - Keep existing fields for backward compatibility
  - Mark borrower fields (name, email, phone, address) as "denormalized for performance"

### R2: User Management UI
- **Admin-Only Feature**: Add "New User Onboarding" option in application header
  - Visible only to ADMIN role users
  - Opens modal to create new users (username, email, password, role)
  - Endpoint: `POST /api/v1/users` (admin only)

### R3: Currency Standardization (INR)
- **Display Layer**: All monetary values formatted as INR (₹ symbol, comma separators, 2 decimals)
- **Database**: Continue storing as Decimal(15,2) - no schema changes needed
- **API**: Add `currency: "INR"` metadata to responses
- **Frontend**: Use `formatCurrency()` helper with INR locale

### R4: Loan Creation - Interest Rate Configuration
- **New Field**: `interest_rate_frequency` (enum: "MONTHLY", "ANNUAL")
- **UI Enhancement**: 
  - Add dropdown for interest rate frequency during loan creation
  - Display clearly: "5% per Month" or "6% per Year"
- **Business Logic**: 
  - Amortization calculations must account for frequency
  - Store frequency with each loan for reference

### R5: Loan Creation - Borrower Selection
**Two-Tab Interface:**

#### Tab A: Existing Borrower
- Searchable dropdown showing all borrowers
- On selection, auto-populate:
  - Borrower Name
  - Email
  - Phone
  - Interest Rate (from last loan)
  - Loan End Date (calculated from loan term)
- Allow modification of all pre-filled values
- Modifications update borrower master record

#### Tab B: New Borrower
- Retain current workflow
- Auto-creates borrower record on successful loan creation

### R6: Loan Term Editability
- **Permission**: Only PORTFOLIO_MANAGER role can edit loan term
- **When**: Only if loan status is NOT "Active"
- **Backend**: Modify `EditLoanDTO` to allow `loan_term_months`

### R7: Dashboard Enhancements
**Portfolio Card Display** (per borrower portfolio):
- Borrower ID / Portfolio ID
- Borrower Name
- Contact Information (email, phone)
- Total Principal Invested (sum of all loans)
- Number of Active Loans
- Current Interest Rate (from most recent loan)
- Loan Start Date
- Loan End Date (maturity of latest loan)
- **Future Value (FV)** - calculated

#### Future Value Calculation
Formula (Compound Interest):
```
FV = Principal × (1 + Rate / n)^(n × Time)
```

Where:
- Principal = Total loan amount
- Rate = Annual interest rate (convert if monthly)
- n = Compounding frequency (12 for monthly, 1 for annual)
- Time = Loan duration (years)

Example:
- Principal: ₹100,000
- Rate: 6% annual
- Frequency: Monthly (n=12)
- Time: 5 years
- FV = 100000 × (1 + 0.06/12)^(12×5) = ₹134,885.48

---

## Design Decisions

### Why Borrower Portfolio Model?
1. **Real-world alignment**: Lenders track borrower relationships, not individual loans
2. **Reusability**: Borrower info is entered once, reused for future loans
3. **Analytics**: Portfolio-level reporting is more meaningful than loan-level
4. **Flexibility**: Supports multi-loan scenarios, portfolio growth tracking

### Why Keep Loan Table Denormalized?
- Maintains backward compatibility with existing code
- Reduces JOIN complexity in queries
- Borrower info can be updated in master record and optionally synced to loans
- Audit trail remains clear at loan level

### INR Standardization
- Aligns with Indian market focus (mentioned in snapshot)
- Database stays multi-currency capable (just display logic changes)
- No schema migration needed, display-layer only

### Interest Rate Frequency
- Essential for accurate amortization (monthly vs annual compounding differs significantly)
- User education: clear UI labeling prevents errors
- Stored per-loan for audit and recalculation purposes

---

## Out of Scope (for this enhancement)
- Email notifications
- Bulk payment import
- Two-factor authentication
- Advanced analytics/reports beyond portfolio FV
- User registration endpoint (mentioned in TODO, but not this scope)

---

## Success Criteria
✅ Borrowers table created and integrated  
✅ Loans linked to borrowers via foreign key  
✅ Admin user onboarding UI functional  
✅ All monetary displays show INR  
✅ Interest rate frequency captured and stored  
✅ Loan form supports existing/new borrower tabs  
✅ Dashboard shows borrower portfolio cards with FV  
✅ Portfolio manager can edit loan term (if not Active)  
✅ All changes backward compatible (existing loans still work)
