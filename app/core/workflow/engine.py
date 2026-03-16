"""
工作流执行引擎 —— 按拓扑顺序遍历 DAG，逐节点执行。
支持节点类型: start / llm / condition / knowledge_retrieval / code / output
"""
from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List

from app.core.config import settings
from app.core.llm.client import ChatMessage, LLMClient

logger = logging.getLogger(__name__)


class WorkflowEngine:
    """Execute a workflow DAG defined by nodes + edges."""

    def __init__(self):
        self.providers: Dict[str, Dict[str, str]] = {
            "default": {
                "api_key": settings.OPENAI_API_KEY,
                "base_url": settings.OPENAI_BASE_URL,
                "model": settings.DEFAULT_MODEL,
            },
        }

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------
    async def execute(
        self,
        nodes: List[Dict],
        edges: List[Dict],
        input_text: str = "",
    ) -> Dict[str, Any]:
        node_map = {n["id"]: n for n in nodes}

        # adjacency: source → [edge, ...]
        adj: Dict[str, List[Dict]] = defaultdict(list)
        for edge in edges:
            adj[edge["source"]].append(edge)

        # Find start node
        start_id = next(
            (n["id"] for n in nodes if n["type"] == "start"), None
        )
        if not start_id:
            raise ValueError("工作流缺少【开始】节点")

        results: Dict[str, Dict] = {}
        results[start_id] = {"output": input_text, "status": "completed"}

        # BFS
        queue: list[str] = [start_id]
        visited = {start_id}
        execution_order = [start_id]

        while queue:
            current_id = queue.pop(0)
            current_node = node_map[current_id]

            # Execute (skip if already executed, e.g. start)
            if current_id not in results:
                node_input = self._gather_input(current_id, edges, results)
                try:
                    output = await self._execute_node(current_node, node_input)
                    results[current_id] = {"output": output, "status": "completed"}
                except Exception as exc:
                    logger.error("Node %s failed: %s", current_id, exc)
                    results[current_id] = {
                        "output": "",
                        "status": "failed",
                        "error": str(exc),
                    }
                    continue

            # Determine outgoing edges
            out_edges = adj.get(current_id, [])
            if current_node["type"] == "condition":
                branch = self._evaluate_condition(
                    current_node, results[current_id]["output"]
                )
                out_edges = [
                    e for e in out_edges
                    if e.get("sourceHandle", "output") == branch
                ]

            for edge in out_edges:
                target = edge["target"]
                if target not in visited:
                    visited.add(target)
                    execution_order.append(target)
                    queue.append(target)

        # Collect final output from *output* nodes
        final_output = ""
        for n in nodes:
            if n["type"] == "output" and n["id"] in results:
                final_output = results[n["id"]]["output"]

        return {
            "output": final_output,
            "node_results": {
                nid: {
                    "output": r.get("output", "")[:2000],
                    "status": r.get("status", "unknown"),
                    "error": r.get("error"),
                }
                for nid, r in results.items()
            },
            "execution_order": execution_order,
        }

    # ------------------------------------------------------------------
    # Input gathering
    # ------------------------------------------------------------------
    def _gather_input(
        self, node_id: str, edges: List[Dict], results: Dict
    ) -> str:
        parts: list[str] = []
        for edge in edges:
            if edge["target"] == node_id and edge["source"] in results:
                src = results[edge["source"]]
                if src.get("status") == "completed":
                    parts.append(src["output"])
        return "\n".join(parts) if parts else ""

    # ------------------------------------------------------------------
    # Node dispatcher
    # ------------------------------------------------------------------
    async def _execute_node(self, node: Dict, input_text: str) -> str:
        ntype = node["type"]
        data = node.get("data", {})

        if ntype in ("start", "output"):
            return input_text
        if ntype == "llm":
            return await self._run_llm(data, input_text)
        if ntype == "condition":
            return input_text
        if ntype == "knowledge_retrieval":
            return await self._run_knowledge(data, input_text)
        if ntype == "code":
            return self._run_code(data, input_text)
        return input_text

    # ------------------------------------------------------------------
    # LLM node
    # ------------------------------------------------------------------
    async def _run_llm(self, data: Dict, input_text: str) -> str:
        provider_key = data.get("provider", "default")
        provider = self.providers.get(provider_key, self.providers["default"])
        model = data.get("model") or provider.get("model", settings.DEFAULT_MODEL)
        prompt_template = data.get("prompt", "{{input}}")
        system_prompt = data.get("system_prompt", "")
        temperature = float(data.get("temperature", 0.7))

        prompt = prompt_template.replace("{{input}}", input_text)

        client = LLMClient(
            api_key=provider["api_key"],
            base_url=provider["base_url"],
            model=model,
        )

        messages: list[ChatMessage] = []
        if system_prompt:
            messages.append(ChatMessage(role="system", content=system_prompt))
        messages.append(ChatMessage(role="user", content=prompt))
        return await client.chat(messages, temperature=temperature)

    # ------------------------------------------------------------------
    # Knowledge retrieval node
    # ------------------------------------------------------------------
    async def _run_knowledge(self, data: Dict, input_text: str) -> str:
        kb_ids = data.get("kb_ids", [])
        top_k = int(data.get("top_k", 5))
        if not kb_ids:
            return input_text

        from app.core.rag.retriever import RAGRetriever

        retriever = RAGRetriever(kb_ids, top_k=top_k)
        chunks = await retriever.retrieve(input_text)
        context = retriever.format_context(chunks, max_chars=2000)
        return f"{input_text}\n\n参考资料:\n{context}" if context else input_text

    # ------------------------------------------------------------------
    # Code / text-transform node
    # ------------------------------------------------------------------
    @staticmethod
    def _run_code(data: Dict, input_text: str) -> str:
        op = data.get("operation", "passthrough")
        if op == "template":
            tpl = data.get("template", "{{input}}")
            return tpl.replace("{{input}}", input_text)
        if op == "uppercase":
            return input_text.upper()
        if op == "lowercase":
            return input_text.lower()
        if op == "word_count":
            return f"字符数: {len(input_text)}，词数: {len(input_text.split())}"
        if op == "extract_first_line":
            return input_text.split("\n")[0] if input_text else ""
        return input_text

    # ------------------------------------------------------------------
    # Condition evaluator
    # ------------------------------------------------------------------
    @staticmethod
    def _evaluate_condition(node: Dict, input_text: str) -> str:
        data = node.get("data", {})
        ctype = data.get("condition_type", "contains")
        cvalue = data.get("condition_value", "")

        if ctype == "contains":
            return "true" if cvalue in input_text else "false"
        if ctype == "not_contains":
            return "true" if cvalue not in input_text else "false"
        if ctype == "length_gt":
            try:
                return "true" if len(input_text) > int(cvalue) else "false"
            except ValueError:
                return "false"
        if ctype == "equals":
            return "true" if input_text.strip() == cvalue.strip() else "false"
        return "true"
