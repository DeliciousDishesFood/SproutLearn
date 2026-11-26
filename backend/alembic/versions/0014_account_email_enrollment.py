"""M-A 迁移 0014：账号邮箱、入班关系与 QQ 绑定去班级化。

严格按 PRD §3.1.2 的 11 步顺序执行；MySQL DDL 语句级原子，不使用单事务回滚。
第 11 步为运维补录审计，不在迁移内伪造业务主体。
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014_account_email_enrollment"
down_revision = "0013_announcement_notice"
branch_labels = None
depends_on = None

STUDENT_EMAIL_COLUMNS = (
    "email",
    "email_verified",
    "email_verified_at",
    "login_alias",
)


def _is_mysql() -> bool:
    return op.get_bind().dialect.name == "mysql"


def _create_enrollment_mysql() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS `class_enrollment` (
          `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
          `student_id` BIGINT UNSIGNED NOT NULL,
          `class_id` BIGINT UNSIGNED NOT NULL,
          `roster_no` VARCHAR(32) NULL,
          `status` TINYINT NOT NULL DEFAULT 1,
          `source` VARCHAR(16) NOT NULL DEFAULT 'migration',
          `joined_at` DATETIME NOT NULL,
          `left_at` DATETIME NULL,
          `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
          `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          PRIMARY KEY (`id`),
          UNIQUE KEY `uk_enroll_student_class` (`student_id`, `class_id`),
          UNIQUE KEY `uk_enroll_class_roster` (`class_id`, `roster_no`),
          KEY `idx_enroll_student_status` (`student_id`, `status`),
          KEY `idx_enroll_class_status` (`class_id`, `status`),
          CONSTRAINT `fk_enroll_student` FOREIGN KEY (`student_id`)
            REFERENCES `student` (`id`) ON DELETE CASCADE,
          CONSTRAINT `fk_enroll_class` FOREIGN KEY (`class_id`)
            REFERENCES `class` (`id`) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
        COMMENT='学生-班级入班关系'
        """
    )


