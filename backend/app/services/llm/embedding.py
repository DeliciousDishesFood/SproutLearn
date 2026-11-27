"""Embedding 客户端：复用 LLM 错误分类/超时，批量调用 zhipu embedding-3。"""

from __future__ import annotations

import time
from typing import Protocol

import httpx

from app.config import Settings, get_settings
from app.services.llm.errors import LLMError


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
                timeout=self._settings.llm_timeout_seconds,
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
    ) -> None:
        self.providers = providers
        self.batch_size = max(1, batch_size)
        self.degraded = False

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
            if not provider.available():
                self.degraded = True
                continue
            try:
                for batch in chunks:
                    result.extend(provider.embed(batch))
                return result
            except LLMError as exc:
                last_error = exc
                self.degraded = True
                result = []
                continue
        raise last_error or LLMError(LLMError.SERVER_ERROR, "no embedding provider")


def build_embedding_client(settings: Settings | None = None) -> EmbeddingClient:
    current = settings or get_settings()
    return EmbeddingClient([ZhipuEmbeddingProvider(current)])
