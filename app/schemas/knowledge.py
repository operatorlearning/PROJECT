"""
知识库相关 Pydantic 模式。
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


# ---- 知识库 ----

class KnowledgeBaseCreate(BaseModel):
    name: str
    description: str = ""


class KnowledgeBaseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class DocumentResponse(BaseModel):
    id: str
    kb_id: str
    title: str
    source: str
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class KnowledgeBaseResponse(BaseModel):
    id: str
    name: str
    description: str
    created_at: datetime
    updated_at: datetime
    documents: List[DocumentResponse] = []

    model_config = {"from_attributes": True}


# ---- 搜索 ----

class SearchRequest(BaseModel):
    query: str
    kb_ids: Optional[List[str]] = None  # None 表示搜索所有
    top_k: int = 5


class SearchResultItem(BaseModel):
    text: str
    score: float
    doc_id: str
    doc_title: str
    source: str
    chunk_index: int


class SearchResponse(BaseModel):
    results: List[SearchResultItem]
    query: str
    total: int
