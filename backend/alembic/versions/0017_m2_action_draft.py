"""M2 迁移 0017：AI 写操作草稿（待教师确认，禁止自动执行）。"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017_m2_action_draft"
down_revision = "0016_m0_mcp_foundation"
branch_labels = None
depends_on = None

_MYSQL = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.drop_constraint("chk_ai_tool_confirm", "ai_tool_call_log", type_="check")
    op.create_check_constraint(
        "chk_ai_tool_confirm", "ai_tool_call_log",
        "confirm_result IN ('none','confirmed','approved','rejected','expired')",
    )
    op.create_table(
        "ai_action_draft",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("draft_type", sa.String(32), nullable=False),
        sa.Column("teacher_id", sa.BigInteger(), nullable=False),
        sa.Column("class_id", sa.BigInteger(), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("preview_text", sa.String(500), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("api_key_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.String(255), nullable=True),
        sa.Index("idx_draft_teacher_status", "teacher_id", "status"),
        sa.Index("idx_draft_expires", "expires_at"),
        **_MYSQL,
    )


def downgrade() -> None:
    op.drop_constraint("chk_ai_tool_confirm", "ai_tool_call_log", type_="check")
    op.create_check_constraint("chk_ai_tool_confirm", "ai_tool_call_log", "confirm_result IN ('none','approved','rejected','expired')")
    op.drop_table("ai_action_draft")
