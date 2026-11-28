"""M1 悬浮助手配额（Redis 原子预占；故障 fail-open 放行）。"""

from __future__ import annotations

from dataclasses import dataclass

from loguru import logger
from redis.exceptions import ResponseError

from app.config import get_settings
from app.deps import CurrentUser
from app.redis_client import get_redis_client
from app.utils import cache_keys
from app.utils.time import now_naive

@dataclass
class QuotaResult:
    allowed: bool
    degraded: bool
    used: int
    limit: int
    reason: str | None = None
    cooldown_remaining: int = 0


def _limit(role: str) -> int:
    settings = get_settings()
    return (
        settings.ai_assistant_student_daily
        if role == "student"
        else settings.ai_assistant_teacher_daily
    )


def _date() -> str:
    return now_naive().date().isoformat()


_RESERVE_LUA = """
local used = tonumber(redis.call('GET', KEYS[1]) or '0')
local limit = tonumber(ARGV[1])
if used >= limit then return {-1, used} end
if tonumber(ARGV[2]) > 0 then
  local ok = redis.call('SET', KEYS[2], '1', 'NX', 'EX', ARGV[2])
  if not ok then return {-2, used} end
end
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], 172800) end
return {1, n}
"""


def reserve(current: CurrentUser) -> QuotaResult:
    role = current.role
    limit = _limit(role)
    daily = cache_keys.assistant_daily_key(role, current.user_id, _date())
    cooldown = cache_keys.assistant_cooldown_key(role, current.user_id)
    seconds = get_settings().ai_assistant_student_cooldown_seconds if role == "student" else 0
    try:
        client = get_redis_client()
        try:
            result = client.eval(_RESERVE_LUA, 2, daily, cooldown, limit, seconds)
            code, used = int(result[0]), int(result[1])
            if code == -1:
                return QuotaResult(False, False, used, limit, "daily_exceeded")
            if code == -2:
                ttl = int(client.ttl(cooldown) or seconds)
                return QuotaResult(False, False, used, limit, "cooldown", ttl)
            return QuotaResult(True, False, used, limit)
        except ResponseError:
            # fakeredis 等不支持 Lua：非原子回退（仅测试/旧 Redis）
            used = int(client.get(daily) or 0)
            if used >= limit:
                return QuotaResult(False, False, used, limit, "daily_exceeded")
            if seconds > 0 and not client.set(cooldown, "1", nx=True, ex=seconds):
                ttl = int(client.ttl(cooldown) or seconds)
                return QuotaResult(False, False, used, limit, "cooldown", ttl)
            used = int(client.incr(daily))
            if used == 1:
                client.expire(daily, 172800)
            if used > limit:
                client.decr(daily)
                return QuotaResult(False, False, limit, limit, "daily_exceeded")
            return QuotaResult(True, False, used, limit)
    except Exception as exc:  # noqa: BLE001 - Redis 故障 fail-open，只告警
        logger.warning(f"assistant quota redis degraded: {type(exc).__name__}")
        return QuotaResult(True, True, 0, limit)


def quota_status(current: CurrentUser) -> dict:
    role = current.role
    limit = _limit(role)
    daily = cache_keys.assistant_daily_key(role, current.user_id, _date())
    cooldown = cache_keys.assistant_cooldown_key(role, current.user_id)
    try:
        client = get_redis_client()
        used = int(client.get(daily) or 0)
        ttl = int(client.ttl(cooldown) or 0)
        return {
            "role": role,
            "date": _date(),
            "daily_limit": limit,
            "used": used,
            "remaining": max(0, limit - used),
            "cooldown_remaining": max(0, ttl),
            "degraded": False,
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("assistant quota query degraded: {}", type(exc).__name__)
        return {
            "role": role,
            "date": _date(),
            "daily_limit": limit,
            "used": 0,
            "remaining": None,
            "cooldown_remaining": 0,
            "degraded": True,
        }
