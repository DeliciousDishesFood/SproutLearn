"""教师确认 AI 草稿：唯一执行入口。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.deps import CurrentUser, get_db, require_teacher
from app.exceptions import AppException, ErrorCode
from app.services import action_draft_service
from app.utils.response import success

router = APIRouter(prefix="/teacher/ai-drafts", tags=["ai-drafts"])


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str | None = Field(default=None, max_length=200)


def _no_api_key(request: Request) -> None:
    if request.headers.get("X-API-Key"):
        raise AppException(ErrorCode.ROLE_FORBIDDEN, "草稿确认仅限教师 session")


@router.get("", dependencies=[Depends(_no_api_key)])
def list_drafts(
    request: Request,
    status: str | None = Query(default=None),
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return success({"list": action_draft_service.list_drafts(db, current, status=status)})


@router.get("/{draft_id}", dependencies=[Depends(_no_api_key)])
def detail(
    draft_id: int,
    request: Request,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return success(action_draft_service.get_draft(db, current, draft_id=draft_id))


@router.post("/{draft_id}/confirm", dependencies=[Depends(_no_api_key)])
def confirm(
    draft_id: int,
    request: Request,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return success(action_draft_service.confirm_draft(db, current, draft_id=draft_id))


@router.post("/{draft_id}/reject", dependencies=[Depends(_no_api_key)])
def reject(
    draft_id: int,
    payload: RejectRequest | None = None,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return success(action_draft_service.reject_draft(db, current, draft_id=draft_id, reason=payload.reason if payload else None))
