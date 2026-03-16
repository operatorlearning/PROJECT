"""
知识库 REST API 端点。
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.knowledge import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
    SearchRequest,
    SearchResponse,
    DocumentResponse,
)
from app.services.knowledge_service import KnowledgeService

router = APIRouter()


# ---- 知识库 CRUD ----

@router.get("", response_model=List[KnowledgeBaseResponse])
async def list_knowledge_bases(db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    return await svc.list_kbs()


@router.post("", response_model=KnowledgeBaseResponse, status_code=201)
async def create_knowledge_base(data: KnowledgeBaseCreate, db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    return await svc.create_kb(data)


@router.get("/{kb_id}", response_model=KnowledgeBaseResponse)
async def get_knowledge_base(kb_id: str, db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    kb = await svc.get_kb(kb_id)
    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")
    return kb


@router.put("/{kb_id}", response_model=KnowledgeBaseResponse)
async def update_knowledge_base(
    kb_id: str, data: KnowledgeBaseUpdate, db: AsyncSession = Depends(get_db)
):
    svc = KnowledgeService(db)
    kb = await svc.update_kb(kb_id, data)
    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")
    return kb


@router.delete("/{kb_id}", status_code=204)
async def delete_knowledge_base(kb_id: str, db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    if not await svc.delete_kb(kb_id):
        raise HTTPException(status_code=404, detail="知识库不存在")


# ---- 文档管理 ----

@router.post("/{kb_id}/documents/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    kb_id: str,
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """上传文件（txt/md/pdf）并索引。"""
    svc = KnowledgeService(db)
    content = await file.read()
    try:
        doc = await svc.add_document_from_file(
            kb_id=kb_id,
            filename=file.filename or "unknown",
            content=content,
            title=title,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return doc


@router.post("/{kb_id}/documents/text", response_model=DocumentResponse, status_code=201)
async def add_text_document(
    kb_id: str,
    title: str = Form(...),
    text: str = Form(...),
    source: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    """直接提交纯文本并索引。"""
    svc = KnowledgeService(db)
    try:
        doc = await svc.add_document_from_text(
            kb_id=kb_id, title=title, text=text, source=source
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return doc


@router.delete("/{kb_id}/documents/{doc_id}", status_code=204)
async def delete_document(kb_id: str, doc_id: str, db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    if not await svc.delete_document(kb_id, doc_id):
        raise HTTPException(status_code=404, detail="文档不存在")


# ---- 语义搜索 ----

@router.post("/search", response_model=SearchResponse)
async def semantic_search(req: SearchRequest, db: AsyncSession = Depends(get_db)):
    """跨知识库语义检索。"""
    svc = KnowledgeService(db)
    items = await svc.search(query=req.query, kb_ids=req.kb_ids, top_k=req.top_k)
    return SearchResponse(results=items, query=req.query, total=len(items))
