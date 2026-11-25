"""v1.5 迁移 0013：班级公告通知落库与幂等键。"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision = "0013_announcement_notice"
down_revision = "0012_qq_notice_detail"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 公告不关联试卷：放宽 paper_id 非空约束。
    op.alter_column(
        "bot_notice",
        "paper_id",
        existing_type=mysql.BIGINT(unsigned=True),
        nullable=True,
    )
    op.add_column("bot_notice", sa.Column("dedupe_key", sa.String(64), nullable=True))
    op.create_unique_constraint("uk_bot_notice_dedupe_key", "bot_notice", ["dedupe_key"])


def downgrade() -> None:
    # 回退前清理无试卷的公告记录，否则无法恢复 NOT NULL。
    op.execute("DELETE FROM bot_notice WHERE paper_id IS NULL")
    op.drop_constraint("uk_bot_notice_dedupe_key", "bot_notice", type_="unique")
    op.drop_column("bot_notice", "dedupe_key")
    op.alter_column(
        "bot_notice",
        "paper_id",
        existing_type=mysql.BIGINT(unsigned=True),
        nullable=False,
    )
