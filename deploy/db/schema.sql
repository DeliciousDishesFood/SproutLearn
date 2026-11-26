-- =====================================================================
-- 青芽 SproutLearn · M1 数据库结构（MySQL 8.0）
-- 用法：mysql -u<user> -p <database> < deploy/db/schema.sql
-- 说明：仅建表；演示数据使用独立 seed_data.sql，不在此文件内置。
-- =====================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- 5.2 teacher
CREATE TABLE IF NOT EXISTS `teacher` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `account` VARCHAR(64) NOT NULL,
  `password_hash` VARCHAR(100) NOT NULL,
  `name` VARCHAR(50) NOT NULL,
  `email` VARCHAR(254) DEFAULT NULL,
  `email_verified` TINYINT NOT NULL DEFAULT 0,
  `email_verified_at` DATETIME DEFAULT NULL,
  `phone` VARCHAR(20) DEFAULT NULL,
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 正常 / 0 禁用',
  `auth_version` INT NOT NULL DEFAULT 1 COMMENT '会话版本',
  `must_change_password` TINYINT NOT NULL DEFAULT 0 COMMENT '1 强制改密',
  `last_login_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_teacher_account` (`account`),
  UNIQUE KEY `uk_teacher_email` (`email`),
  KEY `idx_teacher_phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教师';

-- 5.3 class
CREATE TABLE IF NOT EXISTS `class` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_code` VARCHAR(8) NOT NULL COMMENT '创建即生成，永不重置；实际长度 CLASS_CODE_LENGTH',
  `teacher_id` BIGINT UNSIGNED NOT NULL,
  `class_name` VARCHAR(80) NOT NULL,
  `course_name` VARCHAR(80) NOT NULL,
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 正常 / 0 归档',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_class_code` (`class_code`),
  KEY `idx_class_teacher` (`teacher_id`),
  CONSTRAINT `fk_class_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级';

-- M3.3 班级 QQ 机器人配置
CREATE TABLE IF NOT EXISTS `class_bot_config` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `app_id` VARCHAR(64) NOT NULL,
  `callback_url` VARCHAR(255) DEFAULT NULL,
  `enabled` TINYINT NOT NULL DEFAULT 0,
  `group_openid` VARCHAR(64) DEFAULT NULL,
  `teacher_openid` VARCHAR(64) DEFAULT NULL,
  `teacher_bound_at` DATETIME DEFAULT NULL,
  `binding_enabled` TINYINT NOT NULL DEFAULT 1,
  `notify_assignment` TINYINT NOT NULL DEFAULT 1,
  `notify_due_soon` TINYINT NOT NULL DEFAULT 1,
  `mention_missing` TINYINT NOT NULL DEFAULT 0,
  `allow_query_assignments` TINYINT NOT NULL DEFAULT 1,
  `allow_query_scores` TINYINT NOT NULL DEFAULT 0,
  `bot_chat_mode` VARCHAR(16) NOT NULL DEFAULT 'balanced',
  `bot_chat_enabled` TINYINT NOT NULL DEFAULT 1,
  `bot_chat_max_chars` INT NOT NULL DEFAULT 600,
  `last_check_at` DATETIME DEFAULT NULL,
  `last_check_status` VARCHAR(16) NOT NULL DEFAULT 'never',
  `created_by` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_bot_class` (`class_id`),
  CONSTRAINT `fk_bot_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级 QQ 机器人配置';

-- 5.4 class_invite
CREATE TABLE IF NOT EXISTS `class_invite` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `code` CHAR(6) NOT NULL COMMENT '大写字母+数字，排除 O/0/I/1',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 有效 / 0 已作废',
  `expires_at` DATETIME DEFAULT NULL COMMENT 'NULL=长期有效',
  `created_by` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_invite_code` (`code`),
  KEY `idx_invite_class` (`class_id`),
  KEY `idx_invite_class_status` (`class_id`, `status`),
  CONSTRAINT `fk_invite_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_invite_created_by` FOREIGN KEY (`created_by`) REFERENCES `teacher` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='邀请码';

