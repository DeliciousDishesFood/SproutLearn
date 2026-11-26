"""账号与鉴权业务：教师注册/登录、学生登录、当前用户、登出。"""

from __future__ import annotations

import json

import redis
from loguru import logger
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser
from app.exceptions import AppException, ErrorCode
from app.middleware import rate_limit
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.student import Student
from app.models.teacher import Teacher
from app.repositories.class_repo import ClassRepository
from app.repositories.qq_binding_repo import QqBindingRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.teacher_repo import TeacherRepository
from app.schemas.auth import LoginRequest, TeacherRegisterRequest
from app.services.code_service import generate_class_code  # noqa: F401 - 保持编码服务统一入口
from app.services import growth_service
from app.services.ma_auth_service import mask_email
from app.utils import cache_keys
from app.utils.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    remaining_ttl,
    verify_password,
)
from app.utils.time import fmt_dt, now, now_naive

_settings = get_settings()


def _redis() -> redis.Redis:
    from app.redis_client import get_redis_client

    return get_redis_client()


def issue_token(
    *, user_id: int, role: str, class_id: int | None, auth_version: int = 1
) -> str:
    """签发 JWT 并写入 Redis 会话（TTL = SESSION_IDLE_MINUTES）。"""
    token, jti, _exp = create_access_token(
        user_id=user_id, role=role, class_id=class_id, auth_version=auth_version
    )
    payload = json.dumps(
        {
            "user_id": user_id,
            "role": role,
            "class_id": class_id,
            "auth_version": int(auth_version),
        }
    )
    try:
        _redis().set(cache_keys.session_key(jti), payload, ex=_settings.session_idle_seconds)
    except redis.RedisError as exc:
        logger.error("写入会话失败: {}", exc)
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "依赖服务不可用") from exc
    return token


def register_teacher(db: Session, payload: TeacherRegisterRequest) -> dict:
    """教师注册：新邮箱流程走 M-A；无验证码的旧 account 载荷保持兼容。"""
    legacy = bool(payload.account) and not payload.captcha_id and not payload.email_code
    if not legacy:
        from app.services import ma_auth_service

        return ma_auth_service.register_teacher_email(db, payload)
    repo = TeacherRepository(db)
    if repo.get_by_account(payload.account):
        raise AppException(ErrorCode.ACCOUNT_EXISTS, "账号已存在")
    if payload.email and db.query(Teacher).filter(Teacher.email == payload.email).first():
        raise AppException(ErrorCode.EMAIL_EXISTS, "该邮箱已被注册", data={"reason": "email_taken"})

    teacher = Teacher(
        account=payload.account,
        password_hash=hash_password(payload.password),
        name=payload.name,
        email=payload.email,
        email_verified=1 if payload.email else 0,
        email_verified_at=now_naive() if payload.email else None,
        phone=payload.phone,
        status=1,
        last_login_at=now(),
    )
    db.add(teacher)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(ErrorCode.ACCOUNT_EXISTS, "账号已存在") from exc
    except Exception:
        db.rollback()
        raise

    db.refresh(teacher)
    token = issue_token(user_id=teacher.id, role="teacher", class_id=None)
    return {
        "token": token,
        "must_bind_email": not bool(teacher.email_verified),
        "must_change_password": bool(teacher.must_change_password),
        "user": {
            "id": teacher.id,
            "role": "teacher",
            "name": teacher.name,
            "account": teacher.account,
            "email": mask_email(teacher.email),
            "email_verified": bool(teacher.email_verified),
            "must_bind_email": not bool(teacher.email_verified),
        },
    }


def _login_teacher(db: Session, payload: LoginRequest) -> dict:
    repo = TeacherRepository(db)
    account = (payload.account or "").lower()
    fail_key = cache_keys.login_fail_key(account)
    if rate_limit.is_failure_blocked(fail_key, _settings.rate_limit_login):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁，请稍后再试")

    teacher = repo.get_by_account(account)
    if teacher is None:
        burn_password_check(payload.password)
        rate_limit.record_failure(fail_key, _settings.rate_limit_login)
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")

    if not verify_password(payload.password, teacher.password_hash) or teacher.status != 1:
        rate_limit.record_failure(fail_key, _settings.rate_limit_login)
        if teacher.status != 1:
            raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用")
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")

    rate_limit.clear_failure(fail_key)
    teacher.last_login_at = now()
    db.commit()
    token = issue_token(
        user_id=teacher.id,
        role="teacher",
        class_id=None,
        auth_version=teacher.auth_version,
    )
    return {
        "token": token,
        "must_change_password": bool(teacher.must_change_password),
        "must_bind_email": not bool(teacher.email_verified),
        "user": {
            "id": teacher.id,
            "role": "teacher",
            "name": teacher.name,
            "account": teacher.account,
            "email": mask_email(teacher.email),
            "email_verified": bool(teacher.email_verified),
            "must_bind_email": not bool(teacher.email_verified),
            "must_change_password": bool(teacher.must_change_password),
        },
    }


