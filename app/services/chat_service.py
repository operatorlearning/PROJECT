from typing import List, Optional, AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation, Message
from app.schemas.chat import ConversationCreate
from app.core.llm.client import ChatMessage, get_llm_client
from app.core.agents.base import BaseAgent, AgentConfig, ConversationAgent


class ChatService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_conversations(self) -> List[Conversation]:
        result = await self.db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        result = await self.db.execute(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        return result.scalar_one_or_none()

    async def create_conversation(self, data: ConversationCreate) -> Conversation:
        conv = Conversation(**data.model_dump())
        self.db.add(conv)
        await self.db.flush()
        await self.db.refresh(conv)
        return conv

    async def delete_conversation(self, conversation_id: str) -> bool:
        conv = await self.get_conversation(conversation_id)
        if not conv:
            return False
        await self.db.delete(conv)
        return True

    async def chat(
        self,
        user_message: str,
        conversation_id: Optional[str] = None,
        agent: Optional[BaseAgent] = None,
    ) -> tuple[Message, str]:
        """处理用户消息，返回 (user_message_obj, assistant_content)"""
        # 获取或创建对话
        if conversation_id:
            conv = await self.get_conversation(conversation_id)
        else:
            conv = None

        if not conv:
            conv = Conversation(
                title=user_message[:50] + ("..." if len(user_message) > 50 else "")
            )
            self.db.add(conv)
            await self.db.flush()
            await self.db.refresh(conv)

        # 保存用户消息
        user_msg = Message(
            conversation_id=conv.id,
            role="user",
            content=user_message,
        )
        self.db.add(user_msg)
        await self.db.flush()

        # 获取历史消息
        result = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at)
        )
        all_messages = list(result.scalars().all())
        history = [
            ChatMessage(role=m.role, content=m.content)
            for m in all_messages[:-1]  # 排除刚添加的用户消息
        ]

        # 获取 AI 回复
        if agent is None:
            agent = ConversationAgent()

        response_content = await agent.run(user_message, history)

        # 保存助手消息
        assistant_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=response_content,
        )
        self.db.add(assistant_msg)
        await self.db.flush()
        await self.db.refresh(user_msg)
        await self.db.refresh(assistant_msg)

        return assistant_msg, conv.id

    async def chat_stream(
        self,
        user_message: str,
        conversation_id: Optional[str] = None,
        agent: Optional[BaseAgent] = None,
    ) -> AsyncGenerator[str, None]:
        """流式聊天"""
        if agent is None:
            agent = ConversationAgent()

        full_response = ""
        async for chunk in agent.run_stream(user_message):
            full_response += chunk
            yield chunk
