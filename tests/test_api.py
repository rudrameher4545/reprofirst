from fastapi.testclient import TestClient
from backend.app import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "sandbox_mode" in data
    assert "model" in data


def test_demo_repos_endpoint():
    resp = client.get("/api/demo-repos")
    assert resp.status_code == 200
    repos = resp.json()
    names = [r["name"] for r in repos]
    assert names == ["shopping_cart", "date_utils", "csv_parser"]
    for item in repos:
        assert item["issue"].strip()


def test_start_run_validation():
    resp = client.post("/api/runs", json={"repo": "nonexistent_repo", "issue_text": "bug"})
    assert resp.status_code == 400

    resp2 = client.post("/api/runs", json={"repo": "shopping_cart"})
    assert resp2.status_code == 400


def test_settings_get_and_update():
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    provider_ids = [p["id"] for p in data["providers"]]
    assert provider_ids == ["anthropic", "gemini", "deepseek"]

    # Update provider & model in-memory without touching local .env
    upd = client.put(
        "/api/settings",
        json={"provider": "gemini", "model": "gemini-2.5-flash", "persist_to_env": False},
    )
    assert upd.status_code == 200
    assert upd.json()["provider"] == "gemini"
    assert upd.json()["model"] == "gemini-2.5-flash"

    # Switch to deepseek and verify default model aligns automatically
    upd2 = client.put(
        "/api/settings",
        json={"provider": "deepseek", "persist_to_env": False},
    )
    assert upd2.status_code == 200
    assert upd2.json()["provider"] == "deepseek"
    assert upd2.json()["model"] == "DeepSeek-V4.1-Flash-1017"

    # Restore anthropic default
    client.put(
        "/api/settings",
        json={"provider": "anthropic", "model": "claude-sonnet-4-5-20250929", "persist_to_env": False},
    )