-- 5.5 student
CREATE TABLE IF NOT EXISTS `student` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NULL,
  `student_no` VARCHAR(32) NULL,
  `name` VARCHAR(50) NOT NULL,
  `password_hash` VARCHAR(100) NOT NULL,
  `email` VARCHAR(254) DEFAULT NULL,
  `email_verified` TINYINT NOT NULL DEFAULT 0,
  `email_verified_at` DATETIME DEFAULT NULL,
  `login_alias` VARCHAR(64) DEFAULT NULL,
  `xp_total` INT UNSIGNED NOT NULL DEFAULT 0,
  `level` TINYINT UNSIGNED NOT NULL DEFAULT 1,
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 正常 / 0 禁用',
  `auth_version` INT NOT NULL DEFAULT 1 COMMENT '会话版本',
  `must_change_password` TINYINT NOT NULL DEFAULT 0 COMMENT '1 强制改密',
  `last_login_at` DATETIME DEFAULT NULL,
  `streak_days` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `last_login_date` DATE DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_class_student_no` (`class_id`, `student_no`),
  UNIQUE KEY `uk_student_email` (`email`),
  UNIQUE KEY `uk_student_login_alias` (`login_alias`),
  KEY `idx_student_class` (`class_id`),
  CONSTRAINT `fk_student_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生';

-- M-A 5.5.1 学生-班级入班关系
CREATE TABLE IF NOT EXISTS `class_enrollment` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `roster_no` VARCHAR(32) DEFAULT NULL,
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1=active, 0=inactive',
  `source` VARCHAR(16) NOT NULL DEFAULT 'migration',
  `joined_at` DATETIME NOT NULL,
  `left_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_enroll_student_class` (`student_id`, `class_id`),
  UNIQUE KEY `uk_enroll_class_roster` (`class_id`, `roster_no`),
  KEY `idx_enroll_student_status` (`student_id`, `status`),
  KEY `idx_enroll_class_status` (`class_id`, `status`),
  CONSTRAINT `fk_enroll_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_enroll_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生-班级入班关系';

-- M3.2 学生每日经验
CREATE TABLE IF NOT EXISTS `student_daily_xp` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `stat_date` DATE NOT NULL,
  `login_xp` INT NOT NULL DEFAULT 0,
  `practice_xp` INT NOT NULL DEFAULT 0,
  `streak_xp` INT NOT NULL DEFAULT 0,
  `submission_xp` INT NOT NULL DEFAULT 0,
  `total_xp` INT NOT NULL DEFAULT 0,
  `login_awarded` TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_daily_student_date` (`student_id`, `stat_date`),
  CONSTRAINT `fk_daily_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生每日经验';

-- M3.2 经验流水
CREATE TABLE IF NOT EXISTS `xp_ledger` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `source` VARCHAR(16) NOT NULL,
  `ref_type` VARCHAR(16) NOT NULL,
  `ref_id` BIGINT UNSIGNED NOT NULL,
  `xp` INT NOT NULL DEFAULT 0,
  `note` VARCHAR(100) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ledger_student_source_ref` (`student_id`, `source`, `ref_id`),
  KEY `idx_ledger_student_created` (`student_id`, `created_at`),
  CONSTRAINT `fk_ledger_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='经验流水';

-- M3.2 班级经验开关
CREATE TABLE IF NOT EXISTS `class_xp_switch` (
  `class_id` BIGINT UNSIGNED NOT NULL,
  `code` VARCHAR(32) NOT NULL,
  `enabled` TINYINT NOT NULL DEFAULT 1,
  PRIMARY KEY (`class_id`, `code`),
  CONSTRAINT `fk_xp_switch_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级经验开关';

