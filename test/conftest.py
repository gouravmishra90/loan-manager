"""
Shared fixtures for all integration tests.

Provides a TestClient backed by an in-memory SQLite database with
pre-seeded test users.
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
# Increase rate limit in tests to prevent 429 errors during property-based tests
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app import create_app
from backend.data_access.db import engine
from backend.data_access.init_db import init_db
from backend.utils.password_utils import hash_password


def auth_headers(token: str) -> dict:
    """Return Authorization header dict for a Bearer token."""
    return {"Authorization": f"Bearer {token}"}


def _seed_test_users():
    """Insert test users into the in-memory database."""
    pm_hash = hash_password("password123")
    admin_hash = hash_password("admin123")

    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (username, email, password_hash, role, is_active)
                VALUES (:username, :email, :password_hash, :role, TRUE)
            """),
            {
                "username": "testuser",
                "email": "testuser@example.com",
                "password_hash": pm_hash,
                "role": "PORTFOLIO_MANAGER",
            },
        )
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (username, email, password_hash, role, is_active)
                VALUES (:username, :email, :password_hash, :role, TRUE)
            """),
            {
                "username": "adminuser",
                "email": "adminuser@example.com",
                "password_hash": admin_hash,
                "role": "ADMIN",
            },
        )
        conn.commit()


@pytest.fixture(scope="session")
def client():
    """
    Create a TestClient with an in-memory database and seeded test users.

    Steps:
      1. Sets DATABASE_URL env var to "sqlite:///:memory:"
      2. Creates the app via backend.app.create_app()
      3. Initializes the schema via backend.data_access.init_db.init_db()
      4. Inserts test users (PORTFOLIO_MANAGER "testuser"/"password123"
         and ADMIN "adminuser"/"admin123")
      5. Returns a TestClient(app)
    """
    app = create_app()
    init_db()
    _seed_test_users()
    return TestClient(app)


@pytest.fixture(scope="session")
def pm_token(client):
    """Log in as testuser (PORTFOLIO_MANAGER) and return the JWT."""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "testuser", "password": "password123"},
    )
    assert response.status_code == 200
    return response.json()["data"]["token"]


@pytest.fixture(scope="session")
def admin_token(client):
    """Log in as adminuser (ADMIN) and return the JWT."""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "adminuser", "password": "admin123"},
    )
    assert response.status_code == 200
    return response.json()["data"]["token"]
