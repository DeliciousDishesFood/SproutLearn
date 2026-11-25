"""限流：滑动窗口与 Redis 故障时的进程内补偿。"""

from __future__ import annotations

import redis

from app.middleware import rate_limit


def test_sliding_window_blocks_after_limit(client):
    key = "test:rate:sliding"
    assert all(rate_limit.hit(key, "5/300") for _ in range(5))
    assert rate_limit.hit(key, "5/300") is False


def test_redis_down_falls_back_to_local_counter(client, monkeypatch):
    def broken_client():
        raise redis.RedisError("redis down")

    monkeypatch.setattr(rate_limit, "get_redis_client", broken_client)
    key = "test:rate:local"
    rate_limit.local_clear(key)
    try:
        assert all(rate_limit.hit(key, "3/60") for _ in range(3))
        assert rate_limit.hit(key, "3/60") is False
    finally:
        rate_limit.local_clear(key)


def test_redis_down_login_failure_counter_still_blocks(client, monkeypatch):
    def broken_client():
        raise redis.RedisError("redis down")

    monkeypatch.setattr(rate_limit, "get_redis_client", broken_client)
    key = "test:rate:login-fail"
    rate_limit.local_clear(key)
    try:
        for _ in range(5):
            rate_limit.record_failure(key, "5/900")
        assert rate_limit.is_failure_blocked(key, "5/900") is True
        rate_limit.clear_failure(key)
        assert rate_limit.is_failure_blocked(key, "5/900") is False
    finally:
        rate_limit.local_clear(key)
