"""M0 API Key：sk_sl_<id>_<secret>；DB 只存 HMAC，终端只返回一次明文。"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.exceptions import AppException, ErrorCode
from app.models.ai_api_key import AiApiKey
from app.models.student import Student
from app.models.teacher import Teacher
from app.utils.time import now_naive


@dataclass(frozen=True)
class KeyContext:
    key_id: int
    owner_role: str
    owner_id: int
    scopes: tuple[str, ...]
    class_ids: tuple[int, ...]
    draft_class_ids: tuple[int, ...] = ()


def _hash_secret(secret: str) -> str:
    pepper = get_settings().mcp_key_pepper
    if not pepper:
        raise AppException(ErrorCode.MCP_DEPENDENCY_UNAVAILABLE, "MCP pepper 未配置")
    return hmac.new(pepper.encode("utf-8"), secret.encode("utf-8"), hashlib.sha256).hexdigest()


def _parse_classes(scopes: list[str]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    result: set[int] = set()
    draft: set[int] = set()
    for scope in scopes:
        if scope.startswith("class:"):
            parts = scope.split(":")
            try:
                cid = int(parts[1])
            except (ValueError, IndexError):
                continue
            result.add(cid)
            if len(parts) >= 3 and parts[2] == "draft":
                draft.add(cid)
        if scope.startswith("classes:["):
            raw = scope[len("classes:[") :].rstrip("]")
            for item in raw.split(","):
                try:
                    result.add(int(item.strip()))
                except ValueError:
                    continue
    return tuple(sorted(result)), tuple(sorted(draft))


def issue_key(
    db: Session,
    *,
    owner_role: str,
    owner_id: int,
    scopes: list[str],
    name: str = "MCP Key",
    expires_days: int | None = None,
) -> tuple[str, AiApiKey]:
    settings = get_settings()
    if owner_role != "teacher":
        raise AppException(ErrorCode.MCP_KEY_SUBJECT_DISABLED, "M0 仅签发教师 Key")
    teacher = db.get(Teacher, owner_id)
    if teacher is None or teacher.status != 1:
        raise AppException(ErrorCode.MCP_KEY_SUBJECT_DISABLED, "主体不可用")
    ttl = expires_days if expires_days is not None else settings.mcp_key_ttl_days
    if ttl < 1 or ttl > settings.mcp_key_max_ttl_days:
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "Key 有效期不合法")
    row = AiApiKey(
        key_prefix="pending",
        key_hash="pending",
        name=name[:64],
        owner_role=owner_role,
        owner_id=owner_id,
        scopes=scopes,
        status=1,
        expires_at=now_naive() + timedelta(days=ttl),
    )
    db.add(row)
    db.flush()
    secret = secrets.token_urlsafe(32)
    raw = f"sk_sl_{row.id}_{secret}"
    row.key_prefix = raw[:8]
    row.key_hash = _hash_secret(secret)
    db.commit()
    db.refresh(row)
    return raw, row


def _lookup(db: Session, raw: str) -> AiApiKey:
    try:
        parts = raw.split("_", 3)
        if len(parts) != 4 or parts[0] != "sk" or parts[1] != "sl":
            raise ValueError
        key_id = int(parts[2])
    except (TypeError, ValueError):
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    row = db.get(AiApiKey, key_id)
    if row is None or not raw.startswith(row.key_prefix):
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    return row


def verify_key(db: Session, raw: str) -> KeyContext:
    row = _lookup(db, raw)
    now = now_naive()
    if row.status != 1 or row.revoked_at is not None or row.expires_at < now:
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    secret = raw.split("_", 3)[3]
    if not hmac.compare_digest(_hash_secret(secret), row.key_hash):
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    if row.owner_role == "teacher":
        owner = db.get(Teacher, row.owner_id)
        if owner is None or owner.status != 1:
            raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    elif row.owner_role == "student":
        if not get_settings().mcp_allow_student_keys:
            raise AppException(ErrorCode.ROLE_FORBIDDEN, "角色无权限")
        owner = db.get(Student, row.owner_id)
        if owner is None or owner.status != 1:
            raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    else:
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    scopes = tuple(str(item) for item in (row.scopes or []))
    class_ids, draft_ids = _parse_classes(list(scopes))
    try:
        row.last_used_at = now_naive()
        db.commit()
    except Exception:
        db.rollback()
    return KeyContext(
        key_id=row.id,
        owner_role=row.owner_role,
        owner_id=row.owner_id,
        scopes=scopes,
        class_ids=class_ids,
        draft_class_ids=draft_ids,
    )


def revoke_key(db: Session, key_id: int) -> bool:
    row = db.get(AiApiKey, key_id)
    if row is None:
        return False
    row.status = 0
    row.revoked_at = now_naive()
    db.commit()
    return True


def rotate_key(db: Session, key_id: int) -> tuple[str, AiApiKey]:
    old = db.get(AiApiKey, key_id)
    if old is None or old.status != 1:
        raise AppException(ErrorCode.MCP_KEY_INVALID, "访问凭证无效")
    raw, new = issue_key(
        db,
        owner_role=old.owner_role,
        owner_id=old.owner_id,
        scopes=list(old.scopes or []),
        name=f"{old.name} rotated",
        expires_days=max(1, (old.expires_at - now_naive()).days),
    )
    new.rotated_from_id = old.id
    old.status = 0
    old.revoked_at = now_naive()
    db.commit()
    return raw, new


def list_keys(db: Session, owner_id: int | None = None) -> list[AiApiKey]:
    query = db.query(AiApiKey)
    if owner_id is not None:
        query = query.filter(AiApiKey.owner_id == owner_id)
    return query.order_by(AiApiKey.id.asc()).all()
