import uuid
from typing import TYPE_CHECKING, Any, Dict, List
from sqlalchemy import CheckConstraint, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.dataset_record import DatasetRecord
    from app.models.field_mapping import FieldMapping
    from app.models.evaluation_run import EvaluationRun


class Dataset(Base, TimestampMixin):
    __tablename__ = "datasets"
    __table_args__ = (
        CheckConstraint("file_format IN ('json', 'csv', 'xlsx')", name="ck_datasets_file_format"),
        Index("idx_datasets_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(10), nullable=False)
    extra_metadata: Mapped[Dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)

    records: Mapped[List["DatasetRecord"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", passive_deletes=True
    )
    field_mappings: Mapped[List["FieldMapping"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", passive_deletes=True
    )
    evaluation_runs: Mapped[List["EvaluationRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", passive_deletes=True
    )