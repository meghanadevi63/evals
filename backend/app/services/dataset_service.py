from pathlib import Path
from typing import Any
import uuid

from fastapi import UploadFile
from sqlalchemy import func, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.dataset import Dataset
from app.models.dataset_record import DatasetRecord
from app.models.field_mapping import FieldMapping
from app.schemas.dataset import FieldMappingPayload
from app.services.parsers.parser_factory import ParserFactory
from app.utils.exceptions import InvalidFileFormatError, ResourceNotFoundError
from app.utils.logger import logger

settings = get_settings()

CANDIDATE_ALIASES: dict[str, list[str]] = {
    "query": ["query", "question", "prompt", "input", "user_input", "user_query"],
    "response": ["response", "answer", "output", "completion", "prediction", "rag_answer"],
    "contexts": [
        "contexts",
        "context",
        "retrieved_contexts",
        "retrieved_context",
        "passages",
        "chunks",
        "documents",
    ],
    "ground_truth": [
        "ground_truth",
        "ground_truths",
        "expected_answer",
        "expected_response",
        "reference",
        "reference_answer",
        "target",
    ],
}


def _get_upload_dir() -> Path:
    raw_dir = (
        getattr(settings, "UPLOAD_DIR", None)
        or getattr(settings, "upload_dir", None)
        or "uploads"
    )
    return Path(raw_dir)


def _get_max_upload_size_mb() -> int:
    raw_mb = (
        getattr(settings, "MAX_UPLOAD_SIZE_MB", None)
        or getattr(settings, "max_upload_size_mb", None)
        or 50
    )
    return int(raw_mb)


