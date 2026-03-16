from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    agent_id: Optional[str] = None
    kb_ids: Optional[List[str]] = None  # 临时指定知识库（覆盖 agent 的配置）
    stream: bool = False


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationCreate(BaseModel):
    title: str = "新对话"
    agent_id: Optional[str] = None


class ConversationResponse(BaseModel):
    id: str
    title: str
    agent_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = []

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    message: MessageResponse
    conversation_id: str
