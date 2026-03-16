"""
内置工具集合：天气查询、当前时间、计算器、网络搜索
"""
from __future__ import annotations

import datetime
import json
import math
import logging
import random
from typing import Any, List

import httpx

from app.core.tools.base import BaseTool, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


# ============================================================
# 1. 天气查询
# ============================================================
class WeatherTool(BaseTool):
    """查询指定城市的当前天气信息"""

    @property
    def name(self) -> str:
        return "get_weather"

    @property
    def description(self) -> str:
        return "查询指定城市的当前天气情况，包括温度、天气状况、湿度和风速等信息。"

    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="city",
                type="string",
                description="要查询天气的城市名称，例如 '北京'、'上海'、'New York'",
            ),
        ]

    async def execute(self, **kwargs: Any) -> ToolResult:
        city = kwargs.get("city", "")
        if not city:
            return ToolResult(success=False, error="请提供城市名称")

        # 尝试使用 wttr.in 免费天气 API
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"https://wttr.in/{city}",
                    params={"format": "j1"},
                    headers={"Accept-Language": "zh-CN"},
                )
                resp.raise_for_status()
                data = resp.json()

                current = data.get("current_condition", [{}])[0]
                area = data.get("nearest_area", [{}])[0]

                # 优先使用中文描述
                desc_list = current.get("lang_zh", [])
                weather_desc = desc_list[0].get("value", "") if desc_list else ""
                if not weather_desc:
                    weather_desc = current.get("weatherDesc", [{}])[0].get("value", "未知")

                area_name = area.get("areaName", [{}])[0].get("value", city)
                country = area.get("country", [{}])[0].get("value", "")

                result = {
                    "城市": f"{area_name}, {country}" if country else area_name,
                    "温度": f"{current.get('temp_C', '?')}°C",
                    "体感温度": f"{current.get('FeelsLikeC', '?')}°C",
                    "天气": weather_desc,
                    "湿度": f"{current.get('humidity', '?')}%",
                    "风速": f"{current.get('windspeedKmph', '?')} km/h",
                    "风向": current.get("winddir16Point", "?"),
                    "能见度": f"{current.get('visibility', '?')} km",
                    "紫外线指数": current.get("uvIndex", "?"),
                    "观测时间": current.get("localObsDateTime", current.get("observation_time", "?")),
                }
                return ToolResult(success=True, data=result)

        except Exception as e:
            logger.warning("wttr.in 请求失败: %s, 回退到模拟数据", e)
            return self._mock_weather(city)

    @staticmethod
    def _mock_weather(city: str) -> ToolResult:
        """在 API 不可用时返回模拟数据"""
        conditions = ["晴", "多云", "阴", "小雨", "阵雨", "雷阵雨", "小雪", "雾"]
        temp = random.randint(-5, 38)
        result = {
            "城市": city,
            "温度": f"{temp}°C",
            "体感温度": f"{temp + random.randint(-3, 3)}°C",
            "天气": random.choice(conditions),
            "湿度": f"{random.randint(20, 95)}%",
            "风速": f"{random.randint(0, 50)} km/h",
            "数据来源": "模拟数据（API 暂不可用）",
        }
        return ToolResult(success=True, data=result)


# ============================================================
# 2. 当前时间
# ============================================================
class CurrentTimeTool(BaseTool):
    """获取当前日期和时间"""

    @property
    def name(self) -> str:
        return "get_current_time"

    @property
    def description(self) -> str:
        return "获取当前的日期和时间信息，可以指定时区。"

    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="timezone",
                type="string",
                description="时区名称，如 'Asia/Shanghai'、'America/New_York'、'Europe/London'，默认 'Asia/Shanghai'",
                required=False,
            ),
        ]

    async def execute(self, **kwargs: Any) -> ToolResult:
        tz_name = kwargs.get("timezone", "Asia/Shanghai")
        try:
            import zoneinfo
            tz = zoneinfo.ZoneInfo(tz_name)
        except Exception:
            tz = datetime.timezone(datetime.timedelta(hours=8))
            tz_name = "Asia/Shanghai (默认)"

        now = datetime.datetime.now(tz)
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

        result = {
            "日期": now.strftime("%Y年%m月%d日"),
            "时间": now.strftime("%H:%M:%S"),
            "星期": weekdays[now.weekday()],
            "时区": tz_name,
            "时间戳": int(now.timestamp()),
        }
        return ToolResult(success=True, data=result)


