"""开发联调账号种子（任务包 46 补充）：给新前端执行方独立沙盒。

派生一个独立教师 + 独立班级 + 独立学生，与演示数据（课程 95/96、演示教师）完全隔离。
生产环境直接拒绝执行；重复执行幂等（已存在则跳过）。

用法（容器内）：
    docker exec sproutlearn-dev-api-1 python scripts/seed_dev_accounts.py
"""

from __future__ import annotations

from app.config import get_settings
from app.database import SessionLocal
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.student import Student
from app.models.teacher import Teacher
from app.utils.security import hash_password
from app.utils.time import now_naive

DEV_PASSWORD = "Dev@12345"

TEACHER_EMAIL = "dev.teacher@example.com"
TEACHER_ACCOUNT = "dev.teacher"
TEACHER_NAME = "开发测试教师"

STUDENT_EMAIL = "dev.student@example.com"
STUDENT_NAME = "开发测试学生"
STUDENT_NO = "DEV001"

# 闸门测试账号：G2（未验证邮箱）/ G3（无激活班级）
UNVERIFIED_EMAIL = "dev.noverify@example.com"
NOCLASS_EMAIL = "dev.noclass@example.com"

CLASS_CODE = "DEV00001"
CLASS_NAME = "开发测试班"
COURSE_NAME = "开发测试课程"

# 第二个沙盒班：用于学生端 activate 切班全链路自测
CLASS_B_CODE = "DEV00002"
CLASS_B_NAME = "开发测试班 B"
CLASS_B_COURSE = "开发测试课程 B"


def _teacher(db) -> Teacher:
    teacher = db.query(Teacher).filter(Teacher.email == TEACHER_EMAIL).first()
    if teacher is not None:
        return teacher
    if db.query(Teacher).filter(Teacher.account == TEACHER_ACCOUNT).first() is not None:
        raise SystemExit(f"账号 {TEACHER_ACCOUNT} 已被占用但不是 {TEACHER_EMAIL}，请人工处理")
    teacher = Teacher(
        account=TEACHER_ACCOUNT,
        password_hash=hash_password(DEV_PASSWORD),
        name=TEACHER_NAME,
        email=TEACHER_EMAIL,
        email_verified=1,
        status=1,
        auth_version=1,
        must_change_password=0,
    )
    db.add(teacher)
    db.flush()
    return teacher


def _klass(db, teacher: Teacher, code: str, name: str, course: str) -> Class:
    klass = db.query(Class).filter(Class.class_code == code).first()
    if klass is not None:
        return klass
    klass = Class(
        class_code=code,
        teacher_id=teacher.id,
        class_name=name,
        course_name=course,
        status=1,
    )
    db.add(klass)
    db.flush()
    return klass


def _student(db) -> Student:
    student = db.query(Student).filter(Student.email == STUDENT_EMAIL).first()
    if student is not None:
        return student
    student = Student(
        class_id=None,
        student_no=STUDENT_NO,
        name=STUDENT_NAME,
        password_hash=hash_password(DEV_PASSWORD),
        email=STUDENT_EMAIL,
        email_verified=1,
        status=1,
        auth_version=1,
        must_change_password=0,
    )
    db.add(student)
    db.flush()
    return student


def _enroll(db, student: Student, klass: Class, roster_no: str) -> ClassEnrollment:
    row = (
        db.query(ClassEnrollment)
        .filter(
            ClassEnrollment.student_id == student.id,
            ClassEnrollment.class_id == klass.id,
        )
        .first()
    )
    if row is not None:
        if row.status != 1:
            row.status = 1
        return row
    row = ClassEnrollment(
        student_id=student.id,
        class_id=klass.id,
        roster_no=roster_no,
        status=1,
        source="dev",
        joined_at=now_naive(),
    )
    db.add(row)
    db.flush()
    return row


def _gate_student(
    db, *, email: str, name: str, student_no: str, email_verified: int
) -> Student:
    """闸门测试专用：无入班关系（G3 40916）或邮箱未验证（G2 40306）。"""
    student = db.query(Student).filter(Student.email == email).first()
    if student is not None:
        return student
    student = Student(
        class_id=None,
        student_no=student_no,
        name=name,
        password_hash=hash_password(DEV_PASSWORD),
        email=email,
        email_verified=email_verified,
        status=1,
        auth_version=1,
        must_change_password=0,
    )
    db.add(student)
    db.flush()
    return student


def main() -> None:
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("production 环境禁止运行开发账号种子脚本")

    db = SessionLocal()
    try:
        teacher = _teacher(db)
        klass = _klass(db, teacher, CLASS_CODE, CLASS_NAME, COURSE_NAME)
        klass_b = _klass(db, teacher, CLASS_B_CODE, CLASS_B_NAME, CLASS_B_COURSE)
        student = _student(db)
        _enroll(db, student, klass, STUDENT_NO)
        _enroll(db, student, klass_b, STUDENT_NO + "B")
        unverified = _gate_student(
            db,
            email=UNVERIFIED_EMAIL,
            name="未验证邮箱学生",
            student_no="DEV002",
            email_verified=0,
        )
        noclass = _gate_student(
            db,
            email=NOCLASS_EMAIL,
            name="无班级学生",
            student_no="DEV003",
            email_verified=1,
        )
        db.commit()
        print(f"teacher    id={teacher.id}  email={TEACHER_EMAIL}")
        print(f"class      id={klass.id}    code={CLASS_CODE}  name={CLASS_NAME}")
        print(f"class B    id={klass_b.id}    code={CLASS_B_CODE}  name={CLASS_B_NAME}")
        print(f"student    id={student.id}  email={STUDENT_EMAIL}")
        print(f"unverified id={unverified.id}  email={UNVERIFIED_EMAIL}  (G2 -> 40306)")
        print(f"noclass    id={noclass.id}  email={NOCLASS_EMAIL}  (G3 -> 40916)")
        print(f"password   {DEV_PASSWORD}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
