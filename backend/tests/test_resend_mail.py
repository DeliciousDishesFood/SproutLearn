"""邮件通道：Resend HTTPS API 直发与失败降级行为。"""

from __future__ import annotations

import httpx
import pytest

from app.config import get_settings
from app.exceptions import AppException
from app.services import mail_service


def _use_resend(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "resend")
    monkeypatch.setattr(settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(settings, "email_from_address", "no-reply@sproutlearn.shiora.cc")


def test_resend_posts_verification_mail_over_https(monkeypatch):
    _use_resend(monkeypatch)
    captured: dict = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured.update({"url": url, "json": json, "headers": headers})
        return httpx.Response(200, json={"id": "msg_1"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(mail_service.httpx, "post", fake_post)
    message_id = mail_service.send_verification_code("student@qq.com", "123456", "register")

    assert message_id == "msg_1"
    assert captured["url"].endswith("/emails")
    assert captured["headers"]["Authorization"] == "Bearer re_test_key"
    assert captured["json"]["to"] == ["student@qq.com"]
    assert "123456" in captured["json"]["text"]
    assert "no-reply@sproutlearn.shiora.cc" in captured["json"]["from"]


def test_resend_failure_raises_without_leaking_code(monkeypatch, caplog):
    _use_resend(monkeypatch)

    def fake_post(url, json=None, headers=None, timeout=None):
        return httpx.Response(401, json={"message": "invalid key"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(mail_service.httpx, "post", fake_post)
    with pytest.raises(AppException):
        mail_service.send_verification_code("student@qq.com", "654321", "reset")
    assert "654321" not in caplog.text


def test_resend_requires_key(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "resend")
    monkeypatch.setattr(settings, "resend_api_key", "")
    monkeypatch.setattr(settings, "email_from_address", "")
    with pytest.raises(AppException):
        mail_service.send_verification_code("student@qq.com", "111111", "bind")
