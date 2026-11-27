"""M0 迁移 0016：ai_api_key / ai_tool_call_log / ai_vector_sync_job。

0014 → 0016 → 0015 单链；0015 未执行，仍在链尾。
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0016_m0_mcp_foundation"
down_revision = "0014_account_email_enrollment"
branch_labels = None
depends_on = None

_MYSQL = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def upgrade() -> None:
    op.create_table(
        "ai_api_key",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("key_prefix", sa.String(12), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("owner_role", sa.String(8), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("status", mysql.TINYINT(), nullable=False, server_default="1"),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("rotated_from_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("owner_role IN ('teacher','student')", name="chk_ai_api_key_owner_role"),
        sa.CheckConstraint("status IN (0,1)", name="chk_ai_api_key_status"),
        **_MYSQL,
    )
    op.create_index("uk_ai_api_key_hash", "ai_api_key", ["key_hash"], unique=True)
    op.create_index("idx_ai_api_key_owner", "ai_api_key", ["owner_role", "owner_id", "status"])
    op.create_index("idx_ai_api_key_expiry", "ai_api_key", ["status", "expires_at"])

    op.create_table(
        "ai_vector_sync_job",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("doc_id", sa.BigInteger(), nullable=False),
        sa.Column("class_id", sa.BigInteger(), nullable=False),
        sa.Column("operation", sa.String(16), nullable=False, server_default="index"),
        sa.Column("collection", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cursor_index", sa.Integer(), nullable=True),
        sa.Column("last_error", sa.String(500), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("operation IN ('index','reindex','delete')", name="chk_ai_vec_job_operation"),
        sa.CheckConstraint(
            "status IN ('pending','running','succeeded','partial','failed','skipped')",
            name="chk_ai_vec_job_status",
        ),
        **_MYSQL,
    )
    op.create_index(
        "uk_ai_vec_job_doc_ops",
        "ai_vector_sync_job",
        ["doc_id", "operation", "collection"],
        unique=True,
    )
    op.create_index("idx_ai_vec_job_status", "ai_vector_sync_job", ["status", "updated_at"])
    op.create_index("idx_ai_vec_job_class", "ai_vector_sync_job", ["class_id", "updated_at"])

    op.create_table(
        "ai_tool_call_log",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("subject_role", sa.String(8), nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("entry", sa.String(16), nullable=False),
        sa.Column("tool_name", sa.String(64), nullable=False),
        sa.Column("args_digest", sa.String(512), nullable=False),
        sa.Column("result_digest", sa.String(512), nullable=False),
        sa.Column("scope_snapshot", sa.String(512), nullable=False),
        sa.Column("confirm_result", sa.String(16), nullable=False, server_default="none"),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error_code", sa.Integer(), nullable=True),
        sa.Column("elapsed_ms", sa.Integer(), nullable=False),
        sa.Column("api_key_id", sa.BigInteger(), nullable=True),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("degraded", mysql.TINYINT(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("subject_role IN ('teacher','student')", name="chk_ai_tool_subject_role"),
        sa.CheckConstraint("entry IN ('floating','mcp')", name="chk_ai_tool_entry"),
        sa.CheckConstraint(
            "confirm_result IN ('none','approved','rejected','expired')",
            name="chk_ai_tool_confirm",
        ),
        sa.CheckConstraint("status IN ('ok','denied','error')", name="chk_ai_tool_status"),
        sa.CheckConstraint("degraded IN (0,1)", name="chk_ai_tool_degraded"),
        **_MYSQL,
    )
    op.create_index("idx_ai_tool_name", "ai_tool_call_log", ["tool_name", "created_at"])
    op.create_index(
        "idx_ai_tool_subject",
        "ai_tool_call_log",
        ["subject_role", "subject_id", "created_at"],
    )
    op.create_index("idx_ai_tool_created", "ai_tool_call_log", ["created_at"])
    op.create_index("idx_ai_tool_request", "ai_tool_call_log", ["request_id"])


def downgrade() -> None:
    op.drop_table("ai_tool_call_log")
    op.drop_table("ai_vector_sync_job")
    op.drop_table("ai_api_key")
