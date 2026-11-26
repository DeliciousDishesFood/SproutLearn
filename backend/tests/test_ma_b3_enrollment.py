"""M-A B3 班级关系域：邀请码/扫码、切换、退班、G3 闸门与教师移出。"""

from __future__ import annotations

import uuid

from app.models.class_enrollment import ClassEnrollment
from app.models.student import Student
from app.services.auth_service import issue_token
from app.utils.security import hash_password
from tests.conftest import PASSWORD, auth, create_class


def _new_student(client, *, email_verified=True):
    with client.testing_session() as db:
        student = Student(
            class_id=None,
            student_no=None,
            name="关系学生",
            password_hash=hash_password(PASSWORD),
            email=f"b3-{uuid.uuid4().hex[:8]}@example.com",
            email_verified=1 if email_verified else 0,
            status=1,
        )
        db.add(student)
        db.commit()
        db.refresh(student)
        token = issue_token(
            user_id=student.id,
            role="student",
            class_id=None,
            auth_version=student.auth_version,
        )
        return student.id, token


def _enroll(client, token, invite_code, roster=None):
    payload = {"invite_code": invite_code}
    if roster is not None:
        payload["roster_no"] = roster
    return client.post("/api/v1/me/enrollments", headers=auth(token), json=payload)


def test_invite_enroll_idempotent_activate_and_roster_conflict(client, teacher_token, klass):
    sid, token = _new_student(client)
    empty = client.get("/api/v1/me/classes", headers=auth(token))
    assert empty.status_code == 200 and empty.json()["data"]["list"] == []

    first = _enroll(client, token, klass["invite_code"], "B3001")
    assert first.status_code == 200, first.text
    data = first.json()["data"]
    assert data["activated"] is True and data["already"] is False
    assert data["enrollment"]["class_id"] == klass["id"]
    assert data["enrollment"]["roster_no"] == "B3001"

    again = _enroll(client, token, klass["invite_code"])
    assert again.status_code == 200
    assert again.json()["data"]["already"] is True
    assert again.json()["data"]["activated"] is False
    assert client.get("/api/v1/notifications", headers=auth(token)).status_code == 200
    classes = client.get("/api/v1/me/classes", headers=auth(token)).json()["data"]["list"]
    assert classes[0]["is_active"] is True
    assert classes[0]["enrollment_id"] == data["enrollment"]["id"]
    assert classes[0]["teacher_name"] == "张老师"

    other_id, other_token = _new_student(client)
    with client.testing_session() as db:
        db.add(
            ClassEnrollment(
                student_id=other_id,
                class_id=klass["id"],
                roster_no="B3002",
                status=1,
                source="teacher",
            )
        )
        db.commit()
    _sid3, token3 = _new_student(client)
    conflict = _enroll(client, token3, klass["invite_code"], "B3001")
    assert conflict.status_code == 409
    assert conflict.json()["code"] == 40901


def test_qr_token_enroll_confirm_tamper_and_reset(client, teacher_token, klass):
    issued = client.get(
        f"/api/v1/classes/{klass['id']}/enroll-token", headers=auth(teacher_token)
    )
    assert issued.status_code == 200, issued.text
    data = issued.json()["data"]
    assert data["token"] and data["join_url"].endswith(data["token"])
    assert data["qr_svg"] and "<svg" in data["qr_svg"]

    sid, token = _new_student(client)
    confirm = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token),
        json={"token": data["token"], "confirm": False},
    )
    assert confirm.status_code == 400 and confirm.json()["code"] == 40001
    enrolled = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token),
        json={"token": data["token"], "confirm": True},
    )
    assert enrolled.status_code == 200, enrolled.text
    assert enrolled.json()["data"]["already"] is False

    sid2, token2 = _new_student(client)
    tampered = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token2),
        json={"token": data["token"] + "x", "confirm": True},
    )
    assert tampered.status_code == 409 and tampered.json()["code"] == 40917

    # 重置邀请码后旧二维码失效
    reset = client.post(
        f"/api/v1/classes/{klass['id']}/invite-code/reset", headers=auth(teacher_token)
    )
    assert reset.status_code == 200
    sid3, token3 = _new_student(client)
    stale = client.post(
        "/api/v1/me/enrollments/qr",
        headers=auth(token3),
        json={"token": data["token"], "confirm": True},
    )
    assert stale.status_code == 409 and stale.json()["code"] == 40917


def test_activate_leave_empty_context_and_archived_escape(client, teacher_token, klass):
    sid, token = _new_student(client)
    assert _enroll(client, token, klass["invite_code"], "B4001").status_code == 200
    second = create_class(client, teacher_token, "第二班")
    joined = _enroll(client, token, second["invite_code"], "B4002")
    assert joined.status_code == 200
    assert joined.json()["data"]["activated"] is False
    assert client.get("/api/v1/auth/me", headers=auth(token)).json()["data"]["class_id"] == klass["id"]

    activated = client.post(
        f"/api/v1/me/classes/{second['id']}/activate", headers=auth(token)
    )
    assert activated.status_code == 200, activated.text
    assert activated.json()["data"]["user"]["class_id"] == second["id"]
    assert client.get("/api/v1/auth/me", headers=auth(token)).json()["data"]["class_id"] == second["id"]
    other = client.post("/api/v1/me/classes/99999/activate", headers=auth(token))
    assert other.status_code == 409 and other.json()["code"] == 40916

    # 退当前班，自动切回另一个 active enrollment
    enrollment_id = joined.json()["data"]["enrollment"]["id"]
    left = client.delete(f"/api/v1/me/enrollments/{enrollment_id}", headers=auth(token))
    assert left.status_code == 200
    assert left.json()["data"]["left"] is True
    assert left.json()["data"]["active_class_id"] == klass["id"]

    # 归档当前班：G3 阻断业务，但 /me/classes 与退班逃生口仍可用
    archived = client.post(f"/api/v1/classes/{klass['id']}/archive", headers=auth(teacher_token))
    assert archived.status_code == 200
    blocked = client.get("/api/v1/notifications", headers=auth(token))
    assert blocked.status_code == 403 and blocked.json()["code"] == 40305
    assert client.get("/api/v1/me/classes", headers=auth(token)).status_code == 200
    current_enrollment = next(
        item for item in client.get("/api/v1/me/classes", headers=auth(token)).json()["data"]["list"]
        if item["class_id"] == klass["id"]
    )
    escape = client.delete(
        f"/api/v1/me/enrollments/{current_enrollment['enrollment_id']}",
        headers=auth(token),
    )
    assert escape.status_code == 200
    assert escape.json()["data"]["active_class_id"] is None
    assert client.get("/api/v1/me/classes", headers=auth(token)).status_code == 200
    empty = client.get("/api/v1/notifications", headers=auth(token))
    assert empty.status_code == 409 and empty.json()["code"] == 40916


