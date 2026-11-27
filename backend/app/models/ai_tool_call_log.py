"""MCP/工具调用审计（M0 B4）。字段在本任务冻结。"""

from __future__ import annotations

from sqlalchemy import JSON, Column, DateTime, Index, Integer, String, text

from app.models.base import Base, bigint_unsigned, pk_bigint


class AiToolCallLog(Base):
    __tablename__ = "ai_tool_call_log"
    __table_args__ = (
        Index("idx_ai_tool_trace", "trace_id"),
        Index("idx_ai_tool_name", "tool_name", "created_at"),
        Index("idx_ai_tool_created", "created_at"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    trace_id = Column(String(64), nullable=False)
    tool_name = Column(String(64), nullable=False)
    caller_role = Column(String(16), nullable=True)
    caller_id = Column(bigint_unsigned(), nullable=True)
    class_id = Column(bigint_unsigned(), nullable=True)
    request_json = Column(JSON, nullable=True)
    response_json = Column(JSON, nullable=True)
    status = Column(String(16), nullable=False, default="ok", server_default="ok")
    error_code = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))
