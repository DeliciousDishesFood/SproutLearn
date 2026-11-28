"""向量旁路：Qdrant 写入/检索；不替换现有 MySQL 检索。

payload 不含正文/路径/姓名/邮箱；知识正文由 MySQL 回表校验后取。
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models.ai_vector_sync_job import AiVectorSyncJob
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_doc import KnowledgeDoc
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
            timeout=2,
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
            timeout=3,
        )
        response.raise_for_status()
        return response.json().get("result", [])

    def delete_by_doc(self, doc_id: int) -> None:
        self.ensure_collection()
        response = httpx.post(
            f"{self.base}/collections/{self.settings.qdrant_collection}/points/delete?wait=true",
            headers=self._headers(),
            json={"filter": {"must": [{"key": "doc_id", "match": {"value": doc_id}}]}},
            timeout=10,
        )
        response.raise_for_status()


def _chunk_hash(content: str) -> str:
    return "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()


def upsert_chunks(
    chunks: list[dict[str, Any]],
    *,
    doc_id: int,
    class_id: int,
    subject_id: int,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
    db: Session | None = None,
) -> int:
    """knowledge_id = knowledge_chunk.id；doc_id 单列；正文只计算 chunk_hash。"""
    if not chunks:
        return 0
    current = get_settings()
    vectors = (embedder or build_embedding_client(current)).embed(
        [str(chunk.get("content", "")) for chunk in chunks]
    )
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    points = []
    for chunk in chunks:
        chunk_id = int(chunk["id"])
        content = str(chunk.get("content", ""))
        points.append(
            {
                "id": chunk_id,
                "vector": vectors[len(points)],
                "payload": {
                    "subject_id": int(subject_id),
                    "class_id": int(class_id),
                    "knowledge_id": chunk_id,
                    "doc_id": int(doc_id),
                    "chunk_index": int(chunk.get("chunk_index", 0)),
                    "source_type": "knowledge_doc",
                    "chunk_hash": _chunk_hash(content),
                    "indexed_at": now,
                },
            }
        )
    (store or QdrantStore(current)).upsert(points)
    if db is not None:
        for chunk in chunks:
            row = db.get(KnowledgeChunk, int(chunk["id"]))
            if row is not None:
                row.vector_id = str(chunk["id"])
        db.commit()
    return len(points)


def search(
    query: str,
    filters: dict[str, Any],
    top_k: int = 5,
    *,
    embedder: EmbeddingClient | None = None,
    store: Any | None = None,
    raise_on_error: bool = False,
) -> list[dict[str, Any]]:
    current = get_settings()
    try:
        backend = store or QdrantStore(current)
        if hasattr(backend, "ensure_collection"):
            backend.ensure_collection()
        vector = (embedder or build_embedding_client(current)).embed([query])[0]
        return backend.search(vector, filters, top_k)
    except (LLMError, httpx.HTTPError) as exc:
        logger.warning("vector search degraded: %s", type(exc).__name__)
        if raise_on_error:
            raise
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
    return {"vector": vector_hits, "mysql": mysql_hits, "degraded": not bool(vector_hits)}


def upsert_job(
    db: Session,
    *,
    doc_id: int,
    class_id: int,
    operation: str,
    collection: str,
    status: str,
    attempts: int = 0,
    chunk_total: int = 0,
    chunk_done: int = 0,
    last_error: str | None = None,
) -> AiVectorSyncJob:
    job = (
        db.query(AiVectorSyncJob)
        .filter(
            AiVectorSyncJob.doc_id == doc_id,
            AiVectorSyncJob.operation == operation,
            AiVectorSyncJob.collection == collection,
        )
        .one_or_none()
    )
    if job is None:
        job = AiVectorSyncJob(
            doc_id=doc_id,
            class_id=class_id,
            operation=operation,
            collection=collection,
            status=status,
        )
        db.add(job)
    job.status = status
    job.attempts = attempts
    job.chunk_total = chunk_total
    job.chunk_done = chunk_done
    job.last_error = last_error[:500] if last_error else None
    db.commit()
    db.refresh(job)
    return job


def index_document(db: Session, doc_id: int) -> int:
    doc = db.get(KnowledgeDoc, doc_id)
    if doc is None:
        return 0
    chunks = (
        db.query(KnowledgeChunk)
        .filter(KnowledgeChunk.doc_id == doc_id)
        .order_by(KnowledgeChunk.chunk_index.asc())
        .all()
    )
    payload = [
        {
            "id": row.id,
            "chunk_index": row.chunk_index,
            "content": row.content,
        }
        for row in chunks
    ]
    collection = get_settings().qdrant_collection
    upsert_job(
        db,
        doc_id=doc_id,
        class_id=doc.class_id,
        operation="index",
        collection=collection,
        status="running",
        chunk_total=len(payload),
    )
    try:
        count = upsert_chunks(
            payload,
            doc_id=doc_id,
            class_id=doc.class_id,
            subject_id=doc.created_by,
            db=db,
        )
        upsert_job(
            db,
            doc_id=doc_id,
            class_id=doc.class_id,
            operation="index",
            collection=collection,
            status="succeeded",
            chunk_total=count,
            chunk_done=count,
        )
        return count
    except Exception as exc:
        db.rollback()
        upsert_job(
            db,
            doc_id=doc_id,
            class_id=doc.class_id,
            operation="index",
            collection=collection,
            status="failed",
            chunk_total=len(payload),
            last_error=type(exc).__name__,
        )
        raise


def delete_document(db: Session, doc_id: int, class_id: int) -> None:
    collection = get_settings().qdrant_collection
    upsert_job(
        db,
        doc_id=doc_id,
        class_id=class_id,
        operation="delete",
        collection=collection,
        status="running",
    )
    try:
        QdrantStore(get_settings()).delete_by_doc(doc_id)
        upsert_job(
            db,
            doc_id=doc_id,
            class_id=class_id,
            operation="delete",
            collection=collection,
            status="succeeded",
        )
    except Exception as exc:
        db.rollback()
        upsert_job(
            db,
            doc_id=doc_id,
            class_id=class_id,
            operation="delete",
            collection=collection,
            status="failed",
            last_error=type(exc).__name__,
        )
        raise
