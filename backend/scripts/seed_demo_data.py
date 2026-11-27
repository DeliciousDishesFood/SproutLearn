"""演示数据种子（仅限 dev/test；production 直接拒绝）。

演示数据，禁止用于生产。全部业务写入走 service 层；仅对 @example.com 演示学生
补 email_verified 标记，不伪造真实邮箱。
"""

from __future__ import annotations

import json
from datetime import timedelta

from app.config import get_settings
from app.database import SessionLocal
from app.deps import CurrentUser
from app.models.attempt import Attempt
from app.models.class_ import Class
from app.models.class_invite import ClassInvite
from app.models.paper import Paper
from app.models.notification import Notification
from app.models.question import Question
from app.models.student import Student
from app.models.teacher import Teacher
from app.schemas.attempt import AnswerSaveRequest
from app.schemas.auth import StudentJoinRequest
from app.schemas.class_ import ClassCreateRequest
from app.schemas.paper import PaperCreateRequest
from app.services import attempt_service, class_service, growth_service, notification_service, paper_service, question_service
from app.utils.time import now_naive

DEMO_PASSWORD = "Demo@12345"
COURSES = [
    ("演示课程 A · 计算机基础", "演示班 A"),
    ("演示课程 B · 网络技术", "演示班 B"),
]


def _teacher(db) -> Teacher:
    teacher = (
        db.query(Teacher)
        .filter(Teacher.email_verified == 1, Teacher.status == 1)
        .order_by(Teacher.id.asc())
        .first()
    )
    if teacher is None:
        teacher = db.query(Teacher).order_by(Teacher.id.asc()).first()
    if teacher is None:
        raise SystemExit("没有教师账号，无法生成演示数据")
    return teacher


def _ctx(user_id: int, role: str, class_id: int | None = None) -> CurrentUser:
    return CurrentUser(
        user_id=user_id, role=role, class_id=class_id, jti="seed", exp=0, auth_version=1
    )


def _find_or_create_class(db, teacher: Teacher, course: str, name: str) -> dict:
    existing = (
        db.query(Class)
        .filter(Class.teacher_id == teacher.id, Class.class_name == name)
        .first()
    )
    if existing is not None:
        invite = (
            db.query(ClassInvite)
            .filter(ClassInvite.class_id == existing.id, ClassInvite.status == 1)
            .order_by(ClassInvite.id.desc())
            .first()
        )
        if invite is None:
            invite = class_service.reset_invite_code(db, _ctx(teacher.id, "teacher", existing.id), existing.id)
            code = invite["invite_code"]
        else:
            code = invite.code
        return {"id": existing.id, "class_name": existing.class_name, "course_name": existing.course_name, "invite_code": code}
    return class_service.create_class(
        db, _ctx(teacher.id, "teacher"), ClassCreateRequest(class_name=name, course_name=course)
    )


def _ensure_students(db, teacher: Teacher, klass: dict, start: int) -> list[Student]:
    students = []
    for offset in range(5):
        no = f"D{start + offset:03d}"
        email = f"demo.stu{start + offset:03d}@example.com"
        student = db.query(Student).filter(Student.email == email).first()
        if student is None:
            joined = class_service.join_class(
                db,
                StudentJoinRequest(
                    invite_code=klass["invite_code"],
                    student_no=no,
                    name=f"演示学生{start + offset:03d}",
                    password=DEMO_PASSWORD,
                ),
            )
            student = db.get(Student, joined["user"]["id"])
            student.email = email
            student.email_verified = 1
            student.email_verified_at = now_naive()
            db.commit()
        students.append(student)
    return students


