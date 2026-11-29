"""M0 检索服务：唯一的 visible_scope 入口 + retrieve 旁路。"""

from __future__ import annotations

import logging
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

MAX_QUERY_CHARS = 500
logger = logging.getLogger(__name__)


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
    reason: str | None = None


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
    include_platform: bool = False,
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
    # 知识库文档是班级级资源；personal 层只用于工具的数据范围，不按 subject_id 过滤文档
    filters = {"class_id": class_id, "source_type": "knowledge_doc"}
    if not get_settings().vector_index_enabled:
        logger.info(f"assistant_retrieval reason=vector_disabled class_id={class_id}")
        return RetrievalResult(items=[], mode="disabled", degraded=False, original_len=original_len, reason="vector_disabled")
    try:
        hits = vector_service.search(
            text,
            filters,
            min(max(top_k, 1), 8),
            embedder=embedder,
            store=store,
            raise_on_error=True,
        )
        if include_platform:
            platform_hits = vector_service.search(
                text,
                {"scope": "platform", "source_type": "knowledge_doc"},
                min(max(top_k, 1), 8),
                embedder=embedder,
                store=store,
                raise_on_error=True,
            )
            seen = {hit.get("id") for hit in hits}
            hits.extend(hit for hit in platform_hits if hit.get("id") not in seen)
    except Exception as exc:  # noqa: BLE001 - 旁路必须可降级
        logger.warning(f"assistant_retrieval reason=vector_error class_id={class_id} err={type(exc).__name__}")
        hits = []
        degraded_reason = "vector_error"
    else:
        degraded_reason = None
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
        try:
            rows = (
                db.query(KnowledgeChunk)
                .filter(
                    KnowledgeChunk.class_id == class_id,
                    KnowledgeChunk.content.like(f"%{text}%"),
                )
                .limit(top_k)
                .all()
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"assistant_retrieval reason=keyword_error class_id={class_id} err={type(exc).__name__}")
            return RetrievalResult(items=[], mode="keyword", degraded=True, original_len=original_len, reason="keyword_error")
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
            reason=degraded_reason or "fallback",
        )
    return RetrievalResult(
        items=[],
        mode="vector",
        degraded=degraded_reason is not None,
        original_len=original_len,
        reason=degraded_reason,
    )
