import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.dataset import Dataset
    from app.models.llm_config import LLMConfig
    from app.models.field_mapping import FieldMapping
    from app.models.run_metric import RunMetric
    from app.models.evaluation_result import EvaluationResult


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_evaluation_runs_status",
        ),
        CheckConstraint(
            "progress_percentage >= 0.0 AND progress_percentage <= 100.0",
            name="ck_evaluation_runs_progress_range",
        ),
        Index("idx_evaluation_runs_dataset_id", "dataset_id"),
        Index("idx_evaluation_runs_status", "status"),
        Index("idx_evaluation_runs_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    llm_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("llm_configs.id"), nullable=False
    )
    embedding_config_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("llm_configs.id"), nullable=True
    )
    field_mapping_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("field_mappings.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False)
    evaluated_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sample_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    progress_percentage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    error_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="evaluation_runs")
    llm_config: Mapped["LLMConfig"] = relationship(
        back_populates="llm_evaluation_runs", foreign_keys=[llm_config_id]
    )
    embedding_config: Mapped[Optional["LLMConfig"]] = relationship(
        back_populates="embedding_evaluation_runs", foreign_keys=[embedding_config_id]
    )
    field_mapping: Mapped["FieldMapping"] = relationship(back_populates="evaluation_runs")
    run_metrics: Mapped[List["RunMetric"]] = relationship(
        back_populates="evaluation_run", cascade="all, delete-orphan", passive_deletes=True
    )
    results: Mapped[List["EvaluationResult"]] = relationship(
        back_populates="evaluation_run", cascade="all, delete-orphan", passive_deletes=True
    )