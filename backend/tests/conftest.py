"""Shared fixtures. `env`: the API on a temporary SQLite file with the fake pipeline (tests/pipeline_fakes.py)."""

import pytest
from fastapi.testclient import TestClient
from pipeline_fakes import FakePipeline
from sqlalchemy.orm import sessionmaker

from app.api.documents import get_job_queue, get_pipeline
from app.core.config import Settings, get_settings
from app.core.database import create_db_engine, get_session_factory, init_db
from app.main import app


class InlineJobs:
    def submit(self, fn, *args) -> None:
        fn(*args)


@pytest.fixture
def env(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    pipeline = FakePipeline()
    settings = Settings(_env_file=None, uploads_dir=tmp_path / "uploads")
    app.dependency_overrides[get_session_factory] = lambda: factory
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_job_queue] = lambda: InlineJobs()  # the job has run when the request returns
    yield TestClient(app), factory, pipeline
    app.dependency_overrides.clear()
