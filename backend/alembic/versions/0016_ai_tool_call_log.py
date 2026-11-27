"""M0 审计表 0016：ai_tool_call_log。

注意：0015 仍锁定；0016 从 0014 独立分支，允许单独 upgrade 0016。
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016_ai_tool_call_log"
down_revision = "0014_account_email_enrollment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_tool_call_log",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column("tool_name", sa.String(64), nullable=False),
        sa.Column("caller_role", sa.String(16), nullable=True),
        sa.Column("caller_id", sa.BigInteger(), nullable=True),
        sa.Column("class_id", sa.BigInteger(), nullable=True),
        sa.Column("request_json", sa.JSON(), nullable=True),
        sa.Column("response_json", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="ok"),
        sa.Column("error_code", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("idx_ai_tool_trace", "ai_tool_call_log", ["trace_id"])
    op.create_index("idx_ai_tool_name", "ai_tool_call_log", ["tool_name", "created_at"])
    op.create_index("idx_ai_tool_created", "ai_tool_call_log", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_ai_tool_created", table_name="ai_tool_call_log")
    op.drop_index("idx_ai_tool_name", table_name="ai_tool_call_log")
    op.drop_index("idx_ai_tool_trace", table_name="ai_tool_call_log")
    op.drop_table("ai_tool_call_log")