def _seed_questions(db, teacher: Teacher, class_id: int) -> list[int]:
    existing = (
        db.query(Question)
        .filter(Question.class_id == class_id, Question.stem.like("演示题%"))
        .order_by(Question.id.asc())
        .all()
    )
    if existing:
        return [item.id for item in existing]
    rows = [
        {
            "type": "judge",
            "stem": f"演示题 {i}：HTTP 是无状态协议。",
            "answer": True,
            "difficulty": "easy",
            "knowledge_tag": "演示",
        }
        for i in range(1, 6)
    ]
    preview = question_service.preview_import(
        db,
        _ctx(teacher.id, "teacher", class_id),
        class_id=class_id,
        content=json.dumps(rows, ensure_ascii=False).encode("utf-8"),
        filename="demo_questions.json",
    )
    committed = question_service.commit_import(
        db,
        _ctx(teacher.id, "teacher", class_id),
        class_id=class_id,
        token=preview["token"],
        content=None,
        filename=None,
    )
    return committed["question_ids"]


def _seed_papers(db, teacher: Teacher, klass: dict, students: list[Student], question_ids: list[int]) -> int:
    made = 0
    for i in range(1, 4):
        title = f"{klass['class_name']}作业{i}"
        existing = (
            db.query(Paper)
            .filter(Paper.class_id == klass["id"], Paper.title == title)
            .first()
        )
        if existing is not None:
            paper_id = existing.id
        else:
            paper = paper_service.create_paper(
                db,
                _ctx(teacher.id, "teacher", klass["id"]),
                class_id=klass["id"],
                payload=PaperCreateRequest(
                    title=title,
                    mode="fixed",
                    kind="homework",
                    question_ids=question_ids,
                    due_at=now_naive() + timedelta(days=7),
                ),
            )
            paper_id = paper["id"]
            paper_service.publish_paper(
                db, _ctx(teacher.id, "teacher", klass["id"]), paper_id=paper_id
            )
            made += 1
        # 教师通知补齐（历史 seed 在教师通知上线前生成）
        exists_teacher = db.query(Notification).filter(
            Notification.recipient_role == "teacher",
            Notification.recipient_id == teacher.id,
            Notification.type == "paper_published",
        ).all()
        if not any((n.payload_json or {}).get("paper_id") == paper_id for n in exists_teacher):
            notification_service.add(
                db,
                recipient_role="teacher",
                recipient_id=teacher.id,
                class_id=klass["id"],
                type="paper_published",
                title=f"新作业：{title}",
                body="演示作业已发布",
                target_path=f"/teacher/papers/{paper_id}",
                payload={"paper_id": paper_id},
            )
            db.commit()
        # 前两份作业给前 3 名学生生成已提交作答
        for student in students[:3] if i <= 2 else []:
            duplicate = db.query(Attempt.id).filter(
                Attempt.paper_id == paper_id, Attempt.student_id == student.id
            ).first()
            if duplicate:
                continue
            current = _ctx(student.id, "student", klass["id"])
            started = paper_service.start_attempt(db, current, paper_id=paper_id)
            for question in started.get("questions", []):
                attempt_service.save_answer(
                    db,
                    current,
                    attempt_id=started["id"],
                    question_id=question["id"],
                    payload=AnswerSaveRequest(answer=True),
                )
            attempt_service.submit_attempt(db, current, attempt_id=started["id"])
            growth_service.apply_login(db, student.id)
    return made


def main() -> None:
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("production 环境禁止运行演示种子脚本")
    with SessionLocal() as db:
        teacher = _teacher(db)
        report = []
        for course, name in COURSES:
            klass = _find_or_create_class(db, teacher, course, name)
            base = 1001 if name.endswith("A") else 2001
            students = _ensure_students(db, teacher, klass, base)
            existing_count = db.query(Paper).filter(Paper.class_id == klass["id"]).count()
            question_ids = _seed_questions(db, teacher, klass["id"])
            made = _seed_papers(db, teacher, klass, students, question_ids)
            report.append(
                {
                    "class_id": klass["id"],
                    "class_name": klass["class_name"],
                    "course_name": klass["course_name"],
                    "teacher": teacher.name,
                    "students": len(students),
                    "papers_added": made,
                    "papers_total": existing_count + made,
                }
            )
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