-- 5.6 qq_binding：两个生成列实现条件唯一（status=0 时为 NULL）
-- 契约要求 STORED；MySQL 8.0 不允许 STORED 生成列引用被外键约束的列
-- （CREATE TABLE 报 ERROR 1215），为同时保留 student_id 外键与条件唯一，
-- 这里按最小技术偏差使用 VIRTUAL（唯一性与 NULL 语义等价）。契约异议见 handoff。
CREATE TABLE IF NOT EXISTS `qq_binding` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NULL,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `qq_openid` VARCHAR(64) NOT NULL,
  `active_student_id` BIGINT UNSIGNED GENERATED ALWAYS AS (IF(`status` = 1, `student_id`, NULL)) VIRTUAL,
  `active_qq_openid` VARCHAR(64) GENERATED ALWAYS AS (IF(`status` = 1, `qq_openid`, NULL)) VIRTUAL,
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 有效 / 0 已解绑（保留审计）',
  `bound_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_binding_student_active` (`active_student_id`),
  UNIQUE KEY `uk_binding_openid_active` (`active_qq_openid`),
  KEY `idx_binding_status` (`status`),
  CONSTRAINT `fk_binding_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_binding_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='QQ 绑定';

-- 5.7 xp_config
CREATE TABLE IF NOT EXISTS `xp_config` (
  `code` VARCHAR(32) NOT NULL,
  `name` VARCHAR(50) NOT NULL,
  `base_xp` INT NOT NULL DEFAULT 0,
  `enabled` TINYINT NOT NULL DEFAULT 1,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='行为经验配置';

-- 5.8 difficulty_factor
CREATE TABLE IF NOT EXISTS `difficulty_factor` (
  `code` VARCHAR(16) NOT NULL,
  `name` VARCHAR(16) NOT NULL,
  `factor` INT NOT NULL DEFAULT 1,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='难度系数';

-- 5.9 login_streak_rule
CREATE TABLE IF NOT EXISTS `login_streak_rule` (
  `streak_day` TINYINT UNSIGNED NOT NULL,
  `xp` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`streak_day`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='连续登录规则';

-- 5.10 xp_limit_config
CREATE TABLE IF NOT EXISTS `xp_limit_config` (
  `code` VARCHAR(32) NOT NULL,
  `value` INT NOT NULL DEFAULT 0,
  `unit` VARCHAR(16) NOT NULL,
  `remark` VARCHAR(100) DEFAULT NULL,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='防刷与封顶配置';

-- 5.11 level_def
CREATE TABLE IF NOT EXISTS `level_def` (
  `level` TINYINT UNSIGNED NOT NULL,
  `title` VARCHAR(20) NOT NULL,
  `min_xp` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='等级头衔';

-- 5.12 grading_config
CREATE TABLE IF NOT EXISTS `grading_config` (
  `code` VARCHAR(32) NOT NULL,
  `value` VARCHAR(64) NOT NULL,
  `remark` VARCHAR(100) DEFAULT NULL,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='判分配置（M2 使用）';

-- 5.13 knowledge_doc
CREATE TABLE IF NOT EXISTS `knowledge_doc` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `course_name` VARCHAR(80) NOT NULL,
  `title` VARCHAR(200) NOT NULL,
  `file_name` VARCHAR(255) NOT NULL,
  `file_ext` VARCHAR(10) NOT NULL,
  `file_size` BIGINT UNSIGNED NOT NULL,
  `file_path` VARCHAR(500) NOT NULL COMMENT '相对 UPLOAD_DIR，禁止绝对路径',
  `file_hash` CHAR(64) NOT NULL,
  `status` TINYINT NOT NULL DEFAULT 0 COMMENT '0 待处理 / 1 解析中 / 2 成功 / 3 失败',
  `error_code` VARCHAR(32) DEFAULT NULL,
  `error_message` VARCHAR(500) DEFAULT NULL,
  `page_count` INT UNSIGNED DEFAULT NULL,
  `chunk_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `created_by` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_doc_class_hash` (`class_id`, `file_hash`),
  KEY `idx_doc_class_status` (`class_id`, `status`),
  CONSTRAINT `fk_doc_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_doc_created_by` FOREIGN KEY (`created_by`) REFERENCES `teacher` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='课程文档';

-- 5.14 knowledge_chunk
CREATE TABLE IF NOT EXISTS `knowledge_chunk` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `doc_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `doc_name` VARCHAR(200) NOT NULL COMMENT '文档名冗余快照',
  `chunk_index` INT UNSIGNED NOT NULL COMMENT '文档内序号，从 0 开始',
  `content` MEDIUMTEXT NOT NULL,
  `char_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `chapter_title` VARCHAR(200) DEFAULT NULL,
  `page_no` INT UNSIGNED DEFAULT NULL,
  `vector_id` VARCHAR(64) DEFAULT NULL COMMENT 'Qdrant point id；M1 为空',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_chunk_doc_index` (`doc_id`, `chunk_index`),
  KEY `idx_chunk_doc` (`doc_id`),
  KEY `idx_chunk_class` (`class_id`),
  CONSTRAINT `fk_chunk_doc` FOREIGN KEY (`doc_id`) REFERENCES `knowledge_doc` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='文档切片';

