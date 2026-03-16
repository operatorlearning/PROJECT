"""
RAG Agent：在回复前先检索知识库，将相关上下文注入 system prompt。
"""
from __future__ import annotations

import logging
from typing import AsyncGenerator, List, Optional

from app.core.agents.base import AgentConfig, BaseAgent
from app.core.llm.client import ChatMessage, LLMClient
from app.core.rag.retriever import RAGRetriever

logger = logging.getLogger(__name__)

RAG_SYSTEM_TEMPLATE = """{base_prompt}

你可以参考以下从知识库中检索到的相关资料来回答问题（如果相关的话）：

{context}

---
请基于以上参考资料（如有相关内容）以及你自身的知识，给出准确、详细的回答。
如果参考资料不足以回答问题，请如实告知并尽力回答。"""


class RAGAgent(BaseAgent):
    """
    带 RAG 检索能力的 Agent。
    每次响应前，先对用户输入做向量检索，将命中的文本块注入 system prompt。
    """

    def __init__(
        self,
        config: AgentConfig,
        kb_ids: List[str],
        top_k: int = 5,
        llm_client: Optional[LLMClient] = None,
    ):
        super().__init__(config, llm_client)
        self.kb_ids = kb_ids
        self.top_k = top_k

    async def run(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> str:
        retriever = RAGRetriever(self.kb_ids, top_k=self.top_k)
        chunks = await retriever.retrieve(user_input)
        context = retriever.format_context(chunks, max_chars=2000)

        augmented_config = self._make_augmented_config(context)
        messages = self._build_messages_with_config(user_input, history, augmented_config)
        return await self.llm.chat(
            messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )

    async def run_stream(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> AsyncGenerator[str, None]:
        retriever = RAGRetriever(self.kb_ids, top_k=self.top_k)
        chunks = await retriever.retrieve(user_input)
        context = retriever.format_context(chunks, max_chars=2000)

        augmented_config = self._make_augmented_config(context)
        messages = self._build_messages_with_config(user_input, history, augmented_config)
        async for chunk in self.llm.chat_stream(
            messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        ):
            yield chunk

    # ------------------------------------------------------------------
    def _make_augmented_config(self, context: str) -> AgentConfig:
        if not context:
            return self.config
        augmented_prompt = RAG_SYSTEM_TEMPLATE.format(
            base_prompt=self.config.system_prompt, context=context
        )
        from dataclasses import replace
        return replace(self.config, system_prompt=augmented_prompt)

    def _build_messages_with_config(
        self,
        user_input: str,
        history: Optional[List[ChatMessage]],
        config: AgentConfig,
    ) -> List[ChatMessage]:
        messages = [ChatMessage(role="system", content=config.system_prompt)]
        if history:
            messages.extend(history)
        messages.append(ChatMessage(role="user", content=user_input))
        return messages
