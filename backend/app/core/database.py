"""SQLite engine and table creation (DECISIONS §15.8: SQLAlchemy 2.x, create_all, no Alembic)."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, event

from app.core.config import get_settings
from app.models import Base


def create_db_engine(url: str | None = None) -> Engine:
    """Engine for `url`, or for the configured SQLite file (creating its folder)."""
    if url is None:
        path = get_settings().sqlite_path
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path}"
    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
