import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api import ask, documents, graph, health
from app.api.documents import get_pipeline
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.limits import RequestGuard
from app.services.pipeline import JOBS, fail_interrupted_jobs


def _warm_up_quietly(warm_up) -> None:
    try:
        warm_up()
    except Exception:  # a failed warm-up only means the first question loads things itself
        logging.getLogger(__name__).warning("warm-up failed", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    factory = app.dependency_overrides.get(get_session_factory, get_session_factory)()
    fail_interrupted_jobs(factory)  # jobs cut off by a restart (e.g. uvicorn --reload) would poll forever
    # The models load in the background: the API answers right away and the first question no longer waits ~13 s.
    # Tests override the pipeline with a fake one that has no warm_up.
    warm_up = getattr(app.dependency_overrides.get(get_pipeline, get_pipeline)(), "warm_up", None)
    if warm_up is not None:
        threading.Thread(target=_warm_up_quietly, args=(warm_up,), name="warm-up", daemon=True).start()
    JOBS.start()
    yield
    JOBS.stop()  # the worker is a daemon: a job still running does not hold the server open


app = FastAPI(title="Sinapsia API", version=health.VERSION, lifespan=lifespan)
app.add_middleware(RequestGuard)  # added first = innermost: it sees the request after CORS answered a preflight
app.add_middleware(GZipMiddleware, minimum_size=1024)  # /graph and /documents are JSON that compresses ~10x
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's 422 for FastAPI-shaped `detail`, but without echoing the input back: a value that is not valid
    UTF-8 (a lone surrogate) cannot be encoded in the response, which turned a 422 into a 500."""
    detail = [{"type": e.get("type"), "loc": list(e.get("loc", ())), "msg": e.get("msg")} for e in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


app.include_router(health.router)
app.include_router(documents.router)
app.include_router(graph.router)
app.include_router(ask.router)
