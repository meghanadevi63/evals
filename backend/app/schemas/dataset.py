from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


def _pick_mapping_value(
    source: Any,
    attr_candidates: list[str],
    dict_keys: tuple[str, ...] = ("mapping", "mappings", "field_mappings", "column_mapping"),
) -> Any:
    if source is None:
        return None

    if isinstance(source, dict):
        for key in attr_candidates:
            if key in source and source[key] not in (None, ""):
                return source[key]
        for dk in dict_keys:
            nested = source.get(dk)
            if isinstance(nested, dict):
                for key in attr_candidates:
                    if key in nested and nested[key] not in (None, ""):
                        return nested[key]
        return None

    for attr in attr_candidates:
        if hasattr(source, attr):
            val = getattr(source, attr)
            if val is not None and val != "":
                return val

    for dk in dict_keys:
        if hasattr(source, dk):
            nested = getattr(source, dk)
            if isinstance(nested, dict):
                for key in attr_candidates:
                    if key in nested and nested[key] not in (None, ""):
                        return nested[key]

    return None


class FieldMappingPayload(BaseModel):
    query_field: str = Field(..., min_length=1)
    response_field: str = Field(..., min_length=1)
    contexts_field: str | None = None
    ground_truth_field: str | None = None
    metadata_fields: dict[str, str] = Field(default_factory=dict)


class FieldMappingResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    query_field: str = ""
    response_field: str = ""
    contexts_field: str | None = None
    ground_truth_field: str | None = None
    metadata_fields: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def _normalize_mapping_source(cls, data: Any) -> Any:
        if data is None:
            return data

        raw_meta = _pick_mapping_value(data, ["metadata_fields", "metadata"])
        normalized_meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}

        if isinstance(data, dict):
            return {
                "id": data.get("id"),
                "dataset_id": data.get("dataset_id"),
                "query_field": _pick_mapping_value(data, ["query_field", "query"]) or "",
                "response_field": _pick_mapping_value(data, ["response_field", "response"]) or "",
                "contexts_field": _pick_mapping_value(
                    data, ["contexts_field", "contexts", "context"]
                ),
                "ground_truth_field": _pick_mapping_value(
                    data, ["ground_truth_field", "ground_truth"]
                ),
                "metadata_fields": normalized_meta,
                "created_at": data.get("created_at") or datetime.now(timezone.utc),
            }

        return {
            "id": getattr(data, "id", None),
            "dataset_id": getattr(data, "dataset_id", None),
            "query_field": _pick_mapping_value(data, ["query_field", "query"]) or "",
            "response_field": _pick_mapping_value(data, ["response_field", "response"]) or "",
            "contexts_field": _pick_mapping_value(
                data, ["contexts_field", "contexts", "context"]
            ),
            "ground_truth_field": _pick_mapping_value(
                data, ["ground_truth_field", "ground_truth"]
            ),
            "metadata_fields": normalized_meta,
            "created_at": getattr(data, "created_at", None) or datetime.now(timezone.utc),
        }


class DatasetRecordResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    row_index: int
    raw_data: dict[str, Any]

    model_config = {"from_attributes": True}


class DatasetUploadResponse(BaseModel):
    id: UUID
    name: str
    file_format: str
    file_size_bytes: int
    row_count: int
    columns: list[str]
    suggested_mapping: dict[str, str | None]
    sample_records: list[dict[str, Any]]
    created_at: datetime


class DatasetDetailResponse(BaseModel):
    id: UUID
    name: str
    file_format: str
    file_size_bytes: int
    row_count: int
    columns: list[str]
    suggested_mapping: dict[str, str | None]
    mapping: FieldMappingResponse | None = None
    created_at: datetime


class DatasetListItemResponse(BaseModel):
    id: UUID
    name: str
    file_format: str
    file_size_bytes: int
    row_count: int
    has_mapping: bool
    created_at: datetime