class DatasetService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.upload_dir = _get_upload_dir()
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def suggest_field_mapping(columns: list[str]) -> dict[str, str | None]:
        lowered = {col.lower().strip(): col for col in columns}
        suggestions: dict[str, str | None] = {
            "query": None,
            "response": None,
            "contexts": None,
            "ground_truth": None,
        }

        for target_field, aliases in CANDIDATE_ALIASES.items():
            for alias in aliases:
                if alias in lowered:
                    suggestions[target_field] = lowered[alias]
                    break

        return suggestions

    @staticmethod
    def _model_column_names(model_cls: Any) -> set[str]:
        table = getattr(model_cls, "__table__", None)
        if table is not None:
            return {col.name for col in table.columns}
        try:
            mapper = inspect(model_cls)
            return {attr.key for attr in mapper.column_attrs}
        except Exception:
            return set()

    @staticmethod
    def _build_dataset_kwargs(
        name: str,
        filename: str,
        file_path: str,
        ext: str,
        file_size: int,
        row_count: int,
        columns: list[str],
    ) -> dict[str, Any]:
        valid_cols = DatasetService._model_column_names(Dataset)
        kwargs: dict[str, Any] = {}

        def _set_if_valid(col_name: str, value: Any) -> None:
            if col_name in valid_cols:
                kwargs[col_name] = value

        _set_if_valid("name", name)
        _set_if_valid("file_name", filename)
        _set_if_valid("filename", filename)
        _set_if_valid("file_path", file_path)
        _set_if_valid("file_format", ext.lstrip("."))
        _set_if_valid("format", ext.lstrip("."))
        _set_if_valid("file_size_bytes", file_size)
        _set_if_valid("record_count", row_count)
        _set_if_valid("row_count", row_count)
        _set_if_valid("columns", columns)

        if "metadata" in valid_cols:
            kwargs["metadata"] = {
                "columns": columns,
                "file_name": filename,
                "file_path": file_path,
                "file_size_bytes": file_size,
            }
        return kwargs

    @classmethod
    def _apply_mapping_payload(
        cls,
        mapping_obj: Any,
        payload: FieldMappingPayload,
        dataset_name: str | None = None,
    ) -> None:
        valid_cols = cls._model_column_names(FieldMapping)

        direct_assignments: list[tuple[list[str], Any]] = [
            (["query_field", "query"], payload.query_field),
            (["response_field", "response"], payload.response_field),
            (["contexts_field", "contexts", "context"], payload.contexts_field),
            (["ground_truth_field", "ground_truth"], payload.ground_truth_field),
            (["metadata_fields", "metadata"], payload.metadata_fields),
        ]

        applied = False
        for candidates, value in direct_assignments:
            for col_name in candidates:
                if col_name in valid_cols:
                    setattr(mapping_obj, col_name, value)
                    applied = True
                    break

        dict_payload = {
            "query_field": payload.query_field,
            "response_field": payload.response_field,
            "contexts_field": payload.contexts_field,
            "ground_truth_field": payload.ground_truth_field,
            "metadata_fields": payload.metadata_fields,
        }
        for dict_col in (
            "column_mappings",
            "mapping",
            "mappings",
            "field_mappings",
            "column_mapping",
        ):
            if dict_col in valid_cols:
                setattr(mapping_obj, dict_col, dict_payload)
                applied = True
                break

        if "mapping_name" in valid_cols and not getattr(mapping_obj, "mapping_name", None):
            default_label = f"{dataset_name} Mapping" if dataset_name else "default"
            setattr(mapping_obj, "mapping_name", default_label)

        if not applied:
            raise InvalidFileFormatError(
                f"Cannot persist field mapping: FieldMapping columns {sorted(valid_cols)} do not match expected fields."
            )

    async def _infer_row_count(self, dataset: Dataset) -> int:
        val = getattr(dataset, "record_count", None)
        if val is None:
            val = getattr(dataset, "row_count", None)
        if val is not None:
            return int(val)
        res = await self.db.execute(
            select(func.count(DatasetRecord.id)).where(
                DatasetRecord.dataset_id == dataset.id
            )
        )
        return int(res.scalar_one() or 0)

    async def _infer_columns(self, dataset: Dataset) -> list[str]:
        cols = getattr(dataset, "columns", None)
        if cols:
            return list(cols)
        meta = getattr(dataset, "metadata", None)
        if isinstance(meta, dict) and isinstance(meta.get("columns"), list):
            return list(meta["columns"])
        sample_res = await self.db.execute(
            select(DatasetRecord.raw_data)
            .where(DatasetRecord.dataset_id == dataset.id)
            .order_by(DatasetRecord.row_index.asc())
            .limit(10)
        )
        seen: list[str] = []
        seen_set: set[str] = set()
        for (raw_data,) in sample_res.all():
            if isinstance(raw_data, dict):
                for key in raw_data.keys():
                    if key not in seen_set:
                        seen_set.add(key)
                        seen.append(key)
        return seen

    @staticmethod
    def _infer_file_meta(dataset: Dataset) -> dict[str, Any]:
        meta = getattr(dataset, "metadata", None)
        meta_dict = meta if isinstance(meta, dict) else {}
        file_fmt = (
            getattr(dataset, "file_format", None)
            or getattr(dataset, "format", None)
            or meta_dict.get("file_format")
            or ""
        )
        file_size = getattr(dataset, "file_size_bytes", None)
        if file_size is None:
            file_size = meta_dict.get("file_size_bytes", 0)
        file_path = (
            getattr(dataset, "file_path", None)
            or meta_dict.get("file_path")
        )
        return {
            "file_format": file_fmt,
            "file_size_bytes": int(file_size or 0),
            "file_path": file_path,
        }

    async def ingest_dataset(
        self,
        file: UploadFile,
        name: str | None = None,
    ) -> dict[str, Any]:
        if not file.filename:
            raise InvalidFileFormatError("Uploaded file must have a filename.")

        parser = ParserFactory.get_parser(file.filename)
        ext = Path(file.filename).suffix.lower()

        max_upload_mb = _get_max_upload_size_mb()
        max_bytes = max_upload_mb * 1024 * 1024
        content = await file.read()
        file_size = len(content)

        if file_size == 0:
            raise InvalidFileFormatError("Uploaded file is empty.")
        if file_size > max_bytes:
            raise InvalidFileFormatError(
                f"File exceeds maximum allowed size of {max_upload_mb} MB."
            )

        stored_filename = f"{uuid.uuid4()}{ext}"
        file_path = self.upload_dir / stored_filename
        file_path.write_bytes(content)

        parsed = parser.parse(str(file_path))
        clean_name = (name or Path(file.filename).stem).strip()

        dataset = Dataset(
            **self._build_dataset_kwargs(
                name=clean_name,
                filename=file.filename,
                file_path=str(file_path),
                ext=ext,
                file_size=file_size,
                row_count=parsed.total_rows,
                columns=parsed.columns,
            )
        )
        self.db.add(dataset)
        await self.db.flush()

        record_objects = [
            DatasetRecord(
                dataset_id=dataset.id,
                row_index=idx,
                raw_data=row,
            )
            for idx, row in enumerate(parsed.records)
        ]
        self.db.add_all(record_objects)
        await self.db.commit()
        await self.db.refresh(dataset)

        logger.info(
            f"Ingested dataset id={dataset.id} name='{clean_name}' rows={parsed.total_rows}"
        )

        row_count = getattr(dataset, "record_count", None)
        if row_count is None:
            row_count = getattr(dataset, "row_count", parsed.total_rows)

        file_meta = self._infer_file_meta(dataset)

        return {
            "id": dataset.id,
            "name": getattr(dataset, "name", None) or clean_name,
            "file_format": file_meta["file_format"] or ext.lstrip("."),
            "file_size_bytes": file_meta["file_size_bytes"] or file_size,
            "row_count": int(row_count),
            "columns": parsed.columns,
            "suggested_mapping": self.suggest_field_mapping(parsed.columns),
            "sample_records": parsed.records[:5],
            "created_at": getattr(dataset, "created_at", None),
        }

    async def list_datasets(self) -> list[dict[str, Any]]:
        order_col = getattr(Dataset, "created_at", None) or getattr(Dataset, "id", None)
        stmt = select(Dataset)
        if order_col is not None:
            stmt = stmt.order_by(order_col.desc())
        result = await self.db.execute(stmt)
        datasets = result.scalars().all()

        items: list[dict[str, Any]] = []
        for ds in datasets:
            mapping_res = await self.db.execute(
                select(func.count(FieldMapping.id)).where(
                    FieldMapping.dataset_id == ds.id
                )
            )
            mapping_count = mapping_res.scalar_one() or 0
            row_count = await self._infer_row_count(ds)
            file_meta = self._infer_file_meta(ds)
            items.append(
                {
                    "id": ds.id,
                    "name": getattr(ds, "name", "") or str(ds.id),
                    "file_format": file_meta["file_format"],
                    "file_size_bytes": file_meta["file_size_bytes"],
                    "row_count": row_count,
                    "has_mapping": mapping_count > 0,
                    "created_at": getattr(ds, "created_at", None),
                }
            )
        return items

    async def get_dataset_detail(self, dataset_id: uuid.UUID) -> dict[str, Any]:
        dataset = await self._get_dataset_or_404(dataset_id)
        mapping = await self._get_mapping(dataset_id)
        columns = await self._infer_columns(dataset)
        row_count = await self._infer_row_count(dataset)
        file_meta = self._infer_file_meta(dataset)

        return {
            "id": dataset.id,
            "name": getattr(dataset, "name", "") or str(dataset.id),
            "file_format": file_meta["file_format"],
            "file_size_bytes": file_meta["file_size_bytes"],
            "row_count": row_count,
            "columns": columns,
            "suggested_mapping": self.suggest_field_mapping(columns),
            "mapping": mapping,
            "created_at": getattr(dataset, "created_at", None),
        }

    async def get_dataset_records(
        self,
        dataset_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> list[DatasetRecord]:
        await self._get_dataset_or_404(dataset_id)
        result = await self.db.execute(
            select(DatasetRecord)
            .where(DatasetRecord.dataset_id == dataset_id)
            .order_by(DatasetRecord.row_index.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def save_field_mapping(
        self,
        dataset_id: uuid.UUID,
        payload: FieldMappingPayload,
    ) -> FieldMapping:
        dataset = await self._get_dataset_or_404(dataset_id)
        available_cols = set(await self._infer_columns(dataset))
        dataset_name = getattr(dataset, "name", None)

        referenced = [
            ("query_field", payload.query_field),
            ("response_field", payload.response_field),
            ("contexts_field", payload.contexts_field),
            ("ground_truth_field", payload.ground_truth_field),
        ]
        for label, col_name in referenced:
            if col_name and available_cols and col_name not in available_cols:
                raise InvalidFileFormatError(
                    f"Mapped column '{col_name}' for '{label}' does not exist in dataset.",
                    details={"available_columns": sorted(available_cols)},
                )

        valid_cols = self._model_column_names(FieldMapping)
        existing = await self._get_mapping(dataset_id)
        if existing:
            self._apply_mapping_payload(existing, payload, dataset_name=dataset_name)
            mapping = existing
        else:
            init_kwargs: dict[str, Any] = {}
            if "dataset_id" in valid_cols:
                init_kwargs["dataset_id"] = dataset_id
            mapping = FieldMapping(**init_kwargs)
            self._apply_mapping_payload(mapping, payload, dataset_name=dataset_name)
            self.db.add(mapping)

        await self.db.commit()
        await self.db.refresh(mapping)
        return mapping

    async def delete_dataset(self, dataset_id: uuid.UUID) -> None:
        dataset = await self._get_dataset_or_404(dataset_id)
        file_path = self._infer_file_meta(dataset).get("file_path")
        if file_path:
            Path(file_path).unlink(missing_ok=True)
        await self.db.delete(dataset)
        await self.db.commit()

    async def _get_dataset_or_404(self, dataset_id: uuid.UUID) -> Dataset:
        result = await self.db.execute(select(Dataset).where(Dataset.id == dataset_id))
        dataset = result.scalar_one_or_none()
        if not dataset:
            raise ResourceNotFoundError(f"Dataset '{dataset_id}' not found.")
        return dataset

    async def _get_mapping(self, dataset_id: uuid.UUID) -> FieldMapping | None:
        result = await self.db.execute(
            select(FieldMapping).where(FieldMapping.dataset_id == dataset_id)
        )
        return result.scalar_one_or_none()