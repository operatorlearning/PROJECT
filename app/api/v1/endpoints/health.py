from fastapi import APIRouter
from app.core.config import settings

router = APIRouter()


@router.get("")
async def health():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "llm_configured": settings.is_openai_configured,
    }
