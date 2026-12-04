from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ask, documents, graph, health
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.services.pipeline import fail_interrupted_jobs


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    factory = app.dependency_overrides.get(get_session_factory, get_session_factory)()
    fail_interrupted_jobs(factory)  # jobs cut off by a restart (e.g. uvicorn --reload) would poll forever
    yield


app = FastAPI(title="Sinapsia API", version=health.VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(graph.router)
app.include_router(ask.router)
