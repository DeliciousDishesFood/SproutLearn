"""MCP API Key 模型（M0 仅教师签发）。"""

from __future__ import annotations

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, Index, String, text

from app.models.base import Base, bigint_unsigned, pk_bigint, tinyint


class AiApiKey(Base):
    __tablename__ = "ai_api_key"
    __table_args__ = (
        Index("uk_ai_api_key_hash", "key_hash", unique=True),
        Index("idx_ai_api_key_owner", "owner_role", "owner_id", "status"),
        Index("idx_ai_api_key_expiry", "status", "expires_at"),
        CheckConstraint("owner_role IN ('teacher','student')", name="chk_ai_api_key_owner_role"),
        CheckConstraint("status IN (0,1)", name="chk_ai_api_key_status"),
    )

    id = Column(pk_bigint(), primary_key=True, autoincrement=True)
    key_prefix = Column(String(12), nullable=False)
    key_hash = Column(String(64), nullable=False)
    name = Column(String(64), nullable=False)
    owner_role = Column(String(8), nullable=False)
    owner_id = Column(bigint_unsigned(), nullable=False)
    scopes = Column(JSON, nullable=False)
    status = Column(tinyint(), nullable=False, default=1, server_default="1")
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    last_used_at = Column(DateTime, nullable=True)
    rotated_from_id = Column(bigint_unsigned(), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    updated_at = Column(DateTime, nullable=True, server_default=text("CURRENT_TIMESTAMP"))