def test_teacher_students_list_status_and_remove(client, teacher_token, klass, student):
    listed = client.get(
        f"/api/v1/classes/{klass['id']}/students", headers=auth(teacher_token)
    )
    assert listed.status_code == 200, listed.text
    item = next(i for i in listed.json()["data"]["list"] if i["id"] == student["user"]["id"])
    assert item["enrollment_id"]
    assert item["student_no"] == "20260101"
    assert item["joined_at"]

    sid = student["user"]["id"]
    disabled = client.put(
        f"/api/v1/classes/{klass['id']}/students/{sid}/status",
        headers=auth(teacher_token),
        json={"status": 0},
    )
    assert disabled.status_code == 200
    student_blocked = client.get("/api/v1/notifications", headers=auth(student["token"]))
    assert student_blocked.status_code == 409
    assert student_blocked.json()["code"] == 40916
    # 账号级状态不变
    with client.testing_session() as db:
        assert db.get(Student, sid).status == 1
    restored = client.put(
        f"/api/v1/classes/{klass['id']}/students/{sid}/status",
        headers=auth(teacher_token),
        json={"status": 1},
    )
    assert restored.status_code == 200

    removed = client.delete(
        f"/api/v1/classes/{klass['id']}/students/{sid}", headers=auth(teacher_token)
    )
    assert removed.status_code == 200
    with client.testing_session() as db:
        enrollment = db.query(ClassEnrollment).filter(
            ClassEnrollment.class_id == klass["id"],
            ClassEnrollment.student_id == sid,
        ).one()
        assert enrollment.status == 0
        assert db.get(Student, sid) is not None


def test_authz_cross_enrollment_and_teacher_cross_class(client, teacher_token, klass, student):
    unauth = client.post("/api/v1/me/enrollments", json={"invite_code": klass["invite_code"]})
    assert unauth.status_code == 401 and unauth.json()["code"] == 40101

    sid, token = _new_student(client)
    assert _enroll(client, token, klass["invite_code"], "B5001").status_code == 200
    sid2, token2 = _new_student(client)
    assert _enroll(client, token2, klass["invite_code"], "B5002").status_code == 200
    enrollment1 = client.get("/api/v1/me/classes", headers=auth(token)).json()["data"]["list"][0]
    stolen = client.delete(
        f"/api/v1/me/enrollments/{enrollment1['enrollment_id']}", headers=auth(token2)
    )
    assert stolen.status_code == 404 and stolen.json()["code"] == 40401

    from tests.conftest import register_teacher
    other_teacher = register_teacher(client, "b3-other@school.edu.cn")
    cross_token = client.get(
        f"/api/v1/classes/{klass['id']}/enroll-token",
        headers=auth(other_teacher["token"]),
    )
    assert cross_token.status_code == 403 and cross_token.json()["code"] == 40302
    cross_remove = client.delete(
        f"/api/v1/classes/{klass['id']}/students/{sid}",
        headers=auth(other_teacher["token"]),
    )
    assert cross_remove.status_code == 403 and cross_remove.json()["code"] == 40302

    student_teacher_call = client.get(
        f"/api/v1/classes/{klass['id']}/enroll-token", headers=auth(student["token"])
    )
    assert student_teacher_call.status_code == 403
    assert student_teacher_call.json()["code"] == 40301


def test_g3_null_context_and_g2_before_g3(client):
    _sid, token = _new_student(client)
    null_context = client.get("/api/v1/notifications", headers=auth(token))
    assert null_context.status_code == 409
    assert null_context.json()["code"] == 40916
    # 同时 must_change + must_bind + 空班级：G1 优先
    sid0, token0 = _new_student(client, email_verified=False)
    with client.testing_session() as db:
        row = db.get(Student, sid0)
        row.must_change_password = 1
        db.commit()
    g1 = client.get("/api/v1/notifications", headers=auth(token0))
    assert g1.status_code == 403 and g1.json()["code"] == 40303
    # 未验证邮箱：G2 先于 G3
    sid2, token2 = _new_student(client, email_verified=False)
    blocked = client.get("/api/v1/notifications", headers=auth(token2))
    assert blocked.status_code == 403
    assert blocked.json()["code"] == 40306
    assert client.get("/api/v1/me/classes", headers=auth(token2)).status_code == 403

    # 退出/归档场景下 DELETE 逃生口在 G3 失效态仍可用（上一条用例覆盖）；跨班越权 404
    other = _enroll(client, token, "ABCDEF")
    assert other.status_code == 409 and other.json()["code"] == 40902
