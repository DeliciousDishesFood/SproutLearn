"""基于 Redis 的滑动窗口限流与登录失败计数（Redis 异常时启用进程内补偿限流）。"""

from __future__ import annotations

import threading
import time
import uuid

import redis
from fastapi import Request
from loguru import logger

from app.exceptions import AppException, ErrorCode
from app.redis_client import get_redis_client

# Redis 不可用时的进程内兜底计数：key -> (窗口起点, 次数, 窗口秒数)
_LOCAL_BUCKETS: dict[str, tuple[float, int, int]] = {}
_LOCAL_LOCK = threading.Lock()
_LOCAL_SWEEP_AT = 0.0
_LOCAL_SWEEP_SECONDS = 60


def _sweep_local(now: float) -> None:
    global _LOCAL_SWEEP_AT
    if now - _LOCAL_SWEEP_AT < _LOCAL_SWEEP_SECONDS:
        return
    _LOCAL_SWEEP_AT = now
    for key, (started, _, window) in list(_LOCAL_BUCKETS.items()):
        if now - started >= window:
            _LOCAL_BUCKETS.pop(key, None)


def local_hit(key: str, limit: int, window: int) -> bool:
    """进程内固定窗口兜底；Redis 故障时至少保留基础防护（多 worker 各自计数）。"""
    now = time.monotonic()
    with _LOCAL_LOCK:
        _sweep_local(now)
        started, count, saved_window = _LOCAL_BUCKETS.get(key, (now, 0, window))
        if now - started >= window:
            started, count = now, 0
        count += 1
        _LOCAL_BUCKETS[key] = (started, count, saved_window)
        return count <= limit


def local_failure_count(key: str) -> int:
    now = time.monotonic()
    with _LOCAL_LOCK:
        item = _LOCAL_BUCKETS.get(key)
        if item is None:
            return 0
        started, count, window = item
        if now - started >= window:
            _LOCAL_BUCKETS.pop(key, None)
            return 0
        return count


def local_clear(key: str) -> None:
    with _LOCAL_LOCK:
        _LOCAL_BUCKETS.pop(key, None)


def parse_rule(rule: str) -> tuple[int, int]:
    """解析 `次数/窗口秒` 配置；格式错误时抛 ValueError（启动期尽早暴露）。"""
    limit_text, window_text = rule.split("/", 1)
    limit = int(limit_text)
    window = int(window_text)
    if limit <= 0 or window <= 0:
        raise ValueError(f"非法限流规则: {rule}")
    return limit, window


def client_ip(request: Request) -> str:
    """优先取反代透传的真实 IP，缺省回退直连地址。"""
    forwarded = request.headers.get("X-Real-IP") or request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def hit(key: str, rule: str) -> bool:
    """滑动窗口计数；返回 True 表示放行。

    使用 ZSET 记录窗口内每次请求，避免固定窗口在边界处约 2 倍的突发穿透。
    Redis 异常时切换到进程内补偿限流，不再无条件下放行。
    """
    limit, window = parse_rule(rule)
    now_ms = int(time.time() * 1000)
    member = f"{now_ms}:{uuid.uuid4().hex}"
    try:
        client = get_redis_client()
        pipe = client.pipeline()
        pipe.zremrangebyscore(key, 0, now_ms - window * 1000)
        pipe.zcard(key)
        pipe.zadd(key, {member: now_ms})
        pipe.expire(key, window)
        count = int(pipe.execute()[1])
        return count < limit
    except redis.RedisError as exc:
        logger.warning("限流 Redis 不可用，启用进程内补偿限流 key={}: {}", key, exc)
        return local_hit(key, limit, window)


def enforce(key: str, rule: str) -> None:
    """命中限流抛 42901。"""
    if not hit(key, rule):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁，请稍后再试")


def failure_count(key: str, window: int | None = None) -> int:
    try:
        raw = get_redis_client().get(key)
        return int(raw or 0)
    except (redis.RedisError, TypeError, ValueError) as exc:
        logger.warning("读取登录失败计数失败，使用进程内计数: {}", exc)
        return local_failure_count(key)


def is_failure_blocked(key: str, rule: str) -> bool:
    limit, window = parse_rule(rule)
    return failure_count(key, window) >= limit


def record_failure(key: str, rule: str) -> None:
    _, window = parse_rule(rule)
    try:
        client = get_redis_client()
        count = client.incr(key)
        if count == 1:
            client.expire(key, window)
    except redis.RedisError as exc:
        logger.warning("记录登录失败计数失败，写入进程内计数: {}", exc)
        local_hit(key, 2**31 - 1, window)


def clear_failure(key: str) -> None:
    try:
        get_redis_client().delete(key)
    except redis.RedisError as exc:
        logger.warning("清理登录失败计数失败: {}", exc)
    local_clear(key)
