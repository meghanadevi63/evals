import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List
from sqlalchemy import DateTime, ForeignKey, Index, Integer, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.dataset import Dataset
    from app.models.evaluation_result import EvaluationResult


class DatasetRecord(Base):
    __tablename__ = "dataset_records"
    __table_args__ = (
        UniqueConstraint("dataset_id", "row_index", name="uq_dataset_records_dataset_row"),
        Index("idx_dataset_records_dataset_id", "dataset_id"),
        Index("idx_dataset_records_raw_data", "raw_data", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    raw_data: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="records")
    evaluation_results: Mapped[List["EvaluationResult"]] = relationship(
        back_populates="dataset_record", cascade="all, delete-orphan", passive_deletes=True
    )