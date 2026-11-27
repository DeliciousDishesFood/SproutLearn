"""M2B 组卷业务：固定/随机组卷、试卷详情、发布、学生开卷。"""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser
from app.exceptions import AppException, ErrorCode
from app.models.attempt import Attempt
from app.models.class_ import Class
from app.models.paper import Paper
from app.models.paper_question import PaperQuestion
from app.models.question import Question
from app.models.question_bank import QuestionBank
from app.models.student import Student
from app.repositories.answer_record_repo import AnswerRecordRepository
from app.repositories.attempt_repo import AttemptRepository
from app.repositories.paper_repo import PaperRepository
from app.repositories.question_repo import QuestionRepository
from app.schemas.paper import PaperCreateRequest, PaperUpdateRequest
from app.services import question_bank_service
from app.services import notification_service
from app.services.attempt_view import attempt_time_fields
from app.services.class_service import require_active_class, require_owned_class
from app.services.qq_bot import notifier as bot_notifier
from app.utils.response import page_data
from app.utils.time import fmt_dt, iso_utc, now_naive

_settings = get_settings()
DEFAULT_QUESTION_SCORE = 1.0


def _paper_item(paper: Paper) -> dict[str, Any]:
    return {
        "id": paper.id,
        "class_id": paper.class_id,
        "title": paper.title,
        "mode": paper.mode,
        "kind": paper.kind,
        "blank_mode": paper.blank_mode,
        "duration_minutes": paper.duration_minutes,
        "shuffle": bool(paper.shuffle),
        "question_count": paper.question_count,
        "total_score": float(paper.total_score or 0),
        "status": paper.status,
        "published_at": fmt_dt(paper.published_at),
        "due_at": fmt_dt(paper.due_at),
        "due_at_utc": iso_utc(paper.due_at),
        "expired": bool(paper.due_at is not None and paper.due_at < now_naive()),
        "created_at": fmt_dt(paper.created_at),
    }


def _teacher_question(question: Question, pq: PaperQuestion) -> dict[str, Any]:
    return {
        "id": question.id,
        "seq": pq.seq,
        "score": float(pq.score or 0),
        "type": question.type,
        "stem": question.stem,
        "options": question.options_json,
        "answer": question.answer_json,
        "analysis": question.analysis,
        "knowledge_tag": question.knowledge_tag,
        "difficulty": question.difficulty,
    }


def _student_question(question: Question, pq: PaperQuestion) -> dict[str, Any]:
    return {
        "id": question.id,
        "seq": pq.seq,
        "score": float(pq.score or 0),
        "type": question.type,
        "stem": question.stem,
        "options": question.options_json,
        "knowledge_tag": question.knowledge_tag,
        "difficulty": question.difficulty,
    }


def _require_paper_for_teacher(db: Session, paper_id: int, teacher_id: int) -> Paper:
    paper = PaperRepository(db).get_by_id(paper_id)
    if paper is None:
        raise AppException(ErrorCode.NOT_FOUND, "试卷不存在")
    if paper.class_id:
        require_owned_class(db, paper.class_id, teacher_id)
    return paper


def _assert_due_at(due_at, *, existing=None, has_attempts: bool = False):
    if due_at is not None and due_at.tzinfo is not None:
        due_at = due_at.astimezone(_settings.timezone).replace(tzinfo=None)
    base = now_naive()
    if due_at is not None:
        if due_at < base:
            raise AppException(
                ErrorCode.DUE_AT_INVALID, "截止时间不能早于当前时间",
                data={"reason": "past"},
            )
        if due_at < base + timedelta(minutes=_settings.due_at_min_buffer_minutes):
            raise AppException(
                ErrorCode.DUE_AT_INVALID, "截止时间需晚于当前至少 10 分钟",
                data={"reason": "buffer"},
            )
    if has_attempts and existing is not None:
        if due_at is None or due_at < existing:
            raise AppException(
                ErrorCode.DUE_AT_INVALID, "已有学生作答，截止时间只能延后",
                data={"reason": "shrink_after_attempts"},
            )
    return due_at


