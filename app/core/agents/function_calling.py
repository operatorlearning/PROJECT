"""
FunctionCallingAgent — 类 LangGraph 的 ReAct 循环 Agent。

核心思路：
  ┌──────────────────────────────────────────────┐
  │  START                                        │
  │    ↓                                          │
  │  [LLM 决策] ──→ 有 tool_calls？               │
  │    │                 │ Yes                     │
  │    │ No              ↓                        │
  │    ↓           [执行工具]                      │
  │  [返回最终回答]    ↓                           │
  │                 [把结果反馈给 LLM] ──→ 循环     │
  └──────────────────────────────────────────────┘

LLM 自主决定：
  1) 是否需要调用工具
  2) 调用哪些工具、传什么参数
  3) 拿到结果后是否继续调用还是给出最终回答
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator, Dict, List, Optional

from app.core.agents.base import AgentConfig, BaseAgent
from app.core.llm.client import ChatMessage, LLMClient, LLMResponse, ToolCallInfo, get_llm_client
from app.core.tools.base import BaseTool, ToolRegistry, ToolResult, get_tool_registry

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 10  # 最大工具调用轮次，防止无限循环


@dataclass
class ToolCallRecord:
    """记录一次工具调用（用于展示给前端）"""
    tool_name: str
    arguments: Dict[str, Any]
    result: str
    success: bool


@dataclass
class AgentRunResult:
    """Agent 一次完整运行的结果"""
    content: str
    tool_calls: List[ToolCallRecord] = field(default_factory=list)

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0

    def format_with_tool_trace(self) -> str:
        """把工具调用过程格式化为 Markdown，嵌入最终回答前面"""
        if not self.tool_calls:
            return self.content

        parts = []
        parts.append('<tool_calls>')
        for i, tc in enumerate(self.tool_calls, 1):
            args_str = json.dumps(tc.arguments, ensure_ascii=False)
            status = "✅" if tc.success else "❌"
            parts.append(f"[{i}] {status} **{tc.tool_name}**({args_str})")
            # 限制结果长度
            result_preview = tc.result[:500] + ("..." if len(tc.result) > 500 else "")
            parts.append(f"    → {result_preview}")
        parts.append('</tool_calls>')
        parts.append("")
        parts.append(self.content)
        return "\n".join(parts)


class FunctionCallingAgent(BaseAgent):
    """
    支持函数调用的 Agent — 类 LangGraph 风格的 ReAct Agent。

    特点：
    - LLM 自主决定是否调用工具（不是规则匹配）
    - 支持单轮多次工具调用
    - 支持多轮工具链（一个工具结果触发下一次工具调用）
    - 工具执行结果自动反馈给 LLM 做最终总结
    """

    def __init__(
        self,
        config: AgentConfig,
        tool_names: Optional[List[str]] = None,
        llm_client: Optional[LLMClient] = None,
        registry: Optional[ToolRegistry] = None,
    ):
        super().__init__(config, llm_client)
        self.registry = registry or get_tool_registry()
        # 如果指定了 tool_names，只使用指定的工具；否则使用全部
        self.tool_names = tool_names
        self._tools_openai = self.registry.to_openai_tools(self.tool_names)

    def _get_system_prompt(self) -> str:
        """增强系统提示，加入工具使用引导"""
        base = self.config.system_prompt
        tool_list = self.registry.get_tools_by_names(self.tool_names) if self.tool_names else self.registry.list_all()

        if not tool_list:
            return base

        tool_desc = "\n".join(
            f"  - {t.name}: {t.description}" for t in tool_list
        )
        return (
            f"{base}\n\n"
            f"你拥有以下工具，可以在需要时自主决定是否调用：\n"
            f"{tool_desc}\n\n"
            f"工作方式：\n"
            f"1. 分析用户的问题，判断是否需要借助工具\n"
            f"2. 如果需要，调用合适的工具获取信息\n"
            f"3. 根据工具返回的结果，生成最终的详细回答\n"
            f"4. 你可以在一次对话中多次调用工具\n"
            f"5. 如果不需要工具就能回答，直接回答即可"
        )

    async def run(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> str:
        """运行 Agent，返回最终回答（含工具调用痕迹）"""
        result = await self.run_with_tools(user_input, history)
        return result.format_with_tool_trace()

    async def run_with_tools(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> AgentRunResult:
        """运行 Agent，返回结构化结果"""
        messages = self._build_agent_messages(user_input, history)
        tool_records: List[ToolCallRecord] = []

        for round_idx in range(MAX_TOOL_ROUNDS):
            logger.info("Agent 循环 #%d", round_idx + 1)

            # ① 请求 LLM 决策
            llm_resp = await self.llm.chat_with_tools(
                messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                tools=self._tools_openai if self._tools_openai else None,
            )

            # ② 没有工具调用 → 返回最终回答
            if not llm_resp.has_tool_calls:
                return AgentRunResult(
                    content=llm_resp.content or "",
                    tool_calls=tool_records,
                )

            # ③ 有工具调用 → 执行所有工具
            # 先把 assistant 的 tool_calls 消息加入上下文
            assistant_msg = ChatMessage(
                role="assistant",
                content=llm_resp.content or "",
                tool_calls=llm_resp.tool_calls,
            )
            messages.append(assistant_msg)

            for tc in llm_resp.tool_calls:
                logger.info(
                    "调用工具: %s(%s)",
                    tc.name,
                    json.dumps(tc.arguments, ensure_ascii=False),
                )

                # 执行工具
                tool_result = await self._execute_tool(tc)
                tool_records.append(ToolCallRecord(
                    tool_name=tc.name,
                    arguments=tc.arguments,
                    result=tool_result.to_str(),
                    success=tool_result.success,
                ))

                # 把工具结果添加到消息上下文
                messages.append(ChatMessage(
                    role="tool",
                    content=tool_result.to_str(),
                    tool_call_id=tc.id,
                    name=tc.name,
                ))

            # 继续循环，让 LLM 根据工具结果决定下一步

        # 超过最大轮次
        logger.warning("Agent 达到最大工具调用轮次 %d", MAX_TOOL_ROUNDS)
        final_resp = await self.llm.chat(messages, temperature=self.config.temperature)
        return AgentRunResult(content=final_resp, tool_calls=tool_records)

    async def run_stream(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> AsyncGenerator[str, None]:
        """
        流式运行 Agent。
        策略：先同步完成工具调用循环，输出工具调用痕迹，
        然后流式输出最终回答。
        """
        messages = self._build_agent_messages(user_input, history)
        tool_records: List[ToolCallRecord] = []

        for round_idx in range(MAX_TOOL_ROUNDS):
            # 请求 LLM 决策
            llm_resp = await self.llm.chat_with_tools(
                messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                tools=self._tools_openai if self._tools_openai else None,
            )

            if not llm_resp.has_tool_calls:
                # 没有工具调用了
                # 先输出工具调用痕迹
                if tool_records:
                    trace = self._format_tool_trace(tool_records)
                    yield trace
                    yield "\n\n"
                # 如果已有最终文本，输出它
                if llm_resp.content:
                    yield llm_resp.content
                else:
                    # 流式获取最终回答
                    async for chunk in self.llm.chat_stream(
                        messages,
                        temperature=self.config.temperature,
                        max_tokens=self.config.max_tokens,
                    ):
                        yield chunk
                return

            # 执行工具
            assistant_msg = ChatMessage(
                role="assistant",
                content=llm_resp.content or "",
                tool_calls=llm_resp.tool_calls,
            )
            messages.append(assistant_msg)

            for tc in llm_resp.tool_calls:
                tool_result = await self._execute_tool(tc)
                tool_records.append(ToolCallRecord(
                    tool_name=tc.name,
                    arguments=tc.arguments,
                    result=tool_result.to_str(),
                    success=tool_result.success,
                ))
                messages.append(ChatMessage(
                    role="tool",
                    content=tool_result.to_str(),
                    tool_call_id=tc.id,
                    name=tc.name,
                ))

        # 超过最大轮次
        if tool_records:
            yield self._format_tool_trace(tool_records)
            yield "\n\n"
        async for chunk in self.llm.chat_stream(messages, temperature=self.config.temperature):
            yield chunk

    async def _execute_tool(self, tc: ToolCallInfo) -> ToolResult:
        """执行单个工具调用"""
        tool = self.registry.get(tc.name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"未找到工具: {tc.name}",
            )
        try:
            return await tool.execute(**tc.arguments)
        except Exception as e:
            logger.exception("工具 %s 执行出错", tc.name)
            return ToolResult(success=False, error=str(e))

    def _build_agent_messages(
        self, user_input: str, history: Optional[List[ChatMessage]] = None
    ) -> List[ChatMessage]:
        """构建包含增强系统提示的消息列表"""
        messages = [ChatMessage(role="system", content=self._get_system_prompt())]
        if history:
            messages.extend(history)
        messages.append(ChatMessage(role="user", content=user_input))
        return messages

    @staticmethod
    def _format_tool_trace(records: List[ToolCallRecord]) -> str:
        parts = ["<tool_calls>"]
        for i, tc in enumerate(records, 1):
            args_str = json.dumps(tc.arguments, ensure_ascii=False)
            status = "✅" if tc.success else "❌"
            parts.append(f"[{i}] {status} **{tc.tool_name}**({args_str})")
            result_preview = tc.result[:500] + ("..." if len(tc.result) > 500 else "")
            parts.append(f"    → {result_preview}")
        parts.append("</tool_calls>")
        return "\n".join(parts)
