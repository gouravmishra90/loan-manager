"""
Migration: Add loan_notes and portfolio_payments tables.
"""
from backend.data_access.db import engine
from sqlalchemy import text


def run():
    with engine.connect() as conn:
        # Loan notes table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS loan_notes (
                note_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                loan_id       INTEGER NOT NULL REFERENCES loans(loan_id),
                added_by      INTEGER NOT NULL REFERENCES users(user_id),
                added_by_name VARCHAR(100) NOT NULL,
                note_text     TEXT NOT NULL,
                created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_loan_notes_loan ON loan_notes(loan_id)"
        ))

        # Portfolio payments table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS portfolio_payments (
                payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower_id     INTEGER NOT NULL REFERENCES borrowers(borrower_id),
                recorded_by     INTEGER NOT NULL REFERENCES users(user_id),
                amount          DECIMAL(15,2) NOT NULL CHECK (amount > 0),
                payment_date    DATE NOT NULL,
                payment_method  VARCHAR(20) NOT NULL,
                receipt_number  VARCHAR(50) NOT NULL UNIQUE,
                notes           TEXT,
                recorded_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_portfolio_payments_borrower ON portfolio_payments(borrower_id)"
        ))

        conn.commit()
        print("Migration complete: loan_notes and portfolio_payments tables created.")


if __name__ == "__main__":
    run()
