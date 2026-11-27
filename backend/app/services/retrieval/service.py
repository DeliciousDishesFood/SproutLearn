"""M0 检索服务：唯一的 visible_scope 入口 + retrieve 旁路。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.knowledge_chunk import KnowledgeChunk
from app.services import vector_service
from app.services.llm.embedding import EmbeddingClient
from app.services.llm.errors import LLMError

MAX_QUERY_CHARS = 500


class ScopeError(Exception):
    """scope 不足/不唯一；上层 MCP 映射 43006。"""

    code = 43006

    def __init__(self, message: str = "scope 不足") -> None:
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class SubjectScope:
    role: str
    subject_id: int
    class_ids: tuple[int, ...]
    layer: str = "management"


@dataclass
class RetrievalResult:
    items: list[dict[str, Any]] = field(default_factory=list)
    mode: str = "vector"
    degraded: bool = False
    original_len: int | None = None


def visible_scope(
    db: Session,
    current: CurrentUser,
    *,
    requested_class_id: int | None = None,
    allowed_class_ids: tuple[int, ...] | None = None,
) -> SubjectScope:
    """唯一 scope 计算入口。班级来源：教师自有班/学生 active enrollment。"""
    if current.role == "student":
        rows = (
            db.query(ClassEnrollment.class_id)
            .filter(
                ClassEnrollment.student_id == current.user_id,
                ClassEnrollment.status == 1,
            )
            .all()
        )
        class_ids = tuple(sorted({int(row[0]) for row in rows}))
        if requested_class_id is not None:
            if requested_class_id not in class_ids:
                raise ScopeError("班级不在个人 scope")
            class_ids = (requested_class_id,)
        return SubjectScope(
            role="student",
            subject_id=current.user_id,
            class_ids=class_ids,
            layer="personal",
        )

    class_ids = tuple(int(item) for item in (allowed_class_ids or ()))
    if not class_ids:
        rows = (
            db.query(Class.id)
            .filter(Class.teacher_id == current.user_id, Class.status == 1)
            .all()
        )
        class_ids = tuple(sorted({int(row[0]) for row in rows}))
    if requested_class_id is not None:
        if requested_class_id not in class_ids:
            raise ScopeError("班级不在管理 scope")
        class_ids = (requested_class_id,)
    return SubjectScope(
        role="teacher",
        subject_id=current.user_id,
        class_ids=class_ids,
        layer="management",
    )


def retrieve(
    query: str,
    subject_scope: SubjectScope,
    top_k: int = 5,
    score_threshold: float = 0.35,
    *,
    db: Session | None = None,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
) -> RetrievalResult:
    """检索旁路；不接用户路由，不替换 MySQL/QQ 行为。"""
    if not subject_scope.class_ids or len(subject_scope.class_ids) != 1:
        raise ScopeError("检索必须恰好一个 class_id")
    if not query or not query.strip():
        raise ScopeError("query 为空")
    original_len = len(query)
    text = query.strip()[:MAX_QUERY_CHARS]
    class_id = subject_scope.class_ids[0]
    filters = {"class_id": class_id, "source_type": "knowledge_doc"}
    if subject_scope.layer == "personal":
        filters["subject_id"] = subject_scope.subject_id
    try:
        hits = vector_service.search(
            text,
            filters,
            min(max(top_k, 1), 8),
            embedder=embedder,
            store=store,
        )
    except (LLMError, Exception):  # noqa: BLE001 - 旁路必须可降级
        hits = []
    items = [
        {
            "knowledge_id": hit.get("payload", {}).get("knowledge_id"),
            "doc_id": hit.get("payload", {}).get("doc_id"),
            "class_id": hit.get("payload", {}).get("class_id"),
            "score": float(hit.get("score", 0)),
        }
        for hit in hits
        if float(hit.get("score", 0)) >= score_threshold
    ]
    if items:
        return RetrievalResult(items=items, mode="vector", degraded=False, original_len=original_len)

    # DQ-08：空向量默认不回关键词；配置开启才回退
    if db is not None and get_settings().retrieval_empty_fallback:
        rows = (
            db.query(KnowledgeChunk)
            .filter(
                KnowledgeChunk.class_id == class_id,
                KnowledgeChunk.content.like(f"%{text}%"),
            )
            .limit(top_k)
            .all()
        )
        fallback = [
            {
                "knowledge_id": row.id,
                "doc_id": row.doc_id,
                "class_id": row.class_id,
                "score": 0.0,
            }
            for row in rows
        ]
        return RetrievalResult(
            items=fallback,
            mode="keyword",
            degraded=True,
            original_len=original_len,
        )
    return RetrievalResult(items=[], mode="vector", degraded=False, original_len=original_len)
