import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Dict, List, Optional
from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.dataset import Dataset
    from app.models.evaluation_run import EvaluationRun


class FieldMapping(Base):
    __tablename__ = "field_mappings"
    __table_args__ = (
        UniqueConstraint("dataset_id", "mapping_name", name="uq_field_mappings_dataset_name"),
        Index("idx_field_mappings_dataset_id", "dataset_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=True,
    )
    mapping_name: Mapped[str] = mapped_column(String(255), nullable=False)
    column_mappings: Mapped[Dict[str, str]] = mapped_column(JSONB, nullable=False)
    context_delimiter: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dataset: Mapped[Optional["Dataset"]] = relationship(back_populates="field_mappings")
    evaluation_runs: Mapped[List["EvaluationRun"]] = relationship(back_populates="field_mapping")