"""
知识库服务：CRUD + 文档向量化索引。
"""
from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.knowledge import KnowledgeBase, KnowledgeDocument
from app.schemas.knowledge import KnowledgeBaseCreate, KnowledgeBaseUpdate, SearchResultItem
from app.core.rag.document_processor import DocumentProcessor
from app.core.rag.embeddings import get_embedding_service
from app.core.rag.vector_store import get_vector_store, invalidate_store
from app.core.rag.retriever import RAGRetriever

logger = logging.getLogger(__name__)


class KnowledgeService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.processor = DocumentProcessor(chunk_size=512, chunk_overlap=64)

    # ------------------------------------------------------------------
    # 知识库 CRUD
    # ------------------------------------------------------------------
    async def list_kbs(self) -> List[KnowledgeBase]:
        result = await self.db.execute(
            select(KnowledgeBase)
            .options(selectinload(KnowledgeBase.documents))
            .order_by(KnowledgeBase.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_kb(self, kb_id: str) -> Optional[KnowledgeBase]:
        result = await self.db.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.id == kb_id)
            .options(selectinload(KnowledgeBase.documents))
        )
        return result.scalar_one_or_none()

    async def create_kb(self, data: KnowledgeBaseCreate) -> KnowledgeBase:
        kb = KnowledgeBase(name=data.name, description=data.description)
        self.db.add(kb)
        await self.db.flush()
        await self.db.refresh(kb)
        return kb

    async def update_kb(self, kb_id: str, data: KnowledgeBaseUpdate) -> Optional[KnowledgeBase]:
        kb = await self.get_kb(kb_id)
        if not kb:
            return None
        for k, v in data.model_dump(exclude_unset=True).items():
            setattr(kb, k, v)
        await self.db.flush()
        await self.db.refresh(kb)
        return kb

    async def delete_kb(self, kb_id: str) -> bool:
        kb = await self.get_kb(kb_id)
        if not kb:
            return False
        # 清除向量
        store = get_vector_store(kb_id)
        store.clear()
        invalidate_store(kb_id)
        await self.db.delete(kb)
        return True

    # ------------------------------------------------------------------
    # 文档管理
    # ------------------------------------------------------------------
    async def add_document_from_text(
        self,
        kb_id: str,
        title: str,
        text: str,
        source: str = "",
        metadata: Optional[dict] = None,
    ) -> KnowledgeDocument:
        """从纯文本添加文档并索引。"""
        kb = await self.get_kb(kb_id)
        if not kb:
            raise ValueError(f"知识库 {kb_id} 不存在")

        chunks = self.processor.process(
            text=text,
            doc_id="__tmp__",  # 先占位，下面替换
            doc_title=title,
            source=source,
            extra_metadata=metadata or {},
        )

        doc = KnowledgeDocument(
            kb_id=kb_id,
            title=title,
            source=source,
            content=text[:4000],  # 只存前 4k 字符
            chunk_count=len(chunks),
            doc_metadata=metadata or {},
        )
        self.db.add(doc)
        await self.db.flush()
        await self.db.refresh(doc)

        # 更新 chunks 的 doc_id
        for c in chunks:
            c.doc_id = doc.id

        await self._index_chunks(kb_id, chunks)
        return doc

    async def add_document_from_file(
        self,
        kb_id: str,
        filename: str,
        content: bytes,
        title: Optional[str] = None,
    ) -> KnowledgeDocument:
        """从上传文件添加文档。"""
        text = DocumentProcessor.extract_text_from_file(content, filename)
        return await self.add_document_from_text(
            kb_id=kb_id,
            title=title or filename,
            text=text,
            source=filename,
        )

    async def delete_document(self, kb_id: str, doc_id: str) -> bool:
        result = await self.db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.id == doc_id,
                KnowledgeDocument.kb_id == kb_id,
            )
        )
        doc = result.scalar_one_or_none()
        if not doc:
            return False
        store = get_vector_store(kb_id)
        store.delete_by_doc_id(doc_id)
        await self.db.delete(doc)
        return True

    # ------------------------------------------------------------------
    # 检索
    # ------------------------------------------------------------------
    async def search(
        self,
        query: str,
        kb_ids: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> List[SearchResultItem]:
        if kb_ids is None:
            kbs = await self.list_kbs()
            kb_ids = [kb.id for kb in kbs]

        retriever = RAGRetriever(kb_ids=kb_ids, top_k=top_k)
        chunks = await retriever.retrieve(query)
        return [
            SearchResultItem(
                text=c.text,
                score=round(c.score, 4),
                doc_id=c.doc_id,
                doc_title=c.doc_title,
                source=c.source,
                chunk_index=c.chunk_index,
            )
            for c in chunks
        ]

    # ------------------------------------------------------------------
    # 内部：向量化并写入 FAISS
    # ------------------------------------------------------------------
    async def _index_chunks(self, kb_id: str, chunks) -> None:
        if not chunks:
            return
        embed_svc = get_embedding_service()
        texts = [c.text for c in chunks]
        try:
            vectors = await embed_svc.embed_texts(texts)
        except Exception as e:
            logger.error("嵌入失败，文档将不可检索: %s", e)
            return

        meta_list = [
            {
                "text": c.text,
                "doc_id": c.doc_id,
                "doc_title": c.doc_title,
                "source": c.source,
                "chunk_index": c.chunk_index,
            }
            for c in chunks
        ]
        store = get_vector_store(kb_id)
        start_id = store.total
        store.add_vectors(vectors, meta_list, start_id=start_id)
        logger.info("知识库 %s 索引完成，新增 %d 个块", kb_id, len(chunks))
