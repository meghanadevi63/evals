import asyncio
import json
import re
from typing import Any

import litellm

from app.models.llm_config import LLMConfig
from app.services.llm_service import LLMService

from .base import EvaluationInput, MetricEvaluator, MetricScoreResult
from .litellm_judge import resolve_llm_config_params

DEEPEVAL_METRIC_KEYS = frozenset({"hallucination", "answer_relevancy_de"})


def _repair_truncated_json(raw: str) -> str:
    text = raw.strip()
    in_string = False
    escape = False
    stack: list[str] = []

    for ch in text:
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if not in_string:
            if ch in "{[":
                stack.append("}" if ch == "{" else "]")
            elif ch in "}]" and stack and stack[-1] == ch:
                stack.pop()

    if in_string:
        text += '"'
    while stack:
        text += stack.pop()
    return text


def _extract_json_payload(raw_text: str) -> str:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw_text or "").strip(), flags=re.MULTILINE)
    try:
        json.loads(cleaned)
        return cleaned
    except Exception:
        match = re.search(r"\{[\s\S]*", cleaned)
        candidate = match.group(0) if match else cleaned
        try:
            json.loads(candidate)
            return candidate
        except Exception:
            return _repair_truncated_json(candidate)


def _coerce_to_schema(content: str, schema: Any) -> Any:
    if schema is None:
        return content

    payload = _extract_json_payload(content)

    if hasattr(schema, "model_validate_json"):
        return schema.model_validate_json(payload)
    if hasattr(schema, "model_validate"):
        return schema.model_validate(json.loads(payload))
    if hasattr(schema, "parse_raw"):
        return schema.parse_raw(payload)
    if callable(schema):
        parsed = json.loads(payload)
        return schema(**parsed) if isinstance(parsed, dict) else schema(parsed)
    return content


def _build_deepeval_llm_class():
    from deepeval.models.base_model import DeepEvalBaseLLM

    class _LiteLLMDeepEvalModel(DeepEvalBaseLLM):
        def __init__(self, llm_cfg: LLMConfig):
            self._llm_cfg = llm_cfg
            cfg = resolve_llm_config_params(llm_cfg)
            self._model_name = cfg["model_name"]
            super().__init__(model_name=self._model_name)

        def load_model(self) -> Any:
            return self._llm_cfg

        def get_model_name(self) -> str:
            return self._model_name

        def _completion_kwargs(self, prompt: str, schema: Any = None) -> dict[str, Any]:
            cfg = resolve_llm_config_params(self._llm_cfg)
            max_tokens = max(cfg["max_tokens"], 2048) if schema is not None else cfg["max_tokens"]
            final_prompt = prompt
            if schema is not None:
                schema_hint = ""
                if hasattr(schema, "model_json_schema"):
                    schema_hint = json.dumps(schema.model_json_schema())
                final_prompt = (
                    f"{prompt}\n\nRespond strictly with valid JSON matching this schema:\n{schema_hint}"
                )

            _, kwargs = LLMService.build_completion_kwargs(
                provider=cfg["provider"],
                model_name=cfg["model_name"],
                messages=[{"role": "user", "content": final_prompt}],
                api_key=cfg["api_key"],
                base_url=cfg["base_url"],
                temperature=cfg["temperature"],
                max_tokens=max_tokens,
            )
            if schema is not None:
                kwargs.setdefault("response_format", {"type": "json_object"})
            return kwargs

        def generate(self, prompt: str, schema: Any = None, *args: Any, **kwargs: Any) -> Any:
            resolved_schema = schema if schema is not None else kwargs.get("schema")
            call_kwargs = self._completion_kwargs(prompt, schema=resolved_schema)
            resp = litellm.completion(**call_kwargs)
            content = (
                (resp.choices[0].message.content or "").strip()
                if resp and resp.choices
                else ""
            )
            return _coerce_to_schema(content, resolved_schema)

        async def a_generate(self, prompt: str, schema: Any = None, *args: Any, **kwargs: Any) -> Any:
            resolved_schema = schema if schema is not None else kwargs.get("schema")
            call_kwargs = self._completion_kwargs(prompt, schema=resolved_schema)
            resp = await litellm.acompletion(**call_kwargs)
            content = (
                (resp.choices[0].message.content or "").strip()
                if resp and resp.choices
                else ""
            )
            return _coerce_to_schema(content, resolved_schema)

    return _LiteLLMDeepEvalModel


class DeepEvalMetricAdapter(MetricEvaluator):
    """Adapter that runs DeepEval metrics using LLMService / LiteLLM as the judge."""

    framework_name = "deepeval"

    def __init__(self, llm_cfg: LLMConfig):
        self.llm_cfg = llm_cfg

    def supports(self, metric_key: str) -> bool:
        return metric_key in DEEPEVAL_METRIC_KEYS

    def _run_deepeval_sync(self, payload: EvaluationInput) -> tuple[float, str]:
        from deepeval.metrics import AnswerRelevancyMetric, HallucinationMetric
        from deepeval.test_case import LLMTestCase

        model_cls = _build_deepeval_llm_class()
        judge_model = model_cls(self.llm_cfg)

        test_case = LLMTestCase(
            input=payload.query,
            actual_output=payload.response,
            context=payload.contexts,
            retrieval_context=payload.contexts,
            expected_output=payload.ground_truth,
        )

        if payload.metric_key == "hallucination":
            metric = HallucinationMetric(model=judge_model, async_mode=False)
        elif payload.metric_key == "answer_relevancy_de":
            metric = AnswerRelevancyMetric(model=judge_model, async_mode=False)
        else:
            raise ValueError(f"Unsupported DeepEval metric key: {payload.metric_key}")

        metric.measure(test_case)
        if metric.score is None:
            raise RuntimeError(f"DeepEval returned None score for {payload.metric_key}")

        clamped = round(max(0.0, min(1.0, float(metric.score))), 4)
        reason = (metric.reason or "").strip() or (
            f"Scored by DeepEval ({payload.metric_name}) using LiteLLM judge."
        )
        return clamped, reason

    async def score(self, payload: EvaluationInput) -> MetricScoreResult:
        score, reason = await asyncio.to_thread(self._run_deepeval_sync, payload)
        return MetricScoreResult(score=score, reason=reason, backend=self.framework_name)