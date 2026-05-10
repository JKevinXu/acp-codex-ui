import re
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from acp_codex_ui.server import HTML, app


def test_ui_route_serves_acp_codex_demo() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "ACP Codex UI" in response.text
    assert "Run with mock ACP agent" in response.text


def test_probe_reports_actionable_codex_acp_environment() -> None:
    client = TestClient(app)
    response = client.get("/api/probe")
    assert response.status_code == 200
    data = response.json()
    assert data["default_command"] == ["npx", "@zed-industries/codex-acp"]
    assert data["recommended_command"]
    assert data["default_cwd"]
    assert "adapter_available" in data
    assert "auth_hint" in data


def test_ui_script_is_valid_javascript(tmp_path) -> None:  # type: ignore[no-untyped-def]
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required for browser JavaScript syntax check")
    script_match = re.search(r"<script>(.*?)</script>", HTML, re.DOTALL)
    assert script_match is not None
    script_path = tmp_path / "ui.js"
    script_path.write_text(script_match.group(1))
    subprocess.run([node, "--check", str(script_path)], check=True)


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
    assert data["answer_text"] == "Mock Codex ACP agent received: explain this repo"
    assert any("Mock Codex ACP agent" in (event.get("text") or "") for event in data["transcript"])
