from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DEFAULT_CODEX_ACP_COMMAND = ["npx", "@zed-industries/codex-acp"]

app = FastAPI(
    title="ACP Codex UI",
    description="Sample browser UI that connects to Codex through Agent Client Protocol (ACP).",
    version="0.1.0",
)


class RunRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    mode: Literal["mock", "codex"] = "mock"
    cwd: str = Field(default_factory=lambda: str(Path.cwd()))
    command: list[str] | None = None
    timeout_seconds: float = Field(default=60, ge=5, le=300)


class TranscriptEvent(BaseModel):
    direction: str
    method: str | None = None
    id: int | str | None = None
    text: str | None = None
    payload: dict[str, Any] | None = None


class RunResponse(BaseModel):
    mode: str
    stop_reason: str
    answer_text: str = ""
    transcript: list[TranscriptEvent]


HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>ACP Codex UI</title>
  <style>
    :root { color-scheme: dark; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif; }
    body { margin: 0; background: #09090b; color: #f4f4f5; }
    main { max-width: 1120px; margin: 0 auto; padding: 32px 20px 64px; }
    .hero { border: 1px solid #27272a; border-radius: 20px; padding: 28px; background: linear-gradient(135deg, #18181b, #0f172a); box-shadow: 0 20px 80px rgba(0,0,0,.35); }
    h1 { margin: 0 0 10px; font-size: 34px; }
    p { color: #cbd5e1; line-height: 1.55; }
    label { display: block; margin: 18px 0 8px; color: #e4e4e7; font-weight: 650; }
    textarea, input, select { width: 100%; box-sizing: border-box; border: 1px solid #3f3f46; border-radius: 12px; background: #0f0f12; color: #fafafa; padding: 12px; font: inherit; }
    textarea { min-height: 118px; resize: vertical; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    button { margin-top: 18px; border: 0; border-radius: 999px; padding: 12px 18px; background: #60a5fa; color: #082f49; font-weight: 800; cursor: pointer; }
    button.secondary { background: #a78bfa; color: #1e1b4b; margin-left: 8px; }
    button:disabled { opacity: .6; cursor: wait; }
    pre { white-space: pre-wrap; word-break: break-word; background: #020617; border: 1px solid #1e293b; border-radius: 16px; padding: 16px; min-height: 240px; overflow: auto; }
    .note { font-size: 14px; color: #94a3b8; }
    .pill { display: inline-block; padding: 3px 9px; border: 1px solid #334155; border-radius: 999px; color: #bfdbfe; font-size: 12px; margin-right: 6px; }
    @media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
<main>
  <section class="hero">
    <span class="pill">ACP</span><span class="pill">Codex</span><span class="pill">JSON-RPC over stdio</span>
    <h1>ACP Codex UI</h1>
    <p>
      This sample UI shows how a browser app can talk to a backend that launches an ACP-compatible
      Codex agent. Use mock mode first; switch to Codex mode after installing/authenticating
      <code>codex-acp</code> or using <code>npx @zed-industries/codex-acp</code>.
    </p>
    <label for="prompt">Prompt</label>
    <textarea id="prompt">Explain this repository and suggest one small improvement.</textarea>
    <div class="grid">
      <div>
        <label for="mode">Mode</label>
        <select id="mode">
          <option value="mock">Run with mock ACP agent</option>
          <option value="codex">Run with Codex ACP adapter</option>
        </select>
      </div>
      <div>
        <label for="cwd">Working directory</label>
        <input id="cwd" />
      </div>
    </div>
    <label for="command">Codex ACP command JSON array</label>
    <input id="command" value='["npx", "@zed-industries/codex-acp"]' />
    <button id="run">Run ACP prompt</button>
    <button class="secondary" id="probe">Probe environment</button>
    <p class="note">
      The backend performs initialize → session/new → session/prompt and prints the ACP transcript.
      Permission requests from Codex are auto-approved once for demo purposes.
    </p>
  </section>
  <h2>Transcript</h2>
  <pre id="output">Ready.</pre>
</main>
<script>
const $ = (id) => document.getElementById(id);
async function request(path, options) {
  const response = await fetch(path, options);
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); } catch { data = text; }
  if (!response.ok) throw new Error(JSON.stringify(data, null, 2));
  return data;
}
function renderRun(data) {
  const summary = [
    `Mode: ${data.mode}`,
    `Stop reason: ${data.stop_reason}`,
    '',
    'Assistant text:',
    data.answer_text || '(no assistant text chunks captured)',
    '',
    'Full ACP transcript:',
    JSON.stringify(data.transcript, null, 2)
  ];
  return summary.join('\\n');
}
async function probeEnvironment() {
  const data = await request('/api/probe');
  if (!$('cwd').value && data.default_cwd) $('cwd').value = data.default_cwd;
  if (data.recommended_command) $('command').value = JSON.stringify(data.recommended_command);
  return data;
}
$('probe').onclick = async () => {
  $('output').textContent = 'Probing...';
  try { $('output').textContent = JSON.stringify(await probeEnvironment(), null, 2); }
  catch (error) { $('output').textContent = String(error); }
};
$('run').onclick = async () => {
  $('run').disabled = true;
  $('output').textContent = 'Running...';
  try {
    const command = JSON.parse($('command').value);
    const body = {
      prompt: $('prompt').value,
      mode: $('mode').value,
      cwd: $('cwd').value || undefined,
      command
    };
    const data = await request('/api/run', {
      method: 'POST',
      headers: {'content-type': 'application/json'},
      body: JSON.stringify(body)
    });
    $('output').textContent = renderRun(data);
  } catch (error) {
    $('output').textContent = String(error);
  } finally {
    $('run').disabled = false;
  }
};
probeEnvironment().then((data) => {
  $('output').textContent = `Ready. Adapter available: ${data.adapter_available}. ${data.auth_hint}`;
}).catch((error) => {
  $('output').textContent = `Ready, but environment probe failed: ${error}`;
});
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML


@app.get("/api/probe")
def probe() -> dict[str, Any]:
    codex_acp_path = shutil.which("codex-acp")
    npx_path = shutil.which("npx")
    recommended_command = ["codex-acp"] if codex_acp_path else DEFAULT_CODEX_ACP_COMMAND
    adapter_available = bool(codex_acp_path or npx_path)
    has_env_auth = bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("CODEX_API_KEY"))
    auth_hint = (
        "Environment API key detected. Codex may also use an existing ChatGPT/Codex login."
        if has_env_auth
        else "No OPENAI_API_KEY/CODEX_API_KEY in this server environment. Codex mode can still work if codex-acp finds an existing ChatGPT/Codex login; otherwise authenticate Codex or export a key before starting the UI."
    )
    return {
        "default_command": DEFAULT_CODEX_ACP_COMMAND,
        "recommended_command": recommended_command,
        "default_cwd": str(Path.cwd()),
        "adapter_available": adapter_available,
        "codex_acp_on_path": codex_acp_path,
        "npx_on_path": npx_path,
        "node_on_path": shutil.which("node"),
        "has_openai_api_key": bool(os.environ.get("OPENAI_API_KEY")),
        "has_codex_api_key": bool(os.environ.get("CODEX_API_KEY")),
        "auth_hint": auth_hint,
    }


@app.post("/api/run", response_model=RunResponse)
def run_prompt(request: RunRequest) -> RunResponse:
    if request.mode == "mock":
        return run_mock_agent(request.prompt)
    command = request.command or DEFAULT_CODEX_ACP_COMMAND
    try:
        return asyncio.run(
            run_codex_agent(request.prompt, request.cwd, command, request.timeout_seconds)
        )
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def run_mock_agent(prompt: str) -> RunResponse:
    session_id = "mock-session-1"
    transcript = [
        TranscriptEvent(direction="client->agent", id=0, method="initialize"),
        TranscriptEvent(
            direction="agent->client",
            id=0,
            payload={
                "protocolVersion": 1,
                "agentCapabilities": {"loadSession": False},
                "agentInfo": {"name": "mock-codex-acp", "title": "Mock Codex ACP agent"},
            },
        ),
        TranscriptEvent(direction="client->agent", id=1, method="session/new"),
        TranscriptEvent(direction="agent->client", id=1, payload={"sessionId": session_id}),
        TranscriptEvent(direction="client->agent", id=2, method="session/prompt"),
        TranscriptEvent(
            direction="agent->client",
            method="session/update",
            text="Mock Codex ACP agent received: " + prompt,
            payload={
                "sessionId": session_id,
                "update": {
                    "sessionUpdate": "agent_message_chunk",
                    "content": {"type": "text", "text": "Mock Codex ACP agent received: " + prompt},
                },
            },
        ),
        TranscriptEvent(direction="agent->client", id=2, payload={"stopReason": "end_turn"}),
    ]
    answer_text = "Mock Codex ACP agent received: " + prompt
    return RunResponse(
        mode="mock", stop_reason="end_turn", answer_text=answer_text, transcript=transcript
    )


async def run_codex_agent(
    prompt: str, cwd: str, command: list[str], timeout_seconds: float
) -> RunResponse:
    if not command:
        raise RuntimeError("Codex ACP command cannot be empty")
    abs_cwd = str(Path(cwd).expanduser().resolve())
    if not Path(abs_cwd).exists():
        raise RuntimeError(f"Working directory does not exist: {abs_cwd}")

    process = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=abs_cwd,
        start_new_session=True,
    )
    if process.stdin is None or process.stdout is None:
        raise RuntimeError("Failed to open stdio pipes to Codex ACP process")
    stdin = process.stdin
    stdout = process.stdout

    transcript: list[TranscriptEvent] = []
    request_id = 0

    async def send(method: str, params: dict[str, Any] | None = None) -> int:
        nonlocal request_id
        current_id = request_id
        request_id += 1
        message: dict[str, Any] = {"jsonrpc": "2.0", "id": current_id, "method": method}
        if params is not None:
            message["params"] = params
        stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        await stdin.drain()
        transcript.append(
            TranscriptEvent(
                direction="client->agent", id=current_id, method=method, payload=message
            )
        )
        return current_id

    async def send_response(message_id: int | str, result: dict[str, Any]) -> None:
        message = {"jsonrpc": "2.0", "id": message_id, "result": result}
        stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        await stdin.drain()
        transcript.append(
            TranscriptEvent(direction="client->agent", id=message_id, payload=message)
        )

    async def read_until_response(expected_id: int) -> dict[str, Any]:
        while True:
            line = await asyncio.wait_for(stdout.readline(), timeout=timeout_seconds)
            if not line:
                stderr = ""
                if process.stderr is not None:
                    stderr_bytes = await process.stderr.read()
                    stderr = stderr_bytes.decode("utf-8", "replace")[-4000:]
                raise RuntimeError(
                    f"Codex ACP exited before response {expected_id}. stderr: {stderr}"
                )
            try:
                message = json.loads(line.decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Invalid JSON-RPC from Codex ACP: {line!r}") from exc
            transcript.append(event_from_agent_message(message))
            if "method" in message and "id" in message:
                await handle_agent_request(message)
            if message.get("id") == expected_id:
                if "error" in message:
                    raise RuntimeError(f"Codex ACP error: {message['error']}")
                result = message.get("result")
                if not isinstance(result, dict):
                    return {}
                return result

    async def handle_agent_request(message: dict[str, Any]) -> None:
        method = message.get("method")
        message_id = message.get("id")
        if not isinstance(message_id, (int, str)):
            return
        if method == "session/request_permission":
            await send_response(
                message_id,
                {"outcome": {"outcome": "selected", "optionId": "allow-once"}},
            )
        else:
            await send_response(message_id, {})

    try:
        initialize_id = await send(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {
                    "fs": {"readTextFile": True, "writeTextFile": True},
                    "terminal": True,
                },
                "clientInfo": {"name": "acp-codex-ui", "title": "ACP Codex UI", "version": "0.1.0"},
            },
        )
        await read_until_response(initialize_id)
        session_id_request = await send("session/new", {"cwd": abs_cwd, "mcpServers": []})
        session_result = await read_until_response(session_id_request)
        session_id = str(session_result.get("sessionId", ""))
        if not session_id:
            raise RuntimeError("Codex ACP did not return a sessionId")
        prompt_id = await send(
            "session/prompt",
            {"sessionId": session_id, "prompt": [{"type": "text", "text": prompt}]},
        )
        prompt_result = await read_until_response(prompt_id)
        stop_reason = str(prompt_result.get("stopReason", "unknown"))
        answer_text = "".join(event.text or "" for event in transcript)
        return RunResponse(
            mode="codex",
            stop_reason=stop_reason,
            answer_text=answer_text,
            transcript=transcript,
        )
    except asyncio.TimeoutError as exc:
        raise TimeoutError(
            f"Timed out waiting for Codex ACP after {timeout_seconds} seconds"
        ) from exc
    finally:
        if not stdin.is_closing():
            stdin.close()
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                await asyncio.wait_for(process.wait(), timeout=3)
            except asyncio.TimeoutError:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await process.wait()


def event_from_agent_message(message: dict[str, Any]) -> TranscriptEvent:
    text: str | None = None
    params = message.get("params")
    if isinstance(params, dict):
        update = params.get("update")
        if isinstance(update, dict):
            content = update.get("content")
            if isinstance(content, dict):
                maybe_text = content.get("text")
                if isinstance(maybe_text, str):
                    text = maybe_text
    return TranscriptEvent(
        direction="agent->client",
        method=message.get("method") if isinstance(message.get("method"), str) else None,
        id=message.get("id") if isinstance(message.get("id"), (int, str)) else None,
        text=text,
        payload=message,
    )


def main() -> None:
    import uvicorn

    port = int(os.environ.get("PORT", "8090"))
    uvicorn.run("acp_codex_ui.server:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
