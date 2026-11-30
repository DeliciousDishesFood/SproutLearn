"""MCP 工具注册表与 JSON Schema（参数 additionalProperties=false）。"""

from __future__ import annotations

from typing import Any

TOOLS: dict[str, dict[str, Any]] = {
    "my_classes": {
        "description": (
            "列出当前 API Key 可访问的班级（class_id / 班级名 / 课程名 / 人数 / 是否可起草稿）。"
            "任何涉及班级的操作都先调用它拿真实 class_id，禁止使用示例值或猜测值。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    "study_overview": {
        "description": "班级学习概览（只读）",
        "inputSchema": {
            "type": "object",
            "properties": {"class_id": {"type": "integer"}},
            "additionalProperties": False,
        },
    },
    "wrong_questions": {
        "description": "班级错题摘要（只读）",
        "inputSchema": {
            "type": "object",
            "properties": {"class_id": {"type": "integer"}},
            "additionalProperties": False,
        },
    },
    "papers": {
        "description": "班级试卷列表（只读）",
        "inputSchema": {
            "type": "object",
            "properties": {"class_id": {"type": "integer"}},
            "additionalProperties": False,
        },
    },
    "scores": {
        "description": "班级成绩汇总（只读）",
        "inputSchema": {
            "type": "object",
            "properties": {"class_id": {"type": "integer"}},
            "additionalProperties": False,
        },
    },
    "knowledge_search": {
        "description": "知识库检索（只读，向量旁路）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "class_id": {"type": "integer"},
                "query": {"type": "string", "minLength": 1, "maxLength": 500},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 8},
                "score_threshold": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}


DRAFT_TOOLS = {
    "draft_import_questions": {
        "description": (
            "提议向班级导入题目（仅草稿，需教师确认）。MCP 不接收文件/附件："
            "请把题目按 JSON 数组内联传入 questions。"
        ),
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "required": ["class_id", "questions"],
            "properties": {
                "class_id": {"type": "integer"},
                "questions": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 50,
                    "items": {
                        "type": "object",
                        "required": ["type", "stem", "answer"],
                        "properties": {
                            "type": {
                                "type": "string",
                                "enum": ["single", "multiple", "judge", "blank"],
                                "description": "单选/多选/判断/填空",
                            },
                            "stem": {"type": "string", "description": "题干"},
                            "options": {
                                "type": "array",
                                "description": "选择题选项，如 [{\"key\":\"A\",\"text\":\"...\"}]",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "key": {"type": "string"},
                                        "text": {"type": "string"},
                                    },
                                },
                            },
                            "answer": {
                                "description": "单选传 \"A\"，多选传 [\"A\",\"C\"]，判断传 true/false，多空填空传 [\"空1\",\"空2\"]",
                            },
                            "score": {"type": "number", "minimum": 0, "maximum": 100, "default": 5},
                        },
                    },
                },
            },
            "additionalProperties": False,
        },
    },
    "draft_create_paper": {
        "description": (
            "提议组卷（仅草稿，需教师确认）。question_ids 必须是题库中已存在的题目 id："
            "先让教师确认 draft_import_questions 草稿，再用 papers/题库列表拿到 id。"
        ),
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "required": ["class_id", "title", "question_ids", "due_at"],
            "properties": {
                "class_id": {"type": "integer"},
                "title": {"type": "string"},
                "question_ids": {"type": "array", "items": {"type": "integer"}},
                "due_at": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    "draft_publish_paper": {
        "description": "提议发布试卷（仅草稿，需教师确认）",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "required": ["class_id", "paper_id"],
            "properties": {
                "class_id": {"type": "integer"},
                "paper_id": {"type": "integer"},
                "due_at": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
}
TOOLS.update(DRAFT_TOOLS)


TOOL_TITLES = {
    "my_classes": "可访问班级",
    "study_overview": "学习概览",
    "wrong_questions": "错题摘要",
    "papers": "作业列表",
    "scores": "成绩汇总",
    "knowledge_search": "知识库检索",
    "class_overview": "班级概览",
    "draft_import_questions": "导入题目（草稿）",
    "draft_create_paper": "组卷（草稿）",
    "draft_publish_paper": "发布试卷（草稿）",
}
for _name, _spec in TOOLS.items():
    _spec.setdefault("read_only", not _name.startswith("draft_"))
