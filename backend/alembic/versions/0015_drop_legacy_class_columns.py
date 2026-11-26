"""M-A 迁移 0015：删除 student/qq_binding 旧 class_id 列（未解锁，禁止执行）。

执行前置（任一未满足不得执行）：
1. 第 0 段 5 项补测通过；
2. handler.py 的 binding.class_id 引用为 0；
3. 全量 pytest ≥163、ruff 全绿；
4. AC-MA-42 跨班数据验证通过；
5. 开发库全量备份；
6. MySQL 8.0 副本执行全流程 + downgrade 对称重建；
7. 群作业/群成绩/私聊作业/私聊成绩四条链路实跑通过。
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015_drop_legacy_class_columns"
down_revision = "0014_account_email_enrollment"
branch_labels = None
depends_on = None


def _is_mysql() -> bool:
    return op.get_bind().dialect.name == "mysql"


def upgrade() -> None:
    if _is_mysql():
        op.execute("ALTER TABLE `student` DROP FOREIGN KEY `fk_student_class`")
        op.execute("ALTER TABLE `student` DROP INDEX `uk_class_student_no`")
        op.execute("ALTER TABLE `student` DROP INDEX `idx_student_class`")
        op.execute("ALTER TABLE `student` DROP COLUMN `class_id`")
        op.execute("ALTER TABLE `qq_binding` DROP FOREIGN KEY `fk_binding_class`")
        op.execute("ALTER TABLE `qq_binding` DROP COLUMN `class_id`")
        op.execute("ALTER TABLE `student` MODIFY `email` VARCHAR(254) NOT NULL")
        op.execute("ALTER TABLE `teacher` MODIFY `email` VARCHAR(254) NOT NULL")
    else:
        with op.batch_alter_table("student") as batch:
            batch.drop_constraint("fk_student_class", type_="foreignkey")
            batch.drop_index("uk_class_student_no")
            batch.drop_index("idx_student_class")
            batch.drop_column("class_id")
        with op.batch_alter_table("qq_binding") as batch:
            batch.drop_constraint("fk_binding_class", type_="foreignkey")
            batch.drop_column("class_id")
        with op.batch_alter_table("student") as batch:
            batch.alter_column("email", existing_type=sa.String(254), nullable=False)
        with op.batch_alter_table("teacher") as batch:
            batch.alter_column("email", existing_type=sa.String(254), nullable=False)


def downgrade() -> None:
    if _is_mysql():
        op.execute("ALTER TABLE `student` ADD COLUMN `class_id` BIGINT UNSIGNED NULL")
        op.execute("ALTER TABLE `student` ADD INDEX `idx_student_class` (`class_id`)")
        op.execute(
            "ALTER TABLE `student` ADD CONSTRAINT `fk_student_class` "
            "FOREIGN KEY (`class_id`) REFERENCES `class`(`id`) ON DELETE CASCADE"
        )
        op.execute("ALTER TABLE `qq_binding` ADD COLUMN `class_id` BIGINT UNSIGNED NULL")
        op.execute(
            "ALTER TABLE `qq_binding` ADD CONSTRAINT `fk_binding_class` "
            "FOREIGN KEY (`class_id`) REFERENCES `class`(`id`) ON DELETE CASCADE"
        )
        op.execute("ALTER TABLE `student` ADD UNIQUE KEY `uk_class_student_no` (`class_id`, `student_no`)")
        op.execute("ALTER TABLE `student` MODIFY `email` VARCHAR(254) NULL")
        op.execute("ALTER TABLE `teacher` MODIFY `email` VARCHAR(254) NULL")
    else:
        with op.batch_alter_table("student") as batch:
            batch.add_column(sa.Column("class_id", sa.BigInteger(), nullable=True))
        op.create_index("idx_student_class", "student", ["class_id"])
        with op.batch_alter_table("student") as batch:
            batch.create_foreign_key(
                "fk_student_class", "class", ["class_id"], ["id"], ondelete="CASCADE"
            )
            batch.create_unique_constraint(
                "uk_class_student_no", ["class_id", "student_no"]
            )
        with op.batch_alter_table("qq_binding") as batch:
            batch.add_column(sa.Column("class_id", sa.BigInteger(), nullable=True))
            batch.create_foreign_key(
                "fk_binding_class", "class", ["class_id"], ["id"], ondelete="CASCADE"
            )
        with op.batch_alter_table("student") as batch:
            batch.alter_column("email", existing_type=sa.String(254), nullable=True)
        with op.batch_alter_table("teacher") as batch:
            batch.alter_column("email", existing_type=sa.String(254), nullable=True)
