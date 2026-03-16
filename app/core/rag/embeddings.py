"""
嵌入服务：支持 OpenAI embeddings，无 API Key 时降级为本地 TF-IDF 向量
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
from collections import Counter
from typing import List

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

_EMBED_DIM = 1536  # OpenAI text-embedding-3-small 维度


# ---------------------------------------------------------------------------
# Local fallback: lightweight TF-IDF + SVD 投影到固定维度
# ---------------------------------------------------------------------------

class _LocalEmbedder:
    """纯 numpy 实现的轻量 TF-IDF 嵌入，用于没有 OpenAI Key 的情况。"""

    def __init__(self, dim: int = 256):
        self.dim = dim
        self._vocab: dict[str, int] = {}
        self._idf: dict[str, float] = {}
        self._fitted = False
        # 固定随机投影矩阵（保证同进程内一致）
        rng = np.random.default_rng(42)
        self._proj: np.ndarray | None = None  # 延迟初始化

    # ----- tokenize -----
    @staticmethod
    def _tokenize(text: str) -> List[str]:
        text = text.lower()
        tokens = re.findall(r"[\u4e00-\u9fff]|[a-z]+", text)
        return tokens

    # ----- online fit（增量更新 IDF）-----
    def partial_fit(self, texts: List[str]) -> None:
        n = len(texts)
        doc_freq: Counter = Counter()
        for t in texts:
            tokens = set(self._tokenize(t))
            for tok in tokens:
                doc_freq[tok] += 1
                if tok not in self._vocab:
                    self._vocab[tok] = len(self._vocab)
        total_docs = max(len(self._vocab), 1)
        for tok, df in doc_freq.items():
            self._idf[tok] = math.log((total_docs + 1) / (df + 1)) + 1
        self._fitted = True
        # 重建投影矩阵
        vocab_size = len(self._vocab)
        rng = np.random.default_rng(42)
        self._proj = rng.standard_normal((vocab_size, self.dim)).astype(np.float32)
        norms = np.linalg.norm(self._proj, axis=0, keepdims=True) + 1e-8
        self._proj /= norms

    def _tfidf_vector(self, text: str) -> np.ndarray:
        tokens = self._tokenize(text)
        tf: Counter = Counter(tokens)
        total = len(tokens) or 1
        vec = np.zeros(len(self._vocab), dtype=np.float32)
        for tok, cnt in tf.items():
            if tok in self._vocab:
                idx = self._vocab[tok]
                vec[idx] = (cnt / total) * self._idf.get(tok, 1.0)
        return vec

    def embed(self, texts: List[str]) -> np.ndarray:
        if not self._fitted or self._proj is None:
            self.partial_fit(texts)
        vecs = np.stack([self._tfidf_vector(t) for t in texts])
        projected = vecs @ self._proj  # (n, dim)
        # L2 normalize
        norms = np.linalg.norm(projected, axis=1, keepdims=True) + 1e-8
        return (projected / norms).astype(np.float32)


_local_embedder = _LocalEmbedder(dim=256)


# ---------------------------------------------------------------------------
# Public EmbeddingService
# ---------------------------------------------------------------------------

class EmbeddingService:
    """统一嵌入服务：优先 OpenAI，否则本地 TF-IDF。"""

    def __init__(self):
        self._use_openai = settings.is_openai_configured
        self._dim = _EMBED_DIM if self._use_openai else 256

    @property
    def dim(self) -> int:
        return self._dim

    async def embed_texts(self, texts: List[str]) -> np.ndarray:
        """返回 shape=(n, dim) 的 float32 数组，已 L2 归一化。"""
        if self._use_openai:
            try:
                return await self._openai_embed(texts)
            except Exception as e:
                logger.warning("OpenAI 嵌入失败，降级到本地嵌入: %s", e)
                self._use_openai = False
                self._dim = 256
        return self._local_embed(texts)

    async def embed_query(self, query: str) -> np.ndarray:
        """返回 shape=(dim,) 的 float32 向量。"""
        result = await self.embed_texts([query])
        return result[0]
    async def _openai_embed(self, texts: List[str]) -> np.ndarray:
        import httpx

        batch_size = 512
        all_vecs: list[list[float]] = []
        async with httpx.AsyncClient(timeout=60.0) as client:
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                resp = await client.post(
                    f"{settings.OPENAI_BASE_URL}/embeddings",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={"model": settings.EMBEDDING_MODEL, "input": batch},
                )
                resp.raise_for_status()
                data = resp.json()["data"]
                data.sort(key=lambda x: x["index"])
                all_vecs.extend(item["embedding"] for item in data)

        arr = np.array(all_vecs, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True) + 1e-8
        return arr / norms

    # ----- Local -----
    def _local_embed(self, texts: List[str]) -> np.ndarray:
        _local_embedder.partial_fit(texts)
        return _local_embedder.embed(texts)

    def local_update_vocab(self, texts: List[str]) -> None:
        """索引新文档时顺便更新本地词汇表。"""
        if not self._use_openai:
            _local_embedder.partial_fit(texts)


# 单例
_embedding_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
