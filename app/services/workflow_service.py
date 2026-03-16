from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.workflow import Workflow, WorkflowRun
from app.schemas.workflow import WorkflowCreate, WorkflowUpdate
from app.core.workflow.engine import WorkflowEngine


class WorkflowService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_workflows(self) -> List[Workflow]:
        result = await self.db.execute(
            select(Workflow).order_by(Workflow.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        result = await self.db.execute(
            select(Workflow).where(Workflow.id == workflow_id)
        )
        return result.scalar_one_or_none()

    async def create_workflow(self, data: WorkflowCreate) -> Workflow:
        workflow = Workflow(**data.model_dump())
        self.db.add(workflow)
        await self.db.flush()
        await self.db.refresh(workflow)
        return workflow

    async def update_workflow(
        self, workflow_id: str, data: WorkflowUpdate
    ) -> Optional[Workflow]:
        workflow = await self.get_workflow(workflow_id)
        if not workflow:
            return None
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(workflow, key, value)
        await self.db.flush()
        await self.db.refresh(workflow)
        return workflow

    async def delete_workflow(self, workflow_id: str) -> bool:
        workflow = await self.get_workflow(workflow_id)
        if not workflow:
            return False
        await self.db.delete(workflow)
        return True

    async def run_workflow(
        self, workflow_id: str, input_text: str = ""
    ) -> WorkflowRun:
        workflow = await self.get_workflow(workflow_id)
        if not workflow:
            raise ValueError("工作流不存在")

        run = WorkflowRun(
            workflow_id=workflow_id,
            status="running",
            input_data={"input": input_text},
            started_at=datetime.utcnow(),
        )
        self.db.add(run)
        await self.db.flush()

        try:
            engine = WorkflowEngine()
            result = await engine.execute(
                workflow.nodes, workflow.edges, input_text
            )
            run.status = "completed"
            run.output_data = {"output": result["output"]}
            run.node_results = result["node_results"]
        except Exception as e:
            run.status = "failed"
            run.error = str(e)
            run.node_results = {}

        run.completed_at = datetime.utcnow()
        await self.db.flush()
        await self.db.refresh(run)
        return run

    async def get_run(self, run_id: str) -> Optional[WorkflowRun]:
        result = await self.db.execute(
            select(WorkflowRun).where(WorkflowRun.id == run_id)
        )
        return result.scalar_one_or_none()

    async def list_runs(self, workflow_id: str) -> List[WorkflowRun]:
        result = await self.db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.workflow_id == workflow_id)
            .order_by(WorkflowRun.created_at.desc())
            .limit(20)
        )
        return list(result.scalars().all())
