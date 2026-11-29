"""M-A B4：QQ 班级上下文、切换班级与 due_at 校验。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text

from app.models.class_ import Class
from app.models.class_bot_config import ClassBotConfig
from app.models.class_enrollment import ClassEnrollment
from app.models.attempt import Attempt
from app.models.paper import Paper
from app.models.qq_binding import QqBinding
from app.models.student import Student
from app.services import qr_token_service
from app.services.auth_service import issue_token
from app.services.qq_bot import handler
from app.utils.security import hash_password
from app.utils.time import now_naive
from tests.conftest import PASSWORD, auth, create_class
from tests.test_m34 import _import, _questions


def _student_with_binding(client, class_a, class_b, teacher_id):
    with client.testing_session() as db:
        student = Student(
            class_id=class_a,
            student_no="B4QQ01",
            name="QQ学生",
            password_hash=hash_password(PASSWORD),
            email="b4qq@example.com",
            email_verified=1,
            status=1,
        )
        db.add(student)
        db.flush()
        db.add_all(
            [
                ClassEnrollment(student_id=student.id, class_id=class_a, roster_no="B4QQ01", status=1, source="migration"),
                ClassEnrollment(student_id=student.id, class_id=class_b, roster_no="B4QQ02", status=1, source="migration"),
                QqBinding(student_id=student.id, qq_openid="b4-openid", class_id=None, status=1),
            ]
        )
        for cid, group in ((class_a, "b4-group-a"), (class_b, "b4-group-b")):
            db.add(
                ClassBotConfig(
                    class_id=cid,
                    app_id="env",
                    enabled=1,
                    group_openid=group,
                    binding_enabled=1,
                    allow_query_assignments=1,
                    allow_query_scores=1,
                    created_by=teacher_id,
                )
            )
            db.add(
                Paper(
                    class_id=cid,
                    title=f"B4作业-{cid}",
                    mode="fixed",
                    kind="homework",
                    status="published",
                    question_count=1,
                    total_score=1,
                    created_by=teacher_id,
                    published_at=now_naive(),
                )
            )
        db.commit()
        return student.id


def _event(content, *, group=None, openid="b4-openid"):
    d = {"content": content, "author": {"member_openid" if group else "user_openid": openid}}
    if group:
        d["group_openid"] = group
    return {"t": "GROUP_AT_MESSAGE_CREATE" if group else "C2C_MESSAGE_CREATE", "d": d}


def test_qq_group_context_c2c_switch_and_no_binding(client, teacher_token, klass):
    second = create_class(client, teacher_token, "B4第二班")
    with client.testing_session() as db:
        teacher_id = db.execute(text("SELECT id FROM teacher LIMIT 1")).scalar()
    student_id = _student_with_binding(client, klass["id"], second["id"], teacher_id)
    with client.testing_session() as db:
        for cid in (klass["id"], second["id"]):
            score_paper = Paper(
                class_id=cid,
                title=f"B4成绩-{cid}",
                mode="fixed",
                kind="practice",
                status="published",
                question_count=1,
                total_score=1,
                created_by=teacher_id,
                published_at=now_naive(),
            )
            db.add(score_paper)
            db.flush()
            db.add(
                Attempt(
                    paper_id=score_paper.id,
                    class_id=cid,
                    student_id=student_id,
                    status="graded",
                    total_score=1,
                    full_score=1,
                )
            )
        db.commit()

    with client.testing_session() as db:
        a = handler.handle_event(db, _event("作业", group="b4-group-a"))
        assert a and "B4作业-1" in a["content"]
        assert "B4作业-2" not in a["content"]
        b = handler.handle_event(db, _event("作业", group="b4-group-b"))
        assert b and "B4作业-2" in b["content"]
        assert "B4作业-1" not in b["content"]
        # 再回 A 群，令私聊缓存为 A
        handler.handle_event(db, _event("作业", group="b4-group-a"))

        # 群互动刷新 active_class TTL
        ttl = client.fake_redis.ttl("qq:active_class:b4-openid")
        assert ttl and ttl > 0

        # 私聊无缓存时取最近群班；切换后取新班
        private_a = handler.handle_event(db, _event("作业"))
        assert private_a and "B4作业-1" in private_a["content"]
        switch = handler.handle_event(db, _event(f"切换班级 {second['class_code']}"))
        assert switch and second["class_name"] in switch["content"]
        private_b = handler.handle_event(db, _event("作业"))
        assert private_b and "B4作业-2" in private_b["content"]
        group_score_a = handler.handle_event(db, _event("成绩", group="b4-group-a"))
        assert group_score_a and "B4成绩-1" in group_score_a["content"]
        group_score_b = handler.handle_event(db, _event("成绩", group="b4-group-b"))
        assert group_score_b and "B4成绩-2" in group_score_b["content"]
        private_score_b = handler.handle_event(db, _event("成绩"))
        assert private_score_b and "B4成绩-2" in private_score_b["content"]

        # 归档班：群/私聊均明确拒绝，不返回该班作业
        klass_row = db.get(Class, klass["id"])
        klass_row.status = 0
        db.commit()
        archived = handler.handle_event(db, _event("作业", group="b4-group-a"))
        assert archived and "归档" in archived["content"]
        no_binding = handler.handle_event(db, _event("作业", openid="no-such-openid"))
        assert no_binding and "请先绑定" in no_binding["content"]
        assert (
            db.query(QqBinding).filter(QqBinding.qq_openid == "b4-openid").one().class_id
            is None
        )


def test_qr_token_ttl_and_second_scan(client, teacher_token, klass, monkeypatch):
    from app.models.student import Student as S
    from app.utils.security import hash_password as hp

    with client.testing_session() as db:
        student = S(
            class_id=None,
            student_no=None,
            name="扫码学生",
            password_hash=hp(PASSWORD),
            email="b4qr@example.com",
            email_verified=1,
            status=1,
        )
        db.add(student)
        db.commit()
        student_id = student.id

    token = issue_token(user_id=student_id, role="student", class_id=None, auth_version=1)

    issued = client.get(f"/api/v1/classes/{klass['id']}/enroll-token", headers=auth(teacher_token))
    qr = issued.json()["data"]["token"]

    # 599s 可入班；601s 过期
    real_time = qr_token_service.time.time
    fake_now = [float(int(real_time()))]
    monkeypatch.setattr(qr_token_service.time, "time", lambda: fake_now[0])
    signed, _ = qr_token_service.issue(klass["id"], 1)
    fake_now[0] += 599
    qr_token_service.verify(signed)
    fake_now[0] += 2
    try:
        qr_token_service.verify(signed)
        raise AssertionError("expired token accepted")
    except Exception as exc:
        assert getattr(exc, "code", None) == 40917
    monkeypatch.setattr(qr_token_service.time, "time", real_time)

    first = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token),
        json={"token": qr, "confirm": True},
    )
    assert first.status_code == 200, first.text
    second = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token),
        json={"token": qr, "confirm": True},
    )
    assert second.status_code == 200
    assert second.json()["data"]["already"] is True
    with client.testing_session() as db:
        assert db.query(ClassEnrollment).filter(
            ClassEnrollment.student_id == student_id,
            ClassEnrollment.class_id == klass["id"],
        ).count() == 1


def test_due_at_validation_and_due_at_utc(client, teacher_token, klass):
    ids = _import(client, teacher_token, klass["id"], _questions())
    base = now_naive()
    too_soon = client.post(
        f"/api/v1/classes/{klass['id']}/papers",
        headers=auth(teacher_token),
        json={
            "title": "B4 too soon",
            "mode": "fixed",
            "question_ids": ids,
            "due_at": (base + timedelta(minutes=5)).isoformat(),
        },
    )
    assert too_soon.status_code == 400
    assert too_soon.json()["code"] == 40004
    assert too_soon.json()["data"]["reason"] == "buffer"

    past = client.post(
        f"/api/v1/classes/{klass['id']}/papers",
        headers=auth(teacher_token),
        json={
            "title": "B4 past",
            "mode": "fixed",
            "question_ids": ids,
            "due_at": (base - timedelta(minutes=1)).isoformat(),
        },
    )
    assert past.status_code == 400
    assert past.json()["code"] == 40004
    assert past.json()["data"]["reason"] == "past"

    valid = client.post(
        f"/api/v1/classes/{klass['id']}/papers",
        headers=auth(teacher_token),
        json={
            "title": "B4 valid",
            "mode": "fixed",
            "question_ids": ids,
            "due_at": (base + timedelta(hours=2)).isoformat(),
        },
    )
    assert valid.status_code == 200, valid.text
    assert valid.json()["data"]["due_at_utc"].endswith("Z")


def test_multi_class_attempt_isolation_and_archive(client, teacher_token, klass):
    from app.models.attempt import Attempt
    from app.models.paper import Paper
    from tests.test_ma_b3_enrollment import _new_student, _enroll

    second = create_class(client, teacher_token, "B4隔离班")
    sid, token = _new_student(client)
    assert _enroll(client, token, klass["invite_code"], "ISO1").status_code == 200
    assert _enroll(client, token, second["invite_code"], "ISO2").status_code == 200
    with client.testing_session() as db:
        paper_a = Paper(class_id=klass["id"], title="A卷", mode="fixed", kind="practice", status="published", question_count=1, total_score=1, created_by=1)
        paper_b = Paper(class_id=second["id"], title="B卷", mode="fixed", kind="practice", status="published", question_count=1, total_score=1, created_by=1)
        db.add_all([paper_a, paper_b])
        db.commit()
        a = Attempt(paper_id=paper_a.id, class_id=klass["id"], student_id=sid, status="graded", total_score=1, full_score=1)
        b = Attempt(paper_id=paper_b.id, class_id=second["id"], student_id=sid, status="graded", total_score=1, full_score=1)
        db.add_all([a, b])
        db.commit()
        a_id, b_id = a.id, b.id
    mine_a = client.get("/api/v1/attempts/mine", headers=auth(token)).json()["data"]["list"]
    assert [item["id"] for item in mine_a] == [a_id]
    assert b_id not in [item["id"] for item in mine_a]

    switched = client.post(f"/api/v1/me/classes/{second['id']}/activate", headers=auth(token))
    assert switched.status_code == 200
    mine_b = client.get("/api/v1/attempts/mine", headers=auth(token)).json()["data"]["list"]
    assert [item["id"] for item in mine_b] == [b_id]
    assert a_id not in [item["id"] for item in mine_b]
    cross = client.get(f"/api/v1/attempts/{a_id}/result", headers=auth(token))
    assert cross.status_code in (403, 404)

    client.post(f"/api/v1/classes/{second['id']}/archive", headers=auth(teacher_token))
    archived = client.get("/api/v1/notifications", headers=auth(token))
    assert archived.status_code == 403 and archived.json()["code"] == 40305


def test_0015_migration_script_unlocked_not_executed_order():
    script = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0015_drop_legacy_class_columns.py"
    ).read_text(encoding="utf-8")
    assert 'revision = "0015_drop_legacy_class_columns"' in script
    assert 'down_revision = "0018_platform_knowledge_scope"' in script
    assert script.index("DROP FOREIGN KEY `fk_student_class`") < script.index(
        "DROP COLUMN `class_id`"
    )
    assert script.index("DROP FOREIGN KEY `fk_binding_class`") < script.index(
        "DROP COLUMN `class_id`",
        script.index("DROP FOREIGN KEY `fk_binding_class`"),
    )
    assert "DROP COLUMN `student_no`" not in script


def test_due_at_shrink_after_attempt_is_rejected(client, teacher_token, klass, student):
    ids = _import(client, teacher_token, klass["id"], _questions())
    due = (now_naive() + timedelta(hours=3)).isoformat()
    created = client.post(
        f"/api/v1/classes/{klass['id']}/papers",
        headers=auth(teacher_token),
        json={
            "title": "B4 shrink",
            "mode": "fixed",
            "question_ids": ids,
            "due_at": due,
        },
    )
    assert created.status_code == 200, created.text
    paper_id = created.json()["data"]["id"]
    assert client.post(f"/api/v1/papers/{paper_id}/publish", headers=auth(teacher_token)).status_code == 200
    assert client.post(f"/api/v1/papers/{paper_id}/attempts", headers=auth(student["token"])).status_code == 200
    assert client.patch(f"/api/v1/papers/{paper_id}/withdraw", headers=auth(teacher_token)).status_code == 200
    shortened = client.patch(
        f"/api/v1/papers/{paper_id}",
        headers=auth(teacher_token),
        json={"due_at": (now_naive() + timedelta(hours=1)).isoformat()},
    )
    assert shortened.status_code == 400
    assert shortened.json()["code"] == 40004
    assert shortened.json()["data"]["reason"] == "shrink_after_attempts"


def test_class_create_uses_independent_rate_bucket(client, teacher_token):
    from tests.conftest import create_class

    before = {
        key: client.fake_redis.zcard(key)
        for key in client.fake_redis.keys("rate:login:*")
    }
    for i in range(3):
        created = create_class(client, teacher_token, f"限流班{i}")
        assert created["id"]
    assert client.fake_redis.exists("rate:class_create:1") == 1
    after = {
        key: client.fake_redis.zcard(key)
        for key in client.fake_redis.keys("rate:login:*")
    }
    assert after == before



def test_due_at_accepts_z_offset_and_naive(client, teacher_token, klass):
    from app.models.paper import Paper

    ids = _import(client, teacher_token, klass["id"], _questions())
    target = datetime.now(timezone.utc) + timedelta(hours=2)
    local_naive = target.astimezone().replace(tzinfo=None)
    values = [
        target.isoformat().replace("+00:00", "Z"),
        target.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        target.astimezone().isoformat(),
        local_naive.isoformat(),
        local_naive.strftime("%Y-%m-%d %H:%M:%S"),
    ]
    for index, value in enumerate(values):
        title = f"B4 due format {index}"
        response = client.post(
            f"/api/v1/classes/{klass['id']}/papers",
            headers=auth(teacher_token),
            json={"title": title, "mode": "fixed", "question_ids": ids, "due_at": value},
        )
        assert response.status_code == 200, (value, response.text)
        assert response.json()["data"]["due_at_utc"].endswith("Z")
        with client.testing_session() as db:
            paper = db.query(Paper).filter(Paper.title == title).one()
            assert abs((paper.due_at - target.astimezone().replace(tzinfo=None)).total_seconds()) <= 1


def test_publish_paper_notifies_enrollment_students(client, teacher_token, klass):
    from app.models.class_ import Class
    from app.models.notification import Notification
    from tests.conftest import join_student
    from tests.test_m34 import _import, _paper, _questions

    s1 = join_student(client, klass["invite_code"], "ENR001", "入班甲")
    s2 = join_student(client, klass["invite_code"], "ENR002", "入班乙")
    ids = _import(client, teacher_token, klass["id"], _questions())
    created = _paper(client, teacher_token, klass["id"], ids)
    published = client.post(
        f"/api/v1/papers/{created['id']}/publish", headers=auth(teacher_token)
    )
    assert published.status_code == 200, published.text
    with client.testing_session() as db:
        teacher_id = db.get(Class, klass["id"]).teacher_id
        teacher_notice = db.query(Notification).filter(
            Notification.recipient_role == "teacher",
            Notification.recipient_id == teacher_id,
            Notification.type == "paper_published",
        ).order_by(Notification.id.desc()).first()
        assert teacher_notice is not None
        assert teacher_notice.target_path == f"/teacher/papers/{created['id']}"
        for item in (s1, s2):
            count = db.query(Notification).filter(
                Notification.recipient_role == "student",
                Notification.recipient_id == item["user"]["id"],
                Notification.type == "paper_published",
            ).count()
            assert count == 1
            notice = db.query(Notification).filter(
                Notification.recipient_role == "student",
                Notification.recipient_id == item["user"]["id"],
                Notification.type == "paper_published",
            ).one()
            assert notice.target_path == f"/student/courses/{klass['id']}/homework?paper={created['id']}"
    wb = client.get(
        f"/api/v1/classes/{klass['id']}/workbench", headers=auth(teacher_token)
    )
    assert wb.status_code == 200
    assert wb.json()["data"]["active_students"] == 2

    # 学生提交后生成教师通知，路径为作答列表
    started = client.post(
        f"/api/v1/papers/{created['id']}/attempts", headers=auth(s1["token"])
    )
    assert started.status_code == 200, started.text
    attempt = started.json()["data"]
    for question in attempt.get("questions", []):
        saved = client.put(
            f"/api/v1/attempts/{attempt['id']}/answers/{question['id']}",
            headers=auth(s1["token"]),
            json={"answer": True},
        )
        assert saved.status_code == 200
    submitted = client.post(
        f"/api/v1/attempts/{attempt['id']}/submit", headers=auth(s1["token"])
    )
    assert submitted.status_code == 200, submitted.text
    with client.testing_session() as db:
        notice = db.query(Notification).filter(
            Notification.recipient_role == "teacher",
            Notification.recipient_id == teacher_id,
            Notification.type == "attempt_submitted",
        ).order_by(Notification.id.desc()).first()
        assert notice is not None
        assert notice.target_path == f"/teacher/papers/{created['id']}/attempts"
    listed = client.get("/api/v1/notifications", headers=auth(teacher_token))
    assert listed.status_code == 200
    assert all(
        item["target_path"].startswith("/teacher/")
        for item in listed.json()["data"]["items"]
        if item["type"] in ("paper_published", "attempt_submitted")
    )


def test_seed_demo_refuses_production(monkeypatch):
    from types import SimpleNamespace
    import scripts.seed_demo_data as seed

    monkeypatch.setattr(seed, "get_settings", lambda: SimpleNamespace(app_env="production"))
    try:
        seed.main()
        raise AssertionError("production seed accepted")
    except SystemExit as exc:
        assert "production" in str(exc)


def test_expired_paper_not_in_student_pending(client, teacher_token, klass, student):
    from app.models.paper import Paper
    from tests.test_m34 import _import, _paper, _questions

    ids = _import(client, teacher_token, klass["id"], _questions())
    paper = _paper(client, teacher_token, klass["id"], ids)
    with client.testing_session() as db:
        row = db.get(Paper, paper["id"])
        row.due_at = now_naive() - timedelta(days=1)
        db.commit()
    workbench = client.get("/api/v1/me/workbench", headers=auth(student["token"]))
    assert workbench.status_code == 200
    data = workbench.json()["data"]
    assert all(item["id"] != paper["id"] for item in data["pending"])
    assert any(item["id"] == paper["id"] and item["expired"] for item in data["expired"])
    teacher_list = client.get(
        f"/api/v1/classes/{klass['id']}/papers", headers=auth(teacher_token)
    )
    assert teacher_list.status_code == 200
    assert any(item["id"] == paper["id"] for item in teacher_list.json()["data"]["list"])
