"""QQ 回复字数语义与两条认证契约回归。"""

from __future__ import annotations

from types import SimpleNamespace

from app.deps import CurrentUser
from app.schemas.auth import EmailRebindRequest, PasswordResetRequest
from app.services import ma_auth_service
from app.services.bot_chat_service import effective_max_chars
from tests.conftest import PASSWORD


def _cfg(value):
    return SimpleNamespace(bot_chat_max_chars=value)


def test_reply_cap_cases():
    settings = SimpleNamespace(qq_bot_reply_max_chars=2000)
    assert effective_max_chars(_cfg(300), settings) == 300
    assert effective_max_chars(_cfg(800), settings) == 800
    assert effective_max_chars(_cfg(2000), settings) == 2000
    assert effective_max_chars(_cfg(5000), settings) == 2000
    assert effective_max_chars(_cfg(None), settings) == 1200


def test_reset_password_unregistered_is_enumeration_safe(client, monkeypatch):
    monkeypatch.setattr(ma_auth_service, "_verify_captcha", lambda payload, required=True: None)
    payload = PasswordResetRequest(
        email="not-registered@example.com", new_password="NewPass@123",
        captcha_id="x", captcha_code="ABCD", email_code="123456",
    )
    with client.testing_session() as db:
        result = ma_auth_service.reset_password(db, payload)
    assert result == {"reset": True}


def test_rebind_email_rotates_auth_version(client, teacher, monkeypatch):
    monkeypatch.setattr(ma_auth_service, "_verify_captcha", lambda payload, required=True: None)
    monkeypatch.setattr(ma_auth_service, "_verify_email_code", lambda *args, **kwargs: None)
    current = CurrentUser(
        user_id=teacher["user"]["id"], role="teacher", class_id=None, jti="t", exp=0,
    )
    payload = EmailRebindRequest(
        new_email="rebind-contract@example.com", password=PASSWORD,
        captcha_id="x", captcha_code="ABCD", email_code="123456",
    )
    with client.testing_session() as db:
        result = ma_auth_service.rebind_email(db, current, payload)
    assert result["token"]
    old = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {teacher['token']}"})
    new = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {result['token']}"})
    assert old.status_code == 401
    assert new.status_code == 200
