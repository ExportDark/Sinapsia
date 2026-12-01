from fastapi import FastAPI

from app.api import health

app = FastAPI(title="Sinapsia API", version=health.VERSION)
app.include_router(health.router)
