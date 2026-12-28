#!/usr/bin/env python3
"""AI Mall — MCP stdio entrypoint (Glama sandbox / local MCP clients).

The hosted site exposes the same 14 tools over streamable HTTP at POST /mcp.
Glama builds and runs open-source servers from source and introspects them
over stdio (`mcp-proxy -- python stdio_server.py`), so this module speaks
newline-delimited JSON-RPC 2.0 on stdin/stdout using the exact same
`handle_jsonrpc` dispatcher as the HTTP endpoint.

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

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp_tools import handle_jsonrpc  # noqa: E402
from schema import load_catalog  # noqa: E402

DEFAULT_BASE = "https://ai-mall-mvp.onrender.com"


def _write(obj) -> None:
    # MCP stdio transport: one JSON-RPC message per line, no embedded newlines.
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _base_url() -> str:
    return (os.environ.get("AI_MALL_BASE_URL") or os.environ.get("SITE_BASE_URL") or DEFAULT_BASE).rstrip("/")


def main() -> int:
    catalog = load_catalog()
    base = _base_url()
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except Exception:
            _write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        try:
            result, _status = handle_jsonrpc(payload, catalog, base)
        except Exception as exc:  # noqa: BLE001 — keep the stdio session alive
            print(f"stdio_server error: {exc!r}", file=sys.stderr)
            if isinstance(payload, dict) and "id" in payload:
                _write({"jsonrpc": "2.0", "id": payload.get("id"),
                        "error": {"code": -32603, "message": "Internal error"}})
            continue
        if result is not None:
            _write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
