"""AI 写操作草稿（M2）：只提议，确认前不执行。"""

from __future__ import annotations

from sqlalchemy import JSON, Column, DateTime, Index, String

from app.models.base import Base, bigint_unsigned, pk_bigint


class AiActionDraft(Base):
    __tablename__ = "ai_action_draft"
    __table_args__ = (
        Index("idx_draft_teacher_status", "teacher_id", "status"),
        Index("idx_draft_expires", "expires_at"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    draft_type = Column(String(32), nullable=False)
    teacher_id = Column(bigint_unsigned(), nullable=False)
    class_id = Column(bigint_unsigned(), nullable=False)
    payload_json = Column(JSON, nullable=False)
    preview_text = Column(String(500), nullable=False)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    source = Column(String(16), nullable=False)
    api_key_id = Column(bigint_unsigned(), nullable=True)
    created_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    decided_at = Column(DateTime, nullable=True)
    error_message = Column(String(255), nullable=True)
