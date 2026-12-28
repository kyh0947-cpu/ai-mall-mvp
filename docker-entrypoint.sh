#!/bin/sh
# AI Mall container entrypoint (v0.13.3, G-38 P1).
#   default (Render HTTP): uvicorn server:app on $PORT — people-facing HTML + POST /mcp
#   MCP_TRANSPORT=stdio:   python stdio_server.py — Glama sandbox / local MCP clients
# `exec` replaces this shell so the server is PID 1 and receives signals directly.
set -eu

if [ "${MCP_TRANSPORT:-http}" = "stdio" ]; then
  exec python stdio_server.py
fi

exec uvicorn server:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips='*'
