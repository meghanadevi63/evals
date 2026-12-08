import time
from typing import Any
import uuid

import litellm
from sqlalchemy import inspect, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_config import LLMConfig
from app.schemas.llm import (
    LLMConfigCreate,
    LLMConfigUpdate,
    LLMConnectionTestRequest,
)
from app.utils.exceptions import LLMProviderError, ResourceNotFoundError
from app.utils.logger import logger

litellm.drop_params = True

NAME_CANDIDATES = ("name", "profile_name", "config_name", "label", "title")
MODEL_CANDIDATES = ("model_name", "model")
API_KEY_CANDIDATES = ("api_key", "api_key_encrypted", "encrypted_api_key")
BASE_URL_CANDIDATES = ("base_url", "api_base")
DEFAULT_CANDIDATES = ("is_default", "default")
OPENAI_COMPAT_PROVIDERS = frozenset(
    {"custom", "openai", "openai-compatible", "openai_compatible"}
)


class LLMService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _model_columns() -> set[str]:
        table = getattr(LLMConfig, "__table__", None)
        if table is not None:
            return {col.name for col in table.columns}
        try:
            return {attr.key for attr in inspect(LLMConfig).column_attrs}
        except Exception:
            return set()

    @classmethod
    def _first_attr_name(cls, candidates: tuple[str, ...]) -> str | None:
        valid_cols = cls._model_columns()
        for attr in candidates:
            if attr in valid_cols or hasattr(LLMConfig, attr):
                return attr
        return None

    @classmethod
    def _get_first_value(cls, obj: Any, candidates: tuple[str, ...], default: Any = None) -> Any:
        if obj is None:
            return default
        for attr in candidates:
            if hasattr(obj, attr):
                val = getattr(obj, attr)
                if val is not None:
                    return val
        return default

    @classmethod
    def _set_first_value(cls, target: Any, candidates: tuple[str, ...], value: Any) -> bool:
        valid_cols = cls._model_columns()
        for attr in candidates:
            if attr in valid_cols or hasattr(target, attr):
                setattr(target, attr, value)
                return True
        return False

    @classmethod
    def _default_attr(cls):
        attr_name = cls._first_attr_name(DEFAULT_CANDIDATES)
        return getattr(LLMConfig, attr_name, None) if attr_name else None

    @classmethod
    def _order_columns(cls):
        cols = []
        default_col = cls._default_attr()
        if default_col is not None:
            cols.append(default_col.desc())
        if hasattr(LLMConfig, "created_at"):
            cols.append(LLMConfig.created_at.desc())
        elif hasattr(LLMConfig, "id"):
            cols.append(LLMConfig.id.desc())
        return cols

    @staticmethod
    def _mask_key(api_key: str | None) -> str | None:
        if not api_key:
            return None
        stripped = api_key.strip()
        if len(stripped) <= 8:
            return "*" * len(stripped)
        return f"{stripped[:4]}...{stripped[-4:]}"

    def _to_response_dict(self, cfg: LLMConfig) -> dict[str, Any]:
        raw_key = self._get_first_value(cfg, API_KEY_CANDIDATES)
        is_default_val = bool(self._get_first_value(cfg, DEFAULT_CANDIDATES, False))
        name_val = self._get_first_value(cfg, NAME_CANDIDATES, "")
        model_val = self._get_first_value(cfg, MODEL_CANDIDATES, "")
        base_url_val = self._get_first_value(cfg, BASE_URL_CANDIDATES)
        temp_val = getattr(cfg, "temperature", None)
        max_tokens_val = getattr(cfg, "max_tokens", None)

        return {
            "id": cfg.id,
            "name": name_val,
            "provider": getattr(cfg, "provider", "") or "",
            "model_name": model_val,
            "base_url": base_url_val,
            "temperature": temp_val if temp_val is not None else 0.0,
            "max_tokens": max_tokens_val if max_tokens_val is not None else 1024,
            "extra_params": getattr(cfg, "extra_params", None) or {},
            "is_default": is_default_val,
            "has_api_key": bool(raw_key),
            "masked_api_key": self._mask_key(raw_key),
            "created_at": getattr(cfg, "created_at", None),
        }

    @staticmethod
    def _resolve_litellm_model(provider: str, model_name: str, base_url: str | None = None) -> str:
        clean_provider = (provider or "").strip().lower()
        clean_model = (model_name or "").strip()
        clean_base_url = (base_url or "").strip()
        if clean_base_url or "/" in clean_model or not clean_provider or clean_provider in OPENAI_COMPAT_PROVIDERS:
            return clean_model
        return f"{clean_provider}/{clean_model}"

    @classmethod
    def build_completion_kwargs(
        cls,
        provider: str | None,
        model_name: str,
        messages: list[dict[str, str]],
        api_key: str | None = None,
        base_url: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> tuple[str, dict[str, Any]]:
        clean_provider = (provider or "").strip().lower()
        clean_model = (model_name or "").strip()
        clean_base_url = (base_url or "").strip() or None

        use_openai_compat = bool(clean_base_url) or clean_provider in OPENAI_COMPAT_PROVIDERS
        resolved_model = cls._resolve_litellm_model(
            provider or "", clean_model, base_url=clean_base_url
        )

        kwargs: dict[str, Any] = {
            "model": resolved_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if use_openai_compat:
            kwargs["custom_llm_provider"] = "openai"
        if api_key and api_key.strip():
            kwargs["api_key"] = api_key.strip()
        if clean_base_url:
            kwargs["api_base"] = clean_base_url

        return resolved_model, kwargs

    async def _clear_default(self) -> None:
        default_col = self._default_attr()
        if default_col is not None:
            await self.db.execute(update(LLMConfig).values({default_col.key: False}))

    async def create_config(self, payload: LLMConfigCreate) -> dict[str, Any]:
        if payload.is_default:
            await self._clear_default()

        valid_cols = self._model_columns()
        kwargs: dict[str, Any] = {}

        name_col = self._first_attr_name(NAME_CANDIDATES)
        if name_col and (not valid_cols or name_col in valid_cols):
            kwargs[name_col] = payload.name.strip()

        if "provider" in valid_cols or hasattr(LLMConfig, "provider"):
            kwargs["provider"] = payload.provider.strip()

        model_col = self._first_attr_name(MODEL_CANDIDATES)
        if model_col and (not valid_cols or model_col in valid_cols):
            kwargs[model_col] = payload.model_name.strip()

        if "temperature" in valid_cols or hasattr(LLMConfig, "temperature"):
            kwargs["temperature"] = payload.temperature

        if "max_tokens" in valid_cols or hasattr(LLMConfig, "max_tokens"):
            kwargs["max_tokens"] = payload.max_tokens

        key_col = self._first_attr_name(API_KEY_CANDIDATES)
        if key_col and (not valid_cols or key_col in valid_cols):
            kwargs[key_col] = payload.api_key.strip() if payload.api_key else None

        url_col = self._first_attr_name(BASE_URL_CANDIDATES)
        if url_col and (not valid_cols or url_col in valid_cols):
            kwargs[url_col] = payload.base_url.strip() if payload.base_url else None

        if "extra_params" in valid_cols or hasattr(LLMConfig, "extra_params"):
            kwargs["extra_params"] = payload.extra_params

        default_col = self._default_attr()
        if default_col is not None:
            kwargs[default_col.key] = payload.is_default

        cfg = LLMConfig(**kwargs)
        self.db.add(cfg)
        await self.db.commit()
        await self.db.refresh(cfg)
        logger.info(f"Created LLM config id={cfg.id} model='{payload.model_name.strip()}'")
        return self._to_response_dict(cfg)

    async def list_configs(self) -> list[dict[str, Any]]:
        stmt = select(LLMConfig)
        order_cols = self._order_columns()
        if order_cols:
            stmt = stmt.order_by(*order_cols)
        result = await self.db.execute(stmt)
        configs = result.scalars().all()
        return [self._to_response_dict(c) for c in configs]

    async def get_config_or_404(self, config_id: uuid.UUID) -> LLMConfig:
        result = await self.db.execute(select(LLMConfig).where(LLMConfig.id == config_id))
        cfg = result.scalar_one_or_none()
        if not cfg:
            raise ResourceNotFoundError(f"LLM configuration '{config_id}' not found.")
        return cfg

    async def update_config(
        self, config_id: uuid.UUID, payload: LLMConfigUpdate
    ) -> dict[str, Any]:
        cfg = await self.get_config_or_404(config_id)

        if payload.is_default is True:
            await self._clear_default()

        if payload.name is not None:
            self._set_first_value(cfg, NAME_CANDIDATES, payload.name.strip())
        if payload.provider is not None and hasattr(cfg, "provider"):
            cfg.provider = payload.provider.strip()
        if payload.model_name is not None:
            self._set_first_value(cfg, MODEL_CANDIDATES, payload.model_name.strip())
        if payload.api_key is not None:
            val = payload.api_key.strip() if payload.api_key.strip() else None
            self._set_first_value(cfg, API_KEY_CANDIDATES, val)
        if payload.base_url is not None:
            val = payload.base_url.strip() if payload.base_url.strip() else None
            self._set_first_value(cfg, BASE_URL_CANDIDATES, val)
        if payload.temperature is not None and hasattr(cfg, "temperature"):
            cfg.temperature = payload.temperature
        if payload.max_tokens is not None and hasattr(cfg, "max_tokens"):
            cfg.max_tokens = payload.max_tokens
        if payload.extra_params is not None and hasattr(cfg, "extra_params"):
            cfg.extra_params = payload.extra_params

        default_col = self._default_attr()
        if payload.is_default is not None and default_col is not None:
            setattr(cfg, default_col.key, payload.is_default)

        await self.db.commit()
        await self.db.refresh(cfg)
        return self._to_response_dict(cfg)

    async def delete_config(self, config_id: uuid.UUID) -> None:
        cfg = await self.get_config_or_404(config_id)
        await self.db.delete(cfg)
        await self.db.commit()

    async def test_connection(self, payload: LLMConnectionTestRequest) -> dict[str, Any]:
        provider = payload.provider
        model_name = payload.model_name
        api_key = payload.api_key
        base_url = payload.base_url

        if payload.config_id:
            cfg = await self.get_config_or_404(payload.config_id)
            provider = provider or getattr(cfg, "provider", None)
            model_name = model_name or self._get_first_value(cfg, MODEL_CANDIDATES)
            api_key = api_key or self._get_first_value(cfg, API_KEY_CANDIDATES)
            base_url = base_url or self._get_first_value(cfg, BASE_URL_CANDIDATES)

        if not model_name:
            raise LLMProviderError("A model_name or config_id is required to test LLM connection.")

        litellm_model, kwargs = self.build_completion_kwargs(
            provider=provider,
            model_name=model_name,
            messages=[{"role": "user", "content": payload.prompt}],
            api_key=api_key,
            base_url=base_url,
            temperature=0.0,
            max_tokens=64,
        )

        start = time.perf_counter()
        try:
            response = await litellm.acompletion(**kwargs)
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            content = (
                response.choices[0].message.content
                if response and response.choices
                else ""
            )
            return {
                "success": True,
                "model_used": litellm_model,
                "latency_ms": elapsed_ms,
                "sample_response": (content or "").strip(),
                "error": None,
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.warning(f"LLM connection test failed for '{litellm_model}': {exc}")
            return {
                "success": False,
                "model_used": litellm_model,
                "latency_ms": elapsed_ms,
                "sample_response": None,
                "error": str(exc),
            }