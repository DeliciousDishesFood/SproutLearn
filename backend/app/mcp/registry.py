"""MCP 工具注册表与 JSON Schema（参数 additionalProperties=false）。"""

from __future__ import annotations

from typing import Any

TOOLS: dict[str, dict[str, Any]] = {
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
        "description": "提议向班级导入题目（仅草稿，需教师确认）",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "required": ["class_id", "questions"],
            "properties": {
                "class_id": {"type": "integer"},
                "questions": {"type": "array", "minItems": 1, "maxItems": 50},
            },
            "additionalProperties": False,
        },
    },
    "draft_create_paper": {
        "description": "提议组卷（仅草稿，需教师确认）",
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
