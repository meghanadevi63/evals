import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.evaluation_run import EvaluationRun
    from app.models.dataset_record import DatasetRecord


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        CheckConstraint(
            "framework IN ('ragas', 'deepeval')", name="ck_evaluation_results_framework"
        ),
        CheckConstraint(
            "metric_score IS NULL OR (metric_score >= 0.0 AND metric_score <= 1.0)",
            name="ck_evaluation_results_score_range",
        ),
        CheckConstraint(
            "status IN ('success', 'failed')", name="ck_evaluation_results_status"
        ),
        UniqueConstraint(
            "evaluation_run_id",
            "dataset_record_id",
            "framework",
            "metric_name",
            name="uq_eval_results_run_record_fw_metric",
        ),
        Index("idx_evaluation_results_run_id", "evaluation_run_id"),
        Index("idx_evaluation_results_record_id", "dataset_record_id"),
        Index("idx_evaluation_results_metric_score", "metric_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    dataset_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dataset_records.id", ondelete="CASCADE"),
        nullable=False,
    )
    framework: Mapped[str] = mapped_column(String(20), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="success")
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    evaluation_run: Mapped["EvaluationRun"] = relationship(back_populates="results")
    dataset_record: Mapped["DatasetRecord"] = relationship(back_populates="evaluation_results")