def _login_student(db: Session, payload: LoginRequest) -> dict:
    class_repo = ClassRepository(db)
    student_repo = StudentRepository(db)
    class_code = (payload.class_code or "").upper()
    student_no = (payload.student_no or "").strip()
    fail_key = cache_keys.login_fail_key(f"{class_code}:{student_no}")
    if rate_limit.is_failure_blocked(fail_key, _settings.rate_limit_login):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁，请稍后再试")

    klass = class_repo.get_by_code(class_code)
    if klass is not None and klass.status != 1:
        raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档，暂停学生登录")
    student = None
    if klass is not None and klass.status == 1:
        student = student_repo.get_by_class_and_no(klass.id, student_no)

    if student is None:
        burn_password_check(payload.password)
        rate_limit.record_failure(fail_key, _settings.rate_limit_login)
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")

    if not verify_password(payload.password, student.password_hash) or student.status != 1:
        rate_limit.record_failure(fail_key, _settings.rate_limit_login)
        if student.status != 1:
            raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用，请联系老师")
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")

    rate_limit.clear_failure(fail_key)
    student.last_login_at = now()
    growth_service.apply_login(db, student.id)
    db.commit()
    token = issue_token(
        user_id=student.id,
        role="student",
        class_id=klass.id,
        auth_version=student.auth_version,
    )
    return {
        "token": token,
        "must_change_password": bool(student.must_change_password),
        "must_bind_email": not bool(student.email_verified),
        "user": {
            "id": student.id,
            "role": "student",
            "name": student.name,
            "email": mask_email(student.email),
            "email_verified": bool(student.email_verified),
            "must_bind_email": not bool(student.email_verified),
            "class_id": klass.id,
            "class_code": klass.class_code,
            "student_no": student.student_no,
        },
    }


def login(db: Session, payload: LoginRequest) -> dict:
    """教师/学生共用登录入口；邮箱登录走 M-A，旧标识保持兼容。"""
    if payload.email:
        from app.services import ma_auth_service

        return ma_auth_service.login_email(db, payload)
    if payload.role == "teacher":
        return _login_teacher(db, payload)
    return _login_student(db, payload)


def current_user_info(db: Session, current: CurrentUser) -> dict:
    """API-04 当前用户信息；邮箱只返回掩码，班级取自会话/active enrollment。"""
    if current.role == "teacher":
        teacher = TeacherRepository(db).get(current.user_id)
        if teacher is None or teacher.status != 1:
            raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期")
        return {
            "id": teacher.id,
            "role": "teacher",
            "name": teacher.name,
            "account": teacher.account,
            "email": mask_email(teacher.email),
            "email_verified": bool(teacher.email_verified),
            "must_bind_email": not bool(teacher.email_verified),
            "created_at": fmt_dt(teacher.created_at),
            "must_change_password": bool(teacher.must_change_password),
        }

    student = db.get(Student, current.user_id)
    if student is None or student.status != 1:
        raise AppException(ErrorCode.SESSION_EXPIRED, "登录已过期")
    active_class_id = current.class_id or student.class_id
    klass = db.get(Class, active_class_id) if active_class_id else None
    if klass is not None and klass.status != 1:
        klass = None
    enrollment = None
    if klass is not None:
        enrollment = (
            db.query(ClassEnrollment)
            .filter(
                ClassEnrollment.student_id == student.id,
                ClassEnrollment.class_id == klass.id,
                ClassEnrollment.status == 1,
            )
            .first()
        )
    binding = QqBindingRepository(db).get_active_by_student(student.id)
    classes_count = (
        db.query(ClassEnrollment)
        .filter(ClassEnrollment.student_id == student.id, ClassEnrollment.status == 1)
        .count()
    )
    return {
        "id": student.id,
        "role": "student",
        "name": student.name,
        "email": mask_email(student.email),
        "email_verified": bool(student.email_verified),
        "must_bind_email": not bool(student.email_verified),
        "class_id": klass.id if klass else None,
        "class_code": klass.class_code if klass else None,
        "class_name": klass.class_name if klass else None,
        "student_no": enrollment.roster_no if enrollment else student.student_no,
        "classes_count": classes_count,
        "level": student.level,
        "xp_total": student.xp_total,
        "must_change_password": bool(student.must_change_password),
        "qq_bound": binding is not None,
    }


def logout(current: CurrentUser) -> None:
    """删除会话并写黑名单；重复登出不报错（幂等）。"""
    _logout_jti(current.jti, current.exp)


def logout_claims(payload: dict) -> None:
    """幂等登出入口：只依赖已验证的 JWT claims，不要求会话仍存在。"""
    _logout_jti(str(payload.get("jti")), int(payload.get("exp", 0)))


def _logout_jti(jti: str, exp: int) -> None:
    ttl = remaining_ttl(exp)
    try:
        client = _redis()
        client.delete(cache_keys.session_key(jti))
        if ttl > 0:
            client.set(cache_keys.jwt_blacklist_key(jti), "1", ex=ttl)
    except redis.RedisError as exc:
        logger.error("登出时 Redis 不可用: {}", exc)
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "依赖服务不可用") from exc
