"""M-A SVG 验证码：一次性、TTL、尝试上限与 IP 限流。"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from dataclasses import dataclass
from html import escape

import redis

from app.config import get_settings
from app.exceptions import AppException, ErrorCode
from app.middleware import rate_limit
from app.redis_client import get_redis_client
from app.utils import cache_keys

CAPTCHA_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@dataclass
class CaptchaIssue:
    captcha_id: str
    svg: str
    expires_in: int


def _redis():
    return get_redis_client()


def _answer_hash(answer: str) -> str:
    key = f"{get_settings().secret_key}:captcha".encode("utf-8")
    return hmac.new(key, answer.encode("utf-8"), hashlib.sha256).hexdigest()


def _render_svg(answer: str) -> str:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" '
        'viewBox="0 0 120 40" role="img" aria-label="图形验证码">',
        '<rect width="120" height="40" fill="#f4f7f5"/>',
    ]
    for _ in range(2):
        points = " ".join(
            f"{secrets.randbelow(121)},{secrets.randbelow(41)}" for _ in range(4)
        )
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="#9bb7a8" '
            f'stroke-width="{1 + secrets.randbelow(2)}" opacity="0.7"/>'
        )
    parts.append(
        f'<line x1="0" y1="{secrets.randbelow(40)}" x2="120" y2="{secrets.randbelow(40)}" '
        'stroke="#b7c9bd" stroke-width="1" opacity="0.6"/>'
    )
    for index, char in enumerate(answer):
        x = 12 + index * 25 + secrets.randbelow(5)
        y = 26 + secrets.randbelow(7)
        rotate = secrets.randbelow(37) - 18
        color = ("#1f5c43", "#2d6b50", "#194c38", "#356f56")[secrets.randbelow(4)]
        parts.append(
            f'<text x="{x}" y="{y}" transform="rotate({rotate} {x} {y})" '
            f'font-family="monospace" font-size="24" font-weight="700" '
            f'fill="{color}">{escape(char)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def issue(*, ip: str | None = None) -> dict:
    settings = get_settings()
    if ip and not rate_limit.hit(cache_keys.rate_captcha_ip_key(ip), settings.rate_limit_captcha):
        raise AppException(ErrorCode.RATE_LIMITED, "验证码请求过于频繁，请稍后再试")
    answer = "".join(secrets.choice(CAPTCHA_ALPHABET) for _ in range(4))
    captcha_id = uuid.uuid4().hex
    payload = json.dumps({"answer_hash": _answer_hash(answer), "attempts": 0})
    try:
        _redis().setex(cache_keys.captcha_key(captcha_id), settings.captcha_ttl_seconds, payload)
    except redis.RedisError as exc:
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    return {
        "captcha_id": captcha_id,
        "svg": _render_svg(answer),
        "expires_in": settings.captcha_ttl_seconds,
    }


def verify(captcha_id: str, code: str) -> None:
    settings = get_settings()
    key = cache_keys.captcha_key(captcha_id or "")
    try:
        client = _redis()
        ttl = client.ttl(key)
        raw = client.getdel(key)
    except redis.RedisError as exc:
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    if not raw:
        raise AppException(ErrorCode.CAPTCHA_INVALID, "图形验证码错误或已过期", http_status=400)
    try:
        data = json.loads(raw)
        expected = str(data.get("answer_hash"))
        attempts = int(data.get("attempts", 0))
    except (TypeError, ValueError):
        raise AppException(ErrorCode.CAPTCHA_INVALID, "图形验证码错误或已过期", http_status=400)
    actual = _answer_hash(str(code or "").strip().upper())
    if hmac.compare_digest(actual, expected):
        return
    attempts += 1
    if attempts < settings.captcha_max_attempts and ttl and ttl > 0:
        try:
            client.setex(
                key,
                ttl,
                json.dumps({"answer_hash": expected, "attempts": attempts}),
            )
        except redis.RedisError as exc:
            raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    raise AppException(ErrorCode.CAPTCHA_INVALID, "图形验证码错误或已过期", http_status=400)
