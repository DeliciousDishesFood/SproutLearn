"""M-A 邮件服务：QQ SMTP 465 SSL；失败 fail-closed，绝不记录验证码/凭证。"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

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
    user = (settings.email_smtp_user or "").strip()
    password = (settings.email_smtp_password or "").strip()
    host = (settings.email_smtp_host or "smtp.qq.com").strip()
    port = int(settings.email_smtp_port or 465)
    if not user or not password:
        logger.warning("email smtp not configured purpose={}", purpose)
        raise AppException(ErrorCode.EMAIL_SEND_FAILED, "邮件服务暂不可用")

    purpose_text = PURPOSE_TEXT.get(purpose, "账号操作")
    message = EmailMessage()
    message["Subject"] = f"青芽 SproutLearn {purpose_text}验证码"
    message["From"] = formataddr((settings.email_smtp_from_name or "青芽 SproutLearn", user))
    message["To"] = to_email
    message_id = make_msgid(domain=host)
    message["Message-ID"] = message_id
    message.set_content(
        f"你的{purpose_text}验证码是：{code}\n\n"
        "验证码 10 分钟内有效，仅可使用一次。\n"
        "如非本人操作，请忽略本邮件。"
    )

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
