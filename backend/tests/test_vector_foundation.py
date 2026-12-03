"""M0 B2/B3/B4：embedding client、向量旁路、审计表。"""

from __future__ import annotations

from app.models.ai_tool_call_log import AiToolCallLog
from app.services import vector_service
from app.services.retrieval.service import ScopeError, SubjectScope, retrieve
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
    assert vector_service.upsert_chunks([chunks[0]], doc_id=7, class_id=95, subject_id=2, embedder=EmbeddingClient([FakeProvider()]), store=store) == 1
    assert vector_service.upsert_chunks([chunks[1]], doc_id=8, class_id=96, subject_id=2, embedder=EmbeddingClient([FakeProvider()]), store=store) == 1
    hits = vector_service.search("光合作用", {"class_id": 95}, 3, embedder=EmbeddingClient([FakeProvider()]), store=store)
    assert [hit["id"] for hit in hits] == [1]
    assert hits[0]["payload"]["class_id"] == 95
    assert all(hit["payload"]["class_id"] != 96 for hit in hits)
    payload = hits[0]["payload"]
    assert set(payload) == {
        "subject_id", "class_id", "knowledge_id", "doc_id",
        "chunk_index", "source_type", "chunk_hash", "indexed_at",
    }
    assert "content" not in payload


def test_retrieval_cross_class_scope(monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "vector_index_enabled", True)
    store = FakeStore()
    chunks = [
        {"id": 1, "chunk_index": 0, "content": "同文"},
        {"id": 2, "chunk_index": 0, "content": "同文"},
    ]
    # class 95/96 同文；payload subject_id 分别 2/3
    vector_service.upsert_chunks([chunks[0]], doc_id=7, class_id=95, subject_id=2, embedder=EmbeddingClient([FakeProvider()]), store=store)
    vector_service.upsert_chunks([chunks[1]], doc_id=8, class_id=96, subject_id=3, embedder=EmbeddingClient([FakeProvider()]), store=store)
    # FakeStore 的 payload 没有 source_type? 加上便于 retrieval 过滤
    for point in store.points.values():
        point["payload"]["source_type"] = "knowledge_doc"
    result = retrieve(
        "同文",
        SubjectScope(role="teacher", subject_id=2, class_ids=(95,), layer="management"),
        store=store,
        embedder=EmbeddingClient([FakeProvider()]),
    )
    assert [item["class_id"] for item in result.items] == [95]
    personal = retrieve(
        "同文",
        SubjectScope(role="student", subject_id=1, class_ids=(95,), layer="personal"),
        store=store,
        embedder=EmbeddingClient([FakeProvider()]),
    )
    # 知识库是班级级资源：personal 不按 subject_id 过滤文档
    assert [item["class_id"] for item in personal.items] == [95]
    try:
        retrieve("x", SubjectScope(role="teacher", subject_id=2, class_ids=(), layer="management"), store=store, embedder=EmbeddingClient([FakeProvider()]))
        raise AssertionError("scope should be rejected")
    except ScopeError:
        pass


def test_ai_tool_call_log_write_and_query(client):
    with client.testing_session() as db:
        db.add(
            AiToolCallLog(
                subject_role="student",
                subject_id=1,
                entry="floating",
                tool_name="kb.search",
                args_digest="sha256:abc",
                result_digest="sha256:def",
                scope_snapshot='{"layer":"personal","class_ids":[95]}',
                confirm_result="none",
                status="ok",
                elapsed_ms=12,
                request_id="req-1",
                degraded=0,
            )
        )
        db.commit()
        row = db.query(AiToolCallLog).filter(AiToolCallLog.request_id == "req-1").one()
        assert row.tool_name == "kb.search"
        assert row.subject_role == "student"
        assert row.scope_snapshot == '{"layer":"personal","class_ids":[95]}'


def test_retrieval_vector_disabled_returns_empty(monkeypatch):
    from app.config import get_settings
    from app.services.retrieval.service import SubjectScope, retrieve

    monkeypatch.setattr(get_settings(), "vector_index_enabled", False)
    result = retrieve(
        "x",
        SubjectScope(role="student", subject_id=1, class_ids=(95,), layer="personal"),
        store=FakeStore(),
        embedder=EmbeddingClient([FakeProvider()]),
    )
    assert result.items == [] and result.degraded is False and result.reason == "vector_disabled"


