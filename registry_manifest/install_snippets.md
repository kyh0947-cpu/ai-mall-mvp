# AI Mall MCP 설치 스니펫 (Claude Desktop · Cursor · Claude Code · VS Code)

- 원격 엔드포인트: `POST https://ai-mall-mvp.onrender.com/mcp` (Streamable HTTP, JSON-RPC 2.0, 무인증·읽기 전용)
- 매니페스트: `https://ai-mall-mvp.onrender.com/.well-known/mcp.json`
- 로컬 서버로 먼저 확인할 때: `python3 -m uvicorn server:app --host 0.0.0.0 --port 8000` → `http://127.0.0.1:8000/mcp`

## 1) Claude Desktop

**방법 A — Custom Connector (원격 URL, 무료 플랜은 커스텀 1개)**

Claude Desktop → **Customize(설정) > Connectors > + Add > Add custom connector** → 이름 `AI Mall`, URL에 `https://ai-mall-mvp.onrender.com/mcp` 입력 → Save.

**방법 B — `claude_desktop_config.json` (로컬 stdio 브리지가 필요할 때)**

Claude Desktop은 원격 Streamable HTTP 커넥터를 지원하므로 보통 방법 A만으로 연결됩니다. 설정 파일 방식으로 붙이려면 `mcp-remote` 브리지를 씁니다:

`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) 또는 `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "ai-mall-mvp": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://ai-mall-mvp.onrender.com/mcp"]
    }
  }
}
```

저장 후 Claude Desktop 완전 종료 → 재시작. 대화 입력창의 도구(🔨) 아이콘에 `search_products`·`recommend_by_constraints`·`get_purchase_links` 등 11개 툴이 보이면 연결 성공입니다.

## 2) Cursor

**방법 A — JSON 설정** (`~/.cursor/mcp.json` 전역 또는 프로젝트 `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "ai-mall-mvp": {
      "type": "http",
      "url": "https://ai-mall-mvp.onrender.com/mcp"
    }
  }
}
```

**방법 B — 1클릭 딥링크** (브라우저 주소창에 붙여넣기, `cursor_deeplink.txt` 와 같은 내용):

```
cursor://anysphere.cursor-deeplink/mcp/install?name=ai-mall-mvp&config=eyJtY3BTZXJ2ZXJzIjp7ImFpLW1hbGwtbXZwIjp7InR5cGUiOiJodHRwIiwidXJsIjoiaHR0cHM6Ly9haS1tYWxsLW12cC5vbnJlbmRlci5jb20vbWNwIn19fQ==
```

연결 확인: Cursor → Settings > MCP 에서 `ai-mall-mvp` 가 초록불(11 tools). Agent 모드에서 "이 노트북 120만원 이하로 추천해 줘" 같은 질문으로 툴 호출을 확인하세요.

## 3) Claude Code — 한 줄

```bash
claude mcp add --transport http ai-mall-mvp https://ai-mall-mvp.onrender.com/mcp
```

로컬 서버로 먼저 확인할 때:

```bash
claude mcp add --transport http ai-mall-mvp http://127.0.0.1:8000/mcp
```

## 4) VS Code (`.vscode/mcp.json` 또는 사용자 설정)

```json
{
  "servers": {
    "ai-mall-mvp": {
      "type": "http",
      "url": "https://ai-mall-mvp.onrender.com/mcp"
    }
  }
}
```

## 5) ChatGPT / 기타 MCP 클라이언트

- ChatGPT: **Plugins > + > Add custom MCP server** (Business/Enterprise 워크스페이스)에 `https://ai-mall-mvp.onrender.com/mcp` 입력.
- 그 밖의 JSON-RPC 클라이언트: `Content-Type: application/json`, `Accept: application/json, text/event-stream` 으로 `initialize` → `tools/list` → `tools/call` 순서로 호출.

## 6) 문서 메타 프롬프트 — 에이전트가 읽고 바로 호출

```bash
curl -s https://ai-mall-mvp.onrender.com/llms.txt
curl -s https://ai-mall-mvp.onrender.com/.well-known/mcp.json
```

## 7) 첫 데모 호출 3개

```bash
# (a) 예산·무게·RAM·OS 제약조건 추천
curl -s -X POST https://ai-mall-mvp.onrender.com/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"recommend_by_constraints","arguments":{"category":"laptop","use_case":"office_study","budget_krw":1200000,"constraints":{"max_weight_kg":1.5,"min_ram_gb":16,"min_storage_gb":512,"require_os":"windows"}}}}'

# (b) 옵션 함정·실총액 검증
curl -s -X POST https://ai-mall-mvp.onrender.com/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"verify_option_trap","arguments":{"product_id":"laptop-1327342","needs":{"min_ram_gb":32}}}}'

# (c) 충전 호환성 + 구매 확인 링크(/go) + 근거 페이지 URL
curl -s -X POST https://ai-mall-mvp.onrender.com/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"solve_charging_compatibility","arguments":{"devices":["macbook-air","galaxy-s"],"charger_id":"charger-1215877"}}}'
```

> 쿠팡파트너스 제휴 링크를 사용자에게 안내할 때는 응답의 `affiliate_disclosure`(공정위 고지)를 함께 표시하세요.
