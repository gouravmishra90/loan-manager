"""
Seed the first admin user into the database.

Usage:
    python -m backend.seed_admin

Creates an ADMIN user with credentials:
    Username: admin
    Password: admin123

Change the password after first login via the application.
If the user already exists, this script does nothing.
"""

import sys
from pathlib import Path

# Allow running as `python -m backend.seed_admin` from project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text
from backend.data_access.db import engine
from backend.utils.password_utils import hash_password


def seed_admin():
    """Insert the default admin user if not already present."""
    username = "admin"
    email = "admin@localhost"
    password = "admin123"
    role = "ADMIN"

    password_hash = hash_password(password)

    with engine.connect() as conn:
        # Check if user already exists
        existing = conn.execute(
            text("SELECT user_id FROM users WHERE username = :username"),
            {"username": username},
        ).fetchone()

        if existing:
            print(f"Admin user '{username}' already exists (user_id={existing.user_id}). Skipping.")
            return

        conn.execute(
            text("""
                INSERT INTO users (username, email, password_hash, role, is_active)
                VALUES (:username, :email, :password_hash, :role, TRUE)
            """),
            {
                "username": username,
                "email": email,
                "password_hash": password_hash,
                "role": role,
            },
        )
        conn.commit()
        print(f"Admin user created successfully.")
        print(f"  Username: {username}")
        print(f"  Password: {password}")
        print(f"  Role:     {role}")
        print(f"\n  Change this password after first login!")


if __name__ == "__main__":
    seed_admin()