def test_retrieval_vector_error_is_degraded(monkeypatch):
    from app.config import get_settings
    from app.services.retrieval.service import SubjectScope, retrieve

    class FailStore:
        def search(self, vector, filters, top_k):
            raise RuntimeError("qdrant down")

    monkeypatch.setattr(get_settings(), "vector_index_enabled", True)
    monkeypatch.setattr(get_settings(), "retrieval_empty_fallback", False)
    result = retrieve(
        "光合作用",
        SubjectScope(role="student", subject_id=1, class_ids=(95,), layer="personal"),
        store=FailStore(),
        embedder=EmbeddingClient([FakeProvider()]),
    )
    assert result.items == []
    assert result.degraded is True
    assert result.reason == "vector_error"


def test_retrieval_embedding_failure_is_degraded(monkeypatch):
    from app.config import get_settings
    from app.services.retrieval.service import SubjectScope, retrieve

    class FailEmbedder:
        def embed(self, texts):
            raise RuntimeError("embedding timeout")

    monkeypatch.setattr(get_settings(), "vector_index_enabled", True)
    result = retrieve(
        "光合作用",
        SubjectScope(role="student", subject_id=1, class_ids=(95,), layer="personal"),
        store=FakeStore(),
        embedder=FailEmbedder(),
    )
    assert result.items == []
    assert result.degraded is True
    assert result.reason == "vector_error"


def test_retrieval_keyword_failure_is_degraded(monkeypatch):
    from app.config import get_settings
    from app.services.retrieval.service import SubjectScope, retrieve

    class EmptyStore:
        def search(self, vector, filters, top_k):
            return []

    class FailDB:
        def query(self, *args, **kwargs):
            raise RuntimeError("mysql down")

    monkeypatch.setattr(get_settings(), "vector_index_enabled", True)
    monkeypatch.setattr(get_settings(), "retrieval_empty_fallback", True)
    result = retrieve(
        "光合作用",
        SubjectScope(role="student", subject_id=1, class_ids=(95,), layer="personal"),
        db=FailDB(),
        store=EmptyStore(),
        embedder=EmbeddingClient([FakeProvider()]),
    )
    assert result.items == []
    assert result.degraded is True
    assert result.reason == "keyword_error"


def test_retrieval_hybrid_recalls_entity_chunk(client, teacher, klass, monkeypatch):
    """向量无命中时，词面检索仍要召回到实体名+业务词所在的切片。"""
    from app.config import get_settings
    from app.models.knowledge_chunk import KnowledgeChunk
    from app.models.knowledge_doc import KnowledgeDoc

    class EmptyStore:
        def search(self, vector, filters, top_k):
            return []

    monkeypatch.setattr(get_settings(), "vector_index_enabled", True)
    with client.testing_session() as db:
        doc = KnowledgeDoc(
            class_id=klass["id"], course_name="学生手册", title="学生手册",
            file_name="manual.txt", file_ext="txt", file_size=100,
            file_path="/tmp/manual.txt", file_hash="b" * 64, status=2,
            created_by=teacher["user"]["id"],
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        rows = []
        for idx, content in enumerate([
            "重庆商务职业学院简介 学校设有会计金融学院、人工智能学院等二级学院。",
            "十、各二级学院学团办联系方式 3 人工智能学院 联系电话 61768240",
        ]):
            row = KnowledgeChunk(
                doc_id=doc.id, class_id=klass["id"], doc_name="学生手册",
                chunk_index=idx, content=content, char_count=len(content),
            )
            db.add(row)
            rows.append(row)
        db.commit()
        for row in rows:
            db.refresh(row)
        result = retrieve(
            "人工智能学院电话",
            SubjectScope(
                role="teacher", subject_id=teacher["user"]["id"],
                class_ids=(klass["id"],), layer="management",
            ),
            db=db,
            store=EmptyStore(),
            embedder=EmbeddingClient([FakeProvider()]),
        )
        ids = [item["knowledge_id"] for item in result.items]
        assert result.mode == "keyword"
        assert rows[1].id in ids
        assert ids[0] == rows[1].id
