import asyncio
import math
import os
import threading
from typing import Any

import litellm
import nest_asyncio

from app.models.llm_config import LLMConfig
from app.services.llm_service import LLMService

from .base import EvaluationInput, MetricEvaluator, MetricScoreResult
from .litellm_judge import resolve_llm_config_params

RAGAS_METRIC_KEYS = frozenset(
    {
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
        "answer_correctness",
    }
)

DEFAULT_HF_EMBEDDING_MODEL = os.getenv(
    "RAGAS_HF_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5"
)


def _is_uvloop_loop(loop: Any) -> bool:
    if loop is None:
        return False
    loop_type = type(loop)
    return "uvloop" in getattr(loop_type, "__module__", "") or "uvloop" in str(loop_type)


_ORIG_NEST_ASYNCIO_APPLY = nest_asyncio.apply
_ORIG_NEST_ASYNCIO_PATCH_LOOP = getattr(nest_asyncio, "_patch_loop", None)


def _safe_nest_asyncio_apply(loop: Any = None) -> None:
    target_loop = loop
    if target_loop is None:
        try:
            target_loop = asyncio.get_event_loop()
        except Exception:
            target_loop = None
    if _is_uvloop_loop(target_loop):
        return
    try:
        _ORIG_NEST_ASYNCIO_APPLY(loop)
    except ValueError as exc:
        if "Can't patch loop" not in str(exc):
            raise


def _safe_nest_asyncio_patch_loop(loop: Any) -> Any:
    if _is_uvloop_loop(loop):
        return None
    if _ORIG_NEST_ASYNCIO_PATCH_LOOP is None:
        return None
    try:
        return _ORIG_NEST_ASYNCIO_PATCH_LOOP(loop)
    except ValueError as exc:
        if "Can't patch loop" not in str(exc):
            raise
        return None


nest_asyncio.apply = _safe_nest_asyncio_apply
if _ORIG_NEST_ASYNCIO_PATCH_LOOP is not None:
    nest_asyncio._patch_loop = _safe_nest_asyncio_patch_loop

_CACHED_HF_EMBEDDINGS: Any = None
_CACHED_HF_MODEL_NAME: str | None = None
_HF_EMBEDDINGS_LOCK = threading.Lock()


def _get_or_create_hf_embeddings(model_name: str) -> Any:
    global _CACHED_HF_EMBEDDINGS, _CACHED_HF_MODEL_NAME
    with _HF_EMBEDDINGS_LOCK:
        if _CACHED_HF_EMBEDDINGS is not None and _CACHED_HF_MODEL_NAME == model_name:
            return _CACHED_HF_EMBEDDINGS

        try:
            from langchain_huggingface import HuggingFaceEmbeddings
        except ImportError:
            from langchain_community.embeddings import HuggingFaceEmbeddings

        from ragas.embeddings import LangchainEmbeddingsWrapper

        hf_emb = HuggingFaceEmbeddings(model_name=model_name)
        _CACHED_HF_EMBEDDINGS = LangchainEmbeddingsWrapper(hf_emb)
        _CACHED_HF_MODEL_NAME = model_name
        return _CACHED_HF_EMBEDDINGS


