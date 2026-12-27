# AI Mall registry_manifest — Official MCP Registry · 설치 제출 패키지

Render 실배포(`https://ai-mall-mvp.onrender.com`)와 GitHub 계정(`kyh0947-cpu`) 기준의 MCP 레지스트리·설치용 파일입니다.

| 파일 | 용도 |
|---|---|
| `server.json` | Official MCP Registry(`registry.modelcontextprotocol.io`) 제출용 서버 매니페스트 — `io.github.kyh0947-cpu/ai-mall-mvp` v0.6.0, `remotes` 에 Streamable HTTP `/mcp` |
| `mcp_config.json` | Claude Desktop(브리지) / Cursor / VS Code 용 `mcpServers` JSON |
| `install_snippets.md` | Claude Desktop · Cursor · Claude Code · VS Code 연결 스니펫과 첫 데모 호출 |
| `cursor_deeplink.txt` | Cursor 1클릭 설치 딥링크 (`cursor://…?config=<base64>`) |

## 발행 검증

```bash
# 로컬 검증 (mcp-publisher CLI 필요 — v1.8.x)
mcp-publisher validate registry_manifest/server.json

# 발행 (GitHub 인증 필요: mcp-publisher login github → publish)
cd registry_manifest && mcp-publisher publish
```

- 발행 이력: v0.1.0(2026-12-26, Muse) → v0.4.0(2026-12-27 19:20 KST, Muse) → v0.5.0(2026-12-27, Muse) → v0.6.0(2026-12-27, English-first — Muse 발행 요청).
- 레지스트리 조회: `https://registry.modelcontextprotocol.io/v0/servers?search=ai-mall-mvp`
- `description` 은 레지스트리 제한 100자 이하(현재 85자, 영문). `version` 은 앱 버전(`SERVER_VERSION`/`APP_VERSION`)과 같아야 하며 `tests/test_mvp.py::test_registry_server_json_manifest` 가 검사합니다.

## 주의

- `server.json` 의 `name` 은 GitHub 저장소 소유자(`kyh0947-cpu`) 네임스페이스로 고정입니다. 저장소 이름을 바꾸면 레지스트리 항목도 새 이름으로 다시 발행해야 합니다.
- 원격 엔드포인트는 무인증·읽기 전용입니다. 광고 스크립트는 사람용 HTML에만 있고 MCP 응답에는 들어가지 않습니다.
