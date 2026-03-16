from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class AgentCreate(BaseModel):
    name: str
    description: str = ""
    system_prompt: str = "你是一个智能助手，请尽力帮助用户解决问题。"
    model: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 2048
    tools: List[str] = []
    kb_ids: List[str] = []  # 关联知识库 ID
    avatar: str = "🤖"


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    tools: Optional[List[str]] = None
    kb_ids: Optional[List[str]] = None
    avatar: Optional[str] = None
    is_active: Optional[bool] = None


class AgentResponse(BaseModel):
    id: str
    name: str
    description: str
    system_prompt: str
    model: str
    temperature: float
    max_tokens: int
    tools: List[str]
    kb_ids: List[str] = []
    is_active: bool
    avatar: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
