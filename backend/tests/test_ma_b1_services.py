"""M-A B1：验证码、邮件、二维码服务与设置验收。"""

from __future__ import annotations

import re
import smtplib
from email.message import EmailMessage

import pytest
from sqlalchemy import inspect

from app.config import get_settings
from app.exceptions import AppException
from app.redis_client import get_redis_client
from app.services import captcha_service, email_code_service, mail_service, qr_service
from app.utils import cache_keys


def _captcha_answer(svg: str) -> str:
    return "".join(re.findall(r">([A-Z0-9])</text>", svg))


def test_captcha_replay_attempts_and_expiry(client):
    issued = captcha_service.issue()
    answer = _captcha_answer(issued["svg"])
    assert len(answer) == 4
    assert 'viewBox="0 0 120 40"' in issued["svg"]
    assert "polyline" in issued["svg"]
    captcha_service.verify(issued["captcha_id"], answer)
    with pytest.raises(AppException) as replay:
        captcha_service.verify(issued["captcha_id"], answer)
    assert replay.value.code == 40002

    issued = captcha_service.issue()
    answer = _captcha_answer(issued["svg"])
    correct_after_limit = None
    for _ in range(3):
        with pytest.raises(AppException):
            captcha_service.verify(issued["captcha_id"], "XXXX")
    with pytest.raises(AppException) as blocked:
        captcha_service.verify(issued["captcha_id"], answer)
    assert blocked.value.code == 40002
    assert correct_after_limit is None

    issued = captcha_service.issue()
    get_redis_client().delete(cache_keys.captcha_key(issued["captcha_id"]))
    with pytest.raises(AppException) as expired:
        captcha_service.verify(issued["captcha_id"], _captcha_answer(issued["svg"]))
    assert expired.value.code == 40002


