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
