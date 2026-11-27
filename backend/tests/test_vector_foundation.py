"""M0 B2/B3/B4：embedding client、向量旁路、审计表。"""

from __future__ import annotations

from app.models.ai_tool_call_log import AiToolCallLog
from app.services import vector_service
from app.services.llm.embedding import EmbeddingClient
from app.services.llm.errors import LLMError


class FakeProvider:
    name = "fake"
    model = "fake"
    dimensions = 1024

    def __init__(self, *, fail: bool = False):
        self.fail = fail

    def available(self):
        return True

    def embed(self, texts):
        if self.fail:
            raise LLMError(LLMError.TIMEOUT, "timeout")
        return [[0.001] * self.dimensions for _ in texts]


class FakeStore:
    def __init__(self):
        self.points = {}

    def upsert(self, points):
        for point in points:
            self.points[point["id"]] = point

    def search(self, vector, filters, top_k):
        result = []
        for point in self.points.values():
            if all(point["payload"].get(k) == v for k, v in filters.items()):
                result.append({"id": point["id"], "score": 1.0, "payload": point["payload"]})
        return result[:top_k]


def test_embedding_client_batch_and_fallback():
    primary = FakeProvider(fail=True)
    fallback = FakeProvider()
    client = EmbeddingClient([primary, fallback], batch_size=2)
    vectors = client.embed(["a", "b", "c"])
    assert len(vectors) == 3
    assert all(len(v) == 1024 for v in vectors)
    assert client.degraded is True


def test_embedding_client_all_fail():
    client = EmbeddingClient([FakeProvider(fail=True)], batch_size=2)
    try:
        client.embed(["a"])
        raise AssertionError("should fail")
    except LLMError as exc:
        assert exc.category == LLMError.TIMEOUT


def test_upsert_and_search_class_filter():
    store = FakeStore()
    chunks = [
        {"id": 1, "class_id": 95, "chunk_index": 0, "doc_name": "A", "content": "光合作用"},
        {"id": 2, "class_id": 96, "chunk_index": 0, "doc_name": "B", "content": "光合作用"},
    ]
    assert vector_service.upsert_chunks(7, chunks, embedder=EmbeddingClient([FakeProvider()]), store=store) == 2
    hits = vector_service.search("光合作用", {"class_id": 95}, 3, embedder=EmbeddingClient([FakeProvider()]), store=store)
    assert [hit["id"] for hit in hits] == [1]
    assert hits[0]["payload"]["class_id"] == 95
    assert all(hit["payload"]["class_id"] != 96 for hit in hits)


def test_ai_tool_call_log_write_and_query(client):
    with client.testing_session() as db:
        db.add(
            AiToolCallLog(
                trace_id="trace-1",
                tool_name="kb.search",
                caller_role="student",
                caller_id=1,
                class_id=95,
                request_json={"q": "x"},
                response_json={"ok": True},
                status="ok",
                latency_ms=12,
            )
        )
        db.commit()
        row = db.query(AiToolCallLog).filter(AiToolCallLog.trace_id == "trace-1").one()
        assert row.tool_name == "kb.search"
        assert row.class_id == 95
        assert row.request_json == {"q": "x"}
