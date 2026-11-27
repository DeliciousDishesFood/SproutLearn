"""Embedding 客户端：复用 LLM 错误分类/超时，批量调用 zhipu embedding-3。"""

from __future__ import annotations

import threading
import time
from typing import Protocol

import httpx

from app.config import Settings, get_settings
from app.services.llm.errors import LLMError

_CIRCUITS: dict[str, dict[str, float]] = {}
_CIRCUIT_LOCK = threading.Lock()


class EmbeddingProvider(Protocol):
    name: str
    model: str
    dimensions: int

    def available(self) -> bool: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class ZhipuEmbeddingProvider:
    name = "zhipu"
    model = "embedding-3"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.dimensions = settings.vector_dim

    def available(self) -> bool:
        return bool(self._settings.zhipu_api_key)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        url = self._settings.zhipu_base_url.rstrip("/") + "/embeddings"
        started = time.perf_counter()
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self._settings.zhipu_api_key}"},
                json={
                    "model": self.model,
                    "input": texts,
                    "dimensions": self.dimensions,
                },
                timeout=self._settings.embedding_timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise LLMError(LLMError.TIMEOUT, "embedding timeout") from exc
        except httpx.HTTPError as exc:
            raise LLMError(LLMError.SERVER_ERROR, "embedding transport error") from exc
        elapsed_ms = (time.perf_counter() - started) * 1000
        if response.status_code == 401:
            raise LLMError(LLMError.AUTH_FAILED, "embedding auth failed")
        if response.status_code == 429:
            raise LLMError(LLMError.RATE_LIMITED, "embedding rate limited")
        if response.status_code >= 500:
            raise LLMError(LLMError.SERVER_ERROR, "embedding server error")
        if response.status_code != 200:
            raise LLMError(LLMError.BAD_REQUEST, "embedding request rejected")
        try:
            payload = response.json()
            vectors = [item["embedding"] for item in payload["data"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise LLMError(LLMError.SERVER_ERROR, "embedding response malformed") from exc
        if len(vectors) != len(texts) or any(len(v) != self.dimensions for v in vectors):
            raise LLMError(LLMError.SERVER_ERROR, "embedding dimension mismatch")
        self.last_latency_ms = elapsed_ms
        return vectors


class EmbeddingClient:
    """按 provider 顺序尝试；批量切分；失败抛 LLMError。"""

    def __init__(
        self,
        providers: list[EmbeddingProvider],
        *,
        batch_size: int = 32,
        max_retries: int = 2,
        breaker_threshold: int = 3,
        breaker_cooldown_seconds: float = 60.0,
    ) -> None:
        self.providers = providers
        self.batch_size = max(1, batch_size)
        self.max_retries = max(0, max_retries)
        self.breaker_threshold = breaker_threshold
        self.breaker_cooldown_seconds = breaker_cooldown_seconds
        self.degraded = False

    def _breaker_open(self, name: str) -> bool:
        with _CIRCUIT_LOCK:
            state = _CIRCUITS.setdefault(name, {"failures": 0.0, "open_until": 0.0})
            if state["open_until"] and time.monotonic() < state["open_until"]:
                return True
            if state["open_until"]:
                state["open_until"] = 0.0
                state["failures"] = 0.0
            return False

    def _record(self, name: str, ok: bool) -> None:
        with _CIRCUIT_LOCK:
            state = _CIRCUITS.setdefault(name, {"failures": 0.0, "open_until": 0.0})
            if ok:
                state["failures"] = 0.0
                state["open_until"] = 0.0
                return
            state["failures"] += 1
            if state["failures"] >= self.breaker_threshold:
                state["open_until"] = time.monotonic() + self.breaker_cooldown_seconds
                state["failures"] = 0.0

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        chunks = [
            texts[start : start + self.batch_size]
            for start in range(0, len(texts), self.batch_size)
        ]
        result: list[list[float]] = []
        last_error: LLMError | None = None
        for provider in self.providers:
            if not provider.available() or self._breaker_open(provider.name):
                self.degraded = True
                continue
            try:
                for batch in chunks:
                    for attempt in range(self.max_retries + 1):
                        try:
                            result.extend(provider.embed(batch))
                            self._record(provider.name, True)
                            break
                        except LLMError as exc:
                            last_error = exc
                            retryable = exc.category in {
                                LLMError.TIMEOUT,
                                LLMError.SERVER_ERROR,
                                LLMError.RATE_LIMITED,
                            }
                            if not retryable or attempt >= self.max_retries:
                                raise
                            self.degraded = True
                return result
            except LLMError as exc:
                last_error = exc
                self._record(provider.name, False)
                self.degraded = True
                result = []
                continue
        raise last_error or LLMError(LLMError.SERVER_ERROR, "no embedding provider")


def build_embedding_client(settings: Settings | None = None) -> EmbeddingClient:
    current = settings or get_settings()
    return EmbeddingClient([ZhipuEmbeddingProvider(current)])
