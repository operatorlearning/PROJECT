from typing import Any, Dict, List, Optional, AsyncGenerator
from dataclasses import dataclass, field
import httpx
import json
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ToolCallInfo:
    """LLM 返回的工具调用信息"""
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant" | "tool"
    content: str
    # 以下字段用于 function calling
    tool_calls: Optional[List[ToolCallInfo]] = None
    tool_call_id: Optional[str] = None  # role=tool 时使用
    name: Optional[str] = None          # role=tool 时使用

    def to_api_dict(self) -> Dict[str, Any]:
        """转为 OpenAI API 格式"""
        msg: Dict[str, Any] = {"role": self.role}
        if self.content is not None:
            msg["content"] = self.content
        if self.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments, ensure_ascii=False)
                            if isinstance(tc.arguments, dict)
                            else tc.arguments,
                    },
                }
                for tc in self.tool_calls
            ]
            # 有 tool_calls 时 content 可为 null
            if not self.content:
                msg["content"] = None
        if self.role == "tool":
            if self.tool_call_id:
                msg["tool_call_id"] = self.tool_call_id
            if self.name:
                msg["name"] = self.name
        return msg


@dataclass
class LLMResponse:
    """LLM 响应（可能包含文本或工具调用）"""
    content: Optional[str] = None
    tool_calls: Optional[List[ToolCallInfo]] = None
    finish_reason: str = "stop"

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class LLMClient:
    """统一的 LLM 客户端，支持 OpenAI 兼容接口和 Function Calling"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.base_url = (base_url or settings.OPENAI_BASE_URL).rstrip("/")
        self.model = model or settings.DEFAULT_MODEL

    async def chat(
        self,
        messages: List[ChatMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """发送聊天请求（纯文本返回，向后兼容）"""
        resp = await self.chat_with_tools(
            messages, temperature=temperature, max_tokens=max_tokens, tools=tools,
        )
        return resp.content or ""

    async def chat_with_tools(
        self,
        messages: List[ChatMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> LLMResponse:
        """发送聊天请求，返回完整 LLMResponse（可能包含 tool_calls）"""
        if not self.api_key or self.api_key.startswith("sk-your"):
            return LLMResponse(content=self._mock_response(messages))

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [m.to_api_dict() for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        choice = data["choices"][0]
        message = choice["message"]
        finish_reason = choice.get("finish_reason", "stop")

        # 解析 tool_calls
        tool_calls = None
        if message.get("tool_calls"):
            tool_calls = []
            for tc in message["tool_calls"]:
                fn = tc["function"]
                try:
                    args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
                except json.JSONDecodeError:
                    args = {"raw": fn["arguments"]}
                tool_calls.append(ToolCallInfo(
                    id=tc["id"],
                    name=fn["name"],
                    arguments=args,
                ))

        return LLMResponse(
            content=message.get("content"),
            tool_calls=tool_calls,
            finish_reason=finish_reason,
        )

    async def chat_stream(
        self,
        messages: List[ChatMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """流式聊天请求"""
        if not self.api_key or self.api_key.startswith("sk-your"):
            mock = self._mock_response(messages)
            for char in mock:
                yield char
            return

        payload = {
            "model": self.model,
            "messages": [m.to_api_dict() for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            delta = data["choices"][0]["delta"]
                            if "content" in delta and delta["content"]:
                                yield delta["content"]
                        except (json.JSONDecodeError, KeyError):
                            continue

    def _mock_response(self, messages: List[ChatMessage]) -> str:
        """未配置 API Key 时的模拟回复"""
        last_user = next(
            (m.content for m in reversed(messages) if m.role == "user"), ""
        )
        return (
            f"【演示模式】您好！我是 AgentFlow AI 助手。\n\n"
            f"您说：「{last_user}」\n\n"
            f"请在 .env 文件中配置 OPENAI_API_KEY 以使用真实的 AI 功能。"
        )


_default_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取默认 LLM 客户端（单例）"""
    global _default_client
    if _default_client is None:
        _default_client = LLMClient()
    return _default_client
