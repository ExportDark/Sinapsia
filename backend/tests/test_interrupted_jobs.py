"""Jobs left unfinished by a previous server run end as errors at startup."""

from fastapi.testclient import TestClient

from app.main import app
from app.models import Document, Job
from app.services.pipeline import INTERRUPTED


def test_startup_marks_unfinished_jobs_as_errors(env) -> None:
    _, factory, _ = env
    with factory() as session:
        for job_id, status in (("p", "pending"), ("r", "processing"), ("ok", "done"), ("e", "error")):
            session.add(Document(id=f"d-{job_id}", title="Doc", source_type="text", page_count=0))
            session.add(Job(id=job_id, document_id=f"d-{job_id}", status=status, progress=50, error=None))
        session.commit()
    with TestClient(app) as client:  # the context manager runs the lifespan
        jobs = {j: client.get(f"/jobs/{j}").json() for j in ("p", "r", "ok", "e")}
    assert jobs["p"]["status"] == jobs["r"]["status"] == "error"
    assert jobs["p"]["error"] == jobs["r"]["error"] == INTERRUPTED
    assert jobs["ok"]["status"] == "done" and jobs["e"]["error"] is None
