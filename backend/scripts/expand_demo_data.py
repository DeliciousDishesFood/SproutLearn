"""幂等扩充演示数据（service 层；仅 dev/test）。"""

from __future__ import annotations

import json
import random
from datetime import timedelta

from app.config import get_settings
from app.database import SessionLocal
from app.deps import CurrentUser
from app.models.class_ import Class
from app.models.class_enrollment import ClassEnrollment
from app.models.class_invite import ClassInvite
from app.models.notification import Notification
from app.models.paper import Paper
from app.models.question import Question
from app.models.student import Student
from app.models.teacher import Teacher
from app.schemas.attempt import AnswerSaveRequest, ReviewCreateRequest
from app.schemas.auth import StudentJoinRequest
from app.schemas.paper import PaperCreateRequest
from app.services import (
    attempt_service,
    class_service,
    enrollment_service,
    notification_service,
    paper_service,
    question_service,
)
from app.utils.time import now_naive

PASSWORD = "Demo@12345"
SEED = 20261129
QUESTIONS = {
    "95": [
        ("single", "二进制 1010 对应的十进制是？", [{"key": "A", "text": "8"}, {"key": "B", "text": "10"}, {"key": "C", "text": "12"}], "B", "数据表示"),
        ("single", "CPU 由哪两部分组成？", [{"key": "A", "text": "运算器和控制器"}, {"key": "B", "text": "内存和硬盘"}, {"key": "C", "text": "输入和输出"}], "A", "计算机组成"),
        ("single", "1 字节等于多少位？", [{"key": "A", "text": "4"}, {"key": "B", "text": "8"}, {"key": "C", "text": "16"}], "B", "数据表示"),
        ("single", "RAM 断电后数据会怎样？", [{"key": "A", "text": "保留"}, {"key": "B", "text": "丢失"}, {"key": "C", "text": "转存硬盘"}], "B", "存储器"),
        ("single", "HTTP 默认端口是？", [{"key": "A", "text": "21"}, {"key": "B", "text": "80"}, {"key": "C", "text": "443"}], "B", "网络"),
        ("single", "十六进制 A 对应二进制是？", [{"key": "A", "text": "1010"}, {"key": "B", "text": "1100"}, {"key": "C", "text": "1001"}], "A", "数据表示"),
        ("single", "操作系统的主要功能不包括？", [{"key": "A", "text": "进程管理"}, {"key": "B", "text": "内存管理"}, {"key": "C", "text": "编译源代码"}], "C", "操作系统"),
        ("single", "冯·诺依曼结构把程序存放在？", [{"key": "A", "text": "存储器"}, {"key": "B", "text": "显示器"}, {"key": "C", "text": "键盘"}], "A", "计算机组成"),
        ("single", "以下哪个是输入设备？", [{"key": "A", "text": "打印机"}, {"key": "B", "text": "键盘"}, {"key": "C", "text": "显示器"}], "B", "计算机组成"),
        ("single", "IPv4 地址长度是？", [{"key": "A", "text": "32 位"}, {"key": "B", "text": "64 位"}, {"key": "C", "text": "128 位"}], "A", "网络"),
        ("single", "文件系统属于哪类软件？", [{"key": "A", "text": "系统软件"}, {"key": "B", "text": "应用软件"}, {"key": "C", "text": "固件"}], "A", "操作系统"),
        ("single", "计算机内部采用什么进制？", [{"key": "A", "text": "二进制"}, {"key": "B", "text": "八进制"}, {"key": "C", "text": "十进制"}], "A", "数据表示"),
        ("judge", "ROM 断电后数据会丢失。", None, False, "存储器"),
        ("judge", "CPU 包含运算器和控制器。", None, True, "计算机组成"),
        ("judge", "1 字节等于 8 位。", None, True, "数据表示"),
        ("judge", "HTTP 是应用层协议。", None, True, "网络"),
        ("judge", "RAM 是只读存储器。", None, False, "存储器"),
        ("judge", "操作系统负责进程管理。", None, True, "操作系统"),
        ("judge", "十六进制每位对应 3 位二进制。", None, False, "数据表示"),
        ("judge", "IP 地址用于标识网络中的主机。", None, True, "网络"),
        ("blank", "简述冯·诺依曼体系结构的五个组成部分。", None, "运算器、控制器、存储器、输入设备、输出设备", "计算机组成"),
        ("blank", "简述操作系统的主要功能。", None, "进程管理、内存管理、文件管理、设备管理", "操作系统"),
        ("blank", "说明 RAM 与 ROM 的区别。", None, "RAM 可读写且断电丢失，ROM 只读且断电保留", "存储器"),
        ("blank", "简述二进制与十六进制的转换关系。", None, "十六进制每位对应 4 位二进制", "数据表示"),
        ("blank", "简述 HTTP 与 HTTPS 的端口区别。", None, "HTTP 默认 80，HTTPS 默认 443", "网络"),
    ],
    "96": [
        ("single", "TCP 属于哪一层协议？", [{"key": "A", "text": "应用层"}, {"key": "B", "text": "传输层"}, {"key": "C", "text": "网络层"}], "B", "协议分层"),
        ("single", "IP 地址的作用是？", [{"key": "A", "text": "标识主机"}, {"key": "B", "text": "加密数据"}, {"key": "C", "text": "压缩文件"}], "A", "网络层"),
        ("single", "HTTPS 默认端口是？", [{"key": "A", "text": "80"}, {"key": "B", "text": "443"}, {"key": "C", "text": "8080"}], "B", "应用层"),
        ("single", "交换机主要工作在？", [{"key": "A", "text": "物理层"}, {"key": "B", "text": "数据链路层"}, {"key": "C", "text": "应用层"}], "B", "网络设备"),
        ("single", "DNS 的作用是？", [{"key": "A", "text": "域名解析"}, {"key": "B", "text": "文件传输"}, {"key": "C", "text": "邮件发送"}], "A", "应用层"),
        ("single", "以下哪个是可靠传输协议？", [{"key": "A", "text": "UDP"}, {"key": "B", "text": "TCP"}, {"key": "C", "text": "IP"}], "B", "传输层"),
        ("single", "子网掩码用于？", [{"key": "A", "text": "划分网络与主机"}, {"key": "B", "text": "加密"}, {"key": "C", "text": "压缩"}], "A", "网络层"),
        ("single", "路由器主要根据什么转发？", [{"key": "A", "text": "MAC 地址"}, {"key": "B", "text": "IP 地址"}, {"key": "C", "text": "端口号"}], "B", "网络设备"),
        ("single", "HTTP 请求方法 GET 通常用于？", [{"key": "A", "text": "读取资源"}, {"key": "B", "text": "删除资源"}, {"key": "C", "text": "修改资源"}], "A", "应用层"),
        ("single", "交换机转发依据是？", [{"key": "A", "text": "MAC 地址"}, {"key": "B", "text": "IP 地址"}, {"key": "C", "text": "域名"}], "A", "网络设备"),
        ("single", "IPv6 地址长度是？", [{"key": "A", "text": "32 位"}, {"key": "B", "text": "64 位"}, {"key": "C", "text": "128 位"}], "C", "网络层"),
        ("single", "TCP 建立连接需要几次握手？", [{"key": "A", "text": "1"}, {"key": "B", "text": "2"}, {"key": "C", "text": "3"}], "C", "传输层"),
        ("judge", "UDP 是可靠传输协议。", None, False, "传输层"),
        ("judge", "HTTPS 使用 TLS 加密。", None, True, "应用层"),
        ("judge", "DNS 把域名解析为 IP。", None, True, "应用层"),
        ("judge", "交换机根据 IP 地址转发。", None, False, "网络设备"),
        ("judge", "TCP 是面向连接的。", None, True, "传输层"),
        ("judge", "路由器工作在网络层。", None, True, "网络设备"),
        ("judge", "IPv4 地址长度是 128 位。", None, False, "网络层"),
        ("judge", "HTTP 默认端口是 443。", None, False, "应用层"),
        ("blank", "简述 TCP 三次握手的作用。", None, "同步序号并确认双方收发能力", "传输层"),
        ("blank", "简述 DNS 解析过程。", None, "本地缓存→递归/迭代查询→返回 IP", "应用层"),
        ("blank", "简述交换机与路由器的区别。", None, "交换机按 MAC 转发，路由器按 IP 转发", "网络设备"),
        ("blank", "简述 HTTP 与 HTTPS 的区别。", None, "HTTPS 增加 TLS 加密与身份校验", "应用层"),
        ("blank", "简述子网掩码的作用。", None, "划分网络号与主机号", "网络层"),
    ],
}


