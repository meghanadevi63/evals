from fastapi import APIRouter

from app.schemas.evaluation import MetricDefinition
from app.services.evaluation_service import EvaluationService

router = APIRouter()


@router.get("/ping")
async def ping_metrics() -> dict:
    return {"router": "metrics", "status": "ok"}


@router.get("", response_model=list[MetricDefinition])
async def list_metrics():
    return EvaluationService.get_catalog()