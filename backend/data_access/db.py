import os
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

# Support DATABASE_URL env var with SQLite default for development
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./loan_management.db")


def get_engine(db_url: str):
    """
    Create a SQLAlchemy engine with appropriate connection pool settings.

    - SQLite: uses StaticPool with check_same_thread=False for thread safety
    - PostgreSQL: uses default pool with pool_size=5, max_overflow=10, pool_timeout=30
    """
    if db_url.startswith("sqlite"):
        return create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_engine(
        db_url,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
    )


# Module-level engine and session factory, built from DATABASE_URL on import
engine = get_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_session():
    """
    Context manager that yields a SQLAlchemy session.

    Automatically commits on success, rolls back on exception, and
    always closes the session on exit.
    """
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db():
    """
    FastAPI dependency that yields a database session.

    Usage:
        @app.get("/example")
        def example(db: Session = Depends(get_db)):
            ...
    """
    with get_session() as session:
        yield session
