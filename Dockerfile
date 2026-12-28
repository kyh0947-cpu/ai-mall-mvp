FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    MCP_TRANSPORT=http

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser \
    && chmod +x /app/docker-entrypoint.sh \
    && chown -R appuser:appuser /app

# Non-root runtime user (v0.13.3, G-38 P1).
USER appuser

EXPOSE 8000

# Exec-form CMD → docker-entrypoint.sh (which `exec`s the chosen server):
#  - default (HTTP, Render): uvicorn server:app on $PORT — HTML + POST /mcp
#  - MCP_TRANSPORT=stdio:    python stdio_server.py — Glama sandbox / local MCP clients
CMD ["/app/docker-entrypoint.sh"]
