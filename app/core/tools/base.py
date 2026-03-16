"""
工具基类与工具注册表。

设计思路类似 LangGraph：
- 每个 Tool 是一个独立的可调用单元
- ToolRegistry 统一管理所有可用工具
- 工具可以自动转换为 OpenAI function calling 格式
"""
from __future__ import annotations

import abc
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ToolParameter:
    """工具参数定义"""
    name: str
    type: str  # string, number, integer, boolean, array, object
    description: str
    required: bool = True
    enum: Optional[List[str]] = None


@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    data: Any = None
    error: Optional[str] = None

    def to_str(self) -> str:
        if self.success:
            if isinstance(self.data, (dict, list)):
                return json.dumps(self.data, ensure_ascii=False, indent=2)
            return str(self.data)
        return f"[错误] {self.error}"


class BaseTool(abc.ABC):
    """工具基类 — 所有自定义工具继承此类"""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """工具的唯一标识名称"""
        ...

    @property
    @abc.abstractmethod
    def description(self) -> str:
        """工具功能描述（会发给 LLM）"""
        ...

    @property
    @abc.abstractmethod
    def parameters(self) -> List[ToolParameter]:
        """工具参数列表"""
        ...

    @abc.abstractmethod
    async def execute(self, **kwargs: Any) -> ToolResult:
        """执行工具逻辑"""
        ...

    def to_openai_tool(self) -> Dict[str, Any]:
        """将工具转为 OpenAI function calling 格式"""
        properties: Dict[str, Any] = {}
        required: List[str] = []

        for p in self.parameters:
            prop: Dict[str, Any] = {"type": p.type, "description": p.description}
            if p.enum:
                prop["enum"] = p.enum
            properties[p.name] = prop
            if p.required:
                required.append(p.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }


class ToolRegistry:
    """工具注册表 — 管理所有可用工具"""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool
        logger.info("注册工具: %s", tool.name)

    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)

    def get_tools_by_names(self, names: List[str]) -> List[BaseTool]:
        """按名称列表获取工具（忽略不存在的）"""
        return [t for n in names if (t := self._tools.get(n))]

    def list_all(self) -> List[BaseTool]:
        return list(self._tools.values())

    def list_names(self) -> List[str]:
        return list(self._tools.keys())

    def to_openai_tools(self, names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """返回 OpenAI tools 格式（可按名称过滤）"""
        tools = self.get_tools_by_names(names) if names else self.list_all()
        return [t.to_openai_tool() for t in tools]


# --- 全局注册表单例 ---
_global_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
    return _global_registry
