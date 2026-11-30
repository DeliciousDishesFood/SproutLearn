"""M0 B10/B13：Key 生命周期、JSON-RPC、scope、限流审计。"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient

import app.mcp.main as mcp_main
from app.mcp.main import app as mcp_app
from app.models.ai_tool_call_log import AiToolCallLog
from app.services import mcp_key_service


def _rpc(client: TestClient, method: str, params=None, key=None, rid=1):
    headers = {"X-API-Key": key} if key else {}
    body = {"jsonrpc": "2.0", "id": rid, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", json=body, headers=headers)


def _call(client, key, name, args):
    return _rpc(client, "tools/call", {"name": name, "arguments": args}, key=key)


def test_mcp_initialize_no_key_and_auth(client, teacher, klass):
    mcp_main.SessionLocal = client.testing_session
    with TestClient(mcp_app) as mcp:
        assert mcp.get("/mcp/health").status_code == 200
        init = _rpc(mcp, "initialize", {"protocolVersion": "2025-06-18"})
        assert init.status_code == 200
        assert init.json()["result"]["protocolVersion"] == "2025-06-18"
        assert _rpc(mcp, "ping").status_code == 200
        no_key = _rpc(mcp, "tools/list")
        assert no_key.status_code == 401
        assert no_key.json()["error"]["data"]["biz_code"] == 43001
        wrong = _rpc(mcp, "tools/list", key="sk_sl_999_bad")
        assert wrong.status_code == 401
        assert wrong.json()["error"]["data"]["biz_code"] == 43002

        with client.testing_session() as db:
            raw, row = mcp_key_service.issue_key(
                db, owner_role="teacher", owner_id=teacher["user"]["id"],
                scopes=[f"class:{klass['id']}"], name="test",
            )
        assert raw.startswith("sk_sl_")
        listed = _rpc(mcp, "tools/list", key=raw)
        assert listed.status_code == 200
        assert len(listed.json()["result"]["tools"]) == 9
        mine = _call(mcp, raw, "my_classes", {})
        assert mine.status_code == 200, mine.text
        payload = json.loads(mine.json()["result"]["content"][0]["text"])
        assert [item["class_id"] for item in payload["classes"]] == [klass["id"]]
        assert payload["classes"][0]["draft_allowed"] is False
        ok = _call(mcp, raw, "papers", {"class_id": klass["id"]})
        assert ok.status_code == 200, ok.text
        assert ok.json()["result"]["isError"] is False

        forbidden = _call(mcp, raw, "papers", {"class_id": klass["id"], "student_id": 1})
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["data"]["biz_code"] == 43006

        with client.testing_session() as db:
            row = db.query(AiToolCallLog).filter(AiToolCallLog.entry == "mcp").order_by(AiToolCallLog.id.desc()).first()
            assert row is not None
            assert row.status in ("ok", "denied")
            assert row.api_key_id is not None
            utc_now = datetime.now(timezone.utc).replace(tzinfo=None)
            assert abs((utc_now - row.created_at).total_seconds()) < 5


def test_mcp_key_revoke_rotate_multi_class(client, teacher, klass):
    mcp_main.SessionLocal = client.testing_session
    with client.testing_session() as db:
        raw, row = mcp_key_service.issue_key(
            db, owner_role="teacher", owner_id=teacher["user"]["id"],
            scopes=[f"class:{klass['id']}"], name="lifecycle",
        )
        key_id = row.id
    with TestClient(mcp_app) as mcp:
        assert _call(mcp, raw, "study_overview", {}).status_code == 200
        with client.testing_session() as db:
            mcp_key_service.revoke_key(db, key_id)
        denied = _call(mcp, raw, "study_overview", {})
        assert denied.status_code == 401
        assert denied.json()["error"]["data"]["biz_code"] == 43002
        with client.testing_session() as db:
            from app.models.ai_api_key import AiApiKey

            old = db.get(AiApiKey, key_id)
            assert old.status == 0

    with client.testing_session() as db:
        raw2, row2 = mcp_key_service.issue_key(
            db, owner_role="teacher", owner_id=teacher["user"]["id"],
            scopes=[f"class:{klass['id']}", "class:99999"], name="multi",
        )
    with TestClient(mcp_app) as mcp:
        multi = _call(mcp, raw2, "papers", {})
        assert multi.status_code == 503
        assert multi.json()["error"]["data"]["biz_code"] == 43008
        single = _call(mcp, raw2, "papers", {"class_id": klass["id"]})
        assert single.status_code == 200
