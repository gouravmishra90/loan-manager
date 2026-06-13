"""
Database migration script: Add borrower portfolio support.

This script:
1. Creates the `borrowers` table if it doesn't exist.
2. Adds `borrower_id` and `interest_rate_frequency` columns to `loans` table.
3. Migrates existing loan borrower data into the borrowers table.
4. Links existing loans to their corresponding borrower records.

Usage:
    python -m backend.data_access.migrate_borrowers

Safe to run multiple times (idempotent).
"""

import sys
from pathlib import Path

# Allow running as `python -m backend.data_access.migrate_borrowers` from project root
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import text
from backend.data_access.db import engine


def migrate():
    """Run the borrower portfolio migration."""
    with engine.connect() as conn:
        # ── Step 1: Create borrowers table ────────────────────────────────────
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS borrowers (
                borrower_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_name     VARCHAR(200) NOT NULL,
                email             VARCHAR(255),
                phone             VARCHAR(30),
                address           TEXT,
                created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        print("✓ borrowers table created (or already exists)")

        # Create index on borrower name
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_borrowers_name ON borrowers(borrower_name)
        """))

        # ── Step 2: Add new columns to loans table ────────────────────────────
        # Check if borrower_id column exists
        columns = conn.execute(text("PRAGMA table_info(loans)")).fetchall()
        column_names = [col[1] for col in columns]

        if "borrower_id" not in column_names:
            conn.execute(text("""
                ALTER TABLE loans ADD COLUMN borrower_id INTEGER REFERENCES borrowers(borrower_id)
            """))
            print("✓ Added borrower_id column to loans table")
        else:
            print("· borrower_id column already exists")

        if "interest_rate_frequency" not in column_names:
            conn.execute(text("""
                ALTER TABLE loans ADD COLUMN interest_rate_frequency VARCHAR(10) DEFAULT 'ANNUAL'
            """))
            print("✓ Added interest_rate_frequency column to loans table")
        else:
            print("· interest_rate_frequency column already exists")

        # ── Step 3: Migrate existing loans to borrowers ───────────────────────
        # Get all distinct borrowers from existing loans (that don't have a borrower_id yet)
        orphan_loans = conn.execute(text("""
            SELECT DISTINCT borrower_name, borrower_email, borrower_phone, borrower_address
            FROM loans
            WHERE borrower_id IS NULL AND is_deleted = FALSE
        """)).fetchall()

        if orphan_loans:
            print(f"  Migrating {len(orphan_loans)} unique borrower(s) from existing loans...")

            for loan_row in orphan_loans:
                name = loan_row[0]
                email = loan_row[1]
                phone = loan_row[2]
                address = loan_row[3]

                # Check if borrower already exists (by name + email combination)
                existing = conn.execute(text("""
                    SELECT borrower_id FROM borrowers
                    WHERE borrower_name = :name
                    AND (email = :email OR (email IS NULL AND :email IS NULL))
                """), {"name": name, "email": email}).fetchone()

                if existing:
                    borrower_id = existing[0]
                else:
                    result = conn.execute(text("""
                        INSERT INTO borrowers (borrower_name, email, phone, address)
                        VALUES (:name, :email, :phone, :address)
                    """), {"name": name, "email": email, "phone": phone, "address": address})
                    borrower_id = result.lastrowid

                # Link all matching loans to this borrower
                conn.execute(text("""
                    UPDATE loans SET borrower_id = :borrower_id
                    WHERE borrower_name = :name
                    AND (borrower_email = :email OR (borrower_email IS NULL AND :email IS NULL))
                    AND borrower_id IS NULL
                """), {"borrower_id": borrower_id, "name": name, "email": email})

            print("✓ Existing loans linked to borrower records")
        else:
            print("· No orphan loans to migrate")

        conn.commit()

    print("\n✅ Migration complete!")
    print(f"  Database: {engine.url}")


if __name__ == "__main__":
    migrate()
