from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.schemas.dataset import (
    DatasetDetailResponse,
    DatasetListItemResponse,
    DatasetRecordResponse,
    DatasetUploadResponse,
    FieldMappingPayload,
    FieldMappingResponse,
)
from app.services.dataset_service import DatasetService

router = APIRouter()


@router.get("/ping")
async def ping_datasets() -> dict:
    return {"router": "datasets", "status": "ok"}


@router.post(
    "/upload",
    response_model=DatasetUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    service = DatasetService(db)
    return await service.ingest_dataset(file=file, name=name)


@router.get("", response_model=list[DatasetListItemResponse])
async def list_datasets(db: AsyncSession = Depends(get_db)):
    service = DatasetService(db)
    return await service.list_datasets()


@router.get("/{dataset_id}", response_model=DatasetDetailResponse)
async def get_dataset(
    dataset_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    service = DatasetService(db)
    return await service.get_dataset_detail(dataset_id)


@router.get("/{dataset_id}/records", response_model=list[DatasetRecordResponse])
async def get_dataset_records(
    dataset_id: UUID,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    service = DatasetService(db)
    return await service.get_dataset_records(dataset_id, limit=limit, offset=offset)


@router.put("/{dataset_id}/mapping", response_model=FieldMappingResponse)
async def upsert_field_mapping(
    dataset_id: UUID,
    payload: FieldMappingPayload,
    db: AsyncSession = Depends(get_db),
):
    service = DatasetService(db)
    return await service.save_field_mapping(dataset_id, payload)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    service = DatasetService(db)
    await service.delete_dataset(dataset_id)
    return None