"""
Database initialisation script.

Usage:
    python -m backend.data_access.init_db

Reads schema.sql from the same directory and executes it against the
configured database (DATABASE_URL env var, defaults to SQLite).
Also applies incremental migrations for schema changes to existing databases.
"""

import os
import sys
from pathlib import Path
from sqlalchemy import text, inspect

# Allow running as `python -m backend.data_access.init_db` from project root
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.data_access.db import engine


def _column_exists(conn, table_name: str, column_name: str) -> bool:
    """Check if a column exists in the given table (SQLite-compatible)."""
    result = conn.execute(text(f"PRAGMA table_info({table_name})"))
    columns = [row[1] for row in result.fetchall()]
    return column_name in columns


def _table_exists(conn, table_name: str) -> bool:
    """Check if a table exists in the database."""
    result = conn.execute(
        text("SELECT name FROM sqlite_master WHERE type='table' AND name=:name"),
        {"name": table_name},
    )
    return result.fetchone() is not None


def run_migrations(conn) -> None:
    """Apply incremental schema migrations for existing databases."""
    migrations_applied = []

    # Migration: Add common_maturity_date column to borrowers table
    if _table_exists(conn, "borrowers") and not _column_exists(conn, "borrowers", "common_maturity_date"):
        conn.execute(text("ALTER TABLE borrowers ADD COLUMN common_maturity_date DATE"))
        migrations_applied.append("Added common_maturity_date column to borrowers table")

    # Migration: Create accrual_ledger table if it doesn't exist
    if not _table_exists(conn, "accrual_ledger"):
        conn.execute(text("""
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
            )
        """))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_accrual_borrower ON accrual_ledger(borrower_id)"
        ))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_accrual_dates ON accrual_ledger(borrower_id, period_start_date, period_end_date)"
        ))
        migrations_applied.append("Created accrual_ledger table with indexes")

    # Migration: Add portfolio-level columns to borrowers table
    portfolio_columns = [
        ("portfolio_interest_rate", "DECIMAL(8,4) DEFAULT NULL"),
        ("portfolio_interest_rate_frequency", "VARCHAR(10) DEFAULT NULL"),
        ("portfolio_start_date", "DATE"),
        ("portfolio_end_date", "DATE"),
        ("portfolio_status", "VARCHAR(20) DEFAULT 'Active'"),
        ("outstanding_principal", "DECIMAL(15,2) DEFAULT 0.00"),
    ]
    if _table_exists(conn, "borrowers"):
        for col_name, col_type in portfolio_columns:
            if not _column_exists(conn, "borrowers", col_name):
                conn.execute(text(f"ALTER TABLE borrowers ADD COLUMN {col_name} {col_type}"))
                migrations_applied.append(f"Added {col_name} column to borrowers table")

    # Migration: Clear hardcoded default portfolio_interest_rate (6.5) for borrowers
    # that were never explicitly configured — so loan-level rates are used instead.
    if _table_exists(conn, "borrowers") and _column_exists(conn, "borrowers", "portfolio_interest_rate"):
        # Only reset borrowers whose portfolio rate matches the old default (6.5/ANNUAL)
        # and have NO explicit metadata edits (no portfolio_start_date set)
        result = conn.execute(text("""
            UPDATE borrowers
            SET portfolio_interest_rate = NULL,
                portfolio_interest_rate_frequency = NULL
            WHERE portfolio_interest_rate = 6.5
              AND (portfolio_interest_rate_frequency = 'ANNUAL' OR portfolio_interest_rate_frequency IS NULL)
              AND portfolio_start_date IS NULL
              AND portfolio_end_date IS NULL
        """))
        if result.rowcount > 0:
            migrations_applied.append(f"Cleared default portfolio rate for {result.rowcount} borrowers (now uses loan-level rates)")

    # Migration: Create portfolio_events table if it doesn't exist
    if not _table_exists(conn, "portfolio_events"):
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS portfolio_events (
                event_id           INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_id        INTEGER      NOT NULL REFERENCES borrowers(borrower_id),
                event_type         VARCHAR(30)  NOT NULL
                                       CHECK (event_type IN ('DISBURSEMENT','REMOVAL','REPAYMENT','PRINCIPAL_ADJUSTMENT','INTEREST_CAPITALIZATION','METADATA_CHANGE')),
                event_date         DATE         NOT NULL,
                amount             DECIMAL(15,2),
                reference_loan_id  INTEGER      REFERENCES loans(loan_id),
                description        TEXT,
                created_by         INTEGER      NOT NULL REFERENCES users(user_id),
                created_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_portfolio_events_borrower ON portfolio_events(borrower_id)"
        ))
        migrations_applied.append("Created portfolio_events table with index")

    # Migration: Create portfolio_amortization table if it doesn't exist
    if not _table_exists(conn, "portfolio_amortization"):
        conn.execute(text("""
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
            )
        """))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_portfolio_amort_borrower ON portfolio_amortization(borrower_id)"
        ))
        migrations_applied.append("Created portfolio_amortization table with index")

    # Migration: Create id_sequences table if it doesn't exist
    if not _table_exists(conn, "id_sequences"):
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS id_sequences (
                sequence_name  VARCHAR(50) PRIMARY KEY,
                current_value  INTEGER NOT NULL
            )
        """))
        conn.execute(text("""
            INSERT OR IGNORE INTO id_sequences (sequence_name, current_value) VALUES
                ('portfolio_id', 10000),
                ('loan_event_id', 1000)
        """))
        migrations_applied.append("Created id_sequences table with seed data")

    # Migration: Add portfolio_display_id column to borrowers table
    if _table_exists(conn, "borrowers") and not _column_exists(conn, "borrowers", "portfolio_display_id"):
        conn.execute(text("ALTER TABLE borrowers ADD COLUMN portfolio_display_id VARCHAR(8)"))
        migrations_applied.append("Added portfolio_display_id column to borrowers table")

    # Migration: Add loan_event_display_id column to portfolio_events table
    if _table_exists(conn, "portfolio_events") and not _column_exists(conn, "portfolio_events", "loan_event_display_id"):
        conn.execute(text("ALTER TABLE portfolio_events ADD COLUMN loan_event_display_id VARCHAR(6)"))
        migrations_applied.append("Added loan_event_display_id column to portfolio_events table")

    # Migration: Add is_deleted column to portfolio_payments table
    if _table_exists(conn, "portfolio_payments") and not _column_exists(conn, "portfolio_payments", "is_deleted"):
        conn.execute(text("ALTER TABLE portfolio_payments ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"))
        migrations_applied.append("Added is_deleted column to portfolio_payments table")

    # Migration: Add managed_by column to borrowers table (portfolio manager ownership)
    if _table_exists(conn, "borrowers") and not _column_exists(conn, "borrowers", "managed_by"):
        conn.execute(text("ALTER TABLE borrowers ADD COLUMN managed_by INTEGER REFERENCES users(user_id)"))
        migrations_applied.append("Added managed_by column to borrowers table")
        # Populate managed_by from the most common portfolio_manager_id on each borrower's loans
        # (pick the manager with the most loans for each borrower)
        conn.execute(text("""
            UPDATE borrowers
            SET managed_by = (
                SELECT portfolio_manager_id
                FROM loans
                WHERE loans.borrower_id = borrowers.borrower_id
                  AND loans.is_deleted = FALSE
                GROUP BY portfolio_manager_id
                ORDER BY COUNT(*) DESC
                LIMIT 1
            )
            WHERE managed_by IS NULL
        """))
        migrations_applied.append("Populated managed_by from most frequent portfolio_manager_id per borrower")

    if migrations_applied:
        for msg in migrations_applied:
            print(f"  Migration: {msg}")
    else:
        print("  No new migrations to apply.")


def init_db() -> None:
    """Read schema.sql and execute it against the configured database."""
    schema_path = Path(__file__).parent / "schema.sql"

    if not schema_path.exists():
        print(f"ERROR: schema.sql not found at {schema_path}", file=sys.stderr)
        sys.exit(1)

    sql = schema_path.read_text(encoding="utf-8")

    # Split on semicolons to execute each statement individually
    # (SQLAlchemy's execute doesn't support multiple statements in one call for all dialects)
    statements = [s.strip() for s in sql.split(";") if s.strip()]

    with engine.connect() as conn:
        for statement in statements:
            conn.execute(text(statement))
        conn.commit()

    print(f"Database initialised successfully.")
    print(f"  Database URL: {engine.url}")
    print(f"  Schema applied: {schema_path}")

    # Apply migrations for existing databases
    print("Applying migrations...")
    with engine.connect() as conn:
        run_migrations(conn)
        conn.commit()
    print("Migrations complete.")


if __name__ == "__main__":
    init_db()
