"""M-A 学生班级关系路由：入班、扫码、切换、退班、我的班级。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser, get_db, require_student
from app.exceptions import AppException, ErrorCode
from app.middleware import rate_limit
from app.schemas.class_ import EnrollmentCreateRequest, QrEnrollRequest
from app.services import enrollment_service
from app.utils import cache_keys
from app.utils.response import success

router = APIRouter(tags=["enrollments"])
_settings = get_settings()


def _enroll_limit(current: CurrentUser) -> None:
    key = cache_keys.rate_enroll_student_key(current.user_id)
    if not rate_limit.hit(key, _settings.rate_limit_enroll):
        raise AppException(ErrorCode.RATE_LIMITED, "入班操作过于频繁，请稍后再试")


@router.get("/me/classes")
def list_my_classes(
    include_inactive: bool = Query(default=False),
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    return success(
        enrollment_service.list_my_classes(
            db, current, include_inactive=include_inactive
        )
    )


@router.post("/me/enrollments")
def enroll_by_invite(
    payload: EnrollmentCreateRequest,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    _enroll_limit(current)
    return success(
        enrollment_service.enroll_by_invite(
            db,
            current,
            invite_code=payload.invite_code,
            roster_no=payload.roster_no,
        )
    )


@router.post("/me/enrollments/qr")
def enroll_by_qr(
    payload: QrEnrollRequest,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    _enroll_limit(current)
    return success(
        enrollment_service.enroll_by_qr(
            db, current, token=payload.token, confirm=payload.confirm
        )
    )


@router.post("/me/classes/{class_id}/activate")
def activate_class(
    class_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    key = cache_keys.rate_activate_student_key(current.user_id)
    if not rate_limit.hit(key, "30/60"):
        raise AppException(ErrorCode.RATE_LIMITED, "切换班级过于频繁，请稍后再试")
    return success(enrollment_service.activate_class(db, current, class_id=class_id))


@router.delete("/me/enrollments/{enrollment_id}")
def leave_class(
    enrollment_id: int,
    current: CurrentUser = Depends(require_student),
    db: Session = Depends(get_db),
):
    return success(enrollment_service.leave_class(db, current, enrollment_id=enrollment_id))
