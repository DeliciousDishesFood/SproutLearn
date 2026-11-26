"""M-A 邮箱验证码：6 位、TTL 10 分钟、冷却/小时配额、一次性校验。"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import uuid

import redis

from app.config import get_settings
from app.exceptions import AppException, ErrorCode
from app.middleware import rate_limit
from app.redis_client import get_redis_client
from app.services import mail_service
from app.utils import cache_keys


def _redis():
    return get_redis_client()


def _email_hash(email: str) -> str:
    return hashlib.sha256((email or "").strip().lower().encode("utf-8")).hexdigest()


def _code_hash(code: str) -> str:
    key = f"{get_settings().secret_key}:email-code".encode("utf-8")
    return hmac.new(key, code.encode("utf-8"), hashlib.sha256).hexdigest()


def send(email: str, purpose: str, *, ip: str | None = None, deliver: bool = True) -> None:
    settings = get_settings()
    normalized = (email or "").strip().lower()
    if not normalized or "@" not in normalized:
        raise AppException(ErrorCode.VALIDATION_ERROR, "邮箱格式不正确", http_status=400)
    if ip and not rate_limit.hit(cache_keys.rate_email_code_ip_key(ip), settings.rate_limit_email_code):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁，请稍后再试")

    email_hash = _email_hash(normalized)
    cooldown_key = cache_keys.email_cooldown_key(purpose, email_hash)
    quota_key = cache_keys.email_quota_key(email_hash)
    client = _redis()
    try:
        now = time.time()
        pipe = client.pipeline()
        pipe.zremrangebyscore(quota_key, 0, now - 3600)
        pipe.zcard(quota_key)
        count = int(pipe.execute()[1])
        if count >= settings.email_code_hourly_quota:
            raise AppException(ErrorCode.EMAIL_CODE_QUOTA, "今日发送次数已达上限")
        acquired = client.set(
            cooldown_key, "1", nx=True, ex=settings.email_code_cooldown_seconds
        )
        if not acquired:
            raise AppException(ErrorCode.EMAIL_CODE_COOLDOWN, "发送过于频繁，请稍后再试")
        member = f"{time.time_ns()}:{uuid.uuid4().hex}"
        client.zadd(quota_key, {member: now})
        client.expire(quota_key, 3600)
        if not deliver:
            return
    except AppException:
        raise
    except redis.RedisError as exc:
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc

    length = max(4, int(settings.email_code_length))
    code = f"{secrets.randbelow(10 ** length):0{length}d}"
    code_key = cache_keys.email_code_key(purpose, email_hash)
    try:
        client.setex(
            code_key,
            settings.email_code_ttl_seconds,
            json.dumps({"code_hash": _code_hash(code), "attempts": 0}),
        )
    except redis.RedisError as exc:
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    try:
        mail_service.send_verification_code(normalized, code, purpose)
    except Exception:
        # 邮件失败 fail-closed：删除刚写入的码与冷却，允许用户重试
        try:
            client.delete(code_key, cooldown_key)
            client.zrem(quota_key, member)
        except redis.RedisError:
            pass
        raise


def verify(email: str, purpose: str, code: str) -> None:
    settings = get_settings()
    email_hash = _email_hash(email)
    key = cache_keys.email_code_key(purpose, email_hash)
    try:
        client = _redis()
        ttl = client.ttl(key)
        raw = client.getdel(key)
    except redis.RedisError as exc:
        raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    if not raw:
        raise AppException(ErrorCode.EMAIL_CODE_INVALID, "邮箱验证码错误或已过期")
    try:
        data = json.loads(raw)
        expected = str(data.get("code_hash"))
        attempts = int(data.get("attempts", 0))
    except (TypeError, ValueError):
        raise AppException(ErrorCode.EMAIL_CODE_INVALID, "邮箱验证码错误或已过期")
    actual = _code_hash(str(code or "").strip())
    if hmac.compare_digest(actual, expected):
        return
    attempts += 1
    if attempts < settings.email_code_max_attempts and ttl and ttl > 0:
        try:
            client.setex(
                key,
                ttl,
                json.dumps({"code_hash": expected, "attempts": attempts}),
            )
        except redis.RedisError as exc:
            raise AppException(ErrorCode.DEPENDENCY_UNAVAILABLE, "验证码服务暂不可用") from exc
    raise AppException(ErrorCode.EMAIL_CODE_INVALID, "邮箱验证码错误或已过期")
