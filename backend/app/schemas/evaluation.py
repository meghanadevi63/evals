from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class MetricDefinition(BaseModel):
    key: str
    name: str
    framework: Literal["ragas", "deepeval", "llm_judge"]
    description: str
    requires_contexts: bool = False
    requires_ground_truth: bool = False
    score_range: tuple[float, float] = (0.0, 1.0)


METRIC_CATALOG: list[MetricDefinition] = [
    MetricDefinition(
        key="faithfulness",
        name="Faithfulness",
        framework="ragas",
        description="Measures whether claims in the generated response are supported by the retrieved contexts.",
        requires_contexts=True,
        requires_ground_truth=False,
    ),
    MetricDefinition(
        key="answer_relevancy",
        name="Answer Relevancy",
        framework="ragas",
        description="Evaluates how directly and concisely the response addresses the user query.",
        requires_contexts=False,
        requires_ground_truth=False,
    ),
    MetricDefinition(
        key="context_precision",
        name="Context Precision",
        framework="ragas",
        description="Checks whether relevant retrieved contexts are ranked higher than irrelevant ones.",
        requires_contexts=True,
        requires_ground_truth=True,
    ),
    MetricDefinition(
        key="context_recall",
        name="Context Recall",
        framework="ragas",
        description="Measures how much of the ground truth is covered by the retrieved contexts.",
        requires_contexts=True,
        requires_ground_truth=True,
    ),
    MetricDefinition(
        key="answer_correctness",
        name="Answer Correctness",
        framework="ragas",
        description="Compares semantic and factual alignment between the generated response and ground truth.",
        requires_contexts=False,
        requires_ground_truth=True,
    ),
    MetricDefinition(
        key="hallucination",
        name="Hallucination",
        framework="deepeval",
        description="Detects contradictions or fabricated facts relative to provided context/reference.",
        requires_contexts=True,
        requires_ground_truth=False,
    ),
    MetricDefinition(
        key="answer_relevancy_de",
        name="Answer Relevancy (DeepEval)",
        framework="deepeval",
        description="DeepEval metric checking whether the output is relevant and helpful for the input query.",
        requires_contexts=False,
        requires_ground_truth=False,
    ),
    MetricDefinition(
        key="groundedness_judge",
        name="Groundedness Judge",
        framework="llm_judge",
        description="Uses the configured LiteLLM judge model to score factual grounding against contexts.",
        requires_contexts=True,
        requires_ground_truth=False,
    ),
]

METRIC_MAP: dict[str, MetricDefinition] = {m.key: m for m in METRIC_CATALOG}


class EvaluationCreateRequest(BaseModel):
    dataset_id: UUID
    llm_config_id: UUID
    metric_keys: list[str] = Field(..., min_length=1)
    name: str | None = None
    sample_limit: int | None = Field(default=None, ge=1, le=5000)


class EvaluationSummaryResponse(BaseModel):
    id: UUID
    name: str
    dataset_id: UUID
    llm_config_id: UUID
    status: str
    total_records: int
    completed_records: int
    failed_records: int
    metric_keys: list[str]
    aggregate_scores: dict[str, float] = Field(default_factory=dict)
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class EvaluationResultItemResponse(BaseModel):
    id: UUID
    evaluation_id: UUID
    record_id: UUID | None = None
    row_index: int
    query: str
    response: str
    scores: dict[str, float]
    reasoning: dict[str, str] = Field(default_factory=dict)
    created_at: datetime