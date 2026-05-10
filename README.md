# ACP Codex UI

Sample browser UI that connects to Codex through the Agent Client Protocol (ACP).

The project demonstrates the practical ACP flow used by editor-like clients:

1. Launch an ACP-compatible agent over stdio.
2. Send `initialize` to negotiate protocol version and capabilities.
3. Send `session/new` with an absolute working directory.
4. Send `session/prompt` with user content.
5. Collect `session/update` notifications and final `stopReason`.

For Codex, the default command is:

```bash
npx @zed-industries/codex-acp
```

The UI also includes a mock ACP agent mode so the demo can run without API keys.

## Quick start

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
acp-codex-ui
```

Open:

```text
http://127.0.0.1:8090
```

Use `Run with mock ACP agent` first to see the transcript without credentials.

## Running against Codex

Install/authenticate a Codex ACP adapter path. The sample defaults to npm:

```bash
npx @zed-industries/codex-acp
```

Codex ACP supports authentication through the mechanisms documented by the adapter, including `OPENAI_API_KEY`, `CODEX_API_KEY`, or a ChatGPT subscription flow.

Then in the UI:

1. Change mode to `Run with Codex ACP adapter`.
2. Set the working directory to an absolute project path.
3. Keep command as `["npx", "@zed-industries/codex-acp"]` or set it to an installed binary such as `["codex-acp"]`.
4. Run a prompt.

The backend auto-approves ACP permission prompts with `allow-once` for demonstration. Do not use that behavior unchanged in a production client.

## API

Probe environment:

```bash
curl http://127.0.0.1:8090/api/probe
```

Run mock flow:

```bash
curl -s http://127.0.0.1:8090/api/run \
  -H 'content-type: application/json' \
  -d '{"mode":"mock","prompt":"explain this repo"}'
```

Run Codex ACP flow:

```bash
curl -s http://127.0.0.1:8090/api/run \
  -H 'content-type: application/json' \
  -d '{"mode":"codex","prompt":"explain this repo","cwd":"/absolute/path/to/repo"}'
```

## Development

```bash
ruff format .
ruff check .
mypy src/acp_codex_ui
pytest
```

## Notes

This is intentionally a small educational project, not a complete ACP client. A production ACP client should implement streaming to the browser, richer permission handling, file/diff rendering, terminal lifecycle management, cancellation, session persistence, and robust handling of all client-side ACP methods.
