"""QQ 小芽检索：向量顺序、降级打分、术语切分。"""

from __future__ import annotations

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_doc import KnowledgeDoc
from app.services import bot_chat_service


def _seed(db, class_id: int, teacher_id: int, contents: list[tuple[str, str]]):
    doc = KnowledgeDoc(
        class_id=class_id, course_name="测试课程", title="测试手册",
        file_name="manual.txt", file_ext="txt", file_size=100,
        file_path="/tmp/manual.txt", file_hash="a" * 64, status=2, created_by=teacher_id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    rows = []
    for idx, (name, content) in enumerate(contents):
        row = KnowledgeChunk(
            doc_id=doc.id, class_id=class_id, doc_name=name,
            chunk_index=idx, content=content, char_count=len(content),
        )
        db.add(row)
        rows.append(row)
    db.commit()
    for row in rows:
        db.refresh(row)
    return rows


def test_vector_hits_keep_vector_order(client, teacher, klass, monkeypatch):
    with client.testing_session() as db:
        rows = _seed(db, klass["id"], teacher["user"]["id"], [
            ("手册", "值班电话一"), ("手册", "值班电话二"), ("手册", "值班电话三"),
        ])
        monkeypatch.setattr(bot_chat_service.vector_service, "search", lambda *args, **kwargs: [
            {"score": 0.8, "payload": {"knowledge_id": rows[2].id}},
            {"score": 0.7, "payload": {"knowledge_id": rows[0].id}},
        ])
        chunks, meta = bot_chat_service.retrieve_chunks_with_meta(
            db, class_id=klass["id"], question="值班电话",
        )
        assert meta["mode"] == "vector"
        assert [row.id for row in chunks] == [rows[2].id, rows[0].id]


def test_vector_failure_uses_keyword_score_and_tie_stable(client, teacher, klass, monkeypatch):
    with client.testing_session() as db:
        rows = _seed(db, klass["id"], teacher["user"]["id"], [
            ("手册", "值班电话 值班电话 值班电话"),
            ("手册", "值班电话"),
            ("手册", "完全无关"),
        ])
        monkeypatch.setattr(
            bot_chat_service.vector_service, "search",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("qdrant down")),
        )
        chunks, meta = bot_chat_service.retrieve_chunks_with_meta(
            db, class_id=klass["id"], question="值班电话是多少",
        )
        assert meta["mode"] == "keyword"
        assert chunks[0].id == rows[0].id
        assert {row.id for row in chunks[1:]} == {rows[1].id}


def test_terms_prefer_short_and_drop_stopwords():
    terms = bot_chat_service._terms("学校值班电话是多少")
    assert "值班" in terms and "电话" in terms
    assert "学校" not in terms and "是多少" not in terms
    assert len(terms) <= 10
