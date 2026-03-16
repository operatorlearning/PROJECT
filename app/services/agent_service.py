from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.agent import Agent
from app.schemas.agent import AgentCreate, AgentUpdate
from app.core.agents.base import BaseAgent, AgentConfig
from app.core.agents.rag_agent import RAGAgent
from app.core.agents.function_calling import FunctionCallingAgent


class AgentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_agents(self) -> List[Agent]:
        result = await self.db.execute(
            select(Agent).where(Agent.is_active == True).order_by(Agent.created_at)
        )
        return list(result.scalars().all())

    async def get_agent(self, agent_id: str) -> Optional[Agent]:
        result = await self.db.execute(select(Agent).where(Agent.id == agent_id))
        return result.scalar_one_or_none()

    async def create_agent(self, data: AgentCreate) -> Agent:
        agent = Agent(**data.model_dump())
        self.db.add(agent)
        await self.db.flush()
        await self.db.refresh(agent)
        return agent

    async def update_agent(self, agent_id: str, data: AgentUpdate) -> Optional[Agent]:
        agent = await self.get_agent(agent_id)
        if not agent:
            return None
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(agent, key, value)
        await self.db.flush()
        await self.db.refresh(agent)
        return agent

    async def delete_agent(self, agent_id: str) -> bool:
        agent = await self.get_agent(agent_id)
        if not agent:
            return False
        await self.db.delete(agent)
        return True

    def build_agent(self, agent_db: Agent, extra_kb_ids: list | None = None) -> BaseAgent:
        """从数据库记录构建 Agent 实例。

        自动选择策略（类似 LangGraph 路由）：
        - 有 tools → FunctionCallingAgent（可同时带 RAG）
        - 有 kb_ids → RAGAgent
        - 否则 → BaseAgent
        """
        config = AgentConfig(
            name=agent_db.name,
            description=agent_db.description,
            system_prompt=agent_db.system_prompt,
            model=agent_db.model,
            temperature=agent_db.temperature,
            max_tokens=agent_db.max_tokens,
            tools=list(agent_db.tools or []),
        )
        kb_ids = list(agent_db.kb_ids or [])
        if extra_kb_ids:
            for kid in extra_kb_ids:
                if kid not in kb_ids:
                    kb_ids.append(kid)

        tool_names = list(agent_db.tools or [])

        # 有工具 → FunctionCallingAgent（最灵活）
        if tool_names:
            return FunctionCallingAgent(config=config, tool_names=tool_names)

        # 有知识库 → RAGAgent
        if kb_ids:
            return RAGAgent(config=config, kb_ids=kb_ids)

        # 纯对话
        return BaseAgent(config)
