import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import json
import os
import re
from typing import Any
import uuid

import litellm
from sqlalchemy import func, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.dataset import Dataset
from app.models.dataset_record import DatasetRecord
from app.models.evaluation_result import EvaluationResult
from app.models.evaluation_run import EvaluationRun
from app.models.field_mapping import FieldMapping
from app.models.llm_config import LLMConfig
from app.models.run_metric import RunMetric
from app.schemas.evaluation import (
    METRIC_CATALOG,
    METRIC_MAP,
    EvaluationCreateRequest,
)
from app.services.llm_service import LLMService
from app.utils.exceptions import InvalidFileFormatError, ResourceNotFoundError
from app.utils.logger import logger

RUN_NAME_CANDIDATES = ("name", "run_name", "title", "label", "description")
EVAL_RESULT_FK_CANDIDATES = ("evaluation_run_id", "evaluation_id", "run_id")
EVAL_RESULT_RECORD_FK_CANDIDATES = ("dataset_record_id", "record_id")
RUN_METRIC_FK_CANDIDATES = ("evaluation_run_id", "run_id", "evaluation_id")
API_KEY_ATTR_CANDIDATES = ("encrypted_api_key", "api_key", "api_key_encrypted")


class EvaluationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def get_catalog() -> list[dict[str, Any]]:
        return [m.model_dump() for m in METRIC_CATALOG]

    @staticmethod
    def _model_column_names(model_cls: Any) -> set[str]:
        table = getattr(model_cls, "__table__", None)
        if table is not None:
            return {col.name for col in table.columns}
        try:
            mapper = inspect(model_cls)
            return {attr.key for attr in mapper.column_attrs}
        except Exception:
            return set()

    @classmethod
    def _first_valid_col(cls, model_cls: Any, candidates: tuple[str, ...]) -> str | None:
        valid_cols = cls._model_column_names(model_cls)
        for col in candidates:
            if col in valid_cols:
                return col
        for col in candidates:
            if hasattr(model_cls, col):
                return col
        return None

    @classmethod
    def _build_evaluation_run_kwargs(
        cls,
        run_name: str,
        dataset_id: uuid.UUID,
        llm_config_id: uuid.UUID,
        field_mapping_id: uuid.UUID | None,
        total_records: int,
        sample_limit: int | None,
        metric_keys: list[str],
    ) -> dict[str, Any]:
        valid_cols = cls._model_column_names(EvaluationRun)
        kwargs: dict[str, Any] = {}

        def _set_if_valid(col_name: str, value: Any) -> None:
            if not valid_cols or col_name in valid_cols:
                kwargs[col_name] = value

        for col_name in RUN_NAME_CANDIDATES:
            if col_name in valid_cols:
                kwargs[col_name] = run_name
                break

        _set_if_valid("dataset_id", dataset_id)
        _set_if_valid("llm_config_id", llm_config_id)
        if field_mapping_id is not None:
            _set_if_valid("field_mapping_id", field_mapping_id)
        if sample_limit is not None:
            _set_if_valid("sample_size", sample_limit)
        _set_if_valid("status", "pending")
        _set_if_valid("total_records", total_records)
        _set_if_valid("evaluated_records", 0)
        _set_if_valid("completed_records", 0)
        _set_if_valid("failed_records", 0)
        _set_if_valid("progress_percentage", 0.0)
        _set_if_valid("metric_keys", metric_keys)
        _set_if_valid("aggregate_scores", {})

        return kwargs

    @staticmethod
    def _get_run_name(e: EvaluationRun) -> str:
        for attr in RUN_NAME_CANDIDATES:
            if hasattr(e, attr):
                val = getattr(e, attr)
                if val:
                    return str(val)
        return str(e.id)

    @staticmethod
    def _db_framework(framework: str) -> str:
        clean = (framework or "").strip().lower()
        if clean in ("ragas", "deepeval"):
            return clean
        return "ragas"

    @staticmethod
    def _metric_key_from_name(metric_name: str | None) -> str:
        if not metric_name:
            return "unknown"
        for m in METRIC_CATALOG:
            if m.key == metric_name or m.name.lower() == metric_name.strip().lower():
                return m.key
        return metric_name.strip().lower().replace(" ", "_")

    @staticmethod
    def _normalize_contexts(raw_val: Any) -> list[str]:
        if raw_val is None:
            return []
        if isinstance(raw_val, list):
            return [str(item) for item in raw_val if item is not None]
        if isinstance(raw_val, str):
            stripped = raw_val.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, list):
                        return [str(item) for item in parsed if item is not None]
                except json.JSONDecodeError:
                    pass
            return [stripped]
        return [str(raw_val)]

    @staticmethod
    def _resolve_mapped_field(
        mapping: Any,
        field_key: str,
        attr_candidates: list[str],
    ) -> Any:
        if mapping is None:
            return None

        for attr in attr_candidates:
            if hasattr(mapping, attr):
                val = getattr(mapping, attr)
                if val is not None and val != "":
                    return val

        for dict_attr in (
            "column_mappings",
            "mapping",
            "mappings",
            "field_mappings",
            "column_mapping",
        ):
            if hasattr(mapping, dict_attr):
                raw_dict = getattr(mapping, dict_attr)
                if isinstance(raw_dict, dict):
                    for lookup_key in [field_key, *attr_candidates]:
                        if lookup_key in raw_dict and raw_dict[lookup_key] not in (None, ""):
                            return raw_dict[lookup_key]

        return None

    @classmethod
    def _extract_mapping_fields(cls, mapping: Any) -> dict[str, Any]:
        query_field = cls._resolve_mapped_field(
            mapping, "query_field", ["query_field", "query"]
        )
        response_field = cls._resolve_mapped_field(
            mapping, "response_field", ["response_field", "response"]
        )
        contexts_field = cls._resolve_mapped_field(
            mapping, "contexts_field", ["contexts_field", "contexts", "context"]
        )
        ground_truth_field = cls._resolve_mapped_field(
            mapping, "ground_truth_field", ["ground_truth_field", "ground_truth"]
        )
        metadata_fields = cls._resolve_mapped_field(
            mapping, "metadata_fields", ["metadata_fields", "metadata"]
        )

        return {
            "query_field": query_field,
            "response_field": response_field,
            "contexts_field": contexts_field,
            "ground_truth_field": ground_truth_field,
            "metadata_fields": metadata_fields if isinstance(metadata_fields, dict) else {},
        }

    @classmethod
    def serialize_mapping(cls, mapping: Any) -> dict[str, Any] | None:
        if mapping is None:
            return None
        fields = cls._extract_mapping_fields(mapping)
        return {
            "id": getattr(mapping, "id", None),
            "dataset_id": getattr(mapping, "dataset_id", None),
            "query_field": fields["query_field"] or "",
            "response_field": fields["response_field"] or "",
            "contexts_field": fields["contexts_field"],
            "ground_truth_field": fields["ground_truth_field"],
            "metadata_fields": fields["metadata_fields"],
            "created_at": getattr(mapping, "created_at", None),
            "updated_at": getattr(mapping, "updated_at", None),
        }

    @staticmethod
    def _resolve_litellm_model(provider: str, model_name: str, base_url: str | None = None) -> str:
        return LLMService._resolve_litellm_model(provider, model_name, base_url=base_url)

    @staticmethod
    def _resolve_api_key(llm_cfg: LLMConfig, base_url: str | None) -> str | None:
        for attr in API_KEY_ATTR_CANDIDATES:
            val = getattr(llm_cfg, attr, None)
            if isinstance(val, str) and val.strip():
                return val.strip()

        if base_url and "groq.com" in base_url:
            return (
                (os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
                or None
            )
        return (
            (os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY") or "").strip()
            or None
        )

    async def create_evaluation(self, payload: EvaluationCreateRequest) -> dict[str, Any]:
        ds_res = await self.db.execute(select(Dataset).where(Dataset.id == payload.dataset_id))
        dataset = ds_res.scalar_one_or_none()
        if not dataset:
            raise ResourceNotFoundError(f"Dataset '{payload.dataset_id}' not found.")

        map_res = await self.db.execute(
            select(FieldMapping).where(FieldMapping.dataset_id == payload.dataset_id)
        )
        mapping = map_res.scalar_one_or_none()
        if not mapping:
            raise InvalidFileFormatError(
                "Dataset has no field mapping configured. Save a field mapping first."
            )

        resolved_map = self._extract_mapping_fields(mapping)
        if not resolved_map["query_field"] or not resolved_map["response_field"]:
            raise InvalidFileFormatError(
                "Field mapping must define both 'query_field' and 'response_field'."
            )

        llm_res = await self.db.execute(
            select(LLMConfig).where(LLMConfig.id == payload.llm_config_id)
        )
        llm_cfg = llm_res.scalar_one_or_none()
        if not llm_cfg:
            raise ResourceNotFoundError(f"LLM configuration '{payload.llm_config_id}' not found.")

        unknown_keys = [k for k in payload.metric_keys if k not in METRIC_MAP]
        if unknown_keys:
            raise InvalidFileFormatError(f"Unknown metric keys: {', '.join(unknown_keys)}")

        for key in payload.metric_keys:
            metric = METRIC_MAP[key]
            if metric.requires_contexts and not resolved_map["contexts_field"]:
                raise InvalidFileFormatError(
                    f"Metric '{metric.name}' requires a mapped 'contexts_field'."
                )
            if metric.requires_ground_truth and not resolved_map["ground_truth_field"]:
                raise InvalidFileFormatError(
                    f"Metric '{metric.name}' requires a mapped 'ground_truth_field'."
                )

        count_query = select(func.count(DatasetRecord.id)).where(
            DatasetRecord.dataset_id == payload.dataset_id
        )
        total_available = (await self.db.execute(count_query)).scalar_one() or 0
        if total_available == 0:
            raise InvalidFileFormatError("Dataset contains no records to evaluate.")

        target_count = (
            min(total_available, payload.sample_limit)
            if payload.sample_limit
            else total_available
        )

        dataset_name = getattr(dataset, "name", None) or str(dataset.id)
        run_label = (payload.name or f"{dataset_name} Evaluation").strip()

        evaluation = EvaluationRun(
            **self._build_evaluation_run_kwargs(
                run_name=run_label,
                dataset_id=dataset.id,
                llm_config_id=llm_cfg.id,
                field_mapping_id=getattr(mapping, "id", None),
                total_records=target_count,
                sample_limit=payload.sample_limit,
                metric_keys=payload.metric_keys,
            )
        )
        self.db.add(evaluation)
        await self.db.flush()

        rm_fk_col = self._first_valid_col(RunMetric, RUN_METRIC_FK_CANDIDATES)
        metric_cols = self._model_column_names(RunMetric)
        if rm_fk_col:
            for key in payload.metric_keys:
                m_def = METRIC_MAP[key]
                rm_kwargs: dict[str, Any] = {rm_fk_col: evaluation.id}
                if "metric_key" in metric_cols:
                    rm_kwargs["metric_key"] = key
                if "metric_name" in metric_cols:
                    rm_kwargs["metric_name"] = m_def.name
                if "framework" in metric_cols:
                    rm_kwargs["framework"] = self._db_framework(m_def.framework)
                self.db.add(RunMetric(**rm_kwargs))

        await self.db.commit()
        await self.db.refresh(evaluation)

        asyncio.create_task(
            self._run_evaluation_background(
                evaluation_id=evaluation.id,
                sample_limit=payload.sample_limit,
                metric_keys=payload.metric_keys,
            )
        )

        return await self._build_run_summary(evaluation, fallback_metric_keys=payload.metric_keys)

    @classmethod
    async def _run_evaluation_background(
        cls,
        evaluation_id: uuid.UUID,
        sample_limit: int | None = None,
        metric_keys: list[str] | None = None,
    ) -> None:
        async with AsyncSessionLocal() as db:
            try:
                eval_res = await db.execute(
                    select(EvaluationRun).where(EvaluationRun.id == evaluation_id)
                )
                evaluation = eval_res.scalar_one_or_none()
                if not evaluation:
                    return

                evaluation.status = "running"
                if hasattr(evaluation, "started_at") and evaluation.started_at is None:
                    evaluation.started_at = datetime.now(timezone.utc)
                await db.commit()

                map_res = await db.execute(
                    select(FieldMapping).where(FieldMapping.dataset_id == evaluation.dataset_id)
                )
                mapping = map_res.scalar_one_or_none()

                llm_res = await db.execute(
                    select(LLMConfig).where(LLMConfig.id == evaluation.llm_config_id)
                )
                llm_cfg = llm_res.scalar_one_or_none()

                if not mapping or not llm_cfg:
                    evaluation.status = "failed"
                    if hasattr(evaluation, "error_details"):
                        evaluation.error_details = {
                            "message": "Missing field mapping or LLM configuration."
                        }
                    await db.commit()
                    return

                resolved_map = cls._extract_mapping_fields(mapping)
                q_col = resolved_map["query_field"]
                r_col = resolved_map["response_field"]
                c_col = resolved_map["contexts_field"]
                gt_col = resolved_map["ground_truth_field"]

                active_metrics: list[str] = list(metric_keys or [])
                if not active_metrics:
                    rm_fk_name = cls._first_valid_col(RunMetric, RUN_METRIC_FK_CANDIDATES)
                    if rm_fk_name:
                        rm_rows = (
                            await db.execute(
                                select(RunMetric).where(
                                    getattr(RunMetric, rm_fk_name) == evaluation.id
                                )
                            )
                        ).scalars().all()
                        for rm in rm_rows:
                            key = getattr(rm, "metric_key", None) or cls._metric_key_from_name(
                                getattr(rm, "metric_name", None)
                            )
                            if key and key not in active_metrics:
                                active_metrics.append(key)

                rec_stmt = (
                    select(DatasetRecord)
                    .where(DatasetRecord.dataset_id == evaluation.dataset_id)
                    .order_by(DatasetRecord.row_index.asc())
                )
                effective_limit = sample_limit or getattr(evaluation, "sample_size", None)
                if effective_limit:
                    rec_stmt = rec_stmt.limit(effective_limit)

                records = (await db.execute(rec_stmt)).scalars().all()
                total_records = len(records) or (evaluation.total_records or 1)

                completed = 0
                failed = 0
                result_cols = cls._model_column_names(EvaluationResult)
                eval_fk_col = cls._first_valid_col(EvaluationResult, EVAL_RESULT_FK_CANDIDATES)
                record_fk_col = cls._first_valid_col(
                    EvaluationResult, EVAL_RESULT_RECORD_FK_CANDIDATES
                )

                for record in records:
                    raw = record.raw_data or {}
                    query_text = str(raw.get(q_col, "") or "") if q_col else ""
                    response_text = str(raw.get(r_col, "") or "") if r_col else ""
                    contexts = cls._normalize_contexts(raw.get(c_col) if c_col else None)
                    ground_truth = str(raw.get(gt_col, "") or "") if gt_col else None

                    any_success = False
                    any_failure = False

                    for m_key in active_metrics:
                        metric_def = METRIC_MAP.get(m_key)
                        m_name = metric_def.name if metric_def else m_key
                        m_fw = cls._db_framework(
                            metric_def.framework if metric_def else "ragas"
                        )
                        try:
                            score, reason = await cls._score_single_metric(
                                llm_cfg=llm_cfg,
                                metric_key=m_key,
                                metric_name=m_name,
                                query=query_text,
                                response=response_text,
                                contexts=contexts,
                                ground_truth=ground_truth,
                            )
                            clamped = round(max(0.0, min(1.0, float(score))), 4)
                            any_success = True

                            res_kwargs: dict[str, Any] = {}
                            if eval_fk_col:
                                res_kwargs[eval_fk_col] = evaluation.id
                            if record_fk_col:
                                res_kwargs[record_fk_col] = record.id
                            if "framework" in result_cols:
                                res_kwargs["framework"] = m_fw
                            if "metric_name" in result_cols:
                                res_kwargs["metric_name"] = m_name
                            if "metric_score" in result_cols:
                                res_kwargs["metric_score"] = clamped
                            if "status" in result_cols:
                                res_kwargs["status"] = "success"
                            if "explanation" in result_cols:
                                res_kwargs["explanation"] = reason
                            if "evaluated_at" in result_cols:
                                res_kwargs["evaluated_at"] = datetime.now(timezone.utc)
                            db.add(EvaluationResult(**res_kwargs))
                        except Exception as exc:
                            any_failure = True
                            logger.warning(
                                f"Metric '{m_key}' failed on eval={evaluation_id} row={record.row_index}: {exc}"
                            )
                            res_kwargs = {}
                            if eval_fk_col:
                                res_kwargs[eval_fk_col] = evaluation.id
                            if record_fk_col:
                                res_kwargs[record_fk_col] = record.id
                            if "framework" in result_cols:
                                res_kwargs["framework"] = m_fw
                            if "metric_name" in result_cols:
                                res_kwargs["metric_name"] = m_name
                            if "metric_score" in result_cols:
                                res_kwargs["metric_score"] = None
                            if "status" in result_cols:
                                res_kwargs["status"] = "failed"
                            if "explanation" in result_cols:
                                res_kwargs["explanation"] = f"Scoring error: {exc}"
                            if "error_details" in result_cols:
                                res_kwargs["error_details"] = {"error": str(exc)}
                            if "evaluated_at" in result_cols:
                                res_kwargs["evaluated_at"] = datetime.now(timezone.utc)
                            db.add(EvaluationResult(**res_kwargs))

                    if any_success:
                        completed += 1
                    elif any_failure:
                        failed += 1

                    processed = completed + failed
                    if hasattr(evaluation, "evaluated_records"):
                        evaluation.evaluated_records = processed
                    if hasattr(evaluation, "failed_records"):
                        evaluation.failed_records = failed
                    if hasattr(evaluation, "progress_percentage"):
                        evaluation.progress_percentage = round(
                            min(100.0, (processed / total_records) * 100.0), 2
                        )
                    await db.commit()

                evaluation.status = "completed"
                if hasattr(evaluation, "progress_percentage"):
                    evaluation.progress_percentage = 100.0
                if hasattr(evaluation, "completed_at"):
                    evaluation.completed_at = datetime.now(timezone.utc)
                await db.commit()
                logger.info(f"Evaluation {evaluation_id} finished with status=completed")

            except Exception as exc:
                logger.error(f"Evaluation {evaluation_id} crashed: {exc}")
                try:
                    eval_res = await db.execute(
                        select(EvaluationRun).where(EvaluationRun.id == evaluation_id)
                    )
                    evaluation = eval_res.scalar_one_or_none()
                    if evaluation:
                        evaluation.status = "failed"
                        if hasattr(evaluation, "error_details"):
                            evaluation.error_details = {"error": str(exc)}
                        await db.commit()
                except Exception:
                    pass

    @classmethod
    async def _score_single_metric(
        cls,
        llm_cfg: LLMConfig,
        metric_key: str,
        metric_name: str,
        query: str,
        response: str,
        contexts: list[str],
        ground_truth: str | None,
    ) -> tuple[float, str]:
        """Score a single record for a metric using LiteLLM judge prompt."""
        context_block = "\n---\n".join(contexts) if contexts else "(none provided)"
        gt_block = ground_truth if ground_truth else "(none provided)"

        system_prompt = (
            "You are an objective RAG evaluation judge. "
            "Score the given metric on a float scale from 0.0 to 1.0. "
            "Respond strictly as JSON with keys 'score' (float between 0.0 and 1.0) "
            "and 'reason' (concise 1-2 sentence explanation)."
        )
        user_prompt = (
            f"Metric: {metric_name} ({metric_key})\n"
            f"Query: {query}\n"
            f"Response: {response}\n"
            f"Retrieved Contexts:\n{context_block}\n"
            f"Ground Truth:\n{gt_block}\n"
        )

        provider = getattr(llm_cfg, "provider", None) or ""
        model_name = (
            getattr(llm_cfg, "model_name", None)
            or getattr(llm_cfg, "model", None)
            or ""
        )
        base_url = (
            getattr(llm_cfg, "base_url", None)
            or getattr(llm_cfg, "api_base", None)
        )
        api_key = cls._resolve_api_key(llm_cfg, base_url)
        temperature = (
            float(getattr(llm_cfg, "temperature"))
            if getattr(llm_cfg, "temperature", None) is not None
            else 0.0
        )
        extra_params = getattr(llm_cfg, "additional_params", None) or getattr(
            llm_cfg, "extra_params", None
        ) or {}
        max_tokens = (
            int(getattr(llm_cfg, "max_tokens"))
            if getattr(llm_cfg, "max_tokens", None) is not None
            else int(extra_params.get("max_tokens", 512))
        )

        _, kwargs = LLMService.build_completion_kwargs(
            provider=provider,
            model_name=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        resp = await litellm.acompletion(**kwargs)
        content = (resp.choices[0].message.content or "").strip() if resp and resp.choices else ""

        return cls._parse_score_json(content)

    @staticmethod
    def _parse_score_json(text: str) -> tuple[float, str]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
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

    async def _build_run_summary(
        self,
        e: EvaluationRun,
        fallback_metric_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        metric_keys: list[str] = list(fallback_metric_keys or [])
        rm_fk_name = self._first_valid_col(RunMetric, RUN_METRIC_FK_CANDIDATES)
        if rm_fk_name:
            rm_rows = (
                await self.db.execute(
                    select(RunMetric).where(getattr(RunMetric, rm_fk_name) == e.id)
                )
            ).scalars().all()
            for rm in rm_rows:
                key = getattr(rm, "metric_key", None) or self._metric_key_from_name(
                    getattr(rm, "metric_name", None)
                )
                if key and key not in metric_keys:
                    metric_keys.append(key)

        eval_fk_name = self._first_valid_col(EvaluationResult, EVAL_RESULT_FK_CANDIDATES)
        agg_totals: dict[str, float] = defaultdict(float)
        agg_counts: dict[str, int] = defaultdict(int)

        if eval_fk_name:
            res_rows = (
                await self.db.execute(
                    select(EvaluationResult).where(
                        getattr(EvaluationResult, eval_fk_name) == e.id
                    )
                )
            ).scalars().all()
            for r in res_rows:
                m_key = self._metric_key_from_name(getattr(r, "metric_name", None))
                if m_key not in metric_keys:
                    metric_keys.append(m_key)
                score_val = getattr(r, "metric_score", None)
                if score_val is not None and getattr(r, "status", "success") != "failed":
                    agg_totals[m_key] += float(score_val)
                    agg_counts[m_key] += 1

        aggregate_scores = {
            k: round(agg_totals[k] / agg_counts[k], 4)
            for k in metric_keys
            if agg_counts[k] > 0
        }

        completed_val = getattr(e, "evaluated_records", None)
        if completed_val is None:
            completed_val = getattr(e, "completed_records", 0) or 0

        err_msg = getattr(e, "error_message", None)
        if not err_msg and getattr(e, "error_details", None):
            err_details = e.error_details
            if isinstance(err_details, dict):
                err_msg = (
                    err_details.get("error")
                    or err_details.get("message")
                    or str(err_details)
                )
            else:
                err_msg = str(err_details)

        return {
            "id": e.id,
            "name": self._get_run_name(e),
            "dataset_id": getattr(e, "dataset_id", None),
            "llm_config_id": getattr(e, "llm_config_id", None),
            "status": getattr(e, "status", "unknown"),
            "total_records": getattr(e, "total_records", 0) or 0,
            "completed_records": int(completed_val),
            "failed_records": getattr(e, "failed_records", 0) or 0,
            "metric_keys": metric_keys,
            "aggregate_scores": aggregate_scores,
            "error_message": err_msg,
            "created_at": getattr(e, "created_at", None),
            "completed_at": getattr(e, "completed_at", None),
        }

    async def list_evaluations(self) -> list[dict[str, Any]]:
        order_col = getattr(EvaluationRun, "created_at", None) or getattr(EvaluationRun, "id", None)
        stmt = select(EvaluationRun)
        if order_col is not None:
            stmt = stmt.order_by(order_col.desc())
        result = await self.db.execute(stmt)
        evals = result.scalars().all()
        return [await self._build_run_summary(e) for e in evals]

    async def get_evaluation(self, evaluation_id: uuid.UUID) -> dict[str, Any]:
        result = await self.db.execute(
            select(EvaluationRun).where(EvaluationRun.id == evaluation_id)
        )
        evaluation = result.scalar_one_or_none()
        if not evaluation:
            raise ResourceNotFoundError(f"Evaluation '{evaluation_id}' not found.")
        return await self._build_run_summary(evaluation)

    async def get_results(
        self,
        evaluation_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        run_summary = await self.get_evaluation(evaluation_id)
        mapping_fields: dict[str, Any] = {}
        run_obj = (
            await self.db.execute(select(EvaluationRun).where(EvaluationRun.id == evaluation_id))
        ).scalar_one_or_none()
        if run_obj and getattr(run_obj, "dataset_id", None):
            map_obj = (
                await self.db.execute(
                    select(FieldMapping).where(FieldMapping.dataset_id == run_obj.dataset_id)
                )
            ).scalar_one_or_none()
            if map_obj:
                mapping_fields = self._extract_mapping_fields(map_obj)

        q_col = mapping_fields.get("query_field")
        r_col = mapping_fields.get("response_field")

        eval_fk_name = self._first_valid_col(EvaluationResult, EVAL_RESULT_FK_CANDIDATES)
        rec_fk_name = self._first_valid_col(EvaluationResult, EVAL_RESULT_RECORD_FK_CANDIDATES)

        stmt = select(EvaluationResult)
        if eval_fk_name:
            stmt = stmt.where(getattr(EvaluationResult, eval_fk_name) == evaluation_id)
        rows = (await self.db.execute(stmt)).scalars().all()

        record_ids = {
            getattr(r, rec_fk_name)
            for r in rows
            if rec_fk_name and getattr(r, rec_fk_name, None) is not None
        }
        records_by_id: dict[uuid.UUID, DatasetRecord] = {}
        if record_ids:
            rec_rows = (
                await self.db.execute(
                    select(DatasetRecord).where(DatasetRecord.id.in_(record_ids))
                )
            ).scalars().all()
            records_by_id = {rec.id: rec for rec in rec_rows}

        grouped: dict[uuid.UUID, dict[str, Any]] = {}
        for r in rows:
            rec_id = getattr(r, rec_fk_name, None) if rec_fk_name else None
            group_key = rec_id or r.id
            rec = records_by_id.get(rec_id) if rec_id else None
            raw = (rec.raw_data or {}) if rec else {}

            if group_key not in grouped:
                query_text = str(raw.get(q_col, "") or "") if q_col else ""
                response_text = str(raw.get(r_col, "") or "") if r_col else ""
                grouped[group_key] = {
                    "id": rec_id or r.id,
                    "evaluation_id": evaluation_id,
                    "record_id": rec_id,
                    "row_index": rec.row_index if rec is not None else 0,
                    "query": query_text,
                    "response": response_text,
                    "scores": {},
                    "reasoning": {},
                    "created_at": getattr(r, "evaluated_at", None) or run_summary["created_at"],
                }

            m_key = self._metric_key_from_name(getattr(r, "metric_name", None))
            score_val = getattr(r, "metric_score", None)
            if score_val is not None:
                grouped[group_key]["scores"][m_key] = float(score_val)
            explanation = getattr(r, "explanation", None)
            if explanation:
                grouped[group_key]["reasoning"][m_key] = explanation

        ordered = sorted(grouped.values(), key=lambda item: item["row_index"])
        return ordered[offset : offset + limit]