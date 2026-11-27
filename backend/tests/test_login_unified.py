"""统一邮箱登录：角色判定、旧入口移除、失败统一 40103。"""

from __future__ import annotations

import re

from tests.conftest import PASSWORD


def _captcha(client):
    data = client.get("/api/v1/auth/captcha").json()["data"]
    answer = "".join(re.findall(r">([A-Z0-9])</text>", data["svg"]))
    return data["captcha_id"], answer


def _login(client, email, password):
    cid, answer = _captcha(client)
    return client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
            "captcha_id": cid,
            "captcha_code": answer,
        },
    )


def test_unified_login_resolves_teacher_and_student(client, teacher, student):
    student_email = f"legacy-{student['user']['id']}@local.test"
    s = _login(client, student_email, PASSWORD)
    assert s.status_code == 200, s.text
    assert s.json()["data"]["role"] == "student"
    assert s.json()["data"]["user"]["role"] == "student"

    t = _login(client, teacher["user"]["account"], PASSWORD)
    assert t.status_code == 200, t.text
    assert t.json()["data"]["role"] == "teacher"
    assert t.json()["data"]["user"]["role"] == "teacher"


def test_legacy_role_and_class_code_payloads_rejected(client):
    cid, answer = _captcha(client)
    role_payload = {
        "role": "student",
        "email": "a@example.com",
        "password": PASSWORD,
        "captcha_id": cid,
        "captcha_code": answer,
    }
    r = client.post("/api/v1/auth/login", json=role_payload)
    assert r.status_code == 422
    assert r.json()["code"] == 40001

    cid, answer = _captcha(client)
    class_payload = {
        "class_code": "ABC123",
        "student_no": "20260101",
        "password": PASSWORD,
        "captcha_id": cid,
        "captcha_code": answer,
    }
    r = client.post("/api/v1/auth/login", json=class_payload)
    assert r.status_code == 422

    assert client.post("/api/v1/auth/student/login", json={}).status_code == 404


def test_teacher_account_login_retained(client, teacher):
    r = client.post(
        "/api/v1/auth/teacher/login",
        json={"account": teacher["user"]["account"], "password": PASSWORD},
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["role"] == "teacher"


def test_unknown_email_is_40103(client):
    r = _login(client, "no.such.user@example.com", PASSWORD)
    assert r.status_code == 401
    assert r.json()["code"] == 40103
    assert "不存在" not in r.json()["message"]