def _teacher(db) -> Teacher:
    return db.query(Teacher).filter(Teacher.id == 2).one()


def _ctx(uid: int, role: str, class_id: int | None = None) -> CurrentUser:
    return CurrentUser(user_id=uid, role=role, class_id=class_id, jti="seed", exp=0, auth_version=1)


def _classes(db, teacher: Teacher) -> dict[int, Class]:
    result = {}
    for name in ("演示班 A", "演示班 B"):
        row = db.query(Class).filter(Class.teacher_id == teacher.id, Class.class_name == name).first()
        if row is None:
            raise SystemExit(f"missing class {name}; run seed_demo_data first")
        result[row.id] = row
    return result


def _invite(db, class_id: int) -> str:
    row = db.query(ClassInvite).filter(ClassInvite.class_id == class_id, ClassInvite.status == 1).first()
    if row is None:
        row = class_service.reset_invite_code(db, _ctx(2, "teacher", class_id), class_id)
        return row["invite_code"]
    return row.code


def _enroll(db, klass: Class, start: int, count: int) -> None:
    invite = _invite(db, klass.id)
    for i in range(count):
        no = f"D{start+i:04d}"
        email = f"demo.stu{start+i:04d}@example.com"
        student = db.query(Student).filter(Student.email == email).first()
        if student is None:
            joined = class_service.join_class(
                db,
                StudentJoinRequest(invite_code=invite, student_no=no, name=f"演示学生{start+i:04d}", password=PASSWORD),
            )
            student = db.get(Student, joined["user"]["id"])
            student.email = email
            student.email_verified = 1
            student.email_verified_at = now_naive()
            db.commit()
        else:
            enrollment_service.enroll_by_invite(
                db, _ctx(student.id, "student", klass.id), invite_code=invite, roster_no=no
            )


