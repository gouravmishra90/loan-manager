"""
Integration tests for authentication endpoints.

Validates: Requirements 1.2, 1.3, 1.4, 1.7, 12.8
"""

from datetime import datetime, timezone, timedelta

import pytest
from jose import jwt

from backend.config import settings
from test.conftest import auth_headers


class TestLogin:
    """Tests for POST /api/v1/auth/login."""

    def test_login_valid_credentials(self, client):
        """POST /login with valid credentials returns 200 and a token."""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "token" in data["data"]
        assert len(data["data"]["token"]) > 0
        assert data["data"]["user"]["username"] == "testuser"
        assert data["data"]["user"]["role"] == "PORTFOLIO_MANAGER"

    def test_login_invalid_credentials(self, client):
        """POST /login with wrong password returns 401."""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "wrongpassword"},
        )
        assert response.status_code == 401


class TestMe:
    """Tests for GET /api/v1/auth/me."""

    def test_me_authenticated(self, client, pm_token):
        """GET /me with valid token returns 200 and correct user info."""
        response = client.get(
            "/api/v1/auth/me",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["username"] == "testuser"
        assert data["data"]["role"] == "PORTFOLIO_MANAGER"

    def test_me_unauthenticated(self, client):
        """GET /me without token returns 401."""
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401


class TestLogout:
    """Tests for POST /api/v1/auth/logout."""

    def test_logout_invalidates_token(self, client):
        """POST /logout invalidates the token so subsequent /me returns 401."""
        # Login to get a fresh token
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "password123"},
        )
        assert login_resp.status_code == 200
        token = login_resp.json()["data"]["token"]

        # Verify the token works
        me_resp = client.get("/api/v1/auth/me", headers=auth_headers(token))
        assert me_resp.status_code == 200

        # Logout
        logout_resp = client.post(
            "/api/v1/auth/logout",
            headers=auth_headers(token),
        )
        assert logout_resp.status_code == 200

        # Token should now be rejected
        me_resp_after = client.get("/api/v1/auth/me", headers=auth_headers(token))
        assert me_resp_after.status_code == 401


class TestExpiredToken:
    """Tests for expired token handling."""

    def test_expired_token_rejected(self, client):
        """A token with 0 expiry (already expired) is rejected by /me."""
        # Create a token that is already expired
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "1",
            "role": "PORTFOLIO_MANAGER",
            "jti": "expired-test-jti",
            "iat": now - timedelta(hours=1),
            "exp": now - timedelta(seconds=1),  # Already expired
        }
        expired_token = jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")

        response = client.get(
            "/api/v1/auth/me",
            headers=auth_headers(expired_token),
        )
        assert response.status_code == 401
