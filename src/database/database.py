import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base
from paneles.constants import DB_PATH

engine = None
SessionLocal = None


def init_db():
    """Configure the SQLAlchemy engine and session factory. Does not open a connection."""
    global engine, SessionLocal
    db_url = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")
    if engine:
        engine.dispose()
    engine = create_engine(db_url, echo=True)
    SessionLocal = sessionmaker(bind=engine)


def create_tables():
    """Create tables if they don't exist. Requires a live DB connection."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session():
    """Yield a SQLAlchemy session, rolling back on exception and always closing."""
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
