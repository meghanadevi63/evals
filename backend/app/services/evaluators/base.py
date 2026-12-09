from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvaluationInput:
    metric_key: str
    metric_name: str
    query: str
    response: str
    contexts: list[str] = field(default_factory=list)
    ground_truth: str | None = None


@dataclass(frozen=True)
class MetricScoreResult:
    score: float
    reason: str
    backend: str


class MetricEvaluator(ABC):
    """Common interface for framework-specific metric adapters."""

    framework_name: str = "base"

    @abstractmethod
    def supports(self, metric_key: str) -> bool:
        """Return True if this adapter can score metric_key."""

    @abstractmethod
    async def score(self, payload: EvaluationInput) -> MetricScoreResult:
        """Score a single evaluation input and return normalized score (0.0-1.0) + reason."""