from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_settings = get_settings()
engine = create_engine(_settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(bind=None) -> None:
    """Create all tables; on PostgreSQL also enable TimescaleDB and the hypertable."""
    from app import models  # noqa: F401  (registers models)

    bind = bind or engine
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        with bind.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
    Base.metadata.create_all(bind)
    if is_pg:
        with bind.begin() as conn:
            conn.execute(
                text(
                    "SELECT create_hypertable('book_snapshots', 'captured_at', "
                    "if_not_exists => TRUE, migrate_data => TRUE)"
                )
            )
            conn.execute(
                text(
                    "SELECT create_hypertable('keyword_rank_snapshots', 'captured_at', "
                    "if_not_exists => TRUE, migrate_data => TRUE)"
                )
            )
