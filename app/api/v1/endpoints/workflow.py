from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.core.database import get_db
from app.services.workflow_service import WorkflowService
from app.schemas.workflow import (
    WorkflowCreate,
    WorkflowUpdate,
    WorkflowResponse,
    WorkflowRunRequest,
    WorkflowRunResponse,
)

router = APIRouter()


@router.get("", response_model=List[WorkflowResponse])
async def list_workflows(db: AsyncSession = Depends(get_db)):
    service = WorkflowService(db)
    return await service.list_workflows()


@router.post("", response_model=WorkflowResponse, status_code=201)
async def create_workflow(data: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    service = WorkflowService(db)
    return await service.create_workflow(data)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    service = WorkflowService(db)
    wf = await service.get_workflow(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return wf


@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: str, data: WorkflowUpdate, db: AsyncSession = Depends(get_db)
):
    service = WorkflowService(db)
    wf = await service.update_workflow(workflow_id, data)
    if not wf:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return wf


@router.delete("/{workflow_id}", status_code=204)
async def delete_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    service = WorkflowService(db)
    if not await service.delete_workflow(workflow_id):
        raise HTTPException(status_code=404, detail="工作流不存在")


@router.post("/{workflow_id}/run", response_model=WorkflowRunResponse)
async def run_workflow(
    workflow_id: str,
    request: WorkflowRunRequest,
    db: AsyncSession = Depends(get_db),
):
    service = WorkflowService(db)
    try:
        run = await service.run_workflow(workflow_id, request.input_text)
        return run
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"执行失败: {e}")


@router.get("/{workflow_id}/runs", response_model=List[WorkflowRunResponse])
async def list_runs(workflow_id: str, db: AsyncSession = Depends(get_db)):
    service = WorkflowService(db)
    return await service.list_runs(workflow_id)
