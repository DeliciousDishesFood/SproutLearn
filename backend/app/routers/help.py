"""平台使用指南（无鉴权，供 AI/Agent 读取）。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from app.middleware import rate_limit
from app.middleware.rate_limit import client_ip
from app.exceptions import AppException, ErrorCode
from app.utils import cache_keys

router = APIRouter(prefix="/help", tags=["help"])
_GUIDE = Path(__file__).resolve().parent.parent / "mcp" / "static" / "platform-guide.md"


@router.get("/guide", response_class=PlainTextResponse)
def guide(request: Request):
    if not rate_limit.hit(cache_keys.mcp_public_tools_key(client_ip(request)), "60/60"):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁")
    return PlainTextResponse(_GUIDE.read_text(encoding="utf-8"), media_type="text/markdown; charset=utf-8")
