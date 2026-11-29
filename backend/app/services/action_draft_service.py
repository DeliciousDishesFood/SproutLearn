"""M2 写操作草稿：创建只落草稿；确认才执行 service。"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.deps import CurrentUser
from app.exceptions import AppException, ErrorCode
from app.models.ai_action_draft import AiActionDraft
from app.models.ai_tool_call_log import AiToolCallLog
from app.models.class_ import Class
from app.models.paper import Paper
from app.models.question import Question
from app.services import paper_service, question_service
from app.services.class_service import require_owned_class
from app.utils.time import now_naive

DRAFT_TTL_HOURS = 24
PENDING_LIMIT = 20


class DraftQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = Field(pattern="^(single|multiple|judge|blank)$")
    stem: str = Field(min_length=1, max_length=2000)
    options: list[dict[str, Any]] | None = None
    answer: Any
    score: float = Field(default=5, ge=0, le=100)


class ImportQuestionsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int = Field(ge=1)
    questions: list[DraftQuestion] = Field(min_length=1, max_length=50)


class CreatePaperPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    question_ids: list[int] = Field(min_length=1)
    due_at: str


class PublishPaperPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int = Field(ge=1)
    paper_id: int = Field(ge=1)
    due_at: str | None = None


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _owned_class(db: Session, teacher_id: int, class_id: int) -> Class:
    require_owned_class(db, class_id, teacher_id)
    klass = db.get(Class, class_id)
    if klass is None or klass.status != 1:
        raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档")
    return klass


def _check_questions_owned(db: Session, class_id: int, ids: list[int]) -> None:
    if not ids:
        raise AppException(ErrorCode.VALIDATION_ERROR, "至少选择 1 道题")
    rows = db.query(Question.id).filter(Question.class_id == class_id, Question.id.in_(ids)).all()
    if len(rows) != len(set(ids)):
        raise AppException(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "题目不属于该班级", http_status=403)


def _parse_due(value: str | None):
    if value is None:
        return None
    from datetime import datetime

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError as exc:
        raise AppException(ErrorCode.VALIDATION_ERROR, "due_at 格式不合法") from exc


def _check_due(value: str | None):
    due = _parse_due(value)
    if due is not None:
        paper_service._assert_due_at(due)
    return due


def _create(
    db: Session,
    *,
    teacher_id: int,
    class_id: int,
    draft_type: str,
    payload: BaseModel,
    preview: str,
    source: str,
    api_key_id: int | None,
) -> AiActionDraft:
    _owned_class(db, teacher_id, class_id)
    pending = db.query(func.count(AiActionDraft.id)).filter(
        AiActionDraft.teacher_id == teacher_id,
        AiActionDraft.status == "pending",
        AiActionDraft.created_at >= now_naive() - timedelta(hours=DRAFT_TTL_HOURS),
    ).scalar() or 0
    if pending >= PENDING_LIMIT:
        raise AppException(ErrorCode.RATE_LIMITED, "待确认草稿过多（24h 最多 20 条）")
    now = now_naive()
    draft = AiActionDraft(
        draft_type=draft_type,
        teacher_id=teacher_id,
        class_id=class_id,
        payload_json=payload.model_dump(mode="json"),
        preview_text=preview[:500],
        status="pending",
        source=source,
        api_key_id=api_key_id,
        created_at=now,
        expires_at=now + timedelta(hours=DRAFT_TTL_HOURS),
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


def create_import_questions(
    db: Session, teacher_id: int, *, api_key_id: int | None, source: str, payload: dict
) -> dict:
    data = ImportQuestionsPayload.model_validate(payload)
    klass = _owned_class(db, teacher_id, data.class_id)
    draft = _create(
        db, teacher_id=teacher_id, class_id=data.class_id,
        draft_type="import_questions", payload=data,
        preview=f"将向《{klass.course_name}》导入 {len(data.questions)} 道题",
        source=source, api_key_id=api_key_id,
    )
    return _response(draft)


def create_create_paper(
    db: Session, teacher_id: int, *, api_key_id: int | None, source: str, payload: dict
) -> dict:
    data = CreatePaperPayload.model_validate(payload)
    _owned_class(db, teacher_id, data.class_id)
    _check_questions_owned(db, data.class_id, data.question_ids)
    _check_due(data.due_at)
    draft = _create(
        db, teacher_id=teacher_id, class_id=data.class_id,
        draft_type="create_paper", payload=data,
        preview=f"将用 {len(data.question_ids)} 道题组卷《{data.title}》，截止 {data.due_at}",
        source=source, api_key_id=api_key_id,
    )
    return _response(draft)


def create_publish_paper(
    db: Session, teacher_id: int, *, api_key_id: int | None, source: str, payload: dict
) -> dict:
    data = PublishPaperPayload.model_validate(payload)
    _owned_class(db, teacher_id, data.class_id)
    paper = db.get(Paper, data.paper_id)
    if paper is None or paper.class_id != data.class_id:
        raise AppException(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "试卷不属于该班级", http_status=403)
    if data.due_at:
        _check_due(data.due_at)
    count = db.query(func.count(__import__("app.models.class_enrollment", fromlist=["ClassEnrollment"]).ClassEnrollment.id)).filter(
        __import__("app.models.class_enrollment", fromlist=["ClassEnrollment"]).ClassEnrollment.class_id == data.class_id,
        __import__("app.models.class_enrollment", fromlist=["ClassEnrollment"]).ClassEnrollment.status == 1,
    ).scalar() or 0
    draft = _create(
        db, teacher_id=teacher_id, class_id=data.class_id,
        draft_type="publish_paper", payload=data,
        preview=f"将发布《{paper.title}》给 {count} 名学生" + (f"，截止 {data.due_at}" if data.due_at else ""),
        source=source, api_key_id=api_key_id,
    )
    return _response(draft)


def _response(draft: AiActionDraft) -> dict:
    return {
        "draft_id": draft.id,
        "preview_text": draft.preview_text,
        "expires_at": draft.expires_at.isoformat() + "Z",
        "confirm_url": f"/teacher/ai-drafts/{draft.id}",
        "status": draft.status,
    }


def _audit_confirm(db: Session, draft: AiActionDraft, status: str, error_code: int | None = None) -> None:
    db.add(
        AiToolCallLog(
            subject_role="teacher",
            subject_id=draft.teacher_id,
            entry=draft.source,
            tool_name=f"confirm:{draft.draft_type}"[:64],
            args_digest=_digest(draft.payload_json),
            result_digest=_digest({"status": status}),
            scope_snapshot=json.dumps({"class_ids": [draft.class_id]}, separators=(",", ":")),
            confirm_result=status,
            status="error" if status == "failed" else "ok",
            error_code=error_code,
            elapsed_ms=0,
            api_key_id=draft.api_key_id,
            request_id=f"draft:{draft.id}",
            degraded=0,
            created_at=now_naive(),
        )
    )


def confirm_draft(db: Session, current: CurrentUser, *, draft_id: int) -> dict:
    draft = db.get(AiActionDraft, draft_id)
    if draft is None:
        raise AppException(ErrorCode.NOT_FOUND, "草稿不存在")
    if draft.teacher_id != current.user_id:
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该草稿")
    # 乐观锁：条件更新抢占 pending；未抢占到说明已确认/过期/并发
    now = now_naive()
    claimed = (
        db.query(AiActionDraft)
        .filter(
            AiActionDraft.id == draft_id,
            AiActionDraft.teacher_id == current.user_id,
            AiActionDraft.status == "pending",
            AiActionDraft.expires_at > now,
        )
        .update({"status": "confirming", "decided_at": now}, synchronize_session=False)
    )
    db.commit()
    draft = db.get(AiActionDraft, draft_id)
    if claimed == 0:
        draft = db.get(AiActionDraft, draft_id)
        if draft is not None and draft.status in ("confirming", "confirmed"):
            return {"already": True, "draft_id": draft.id, "status": draft.status}
        # 并发确认：等待抢占者完成，已 confirmed 则幂等返回 already
        for _ in range(100):
            db.rollback()
            draft = db.get(AiActionDraft, draft_id)
            if draft is not None and draft.status == "confirmed":
                return {"already": True, "draft_id": draft.id, "status": "confirmed"}
            if draft is None or draft.status != "confirming":
                break
            time.sleep(0.1)
        if draft is not None and draft.status == "pending" and draft.expires_at <= now:
            draft.status = "expired"
            db.commit()
        raise AppException(ErrorCode.ATTEMPT_SUBMITTED, "草稿已被确认、已过期或正在确认", http_status=409)
    data = draft.payload_json
    _owned_class(db, current.user_id, draft.class_id)
    try:
        if draft.draft_type == "import_questions":
            rows = data["questions"]
            preview = question_service.preview_import(
                db, current, class_id=draft.class_id,
                content=json.dumps(rows, ensure_ascii=False).encode(), filename="ai_draft.json",
            )
            question_service.commit_import(
                db, current, class_id=draft.class_id, token=preview["token"], content=None, filename=None,
            )
        elif draft.draft_type == "create_paper":
            _check_questions_owned(db, draft.class_id, list(data["question_ids"]))
            due = _check_due(data.get("due_at"))
            from app.schemas.paper import PaperCreateRequest

            paper_service.create_paper(
                db, current, class_id=draft.class_id,
                payload=PaperCreateRequest(
                    title=data["title"], mode="fixed", kind="homework",
                    question_ids=data["question_ids"], due_at=due,
                ),
            )
        elif draft.draft_type == "publish_paper":
            paper = db.get(Paper, data["paper_id"])
            if paper is None or paper.class_id != draft.class_id:
                raise AppException(ErrorCode.CLASS_FORBIDDEN, "试卷归属变化")
            if data.get("due_at"):
                _check_due(data["due_at"])
            paper_service.publish_paper(db, current, paper_id=data["paper_id"])
        else:
            raise AppException(ErrorCode.VALIDATION_ERROR, "未知草稿类型")
        draft.status = "confirmed"
        draft.decided_at = now_naive()
        _audit_confirm(db, draft, "confirmed")
        db.commit()
        return {"already": False, "draft_id": draft.id, "status": "confirmed"}
    except Exception as exc:
        db.rollback()
        draft = db.get(AiActionDraft, draft_id)
        if draft is not None:
            draft.status = "failed"
            draft.decided_at = now_naive()
            draft.error_message = str(exc)[:255]
            try:
                _audit_confirm(db, draft, "failed", int(getattr(exc, "code", 50001)))
                db.commit()
            except Exception:
                db.rollback()
        raise


def reject_draft(db: Session, current: CurrentUser, *, draft_id: int, reason: str | None = None) -> dict:
    draft = db.get(AiActionDraft, draft_id)
    if draft is None:
        raise AppException(ErrorCode.NOT_FOUND, "草稿不存在")
    if draft.teacher_id != current.user_id:
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该草稿")
    if draft.status != "pending":
        raise AppException(ErrorCode.ATTEMPT_SUBMITTED, "草稿状态不可拒绝")
    draft.status = "rejected"
    draft.decided_at = now_naive()
    if reason:
        draft.error_message = reason[:200]
    db.commit()
    return {"draft_id": draft.id, "status": "rejected"}


def list_drafts(db: Session, current: CurrentUser, *, status: str | None) -> list[dict]:
    query = db.query(AiActionDraft).filter(AiActionDraft.teacher_id == current.user_id)
    if status:
        query = query.filter(AiActionDraft.status == status)
    rows = query.order_by(AiActionDraft.created_at.desc()).limit(100).all()
    return [_detail(row) for row in rows]


def get_draft(db: Session, current: CurrentUser, *, draft_id: int) -> dict:
    row = db.get(AiActionDraft, draft_id)
    if row is None or row.teacher_id != current.user_id:
        raise AppException(ErrorCode.NOT_FOUND, "草稿不存在")
    return _detail(row)


def _detail(row: AiActionDraft) -> dict:
    return {
        "id": row.id,
        "draft_type": row.draft_type,
        "class_id": row.class_id,
        "payload": row.payload_json,
        "preview_text": row.preview_text,
        "status": row.status,
        "source": row.source,
        "created_at": row.created_at.isoformat() + "Z",
        "expires_at": row.expires_at.isoformat() + "Z",
        "decided_at": row.decided_at.isoformat() + "Z" if row.decided_at else None,
        "error_message": row.error_message,
    }
