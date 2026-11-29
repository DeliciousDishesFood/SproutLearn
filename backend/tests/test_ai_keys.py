"""M3 AI Key REST 与两级 scope。"""

from __future__ import annotations

from app.services.mcp_key_service import _parse_classes


def test_scope_parse():
    assert _parse_classes(["class:95"]) == ((95,), ())
    assert _parse_classes(["class:95:draft"]) == ((95,), (95,))


def test_key_crud_one_time_secret(client, teacher_token, klass):
    response = client.post(
        "/api/v1/teacher/ai-keys",
        headers={"Authorization": f"Bearer {teacher_token}"},
        json={"label": "演示 Key", "grants": [{"class_id": klass["id"], "allow_draft": True}]},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["key"].startswith("sk_sl_")
    assert data["scopes"] == [f"class:{klass['id']}:draft"]
    key_id = data["id"]
    listed = client.get(
        "/api/v1/teacher/ai-keys", headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert listed.status_code == 200
    assert data["key"] not in listed.text
    assert any(item["id"] == key_id for item in listed.json()["data"]["list"])
    rotated = client.post(
        f"/api/v1/teacher/ai-keys/{key_id}/rotate",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert rotated.status_code == 200
    assert rotated.json()["data"]["key"].startswith("sk_sl_")
    revoked = client.post(
        f"/api/v1/teacher/ai-keys/{key_id}/revoke",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert revoked.status_code == 200
    logs = client.get(
        f"/api/v1/teacher/ai-keys/{key_id}/logs",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert logs.status_code == 200


def test_key_rest_rejects_x_api_key(client, klass):
    response = client.get("/api/v1/teacher/ai-keys", headers={"X-API-Key": "sk_sl_1_x"})
    assert response.status_code == 403
    assert response.json()["code"] == 40301