# ============================================================
# 3. 计算器
# ============================================================
class CalculatorTool(BaseTool):
    """执行数学计算"""

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return "执行数学运算。支持加减乘除、幂运算、三角函数、对数等。输入数学表达式即可。"

    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="expression",
                type="string",
                description="要计算的数学表达式，例如 '2 + 3 * 4'、'sqrt(144)'、'sin(pi/2)'",
            ),
        ]

    async def execute(self, **kwargs: Any) -> ToolResult:
        expr = kwargs.get("expression", "")
        if not expr:
            return ToolResult(success=False, error="请提供数学表达式")

        # 安全的数学计算环境
        safe_dict = {
            "abs": abs, "round": round, "min": min, "max": max,
            "pow": pow, "sum": sum, "int": int, "float": float,
            # math 函数
            "pi": math.pi, "e": math.e, "tau": math.tau, "inf": math.inf,
            "sqrt": math.sqrt, "cbrt": lambda x: x ** (1/3),
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "asin": math.asin, "acos": math.acos, "atan": math.atan,
            "log": math.log, "log2": math.log2, "log10": math.log10,
            "exp": math.exp, "factorial": math.factorial,
            "ceil": math.ceil, "floor": math.floor,
            "gcd": math.gcd,
            "radians": math.radians, "degrees": math.degrees,
        }

        try:
            result = eval(expr, {"__builtins__": {}}, safe_dict)
            return ToolResult(success=True, data={
                "表达式": expr,
                "结果": result,
            })
        except Exception as e:
            return ToolResult(success=False, error=f"计算出错: {e}")


# ============================================================
# 4. 网络搜索 (模拟)
# ============================================================
class WebSearchTool(BaseTool):
    """搜索互联网获取相关信息"""

    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "在互联网上搜索信息，获取最新的网页搜索结果。适合查询实时新闻、最新数据等。"

    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                type="string",
                description="搜索关键词",
            ),
            ToolParameter(
                name="num_results",
                type="integer",
                description="期望返回的结果数量，1-5",
                required=False,
            ),
        ]

    async def execute(self, **kwargs: Any) -> ToolResult:
        query = kwargs.get("query", "")
        if not query:
            return ToolResult(success=False, error="请提供搜索关键词")

        num = min(int(kwargs.get("num_results", 3)), 5)

        # 模拟结果（接入真实的搜索 API 后替换此处）
        results = []
        for i in range(num):
            results.append({
                "title": f"关于「{query}」的搜索结果 {i+1}",
                "snippet": f"这是一条与「{query}」相关的搜索摘要信息。实际部署时可接入 Google/Bing/DuckDuckGo API 获取真实结果。",
                "url": f"https://example.com/search?q={query}&p={i+1}",
            })

        return ToolResult(success=True, data={
            "query": query,
            "total_results": num,
            "results": results,
            "notice": "当前为模拟数据，可在 WebSearchTool 中接入真实搜索 API",
        })


# ============================================================
# 注册所有内置工具
# ============================================================
def register_builtin_tools() -> None:
    """注册所有内置工具到全局注册表"""
    from app.core.tools.base import get_tool_registry

    registry = get_tool_registry()
    for tool_cls in [WeatherTool, CurrentTimeTool, CalculatorTool, WebSearchTool]:
        registry.register(tool_cls())

    logger.info(
        "已注册 %d 个内置工具: %s",
        len(registry.list_names()),
        ", ".join(registry.list_names()),
    )
