from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    pool_pre_ping=not _is_sqlite,
    connect_args=(
        {"check_same_thread": False} if _is_sqlite
        else {"keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 5}
    ),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize only local SQLite schemas; PostgreSQL schema changes are explicit.

    PostgreSQL production and ETL processes must use reviewed Alembic migrations.
    Application startup must never attempt implicit CREATE TABLE statements using
    a restricted runtime database role.
    """
    from . import models  # noqa: F401 (register tables)

    if _is_sqlite:
        Base.metadata.create_all(engine)
