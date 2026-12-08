from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.schemas.llm import (
    LLMConfigCreate,
    LLMConfigResponse,
    LLMConfigUpdate,
    LLMConnectionTestRequest,
    LLMConnectionTestResponse,
)
from app.services.llm_service import LLMService

router = APIRouter()


@router.get("/ping")
async def ping_llm() -> dict:
    return {"router": "llm", "status": "ok"}


@router.post(
    "/configs",
    response_model=LLMConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_llm_config(
    payload: LLMConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    service = LLMService(db)
    return await service.create_config(payload)


@router.get("/configs", response_model=list[LLMConfigResponse])
async def list_llm_configs(db: AsyncSession = Depends(get_db)):
    service = LLMService(db)
    return await service.list_configs()


@router.patch("/configs/{config_id}", response_model=LLMConfigResponse)
async def update_llm_config(
    config_id: UUID,
    payload: LLMConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    service = LLMService(db)
    return await service.update_config(config_id, payload)


@router.delete("/configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_llm_config(
    config_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    service = LLMService(db)
    await service.delete_config(config_id)
    return None


@router.post("/test-connection", response_model=LLMConnectionTestResponse)
async def test_llm_connection(
    payload: LLMConnectionTestRequest,
    db: AsyncSession = Depends(get_db),
):
    service = LLMService(db)
    return await service.test_connection(payload)