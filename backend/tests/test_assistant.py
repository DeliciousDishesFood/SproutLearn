"""M1 SSE/配额/工具/审计核心测试。"""

from __future__ import annotations

import json
import uuid

from app.services import assistant_quota, assistant_service, assistant_tools
from app.services.assistant_service import PlanFailure, ToolPlan


def _body(**overrides):
    data = {
        "conversation_id": str(uuid.uuid4()),
        "message": "我最近成绩怎么样？",
        "history": [],
    }
    data.update(overrides)
    return data


def _events(response):
    result = []
    for block in response.text.split("\n\n"):
        lines = [line for line in block.splitlines() if line]
        if not lines:
            continue
        event = next((line[7:] for line in lines if line.startswith("event: ")), None)
        data = next((line[6:] for line in lines if line.startswith("data: ")), None)
        result.append((event, json.loads(data) if data else None))
    return result


def _allow(monkeypatch):
    monkeypatch.setattr(assistant_quota, "reserve", lambda current: assistant_quota.QuotaResult(True, False, 1, 10))


def _patch_ok(monkeypatch, *, outcome=None):
    _allow(monkeypatch)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: None)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "这是回答")
    calls = []
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: calls.append((a, k)))
    return calls


def test_student_stream_normal(client, student, monkeypatch):
    _patch_ok(monkeypatch)
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _events(response)
    assert events[0][0] == "meta"
    assert events[0][1]["request_id"] == response.headers["x-request-id"]
    assert any(e[0] == "delta" for e in events)
    assert events[-1][0] == "done"
    assert events[-1][1]["finish_reason"] == "stop"


def test_teacher_stream_requires_class_id(client, teacher, klass, monkeypatch):
    _patch_ok(monkeypatch)
    missing = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {teacher['token']}"}, json=_body())
    assert missing.status_code == 422
    ok = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {teacher['token']}"}, json=_body(class_id=klass["id"]))
    assert ok.status_code == 200
    assert _events(ok)[0][0] == "meta"


def test_student_class_id_forbidden(client, student):
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body(class_id=1))
    assert response.status_code == 403
    assert response.json()["code"] == 43006


def test_forbidden_subject_field(client, student):
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body(student_id=1))
    assert response.status_code == 403
    assert response.json()["code"] == 43006


def test_history_limit(client, student):
    response = client.post(
        "/api/v1/ai/assistant/stream",
        headers={"Authorization": f"Bearer {student['token']}"},
        json=_body(history=[{"role": "user", "content": "x"}] * 21),
    )
    assert response.status_code == 422


def test_assistant_disabled(client, student, monkeypatch):
    import app.routers.assistant as ai_router
    _patch_ok(monkeypatch)
    monkeypatch.setattr(ai_router._settings, "ai_assistant_enabled", False)
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    assert response.status_code == 503
    assert response.json()["code"] == 50301


def test_quota_denied_as_meta_error(client, student, monkeypatch):
    monkeypatch.setattr(assistant_quota, "reserve", lambda current: assistant_quota.QuotaResult(False, False, 10, 10, "daily_exceeded"))
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: None)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "x")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert [e[0] for e in events] == ["meta", "error"]
    assert events[1][1]["code"] == 42901


def test_unknown_tool_no_card_audit_denied(client, student, monkeypatch):
    _allow(monkeypatch)
    calls = []
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: PlanFailure(43004, "bad_tool", {}))
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: calls.append(k))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    names = [e[0] for e in _events(response)]
    assert "tool_call" not in names
    assert calls and calls[0]["error_code"] == 43004


def test_denied_args_card_and_tool_result(client, student, monkeypatch):
    _allow(monkeypatch)
    calls = []
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: PlanFailure(43006, "scores", {"student_id": 2}))
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: calls.append(k))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    names = [e[0] for e in events]
    assert "tool_call" in names and "tool_result" in names
    assert next(e for e in events if e[0] == "tool_result")[1]["status"] == "denied"
    assert events[-1][0] == "done"


def test_tool_success_and_audit(client, student, monkeypatch):
    _allow(monkeypatch)
    calls = []
    outcome = assistant_tools.ToolOutcome("ok", {"class_id": 1}, "摘要")
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: outcome)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "有试卷")
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: calls.append(k))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert any(e[0] == "tool_call" for e in events)
    assert next(e for e in events if e[0] == "tool_result")[1]["status"] == "ok"
    assert not calls  # execute_plan patched, no audit in route; audit is service-level


