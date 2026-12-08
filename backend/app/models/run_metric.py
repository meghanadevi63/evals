import uuid
from typing import TYPE_CHECKING, Any, Dict, Optional
from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.evaluation_run import EvaluationRun


class RunMetric(Base):
    __tablename__ = "run_metrics"
    __table_args__ = (
        CheckConstraint(
            "framework IN ('ragas', 'deepeval')", name="ck_run_metrics_framework"
        ),
        CheckConstraint(
            "execution_status IN ('pending', 'running', 'success', 'failed', 'skipped')",
            name="ck_run_metrics_execution_status",
        ),
        UniqueConstraint(
            "evaluation_run_id",
            "framework",
            "metric_name",
            name="uq_run_metrics_run_framework_metric",
        ),
        Index("idx_run_metrics_evaluation_run_id", "evaluation_run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    framework: Mapped[str] = mapped_column(String(20), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_config: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    average_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_dev: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    execution_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")

    evaluation_run: Mapped["EvaluationRun"] = relationship(back_populates="run_metrics")