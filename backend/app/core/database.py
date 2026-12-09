"""SQLite engine and table creation (DECISIONS §15.8: SQLAlchemy 2.x, create_all, no Alembic)."""

from __future__ import annotations

import logging
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.models import Base

BUSY_TIMEOUT_SECONDS = 30


def create_db_engine(url: str | None = None) -> Engine:
    """Engine for `url`, or for the configured SQLite file (creating its folder)."""
    if url is None:
        path = get_settings().sqlite_path
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path}"
    # `timeout` is SQLite's busy timeout: a writer waits for the lock instead of failing at once ("database is locked").
    engine = create_engine(url, connect_args={"timeout": BUSY_TIMEOUT_SECONDS})

    @event.listens_for(engine, "connect")
    def _configure(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        # WAL: readers (the app polling /documents and /graph) no longer wait for the writer of a long job
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    return engine


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
    # create_all leaves an existing table as it is: an index added later has to be created on its own
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            try:
                index.create(engine, checkfirst=True)
            except (OperationalError, IntegrityError):
                # e.g. a unique index on rows an older version left duplicated: the server must still start
                logging.getLogger(__name__).warning("index %s could not be created", index.name, exc_info=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Sessions on the configured SQLite file, tables created. The API depends on this (tests override it)."""
    engine = create_db_engine()
    init_db(engine)
    return sessionmaker(engine, expire_on_commit=False)
