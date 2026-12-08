import uuid
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import Boolean, CheckConstraint, Float, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.evaluation_run import EvaluationRun


class LLMConfig(Base, TimestampMixin):
    __tablename__ = "llm_configs"
    __table_args__ = (
        CheckConstraint(
            "temperature >= 0.0 AND temperature <= 2.0",
            name="ck_llm_configs_temperature_range",
        ),
        Index("idx_llm_configs_provider", "provider"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    config_name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    temperature: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    additional_params: Mapped[Dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    is_embedding_model: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    llm_evaluation_runs: Mapped[List["EvaluationRun"]] = relationship(
        back_populates="llm_config", foreign_keys="EvaluationRun.llm_config_id"
    )
    embedding_evaluation_runs: Mapped[List["EvaluationRun"]] = relationship(
        back_populates="embedding_config", foreign_keys="EvaluationRun.embedding_config_id"
    )