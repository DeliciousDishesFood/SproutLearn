"""公开 MCP 工具清单。"""

from __future__ import annotations


def test_public_tools_no_auth_and_dynamic(client):
    response = client.get("/api/v1/mcp/public-tools")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["server"] == "sproutlearn-mcp"
    assert data["transport"] == "http-json-rpc"
    assert len(data["tools"]) == 9
    names = {item["name"] for item in data["tools"]}
    assert "my_classes" in names
    assert "draft_import_questions" in names
    draft = next(item for item in data["tools"] if item["name"] == "draft_import_questions")
    assert draft["read_only"] is False
    assert "class_id" in draft["params"] and "questions" in draft["params"]
    text = response.text
    assert "inputSchema" not in text and "sk_sl_" not in text and "http://" not in text


def test_help_guide_no_auth(client):
    response = client.get("/api/v1/help/guide")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "创建课程" in response.text


def test_mcp_connect_md_no_key():
    from fastapi.testclient import TestClient
    from app.mcp.main import app as mcp_app

    with TestClient(mcp_app) as mcp:
        response = mcp.get("/connect.md")
        assert response.status_code == 200
        assert response.text.startswith("> 本文档面向 AI Agent")
        assert mcp.get("/connect.html", follow_redirects=False).status_code == 307
