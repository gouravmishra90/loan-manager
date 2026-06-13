"""
FastAPI application factory for the Loan Management System.

Usage:
    uvicorn backend.app:app --reload
    # or
    python backend/run.py
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from backend.config import settings

# Import routers — stub routers used until route modules are implemented in later tasks
# These will be replaced with actual implementations in tasks 5.4, 10.1, 10.2, 12.3, 13.3, 14.1
from backend.api_server.auth_routes import router as auth_router
from backend.api_server.loan_routes import router as loan_router
from backend.api_server.payment_routes import router as payment_router

from backend.api_server.report_routes import router as report_router

from backend.api_server.template_routes import router as template_router

from backend.api_server.config_routes import router as config_router

from backend.api_server.borrower_routes import router as borrower_router
from backend.api_server.users_routes import router as users_router
from backend.api_server.loan_notes_routes import router as loan_notes_router
from backend.api_server.portfolio_payment_routes import router as portfolio_payment_router


# Module-level limiter (shared with route handlers via app.state)
limiter = Limiter(key_func=get_remote_address, default_limits=[f"{settings.RATE_LIMIT_PER_MIN}/minute"])


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Loan Management System API",
        version="1.0.0",
        description=(
            "RESTful API for managing loan portfolios, processing payments, "
            "generating amortization schedules, and producing reports."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # ── Rate limiting ──────────────────────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # ── CORS ───────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ────────────────────────────────────────────────────────────────
    app.include_router(auth_router,     prefix="/api/v1/auth",      tags=["Authentication"])
    app.include_router(loan_router,     prefix="/api/v1/loans",     tags=["Loans"])
    app.include_router(payment_router,  prefix="/api/v1/loans",     tags=["Payments"])
    app.include_router(report_router,   prefix="/api/v1/reports",   tags=["Reports"])
    app.include_router(template_router, prefix="/api/v1/templates", tags=["Templates"])
    app.include_router(config_router,   prefix="/api/v1/config",    tags=["Configuration"])
    app.include_router(borrower_router, prefix="/api/v1/borrowers", tags=["Borrowers"])
    app.include_router(users_router,    prefix="/api/v1/users",     tags=["Users"])
    app.include_router(loan_notes_router, prefix="/api/v1",         tags=["Loan Notes"])
    app.include_router(portfolio_payment_router, prefix="/api/v1",  tags=["Portfolio Payments"])

    # ── Health check ───────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"])
    def health_check():
        return {"status": "ok"}

    return app


# Module-level app instance for uvicorn
app = create_app()