def _create_enrollment_sqlite() -> None:
    op.create_table(
        "class_enrollment",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("class_id", sa.BigInteger(), nullable=False),
        sa.Column("roster_no", sa.String(32), nullable=True),
        sa.Column("status", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("source", sa.String(16), nullable=False, server_default="migration"),
        sa.Column("joined_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("left_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["student.id"], name="fk_enroll_student", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["class_id"], ["class.id"], name="fk_enroll_class", ondelete="CASCADE"),
        sa.UniqueConstraint("student_id", "class_id", name="uk_enroll_student_class"),
        sa.UniqueConstraint("class_id", "roster_no", name="uk_enroll_class_roster"),
    )
    op.create_index("idx_enroll_student_status", "class_enrollment", ["student_id", "status"])
    op.create_index("idx_enroll_class_status", "class_enrollment", ["class_id", "status"])


def upgrade() -> None:
    if _is_mysql():
        # 1. student 四列
        op.execute(
            "ALTER TABLE `student` "
            "ADD COLUMN `email` VARCHAR(254) NULL, "
            "ADD COLUMN `email_verified` TINYINT NOT NULL DEFAULT 0, "
            "ADD COLUMN `email_verified_at` DATETIME NULL, "
            "ADD COLUMN `login_alias` VARCHAR(64) NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 2. student 唯一键
        op.execute(
            "ALTER TABLE `student` "
            "ADD UNIQUE KEY `uk_student_email` (`email`), "
            "ADD UNIQUE KEY `uk_student_login_alias` (`login_alias`), "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 3. student_no 可空
        op.execute(
            "ALTER TABLE `student` MODIFY `student_no` VARCHAR(32) NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 4. class_id 可空（保留 FK，0015 才删除）
        op.execute(
            "ALTER TABLE `student` MODIFY `class_id` BIGINT UNSIGNED NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 5. teacher 两列
        op.execute(
            "ALTER TABLE `teacher` "
            "ADD COLUMN `email_verified` TINYINT NOT NULL DEFAULT 0, "
            "ADD COLUMN `email_verified_at` DATETIME NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 6. teacher.email 120 -> 254
        op.execute(
            "ALTER TABLE `teacher` MODIFY `email` VARCHAR(254) NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 7. 唯一键替换普通索引
        op.execute(
            "ALTER TABLE `teacher` DROP INDEX `idx_teacher_email`, "
            "ADD UNIQUE KEY `uk_teacher_email` (`email`), "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
        # 8. class_enrollment 建表
        _create_enrollment_mysql()
    else:
        # SQLite 本地迁移分支：等价结构，逐列 batch 重建
        for column in (
            sa.Column("email", sa.String(254), nullable=True),
            sa.Column("email_verified", sa.SmallInteger(), nullable=False, server_default="0"),
            sa.Column("email_verified_at", sa.DateTime(), nullable=True),
            sa.Column("login_alias", sa.String(64), nullable=True),
        ):
            op.add_column("student", column)
        op.create_index("uk_student_email", "student", ["email"], unique=True)
        op.create_index("uk_student_login_alias", "student", ["login_alias"], unique=True)
        with op.batch_alter_table("student") as batch:
            batch.alter_column("student_no", existing_type=sa.String(32), nullable=True)
            batch.alter_column("class_id", existing_type=sa.BigInteger(), nullable=True)
        op.add_column(
            "teacher",
            sa.Column("email_verified", sa.SmallInteger(), nullable=False, server_default="0"),
        )
        op.add_column("teacher", sa.Column("email_verified_at", sa.DateTime(), nullable=True))
        with op.batch_alter_table("teacher") as batch:
            batch.alter_column("email", existing_type=sa.String(120), type_=sa.String(254), nullable=True)
        op.drop_index("idx_teacher_email", table_name="teacher")
        op.create_index("uk_teacher_email", "teacher", ["email"], unique=True)
        _create_enrollment_sqlite()

    # 9. 存量回填（幂等）
    op.execute(
        """
        INSERT INTO `class_enrollment`
          (`student_id`, `class_id`, `roster_no`, `status`, `source`,
           `joined_at`, `created_at`, `updated_at`)
        SELECT s.`id`, s.`class_id`, s.`student_no`,
               CASE WHEN s.`status` = 1 THEN 1 ELSE 0 END,
               'migration', s.`created_at`, s.`created_at`, s.`created_at`
        FROM `student` s
        WHERE s.`class_id` IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM `class_enrollment` e
            WHERE e.`student_id` = s.`id` AND e.`class_id` = s.`class_id`
          )
        """
    )

    # 10. qq_binding 去班级化：先只放宽可空
    if _is_mysql():
        op.execute(
            "ALTER TABLE `qq_binding` MODIFY `class_id` BIGINT UNSIGNED NULL, "
            "ALGORITHM=INPLACE, LOCK=NONE"
        )
    else:
        with op.batch_alter_table("qq_binding") as batch:
            batch.alter_column("class_id", existing_type=sa.BigInteger(), nullable=True)

    # 11. 运维补录审计（不自动写入伪造主体）：
    # INSERT INTO account_audit_log(actor_role, actor_id, target_role, target_id,
    #   class_id, action, result, request_id) VALUES
    #   ('system', 0, 'schema', 14, NULL, 'schema_migration', 'success',
    #    'manual:<执行人>-<YYYYMMDDHHmm>');


def downgrade() -> None:
    multi = op.get_bind().execute(
        sa.text(
            "SELECT student_id FROM `class_enrollment` "
            "WHERE status = 1 GROUP BY student_id HAVING COUNT(*) > 1"
        )
    ).fetchall()
    if multi:
        raise RuntimeError(
            "0014 downgrade 拒绝无损回退多班学生；请先导出/人工指定唯一班级"
        )
    if _is_mysql():
        op.execute(
            "UPDATE `qq_binding` SET `class_id` = ("
            "SELECT e.`class_id` FROM `class_enrollment` e "
            "WHERE e.`student_id` = `qq_binding`.`student_id` AND e.`status` = 1 LIMIT 1)"
        )
        op.execute("ALTER TABLE `qq_binding` MODIFY `class_id` BIGINT UNSIGNED NOT NULL")
        op.execute(
            "UPDATE `student` SET `class_id` = ("
            "SELECT e.`class_id` FROM `class_enrollment` e "
            "WHERE e.`student_id` = `student`.`id` AND e.`status` = 1 LIMIT 1)"
        )
        op.execute(
            "UPDATE `student` SET `student_no` = COALESCE(`student_no`, CONCAT('S', `id`))"
        )
        op.execute("ALTER TABLE `student` MODIFY `class_id` BIGINT UNSIGNED NOT NULL")
        op.execute("ALTER TABLE `student` MODIFY `student_no` VARCHAR(32) NOT NULL")
        op.execute("ALTER TABLE `student` DROP INDEX `uk_student_login_alias`")
        op.execute("ALTER TABLE `student` DROP INDEX `uk_student_email`")
        op.execute(
            "ALTER TABLE `student` DROP COLUMN `login_alias`, "
            "DROP COLUMN `email_verified_at`, "
            "DROP COLUMN `email_verified`, "
            "DROP COLUMN `email`"
        )
        op.execute(
            "ALTER TABLE `teacher` DROP INDEX `uk_teacher_email`, "
            "ADD INDEX `idx_teacher_email` (`email`)"
        )
        op.execute("ALTER TABLE `teacher` MODIFY `email` VARCHAR(120) NULL")
        op.execute(
            "ALTER TABLE `teacher` DROP COLUMN `email_verified_at`, "
            "DROP COLUMN `email_verified`"
        )
    else:
        with op.batch_alter_table("qq_binding") as batch:
            batch.alter_column("class_id", existing_type=sa.BigInteger(), nullable=False)
        with op.batch_alter_table("student") as batch:
            batch.alter_column("class_id", existing_type=sa.BigInteger(), nullable=False)
            batch.alter_column("student_no", existing_type=sa.String(32), nullable=False)
        op.drop_index("uk_student_login_alias", table_name="student")
        op.drop_index("uk_student_email", table_name="student")
        for column in reversed(STUDENT_EMAIL_COLUMNS):
            op.drop_column("student", column)
        op.drop_index("uk_teacher_email", table_name="teacher")
        op.create_index("idx_teacher_email", "teacher", ["email"], unique=False)
        with op.batch_alter_table("teacher") as batch:
            batch.alter_column("email", existing_type=sa.String(254), type_=sa.String(120), nullable=True)
        op.drop_column("teacher", "email_verified_at")
        op.drop_column("teacher", "email_verified")
    op.execute("DROP TABLE IF EXISTS `class_enrollment`")
