-- ============================================================
-- Loan Management System — Database Schema
-- Compatible with SQLite (dev) and PostgreSQL (prod)
-- ============================================================

-- Borrowers (master portfolio record per unique borrower)
CREATE TABLE IF NOT EXISTS borrowers (
    borrower_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_display_id     VARCHAR(8),
    borrower_name            VARCHAR(200) NOT NULL,
    email                    VARCHAR(255),
    phone                    VARCHAR(30),
    address                  TEXT,
    managed_by               INTEGER REFERENCES users(user_id),
    portfolio_interest_rate  DECIMAL(8,4)  DEFAULT NULL,
    portfolio_interest_rate_frequency VARCHAR(10) DEFAULT NULL,
    portfolio_start_date     DATE,
    portfolio_end_date       DATE,
    portfolio_status         VARCHAR(20)   DEFAULT 'Active',
    outstanding_principal    DECIMAL(15,2) DEFAULT 0.00,
    created_at               TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_borrowers_name ON borrowers(borrower_name);

-- Users
CREATE TABLE IF NOT EXISTS users (
    user_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username         VARCHAR(50)  NOT NULL UNIQUE,
    email            VARCHAR(255) NOT NULL UNIQUE,
    password_hash    VARCHAR(255) NOT NULL,
    role             VARCHAR(20)  NOT NULL CHECK (role IN ('PORTFOLIO_MANAGER','ADMIN')),
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login       TIMESTAMP
);

-- Token Blocklist (for JWT revocation on logout)
CREATE TABLE IF NOT EXISTS token_blocklist (
    jti         VARCHAR(36)  PRIMARY KEY,
    expires_at  TIMESTAMP    NOT NULL,
    blocked_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Loans
CREATE TABLE IF NOT EXISTS loans (
    loan_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_manager_id    INTEGER NOT NULL REFERENCES users(user_id),
    borrower_id             INTEGER REFERENCES borrowers(borrower_id),
    borrower_name           VARCHAR(200) NOT NULL,
    borrower_email          VARCHAR(255),
    borrower_phone          VARCHAR(30),
    borrower_address        TEXT,
    principal               DECIMAL(15,2) NOT NULL CHECK (principal > 0),
    interest_rate           DECIMAL(8,4)  NOT NULL CHECK (interest_rate >= 0),
    interest_rate_frequency VARCHAR(10)   NOT NULL DEFAULT 'ANNUAL'
                                CHECK (interest_rate_frequency IN ('MONTHLY','ANNUAL')),
    loan_term_months        INTEGER       NOT NULL CHECK (loan_term_months > 0),
    start_date              DATE          NOT NULL,
    maturity_date           DATE          NOT NULL,
    current_balance         DECIMAL(15,2) NOT NULL,
    status                  VARCHAR(20)   NOT NULL DEFAULT 'Pending'
                                CHECK (status IN ('Pending','Approved','Active','Delinquent','Default','Paid_Off','Rejected')),
    next_payment_date       DATE,
    last_payment_date       DATE,
    notes                   TEXT,
    is_deleted              BOOLEAN       NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_loans_manager   ON loans(portfolio_manager_id);
CREATE INDEX IF NOT EXISTS idx_loans_status    ON loans(status);
CREATE INDEX IF NOT EXISTS idx_loans_next_pay  ON loans(next_payment_date);

-- Amortization Schedule
CREATE TABLE IF NOT EXISTS amortization_schedule (
    schedule_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id           INTEGER NOT NULL REFERENCES loans(loan_id) ON DELETE CASCADE,
    payment_number    INTEGER NOT NULL,
    payment_date      DATE    NOT NULL,
    opening_balance   DECIMAL(15,2) NOT NULL,
    principal_payment DECIMAL(15,2) NOT NULL,
    interest_payment  DECIMAL(15,2) NOT NULL,
    total_payment     DECIMAL(15,2) NOT NULL,
    closing_balance   DECIMAL(15,2) NOT NULL,
    is_paid           BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (loan_id, payment_number)
);

CREATE INDEX IF NOT EXISTS idx_amort_loan ON amortization_schedule(loan_id);

-- Payments
CREATE TABLE IF NOT EXISTS payments (
    payment_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id           INTEGER NOT NULL REFERENCES loans(loan_id),
    recorded_by       INTEGER NOT NULL REFERENCES users(user_id),
    amount            DECIMAL(15,2) NOT NULL CHECK (amount > 0),
    principal_applied DECIMAL(15,2) NOT NULL,
    interest_applied  DECIMAL(15,2) NOT NULL,
    payment_date      DATE      NOT NULL,
    payment_method    VARCHAR(20) NOT NULL
                          CHECK (payment_method IN ('Cash','Check','Bank_Transfer','Credit_Card')),
    receipt_number    VARCHAR(50) NOT NULL UNIQUE,
    recorded_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_payments_loan ON payments(loan_id);

-- Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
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

CREATE INDEX IF NOT EXISTS idx_audit_user  ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_loan  ON audit_logs(loan_id);
CREATE INDEX IF NOT EXISTS idx_audit_time  ON audit_logs(timestamp);

-- Report Templates
CREATE TABLE IF NOT EXISTS report_templates (
    template_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_user_id   INTEGER NOT NULL REFERENCES users(user_id),
    template_name     VARCHAR(100) NOT NULL,
    template_type     VARCHAR(10)  NOT NULL CHECK (template_type IN ('Public','Private')),
    column_config     TEXT NOT NULL,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_modified_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- System Configuration
CREATE TABLE IF NOT EXISTS system_config (
    config_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    config_key   VARCHAR(100) NOT NULL UNIQUE,
    config_value TEXT         NOT NULL,
    data_type    VARCHAR(20)  NOT NULL,
    description  TEXT,
    modified_by  INTEGER REFERENCES users(user_id),
    modified_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Accrual Ledger (daily pro-rata compounded interest tracking)
CREATE TABLE IF NOT EXISTS accrual_ledger (
    ledger_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    borrower_id       INTEGER NOT NULL REFERENCES borrowers(borrower_id),
    period_start_date DATE NOT NULL,
    period_end_date   DATE NOT NULL,
    opening_principal DECIMAL(15,2) NOT NULL,
    daily_rate        DECIMAL(12,10) NOT NULL,
    days_in_period    INTEGER NOT NULL,
    accrued_interest  DECIMAL(15,2) NOT NULL,
    capitalized_amount DECIMAL(15,2) NOT NULL,
    closing_principal DECIMAL(15,2) NOT NULL,
    trigger_event     VARCHAR(50) NOT NULL,
    trigger_loan_id   INTEGER REFERENCES loans(loan_id),
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_accrual_borrower ON accrual_ledger(borrower_id);
CREATE INDEX IF NOT EXISTS idx_accrual_dates ON accrual_ledger(borrower_id, period_start_date, period_end_date);

-- Portfolio Events (records actions that change the portfolio's principal balance)
CREATE TABLE IF NOT EXISTS portfolio_events (
    event_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_event_display_id VARCHAR(6),
    borrower_id        INTEGER      NOT NULL REFERENCES borrowers(borrower_id),
    event_type         VARCHAR(30)  NOT NULL
                           CHECK (event_type IN ('DISBURSEMENT','REMOVAL','REPAYMENT','PRINCIPAL_ADJUSTMENT','INTEREST_CAPITALIZATION','METADATA_CHANGE')),
    event_date         DATE         NOT NULL,
    amount             DECIMAL(15,2),
    reference_loan_id  INTEGER      REFERENCES loans(loan_id),
    description        TEXT,
    created_by         INTEGER      NOT NULL REFERENCES users(user_id),
    created_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_portfolio_events_borrower ON portfolio_events(borrower_id);

-- Portfolio Amortization (portfolio-level amortization schedule entries)
CREATE TABLE IF NOT EXISTS portfolio_amortization (
    entry_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    borrower_id       INTEGER      NOT NULL REFERENCES borrowers(borrower_id),
    entry_type        VARCHAR(10)  NOT NULL
                          CHECK (entry_type IN ('MONTHLY','EVENT')),
    entry_date        DATE         NOT NULL,
    opening_balance   DECIMAL(15,2) NOT NULL,
    interest_amount   DECIMAL(15,2) NOT NULL,
    principal_change  DECIMAL(15,2) DEFAULT 0,
    closing_balance   DECIMAL(15,2) NOT NULL,
    event_id          INTEGER      REFERENCES portfolio_events(event_id),
    created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_portfolio_amort_borrower ON portfolio_amortization(borrower_id);

-- ID Sequences (counter store for generating unique display IDs)
CREATE TABLE IF NOT EXISTS id_sequences (
    sequence_name  VARCHAR(50) PRIMARY KEY,
    current_value  INTEGER NOT NULL
);

-- Seed data: ID sequence initial values
INSERT OR IGNORE INTO id_sequences (sequence_name, current_value) VALUES
    ('portfolio_id', 10000),
    ('loan_event_id', 1000);

-- Seed data: default system configuration values
INSERT OR IGNORE INTO system_config (config_key, config_value, data_type, description) VALUES
    ('DEFAULT_INTEREST_RATE',      '5.0',  'float',   'Default annual interest rate (%)'),
    ('PAYMENT_DUE_DAY',            '1',    'integer', 'Day of month payments are due'),
    ('DEFAULT_LOAN_TERM_MONTHS',   '60',   'integer', 'Default loan term in months'),
    ('DELINQUENCY_THRESHOLD_DAYS', '30',   'integer', 'Days past due before marking Delinquent');

-- Loan Notes (notes added by portfolio managers to individual loans)
CREATE TABLE IF NOT EXISTS loan_notes (
    note_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id       INTEGER NOT NULL REFERENCES loans(loan_id),
    added_by      INTEGER NOT NULL REFERENCES users(user_id),
    added_by_name VARCHAR(100) NOT NULL,
    note_text     TEXT NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_loan_notes_loan ON loan_notes(loan_id);

-- Portfolio Payments (borrower-level payments against overall portfolio)
CREATE TABLE IF NOT EXISTS portfolio_payments (
    payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    borrower_id     INTEGER NOT NULL REFERENCES borrowers(borrower_id),
    recorded_by     INTEGER NOT NULL REFERENCES users(user_id),
    amount          DECIMAL(15,2) NOT NULL CHECK (amount > 0),
    payment_date    DATE NOT NULL,
    payment_method  VARCHAR(20) NOT NULL
                        CHECK (payment_method IN ('Cash','Check','Bank_Transfer','Credit_Card')),
    receipt_number  VARCHAR(50) NOT NULL UNIQUE,
    notes           TEXT,
    recorded_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_portfolio_payments_borrower ON portfolio_payments(borrower_id);