def _questions(db, teacher: Teacher, klass: Class) -> list[int]:
    existing = db.query(Question).filter(Question.class_id == klass.id).all()
    have = {q.stem for q in existing}
    rows = []
    for qtype, stem, options, answer, tag in QUESTIONS.get(str(klass.id), []):
        if stem in have:
            continue
        if qtype == "blank" and isinstance(answer, str):
            answer = [answer]
        row = {"type": qtype, "stem": stem, "answer": answer, "knowledge_tag": tag, "difficulty": "medium"}
        if options:
            row["options"] = options
        rows.append(row)
    if rows:
        preview = question_service.preview_import(
            db, _ctx(teacher.id, "teacher", klass.id), class_id=klass.id,
            content=json.dumps(rows, ensure_ascii=False).encode(), filename="demo_questions.json",
        )
        committed = question_service.commit_import(
            db, _ctx(teacher.id, "teacher", klass.id), class_id=klass.id,
            token=preview["token"], content=None, filename=None,
        )
        return committed["question_ids"]
    return [q.id for q in existing]


def _papers(db, teacher: Teacher, klass: Class, question_ids: list[int]) -> list[Paper]:
    for i in range(1, 7):
        title = f"{klass.class_name}作业{i}"
        if db.query(Paper.id).filter(Paper.class_id == klass.id, Paper.title == title).first():
            continue
        due = now_naive() + timedelta(days=7 + i)
        created = paper_service.create_paper(
            db, _ctx(teacher.id, "teacher", klass.id), class_id=klass.id,
            payload=PaperCreateRequest(title=title, mode="fixed", kind="homework", question_ids=question_ids, due_at=due),
        )
        paper_service.publish_paper(db, _ctx(teacher.id, "teacher", klass.id), paper_id=created["id"])
    return db.query(Paper).filter(Paper.class_id == klass.id).order_by(Paper.id.asc()).all()


