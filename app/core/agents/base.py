from typing import List, Optional, AsyncGenerator
from dataclasses import dataclass, field
import logging

from app.core.llm.client import LLMClient, ChatMessage, get_llm_client

logger = logging.getLogger(__name__)


@dataclass
class AgentConfig:
    name: str
    description: str = ""
    system_prompt: str = "你是一个智能助手，请尽力帮助用户解决问题。"
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2048
    tools: List[str] = field(default_factory=list)


class BaseAgent:
    """基础 Agent 类"""

    def __init__(self, config: AgentConfig, llm_client: Optional[LLMClient] = None):
        self.config = config
        self.llm = llm_client or get_llm_client()

    async def run(self, user_input: str, history: Optional[List[ChatMessage]] = None) -> str:
        """运行 Agent 处理用户输入"""
        messages = self._build_messages(user_input, history)
        response = await self.llm.chat(
            messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )
        return response

    async def run_stream(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> AsyncGenerator[str, None]:
        """流式运行 Agent"""
        messages = self._build_messages(user_input, history)
        async for chunk in self.llm.chat_stream(
            messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        ):
            yield chunk

    def _build_messages(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> List[ChatMessage]:
        messages = [ChatMessage(role="system", content=self.config.system_prompt)]
        if history:
            messages.extend(history)
        messages.append(ChatMessage(role="user", content=user_input))
        return messages


class ConversationAgent(BaseAgent):
    """对话 Agent"""

    def __init__(self, config: Optional[AgentConfig] = None, **kwargs):
        if config is None:
            config = AgentConfig(
                name="对话助手",
                description="通用对话 AI 助手",
                system_prompt="你是一个智能对话助手，擅长回答各种问题并进行自然对话。",
            )
        super().__init__(config, **kwargs)
