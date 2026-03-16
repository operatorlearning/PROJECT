"""
FAISS 向量存储：持久化到磁盘，按 knowledge_base_id 隔离。
"""
from __future__ import annotations

import json
import logging
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)


class FaissVectorStore:
    """
    每个知识库对应一个独立的 FAISS 索引，存储于
    <VECTOR_STORE_PATH>/<kb_id>/index.faiss 和 meta.pkl
    """

    def __init__(self, kb_id: str):
        self.kb_id = kb_id
        self._base_path = Path(settings.VECTOR_STORE_PATH) / kb_id
        self._base_path.mkdir(parents=True, exist_ok=True)
        self._index_path = self._base_path / "index.faiss"
        self._meta_path = self._base_path / "meta.pkl"

        self._index = None  # faiss.Index  (lazy load)
        self._meta: List[dict] = []  # 每条向量对应的元数据
        self._dim: Optional[int] = None

        self._load()

    # ------------------------------------------------------------------
    # 持久化
    # ------------------------------------------------------------------
    def _load(self) -> None:
        try:
            import faiss  # type: ignore
            if self._index_path.exists() and self._meta_path.exists():
                self._index = faiss.read_index(str(self._index_path))
                with open(self._meta_path, "rb") as f:
                    data = pickle.load(f)
                self._meta = data.get("meta", [])
                self._dim = data.get("dim")
                logger.info(
                    "向量库 %s 加载成功，共 %d 条", self.kb_id, len(self._meta)
                )
        except ImportError:
            logger.warning("faiss 未安装，向量检索将不可用")
        except Exception as e:
            logger.error("加载向量库失败: %s", e)

    def _save(self) -> None:
        try:
            import faiss  # type: ignore
            if self._index is None:
                return
            faiss.write_index(self._index, str(self._index_path))
            with open(self._meta_path, "wb") as f:
                pickle.dump({"meta": self._meta, "dim": self._dim}, f)
        except Exception as e:
            logger.error("保存向量库失败: %s", e)

    # ------------------------------------------------------------------
    # 构建索引
    # ------------------------------------------------------------------
    def _init_index(self, dim: int) -> None:
        try:
            import faiss  # type: ignore
            self._dim = dim
            # 使用 IVFFlat（数量少时退化为暴力搜索）
            quant = faiss.IndexFlatIP(dim)
            self._index = faiss.IndexIDMap(quant)
        except ImportError:
            logger.warning("faiss 未安装")

    # ------------------------------------------------------------------
    # 添加向量
    # ------------------------------------------------------------------
    def add_vectors(
        self,
        vectors: np.ndarray,
        metadata: List[dict],
        start_id: int = 0,
    ) -> None:
        """
        vectors: shape (n, dim), float32, L2 归一化
        metadata: 长度为 n 的列表，每项是 dict
        start_id: 第一条记录的整数 ID（用于 FAISS IDMap）
        """
        if len(vectors) == 0:
            return
        if self._index is None or self._dim != vectors.shape[1]:
            self._init_index(vectors.shape[1])
        if self._index is None:
            return

        ids = np.arange(start_id, start_id + len(vectors), dtype=np.int64)
        self._index.add_with_ids(vectors, ids)
        self._meta.extend(metadata)
        self._save()
        logger.info("向量库 %s 新增 %d 条，总计 %d 条", self.kb_id, len(vectors), len(self._meta))

    # ------------------------------------------------------------------
    # 搜索
    # ------------------------------------------------------------------
    def search(
        self, query_vec: np.ndarray, top_k: int = 5
    ) -> List[Tuple[float, dict]]:
        """
        返回 [(score, metadata), ...] 按相似度降序。
        """
        if self._index is None or self._index.ntotal == 0:
            return []

        query_vec = query_vec.reshape(1, -1).astype(np.float32)
        k = min(top_k, self._index.ntotal)
        scores, ids = self._index.search(query_vec, k)

        results: List[Tuple[float, dict]] = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0 or idx >= len(self._meta):
                continue
            results.append((float(score), self._meta[idx]))
        return results

    # ------------------------------------------------------------------
    # 删除（重建索引）
    # ------------------------------------------------------------------
    def delete_by_doc_id(self, doc_id: str) -> int:
        """删除属于某文档的所有向量，返回删除数量。"""
        if self._index is None:
            return 0
        keep_idx = [i for i, m in enumerate(self._meta) if m.get("doc_id") != doc_id]
        removed = len(self._meta) - len(keep_idx)
        if removed == 0:
            return 0
        # 重新构建
        kept_meta = [self._meta[i] for i in keep_idx]
        # 需要重新 embed 并写入—此处仅重建元数据+索引（向量已写在 index 里）
        # 简化做法：清空并重建（适用于小规模）
        self._rebuild_without([i for i, m in enumerate(self._meta) if m.get("doc_id") == doc_id])
        return removed

    def _rebuild_without(self, remove_ids: List[int]) -> None:
        """通过遍历重建索引（移除指定序号的条目）。"""
        try:
            import faiss  # type: ignore
        except ImportError:
            return
        if self._index is None or self._dim is None:
            return
        remove_set = set(remove_ids)
        keep_global_ids = [i for i in range(len(self._meta)) if i not in remove_set]
        if not keep_global_ids:
            self._meta = []
            self._index = self._init_index(self._dim)  # type: ignore
            self._save()
            return
        # 从旧 index 取回向量
        kept_vecs = np.zeros((len(keep_global_ids), self._dim), dtype=np.float32)
        for new_idx, old_idx in enumerate(keep_global_ids):
            self._index.reconstruct(old_idx, kept_vecs[new_idx])
        kept_meta = [self._meta[i] for i in keep_global_ids]
        # 重建
        self._init_index(self._dim)
        ids = np.arange(len(kept_vecs), dtype=np.int64)
        self._index.add_with_ids(kept_vecs, ids)  # type: ignore
        self._meta = kept_meta
        self._save()

    # ------------------------------------------------------------------
    # 统计
    # ------------------------------------------------------------------
    @property
    def total(self) -> int:
        return len(self._meta)

    def clear(self) -> None:
        self._index = None
        self._meta = []
        self._dim = None
        if self._index_path.exists():
            self._index_path.unlink()
        if self._meta_path.exists():
            self._meta_path.unlink()
        logger.info("向量库 %s 已清空", self.kb_id)


# 全局缓存
_stores: Dict[str, FaissVectorStore] = {}


def get_vector_store(kb_id: str) -> FaissVectorStore:
    if kb_id not in _stores:
        _stores[kb_id] = FaissVectorStore(kb_id)
    return _stores[kb_id]


def invalidate_store(kb_id: str) -> None:
    """清除内存缓存，下次访问重新加载。"""
    _stores.pop(kb_id, None)
