"""M-A 班级关系域：邀请码/扫码入班、激活、退班、移出与班级列表。"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser
from app.exceptions import AppException, ErrorCode
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.class_invite import ClassInvite
from app.services import qr_service, qr_token_service
from app.services.audit_service import write_audit
from app.services.class_service import require_active_class
from app.utils import cache_keys
from app.utils.time import now_naive

logger = logging.getLogger(__name__)


def _redis():
    from app.redis_client import get_redis_client

    return get_redis_client()


def _current_invite(db: Session, class_id: int) -> ClassInvite | None:
    now = now_naive()
    return (
        db.query(ClassInvite)
        .filter(
            ClassInvite.class_id == class_id,
            ClassInvite.status == 1,
            (ClassInvite.expires_at.is_(None)) | (ClassInvite.expires_at > now),
        )
        .order_by(ClassInvite.id.desc())
        .first()
    )


def _set_session_class(jti: str, class_id: int | None) -> None:
    key = cache_keys.session_key(jti)
    client = _redis()
    raw = client.get(key)
    if not raw:
        return
    try:
        payload = json.loads(raw)
        payload["class_id"] = class_id
        ttl = client.ttl(key)
        if ttl and ttl > 0:
            client.set(key, json.dumps(payload), ex=ttl)
        else:
            client.set(key, json.dumps(payload))
    except Exception as exc:  # noqa: BLE001 - 会话失效交由后续鉴权
        logger.warning("update class session failed: %s", type(exc).__name__)


def _enrollment_payload(db: Session, enrollment: ClassEnrollment, *, activated: bool, already: bool) -> dict:
    klass = db.get(Class, enrollment.class_id)
    return {
        "enrollment": {
            "id": enrollment.id,
            "class_id": enrollment.class_id,
            "class_code": klass.class_code if klass else None,
            "class_name": klass.class_name if klass else None,
            "roster_no": enrollment.roster_no,
            "status": enrollment.status,
        },
        "activated": activated,
        "already": already,
    }


def _enroll(
    db: Session,
    *,
    student_id: int,
    class_id: int,
    roster_no: str | None,
    source: str,
    current_class_id: int | None,
    jti: str,
) -> dict:
    klass = db.get(Class, class_id)
    if klass is None:
        raise AppException(ErrorCode.NOT_FOUND, "班级不存在")
    if klass.status != 1:
        raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档，暂停加入")
    enrollment = (
        db.query(ClassEnrollment)
        .filter(
            ClassEnrollment.student_id == student_id,
            ClassEnrollment.class_id == class_id,
        )
        .one_or_none()
    )
    if enrollment is not None and enrollment.status == 1:
        return _enrollment_payload(db, enrollment, activated=False, already=True)
    if roster_no is not None:
        conflict = (
            db.query(ClassEnrollment)
            .filter(
                ClassEnrollment.class_id == class_id,
                ClassEnrollment.roster_no == roster_no,
                ClassEnrollment.student_id != student_id,
            )
            .first()
        )
        if conflict is not None:
            raise AppException(ErrorCode.STUDENT_NO_EXISTS, "该学号已在本班使用")
    activated = current_class_id is None
    if enrollment is None:
        enrollment = ClassEnrollment(
            student_id=student_id,
            class_id=class_id,
            roster_no=roster_no,
            status=1,
            source=source,
            joined_at=now_naive(),
        )
        db.add(enrollment)
    else:
        enrollment.status = 1
        enrollment.left_at = None
        enrollment.joined_at = now_naive()
        enrollment.source = source
        if roster_no is not None:
            enrollment.roster_no = roster_no
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(ErrorCode.STUDENT_NO_EXISTS, "该学号已在本班使用") from exc
    db.refresh(enrollment)
    if activated:
        _set_session_class(jti, class_id)
    return _enrollment_payload(db, enrollment, activated=activated, already=False)


def enroll_by_invite(
    db: Session,
    current: CurrentUser,
    *,
    invite_code: str,
    roster_no: str | None,
) -> dict:
    invite = (
        db.query(ClassInvite)
        .filter(ClassInvite.code == (invite_code or "").strip().upper())
        .one_or_none()
    )
    if invite is None or invite.status != 1:
        raise AppException(ErrorCode.INVITE_INVALID, "邀请码无效或已失效")
    if invite.expires_at is not None and invite.expires_at <= now_naive():
        raise AppException(ErrorCode.INVITE_INVALID, "邀请码无效或已失效")
    return _enroll(
        db,
        student_id=current.user_id,
        class_id=invite.class_id,
        roster_no=roster_no,
        source="invite_code",
        current_class_id=current.class_id,
        jti=current.jti,
    )


def enroll_by_qr(
    db: Session, current: CurrentUser, *, token: str, confirm: bool
) -> dict:
    if confirm is not True:
        raise AppException(ErrorCode.VALIDATION_ERROR, "必须确认加入班级", http_status=400)
    payload = qr_token_service.verify(token)
    class_id = int(payload["class_id"])
    invite_id = int(payload["invite_id"])
    current_invite = _current_invite(db, class_id)
    if current_invite is None or current_invite.id != invite_id:
        raise AppException(ErrorCode.QR_TOKEN_INVALID, "二维码已失效，请让老师刷新")
    return _enroll(
        db,
        student_id=current.user_id,
        class_id=class_id,
        roster_no=None,
        source="qr",
        current_class_id=current.class_id,
        jti=current.jti,
    )


def list_my_classes(
    db: Session, current: CurrentUser, *, include_inactive: bool = False
) -> dict:
    query = db.query(ClassEnrollment).filter(ClassEnrollment.student_id == current.user_id)
    if not include_inactive:
        query = query.filter(ClassEnrollment.status == 1)
    rows = query.order_by(ClassEnrollment.id.asc()).all()
    items = []
    for enrollment in rows:
        klass = db.get(Class, enrollment.class_id)
        items.append(
            {
                "enrollment_id": enrollment.id,
                "class_id": enrollment.class_id,
                "class_code": klass.class_code if klass else None,
                "class_name": klass.class_name if klass else None,
                "course_name": klass.course_name if klass else None,
                "teacher_name": (
                    klass.teacher.name if klass is not None and klass.teacher else ""
                ),
                "roster_no": enrollment.roster_no,
                "status": enrollment.status,
                "is_active": enrollment.class_id == current.class_id,
            }
        )
    return {"list": items}


def activate_class(db: Session, current: CurrentUser, *, class_id: int) -> dict:
    enrollment = (
        db.query(ClassEnrollment)
        .filter(
            ClassEnrollment.student_id == current.user_id,
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.status == 1,
        )
        .one_or_none()
    )
    if enrollment is None:
        raise AppException(ErrorCode.ENROLLMENT_INVALID, "尚未加入该班级或已退班")
    klass = db.get(Class, class_id)
    if klass is None:
        raise AppException(ErrorCode.NOT_FOUND, "班级不存在")
    if klass.status != 1:
        raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档")
    _set_session_class(current.jti, class_id)
    from app.services.auth_service import current_user_info

    switched = replace(current, class_id=class_id, class_status=1)
    return {
        "user": current_user_info(db, switched),
        "class": {
            "id": klass.id,
            "class_code": klass.class_code,
            "class_name": klass.class_name,
            "course_name": klass.course_name,
        },
    }


def leave_class(db: Session, current: CurrentUser, *, enrollment_id: int) -> dict:
    enrollment = db.get(ClassEnrollment, enrollment_id)
    if enrollment is None or enrollment.student_id != current.user_id:
        raise AppException(ErrorCode.NOT_FOUND, "入班关系不存在")
    if enrollment.status == 0:
        raise AppException(ErrorCode.ENROLLMENT_INVALID, "尚未加入该班级或已退班")
    enrollment.status = 0
    enrollment.left_at = now_naive()
    active_class_id = current.class_id
    if current.class_id == enrollment.class_id:
        other = (
            db.query(ClassEnrollment)
            .filter(
                ClassEnrollment.student_id == current.user_id,
                ClassEnrollment.status == 1,
                ClassEnrollment.class_id != enrollment.class_id,
            )
            .order_by(ClassEnrollment.id.asc())
            .first()
        )
        active_class_id = other.class_id if other else None
        _set_session_class(current.jti, active_class_id)
    db.commit()
    return {"left": True, "active_class_id": active_class_id}


def remove_from_class(
    db: Session,
    current: CurrentUser,
    *,
    class_id: int,
    student_id: int,
    request_id: str | None = None,
) -> dict:
    require_active_class(db, class_id, current.user_id)
    enrollment = (
        db.query(ClassEnrollment)
        .filter(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.student_id == student_id,
        )
        .one_or_none()
    )
    if enrollment is None:
        raise AppException(ErrorCode.NOT_FOUND, "该学生不在本班")
    if enrollment.status != 0:
        enrollment.status = 0
        enrollment.left_at = now_naive()
        write_audit(
            db,
            actor_role="teacher",
            actor_id=current.user_id,
            target_role="student",
            target_id=student_id,
            class_id=class_id,
            action="enrollment_remove",
            result="success",
            request_id=request_id,
        )
        db.commit()
    return {"removed": True}


def issue_enroll_token(
    db: Session, current: CurrentUser, *, class_id: int, base_url: str
) -> dict:
    require_active_class(db, class_id, current.user_id)
    invite = _current_invite(db, class_id)
    if invite is None:
        raise AppException(ErrorCode.NOT_FOUND, "当前没有有效邀请码，请重置生成")
    token, exp = qr_token_service.issue(class_id, invite.id)
    base = (get_settings().public_web_base_url or base_url or "").rstrip("/")
    join_url = f"{base}/join/scan?token={token}"
    return {
        "token": token,
        "expires_at": datetime.fromtimestamp(exp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "join_url": join_url,
        "qr_svg": qr_service.render_svg(join_url),
    }


def _active_enrollments(db: Session, student_id: int | None) -> list[ClassEnrollment]:
    if not student_id:
        return []
    return (
        db.query(ClassEnrollment)
        .filter(ClassEnrollment.student_id == student_id, ClassEnrollment.status == 1)
        .order_by(ClassEnrollment.id.asc())
        .all()
    )


def _remember_active_class(openid: str, class_id: int) -> None:
    try:
        _redis().setex(
            cache_keys.qq_active_class_key(openid),
            get_settings().qq_active_class_ttl_seconds,
            str(class_id),
        )
    except Exception:  # noqa: BLE001 - QQ 班级缓存失败不阻断消息
        pass


def _read_active_class(openid: str) -> int | None:
    try:
        raw = _redis().get(cache_keys.qq_active_class_key(openid))
        return int(raw) if raw else None
    except Exception:  # noqa: BLE001
        return None


def resolve_qq_class(
    db: Session,
    *,
    openid: str,
    student_id: int | None,
    group_config=None,
) -> int | None:
    """群配置优先 → Redis 激活班级 → 唯一 active enrollment 回退。"""
    if group_config is not None:
        _remember_active_class(openid, group_config.class_id)
        return group_config.class_id
    cached = _read_active_class(openid)
    if cached and any(e.class_id == cached for e in _active_enrollments(db, student_id)):
        return cached
    enrollments = _active_enrollments(db, student_id)
    if len(enrollments) == 1:
        _remember_active_class(openid, enrollments[0].class_id)
        return enrollments[0].class_id
    return None


def set_qq_active_class(db: Session, openid: str, class_id: int) -> None:
    _remember_active_class(openid, class_id)