class RagasMetricAdapter(MetricEvaluator):
    """Adapter that runs RAGAS metrics using LLMService / LiteLLM as the judge."""

    framework_name = "ragas"

    def __init__(self, llm_cfg: LLMConfig):
        self.llm_cfg = llm_cfg

    def supports(self, metric_key: str) -> bool:
        return metric_key in RAGAS_METRIC_KEYS

    def _build_ragas_llm(self) -> Any:
        cfg = resolve_llm_config_params(self.llm_cfg)
        effective_max_tokens = max(int(cfg["max_tokens"] or 512), 2048)

        resolved_model, base_kwargs = LLMService.build_completion_kwargs(
            provider=cfg["provider"],
            model_name=cfg["model_name"],
            messages=[],
            api_key=cfg["api_key"],
            base_url=cfg["base_url"],
            temperature=cfg["temperature"],
            max_tokens=effective_max_tokens,
        )

        try:
            from openai import OpenAI
            from ragas.llms import llm_factory

            client_kwargs: dict[str, Any] = {}
            if base_kwargs.get("api_key"):
                client_kwargs["api_key"] = base_kwargs["api_key"]
            if base_kwargs.get("api_base"):
                client_kwargs["base_url"] = base_kwargs["api_base"]

            sync_client = OpenAI(**client_kwargs)
            return llm_factory(
                resolved_model,
                provider="openai",
                client=sync_client,
                temperature=cfg["temperature"],
                max_tokens=effective_max_tokens,
            )
        except TypeError:
            try:
                from openai import OpenAI
                from ragas.llms import llm_factory

                client_kwargs = {}
                if base_kwargs.get("api_key"):
                    client_kwargs["api_key"] = base_kwargs["api_key"]
                if base_kwargs.get("api_base"):
                    client_kwargs["base_url"] = base_kwargs["api_base"]

                sync_client = OpenAI(**client_kwargs)
                return llm_factory(
                    resolved_model,
                    provider="openai",
                    client=sync_client,
                    temperature=cfg["temperature"],
                )
            except Exception:
                pass
        except Exception:
            pass

        try:
            from langchain_openai import ChatOpenAI
            from ragas.llms import LangchainLLMWrapper

            lc_kwargs: dict[str, Any] = {
                "model": resolved_model,
                "temperature": cfg["temperature"],
                "max_tokens": effective_max_tokens,
            }
            if base_kwargs.get("api_key"):
                lc_kwargs["api_key"] = base_kwargs["api_key"]
            if base_kwargs.get("api_base"):
                lc_kwargs["base_url"] = base_kwargs["api_base"]

            return LangchainLLMWrapper(ChatOpenAI(**lc_kwargs))
        except Exception:
            pass

        # Fallback custom callable LLM backed by litellm.completion
        from ragas.llms import BaseRagasLLM

        class _LiteLLMRagasLLM(BaseRagasLLM):
            def generate_text(self, prompt: Any, *args: Any, **kwargs: Any) -> Any:
                text = prompt.to_string() if hasattr(prompt, "to_string") else str(prompt)
                _, call_kwargs = LLMService.build_completion_kwargs(
                    provider=cfg["provider"],
                    model_name=cfg["model_name"],
                    messages=[{"role": "user", "content": text}],
                    api_key=cfg["api_key"],
                    base_url=cfg["base_url"],
                    temperature=cfg["temperature"],
                    max_tokens=effective_max_tokens,
                )
                resp = litellm.completion(**call_kwargs)
                content = (
                    resp.choices[0].message.content or ""
                    if resp and resp.choices
                    else ""
                )
                from langchain_core.outputs import Generation, LLMResult

                return LLMResult(generations=[[Generation(text=content)]])

            async def agenerate_text(self, prompt: Any, *args: Any, **kwargs: Any) -> Any:
                return await asyncio.to_thread(self.generate_text, prompt, *args, **kwargs)

        return _LiteLLMRagasLLM()

    def _build_ragas_embeddings(self) -> Any:
        try:
            return _get_or_create_hf_embeddings(DEFAULT_HF_EMBEDDING_MODEL)
        except Exception:
            return None

    def _run_ragas_sync(self, payload: EvaluationInput) -> tuple[float, str]:
        from datasets import Dataset as HFDataset
        from ragas import RunConfig, evaluate
        from ragas.metrics import (
            answer_correctness,
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )

        metric_lookup = {
            "faithfulness": faithfulness,
            "answer_relevancy": answer_relevancy,
            "context_precision": context_precision,
            "context_recall": context_recall,
            "answer_correctness": answer_correctness,
        }
        ragas_metric = metric_lookup.get(payload.metric_key)
        if ragas_metric is None:
            raise ValueError(f"Unsupported RAGAS metric key: {payload.metric_key}")

        row: dict[str, Any] = {
            "question": payload.query,
            "answer": payload.response,
            "contexts": payload.contexts,
        }
        if payload.ground_truth is not None:
            row["ground_truth"] = payload.ground_truth

        hf_dataset = HFDataset.from_list([row])
        ragas_llm = self._build_ragas_llm()
        ragas_embeddings = self._build_ragas_embeddings()

        eval_kwargs: dict[str, Any] = {
            "dataset": hf_dataset,
            "metrics": [ragas_metric],
            "llm": ragas_llm,
            "run_config": RunConfig(max_workers=1),
            "raise_exceptions": True,
            "show_progress": False,
        }
        if ragas_embeddings is not None:
            eval_kwargs["embeddings"] = ragas_embeddings

        result = evaluate(**eval_kwargs)
        df = result.to_pandas()
        if df.empty:
            raise RuntimeError("RAGAS returned an empty result set.")

        col_name = payload.metric_key if payload.metric_key in df.columns else df.columns[-1]
        raw_val = float(df.iloc[0][col_name])
        if math.isnan(raw_val) or math.isinf(raw_val):
            raise ValueError(
                f"RAGAS returned non-finite score ({raw_val}) for {payload.metric_key}"
            )

        clamped = round(max(0.0, min(1.0, raw_val)), 4)
        return clamped, f"Scored by RAGAS ({payload.metric_name}) using LiteLLM judge."

    async def score(self, payload: EvaluationInput) -> MetricScoreResult:
        # Run RAGAS in a dedicated thread with a standard asyncio loop and policy
        # so nest_asyncio does not collide with Uvicorn's active uvloop instance.
        result_holder: dict[str, tuple[float, str]] = {}
        error_holder: list[BaseException] = []

        def _worker() -> None:
            previous_policy = asyncio.get_event_loop_policy()
            loop: asyncio.AbstractEventLoop | None = None
            try:
                asyncio.set_event_loop_policy(asyncio.DefaultEventLoopPolicy())
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result_holder["value"] = self._run_ragas_sync(payload)
            except BaseException as exc:  # noqa: BLE001
                error_holder.append(exc)
            finally:
                try:
                    if loop is not None:
                        loop.close()
                finally:
                    asyncio.set_event_loop(None)
                    asyncio.set_event_loop_policy(previous_policy)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        await asyncio.to_thread(thread.join)

        if error_holder:
            raise error_holder[0]

        score, reason = result_holder["value"]
        return MetricScoreResult(score=score, reason=reason, backend=self.framework_name)