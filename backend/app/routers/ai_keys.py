"""教师 AI Key 管理 REST：只操作自己的 Key，明文仅一次。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.deps import CurrentUser, get_db, require_teacher
from app.exceptions import AppException, ErrorCode
from app.models.ai_tool_call_log import AiToolCallLog
from app.services import mcp_key_service
from app.services.class_service import require_owned_class
from app.utils.response import success

router = APIRouter(prefix="/teacher/ai-keys", tags=["ai-keys"])


class Grant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: int = Field(ge=1)
    allow_draft: bool = False


class IssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=64)
    grants: list[Grant] = Field(min_length=1, max_length=5)
    expires_days: int | None = Field(default=None, ge=1, le=90)


def _no_api_key(request: Request) -> None:
    if request.headers.get("X-API-Key"):
        raise AppException(ErrorCode.ROLE_FORBIDDEN, "Key 管理仅限教师 session")


def _scopes(db: Session, teacher_id: int, grants: list[Grant]) -> list[str]:
    scopes: list[str] = []
    for grant in grants:
        require_owned_class(db, grant.class_id, teacher_id)
        scopes.append(f"class:{grant.class_id}:draft" if grant.allow_draft else f"class:{grant.class_id}")
    return scopes


def _owned(db: Session, teacher_id: int, key_id: int):
    row = db.get(__import__("app.models.ai_api_key", fromlist=["AiApiKey"]).AiApiKey, key_id)
    if row is None or row.owner_id != teacher_id or row.owner_role != "teacher":
        raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该 Key")
    return row


@router.get("", dependencies=[Depends(_no_api_key)])
def list_keys(current: CurrentUser = Depends(require_teacher), db: Session = Depends(get_db)):
    rows = mcp_key_service.list_keys(db, current.user_id)
    return success({"list": [
        {
            "id": row.id,
            "key_prefix": row.key_prefix,
            "label": row.name,
            "scopes": row.scopes,
            "status": row.status,
            "last_used_at": row.last_used_at.isoformat() + "Z" if row.last_used_at else None,
            "expires_at": row.expires_at.isoformat() + "Z",
        }
        for row in rows
    ]})


@router.post("", dependencies=[Depends(_no_api_key)])
def create_key(
    payload: IssueRequest,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    active = [row for row in mcp_key_service.list_keys(db, current.user_id) if row.status == 1]
    if len(active) >= 5:
        raise AppException(ErrorCode.RATE_LIMITED, "最多只能有 5 个 active Key")
    scopes = _scopes(db, current.user_id, payload.grants)
    raw, row = mcp_key_service.issue_key(
        db, owner_role="teacher", owner_id=current.user_id, scopes=scopes,
        name=payload.label, expires_days=payload.expires_days,
    )
    return success({"id": row.id, "key_prefix": row.key_prefix, "key": raw, "scopes": row.scopes})


@router.post("/{key_id}/revoke", dependencies=[Depends(_no_api_key)])
def revoke(
    key_id: int,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _owned(db, current.user_id, key_id)
    return success({"revoked": mcp_key_service.revoke_key(db, key_id)})


@router.post("/{key_id}/rotate", dependencies=[Depends(_no_api_key)])
def rotate(
    key_id: int,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _owned(db, current.user_id, key_id)
    raw, row = mcp_key_service.rotate_key(db, key_id)
    return success({"id": row.id, "key_prefix": row.key_prefix, "key": raw})


@router.get("/{key_id}/logs", dependencies=[Depends(_no_api_key)])
def logs(
    key_id: int,
    current: CurrentUser = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    _owned(db, current.user_id, key_id)
    rows = (
        db.query(AiToolCallLog)
        .filter(AiToolCallLog.api_key_id == key_id)
        .order_by(AiToolCallLog.id.desc())
        .limit(20)
        .all()
    )
    return success({"list": [
        {
            "id": row.id,
            "entry": row.entry,
            "tool_name": row.tool_name,
            "status": row.status,
            "error_code": row.error_code,
            "confirm_result": row.confirm_result,
            "degraded": bool(row.degraded),
            "elapsed_ms": row.elapsed_ms,
            "scope_snapshot": row.scope_snapshot,
            "created_at": row.created_at.isoformat() + "Z",
        }
        for row in rows
    ]})
