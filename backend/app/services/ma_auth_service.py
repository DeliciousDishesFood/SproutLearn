"""M-A 认证域：邮箱注册/登录、邮箱验证码、绑定换绑与密码重置。"""

from __future__ import annotations

from sqlalchemy import func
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
from app.schemas.auth import (
    EmailBindRequest,
    EmailRebindRequest,
    EmailCodeRequest,
    LoginRequest,
    PasswordResetRequest,
    StudentRegisterRequest,
    TeacherRegisterRequest,
)
from app.services import captcha_service, email_code_service
from app.utils import cache_keys
from app.utils.security import burn_password_check, hash_password, verify_password
from app.utils.time import now, now_naive

REGISTER_PURPOSES = {"register_student", "register_teacher"}


def mask_email(email: str | None) -> str | None:
    value = (email or "").strip()
    if not value or "@" not in value:
        return None
    local, domain = value.split("@", 1)
    return f"{local[:1] or '*'}***@{domain}"


def find_email_owner(db: Session, email: str) -> tuple[str, int] | None:
    value = email.strip().lower()
    teacher = db.query(Teacher).filter(func.lower(Teacher.email) == value).first()
    if teacher is not None:
        return "teacher", teacher.id
    student = db.query(Student).filter(func.lower(Student.email) == value).first()
    if student is not None:
        return "student", student.id
    return None


def _email_taken(email: str, *, already_bound: bool = False) -> AppException:
    if already_bound:
        return AppException(
            ErrorCode.EMAIL_EXISTS,
            "该账号已绑定邮箱，请使用换绑邮箱",
            data={"reason": "already_bound"},
        )
    return AppException(
        ErrorCode.EMAIL_EXISTS,
        "该邮箱已被注册",
        data={"reason": "email_taken"},
    )


def _verify_captcha(payload, *, required: bool = True) -> None:
    if not payload.captcha_id or not payload.captcha_code:
        if required:
            raise AppException(ErrorCode.VALIDATION_ERROR, "图形验证码不能为空", http_status=400)
        return
    captcha_service.verify(payload.captcha_id, payload.captcha_code)


def _verify_email_code(email: str, purpose: str, code: str | None) -> None:
    if not code:
        raise AppException(ErrorCode.VALIDATION_ERROR, "邮箱验证码不能为空", http_status=400)
    email_code_service.verify(email, purpose, code)


def _student_class(db: Session, student: Student) -> Class | None:
    enrollment = (
        db.query(ClassEnrollment)
        .filter(
            ClassEnrollment.student_id == student.id,
            ClassEnrollment.status == 1,
        )
        .order_by(ClassEnrollment.joined_at.asc(), ClassEnrollment.id.asc())
        .first()
    )
    if enrollment is not None:
        klass = db.get(Class, enrollment.class_id)
        if klass is not None and klass.status == 1:
            return klass
    if student.class_id:
        klass = db.get(Class, student.class_id)
        if klass is not None and klass.status == 1:
            return klass
    return None


def _student_payload(db: Session, student: Student) -> dict:
    klass = _student_class(db, student)
    enrollment = (
        db.query(ClassEnrollment)
        .filter(ClassEnrollment.student_id == student.id, ClassEnrollment.status == 1)
        .first()
    )
    roster_no = enrollment.roster_no if enrollment else student.student_no
    return {
        "id": student.id,
        "role": "student",
        "name": student.name,
        "email": mask_email(student.email),
        "email_verified": bool(student.email_verified),
        "must_bind_email": not bool(student.email_verified),
        "must_change_password": bool(student.must_change_password),
        "class_id": klass.id if klass else None,
        "class_code": klass.class_code if klass else None,
        "class_name": klass.class_name if klass else None,
        "student_no": roster_no,
        "level": student.level,
        "xp_total": student.xp_total,
        "classes_count": db.query(ClassEnrollment)
        .filter(ClassEnrollment.student_id == student.id, ClassEnrollment.status == 1)
        .count(),
    }


def _teacher_payload(teacher: Teacher) -> dict:
    return {
        "id": teacher.id,
        "role": "teacher",
        "name": teacher.name,
        "account": teacher.account,
        "email": mask_email(teacher.email),
        "email_verified": bool(teacher.email_verified),
        "must_bind_email": not bool(teacher.email_verified),
        "must_change_password": bool(teacher.must_change_password),
    }


