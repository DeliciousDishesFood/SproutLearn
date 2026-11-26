"""FastAPI 依赖注入：JWT + Redis 会话鉴权、角色校验、机器人密钥校验。"""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass

import redis
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from loguru import logger
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.exceptions import ErrorCode, AppException
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.student import Student
from app.models.teacher import Teacher
from app.redis_client import get_redis_client
from app.utils import cache_keys
from app.utils.security import (
    TokenExpiredError,
    TokenInvalidError,
    decode_access_token,
)

_bearer = HTTPBearer(auto_error=False)
ALLOWED_WHEN_PASSWORD_CHANGE = {
    "/api/v1/auth/me",
    "/api/v1/auth/password/change",
    "/api/v1/auth/logout",
    "/api/v1/auth/email/bind",
}
ALLOWED_WHEN_EMAIL_BIND = {
    "/api/v1/auth/me",
    "/api/v1/auth/email/bind",
    "/api/v1/auth/password/change",
    "/api/v1/auth/logout",
    "/api/v1/auth/captcha",
    "/api/v1/auth/email-code",
}
G3_ESCAPE_EXACT = {
    "/api/v1/auth/me",
    "/api/v1/auth/logout",
    "/api/v1/auth/email/bind",
    "/api/v1/auth/email/rebind",
    "/api/v1/auth/password/change",
    "/api/v1/me/classes",
    "/api/v1/me/enrollments",
    "/api/v1/me/enrollments/qr",
}


def is_g3_escape(path: str) -> bool:
    """精确路径 + 显式动态段；不使用通配/正则。"""
    if path in G3_ESCAPE_EXACT:
        return True
    enroll_prefix = "/api/v1/me/enrollments/"
    if path.startswith(enroll_prefix) and path[len(enroll_prefix):].isdigit():
        return True
    class_prefix = "/api/v1/me/classes/"
    if path.startswith(class_prefix):
        rest = path[len(class_prefix):]
        parts = rest.split("/")
        return len(parts) == 2 and parts[0].isdigit() and parts[1] == "activate"
    return False


@dataclass
class CurrentUser:
    """鉴权后的请求用户上下文（来自 JWT + Redis 会话）。"""

    user_id: int
    role: str
    class_id: int | None
    jti: str
    exp: int
    auth_version: int = 1
    must_change_password: bool = False
    must_bind_email: bool = False
    email_verified: bool = False
    class_status: int = 1