def test_captcha_ip_rate_limit(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_captcha", "1/60")
    captcha_service.issue(ip="203.0.113.9")
    with pytest.raises(AppException) as limited:
        captcha_service.issue(ip="203.0.113.9")
    assert limited.value.code == 42901


def test_email_code_replay_expiry_and_purpose(client, monkeypatch):
    sent = []
    monkeypatch.setattr(
        mail_service,
        "send_verification_code",
        lambda email, code, purpose: sent.append((email, code, purpose)),
    )
    email = "Student@Example.com"
    email_code_service.send(email, "register")
    assert len(sent) == 1
    assert len(sent[0][1]) == 6 and sent[0][1].isdigit()
    assert sent[0][0] == "student@example.com"
    # 键不含明文邮箱
    keys = [key for key in get_redis_client().scan_iter("email:code:*")]
    assert keys and all("student" not in key and "example" not in key for key in keys)

    code = sent[0][1]
    email_code_service.verify(email, "register", code)
    with pytest.raises(AppException) as replay:
        email_code_service.verify(email, "register", code)
    assert replay.value.code == 40003

    sent.clear()
    get_redis_client().delete(cache_keys.email_cooldown_key("reset", email_code_service._email_hash(email)))
    email_code_service.send(email, "reset")
    reset_code = sent[0][1]
    with pytest.raises(AppException) as wrong_purpose:
        email_code_service.verify(email, "register", reset_code)
    assert wrong_purpose.value.code == 40003

    get_redis_client().delete(
        cache_keys.email_code_key("reset", email_code_service._email_hash(email))
    )
    with pytest.raises(AppException) as expired:
        email_code_service.verify(email, "reset", reset_code)
    assert expired.value.code == 40003


def test_email_code_cooldown_quota_and_attempts(client, monkeypatch):
    sent = []
    monkeypatch.setattr(
        mail_service,
        "send_verification_code",
        lambda email, code, purpose: sent.append(code),
    )
    email = "quota@example.com"
    email_code_service.send(email, "register")
    with pytest.raises(AppException) as cooldown:
        email_code_service.send(email, "register")
    assert cooldown.value.code == 42902

    hash_value = email_code_service._email_hash(email)
    for _ in range(4):
        get_redis_client().delete(cache_keys.email_cooldown_key("register", hash_value))
        email_code_service.send(email, "register")
    get_redis_client().delete(cache_keys.email_cooldown_key("register", hash_value))
    with pytest.raises(AppException) as quota:
        email_code_service.send(email, "register")
    assert quota.value.code == 42903

    # 新邮箱：连续 5 次错误后即使正确也失效
    other = "attempts@example.com"
    get_redis_client().delete(cache_keys.email_cooldown_key("register", email_code_service._email_hash(other)))
    email_code_service.send(other, "register")
    code = sent[-1]
    for _ in range(5):
        with pytest.raises(AppException):
            email_code_service.verify(other, "register", "000000")
    with pytest.raises(AppException) as blocked:
        email_code_service.verify(other, "register", code)
    assert blocked.value.code == 40003


def test_mail_failure_and_no_code_in_log(client, monkeypatch, caplog):
    settings = get_settings()
    monkeypatch.setattr(settings, "email_smtp_user", "")
    monkeypatch.setattr(settings, "email_smtp_password", "")
    with pytest.raises(AppException) as missing:
        mail_service.send_verification_code("a@example.com", "123456", "register")
    assert missing.value.code == 50302

    class BrokenSMTP:
        def __init__(self, *args, **kwargs):
            raise smtplib.SMTPException("smtp down")

    monkeypatch.setattr(settings, "email_smtp_user", "sender@example.com")
    monkeypatch.setattr(settings, "email_smtp_password", "not-a-real-password")
    monkeypatch.setattr(smtplib, "SMTP_SSL", BrokenSMTP)
    with caplog.at_level("WARNING"):
        with pytest.raises(AppException) as failed:
            mail_service.send_verification_code("student@example.com", "654321", "register")
    assert failed.value.code == 50302
    text = caplog.text
    assert "654321" not in text
    assert "not-a-real-password" not in text
    assert "student@example.com" not in text


def test_mail_success_builds_code_only_body(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "email_smtp_user", "sender@example.com")
    monkeypatch.setattr(settings, "email_smtp_password", "not-a-real-password")
    captured = {}

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            captured["args"] = args

        def login(self, user, password):
            captured["login"] = (user, password)

        def send_message(self, message: EmailMessage):
            captured["message"] = message

        def quit(self):
            captured["quit"] = True

    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    mail_service.send_verification_code("student@example.com", "246810", "register")
    message = captured["message"]
    body = message.get_content()
    assert "246810" in body
    assert "10 分钟" in body
    assert "student@example.com" not in body
    assert captured["quit"] is True


def test_qr_success_and_failure_fallback(monkeypatch, caplog):
    svg = qr_service.render_svg("https://example.test/join/scan?token=abc")
    assert svg and "<svg" in svg and "<path" in svg

    class BrokenQR:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("qr engine down")

    import qrcode

    monkeypatch.setattr(qrcode, "QRCode", BrokenQR)
    with caplog.at_level("WARNING"):
        assert qr_service.render_svg("https://example.test/join/scan?token=secret-token") is None
    assert "secret-token" not in caplog.text


def test_migration_metadata_columns_and_settings(client):
    settings = get_settings()
    for name in (
        "captcha_ttl_seconds",
        "captcha_max_attempts",
        "email_code_ttl_seconds",
        "email_code_length",
        "email_code_cooldown_seconds",
        "email_code_hourly_quota",
        "email_code_max_attempts",
        "enroll_qr_ttl_seconds",
        "rate_limit_captcha",
        "rate_limit_email_code",
        "rate_limit_enroll",
        "qq_active_class_ttl_seconds",
        "due_at_min_buffer_minutes",
        "public_web_base_url",
        "email_smtp_user",
        "email_smtp_password",
        "email_smtp_host",
        "email_smtp_port",
        "email_smtp_from_name",
        "email_send_timeout_seconds",
    ):
        assert hasattr(settings, name), name

    with client.testing_session() as db:
        student_columns = {column["name"] for column in inspect(db.get_bind()).get_columns("student")}
        teacher_columns = {column["name"] for column in inspect(db.get_bind()).get_columns("teacher")}
        assert {"email", "email_verified", "email_verified_at", "login_alias"} <= student_columns
        assert {"email_verified", "email_verified_at"} <= teacher_columns
        assert inspect(db.get_bind()).has_table("class_enrollment")
