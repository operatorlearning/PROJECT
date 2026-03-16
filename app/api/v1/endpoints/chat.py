from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import json

from app.core.database import get_db
from app.services.chat_service import ChatService
from app.services.agent_service import AgentService
from app.core.agents.rag_agent import RAGAgent
from app.core.agents.base import AgentConfig
from app.core.agents.function_calling import FunctionCallingAgent
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    MessageResponse,
)

router = APIRouter()


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(db: AsyncSession = Depends(get_db)):
    service = ChatService(db)
    return await service.list_conversations()


@router.post("/conversations", response_model=ConversationResponse, status_code=201)
async def create_conversation(data: ConversationCreate, db: AsyncSession = Depends(get_db)):
    service = ChatService(db)
    return await service.create_conversation(data)


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    service = ChatService(db)
    conv = await service.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")
    return conv


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)):
    service = ChatService(db)
    deleted = await service.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="对话不存在")


@router.post("/send")
async def send_message(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """发送消息（支持普通和流式响应）"""
    chat_service = ChatService(db)
    agent = None

    # 如果指定了 agent，加载它
    if request.agent_id:
        agent_service = AgentService(db)
        agent_db = await agent_service.get_agent(request.agent_id)
        if agent_db:
            agent = agent_service.build_agent(agent_db, extra_kb_ids=request.kb_ids)
    elif request.kb_ids:
        # 没有指定 agent 但指定了知识库 → 临时 RAG agent
        config = AgentConfig(
            name="RAG 助手",
            system_prompt="你是一个智能问答助手，请基于提供的参考资料回答问题。",
        )
        agent = RAGAgent(config=config, kb_ids=request.kb_ids)
    else:
        # 默认使用带工具的 Agent（让普通对话也能调用工具）
        config = AgentConfig(
            name="AgentFlow 助手",
            system_prompt="你是 AgentFlow AI 助手，一个智能的对话机器人。你可以回答各种问题，并且在需要时主动使用工具来获取实时信息。",
        )
        agent = FunctionCallingAgent(config=config)  # 使用所有工具

    if request.stream:
        # 流式响应
        async def generate():
            async for chunk in chat_service.chat_stream(
                request.message, request.conversation_id, agent
            ):
                yield f"data: {json.dumps({'content': chunk})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")

    # 普通响应
    assistant_msg, conversation_id = await chat_service.chat(
        request.message, request.conversation_id, agent
    )

    return {
        "message": {
            "id": assistant_msg.id,
            "conversation_id": assistant_msg.conversation_id,
            "role": assistant_msg.role,
            "content": assistant_msg.content,
            "created_at": assistant_msg.created_at.isoformat(),
        },
        "conversation_id": conversation_id,
    }