def _issue(db: Session, user, role: str) -> str:
    from app.services.auth_service import issue_token

    class_id = None
    if role == "student":
        klass = _student_class(db, user)
        class_id = klass.id if klass else None
    return issue_token(
        user_id=user.id, role=role, class_id=class_id, auth_version=user.auth_version
    )


def register_student(db: Session, payload: StudentRegisterRequest) -> dict:
    _verify_captcha(payload)
    if find_email_owner(db, payload.email) is not None:
        raise _email_taken(payload.email)
    _verify_email_code(payload.email, "register_student", payload.email_code)
    student = Student(
        class_id=None,
        student_no=None,
        name=payload.name,
        password_hash=hash_password(payload.password),
        email=payload.email,
        email_verified=1,
        email_verified_at=now_naive(),
        xp_total=0,
        level=1,
        status=1,
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _email_taken(payload.email) from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(student)
    token = _issue(db, student, "student")
    return {
        "token": token,
        "must_bind_email": False,
        "must_change_password": bool(student.must_change_password),
        "user": _student_payload(db, student),
    }


def register_teacher_email(db: Session, payload: TeacherRegisterRequest) -> dict:
    if not payload.email:
        raise AppException(ErrorCode.VALIDATION_ERROR, "邮箱不能为空", http_status=400)
    _verify_captcha(payload)
    if find_email_owner(db, payload.email) is not None:
        raise _email_taken(payload.email)
    _verify_email_code(payload.email, "register_teacher", payload.email_code)
    teacher = Teacher(
        account=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name,
        email=payload.email,
        email_verified=1,
        email_verified_at=now_naive(),
        phone=payload.phone,
        status=1,
        last_login_at=now(),
    )
    db.add(teacher)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if find_email_owner(db, payload.email) is not None:
            raise _email_taken(payload.email) from exc
        raise AppException(ErrorCode.ACCOUNT_EXISTS, "账号已存在") from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(teacher)
    token = _issue(db, teacher, "teacher")
    return {
        "token": token,
        "must_bind_email": False,
        "must_change_password": False,
        "user": _teacher_payload(teacher),
    }


def send_email_code(db: Session, payload: EmailCodeRequest, *, ip: str | None = None) -> dict:
    _verify_captcha(payload)
    owner = find_email_owner(db, payload.email)
    if payload.purpose in REGISTER_PURPOSES:
        if owner is not None:
            raise _email_taken(payload.email)
        deliver = True
    elif payload.purpose in {"bind_legacy", "rebind_email"}:
        deliver = True
    else:
        deliver = owner is not None
    email_code_service.send(
        payload.email, payload.purpose, ip=ip, deliver=deliver
    )
    settings = get_settings()
    return {
        "expires_in": settings.email_code_ttl_seconds,
        "cooldown_seconds": settings.email_code_cooldown_seconds,
    }


def login_email(db: Session, payload: LoginRequest) -> dict:
    if not payload.email:
        raise AppException(ErrorCode.VALIDATION_ERROR, "邮箱不能为空", http_status=400)
    _verify_captcha(payload)
    email = payload.email
    fail_key = cache_keys.login_fail_key(email)
    if rate_limit.is_failure_blocked(fail_key, get_settings().rate_limit_login):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁，请稍后再试")
    if payload.role == "teacher":
        teacher = db.query(Teacher).filter(func.lower(Teacher.email) == email).first()
        if teacher is None:
            teacher = db.query(Teacher).filter(func.lower(Teacher.account) == email).first()
        if teacher is None:
            burn_password_check(payload.password)
            rate_limit.record_failure(fail_key, get_settings().rate_limit_login)
            raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")
        if not verify_password(payload.password, teacher.password_hash):
            rate_limit.record_failure(fail_key, get_settings().rate_limit_login)
            raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")
        if teacher.status != 1:
            raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用")
        rate_limit.clear_failure(fail_key)
        teacher.last_login_at = now()
        db.commit()
        token = _issue(db, teacher, "teacher")
        return {
            "token": token,
            "must_change_password": bool(teacher.must_change_password),
            "must_bind_email": not bool(teacher.email_verified),
            "user": _teacher_payload(teacher),
        }

    student = db.query(Student).filter(func.lower(Student.email) == email).first()
    if student is None:
        burn_password_check(payload.password)
        rate_limit.record_failure(fail_key, get_settings().rate_limit_login)
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")
    if not verify_password(payload.password, student.password_hash):
        rate_limit.record_failure(fail_key, get_settings().rate_limit_login)
        raise AppException(ErrorCode.BAD_CREDENTIALS, "账号或密码错误")
    if student.status != 1:
        raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用")
    rate_limit.clear_failure(fail_key)
    student.last_login_at = now()
    from app.services import growth_service

    growth_service.apply_login(db, student.id)
    db.commit()
    token = _issue(db, student, "student")
    return {
        "token": token,
        "must_change_password": bool(student.must_change_password),
        "must_bind_email": not bool(student.email_verified),
        "user": _student_payload(db, student),
    }


def _current_user(db: Session, current: CurrentUser):
    return (
        db.get(Teacher, current.user_id)
        if current.role == "teacher"
        else db.get(Student, current.user_id)
    )


def bind_email(
    db: Session, current: CurrentUser, payload: EmailBindRequest
) -> dict:
    user = _current_user(db, current)
    if user is None or user.status != 1:
        raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用")
    if not verify_password(payload.password, user.password_hash):
        raise AppException(ErrorCode.BAD_CREDENTIALS, "当前密码错误")
    if bool(user.email_verified):
        raise _email_taken(payload.email, already_bound=True)
    owner = find_email_owner(db, payload.email)
    if owner is not None and not (owner[0] == current.role and owner[1] == current.user_id):
        raise _email_taken(payload.email)
    _verify_captcha(payload)
    _verify_email_code(payload.email, "bind_legacy", payload.email_code)
    user.email = payload.email
    user.email_verified = 1
    user.email_verified_at = now_naive()
    if current.role == "student":
        student: Student = user
        if student.class_id:
            exists = (
                db.query(ClassEnrollment)
                .filter(
                    ClassEnrollment.student_id == student.id,
                    ClassEnrollment.class_id == student.class_id,
                )
                .first()
            )
            if exists is None:
                db.add(
                    ClassEnrollment(
                        student_id=student.id,
                        class_id=student.class_id,
                        roster_no=student.student_no,
                        status=1 if student.status == 1 else 0,
                        source="migration",
                        joined_at=student.created_at or now_naive(),
                    )
                )
    db.commit()
    db.refresh(user)
    user_payload = _teacher_payload(user) if current.role == "teacher" else _student_payload(db, user)
    return {"user": user_payload, "must_bind_email": False}


def rebind_email(
    db: Session, current: CurrentUser, payload: EmailRebindRequest
) -> dict:
    user = _current_user(db, current)
    if user is None or user.status != 1:
        raise AppException(ErrorCode.ACCOUNT_DISABLED, "账号已停用")
    if not verify_password(payload.password, user.password_hash):
        raise AppException(ErrorCode.BAD_CREDENTIALS, "当前密码错误")
    if (user.email or "").strip().lower() == payload.new_email:
        raise _email_taken(payload.new_email, already_bound=True)
    owner = find_email_owner(db, payload.new_email)
    if owner is not None and not (owner[0] == current.role and owner[1] == current.user_id):
        raise _email_taken(payload.new_email)
    _verify_captcha(payload)
    _verify_email_code(payload.new_email, "rebind_email", payload.email_code)
    user.email = payload.new_email
    user.email_verified = 1
    user.email_verified_at = now_naive()
    user.auth_version = int(user.auth_version or 1) + 1
    db.commit()
    db.refresh(user)
    token = _issue(db, user, current.role)
    user_payload = _teacher_payload(user) if current.role == "teacher" else _student_payload(db, user)
    return {"email": mask_email(payload.new_email), "email_verified": True, "token": token, "user": user_payload}


def reset_password(db: Session, payload: PasswordResetRequest) -> dict:
    _verify_captcha(payload)
    owner = find_email_owner(db, payload.email)
    if owner is None:
        return {"reset": True}
    _verify_email_code(payload.email, "reset_password", payload.email_code)
    role, user_id = owner
    user = db.get(Teacher, user_id) if role == "teacher" else db.get(Student, user_id)
    if user is None:
        return {"reset": True}
    user.password_hash = hash_password(payload.new_password)
    user.auth_version = int(user.auth_version or 1) + 1
    user.must_change_password = 0
    db.commit()
    return {"reset": True}


def bind_required(current: CurrentUser) -> bool:
    return bool(getattr(current, "must_bind_email", False))
