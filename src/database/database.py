import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base
from paneles.constants import DB_PATH

engine = None
SessionLocal = None


def init_db():
    """
    (Re)initialize the SQLAlchemy engine & session factory using
    the current DATABASE_URL env var.
    """
    global engine, SessionLocal
    db_url = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")
    if engine:
        engine.dispose()

    engine = create_engine(db_url, echo=True)
    SessionLocal = sessionmaker(bind=engine)

    Base.metadata.create_all(bind=engine)
