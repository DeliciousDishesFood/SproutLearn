"""M1 悬浮助手路由：SSE + 配额。"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
import threading
import time
import uuid

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse
from loguru import logger
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import CurrentUser, get_current_user, get_db
from app.exceptions import AppException, ErrorCode
from app.schemas.assistant import AssistantStreamRequest, contains_forbidden
from app.services import assistant_quota, assistant_service
from app.services.assistant_service import AssistantContext, PlanFailure, ToolPlan
from app.services.retrieval.service import ScopeError, visible_scope
from app.utils.response import success

router = APIRouter(prefix="/ai/assistant", tags=["assistant"])
_settings = get_settings()


def _fail(code: int, message: str, status: int) -> JSONResponse:
    from app.utils.response import fail

    return JSONResponse(status_code=status, content=fail(int(code), message))


def _check_shape(value, depth=0, keys=0) -> None:
    if depth > 8:
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "请求结构过深", http_status=422)
    if isinstance(value, dict):
        if len(value) > 64:
            raise AppException(ErrorCode.MCP_PARAMS_INVALID, "对象字段过多", http_status=422)
        for item in value.values():
            _check_shape(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > 200:
            raise AppException(ErrorCode.MCP_PARAMS_INVALID, "数组元素过多", http_status=422)
        for item in value:
            _check_shape(item, depth + 1)


def _sse(event: str, data: dict) -> str:
    return assistant_service.sse_event(event, data)


HEARTBEAT_SECONDS = 15


def _events(ctx: AssistantContext, quota_denied: str | None, db: Session, stop: threading.Event | None = None):
    # 必须是同步生成器：函数体内全部是阻塞调用（planner/tool/LLM/审计均为同步 IO）。
    # 若写成 async def 且无 await，会独占 uvicorn 唯一事件循环，导致 AI 回复期间全站请求排队。
    # Starlette 对同步迭代器使用 iterate_in_threadpool，逐次 next() 在 worker 线程执行。
    yield _sse("meta", assistant_service.meta(ctx))
    if quota_denied is not None:
        message = "今日次数已用完" if quota_denied == "daily_exceeded" else "请 10 秒后再试"
        yield _sse("error", {"code": 42901, "message": message, "retryable": False})
        return
    yield _sse("thinking", {"step": 1, "text": "正在读取只读数据"})
    try:
        plan = None
        if assistant_service.plan_tool is assistant_service._ORIGINAL_PLAN_TOOL:
            plan = assistant_service.rule_plan(ctx)
        if plan is None:
            plan = assistant_service.plan_tool(ctx, db)
    except assistant_service.AssistantUnavailable:
        yield _sse("error", {"code": 50301, "message": "助手暂不可用，请稍后重试", "retryable": True})
        return
    except Exception:  # noqa: BLE001
        yield _sse("error", {"code": 50001, "message": "助手暂时出错，请稍后重试", "retryable": True})
        return

    outcome = None
    degraded = False
    plan_failure = False
    fixed_text = ""
    if isinstance(plan, PlanFailure):
        plan_failure = True
        try:
            assistant_service.audit_tool(
                ctx,
                tool_name=plan.tool_name,
                args=plan.arguments,
                result={"status": "denied"},
                status="denied",
                error_code=plan.error_code,
                elapsed_ms=0,
                degraded=False,
            )
        except assistant_service.AssistantUnavailable:
            yield _sse("error", {"code": 50301, "message": "助手暂不可用，请稍后重试", "retryable": True})
            return
        if plan.error_code in (43005, 43006):
            call_id = "tc_" + uuid.uuid4().hex[:8]
            yield _sse("tool_call", {"call_id": call_id, "tool_name": plan.tool_name, "layer": ctx.scope.layer})
            yield _sse("tool_result", {"call_id": call_id, "status": "denied", "summary": "无法执行该操作", "elapsed_ms": 0})
        plan = None  # 不执行 handler；继续固定说明
        fixed_text = "无法执行该操作"
    elif isinstance(plan, ToolPlan):
        call_id = "tc_" + uuid.uuid4().hex[:8]
        summary_args = {
            key: value
            for key, value in plan.arguments.items()
            if key not in {"class_id", "student_id", "teacher_id", "paper_id", "role", "subject_id"}
            and isinstance(value, (str, int, float, bool))
        }
        yield _sse(
            "tool_call",
            {
                "call_id": call_id,
                "tool_name": plan.name,
                "layer": ctx.scope.layer,
                **({"arguments_summary": summary_args} if summary_args else {}),
            },
        )
        try:
            outcome = assistant_service.execute_plan(ctx, db, plan, cancelled=stop)
        except assistant_service.AssistantUnavailable:
            yield _sse("tool_result", {"call_id": call_id, "status": "error", "summary": "数据读取失败", "elapsed_ms": 0})
            yield _sse("error", {"code": 50301, "message": "助手暂不可用，请稍后重试", "retryable": True})
            return
        degraded = outcome.degraded
        yield _sse(
            "tool_result",
            {
                "call_id": call_id,
                "status": outcome.status,
                "summary": outcome.summary[:1000],
                "elapsed_ms": 0,
            },
        )
        outcomes = [outcome]
        executed_names = [plan.name]
        used = {(plan.name, json.dumps(plan.arguments, sort_keys=True, ensure_ascii=False))}
        # 多轮取数：规则通道走确定性追问（学情→薄弱点→提交率），LLM 通道继续 ReAct。
        # 轮次与总预算双重约束，避免一次提问把工具全打一遍。
        max_tools = max(1, int(_settings.ai_assistant_max_rounds))
        deadline = time.monotonic() + _settings.ai_assistant_tool_budget_seconds
        while len(outcomes) < max_tools and time.monotonic() < deadline:
            plan_next = None
            if assistant_service.plan_tool is assistant_service._ORIGINAL_PLAN_TOOL:
                if ctx.planner.startswith("rule:"):
                    for candidate in assistant_service.followup_plans(ctx, executed_names):
                        key = (candidate.name, json.dumps(candidate.arguments, sort_keys=True, ensure_ascii=False))
                        if key not in used:
                            plan_next = candidate
                            break
                else:
                    try:
                        plan_next = assistant_service.plan_tool(ctx, db, outcomes)
                    except TypeError:
                        plan_next = None
                    except Exception:  # noqa: BLE001 - 规划失败不应中断已拿到的结果
                        plan_next = None
            if not isinstance(plan_next, ToolPlan):
                break
            key = (plan_next.name, json.dumps(plan_next.arguments, sort_keys=True, ensure_ascii=False))
            if key in used:
                break
            used.add(key)
            call_next = "tc_" + uuid.uuid4().hex[:8]
            yield _sse("tool_call", {"call_id": call_next, "tool_name": plan_next.name, "layer": ctx.scope.layer})
            try:
                outcome_next = assistant_service.execute_plan(ctx, db, plan_next, cancelled=stop)
            except assistant_service.AssistantUnavailable:
                yield _sse("tool_result", {"call_id": call_next, "status": "error", "summary": "数据读取失败", "elapsed_ms": 0})
                break
            outcomes.append(outcome_next)
            executed_names.append(plan_next.name)
            degraded = degraded or outcome_next.degraded
            yield _sse(
                "tool_result",
                {
                    "call_id": call_next,
                    "status": outcome_next.status,
                    "summary": outcome_next.summary[:1000],
                    "elapsed_ms": 0,
                },
            )
    else:
        outcomes = []

    try:
        llm_degraded = False
        text_parts: list[str] = []
        if outcome is not None:
            if assistant_service.generate is not assistant_service._ORIGINAL_GENERATE:
                generated = assistant_service.generate(ctx, outcome)
                if isinstance(generated, tuple):
                    text, llm_degraded = generated
                else:
                    text = generated
                text_parts.append(text)
            else:
                state: dict = {}
                for chunk in assistant_service.generate_stream(ctx, outcomes or [outcome], state):
                    text_parts.append(chunk)
                    yield _sse("delta", {"content": chunk})
                llm_degraded = bool(state.get("degraded"))
            if llm_degraded:
                degraded = True
                assistant_service.mark_audit_degraded(ctx)
            text = "".join(text_parts)
        elif plan_failure:
            text = fixed_text or assistant_service.NO_DATA_TEXT
        else:
            # 无工具/工具被拒时绝不调用 LLM 补数据，固定安全文案防编造
            text = assistant_service.NO_DATA_TEXT
        if not text:
            text = assistant_service.NO_DATA_TEXT
    except assistant_service.AssistantUnavailable:
        yield _sse("error", {"code": 50301, "message": "助手暂不可用，请稍后重试", "retryable": True})
        return
    except Exception:  # noqa: BLE001
        yield _sse("error", {"code": 50001, "message": "助手暂时出错，请稍后重试", "retryable": True})
        return
    if not text_parts:
        for chunk in assistant_service.split_delta(text):
            yield _sse("delta", {"content": chunk})
    yield _sse("done", {"finish_reason": "length" if len(text) >= _settings.ai_assistant_max_answer_chars else "stop", "degraded": degraded})


async def _stream_with_heartbeat(ctx: AssistantContext, denial: str | None, db: Session, request: Request):
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str | None] = asyncio.Queue()
    stop = threading.Event()

    def produce() -> None:
        try:
            for chunk in _events(ctx, denial, db, stop):
                loop.call_soon_threadsafe(queue.put_nowait, chunk)
        except Exception:  # noqa: BLE001
            logger.exception("assistant producer failed")
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    producer = threading.Thread(target=produce, daemon=True)
    producer.start()
    try:
        while True:
            if await request.is_disconnected():
                stop.set()
                break
            try:
                item = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_SECONDS)
            except asyncio.TimeoutError:
                if await request.is_disconnected():
                    stop.set()
                    break
                yield ": ping\n\n"
                continue
            if item is None:
                break
            yield item
            if item.startswith("event: done") or item.startswith("event: error"):
                break
    finally:
        stop.set()


@router.post("/stream")
async def stream(
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw = await request.body()
    if len(raw) > _settings.ai_assistant_max_body_bytes:
        return _fail(ErrorCode.FILE_TOO_LARGE, "请求体过大", 413)
    try:
        body = json.loads(raw)
    except (TypeError, ValueError):
        return _fail(ErrorCode.VALIDATION_ERROR, "参数校验失败", 422)
    if not isinstance(body, dict):
        return _fail(ErrorCode.VALIDATION_ERROR, "参数校验失败", 422)
    # history.role 是合法对话角色；禁止键只扫描非 history 的请求字段
    if contains_forbidden({key: value for key, value in body.items() if key != "history"}):
        return _fail(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "无权访问该范围", 403)
    try:
        _check_shape(body)
    except AppException as exc:
        return _fail(exc.code, exc.message, 422)
    if current.role == "student" and "class_id" in body:
        return _fail(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "无权访问该范围", 403)
    try:
        payload = AssistantStreamRequest.model_validate(body)
    except Exception:
        return _fail(ErrorCode.VALIDATION_ERROR, "参数校验失败", 422)
    if current.role == "teacher" and payload.class_id is None:
        return _fail(ErrorCode.VALIDATION_ERROR, "教师必须提供 class_id", 422)
    try:
        scope = await run_in_threadpool(
            lambda: visible_scope(
                db,
                current,
                requested_class_id=payload.class_id if current.role == "teacher" else None,
            )
        )
    except ScopeError:
        code = ErrorCode.CLASS_FORBIDDEN if current.role == "teacher" else ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN
        return _fail(code, "无权访问该班级" if current.role == "teacher" else "无权访问该范围", 403)
    except AppException as exc:
        return _fail(exc.code, exc.message, 403)
    if not _settings.ai_assistant_enabled:
        return _fail(ErrorCode.DEPENDENCY_UNAVAILABLE, "助手暂不可用，请稍后重试", 503)
    selected = current.class_id if current.class_id in scope.class_ids else scope.class_ids[0]
    class_id = int(selected)
    scope = replace(scope, class_ids=(class_id,))
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    ctx = AssistantContext(
        request_id=request_id,
        conversation_id=payload.conversation_id,
        message=payload.message,
        history=[item.model_dump() for item in payload.history],
        current=current,
        scope=scope,
        class_id=class_id,
    )
    quota = await run_in_threadpool(assistant_quota.reserve, current)
    denial = None if quota.allowed else quota.reason
    return StreamingResponse(
        _stream_with_heartbeat(ctx, denial, db, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
            "X-Request-Id": request_id,
        },
    )


@router.get("/quota")
def quota(
    current: CurrentUser = Depends(get_current_user),
):
    return success(assistant_quota.quota_status(current))
