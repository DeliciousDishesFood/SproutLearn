"""M0 MCP Gateway：JSON-RPC 2.0 子集，独立进程/容器。"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from loguru import logger
from sqlalchemy import text

from app.config import get_settings
from app.database import SessionLocal, engine
from app.deps import CurrentUser
from app.exceptions import AppException, ErrorCode, DEFAULT_HTTP_STATUS
from app.mcp import tools
from app.mcp.registry import TOOLS
from app.models.class_ import Class
from app.models.ai_tool_call_log import AiToolCallLog
from app.redis_client import get_redis_client
from app.services import action_draft_service, mcp_key_service
from app.services.retrieval.service import ScopeError, visible_scope
from app.utils import cache_keys

settings = get_settings()
FORBIDDEN_KEYS = {
    "subject_id",
    "student_id",
    "teacher_id",
    "subject_role",
    "role",
    "api_key",
    "api_key_id",
}


def _error(request_id: Any, code: int, message: str, status: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32000, "message": message, "data": {"biz_code": code}},
        },
    )


def _has_forbidden(value: Any) -> bool:
    if isinstance(value, dict):
        return any(str(key).lower() in FORBIDDEN_KEYS or _has_forbidden(val) for key, val in value.items())
    if isinstance(value, list):
        return any(_has_forbidden(item) for item in value)
    return False


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _audit(
    *,
    key,
    request_id: str,
    tool_name: str,
    args: dict[str, Any],
    result: Any,
    status: str,
    error_code: int | None,
    elapsed_ms: int,
    degraded: int,
    scope_snapshot: str,
) -> None:
    with SessionLocal() as db:
        try:
            db.add(
                AiToolCallLog(
                    subject_role=key.owner_role,
                    subject_id=key.owner_id,
                    entry="mcp",
                    tool_name=tool_name[:64],
                    args_digest=_digest(args),
                    result_digest=_digest(result),
                    scope_snapshot=scope_snapshot[:512],
                    confirm_result="none",
                    status=status,
                    error_code=error_code,
                    elapsed_ms=max(0, elapsed_ms),
                    api_key_id=key.key_id,
                    request_id=request_id[:64],
                    degraded=degraded,
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.error("mcp audit write failed request_id={} tool={}", request_id, tool_name)
            raise AppException(ErrorCode.MCP_DEPENDENCY_UNAVAILABLE, "审计写入失败") from exc


def _rate_limit(key_id: int) -> None:
    try:
        client = get_redis_client()
        now = time.time()
        rate_key = cache_keys.mcp_rate_key(key_id)
        daily_key = cache_keys.mcp_daily_key(key_id)
        pipe = client.pipeline()
        pipe.zremrangebyscore(rate_key, 0, now - 60)
        pipe.zadd(rate_key, {str(uuid.uuid4()): now})
        pipe.expire(rate_key, 60)
        pipe.incr(daily_key)
        pipe.expire(daily_key, 86400)
        _, _, _, daily, _ = pipe.execute()
        if client.zcard(rate_key) > settings.mcp_rate_limit_per_minute:
            raise AppException(ErrorCode.MCP_RATE_LIMITED, "调用过于频繁")
        if int(daily) > settings.mcp_daily_quota:
            raise AppException(ErrorCode.MCP_RATE_LIMITED, "日配额已用尽")
    except AppException:
        raise
    except Exception as exc:  # noqa: BLE001 - Redis 故障 fail-closed
        raise AppException(ErrorCode.MCP_DEPENDENCY_UNAVAILABLE, "限流依赖不可用") from exc


def _list_my_classes(db, key) -> dict[str, Any]:
    """列出当前 Key 真正能访问的班级；AI 用它拿 class_id，不要猜。"""
    from sqlalchemy import func

    from app.models.class_enrollment import ClassEnrollment

    rows: list[dict[str, Any]] = []
    for cid in key.class_ids:
        klass = db.get(Class, int(cid))
        if klass is None or klass.teacher_id != key.owner_id:
            continue
        count = (
            db.query(func.count(ClassEnrollment.id))
            .filter(ClassEnrollment.class_id == int(cid), ClassEnrollment.status == 1)
            .scalar()
            or 0
        )
        rows.append(
            {
                "class_id": klass.id,
                "class_name": klass.class_name,
                "course_name": klass.course_name,
                "class_code": klass.class_code,
                "status": klass.status,
                "student_count": int(count),
                "draft_allowed": int(cid) in key.draft_class_ids,
            }
        )
    return {"classes": rows, "total": len(rows)}


def _tool_call(db, key, args: dict[str, Any], class_id: int | None, request_id: str) -> dict[str, Any]:
    started = time.perf_counter()
    scope_snapshot = json.dumps(
        {"layer": "management", "class_ids": list(key.class_ids), "requested_class_id": class_id},
        separators=(",", ":"),
    )
    degraded = 0
    try:
        if _has_forbidden(args):
            raise AppException(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "入参包含越权字段")
        if str(args.get("_tool")) == "my_classes":
            # 不需要 class_id：先回答「你能操作哪些班」，AI 再用返回的 id 调其它工具。
            result = _list_my_classes(db, key)
            elapsed = int((time.perf_counter() - started) * 1000)
            _audit(
                key=key,
                request_id=request_id,
                tool_name="my_classes",
                args=args,
                result=result,
                status="ok",
                error_code=None,
                elapsed_ms=elapsed,
                degraded=degraded,
                scope_snapshot=scope_snapshot,
            )
            return result
        if class_id is not None and class_id not in key.class_ids:
            raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
        if class_id is None:
            if len(key.class_ids) == 1:
                class_id = key.class_ids[0]
            elif len(key.class_ids) > 1:
                raise AppException(ErrorCode.MCP_DEPENDENCY_UNAVAILABLE, "多班 Key 必须显式 class_id")
            else:
                raise AppException(ErrorCode.MCP_SUBJECT_PARAM_FORBIDDEN, "scope 为空")
        if str(args.get("_tool")).startswith("draft_") and class_id not in key.draft_class_ids:
            raise AppException(ErrorCode.ROLE_FORBIDDEN, "该 Key 无起草稿权限")
        klass = db.get(Class, class_id)
        if klass is None:
            raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
        if klass.teacher_id != key.owner_id:
            raise AppException(ErrorCode.CLASS_FORBIDDEN, "无权访问该班级资源")
        if klass.status != 1:
            raise AppException(ErrorCode.CLASS_ARCHIVED, "班级已归档")
        current = CurrentUser(
            user_id=key.owner_id,
            role="teacher",
            class_id=class_id,
            jti="mcp",
            exp=0,
            auth_version=1,
        )
        scope = visible_scope(
            db, current, requested_class_id=class_id, allowed_class_ids=key.class_ids
        )
        # 参数已由 gateway 按 registry 校验；这里只传白名单字段
        name = args.get("_tool")
        if name == "knowledge_search":
            result = tools.knowledge_search(
                db,
                scope,
                class_id,
                query=str(args["query"]),
                top_k=int(args.get("top_k", 5)),
                score_threshold=float(args.get("score_threshold", 0.35)),
            )
            degraded = 1 if result.get("degraded") else 0
        elif name == "study_overview":
            result = tools.study_overview(db, scope, class_id)
        elif name == "wrong_questions":
            result = tools.wrong_questions(db, scope, class_id)
        elif name == "papers":
            result = tools.papers(db, scope, class_id)
        elif name == "scores":
            result = tools.scores(db, scope, class_id)
        elif name in {"draft_import_questions", "draft_create_paper", "draft_publish_paper"}:
            payload = {k: v for k, v in args.items() if k != "_tool"}
            if name == "draft_import_questions":
                result = action_draft_service.create_import_questions(db, key.owner_id, api_key_id=key.key_id, source="mcp", payload=payload)
            elif name == "draft_create_paper":
                result = action_draft_service.create_create_paper(db, key.owner_id, api_key_id=key.key_id, source="mcp", payload=payload)
            else:
                result = action_draft_service.create_publish_paper(db, key.owner_id, api_key_id=key.key_id, source="mcp", payload=payload)
        else:
            raise AppException(ErrorCode.MCP_TOOL_NOT_FOUND, "工具不存在")
        elapsed = int((time.perf_counter() - started) * 1000)
        if elapsed > settings.mcp_tool_timeout_ms:
            raise AppException(ErrorCode.MCP_TOOL_TIMEOUT, "工具调用超时")
        _audit(
            key=key,
            request_id=request_id,
            tool_name=name,
            args=args,
            result=result,
            status="ok",
            error_code=None,
            elapsed_ms=elapsed,
            degraded=degraded,
            scope_snapshot=scope_snapshot,
        )
        return result
    except AppException as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        _audit(
            key=key,
            request_id=request_id,
            tool_name=str(args.get("_tool", "unknown")),
            args=args,
            result={"error_code": int(exc.code)},
            status="denied" if int(exc.code) in (40301, 40302, 40305, 43003, 43006) else "error",
            error_code=int(exc.code),
            elapsed_ms=elapsed,
            degraded=degraded,
            scope_snapshot=scope_snapshot,
        )
        raise


def _validate_args(schema: dict[str, Any], args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    allowed = schema.get("properties", {})
    if set(args) - set(allowed):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    for key in schema.get("required", []):
        if key not in args:
            raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    if "class_id" in args and (not isinstance(args["class_id"], int) or args["class_id"] < 1):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    if "query" in args and (not isinstance(args["query"], str) or not 1 <= len(args["query"]) <= 500):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    if "top_k" in args and (not isinstance(args["top_k"], int) or not 1 <= args["top_k"] <= 8):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    if "score_threshold" in args and (
        not isinstance(args["score_threshold"], (int, float)) or not 0 <= args["score_threshold"] <= 1
    ):
        raise AppException(ErrorCode.MCP_PARAMS_INVALID, "参数不合法")
    return args


@asynccontextmanager
async def lifespan(_app):
    if settings.mcp_gateway_enabled:
        if not settings.mcp_key_pepper:
            raise RuntimeError("MCP_KEY_PEPPER 未配置")
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    yield


app = FastAPI(title="SproutLearn MCP Gateway", lifespan=lifespan)
_STATIC = Path(__file__).parent / "static"


@app.get("/connect.md")
def connect_md():
    return FileResponse(_STATIC / "connect.md", media_type="text/markdown; charset=utf-8")


@app.get("/connect.html")
def connect_html(request: Request):
    base = settings.public_web_base_url.strip().rstrip("/")
    if not base:
        host = request.url.hostname or "127.0.0.1"
        base = f"http://{host}:5174"
    return RedirectResponse(f"{base}/connect.html", status_code=307)


@app.get("/mcp/health")
def health():
    return {"status": "ok"}


@app.post("/mcp")
async def mcp(request: Request):
    request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex
    if request.headers.get("content-length") and int(request.headers["content-length"]) > settings.mcp_max_body_kb * 1024:
        return _error(None, 43005, "请求体过大", 413)
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return _error(None, 43005, "JSON 无效", 400)
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return _error(None, 43005, "JSON-RPC 无效", 400)
    method = body.get("method")
    rid = body.get("id")
    if method == "initialize":
        return JSONResponse(
            content={
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": settings.mcp_protocol_versions.split(",")[0],
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "sproutlearn-mcp", "version": "m0"},
                },
            }
        )
    if method == "notifications/initialized":
        return JSONResponse(status_code=202, content=None)
    if method == "ping":
        return JSONResponse(content={"jsonrpc": "2.0", "id": rid, "result": {}})

    raw_key = request.headers.get("X-API-Key")
    if not raw_key:
        return _error(rid, 43001, "缺少访问凭证", 401)
    with SessionLocal() as db:
        try:
            key = mcp_key_service.verify_key(db, raw_key)
        except AppException as exc:
            return _error(rid, int(exc.code), exc.message, DEFAULT_HTTP_STATUS.get(int(exc.code), 401))
        if key.owner_role != "teacher":
            return _error(rid, 40301, "角色无权限", 403)
        if method == "tools/list":
            return JSONResponse(
                content={
                    "jsonrpc": "2.0",
                    "id": rid,
                    "result": {
                        "tools": [
                            {"name": name, "description": item["description"], "inputSchema": item["inputSchema"]}
                            for name, item in TOOLS.items()
                        ]
                    },
                }
            )
        if method != "tools/call":
            return _error(rid, 43004, "方法不存在")
        params = body.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name not in TOOLS:
            return _error(rid, 43004, "工具不存在", 404)
        try:
            if not _has_forbidden(args):
                _validate_args(TOOLS[name]["inputSchema"], args)
            class_id = args.get("class_id")
            _rate_limit(key.key_id)
            result = _tool_call(db, key, {**args, "_tool": name}, class_id, request_id)
            return JSONResponse(
                content={"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}}
            )
        except AppException as exc:
            return _error(rid, int(exc.code), exc.message, DEFAULT_HTTP_STATUS.get(int(exc.code), 500))
        except ScopeError as exc:
            return _error(rid, 43006, str(exc), 403)