def _attempts(db, teacher: Teacher, klass: Class, students: list[Student], papers: list[Paper], target: int) -> None:
    rng = random.Random(SEED + klass.id)
    current = db.query(__import__("app.models.attempt", fromlist=["Attempt"]).Attempt).filter(
        __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.class_id == klass.id
    ).count()
    if current >= target:
        return
    combos = [(s, p) for s in students for p in papers]
    rng.shuffle(combos)
    for student, paper in combos:
        if current >= target:
            break
        if db.query(__import__("app.models.attempt", fromlist=["Attempt"]).Attempt.id).filter(
            __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.paper_id == paper.id,
            __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.student_id == student.id,
        ).first():
            continue
        ctx = _ctx(student.id, "student", klass.id)
        try:
            started = paper_service.start_attempt(db, ctx, paper_id=paper.id)
        except Exception:
            continue
        low = rng.random() < 0.3
        for q in started.get("questions", []):
            if low:
                qrow = db.get(Question, q["id"])
                ans = False if qrow and qrow.type == "judge" else ("Z" if qrow and qrow.type == "single" else "")
            else:
                qrow = db.get(Question, q["id"])
                ans = qrow.answer_json if qrow else True
            try:
                attempt_service.save_answer(db, ctx, attempt_id=started["id"], question_id=q["id"], payload=AnswerSaveRequest(answer=ans))
            except Exception:
                db.rollback()
        try:
            attempt_service.submit_attempt(db, ctx, attempt_id=started["id"])
        except Exception:
            db.rollback()
        current += 1



def _review_scores(db, teacher: Teacher, klass: Class, papers: list[Paper]) -> None:
    """把部分已提交作答复核为 60/80/100 分，制造已批改与分数梯度。"""
    rng = random.Random(SEED + klass.id + 7)
    attempts = db.query(__import__("app.models.attempt", fromlist=["Attempt"]).Attempt).filter(
        __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.class_id == klass.id,
        __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.status == "submitted",
    ).order_by(__import__("app.models.attempt", fromlist=["Attempt"]).Attempt.id.asc()).limit(12).all()
    for attempt in attempts:
        records = db.query(__import__("app.models.answer_record", fromlist=["AnswerRecord"]).AnswerRecord).filter(
            __import__("app.models.answer_record", fromlist=["AnswerRecord"]).AnswerRecord.attempt_id == attempt.id
        ).all()
        if not records:
            continue
        ratio = rng.choice((0.6, 0.8, 1.0))
        correct = max(1, round(len(records) * ratio))
        for i, record in enumerate(records):
            new_score = 5.0 if i < correct else 0.0
            try:
                attempt_service.review_attempt(
                    db, _ctx(teacher.id, "teacher", klass.id), attempt_id=attempt.id,
                    payload=ReviewCreateRequest(answer_record_id=record.id, new_score=new_score, comment="演示复核"),
                )
            except Exception:
                db.rollback()


def main() -> None:
    if get_settings().app_env == "production":
        raise SystemExit("production 禁止")
    with SessionLocal() as db:
        teacher = _teacher(db)
        classes = _classes(db, teacher)
        _enroll(db, classes[95], 1001, 16)
        _enroll(db, classes[96], 2001, 14)
        # 多班学生：1001/1002 加入 96
        for sid in (122, 123):
            student = db.get(Student, sid)
            if student:
                enrollment_service.enroll_by_invite(
                    db, _ctx(student.id, "student", 95), invite_code=_invite(db, 96), roster_no=f"M{sid}"
                )
        for cid, klass in classes.items():
            qids = _questions(db, teacher, klass)
            students = db.query(Student).join(ClassEnrollment).filter(
                ClassEnrollment.class_id == cid, ClassEnrollment.status == 1
            ).all()
            papers = _papers(db, teacher, klass, qids)
            _attempts(db, teacher, klass, students, papers, 50)
            _review_scores(db, teacher, klass, papers)
            existing_notice = db.query(Notification).filter(Notification.class_id == cid).count()
            if existing_notice < 20:
                notification_service.add_for_class(
                    db, class_id=cid, type="paper_published", title="演示作业已发布",
                    body="请查看课程作业与截止时间。", target_path=f"/student/courses/{cid}/homework",
                )
                db.commit()
        print(json.dumps({"classes": {cid: {
            "students": db.query(ClassEnrollment).filter(ClassEnrollment.class_id == cid, ClassEnrollment.status == 1).count(),
            "questions": db.query(Question).filter(Question.class_id == cid).count(),
            "papers": db.query(Paper).filter(Paper.class_id == cid).count(),
            "attempts": db.query(__import__("app.models.attempt", fromlist=["Attempt"]).Attempt).filter(
                __import__("app.models.attempt", fromlist=["Attempt"]).Attempt.class_id == cid).count(),
        } for cid in classes}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
