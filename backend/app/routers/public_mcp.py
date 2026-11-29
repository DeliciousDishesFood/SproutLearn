"""公开 MCP 工具清单：无鉴权、无 Key、仅工具名/参数名。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request

from app.mcp.registry import TOOLS, TOOL_TITLES
from app.middleware import rate_limit
from app.middleware.rate_limit import client_ip
from app.exceptions import AppException, ErrorCode
from app.utils import cache_keys
from app.utils.response import success

router = APIRouter(prefix="/mcp", tags=["mcp-public"])
_GUIDE = Path(__file__).resolve().parent.parent / "mcp" / "static" / "platform-guide.md"


@router.get("/public-tools")
def public_tools(request: Request):
    ip = client_ip(request)
    if not rate_limit.hit(cache_keys.mcp_public_tools_key(ip), "60/60"):
        raise AppException(ErrorCode.RATE_LIMITED, "请求过于频繁")
    tools = []
    for name, spec in TOOLS.items():
        schema = spec.get("inputSchema") or {}
        params = list((schema.get("properties") or {}).keys())
        tools.append(
            {
                "name": name,
                "title": TOOL_TITLES.get(name, name),
                "read_only": bool(spec.get("read_only", not name.startswith("draft_"))),
                "description": spec.get("description", ""),
                "params": params,
            }
        )
    return success(
        {
            "server": "sproutlearn-mcp",
            "version": "1.0",
            "transport": "http-json-rpc",
            "tools": tools,
        }
    )