def _redis_error(exc: Exception) -> AppException:
    logger.error("Redis 不可用，鉴权失败: {}", exc)
    return AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "依赖服务不可用", data=None)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """签名/黑名单/Redis 会话 → 数据库 auth_version/status/强制改密。"""
    if credentials is None or not credentials.credentials:
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录")

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenExpiredError as exc:
        raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期") from exc
    except TokenInvalidError as exc:
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录") from exc

    jti = payload.get("jti")
    subject = payload.get("sub")
    if not jti or not subject:
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录")

    client = get_redis_client()
    try:
        if client.get(cache_keys.jwt_blacklist_key(jti)):
            raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期")
        raw_session = client.get(cache_keys.session_key(jti))
        if not raw_session:
            raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期")
        try:
            session = json.loads(raw_session)
        except (TypeError, ValueError) as exc:
            raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期") from exc
        if str(session.get("user_id")) != str(subject) or session.get("role") != payload.get("role"):
            raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期")
        # 滑动过期：每次鉴权刷新 TTL
        client.expire(cache_keys.session_key(jti), get_settings().session_idle_seconds)
    except redis.RedisError as exc:
        raise _redis_error(exc) from exc

    current = CurrentUser(
        user_id=int(subject),
        role=str(session.get("role")),
        class_id=session.get("class_id"),
        jti=jti,
        exp=int(payload.get("exp", 0)),
        auth_version=int(payload.get("auth_version", 0) or 0),
    )

    # Redis 只是缓存；数据库的版本/状态是最终依据
    user = (
        db.get(Teacher, current.user_id)
        if current.role == "teacher"
        else db.get(Student, current.user_id)
    )
    if user is None or getattr(user, "status", 0) != 1:
        raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用，请联系老师或管理员")
    db_version = int(getattr(user, "auth_version", 1) or 1)
    session_version = int(session.get("auth_version", 0) or 0)
    if current.auth_version != db_version or session_version != db_version:
        raise AppException(ErrorCode.SESSION_EXPIRED, "登录已失效，请重新登录")
    current.auth_version = db_version
    current.must_change_password = bool(getattr(user, "must_change_password", 0))
    current.email_verified = bool(getattr(user, "email_verified", 0))
    current.must_bind_email = not current.email_verified
    if current.must_change_password and request.url.path not in ALLOWED_WHEN_PASSWORD_CHANGE:
        raise AppException(
            ErrorCode.PASSWORD_CHANGE_REQUIRED,
            "首次登录或密码已被重置，请先修改密码",
        )
    if current.must_bind_email and request.url.path not in ALLOWED_WHEN_EMAIL_BIND:
        raise AppException(ErrorCode.EMAIL_BIND_REQUIRED, "请先绑定邮箱")
    if current.role == "student":
        escape_g3 = is_g3_escape(request.url.path)
        if current.class_id:
            klass = db.get(Class, current.class_id)
            current.class_status = int(klass.status) if klass else 0
            enrollment = (
                db.query(ClassEnrollment.id)
                .filter(
                    ClassEnrollment.student_id == current.user_id,
                    ClassEnrollment.class_id == current.class_id,
                    ClassEnrollment.status == 1,
                )
                .first()
            )
            if not escape_g3:
                if current.class_status != 1:
                    raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档，仅可查看历史数据")
                if enrollment is None:
                    raise AppException(
                        ErrorCode.ENROLLMENT_INVALID, "尚未加入该班级或已退班"
                    )
        elif not escape_g3:
            raise AppException(ErrorCode.ENROLLMENT_INVALID, "尚未加入班级，请先加入班级")

    request.state.user_id = current.user_id
    request.state.class_id = current.class_id
    return current


def get_token_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    """仅校验 JWT 签名/过期，不要求 Redis 会话；供幂等登出使用。"""
    if credentials is None or not credentials.credentials:
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录")
    try:
        payload = decode_access_token(credentials.credentials)
    except TokenExpiredError as exc:
        raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期") from exc
    except TokenInvalidError as exc:
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录") from exc
    if not payload.get("jti") or not payload.get("sub"):
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录")
    return payload


def get_token_claims_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict | None:
    """登出用：无 token/坏 token 也返回 None，由路由按幂等成功处理。"""
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = decode_access_token(credentials.credentials)
    except (TokenExpiredError, TokenInvalidError):
        return None
    if not payload.get("jti") or not payload.get("sub"):
        return None
    return payload


def require_teacher(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """教师角色依赖；学生调用教师接口返回 40301。"""
    if current.role != "teacher":
        raise AppException(ErrorCode.ROLE_FORBIDDEN, "角色无权限")
    return current


def require_student(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """学生角色依赖；教师调用学生接口返回 40301。"""
    if current.role != "student":
        raise AppException(ErrorCode.ROLE_FORBIDDEN, "角色无权限")
    return current


def require_student_class_context(
    current: CurrentUser = Depends(require_student),
) -> CurrentUser:
    """需要班级上下文的业务路由显式依赖；NULL 统一 40916。"""
    if not current.class_id:
        raise AppException(ErrorCode.ENROLLMENT_INVALID, "尚未加入班级，请先加入班级")
    return current


def require_bot_secret(
    x_bot_secret: str | None = Header(default=None, alias="X-Bot-Secret"),
) -> None:
    """QQ 机器人回调鉴权：X-Bot-Secret 必须等于 BOT_SHARED_SECRET。"""
    expected = get_settings().bot_shared_secret
    if not expected or not x_bot_secret or not secrets.compare_digest(x_bot_secret, expected):
        raise AppException(ErrorCode.UNAUTHORIZED, "未登录")


__all__ = [
    "CurrentUser",
    "get_current_user",
    "get_token_claims",
    "require_teacher",
    "require_student",
    "require_bot_secret",
    "get_db",
]
