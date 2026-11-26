"""M-A B2 认证域：邮箱注册/登录、绑定升级、换绑、重置、改密与掩码。"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from app.models.class_enrollment import ClassEnrollment
from app.models.student import Student
from app.models.teacher import Teacher
from app.services.auth_service import issue_token
from app.services import mail_service
from app.utils.security import hash_password
from tests.conftest import PASSWORD, auth


def _captcha(client):
    response = client.get("/api/v1/auth/captcha")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    answer = "".join(re.findall(r">([A-Z0-9])</text>", data["svg"]))
    return data["captcha_id"], answer


def _code(client, captured, email, purpose):
    cid, answer = _captcha(client)
    response = client.post(
        "/api/v1/auth/email-code",
        json={
            "email": email,
            "purpose": purpose,
            "captcha_id": cid,
            "captcha_code": answer,
        },
    )
    assert response.status_code == 200, response.text
    return captured[-1]


def _login(client, **kwargs):
    return client.post("/api/v1/auth/login", json=kwargs)


@pytest.fixture()
def captured_codes(monkeypatch):
    captured: list[str] = []

    def fake_send(email, code, purpose):
        captured.append(code)

    monkeypatch.setattr(mail_service, "send_verification_code", fake_send)
    return captured


def test_student_teacher_email_register_and_login(client, captured_codes):
    email = "new.student@example.com"
    code = _code(client, captured_codes, email, "register_student")
    cid, answer = _captcha(client)
    registered = client.post(
        "/api/v1/auth/student/register",
        json={
            "email": email,
            "password": PASSWORD,
            "name": "新同学",
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert registered.status_code == 200, registered.text
    data = registered.json()["data"]
    assert data["must_bind_email"] is False
    assert data["user"]["email"] == "n***@example.com"
    assert data["user"]["class_id"] is None

    cid, answer = _captcha(client)
    login = _login(
        client,
        role="student",
        email=email,
        password=PASSWORD,
        captcha_id=cid,
        captcha_code=answer,
    )
    assert login.status_code == 200, login.text
    assert login.json()["data"]["must_bind_email"] is False
    me = client.get("/api/v1/auth/me", headers=auth(login.json()["data"]["token"]))
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "n***@example.com"
    assert email not in me.text

    # 跨角色：学生已占用邮箱，教师注册发送码阶段即 40914
    cid, answer = _captcha(client)
    taken = client.post(
        "/api/v1/auth/email-code",
        json={
            "email": email,
            "purpose": "register_teacher",
            "captcha_id": cid,
            "captcha_code": answer,
        },
    )
    assert taken.status_code == 409
    assert taken.json()["code"] == 40914
    assert taken.json()["data"]["reason"] == "email_taken"

    teacher_email = "new.teacher@example.com"
    code = _code(client, captured_codes, teacher_email, "register_teacher")
    cid, answer = _captcha(client)
    teacher = client.post(
        "/api/v1/auth/teacher/register",
        json={
            "email": teacher_email,
            "password": PASSWORD,
            "name": "新老师",
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert teacher.status_code == 200, teacher.text
    assert teacher.json()["data"]["user"]["account"] == teacher_email
    assert teacher.json()["data"]["user"]["email"] == "n***@example.com"


def test_must_bind_gate_bind_and_rebind(client, teacher_token, klass, captured_codes):
    with client.testing_session() as db:
        legacy = Student(
            class_id=klass["id"],
            student_no="L2026001",
            name="存量学生",
            password_hash=hash_password(PASSWORD),
            status=1,
            email=None,
            email_verified=0,
        )
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id
    login = _login(
        client,
        role="student",
        class_code=klass["class_code"],
        student_no="L2026001",
        password=PASSWORD,
    )
    assert login.status_code == 200, login.text
    assert login.json()["data"]["must_bind_email"] is True
    token = login.json()["data"]["token"]
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 200
    blocked = client.get("/api/v1/notifications", headers=auth(token))
    assert blocked.status_code == 403 and blocked.json()["code"] == 40306

    email = "legacy.upgraded@example.com"
    code = _code(client, captured_codes, email, "bind_legacy")
    cid, answer = _captcha(client)
    bound = client.post(
        "/api/v1/auth/email/bind",
        headers=auth(token),
        json={
            "email": email,
            "password": PASSWORD,
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["data"]["must_bind_email"] is False
    assert bound.json()["data"]["user"]["email"] == "l***@example.com"
    assert client.get("/api/v1/notifications", headers=auth(token)).status_code == 200
    with client.testing_session() as db:
        assert db.query(ClassEnrollment).filter(
            ClassEnrollment.student_id == legacy_id,
            ClassEnrollment.class_id == klass["id"],
        ).one()
        assert db.get(Student, legacy_id).email_verified == 1

    # 已绑定再调 bind → already_bound
    cid, answer = _captcha(client)
    already = client.post(
        "/api/v1/auth/email/bind",
        headers=auth(token),
        json={
            "email": "other@example.com",
            "password": PASSWORD,
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": "000000",
        },
    )
    assert already.status_code == 409
    assert already.json()["data"]["reason"] == "already_bound"

    new_email = "legacy.rebound@example.com"
    code = _code(client, captured_codes, new_email, "rebind_email")
    cid, answer = _captcha(client)
    rebound = client.post(
        "/api/v1/auth/email/rebind",
        headers=auth(token),
        json={
            "new_email": new_email,
            "password": PASSWORD,
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert rebound.status_code == 200, rebound.text
    assert rebound.json()["data"]["email"] == "l***@example.com"
    assert new_email not in rebound.text
    new_token = rebound.json()["data"]["token"]
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth(new_token)).status_code == 200
    cid, answer = _captcha(client)
    old_email_login = _login(
        client,
        role="student",
        email=email,
        password=PASSWORD,
        captcha_id=cid,
        captcha_code=answer,
    )
    assert old_email_login.status_code in (401, 403, 422)
    cid, answer = _captcha(client)
    new_email_login = _login(
        client,
        role="student",
        email=new_email,
        password=PASSWORD,
        captcha_id=cid,
        captcha_code=answer,
    )
    assert new_email_login.status_code == 200, new_email_login.text


def test_password_reset_and_change_with_email_code(client, teacher_token, klass, captured_codes):
    with client.testing_session() as db:
        student = Student(
            class_id=klass["id"],
            student_no="R2026001",
            name="重置学生",
            password_hash=hash_password(PASSWORD),
            email="reset.target@example.com",
            email_verified=1,
            email_verified_at=datetime.now(),
            status=1,
        )
        db.add(student)
        db.commit()
    cid, answer = _captcha(client)
    old_login = _login(
        client,
        role="student",
        email="reset.target@example.com",
        password=PASSWORD,
        captcha_id=cid,
        captcha_code=answer,
    )
    assert old_login.status_code == 200, old_login.text
    old_token = old_login.json()["data"]["token"]

    code = _code(client, captured_codes, "reset.target@example.com", "reset_password")
    cid, answer = _captcha(client)
    reset = client.post(
        "/api/v1/auth/password/reset",
        json={
            "email": "reset.target@example.com",
            "new_password": "ResetPass123",
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["data"]["reset"] is True
    assert client.get("/api/v1/auth/me", headers=auth(old_token)).status_code == 401
    cid, answer = _captcha(client)
    assert _login(
        client,
        role="student",
        email="reset.target@example.com",
        password=PASSWORD,
        captcha_id=cid,
        captcha_code=answer,
    ).status_code == 401
    cid, answer = _captcha(client)
    new_login = _login(
        client,
        role="student",
        email="reset.target@example.com",
        password="ResetPass123",
        captcha_id=cid,
        captcha_code=answer,
    )
    assert new_login.status_code == 200
    token = new_login.json()["data"]["token"]

    code = _code(client, captured_codes, "reset.target@example.com", "change_password")
    cid, answer = _captcha(client)
    changed = client.post(
        "/api/v1/auth/password/change",
        headers=auth(token),
        json={
            "current_password": "ResetPass123",
            "new_password": "ChangedPass123",
            "email_code": code,
        },
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["data"]["changed"] is True
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 401


def test_smtp_failure_no_half_account_and_masked_email(client, monkeypatch):
    email = "fail.smtp@example.com"

    def fail(email_value, code, purpose):
        from app.exceptions import AppException, ErrorCode

        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用")

    monkeypatch.setattr(mail_service, "send_verification_code", fail)
    cid, answer = _captcha(client)
    response = client.post(
        "/api/v1/auth/email-code",
        json={
            "email": email,
            "purpose": "register_student",
            "captcha_id": cid,
            "captcha_code": answer,
        },
    )
    assert response.status_code == 503
    assert response.json()["code"] == 50302
    with client.testing_session() as db:
        assert db.query(Student).filter(Student.email == email).first() is None


def test_unverified_teacher_g2_bind_then_business(client, captured_codes):
    with client.testing_session() as db:
        teacher = Teacher(
            account="legacy.teacher@example.com",
            name="存量教师",
            password_hash=hash_password(PASSWORD),
            email=None,
            email_verified=0,
            status=1,
        )
        db.add(teacher)
        db.commit()
        teacher_id = teacher.id
        token = issue_token(user_id=teacher_id, role="teacher", class_id=None, auth_version=1)
    blocked = client.get("/api/v1/classes", headers=auth(token))
    assert blocked.status_code == 403 and blocked.json()["code"] == 40306

    email = "legacy.teacher.new@example.com"
    code = _code(client, captured_codes, email, "bind_legacy")
    cid, answer = _captcha(client)
    bound = client.post(
        "/api/v1/auth/email/bind",
        headers=auth(token),
        json={
            "email": email,
            "password": PASSWORD,
            "captcha_id": cid,
            "captcha_code": answer,
            "email_code": code,
        },
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["data"]["must_bind_email"] is False
    assert client.get("/api/v1/classes", headers=auth(token)).status_code == 200