def create_paper(
    db: Session, current: CurrentUser, *, class_id: int, payload: PaperCreateRequest
) -> dict[str, Any]:
    require_active_class(db, class_id, current.user_id)
    due_at = _assert_due_at(payload.due_at)
    question_repo = QuestionRepository(db)
    selected: list[Question]
    bank_ids = list(dict.fromkeys(payload.bank_ids or []))
    banks = (
        question_bank_service.resolve_banks(db, class_id=class_id, bank_ids=bank_ids)
        if bank_ids
        else []
    )

    if payload.mode == "fixed":
        if banks:
            selected = question_repo.list_by_banks(class_id, [bank.id for bank in banks])
            if not selected:
                raise AppException(ErrorCode.QUESTION_BANK_EMPTY, "题库为空，无法组卷")
        else:
            ids = list(dict.fromkeys(payload.question_ids or []))
            selected = question_repo.get_many(class_id, ids)
            if len(selected) != len(ids):
                raise AppException(ErrorCode.VALIDATION_ERROR, "存在不属于本班或已删除的题目")
            order = {question_id: index for index, question_id in enumerate(ids)}
            selected.sort(key=lambda question: order[question.id])
    else:
        if not payload.count:
            raise AppException(ErrorCode.VALIDATION_ERROR, "随机组卷必须提供 count")
        candidates = question_repo.random_candidates(
            class_id,
            tag=payload.knowledge_tag,
            difficulty=payload.difficulty,
            bank_ids=[bank.id for bank in banks] or None,
        )
        # 未选择题库时保留 M2B 的整班回落；已选范围时不越界
        if not candidates and not banks and (payload.knowledge_tag or payload.difficulty):
            candidates = question_repo.random_candidates(class_id, tag=None, difficulty=None)
        if not candidates:
            raise AppException(
                ErrorCode.QUESTION_BANK_EMPTY,
                f"题库为空，无法组卷（当前范围 {len(candidates)} 题）",
            )
        if len(candidates) < payload.count:
            raise AppException(
                ErrorCode.QUESTION_BANK_EMPTY,
                f"当前范围 {len(candidates)} 题，不足以抽取 {payload.count} 题",
            )
        selected = random.sample(candidates, payload.count)

    if not selected:
        raise AppException(ErrorCode.QUESTION_BANK_EMPTY, "题库为空，无法组卷")

    total_score = round(len(selected) * DEFAULT_QUESTION_SCORE, 2)
    paper = Paper(
        class_id=class_id,
        title=payload.title,
        mode=payload.mode,
        kind=payload.kind,
        blank_mode=payload.blank_mode,
        duration_minutes=payload.duration_minutes,
        shuffle=1 if payload.shuffle else 0,
        question_count=len(selected),
        total_score=total_score,
        status="draft",
        created_by=current.user_id,
        due_at=due_at,
    )
    db.add(paper)
    try:
        db.flush()
        for seq, question in enumerate(selected, start=1):
            db.add(
                PaperQuestion(
                    paper_id=paper.id,
                    question_id=question.id,
                    seq=seq,
                    score=DEFAULT_QUESTION_SCORE,
                )
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(paper)
    return paper_detail(db, current, paper_id=paper.id)


def paper_detail(db: Session, current: CurrentUser, *, paper_id: int) -> dict[str, Any]:
    paper = _require_paper_for_teacher(db, paper_id, current.user_id)
    rows = PaperRepository(db).questions(paper.id)
    banks = _paper_banks(db, rows)
    return {
        **_paper_item(paper),
        "questions": [_teacher_question(question, pq) for pq, question in rows],
        "banks": banks,
    }


def _paper_banks(
    db: Session, rows: list[tuple[PaperQuestion, Question]]
) -> list[dict[str, Any]]:
    bank_ids: list[int] = []
    for _pq, question in rows:
        if question.bank_id not in bank_ids:
            bank_ids.append(question.bank_id)
    if not bank_ids:
        return []
    banks = {
        bank.id: bank
        for bank in db.query(QuestionBank).filter(QuestionBank.id.in_(bank_ids)).all()
    }
    return [
        {"id": bank_id, "name": banks[bank_id].name}
        for bank_id in bank_ids
        if bank_id in banks
    ]


def update_paper(
    db: Session,
    current: CurrentUser,
    *,
    paper_id: int,
    payload: PaperUpdateRequest,
) -> dict[str, Any]:
    paper = _require_paper_for_teacher(db, paper_id, current.user_id)
    require_active_class(db, paper.class_id, current.user_id)
    if paper.status == "published":
        raise AppException(ErrorCode.PAPER_PUBLISHED_FORBIDDEN, "已发布试卷不能修改")
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        paper.title = payload.title
    if "duration_minutes" in fields and payload.duration_minutes is not None:
        paper.duration_minutes = payload.duration_minutes
    if "blank_mode" in fields and payload.blank_mode is not None:
        paper.blank_mode = payload.blank_mode
    if "kind" in fields and payload.kind is not None:
        paper.kind = payload.kind
    if "due_at" in fields:
        has_attempts = (
            db.query(Attempt.id).filter(Attempt.paper_id == paper.id).first() is not None
        )
        due_at = _assert_due_at(
            payload.due_at, existing=paper.due_at, has_attempts=has_attempts
        )
        paper.due_at = due_at
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(paper)
    return paper_detail(db, current, paper_id=paper.id)


def withdraw_paper(db: Session, current: CurrentUser, *, paper_id: int) -> dict[str, Any]:
    repo = PaperRepository(db)
    paper = repo.lock_by_id(paper_id)
    if paper is None:
        raise AppException(ErrorCode.NOT_FOUND, "试卷不存在")
    # 学生、跨班教师、非创建者教师统一 40302
    if current.role != "teacher" or paper.created_by != current.user_id:
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
    require_active_class(db, paper.class_id, current.user_id)
    if paper.status != "published":
        raise AppException(ErrorCode.PAPER_STATE_CONFLICT, "试卷当前状态不允许撤回")
    paper.status = "closed"
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(paper)
    return paper_detail(db, current, paper_id=paper.id)


def list_class_papers(
    db: Session,
    current: CurrentUser,
    *,
    class_id: int,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    if current.role == "teacher":
        require_owned_class(db, class_id, current.user_id)
        statuses: tuple[str, ...] | None = None
    else:
        if current.class_id != class_id:
            raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
        statuses = ("published",)
    repo = PaperRepository(db)
    total = repo.count_scoped(class_id, statuses=statuses)
    papers = repo.list_scoped(
        class_id,
        statuses=statuses,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    attempt_status: dict[int, str] = {}
    if statuses is not None:
        attempt_status = AttemptRepository(db).status_by_paper_ids(
            class_id, current.user_id, [paper.id for paper in papers]
        )
    items = [
        {
            **_paper_item(paper),
            "my_attempt_status": attempt_status.get(paper.id),
        }
        for paper in papers
    ]
    return page_data(items, total, page, page_size)


def list_paper_attempts(
    db: Session,
    current: CurrentUser,
    *,
    paper_id: int,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    paper = _require_paper_for_teacher(db, paper_id, current.user_id)
    repo = AttemptRepository(db)
    total = repo.count_by_paper(paper.class_id, paper.id)
    attempts = repo.list_by_paper(
        paper.class_id,
        paper.id,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    needs_review = AnswerRecordRepository(db).needs_review_counts(
        [attempt.id for attempt in attempts]
    )
    student_ids = [attempt.student_id for attempt in attempts]
    students = (
        db.query(Student).filter(Student.id.in_(student_ids)).all()
        if student_ids
        else []
    )
    student_map = {student.id: student for student in students}
    items = []
    for attempt in attempts:
        student = student_map.get(attempt.student_id)
        items.append(
            {
                "id": attempt.id,
                "attempt_id": attempt.id,
                "student_id": attempt.student_id,
                "student_no": student.student_no if student else None,
                "student_name": student.name if student else None,
                "status": attempt.status,
                "total_score": float(attempt.total_score or 0),
                "full_score": float(attempt.full_score or 0),
                "needs_review_count": needs_review.get(attempt.id, 0),
                "started_at": fmt_dt(attempt.started_at),
                "submitted_at": fmt_dt(attempt.submitted_at),
            }
        )
    return page_data(items, total, page, page_size)


def list_my_attempts(
    db: Session,
    current: CurrentUser,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    repo = AttemptRepository(db)
    class_id = current.class_id or 0
    total = repo.count_mine(class_id, current.user_id)
    attempts = repo.list_mine(
        class_id,
        current.user_id,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    paper_ids = {attempt.paper_id for attempt in attempts}
    papers = (
        {paper.id: paper for paper in db.query(Paper).filter(Paper.id.in_(paper_ids)).all()}
        if paper_ids
        else {}
    )
    items = []
    for attempt in attempts:
        paper = papers.get(attempt.paper_id)
        items.append(
            {
                "id": attempt.id,
                "attempt_id": attempt.id,
                "paper_id": attempt.paper_id,
                "paper_title": paper.title if paper else None,
                "total_score": float(attempt.total_score or 0),
                "full_score": float(attempt.full_score or 0),
                "status": attempt.status,
                "started_at": fmt_dt(attempt.started_at),
                "submitted_at": fmt_dt(attempt.submitted_at),
                "deadline_at": fmt_dt(attempt.deadline_at),
            }
        )
    return page_data(items, total, page, page_size)


def publish_paper(db: Session, current: CurrentUser, *, paper_id: int) -> dict[str, Any]:
    repo = PaperRepository(db)
    paper = repo.lock_by_id(paper_id)
    if paper is None:
        raise AppException(ErrorCode.NOT_FOUND, "试卷不存在")
    require_active_class(db, paper.class_id, current.user_id)
    # draft 和撤回后的 closed 都允许重新发布
    if paper.status == "published":
        return paper_detail(db, current, paper_id=paper.id)
    rows = repo.questions(paper.id)
    if not rows:
        raise AppException(ErrorCode.QUESTION_BANK_EMPTY, "试卷没有题目，无法发布")
    if any(question.deleted_at is not None for _pq, question in rows):
        raise AppException(ErrorCode.PAPER_PUBLISHED_FORBIDDEN, "试卷包含已删除题目，无法发布")
    _assert_due_at(paper.due_at)
    paper.status = "published"
    paper.published_at = now_naive()
    paper.question_count = len(rows)
    paper.total_score = round(sum(float(pq.score or 0) for pq, _question in rows), 2)
    due_text = fmt_dt(paper.due_at) or "未设置"
    klass = db.get(Class, paper.class_id)
    if klass is not None:
        notification_service.add(
            db,
            recipient_role="teacher",
            recipient_id=klass.teacher_id,
            class_id=paper.class_id,
            type="paper_published",
            title=f"新作业：{paper.title}",
            body=f"开始：{fmt_dt(paper.published_at)}；截止：{due_text}",
            target_path=f"/teacher/papers/{paper.id}",
            payload={"paper_id": paper.id},
        )
    notification_service.add_for_class(
        db,
        class_id=paper.class_id,
        type="paper_published",
        title=f"新作业：{paper.title}",
        body=f"开始：{fmt_dt(paper.published_at)}；截止：{due_text}",
        target_path=f"/student/courses/{paper.class_id}/homework?paper={paper.id}",
        payload={"paper_id": paper.id, "due_at": fmt_dt(paper.due_at)},
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(paper)
    notice_detail = bot_notifier.send_assignment_published_detail(db, paper)
    detail = paper_detail(db, current, paper_id=paper.id)
    detail["group_notice"] = notice_detail["status"]
    detail["group_notice_detail"] = notice_detail
    return detail


def retry_group_notice(
    db: Session, current: CurrentUser, *, paper_id: int
) -> dict[str, Any]:
    """教师显式重试主动作业通知；不重新发布/不改试卷状态。"""
    paper = _require_paper_for_teacher(db, paper_id, current.user_id)
    require_active_class(db, paper.class_id, current.user_id)
    if paper.status != "published":
        raise AppException(ErrorCode.PAPER_STATE_CONFLICT, "试卷未发布，不能重试群通知")
    detail = bot_notifier.retry_assignment_notice(db, paper)
    return {"paper_id": paper.id, "group_notice": detail["status"], "group_notice_detail": detail}


def _attempt_item(attempt: Attempt, paper: Paper) -> dict[str, Any]:
    return {
        "id": attempt.id,
        "paper_id": attempt.paper_id,
        "class_id": attempt.class_id,
        "student_id": attempt.student_id,
        "started_at": fmt_dt(attempt.started_at),
        "deadline_at": fmt_dt(attempt.deadline_at),
        "submitted_at": fmt_dt(attempt.submitted_at),
        "status": attempt.status,
        "total_score": float(attempt.total_score or 0),
        "full_score": float(attempt.full_score or 0),
        "paper": _paper_item(paper),
        **attempt_time_fields(attempt),
    }


def _attempt_with_questions(db: Session, attempt: Attempt, paper: Paper) -> dict[str, Any]:
    data = _attempt_item(attempt, paper)
    rows = PaperRepository(db).questions(paper.id)
    data["questions"] = [_student_question(question, pq) for pq, question in rows]
    return data


def start_attempt(db: Session, current: CurrentUser, *, paper_id: int) -> dict[str, Any]:
    paper_repo = PaperRepository(db)
    attempt_repo = AttemptRepository(db)
    paper = paper_repo.get_by_id(paper_id)
    if paper is None:
        raise AppException(ErrorCode.NOT_FOUND, "试卷不存在")
    if current.class_id != paper.class_id:
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
    klass = db.get(Class, paper.class_id)
    if klass is None or klass.status != 1:
        raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档，暂停作答")
    existing = attempt_repo.get_by_paper_student(paper.id, current.user_id)
    if existing is not None:
        return _attempt_with_questions(db, existing, paper)
    if paper.status != "published":
        raise AppException(ErrorCode.PAPER_PUBLISHED_FORBIDDEN, "试卷尚未发布")
    now = now_naive()
    deadline = None
    if paper.duration_minutes and paper.duration_minutes > 0:
        from datetime import timedelta

        deadline = now + timedelta(minutes=paper.duration_minutes)
    attempt = Attempt(
        paper_id=paper.id,
        class_id=paper.class_id,
        student_id=current.user_id,
        started_at=now,
        deadline_at=deadline,
        status="doing",
        total_score=0,
        full_score=paper.total_score or 0,
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = attempt_repo.get_by_paper_student(paper.id, current.user_id)
        if existing is None:
            raise
        return _attempt_with_questions(db, existing, paper)
    except Exception:
        db.rollback()
        raise
    db.refresh(attempt)
    return _attempt_with_questions(db, attempt, paper)


def paper_questions_for_teacher(db: Session, paper_id: int) -> list[tuple[PaperQuestion, Question]]:
    return PaperRepository(db).questions(paper_id)
