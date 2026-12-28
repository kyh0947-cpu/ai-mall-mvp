# Glama listing — build spec (v0.13.2)

- Listing: https://glama.ai/mcp/servers/kyh0947-cpu/ai-mall-mvp
- Admin: https://glama.ai/mcp/servers/kyh0947-cpu/ai-mall-mvp/admin (Dockerfile: `…/admin/dockerfile`, Discovery score: `…/admin/score`)
- Remote connector (streamable HTTP, already live): https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp → `https://ai-mall-mvp.onrender.com/mcp`

## Repo files Glama reads

| File | Purpose |
| --- | --- |
| `glama.json` | Claim / maintainer verification — `maintainers: ["kyh0947-cpu"]` (schema `https://glama.ai/mcp/schemas/server.json`). After committing, run the Claim ownership flow again so Glama re-reads it. |
| `Dockerfile` | Render 는 그대로 `uvicorn server:app` (HTTP, PORT). `MCP_TRANSPORT=stdio` 로 실행하면 `python stdio_server.py` (stdio MCP). |
| `.dockerignore` | `.scratch/`, `.git/`, `tests/`, `logs/`, `dist/` 제외 — Render 빌드 컨텍스트 축소. |
| `stdio_server.py` | Glama 샌드박스 introspect 용 stdio 진입점. `POST /mcp` 와 같은 `handle_jsonrpc` 로 14개 툴을 그대로 제공 (newline-delimited JSON-RPC 2.0: `initialize` · `tools/list` · `tools/call`). `AI_MALL_BASE_URL` 기본값 `https://ai-mall-mvp.onrender.com`. |

## Glama admin → Dockerfile form (Glama creates its own image from these fields)

Glama clones the repo into `/app` in a `debian:trixie-slim` sandbox with Node, Python 3.x and `uv` preinstalled (no `pip`), then runs the build steps and wraps the CMD with `mcp-proxy`.

| Field | Value |
| --- | --- |
| Build steps | `["uv venv .venv", "uv pip install -r requirements.txt"]` |
| CMD arguments | `[".venv/bin/python", "stdio_server.py"]` |
| Environment variables schema | `{"type":"object","properties":{"AI_MALL_BASE_URL":{"type":"string","description":"Base URL for evidence and purchase links","default":"https://ai-mall-mvp.onrender.com"}},"required":[]}` |
| Placeholder parameters | `{}` |
| Pinned commit SHA | empty (latest `main` after Sync Server) |

Notes
- Do **not** use `pip install …` or `uv pip install --system …` in the build steps: Glama's Python is externally managed (PEP 668) / has no pip. The `.venv` route avoids both errors.
- CMD must be a local command (no URLs). `mcp-proxy` bridges Glama's introspector to the stdio process.
- After a passing build test: **Make Release** → version `0.13.2`.

## Local check

```bash
python3 -m unittest discover -s tests            # 160 tests (includes stdio handshake + title ≤ 60 gate)

# stdio smoke test
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"0.0.1"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 stdio_server.py
```
