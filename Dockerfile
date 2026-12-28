FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# 두 가지 실행 모드 (v0.13.2):
#  - 기본(HTTP): Render 등이 PORT 를 주입 → uvicorn server:app (사람용 HTML + POST /mcp)
#  - stdio MCP: MCP_TRANSPORT=stdio → Glama 샌드박스·로컬 MCP 클라이언트용 stdio_server.py
#    (Glama 는 admin Dockerfile 페이지의 build spec 으로 자체 컨테이너를 만들며,
#     CMD 는 `mcp-proxy -- python stdio_server.py` 로 감싸 introspect 한다)
CMD ["sh", "-c", "if [ \"${MCP_TRANSPORT:-http}\" = \"stdio\" ]; then exec python stdio_server.py; fi; exec uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
