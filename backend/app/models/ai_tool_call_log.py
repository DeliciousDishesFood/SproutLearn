"""MCP/工具调用审计（M0 冻结字段）。"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Column, DateTime, Index, Integer, String, text

from app.models.base import Base, bigint_unsigned, pk_bigint, tinyint


class AiToolCallLog(Base):
    __tablename__ = "ai_tool_call_log"
    __table_args__ = (
        Index("idx_ai_tool_name", "tool_name", "created_at"),
        Index("idx_ai_tool_subject", "subject_role", "subject_id", "created_at"),
        Index("idx_ai_tool_created", "created_at"),
        Index("idx_ai_tool_request", "request_id"),
        CheckConstraint("subject_role IN ('teacher','student')", name="chk_ai_tool_subject_role"),
        CheckConstraint("entry IN ('floating','mcp')", name="chk_ai_tool_entry"),
        CheckConstraint(
            "confirm_result IN ('none','confirmed','approved','rejected','expired')",
            name="chk_ai_tool_confirm",
        ),
        CheckConstraint("status IN ('ok','denied','error')", name="chk_ai_tool_status"),
        CheckConstraint("degraded IN (0,1)", name="chk_ai_tool_degraded"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    subject_role = Column(String(8), nullable=False)
    subject_id = Column(bigint_unsigned(), nullable=False)
    entry = Column(String(16), nullable=False)
    tool_name = Column(String(64), nullable=False)
    args_digest = Column(String(512), nullable=False)
    result_digest = Column(String(512), nullable=False)
    scope_snapshot = Column(String(512), nullable=False)
    confirm_result = Column(String(16), nullable=False, default="none", server_default="none")
    status = Column(String(16), nullable=False)
    error_code = Column(Integer, nullable=True)
    elapsed_ms = Column(Integer, nullable=False)
    api_key_id = Column(bigint_unsigned(), nullable=True)
    request_id = Column(String(64), nullable=False)
    degraded = Column(tinyint(), nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))
