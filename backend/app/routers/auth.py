"""鉴权路由：教师注册、登录、登出、当前用户。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser, get_current_user, get_token_claims_optional
from app.database import get_db
from app.middleware import rate_limit
from app.middleware.rate_limit import client_ip
from app.schemas.auth import (
    EmailBindRequest,
    EmailCodeRequest,
    EmailRebindRequest,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetRequest,
    StudentRegisterRequest,
    TeacherAccountLoginRequest,
    TeacherRegisterRequest,
)
from app.services import auth_service, captcha_service, ma_auth_service, password_service
from app.utils import cache_keys
from app.utils.response import success

router = APIRouter(prefix="/auth", tags=["auth"])
_settings = get_settings()


@router.post("/teacher/register")
def register_teacher(payload: TeacherRegisterRequest, request: Request, db: Session = Depends(get_db)):
    """API-01 教师注册：限流 → 唯一校验 → 建号 → 签发会话。"""
    rate_limit.enforce(
        cache_keys.rate_login_key(client_ip(request)), _settings.rate_limit_login
    )
    return success(auth_service.register_teacher(db, payload))


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """统一邮箱登录：角色由邮箱唯一命中判定，不接收 role/class_code。"""
    rate_limit.enforce(
        cache_keys.rate_login_key(client_ip(request)), _settings.rate_limit_login
    )
    return success(auth_service.login(db, payload))


@router.post("/teacher/login")
def teacher_account_login(
    payload: TeacherAccountLoginRequest, request: Request, db: Session = Depends(get_db)
):
    """教师旧账号登录专用；学生无此入口。"""
    rate_limit.enforce(
        cache_keys.rate_login_key(client_ip(request)), _settings.rate_limit_login
    )
    return success(auth_service.login_teacher_account(db, payload))


@router.post("/logout")
def logout(payload: dict | None = Depends(get_token_claims_optional)):
    """API-03 登出：合法 token 删会话/写黑名单；无 token/坏 token/重复也 200。"""
    if payload:
        auth_service.logout_claims(payload)
    return success(None)


@router.get("/captcha")
def get_captcha(request: Request):
    return success(captcha_service.issue(ip=client_ip(request)))


@router.post("/email-code")
def send_email_code(payload: EmailCodeRequest, request: Request, db: Session = Depends(get_db)):
    return success(ma_auth_service.send_email_code(db, payload, ip=client_ip(request)))


@router.post("/student/register")
def register_student_ma(payload: StudentRegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit.enforce(cache_keys.rate_login_key(client_ip(request)), _settings.rate_limit_login)
    return success(ma_auth_service.register_student(db, payload))


@router.post("/email/bind")
def bind_email(
    payload: EmailBindRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return success(ma_auth_service.bind_email(db, current, payload))


@router.post("/email/rebind")
def rebind_email(
    payload: EmailRebindRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return success(ma_auth_service.rebind_email(db, current, payload))


@router.post("/password/reset")
def reset_password(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit.enforce(cache_keys.rate_login_key(client_ip(request)), _settings.rate_limit_login)
    return success(ma_auth_service.reset_password(db, payload))


@router.post("/password/change")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """v1.4 自助改密：校验当前密码；成功后 auth_version+1，旧 token 全部失效。"""
    return success(
        password_service.change_password(
            db, current, payload, request_id=getattr(request.state, "request_id", None)
        )
    )


@router.get("/me")
def me(current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """API-04 当前用户信息（教师/学生字段不同）。"""
    return success(auth_service.current_user_info(db, current))
