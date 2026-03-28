from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config import get_settings


def _make_engine():
    cfg = get_settings()
    connect_args = {"check_same_thread": False} if "sqlite" in cfg.database_url else {}
    return create_engine(cfg.database_url, connect_args=connect_args)


engine = _make_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables if they do not yet exist."""
    from models import Base  # noqa: PLC0415 – avoid circular import at module level
    Base.metadata.create_all(bind=engine)
