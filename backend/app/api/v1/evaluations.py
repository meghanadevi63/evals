from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.schemas.evaluation import (
    EvaluationCreateRequest,
    EvaluationResultItemResponse,
    EvaluationSummaryResponse,
)
from app.services.evaluation_service import EvaluationService

router = APIRouter()


@router.get("/ping")
async def ping_evaluations() -> dict:
    return {"router": "evaluations", "status": "ok"}


@router.post(
    "",
    response_model=EvaluationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_evaluation(
    payload: EvaluationCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    service = EvaluationService(db)
    return await service.create_evaluation(payload)


@router.get("", response_model=list[EvaluationSummaryResponse])
async def list_evaluations(db: AsyncSession = Depends(get_db)):
    service = EvaluationService(db)
    return await service.list_evaluations()


@router.get("/{evaluation_id}", response_model=EvaluationSummaryResponse)
async def get_evaluation(
    evaluation_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    service = EvaluationService(db)
    return await service.get_evaluation(evaluation_id)


@router.get("/{evaluation_id}/results", response_model=list[EvaluationResultItemResponse])
async def get_evaluation_results(
    evaluation_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    service = EvaluationService(db)
    return await service.get_results(evaluation_id, limit=limit, offset=offset)