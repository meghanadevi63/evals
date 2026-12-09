import json
import re
from typing import Any

import litellm

from app.models.llm_config import LLMConfig
from app.services.llm_service import LLMService

from .base import EvaluationInput, MetricEvaluator, MetricScoreResult

API_KEY_ATTR_CANDIDATES = ("encrypted_api_key", "api_key", "api_key_encrypted")


def resolve_llm_config_params(llm_cfg: LLMConfig) -> dict[str, Any]:
    """Extract normalized provider, model, key, base_url, and sampling kwargs from LLMConfig."""
    provider = (getattr(llm_cfg, "provider", None) or "").strip()
    model_name = (
        getattr(llm_cfg, "model_name", None)
        or getattr(llm_cfg, "model", None)
        or ""
    ).strip()
    base_url = (
        getattr(llm_cfg, "base_url", None)
        or getattr(llm_cfg, "api_base", None)
        or ""
    ).strip() or None

    api_key: str | None = None
    for attr in API_KEY_ATTR_CANDIDATES:
        val = getattr(llm_cfg, attr, None)
        if isinstance(val, str) and val.strip():
            api_key = val.strip()
            break

    if not api_key:
        import os

        if base_url and "groq.com" in base_url:
            api_key = (
                (os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
                or None
            )
        else:
            api_key = (
                (os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY") or "").strip()
                or None
            )

    temperature = (
        float(getattr(llm_cfg, "temperature"))
        if getattr(llm_cfg, "temperature", None) is not None
        else 0.0
    )
    extra_params = (
        getattr(llm_cfg, "additional_params", None)
        or getattr(llm_cfg, "extra_params", None)
        or {}
    )
    max_tokens = (
        int(getattr(llm_cfg, "max_tokens"))
        if getattr(llm_cfg, "max_tokens", None) is not None
        else int(extra_params.get("max_tokens", 512))
    )

    return {
        "provider": provider,
        "model_name": model_name,
        "base_url": base_url,
        "api_key": api_key,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def parse_score_json(text: str) -> tuple[float, str]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.MULTILINE)
    try:
        data = json.loads(cleaned)
        score = float(data.get("score", 0.0))
        reason = str(data.get("reason", "")).strip() or "Scored by LLM judge."
        return score, reason
    except Exception:
        match = re.search(r"\b(0(?:\.\d+)?|1(?:\.0+)?)\b", cleaned)
        if match:
            return float(match.group(1)), cleaned[:200]
        return 0.0, f"Could not parse judge output: {cleaned[:160]}"


class LiteLLMJudgeAdapter(MetricEvaluator):
    """Direct LiteLLM judge adapter; also serves as fallback for RAGAS/DeepEval."""

    framework_name = "llm_judge"

    def __init__(self, llm_cfg: LLMConfig):
        self.llm_cfg = llm_cfg

    def supports(self, metric_key: str) -> bool:
        return True

    async def score(self, payload: EvaluationInput) -> MetricScoreResult:
        cfg = resolve_llm_config_params(self.llm_cfg)
        context_block = "\n---\n".join(payload.contexts) if payload.contexts else "(none provided)"
        gt_block = payload.ground_truth if payload.ground_truth else "(none provided)"

        system_prompt = (
            "You are an objective RAG evaluation judge. "
            "Score the given metric on a float scale from 0.0 to 1.0. "
            "Respond strictly as JSON with keys 'score' (float between 0.0 and 1.0) "
            "and 'reason' (concise 1-2 sentence explanation)."
        )
        user_prompt = (
            f"Metric: {payload.metric_name} ({payload.metric_key})\n"
            f"Query: {payload.query}\n"
            f"Response: {payload.response}\n"
            f"Retrieved Contexts:\n{context_block}\n"
            f"Ground Truth:\n{gt_block}\n"
        )

        _, kwargs = LLMService.build_completion_kwargs(
            provider=cfg["provider"],
            model_name=cfg["model_name"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            api_key=cfg["api_key"],
            base_url=cfg["base_url"],
            temperature=cfg["temperature"],
            max_tokens=cfg["max_tokens"],
        )

        resp = await litellm.acompletion(**kwargs)
        content = (resp.choices[0].message.content or "").strip() if resp and resp.choices else ""
        raw_score, reason = parse_score_json(content)
        clamped = round(max(0.0, min(1.0, float(raw_score))), 4)
        return MetricScoreResult(score=clamped, reason=reason, backend=self.framework_name)