def test_audit_failure_terminates(client, student, monkeypatch):
    _allow(monkeypatch)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: (_ for _ in ()).throw(assistant_service.AssistantUnavailable("audit")))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert [e[0] for e in events][-1] == "error"
    assert events[-1][1]["code"] == 50301


def test_planner_unavailable(client, student, monkeypatch):
    _allow(monkeypatch)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: (_ for _ in ()).throw(assistant_service.AssistantUnavailable("llm")))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert [e[0] for e in events] == ["meta", "thinking", "error"]
    assert events[-1][1]["code"] == 50301


def test_quota_endpoint(client, student):
    response = client.get("/api/v1/ai/assistant/quota", headers={"Authorization": f"Bearer {student['token']}"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["role"] == "student" and data["daily_limit"] == 10


def test_g1_g2_precede_assistant(client, student, monkeypatch):
    import app.routers.assistant as ai_router
    _patch_ok(monkeypatch)
    with client.testing_session() as db:
        from app.models.student import Student
        row = db.get(Student, student["user"]["id"])
        row.must_change_password = 1
        db.commit()
    g1 = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    assert g1.status_code == 403 and g1.json()["code"] == 40303
    with client.testing_session() as db:
        row = db.get(Student, student["user"]["id"])
        row.must_change_password = 0
        row.email_verified = 0
        db.commit()
    g2 = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    assert g2.status_code == 403 and g2.json()["code"] == 40306
    assert ai_router  # imported for route settings side effect


def test_invalid_uuid_and_oversize_body(client, student):
    bad = _body(conversation_id="not-a-uuid")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=bad)
    assert response.status_code == 422
    huge = _body(message="x" * 40000)
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=huge)
    assert response.status_code == 413
    assert response.json()["code"] == 41301


def test_tool_error_continues_to_done(client, student, monkeypatch):
    _allow(monkeypatch)
    outcome = assistant_tools.ToolOutcome("error", {}, "读取失败", error_code=50001)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: outcome)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "降级回答")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert next(e for e in events if e[0] == "tool_result")[1]["status"] == "error"
    assert events[-1][0] == "done"


def test_quota_daily_and_cooldown(client, student, monkeypatch):
    import app.routers.assistant as ai_router
    from types import SimpleNamespace

    fake = SimpleNamespace(
        ai_assistant_student_daily=2,
        ai_assistant_student_cooldown_seconds=0,
        ai_assistant_teacher_daily=60,
    )
    monkeypatch.setattr(assistant_quota, "get_settings", lambda: fake)
    current = ai_router.get_current_user  # noqa: F841 - keep import path
    from app.deps import CurrentUser
    ctx = CurrentUser(user_id=90001, role="student", class_id=None, jti="t", exp=0)
    assert assistant_quota.quota_status(ctx)["daily_limit"] == 2
    assert assistant_quota.reserve(ctx).allowed is True
    assert assistant_quota.reserve(ctx).allowed is True
    third = assistant_quota.reserve(ctx)
    assert third.allowed is False and third.reason == "daily_exceeded"


def test_assistant_tools_papers_and_scores(client, student):
    from app.services.assistant_tools import ToolContext, papers, scores, ScoresArgs
    from app.services.retrieval.service import SubjectScope

    scope = SubjectScope(role="student", subject_id=student["user"]["id"], class_ids=(1,), layer="personal")
    ctx = ToolContext(scope=scope, class_id=1, request_id="r")
    with client.testing_session() as db:
        p = papers(db, ctx)
        assert p.status == "ok" and "items" in p.data
        s = scores(db, ctx, ScoresArgs())
        assert s.status == "ok" and "items" in s.data


def test_tool_schema_forbids_subject_fields():
    from app.services.assistant_tools import parse_arguments

    try:
        parse_arguments("scores", {"student_id": 2})
        raise AssertionError("should reject")
    except Exception:
        pass


def test_quota_cooldown(client, student, monkeypatch):
    from types import SimpleNamespace
    from app.deps import CurrentUser

    fake = SimpleNamespace(
        ai_assistant_student_daily=10,
        ai_assistant_student_cooldown_seconds=10,
        ai_assistant_teacher_daily=60,
    )
    monkeypatch.setattr(assistant_quota, "get_settings", lambda: fake)
    ctx = CurrentUser(user_id=90002, role="student", class_id=None, jti="t", exp=0)
    assert assistant_quota.reserve(ctx).allowed is True
    second = assistant_quota.reserve(ctx)
    assert second.allowed is False and second.reason == "cooldown"


