"""M-A 邮件服务：SMTP（本地开发）或 Resend HTTPS API（云环境屏蔽出网 SMTP 时）。

失败一律 fail-closed，绝不记录验证码或凭证。
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

import httpx
from loguru import logger

from app.config import get_settings
from app.exceptions import AppException, ErrorCode

PURPOSE_TEXT = {
    "register": "注册账号",
    "reset": "重置密码",
    "bind": "绑定邮箱",
    "rebind": "换绑邮箱",
    "change_password": "修改密码",
}


def _mask_email(email: str) -> str:
    value = (email or "").strip()
    if "@" not in value:
        return "***"
    local, domain = value.split("@", 1)
    return f"{local[:1] or '*'}***@{domain}"


def send_verification_code(to_email: str, code: str, purpose: str) -> str:
    settings = get_settings()
    purpose_text = PURPOSE_TEXT.get(purpose, "账号操作")
    subject = f"青芽 SproutLearn {purpose_text}验证码"
    text = (
        f"你的{purpose_text}验证码是：{code}\n\n"
        "验证码 10 分钟内有效，仅可使用一次。\n"
        "如非本人操作，请忽略本邮件。"
    )
    provider = (settings.email_provider or "smtp").strip().lower()
    if provider == "resend":
        return _send_via_resend(settings, to_email, subject, text, purpose)
    return _send_via_smtp(settings, to_email, subject, text, purpose)


def _send_via_resend(settings, to_email: str, subject: str, text: str, purpose: str) -> str:
    api_key = (settings.resend_api_key or "").strip()
    from_address = (settings.email_from_address or "").strip()
    if not api_key or not from_address:
        logger.warning("email resend not configured purpose={}", purpose)
        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用")
    from_name = (settings.email_smtp_from_name or "青芽 SproutLearn").strip()
    payload = {
        "from": f"{from_name} <{from_address}>",
        "to": [to_email],
        "subject": subject,
        "text": text,
    }
    base_url = (settings.email_api_base_url or "https://api.resend.com").rstrip("/")
    url = f"{base_url}/emails"
    try:
        response = httpx.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=settings.email_send_timeout_seconds,
        )
        response.raise_for_status()
        message_id = str((response.json() or {}).get("id") or "")
    except (httpx.HTTPError, ValueError) as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning(
            "email send failed provider=resend purpose={} to={} status={} error={}",
            purpose,
            _mask_email(to_email),
            status,
            type(exc).__name__,
        )
        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用") from exc
    logger.info(
        "email sent provider=resend purpose={} to={} id={}",
        purpose,
        _mask_email(to_email),
        message_id,
    )
    return message_id


def _send_via_smtp(settings, to_email: str, subject: str, text: str, purpose: str) -> str:
    user = (settings.email_smtp_user or "").strip()
    password = (settings.email_smtp_password or "").strip()
    host = (settings.email_smtp_host or "smtp.qq.com").strip()
    port = int(settings.email_smtp_port or 465)
    if not user or not password:
        logger.warning("email smtp not configured purpose={}", purpose)
        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((settings.email_smtp_from_name or "青芽 SproutLearn", user))
    message["To"] = to_email
    message_id = make_msgid(domain=host)
    message["Message-ID"] = message_id
    message.set_content(text)

    server = None
    try:
        server = smtplib.SMTP_SSL(
            host,
            port,
            timeout=settings.email_send_timeout_seconds,
            context=ssl.create_default_context(),
        )
        server.login(user, password)
        server.send_message(message)
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        logger.warning(
            "email send failed purpose={} to={} error={}",
            purpose,
            _mask_email(to_email),
            type(exc).__name__,
        )
        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用") from exc
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:  # noqa: BLE001 - 清理连接失败不影响已发送结果
                pass
    return message_id
