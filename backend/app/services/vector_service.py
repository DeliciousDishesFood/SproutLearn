"""向量旁路：Qdrant 写入/检索；不替换现有 MySQL 检索。"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.llm.embedding import EmbeddingClient, build_embedding_client
from app.services.llm.errors import LLMError

logger = logging.getLogger(__name__)


class QdrantStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base = f"http://{settings.qdrant_host}:{settings.qdrant_port}"

    def _headers(self) -> dict[str, str]:
        return {"api-key": self.settings.qdrant_api_key} if self.settings.qdrant_api_key else {}

    def ensure_collection(self) -> None:
        response = httpx.get(
            f"{self.base}/collections/{self.settings.qdrant_collection}",
            headers=self._headers(),
            timeout=5,
        )
        if response.status_code == 200:
            return
        response = httpx.put(
            f"{self.base}/collections/{self.settings.qdrant_collection}",
            headers=self._headers(),
            json={
                "vectors": {
                    "size": self.settings.vector_dim,
                    "distance": self.settings.vector_distance,
                }
            },
            timeout=10,
        )
        response.raise_for_status()

    def upsert(self, points: list[dict[str, Any]]) -> None:
        self.ensure_collection()
        response = httpx.put(
            f"{self.base}/collections/{self.settings.qdrant_collection}/points?wait=true",
            headers=self._headers(),
            json={"points": points},
            timeout=20,
        )
        response.raise_for_status()

    def search(self, vector: list[float], filters: dict[str, Any], top_k: int) -> list[dict]:
        self.ensure_collection()
        must = [
            {"key": key, "match": {"value": value}}
            for key, value in filters.items()
            if value is not None
        ]
        response = httpx.post(
            f"{self.base}/collections/{self.settings.qdrant_collection}/points/search",
            headers=self._headers(),
            json={
                "vector": vector,
                "limit": top_k,
                "with_payload": True,
                "filter": {"must": must},
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("result", [])

    def delete_by_knowledge(self, knowledge_id: int) -> None:
        self.ensure_collection()
        httpx.post(
            f"{self.base}/collections/{self.settings.qdrant_collection}/points/delete?wait=true",
            headers=self._headers(),
            json={"filter": {"must": [{"key": "knowledge_id", "match": {"value": knowledge_id}}]}},
            timeout=10,
        )


def upsert_chunks(
    knowledge_id: int,
    chunks: list[dict[str, Any]],
    *,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
) -> int:
    if not chunks:
        return 0
    current = get_settings()
    embed_client = embedder or build_embedding_client(current)
    vectors = embed_client.embed([str(chunk.get("content", "")) for chunk in chunks])
    points = []
    for chunk, vector in zip(chunks, vectors):
        points.append(
            {
                "id": int(chunk["id"]),
                "vector": vector,
                "payload": {
                    "knowledge_id": knowledge_id,
                    "chunk_id": int(chunk["id"]),
                    "class_id": int(chunk.get("class_id", 0)),
                    "chunk_index": int(chunk.get("chunk_index", 0)),
                    "doc_name": str(chunk.get("doc_name", ""))[:200],
                    "content": str(chunk.get("content", ""))[:2000],
                },
            }
        )
    (store or QdrantStore(current)).upsert(points)
    return len(points)


def search(
    query: str,
    filters: dict[str, Any],
    top_k: int = 5,
    *,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
) -> list[dict[str, Any]]:
    current = get_settings()
    try:
        vector = (embedder or build_embedding_client(current)).embed([query])[0]
        return (store or QdrantStore(current)).search(vector, filters, top_k)
    except (LLMError, httpx.HTTPError) as exc:
        logger.warning("vector search degraded: %s", type(exc).__name__)
        return []


def search_with_mysql(
    db: Session,
    *,
    class_id: int,
    query: str,
    top_k: int = 5,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
) -> dict[str, Any]:
    """旁路对比：向量结果 + MySQL LIKE 结果；向量失败时 degraded=true。"""
    vector_hits = search(
        query,
        {"class_id": class_id},
        top_k,
        embedder=embedder,
        store=store,
    )
    pattern = f"%{query.strip()}%"
    mysql_rows = (
        db.query(KnowledgeChunk)
        .filter(KnowledgeChunk.class_id == class_id)
        .filter(or_(KnowledgeChunk.content.like(pattern), KnowledgeChunk.doc_name.like(pattern)))
        .limit(top_k)
        .all()
    )
    mysql_hits = [
        {"chunk_id": row.id, "content": row.content, "doc_name": row.doc_name}
        for row in mysql_rows
    ]
    return {
        "vector": vector_hits,
        "mysql": mysql_hits,
        "degraded": not bool(vector_hits),
    }


def index_document(db: Session, doc_id: int) -> int:
    """上传成功后旁路写入；调用方负责 VECTOR_INDEX_ENABLED 开关与异常隔离。"""
    rows = db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == doc_id).all()
    payload = [
        {
            "id": row.id,
            "class_id": row.class_id,
            "chunk_index": row.chunk_index,
            "doc_name": row.doc_name,
            "content": row.content,
        }
        for row in rows
    ]
    return upsert_chunks(doc_id, payload)


def delete_document(doc_id: int) -> None:
    QdrantStore(get_settings()).delete_by_knowledge(doc_id)
