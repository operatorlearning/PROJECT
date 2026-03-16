"""
RAG 检索器：统一封装"查询 → 嵌入 → 向量搜索 → 格式化上下文"流程。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Optional

from app.core.rag.embeddings import get_embedding_service
from app.core.rag.vector_store import get_vector_store

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    text: str
    score: float
    doc_id: str
    doc_title: str
    source: str
    chunk_index: int


class RAGRetriever:
    """
    给定知识库 ID 列表，对用户查询做向量检索，返回最相关的文本块。
    """

    def __init__(self, kb_ids: List[str], top_k: int = 5, score_threshold: float = 0.0):
        self.kb_ids = kb_ids
        self.top_k = top_k
        self.score_threshold = score_threshold

    async def retrieve(self, query: str) -> List[RetrievedChunk]:
        """返回按相似度降序排列的文本块列表。"""
        if not self.kb_ids or not query.strip():
            return []

        embed_svc = get_embedding_service()
        query_vec = await embed_svc.embed_query(query)

        all_results: List[tuple[float, dict]] = []
        for kb_id in self.kb_ids:
            store = get_vector_store(kb_id)
            results = store.search(query_vec, top_k=self.top_k)
            all_results.extend(results)

        # 按 score 降序，取 top_k
        all_results.sort(key=lambda x: x[0], reverse=True)
        all_results = all_results[: self.top_k]

        chunks: List[RetrievedChunk] = []
        for score, meta in all_results:
            if score < self.score_threshold:
                continue
            chunks.append(
                RetrievedChunk(
                    text=meta.get("text", ""),
                    score=score,
                    doc_id=meta.get("doc_id", ""),
                    doc_title=meta.get("doc_title", ""),
                    source=meta.get("source", ""),
                    chunk_index=meta.get("chunk_index", 0),
                )
            )
        logger.info("查询 '%s' 检索到 %d 个相关块", query[:30], len(chunks))
        return chunks

    def format_context(self, chunks: List[RetrievedChunk], max_chars: int = 2000) -> str:
        """将检索到的文本块格式化为 LLM 可用的上下文字符串。"""
        if not chunks:
            return ""
        parts = []
        total = 0
        for i, chunk in enumerate(chunks, 1):
            header = f"[参考资料 {i}] 《{chunk.doc_title}》" if chunk.doc_title else f"[参考资料 {i}]"
            content = f"{header}\n{chunk.text.strip()}"
            if total + len(content) > max_chars:
                remaining = max_chars - total
                if remaining > 100:
                    content = content[:remaining] + "..."
                    parts.append(content)
                break
            parts.append(content)
            total += len(content)
        return "\n\n---\n\n".join(parts)
