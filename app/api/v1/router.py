from fastapi import APIRouter
from app.api.v1.endpoints import agents, chat, health, knowledge, workflow

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["健康检查"])
api_router.include_router(agents.router, prefix="/agents", tags=["Agent 管理"])
api_router.include_router(chat.router, prefix="/chat", tags=["对话"])
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["知识库"])
api_router.include_router(workflow.router, prefix="/workflow", tags=["工作流"])
