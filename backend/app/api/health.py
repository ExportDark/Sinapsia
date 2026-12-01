from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter()

VERSION = "0.1.0"


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "version": VERSION,
        "llm_configured": settings.llm_configured,
    }
