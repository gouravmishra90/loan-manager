"""
Error code constants and response envelope helper.

All API error responses use the standard envelope:
    {"success": false, "error": {"code": "...", "message": "...", "fields": {...}}}
"""

from typing import Optional

# ── Authentication / Authorisation ────────────────────────────────────────────
AUTH_INVALID_CREDENTIALS = "AUTH_INVALID_CREDENTIALS"
AUTH_TOKEN_EXPIRED       = "AUTH_TOKEN_EXPIRED"
AUTH_TOKEN_INVALID       = "AUTH_TOKEN_INVALID"
AUTHZ_FORBIDDEN          = "AUTHZ_FORBIDDEN"

# ── Input validation ──────────────────────────────────────────────────────────
VALIDATION_ERROR         = "VALIDATION_ERROR"

# ── Resource errors ───────────────────────────────────────────────────────────
NOT_FOUND                = "NOT_FOUND"
CONFLICT                 = "CONFLICT"

# ── Business rule violations ──────────────────────────────────────────────────
STATUS_TRANSITION_INVALID = "STATUS_TRANSITION_INVALID"
PAYMENT_EXCEEDS_BALANCE   = "PAYMENT_EXCEEDS_BALANCE"

# ── Rate limiting ─────────────────────────────────────────────────────────────
RATE_LIMIT_EXCEEDED      = "RATE_LIMIT_EXCEEDED"

# ── Server errors ─────────────────────────────────────────────────────────────
INTERNAL_ERROR           = "INTERNAL_ERROR"


def error_response(
    code: str,
    message: str,
    fields: Optional[dict] = None,
) -> dict:
    """
    Build a standard API error envelope.

    Args:
        code:    One of the error code constants defined above.
        message: Human-readable description of the error.
        fields:  Optional mapping of field names to per-field error messages
                 (used for VALIDATION_ERROR responses).

    Returns:
        {"success": False, "error": {"code": ..., "message": ..., ["fields": ...]}}
    """
    error: dict = {"code": code, "message": message}
    if fields is not None:
        error["fields"] = fields
    return {"success": False, "error": error}
