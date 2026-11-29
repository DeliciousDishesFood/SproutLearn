"""M3 迁移 0018：平台级知识文档 class_id 可空（平台指南跨班）。"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0018_platform_knowledge_scope"
down_revision = "0017_m2_action_draft"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "knowledge_doc", "class_id",
        existing_type=mysql.BIGINT(unsigned=True), nullable=True,
    )
    op.execute("UPDATE knowledge_doc SET class_id = NULL WHERE id BETWEEN 24 AND 33")


def downgrade() -> None:
    op.execute("UPDATE knowledge_doc SET class_id = 95 WHERE id BETWEEN 24 AND 33 AND class_id IS NULL")
    op.alter_column(
        "knowledge_doc", "class_id",
        existing_type=mysql.BIGINT(unsigned=True), nullable=False,
    )
