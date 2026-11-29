"""M2 AI 草稿：只提议，教师确认才执行。"""

from __future__ import annotations

from datetime import timedelta

from app.deps import CurrentUser
from app.models.ai_action_draft import AiActionDraft
from app.models.ai_tool_call_log import AiToolCallLog
from app.models.question import Question
from app.services import action_draft_service
from app.utils.time import now_naive


def _current(teacher, klass, role="teacher"):
    return CurrentUser(
        user_id=teacher["user"]["id"] if role == "teacher" else 999,
        role=role, class_id=klass["id"], jti="t", exp=0,
    )


def test_import_draft_confirm_executes_once(client, teacher, klass):
    before = None
    with client.testing_session() as db:
        before = db.query(Question).filter(Question.class_id == klass["id"]).count()
        result = action_draft_service.create_import_questions(
            db, teacher["user"]["id"], api_key_id=None, source="mcp",
            payload={"class_id": klass["id"], "questions": [
                {"type": "judge", "stem": "AI 草稿题：HTTP 是应用层协议。", "answer": True, "score": 5}
            ]},
        )
        assert result["draft_id"] and result["confirm_url"].startswith("/teacher/ai-drafts/")
    with client.testing_session() as db:
        after_create = db.query(Question).filter(Question.class_id == klass["id"]).count()
        assert after_create == before
        action_draft_service.confirm_draft(db, _current(teacher, klass), draft_id=result["draft_id"])
        after_confirm = db.query(Question).filter(Question.class_id == klass["id"]).count()
        assert after_confirm == before + 1
        draft = db.get(AiActionDraft, result["draft_id"])
        assert draft.status == "confirmed"
        again = action_draft_service.confirm_draft(db, _current(teacher, klass), draft_id=result["draft_id"])
        assert again["already"] is True
        assert db.query(Question).filter(Question.class_id == klass["id"]).count() == before + 1
        audit = db.query(AiToolCallLog).filter(AiToolCallLog.tool_name == "confirm:import_questions").first()
        assert audit is not None and audit.confirm_result == "confirmed"


def test_draft_reject_and_expiry(client, teacher, klass):
    with client.testing_session() as db:
        result = action_draft_service.create_import_questions(
            db, teacher["user"]["id"], api_key_id=None, source="floating",
            payload={"class_id": klass["id"], "questions": [
                {"type": "judge", "stem": "拒绝草稿题", "answer": True, "score": 5}
            ]},
        )
        action_draft_service.reject_draft(
            db, _current(teacher, klass), draft_id=result["draft_id"], reason="演示不需要"
        )
        rejected = db.get(AiActionDraft, result["draft_id"])
        assert rejected.status == "rejected"
        assert rejected.error_message == "演示不需要"
        expired = action_draft_service.create_import_questions(
            db, teacher["user"]["id"], api_key_id=None, source="floating",
            payload={"class_id": klass["id"], "questions": [
                {"type": "judge", "stem": "过期草稿题", "answer": True, "score": 5}
            ]},
        )
        row = db.get(AiActionDraft, expired["draft_id"])
        row.expires_at = now_naive() - timedelta(minutes=1)
        db.commit()
    response = client.post(
        f"/api/v1/teacher/ai-drafts/{row.id}/confirm",
        headers={"Authorization": f"Bearer {teacher['token']}"},
    )
    assert response.status_code == 409


def test_confirm_rejects_api_key(client, teacher, klass):
    response = client.post(
        "/api/v1/teacher/ai-drafts/1/confirm",
        headers={"X-API-Key": "sk_sl_1_x"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == 40301
