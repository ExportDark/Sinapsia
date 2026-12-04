from fastapi import FastAPI

from app.api import ask, documents, graph, health

app = FastAPI(title="Sinapsia API", version=health.VERSION)
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(graph.router)
app.include_router(ask.router)
