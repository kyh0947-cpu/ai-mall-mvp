#!/usr/bin/env python3
"""AI Mall — MCP stdio entrypoint (Glama sandbox / local MCP clients).

The hosted site exposes the same 14 tools over streamable HTTP at POST /mcp.
Glama builds and runs open-source servers from source and introspects them
over stdio (`mcp-proxy -- python stdio_server.py`), so this module speaks
newline-delimited JSON-RPC 2.0 on stdin/stdout using the exact same
`handle_jsonrpc` dispatcher as the HTTP endpoint.

Runtime contract (v0.14.0, unchanged from v0.13.3):
  * stdout carries JSON-RPC messages only — one compact message per line, nothing
    else. The real stdout handle is captured before any project module is
    imported and `sys.stdout` is pointed at stderr for the rest of the process,
    so an import-time print or warning can never corrupt the protocol stream.
  * Every log line goes to stderr (`[ai-mall stdio] ...`).
  * Zero third-party dependencies: the stdio path imports only the Python
    standard library plus stdlib-only project modules (no FastAPI / uvicorn /
    Jinja2 / requests), so `python3 -S stdio_server.py` runs as-is and a
    minimal build (`requirements-stdio.txt`) is enough for Glama.

Usage:
    python stdio_server.py
Env:
    AI_MALL_BASE_URL   base URL used in evidence / purchase links
                       (default: https://ai-mall-mvp.onrender.com)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# MCP stdio transport owns stdout. Keep the protocol stream private and send
# all other output (imports, warnings, logs) to stderr from this point on.
_PROTO_OUT = sys.stdout
sys.stdout = sys.stderr

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_BASE = "https://ai-mall-mvp.onrender.com"


def _log(message: str) -> None:
    """Diagnostics go to stderr only — never stdout."""
    print(f"[ai-mall stdio] {message}", file=sys.stderr, flush=True)


def _write(obj) -> None:
    # MCP stdio transport: one JSON-RPC message per line, no embedded newlines.
    _PROTO_OUT.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    _PROTO_OUT.flush()


def _base_url() -> str:
    return (os.environ.get("AI_MALL_BASE_URL") or os.environ.get("SITE_BASE_URL") or DEFAULT_BASE).rstrip("/")


def main() -> int:
    try:
        # Imported lazily, after stdout has been redirected to stderr.
        from mcp_tools import handle_jsonrpc, SERVER_NAME, SERVER_VERSION
        from schema import load_catalog
    except Exception as exc:  # noqa: BLE001 — report on stderr, exit non-zero
        _log(f"import failed: {exc!r}")
        return 1

    try:
        catalog = load_catalog()
    except Exception as exc:  # noqa: BLE001
        _log(f"catalog load failed: {exc!r}")
        return 1

    base = _base_url()
    _log(f"ready: {SERVER_NAME} {SERVER_VERSION} · base={base}")

    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except Exception as exc:  # noqa: BLE001 — keep the session alive
            _log(f"parse error: {exc!r}")
            _write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        try:
            result, _status = handle_jsonrpc(payload, catalog, base)
        except Exception as exc:  # noqa: BLE001 — keep the stdio session alive
            _log(f"error handling request: {exc!r}")
            if isinstance(payload, dict) and "id" in payload:
                _write({"jsonrpc": "2.0", "id": payload.get("id"),
                        "error": {"code": -32603, "message": "Internal error"}})
            continue
        if result is not None:
            _write(result)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