-- 5.15 grading_result（M2A；M2B 补 class/student 外键）
CREATE TABLE IF NOT EXISTS `grading_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `question_ref` VARCHAR(128) NOT NULL,
  `engine` VARCHAR(16) NOT NULL,
  `score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `full_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `correct` TINYINT NOT NULL DEFAULT 0,
  `confidence` DECIMAL(4,3) NOT NULL DEFAULT 0.000,
  `needs_review` TINYINT NOT NULL DEFAULT 0,
  `detail_json` JSON NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_grading_result_class_student` (`class_id`, `student_id`),
  KEY `idx_grading_result_class_created` (`class_id`, `created_at`),
  CONSTRAINT `fk_grading_result_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_grading_result_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='判分结果（M2A）';

-- M3.1 question_bank
CREATE TABLE IF NOT EXISTS `question_bank` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `name` VARCHAR(60) NOT NULL,
  `description` VARCHAR(200) DEFAULT NULL,
  `created_by` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `deleted_at` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_bank_class_name` (`class_id`, `name`),
  KEY `idx_bank_class_deleted` (`class_id`, `deleted_at`),
  CONSTRAINT `fk_bank_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='题库分类';

-- M2B 6.1 question（M3.1 增加 bank_id）
CREATE TABLE IF NOT EXISTS `question` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `bank_id` BIGINT UNSIGNED NOT NULL,
  `type` VARCHAR(16) NOT NULL,
  `stem` TEXT NOT NULL,
  `options_json` JSON DEFAULT NULL,
  `answer_json` JSON NOT NULL,
  `analysis` TEXT DEFAULT NULL,
  `knowledge_tag` VARCHAR(50) NOT NULL DEFAULT '未分类',
  `difficulty` VARCHAR(16) NOT NULL DEFAULT 'medium',
  `status` VARCHAR(16) NOT NULL DEFAULT 'draft',
  `created_by` BIGINT UNSIGNED NOT NULL,
  `deleted_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_question_class_status_deleted` (`class_id`, `status`, `deleted_at`),
  KEY `idx_question_class_tag` (`class_id`, `knowledge_tag`),
  KEY `idx_question_bank_status_deleted` (`bank_id`, `status`, `deleted_at`),
  CONSTRAINT `fk_question_bank` FOREIGN KEY (`bank_id`) REFERENCES `question_bank` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='题库题目';

-- M2B 6.2 paper
CREATE TABLE IF NOT EXISTS `paper` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `title` VARCHAR(200) NOT NULL,
  `mode` VARCHAR(16) NOT NULL,
  `kind` VARCHAR(16) NOT NULL DEFAULT 'practice',
  `blank_mode` VARCHAR(8) NOT NULL DEFAULT 'smart',
  `duration_minutes` INT NOT NULL DEFAULT 0,
  `shuffle` TINYINT NOT NULL DEFAULT 0,
  `question_count` INT NOT NULL DEFAULT 0,
  `total_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `status` VARCHAR(16) NOT NULL DEFAULT 'draft',
  `created_by` BIGINT UNSIGNED NOT NULL,
  `published_at` DATETIME DEFAULT NULL,
  `due_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_paper_class_status` (`class_id`, `status`),
  CONSTRAINT `fk_paper_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='试卷';

-- M3.4 通知中心
CREATE TABLE IF NOT EXISTS `notification` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `recipient_role` VARCHAR(8) NOT NULL,
  `recipient_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `type` VARCHAR(32) NOT NULL,
  `title` VARCHAR(120) NOT NULL,
  `body` VARCHAR(500) NOT NULL,
  `target_path` VARCHAR(255) DEFAULT NULL,
  `payload_json` JSON DEFAULT NULL,
  `is_read` TINYINT NOT NULL DEFAULT 0,
  `read_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_notification_recipient` (`recipient_role`, `recipient_id`, `is_read`, `created_at`),
  KEY `idx_notification_class_type` (`class_id`, `type`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通知中心';

-- M3.4 机器人通知幂等
CREATE TABLE IF NOT EXISTS `bot_notice` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `paper_id` BIGINT UNSIGNED NOT NULL,
  `kind` VARCHAR(32) NOT NULL,
  `sent_at` DATETIME DEFAULT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'pending',
  `message_id` VARCHAR(64) DEFAULT NULL,
  `reason` VARCHAR(32) DEFAULT NULL,
  `error_code` VARCHAR(32) DEFAULT NULL,
  `error_message` VARCHAR(255) DEFAULT NULL,
  `attempt_count` INT NOT NULL DEFAULT 0,
  `last_attempt_at` DATETIME DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_bot_notice_paper_kind` (`paper_id`, `kind`),
  KEY `idx_bot_notice_class` (`class_id`, `kind`),
  CONSTRAINT `fk_bot_notice_class` FOREIGN KEY (`class_id`) REFERENCES `class` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_bot_notice_paper` FOREIGN KEY (`paper_id`) REFERENCES `paper` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='机器人通知幂等';

-- M2B 6.3 paper_question
CREATE TABLE IF NOT EXISTS `paper_question` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `paper_id` BIGINT UNSIGNED NOT NULL,
  `question_id` BIGINT UNSIGNED NOT NULL,
  `seq` INT NOT NULL,
  `score` DECIMAL(8,2) NOT NULL DEFAULT 1.00,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_paper_question_seq` (`paper_id`, `seq`),
  UNIQUE KEY `uk_paper_question_question` (`paper_id`, `question_id`),
  KEY `idx_paper_question_question` (`question_id`),
  CONSTRAINT `fk_paper_question_paper` FOREIGN KEY (`paper_id`) REFERENCES `paper` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='试卷题目关联';

-- M2B 6.4 attempt
CREATE TABLE IF NOT EXISTS `attempt` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `paper_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED NOT NULL,
  `student_id` BIGINT UNSIGNED NOT NULL,
  `started_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `deadline_at` DATETIME DEFAULT NULL,
  `submitted_at` DATETIME DEFAULT NULL,
  `status` VARCHAR(16) NOT NULL DEFAULT 'doing',
  `total_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `full_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_attempt_paper_student` (`paper_id`, `student_id`),
  KEY `idx_attempt_class_student` (`class_id`, `student_id`),
  CONSTRAINT `fk_attempt_paper` FOREIGN KEY (`paper_id`) REFERENCES `paper` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生作答';

-- M2B 6.5 answer_record
CREATE TABLE IF NOT EXISTS `answer_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `attempt_id` BIGINT UNSIGNED NOT NULL,
  `question_id` BIGINT UNSIGNED NOT NULL,
  `raw_answer_json` JSON DEFAULT NULL,
  `score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `is_correct` TINYINT NOT NULL DEFAULT 0,
  `engine` VARCHAR(16) NOT NULL,
  `confidence` DECIMAL(4,3) NOT NULL DEFAULT 0.000,
  `needs_review` TINYINT NOT NULL DEFAULT 0,
  `detail_json` JSON NOT NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_answer_attempt_question` (`attempt_id`, `question_id`),
  CONSTRAINT `fk_answer_record_attempt` FOREIGN KEY (`attempt_id`) REFERENCES `attempt` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='逐题作答与判分';

-- M2B 6.6 review
CREATE TABLE IF NOT EXISTS `review` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `attempt_id` BIGINT UNSIGNED NOT NULL,
  `answer_record_id` BIGINT UNSIGNED NOT NULL,
  `teacher_id` BIGINT UNSIGNED NOT NULL,
  `old_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `new_score` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
  `comment` VARCHAR(500) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='教师复核留痕';


-- v1.4 最小账号/班级操作记录（不含密码/hash/token）
CREATE TABLE IF NOT EXISTS `account_audit_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `actor_role` VARCHAR(8) NOT NULL,
  `actor_id` BIGINT UNSIGNED NOT NULL,
  `target_role` VARCHAR(8) NOT NULL,
  `target_id` BIGINT UNSIGNED NOT NULL,
  `class_id` BIGINT UNSIGNED DEFAULT NULL,
  `action` VARCHAR(32) NOT NULL,
  `result` VARCHAR(16) NOT NULL,
  `request_id` VARCHAR(64) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_actor` (`actor_role`, `actor_id`, `created_at`),
  KEY `idx_audit_target` (`target_role`, `target_id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='账号班级操作记录';

SET FOREIGN_KEY_CHECKS = 1;
