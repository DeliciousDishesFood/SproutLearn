"""M1 悬浮助手请求模型（SSE 契约）。"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FORBIDDEN_KEYS = {
    "student_id",
    "teacher_id",
    "user_id",
    "owner_id",
    "actor_id",
    "role",
    "subject_id",
    "api_key_id",
    "openid",
}


def contains_forbidden(value: Any) -> bool:
    if isinstance(value, dict):
        return any(str(k).lower() in FORBIDDEN_KEYS or contains_forbidden(v) for k, v in value.items())
    if isinstance(value, list):
        return any(contains_forbidden(v) for v in value)
    return False


class HistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class AssistantStreamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str
    message: str = Field(min_length=1, max_length=2000)
    history: list[HistoryItem] = Field(default_factory=list)
    class_id: int | None = Field(default=None, ge=1)

    @field_validator("conversation_id")
    @classmethod
    def _conversation(cls, value: str) -> str:
        text = value.strip().lower()
        try:
            parsed = uuid.UUID(text)
        except ValueError as exc:
            raise ValueError("conversation_id 必须为 UUID") from exc
        if str(parsed) != text or parsed.version != 4:
            raise ValueError("conversation_id 必须为 UUID v4")
        return text

    @field_validator("message")
    @classmethod
    def _message(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("message 不能为空")
        return text

    @model_validator(mode="after")
    def _history_limits(self) -> "AssistantStreamRequest":
        if len(self.history) > 20:
            raise ValueError("history 最多 20 条")
        if sum(len(item.content) for item in self.history) > 12000:
            raise ValueError("history 总字符超限")
        return self
