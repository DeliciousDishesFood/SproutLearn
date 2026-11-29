"""公开 MCP 工具清单。"""

from __future__ import annotations


def test_public_tools_no_auth_and_dynamic(client):
    response = client.get("/api/v1/mcp/public-tools")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["server"] == "sproutlearn-mcp"
    assert data["transport"] == "http-json-rpc"
    assert len(data["tools"]) == 8
    names = {item["name"] for item in data["tools"]}
    assert "draft_import_questions" in names
    draft = next(item for item in data["tools"] if item["name"] == "draft_import_questions")
    assert draft["read_only"] is False
    assert "class_id" in draft["params"] and "questions" in draft["params"]
    text = response.text
    assert "inputSchema" not in text and "sk_sl_" not in text and "http://" not in text
