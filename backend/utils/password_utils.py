"""
Password hashing utilities using passlib + bcrypt.

Cost factor: 12 rounds (OWASP recommended minimum for bcrypt).
"""

from passlib.context import CryptContext

# bcrypt context with cost factor 12
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)


def hash_password(plain: str) -> str:
    """
    Hash a plain-text password using bcrypt with cost factor 12.

    Returns the hashed password string (includes salt and algorithm prefix).
    """
    return _pwd_context.hash(plain)


def verify_password(plain: str, stored_hash: str) -> bool:
    """
    Verify a plain-text password against a stored bcrypt hash.

    Returns True if they match, False otherwise.
    Never raises exceptions on mismatch.
    """
    try:
        return _pwd_context.verify(plain, stored_hash)
    except Exception:
        return False
