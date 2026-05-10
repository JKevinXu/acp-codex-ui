from fastapi.testclient import TestClient

from acp_codex_ui.server import app


def test_ui_route_serves_acp_codex_demo() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "ACP Codex UI" in response.text
    assert "Run with mock ACP agent" in response.text


def test_probe_reports_default_codex_acp_command() -> None:
    client = TestClient(app)
    response = client.get("/api/probe")
    assert response.status_code == 200
    data = response.json()
    assert data["default_command"] == ["npx", "@zed-industries/codex-acp"]
    assert "codex_acp_on_path" in data


def test_mock_run_returns_acp_transcript() -> None:
    client = TestClient(app)
    response = client.post("/api/run", json={"prompt": "explain this repo", "mode": "mock"})
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "mock"
    assert data["stop_reason"] == "end_turn"
    methods = [
        event["method"] for event in data["transcript"] if event["direction"] == "client->agent"
    ]
    assert methods == ["initialize", "session/new", "session/prompt"]
    assert any("Mock Codex ACP agent" in (event.get("text") or "") for event in data["transcript"])