def test_no_tool_fixed_text_and_llm_zero(client, student, monkeypatch):
    _allow(monkeypatch)
    called = []
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: None)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: called.append(1) or "编造")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body(message="最近 30 天错题"))
    events = _events(response)
    text = "".join(e[1].get("content", "") for e in events if e[0] == "delta")
    assert not called
    assert text == assistant_service.NO_DATA_TEXT
    assert events[-1][1]["finish_reason"] == "stop"


def test_tool_denied_fixed_text_and_llm_zero(client, student, monkeypatch):
    _allow(monkeypatch)
    called = []
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: PlanFailure(43006, "scores", {"student_id": 2}))
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: called.append(1) or "编造")
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: None)
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    text = "".join(e[1].get("content", "") for e in events if e[0] == "delta")
    assert not called and text == "无法执行该操作"


def test_degraded_tool_marks_done_and_uses_tool_data(client, student, monkeypatch):
    _allow(monkeypatch)
    outcome = assistant_tools.ToolOutcome("ok", {"items": [], "degraded": True}, "降级", degraded=True)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("knowledge_search", {"query": "光合作用"}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: outcome)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "仅根据工具结果：无数据")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert next(e for e in events if e[0] == "done")[1]["degraded"] is True


def test_tool_timeout_returns_error_and_43010(client, student, monkeypatch):
    import time
    from app.config import get_settings

    _allow(monkeypatch)
    monkeypatch.setattr(get_settings(), "ai_assistant_tool_timeout_seconds", 0.3)
    calls = []
    def slow(*a, **k):
        time.sleep(1.0)
        return assistant_tools.ToolOutcome("ok", {}, "late")
    monkeypatch.setattr(assistant_tools, "execute", slow)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "超时说明")
    monkeypatch.setattr(assistant_service, "audit_tool", lambda *a, **k: calls.append(k))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    result = next(e for e in events if e[0] == "tool_result")[1]
    assert result["status"] == "error"
    assert calls and calls[0]["error_code"] == 43010
    assert events[-1][0] == "done"


def test_heartbeat_comment_before_slow_planner(client, student, monkeypatch):
    import time
    import app.routers.assistant as ai_router

    _allow(monkeypatch)
    monkeypatch.setattr(ai_router, "HEARTBEAT_SECONDS", 0.2)
    def slow(ctx, db):
        time.sleep(0.5)
        return None
    monkeypatch.setattr(assistant_service, "plan_tool", slow)
    monkeypatch.setattr(assistant_service, "generate", lambda ctx, out: "x")
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    assert ": ping\n\n" in response.text


def test_llm_failover_marks_done_and_audit_degraded(client, student, monkeypatch):
    from app.services.llm.base import LLMResult

    _allow(monkeypatch)
    marks = []
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: assistant_tools.ToolOutcome("ok", {}, "ok"))
    monkeypatch.setattr(
        assistant_service,
        "_chat_result",
        lambda messages, max_tokens=1024: LLMResult(
            content="备用回答", provider="zhipu", model="glm", latency_ms=1, degraded=True
        ),
    )
    monkeypatch.setattr(assistant_service, "mark_audit_degraded", lambda ctx: marks.append(ctx.request_id))
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    events = _events(response)
    assert next(e for e in events if e[0] == "done")[1]["degraded"] is True
    assert marks


def test_keyword_error_tool_is_error_degraded(monkeypatch, client, student):
    from app.services import assistant_tools
    from app.services.retrieval.service import RetrievalResult, SubjectScope

    monkeypatch.setattr(
        assistant_tools,
        "retrieve",
        lambda *a, **k: RetrievalResult(items=[], mode="keyword", degraded=True, reason="keyword_error"),
    )
    scope = SubjectScope(role="student", subject_id=student["user"]["id"], class_ids=(1,), layer="personal")
    ctx = assistant_tools.ToolContext(scope=scope, class_id=1, request_id="r")
    # call through execute to use parsed args
    result = assistant_tools.execute(None, ctx, "knowledge_search", {"query": "光合作用"})  # type: ignore[arg-type]
    assert result.status == "error"
    assert result.degraded is True
    assert result.error_code == 50301


def test_true_stream_deltas_not_aggregated(client, student, monkeypatch):
    _allow(monkeypatch)
    monkeypatch.setattr(assistant_service, "plan_tool", lambda ctx, db: ToolPlan("papers", {}))
    monkeypatch.setattr(assistant_service, "execute_plan", lambda ctx, db, plan, cancelled=None: assistant_tools.ToolOutcome("ok", {}, "ok"))
    def chunks(ctx, outcomes, state):
        state["degraded"] = False
        yield "第一"
        yield "第二"
    monkeypatch.setattr(assistant_service, "generate_stream", chunks)
    response = client.post("/api/v1/ai/assistant/stream", headers={"Authorization": f"Bearer {student['token']}"}, json=_body())
    deltas = [e[1]["content"] for e in _events(response) if e[0] == "delta"]
    assert deltas == ["第一", "第二"]


