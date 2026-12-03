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
        assert meta["mode"] == "hybrid"
        # 词面同分时按向量分排序，向量的 Top1/Top2 仍在前两位
        assert [row.id for row in chunks[:2]] == [rows[2].id, rows[0].id]
        assert {row.id for row in chunks} == {row.id for row in rows}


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


def test_terms_prefer_long_words_and_drop_stopwords():
    terms = bot_chat_service._terms("学校值班电话是多少")
    assert "值班电话" in terms and "值班" in terms and "电话" in terms
    assert "学校" not in terms and "是多少" not in terms
    assert len(terms) <= 24


def test_entity_question_recalls_far_chunk(client, teacher, klass, monkeypatch):
    """实体名 + 业务词要能召回到文档后段的电话表格切片（不被通用词淹没）。"""
    with client.testing_session() as db:
        filler = [("简介", f"校园通知 学院 电话 第{i}条") for i in range(80)]
        rows = _seed(db, klass["id"], teacher["user"]["id"], filler + [
            ("简介", "重庆商务职业学院简介 学校设有会计金融学院、人工智能学院等二级学院。"),
            (
                "手册",
                "十、各二级学院学团办联系方式 序号 学院 联系电话 "
                "1 会计金融学院 61768233 2 建筑工程学院 61691086 3 人工智能学院 61768240",
            ),
            ("手册", "学生校内办事指南及办公电话 一、校园值班电话 校园24小时值班电话：13368352252"),
        ])
        answer_chunk = rows[-2]
        monkeypatch.setattr(bot_chat_service.vector_service, "search", lambda *a, **k: [])
        questions = (
            "人工智能学院值班电话",
            "人工智能学院电话是多少",
            "人工智能学院的办公电话",
            "请问人工智能学院值班电话多少",
            "人工智能学院联系电话",
        )
        for question in questions:
            chunks, meta = bot_chat_service.retrieve_chunks_with_meta(
                db, class_id=klass["id"], question=question, limit=3,
            )
            assert answer_chunk.id in {row.id for row in chunks}, (question, meta)
