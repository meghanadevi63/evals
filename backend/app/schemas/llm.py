from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class LLMConfigCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider: str = Field(..., min_length=1, max_length=60)  # e.g. openai, anthropic, azure, ollama, custom
    model_name: str = Field(..., min_length=1, max_length=150)  # e.g. gpt-4o-mini, claude-3-5-sonnet-latest
    api_key: str | None = None
    base_url: str | None = None
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, ge=1, le=128000)
    extra_params: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class LLMConfigUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider: str | None = Field(default=None, min_length=1, max_length=60)
    model_name: str | None = Field(default=None, min_length=1, max_length=150)
    api_key: str | None = None
    base_url: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1, le=128000)
    extra_params: dict[str, Any] | None = None
    is_default: bool | None = None


class LLMConfigResponse(BaseModel):
    id: UUID
    name: str
    provider: str
    model_name: str
    base_url: str | None = None
    temperature: float
    max_tokens: int
    extra_params: dict[str, Any] = Field(default_factory=dict)
    is_default: bool
    has_api_key: bool
    masked_api_key: str | None = None
    created_at: datetime


class LLMConnectionTestRequest(BaseModel):
    config_id: UUID | None = None
    provider: str | None = None
    model_name: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    prompt: str = Field(default="Reply with 'OK' if you can read this.", min_length=1, max_length=500)


class LLMConnectionTestResponse(BaseModel):
    success: bool
    model_used: str
    latency_ms: float
    sample_response: str | None = None
    error: str | None = None