"""MCP 5 个只读工具（M0）：复用 service 层，不写业务表。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.answer_record import AnswerRecord
from app.models.attempt import Attempt
from app.models.class_enrollment import ClassEnrollment
from app.models.paper import Paper
from app.models.question import Question
from app.services.retrieval.service import RetrievalResult, SubjectScope, retrieve
from app.utils.time import iso_utc


def _excerpt(text: str, limit: int) -> str:
    return text[:limit]


def study_overview(db: Session, scope: SubjectScope, class_id: int) -> dict[str, Any]:
    active = (
        db.query(func.count(func.distinct(ClassEnrollment.student_id)))
        .filter(ClassEnrollment.class_id == class_id, ClassEnrollment.status == 1)
        .scalar()
        or 0
    )
    papers = db.query(func.count(Paper.id)).filter(Paper.class_id == class_id).scalar() or 0
    attempts = (
        db.query(func.count(Attempt.id)).filter(Attempt.class_id == class_id).scalar() or 0
    )
    return {"class_id": class_id, "active_students": int(active), "papers": int(papers), "attempts": int(attempts)}


def wrong_questions(db: Session, scope: SubjectScope, class_id: int) -> dict[str, Any]:
    rows = (
        db.query(Question.id, Question.stem)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .join(Attempt, Attempt.id == AnswerRecord.attempt_id)
        .filter(
            Attempt.class_id == class_id,
            AnswerRecord.is_correct == 0,
        )
        .order_by(AnswerRecord.id.desc())
        .limit(20)
        .all()
    )
    return {
        "class_id": class_id,
        "items": [{"question_id": qid, "stem_excerpt": _excerpt(stem or "", 120)} for qid, stem in rows],
    }


def papers(db: Session, scope: SubjectScope, class_id: int) -> dict[str, Any]:
    rows = (
        db.query(Paper)
        .filter(Paper.class_id == class_id)
        .order_by(Paper.created_at.desc(), Paper.id.desc())
        .limit(20)
        .all()
    )
    return {
        "class_id": class_id,
        "items": [
            {
                "paper_id": row.id,
                "title": row.title[:120],
                "status": row.status,
                "due_at_utc": iso_utc(row.due_at),
            }
            for row in rows
        ],
    }


def scores(db: Session, scope: SubjectScope, class_id: int) -> dict[str, Any]:
    rows = (
        db.query(
            func.count(Attempt.id),
            func.avg(Attempt.total_score / func.nullif(Attempt.full_score, 0)),
        )
        .filter(Attempt.class_id == class_id, Attempt.status.in_(("submitted", "graded")))
        .first()
    )
    count, rate = rows or (0, None)
    return {
        "class_id": class_id,
        "submitted_count": int(count or 0),
        "average_rate": round(float(rate or 0), 4),
    }


def knowledge_search(
    db: Session,
    scope: SubjectScope,
    class_id: int,
    *,
    query: str,
    top_k: int = 5,
    score_threshold: float = 0.35,
) -> dict[str, Any]:
    result: RetrievalResult = retrieve(
        query,
        SubjectScope(
            role=scope.role,
            subject_id=scope.subject_id,
            class_ids=(class_id,),
            layer=scope.layer,
        ),
        top_k=top_k,
        score_threshold=score_threshold,
        db=db,
    )
    return {
        "class_id": class_id,
        "mode": result.mode,
        "degraded": result.degraded,
        "original_len": result.original_len,
        "items": result.items,
    }
