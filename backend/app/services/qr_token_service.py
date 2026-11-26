"""M-A 扫码入班令牌：HMAC 签名、10 分钟 TTL、邀请码实时校验。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from app.config import get_settings
from app.exceptions import AppException, ErrorCode


def _key() -> bytes:
    return hmac.new(
        get_settings().secret_key.encode("utf-8"),
        b"enroll-token:v1",
        hashlib.sha256,
    ).digest()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _sign(payload_b64: str) -> str:
    return _b64(hmac.new(_key(), payload_b64.encode("ascii"), hashlib.sha256).digest())


def issue(class_id: int, invite_id: int) -> tuple[str, int]:
    now = int(time.time())
    exp = now + get_settings().enroll_qr_ttl_seconds
    payload = {
        "v": 1,
        "class_id": class_id,
        "invite_id": invite_id,
        "iat": now,
        "exp": exp,
        "nonce": secrets.token_urlsafe(12),
    }
    payload_b64 = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    return f"{payload_b64}.{_sign(payload_b64)}", exp


def verify(token: str) -> dict[str, Any]:
    try:
        payload_b64, signature = token.split(".", 1)
        expected = _sign(payload_b64)
        if not hmac.compare_digest(signature, expected):
            raise ValueError("bad signature")
        payload = json.loads(_unb64(payload_b64))
        if payload.get("v") != 1 or int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("expired")
        if not payload.get("class_id") or not payload.get("invite_id"):
            raise ValueError("missing")
        return payload
    except Exception as exc:  # noqa: BLE001 - 统一 40917，不泄露细节
        raise AppException(ErrorCode.QR_TOKEN_INVALID, "二维码已失效，请让老师刷新") from exc