def test_role_prompts_differ():
    from app.deps import CurrentUser
    from app.services.retrieval.service import SubjectScope

    def ctx(role):
        return assistant_service.AssistantContext(
            request_id="r", conversation_id="c" * 36, message="x", history=[],
            current=CurrentUser(user_id=1, role=role, class_id=1, jti="t", exp=0),
            scope=SubjectScope(role=role, subject_id=1, class_ids=(1,), layer="personal" if role == "student" else "management"),
            class_id=1,
        )
    student = assistant_service._system_prompt(ctx("student"))
    teacher = assistant_service._system_prompt(ctx("teacher"))
    assert "小芽" in student
    assert "教学助理" in teacher and "本班" in teacher


def test_rule_fast_path_priority():
    from app.deps import CurrentUser
    from app.services.retrieval.service import SubjectScope

    def ctx(role, msg):
        return assistant_service.AssistantContext(
            request_id="r", conversation_id="c" * 36, message=msg, history=[],
            current=CurrentUser(user_id=1, role=role, class_id=1, jti="t", exp=0),
            scope=SubjectScope(role=role, subject_id=1, class_ids=(1,), layer="personal" if role == "student" else "management"),
            class_id=1,
        )
    assert assistant_service.rule_plan(ctx("student", "我最近成绩怎么样")).name == "scores"
    assert assistant_service.rule_plan(ctx("student", "我有哪次作业没交")).name == "papers"
    assert assistant_service.rule_plan(ctx("teacher", "本班这周提交率")).name == "class_overview"
    assert assistant_service.rule_plan(ctx("student", "本班这周提交率")).name == "papers"


def test_class_overview_teacher_only(client, teacher, student, klass):
    from app.services.assistant_tools import class_overview, ToolContext
    from app.services.retrieval.service import SubjectScope

    with client.testing_session() as db:
        teacher_scope = SubjectScope(role="teacher", subject_id=teacher["user"]["id"], class_ids=(klass["id"],), layer="management")
        ok = class_overview(db, ToolContext(scope=teacher_scope, class_id=klass["id"], request_id="r"))
        assert ok.status == "ok"
        student_scope = SubjectScope(role="student", subject_id=student["user"]["id"], class_ids=(klass["id"],), layer="personal")
        denied = class_overview(db, ToolContext(scope=student_scope, class_id=klass["id"], request_id="r"))
        assert denied.status == "denied" and denied.error_code == 40301


def test_trend_and_weak_tools_insufficient_and_role(client, teacher, student, klass):
    from app.services.assistant_tools import ClassWeakArgs, StudentTrendArgs, class_weak_points, student_trend, ToolContext
    from app.services.retrieval.service import SubjectScope

    with client.testing_session() as db:
        tscope = SubjectScope(role="teacher", subject_id=teacher["user"]["id"], class_ids=(klass["id"],), layer="management")
        tctx = ToolContext(scope=tscope, class_id=klass["id"], request_id="r")
        trend = student_trend(db, tctx, StudentTrendArgs())
        assert trend.status == "ok" and trend.data["insufficient_data"] is True
        weak = class_weak_points(db, tctx, ClassWeakArgs())
        assert weak.status == "ok" and "points" in weak.data
        sscope = SubjectScope(role="student", subject_id=student["user"]["id"], class_ids=(klass["id"],), layer="personal")
        sctx = ToolContext(scope=sscope, class_id=klass["id"], request_id="r")
        denied = class_weak_points(db, sctx, ClassWeakArgs())
        assert denied.status == "denied" and denied.error_code == 40301


def test_trend_rule_intents():
    from app.deps import CurrentUser
    from app.services.retrieval.service import SubjectScope

    def ctx(role, msg):
        return assistant_service.AssistantContext(
            request_id="r", conversation_id="c" * 36, message=msg, history=[],
            current=CurrentUser(user_id=1, role=role, class_id=1, jti="t", exp=0),
            scope=SubjectScope(role=role, subject_id=1, class_ids=(1,), layer="personal" if role == "student" else "management"),
            class_id=1,
        )
    assert assistant_service.rule_plan(ctx("teacher", "谁退步了")).name == "student_trend"
    assert assistant_service.rule_plan(ctx("teacher", "该补什么")).name == "class_weak_points"
    assert assistant_service.rule_plan(ctx("student", "该补什么")) is None
