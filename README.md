# AI Mall — Compatibility, Option-Trap & Wh Verification Engine (AI 몰) (v0.16.0)

**Compatibility, Option-Trap & Wh Verification Engine** — 일반 최저가 쇼핑몰이 아니라, 대형 몰이 해 주지 않는 **호환성(USB-C PD/PPS·4K60·포트)·옵션 함정/실총액·Wh(기내 반입) 검증**을 하며 **English-First** 홈(`/`)과 원격 MCP(`POST /mcp`)·`llms.txt`·마크다운 미러(`.md`)로 사람과 AI 에이전트 모두에게 같은 실측 데이터를 제공합니다.
한국 소비자 전자제품 **12개 카테고리 252개 상품**(노트북 24·모니터 26·공유기 12·미니PC 23·키보드 12·마우스 13·청소기 15·충전기·보조배터리 44·헤드셋 12·태블릿 10·**USB-C 케이블 30종·USB-C 허브 31종**)을 컴퓨존 공개 판매 페이지에서 수집해 정규화했고, **프리도스·베어본·옵션 추가/교체·조건부 혜택가·배송비**를 계산해 실제 결제 총액을 보여 줍니다.

> **MCP 컨넥터(Glama)**: [AI Mall MCP connector](https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/ai-mall-mvp) · [K-SpecHub](https://glama.ai/mcp/connectors/io.github.kyh0947-cpu/kspechub) · Official MCP Registry `io.github.kyh0947-cpu/ai-mall-mvp` v0.16.0
>
> **SOT-223 LDO 핀투핀 대체 엔진 v0.16.0 — /en/semi/ldo 허브 + 24 MPN·36쌍(72 방향 판정) (2026-12-31)**:
> - 허브 `/en/semi/ldo` (+ `.md`) · SOT-223-3 LDO 24종(TI LM1117 5·TLV1117LV 2·REG1117 2, onsemi NCP1117 4·NCV1117 1·MC33269 1, ST LD1117 4, Diodes AZ1117 2·AP2114 2, Microchip MIC39100 2) · 36쌍 = 방향 판정 72개(EXACT 8 · UPGRADE 10 · PARAMETRIC_NEAR 22 · INCOMPATIBLE_BLOCKED 32).
> - 9개 제조사 공식 데이터시트 PDF 직접 대조(문서 ID·revision·sha256·검증일 2026-12-31): 핀아웃·탭(반전 1 IN/2 GND/3 OUT 포함)·정격 입력/출력·드롭아웃(일치 전류 조건)·Iq·정밀도·MLCC/ESR 안정성·RθJA/RθJC·AEC-Q100(AEC-Q100 NCV1117)·NRND(AZ1117).
> - 함정: 핀 반전(AP2114HA·MIC39100)=PINOUT_MISMATCH · 고정 vs 가변=OUTPUT_TYPE_MISMATCH · 3.3 V vs 5.0 V/1.2 V=VOUT_MISMATCH · AEC-Q100 상실=AEC_Q100_MISSING · MLCC/ESR=CERAMIC_STABILITY · NRND 후보=LIFECYCLE_RISK.
> - MCP 3툴 `family: "auto" | "opamp_soic8_dual" | "mosfet_soic8" | "ldo_sot223"`(하위호환), `matched_dropout_current_a`·`rejected_traps` 반환, 3패밀리 혼합 쌍은 `CROSS_FAMILY_MISMATCH`로 차단.
> - 24 MPN 페이지 + 비교 36페이지(사이트맵 큐레이션 16쌍) + `.md` 미러, sitemap 656 → 697 URL, 테스트 181건.
> - 내부 링크 보강(GSC 미색인 대책): `/`(홈)·`/en/about`·`/en/guides`·`/en/semi`·MOSFET/LDO 허브에 interlink 블록 추가.
>
> **SOIC-8 MOSFET 핀투핀 대체 엔진 v0.15.0 — /en/semi/mosfet 허브 + 26 MPN·40쌍(80 방향 판정) (2026-12-28)**:
> - 허브 `/en/semi/mosfet` (+ `.md`) · MOSFET 26종(단일 N 9 · 단일 P 6 · 듀얼 N 5 · 듀얼 P 3 · 컴플리멘터리 N+P 3) · 쌍 40개 = 방향 판정 80개(EXACT 0 · UPGRADE 2 · PARAMETRIC_NEAR 31 · INCOMPATIBLE_BLOCKED 47).
> - 26개 제조사 공식 데이터시트 PDF 직접 대조(Vishay·Infineon/IR·onsemi·AOS·Diodes, document ID·revision·sha256·검증일 기록): 패키지(JEDEC MS-012, exposed pad 없음)·핀배열·VDS·VGS max·ID·Rds(on) @VGS·VGS(th)·Qg·Ciss·RthJA·바디다이오드.
> - MCP 3툴에 `family: "auto" | "opamp_soic8_dual" | "mosfet_soic8"` 파라미터 추가(하위호환), `diff_warnings`·`matched_vgs_v`·`rejected_traps` 반환, op-amp↔MOSFET 혼합 쌍은 `CROSS_FAMILY_MISMATCH`로 차단.
> - 26 MPN 페이지 + 비교 40페이지(사이트맵 큐레이션 16쌍) + `.md` 미러, sitemap 613 → 656 URL, 테스트 175건.
> **AI 유입·애드센스 장문 콘텐츠 v0.14.0 — 기기 호환성 함정 가이드 3종 + 국가·항공사별 기내 반입 비교표 (2026-12-28, v0.14.0)**:
> - **신규 영문 롱테일 가이드 4종 (총 12편)** — ① `/en/guides/iphone-prores-4k120-external-ssd-cable`: Apple ProRes 외장 SSD 요구사항(4K@60 fps 220 MB/s · 4K@120 fps 440 MB/s · 최대 전력 4.5 W · exFAT · 10 Gbps USB 3 케이블)과 **480 Mbps USB 2.0 함정**(측정 케이블 30종 중 4종이 USB 2.0급, 20종이 10 Gbps+; 100 W·E-Marker 케이블도 데이터는 480 Mbps), iPhone 15/16/17/18 Pro 모델별 4K@120 fps 지원 표. ② `/en/guides/steam-deck-rog-ally-dock-pd-passthrough`: Steam Deck 45 W / ROG Ally 65 W(20 V × 3.25 A)·30 W Turbo 조건(직결은 원래 65 W 어댑터, 독 경유 시 ASUS 권장 100 W+), PD 패스스루 허브 16/31(전부 100 W 표기, 패스스루 실와트 0/31 표기=미검증), 4K@120 Hz 허브 1/31. ③ `/en/guides/macbook-clamshell-dual-4k60-mst-displaylink`: 클램쉘(덮개 닫힘) 듀얼 모니터 조건과 칩별 외부 디스플레이 표(M3 Air·14" Pro만 덮개 닫아 2대; M4/M5 Air·M4/M4 Pro는 열어도 2대), **macOS는 DisplayPort MST로 확장 불가 → 미러링**, Thunderbolt/USB4 독·직결 2케이블·DisplayLink 드라이버 비교, Dual 4K@60 Hz 허브 3/31. ④ `/en/guides/airline-power-bank-rules-by-country-airline`: **국가·항공사별 보조배터리·전자기기 기내 반입 비교표** — 한국(MOLIT·대한항공/아시아나/제주), 중국(CAAC·CCC 3C 마크·GB 47372-2026 초안), 일본(JAL·ANA), 미국(FAA/TSA), 유럽·영국(Lufthansa Group·BA·Air France·Ryanair·easyJet) + Emirates 등 16개 항목, 2025~2027 타임라인, 전자기기 반입표, 단락 방지·보관 규정, 측정 보조배터리 16종(전부 ≤ 100 Wh). `.md` 미러·FAQPage/TechArticle/BreadcrumbList/ItemList JSON-LD·AdSense·AliExpress 글로벌 CTA 전부 포함.
> - **상호 링크·데이터** — 기내 반입 계산기(`/en/tools/airline-battery-wh`)·중국 CCC 체커·기존 100 Wh 가이드에서 새 국가별 가이드로 링크, 기존 듀얼 4K 독 가이드에서 클램쉘 가이드로 링크. `ssot.py` 항공사 표를 16개 항목(국가·위탁 규정·보관·단락 방지 포함)으로 확장하고 `POWERBANK_COUNTRY_RULES` 6행·`POWERBANK_ELECTRONICS_RULES` 6행·`POWERBANK_RULES_TIMELINE` 9행 추가(관측 2026-12-28). sitemap **613 URL**, 테스트 **171/171**.
>
> **G-38 P1/P2 다듬기 + Glama 재검증 (2026-12-28, v0.13.3)**:
> - **영문 97페이지 ` | AI Mall` 접미사 제거** — 홈(`/`)과 `/en/about`만 브랜드를 남기고, 나머지 97개 영문 `<title>`에서 10자를 걷어내 60자 안에서 핵심 키워드를 복원했습니다 (`Pin-Compatible`, `Pin-to-Pin Replacement Verdict`, `40/80/120 Gbps, 240 W`, `100 Wh / 160 Wh rules`, `DisplayPort MST`, `PD passthrough` 등). 홈은 `AI Mall — USB-C PD, 4K@60 Hz & 100 Wh Verification Engine`(57자).
> - **표기 규약 통일** — 영문 사람용 HTML·시나리오·가이드·MCP 영문 문구의 `4K60`·`4K 60 Hz`를 `4K@60 Hz`로 통일하고, Title Case였던 가이드 H1 5편을 Sentence case로 정리했습니다. 가이드 인덱스의 "Three long-tail buying guides"·상품 수 표기도 8편·252종 기준으로 갱신.
> - **`/en/semi` 100쌍 비교 페이지 내부 링크 보강 (P2)** — `/en/semi` 인덱스에 **All 100 comparison pages** 디렉터리를 추가(대표 22쌍 + 나머지 78쌍, HTML·`.md` 모두)하고, 비교 페이지의 Related comparisons도 curated 우선 최대 8개(전체 쌍 공유 기준)로 확장. sitemap은 curated 22쌍 유지(609 URL).
> - **`stdio_server.py`·`Dockerfile` 보강** — stdio는 실제 stdout 핸들을 먼저 잡고 `sys.stdout=sys.stderr`로 돌려 **stdout에는 JSON-RPC 2.0 한 줄 메시지만** 내보내며 로그는 `[ai-mall stdio] …` stderr로만 출력(`python3 -S`로도 동작 = stdlib 전용, `requirements-stdio.txt`). `Dockerfile`은 비루트 `appuser`(uid 10001)·exec-form `CMD ["/app/docker-entrypoint.sh"]`(스크립트가 `exec uvicorn server:app --port ${PORT:-8000}` / `MCP_TRANSPORT=stdio`면 `exec python stdio_server.py`) — Render HTTP 배포 호환 유지.
> - 테스트 **165/165** (G-38 게이트: 접미사 제거·4K@60 Hz 표기·가이드 H1 Sentence case·100쌍 링크·stdio stdout/stderr 분리·Dockerfile 비루트/exec CMD).
>
> **Glama 검색 노출(Dockerfile·stdio) + 영문 title 60자 (2026-12-28, v0.13.2)**:
> - **Glama 소유권·검색 노출** — `glama.json`(maintainers `kyh0947-cpu`, schema `https://glama.ai/mcp/schemas/server.json`) 추가, 저장소 `Dockerfile` 을 HTTP(Render 기본 `uvicorn server:app`) + `MCP_TRANSPORT=stdio` 이중 모드로 갱신, `.dockerignore` 정리. 새 **`stdio_server.py`** 는 `POST /mcp` 와 같은 `handle_jsonrpc` 로 14개 툴을 newline-delimited JSON-RPC 2.0(`initialize`·`tools/list`·`tools/call`)으로 제공 — Glama 샌드박스가 `mcp-proxy -- .venv/bin/python stdio_server.py` 로 introspect 한다. Glama admin 빌드 스펙·로컬 확인법은 [`GLAMA.md`](GLAMA.md).
> - **G-37 잔여 P1: 영문 `<title>` 전면 60자 이내** — `/`·`/en/*` 99개 페이지 전부(홈 53자, `/en/semi` 58자, 부품 `{MPN} Replacement — SOIC-8 Dual Op-Amp | AI Mall` 55자 이내, 비교 `{A} vs {B} — Pin-to-Pin Verdict | AI Mall` ≤59자, 가이드 8종·인덱스, 시나리오 5종, 툴 9종, `/en/solve`·`/en/about`). `tests/test_mvp.py` 에 **영문 페이지 title ≤ 60자 + og:title 일치 게이트**·stdio 핸드셰이크·Glama 파일 테스트 추가. sitemap 609 URL, 테스트 **160/160**.
>
> **G-36 P0/P1 품질·전환율 다듬기 (2026-12-28, v0.13.1)**:
> - **`/en/semi` P0** — Bench-test 박스는 벤치 관련 AliExpress 링크만 유지(벤치 전용 키 `soic8-test-clip`·`sop8-dip8-adapter`·`breadboard` 등록 시 자동 표시, 미등록 동안 일반 키트 2종 `usb-c-100w-cable`·`gan-65w-charger`만), **"We do not sell ICs" 고지**, **Trust Strip**(데이터시트 검증·지표별 근거·advisory·no prices/stock·90일 신선도 5신호), **advisory 카드**, `null_reason` 값 옆 표시 + "Not listed (null) values" 블록, 인덱스/부품/비교 **title·H1·meta 템플릿** 재작성, FAQ 추가(교체 방향, ROHM SOP8 vs SOP-J8, price_stock·We do not sell ICs, null).
> - **신규 가이드 5종** — title/H1/meta 정제, 공통 **KR Market Spec Benchmark** 라벨(표·요약·.md), 없는 AliExpress 키워드는 대체 링크로 폴백하지 않음(TB5 가이드 행 버튼 제거·CTA 문구 정직화), 모니터·미니PC 가이드는 **동반품(companion) CTA**.
> - **MCP·디렉토리** — 14개 툴 설명에서 공통 포지셔닝 접두사 제거(각 설명은 "Call this when …" 트리거로 시작), `verify_replacement`(방향성 있는 예/아니오 판정)와 `explain_replacement_differences`(지표별 설명) 경계 명확화, **`llms.txt` 슬림 인덱스(10–15 KB)**·커머스/반도체 정책 분리(상세 목록은 `llms-full.txt`·`index.md`로 이동), `.well-known/mcp.json` `policies` 블록·`server.json` 문구 갱신. sitemap **609 URL**, 테스트 157/157.
>
> **반도체 핀투핀 대체 엔진 `/en/semi` + G-35 가이드 고도화 + 영문 롱테일 5종 (2026-12-28, v0.13.0)**:
> - **반도체 `/en/semi` 서브경로 통합** — SOIC-8 듀얼 연산증폭기 **50 MPN · 후보 100쌍(=방향별 200판정) · 제조사 데이터시트 34종**(2026-12-28 확인)을 `semi_pin2pin/` 패키지(`schema.py`·`verdict.py`·`loading.py`·`tools_api.py`) + `data/semi/`로 통합. `/en/semi` 인덱스(빠른 비교기·MPN 필터), `/en/semi/{mpn}` 부품 페이지(후보 순위·4등급 판정·차이·데이터시트 근거표·provenance), `/en/semi/compare/{a}-vs-{b}` 대표 쌍 22쌍 비교(양방향) + 각 `.md` 미러. 등급 분포(방향별): EXACT_DROP_IN_CANDIDATE 8 · UPGRADE_CANDIDATE 39 · PARAMETRIC_NEAR_CHECK_REQUIRED 79 · INCOMPATIBLE_BLOCKED 74. 모든 레코드 `price_stock: "not_provided"`, 모든 판정 `advisory_only: true` + 표준 면책, 90일 stale 동적 판정. 모든 HTML에 AdSense + 하단 **Bench-test** AliExpress Associate 박스(기존 `ai_mall` 키워드 링크) + 영문 대가성 고지. **MCP 툴 3종 추가**: `find_pin_compatible_alternatives` · `verify_replacement` · `explain_replacement_differences` (별칭 `semi_find_pin_compatible` · `semi_diff_two_parts`).
> - **G-35 기존 가이드 3종 개선** — 240 W 케이블: **30초 판정 매트릭스** · **Negative Proof** · 시나리오 3픽 · 체커 프리필 딥링크. 듀얼 4K 독: **macOS vs Windows 분기 배너** 최상단 · 전원 체인 CTA(프리필 체커). GaN 충전기: **박스 와트 함정표 최상단**(PD share of box) · PD W 환산 · 프리필 딥링크.
> - **신규 영문 롱테일 가이드 5종** — `/en/guides/100wh-airline-power-bank-rules-2027`(100 Wh 항공 규정·2027 IATA DGR 68·측정 보조배터리 16종) · `/en/guides/thunderbolt-5-vs-usb4-cable-speed`(TB5/USB4 2.0/USB4·80/120 Gbps·측정 케이블 30종) · `/en/guides/barebone-mini-pc-traps`(베어본 18/23·FreeDOS 19/23) · `/en/guides/4k-usb-c-pd-monitor-for-laptop`(4K 12종 중 USB-C 6·PD 표기 4종: 15/65/65/90 W) · `/en/guides/samsung-45w-pps-charger-guide`(PPS 26/28·45 W+ 23·5 A vs 3 A 케이블).
> - **디렉토리·MCP 메타 영문 정제** — 제목 `AI Mall — USB-C PD 3.1, Dual 4K Dock, GaN Trap & 100 Wh Verification MCP`, 설명·툴 설명 트리거 우선(“Call this when …”), llms.txt 라우팅. sitemap **609 URL**, 테스트 154/154.
>
> **Week 3 English long-tail buying guides + 제휴 subId (2026-12-28, v0.12.0)**: 영문 구매 가이드 **3종 + 인덱스** `/en/guides/best-240w-usb-c-cable-epr-vs-100w`(240 W vs 100 W 케이블·PD 3.1 EPR 티어·E-Marker·40/80/120 Gbps 데이터 등급, 측정 240 W 케이블 19종)·`/en/guides/dual-4k-60hz-usb-c-dock-for-laptop`(듀얼 4K@60 Hz 독·25.1 Gbps 대역폭·macOS MST 한계·Dual 4K@60 Hz 표기 허브 3/31·PD 100 W 입력 16/31)·`/en/guides/multi-port-gan-charger-140w-300w-guide`(140~500 W 멀티포트 GaN 충전기: 박스 출력 vs 표기 PD 출력, PD 140 W+ 9/28, ₩/PD W), `/en/guides` 인덱스, `.md` 미러, sitemap 531 URL, llms.txt·index.md·홈 링크, TechArticle+FAQPage+BreadcrumbList+ItemList JSON-LD. **쿠팡파트너스 리다이렉트에 `subId=aimall`**을 덧붙여(AI 몰 vs K-SpecHub 구분, `COUPANG_SUBID` 환경변수, 빈 값이면 끔) — `link.coupang.com/a/...` 간편 링크는 원본 그대로 두고 query만 추가하며 정상 해석됨을 실측(2026-12-28). AliExpress 글로벌 매핑은 72종 신규 상품의 **표기 PD 출력** 기준으로 보정.
>
> **핵심 니치 상품 대폭 확장 (2026-12-27, v0.11.0)**: 실측 카탈로그 180종 → **252종 (+72종)**. 컴퓨존 공개 판매 페이지에서 관측한 값만 추가 — 고출력 GaN 충전기(100W·140W·240W PD 3.1/PPS, 최대 500W 6포트), 기내 반입 가능 보조배터리(10,000~27,000mAh · ≤100Wh · 45~240W), USB-C 케이블(240W E-Marker · USB4/TB4 40Gbps · USB4 2.0/TB5 80~120Gbps), USB-C 허브·듀얼 4K@60Hz 독(PD 100W 패스스루 표기 모델), 4K USB-C 모니터·미니PC·노트북 보강. 신규 72종 영문명/칩 `PRODUCT_EN` 반영, 한국 브랜드 13종 영문 표기 추가, 파서 보정('8K 240W'를 주사율로 오인하던 문제·HDMI 포트 수·A타입 포트 수). 0원 모드 유지, `.github/workflows/*` 무수정.
>
> **AliExpress Associate 글로벌 제휴 연동 (2026-12-27, v0.10.0)**: AliExpress Portals 승인(Tracking ID `ai_mall`)으로 글로벌 제휴 링크 10종(USB-C 240W/100W E-Marker 케이블, GaN 140W/100W/65W 충전기, 삼성 45W PPS 충전기, 100W 보조배터리(100Wh 미만), USB-C 4K60 허브·영상 케이블·HDMI 어댑터) + 카테고리 4종을 `data/affiliate_links.json` `global` 섹션에 등록. 새 클릭 로거 **`/go/ali/{key}`**·**`/go/p/{url_id}?region=global`**·`/go/c/{category}?region=global` → `s.click.aliexpress.com` 302. 영문 HTML(`/`, `/en/chain/…`, `/en/tools/…`, `/en/solve`, `/en/about`)은 **AliExpress가 메인 구매 CTA**와 영문 대가성 고지(`As an AliExpress Associate, we earn from qualifying purchases.`), 한국어 구매 영역(`/ko`, `/chain`, `/for`, `/p`, `/verify`, `/recommend`, `/tools/charging`)은 **쿠팡 메인 유지 + AliExpress 보조 버튼 1~2개**. 기존 쿠팡 링크 39개 상품·13개 카테고리 100% 보존. Tests 142/142.
>
> **Week 2 English long-tail 4 tools (2026-12-27, v0.9.0)**: `/en/tools/macbook-hub-power-loss` (MacBook USB-C hub power loss & PD passthrough: zero-loss ceiling = min(charger W, hub PD input W), hub reserve unverified unless entered) · `/en/tools/usbc-no-display-troubleshooter` (USB-C monitor no-signal: laptop USB-C port, monitor USB-C input, cable video rating, hub HDMI max video, DisplayPort MST, 8-step checklist) · `/en/tools/powerbank-ccc-china-flight-checker` (power bank CCC/3C mark & China flight checker: CAAC rule from 2025-06-28, SAMR CCC from 2024-08-01, recalled batches, 100 Wh / 160 Wh, 2027 IATA DGR 68; CCC status unknown when not printed) · `/en/tools/samsung-45w-pps-checker` (Samsung 45 W / 25 W Super Fast Charging: PPS flag, output tier, 5 A vs 3 A cable, multi-port PPS allocation) — each with `.md` mirror, hreflang en/x-default, WebApplication + FAQPage + BreadcrumbList JSON-LD, AdSense on HTML only, sitemap.xml (455 URLs) and llms.txt entries. Tests 137/137.
>
> **Week 1 SSOT + English long-tail 4 tools (2026-12-27, v0.8.0)**: new `ssot.py` is the single source of truth for rule numbers and unit text (airline 100 Wh / 160 Wh thresholds and the 27,027 mAh / 43,243 mAh limits, PD 3.1 EPR tiers 28 V / 36 V / 48 V × 5 A = 140 W / 180 W / 240 W, E-Marker rule above 3 A / 60 W, 4K@60 Hz ≈ 12.5 Gbps, DP 1.4 HBR3 25.92 Gbps); KO and EN pages are derived from it and a test gate checks KO/EN numeric parity (0 mismatches). New/expanded English tools: `/en/tools/airline-battery-wh` (multi-device Wh sum, airline comparison table observed 2026-12-27, 1 Jan 2027 IATA DGR 68 change: power banks over 100 Wh forbidden), `/en/tools/usbc-epr-cable-checker` (PD 3.1 EPR 240 W / 140 W & cable E-Marker checker over 16 measured cables), `/en/tools/gan-power-sharing-calculator` (multi-port budget calculator; per-port split stays unverified), `/en/tools/macbook-dual-4k60-dock-checker` (macOS DisplayPort MST limit, link bandwidth, hub/cable/PD ratings over 17 measured hubs) — each with `.md` mirror, hreflang en/x-default, WebApplication + FAQPage + BreadcrumbList JSON-LD, AdSense on HTML only, sitemap.xml and llms.txt entries. Tests 131/131.
>
> Day 6 English-First 글로벌 전환(2026-12-27, v0.6.0): **홈 `/` English-First**(한국어 홈은 `/ko`), 영문 페이지 신설 `/en/chain/{slug}`(시나리오 5종)·`/en/tools/airline-battery-wh`(100Wh 계산기)·`/en/solve`(USB-C PD 충전 호환성 솔버)·`/en/about` + 각 `.md` 미러, 모든 영문 페이지 `lang="en"`·hreflang(en/ko/x-default)·영문 FAQPage/WebApplication/TechArticle JSON-LD·sitemap 반영. `llms.txt`·`llms-full.txt`·`/.well-known/mcp.json`·MCP 툴 설명·`/index.md`를 **Compatibility, Option-Trap & Wh Verification Engine** 포지셔닝으로 English-First 재구성, 단위(W·V·A·Wh·mAh·Gbps·Mbps·Hz·kg)와 `null_reason`·`observed_at` 규약 명시, `robots.txt`에 GPTBot·OAI-SearchBot·ChatGPT-User·ClaudeBot·anthropic-ai·PerplexityBot·Google-Extended·Applebot-Extended·Bingbot 명시 허용, `/about`·`/en/about`·README에 Glama 백링크, `scripts/metrics_snapshot.py` 델타를 누적(cumulative) 기준으로 보정. 기존 한국어 URL(`/p`·`/for`·`/vs`·`/chain`·`/guides`·`/go`) 100% 보존.
>
> 3자 논의(`소통.md` P-23, G-17, M-24~37, G-18, G-19) 반영. 설계 배경·알고리즘·리스크는 [`DESIGN.md`](DESIGN.md) 참고.
> 3차 고도화(2026-12-26, v0.3.0): **IndexNow 키 파일 서빙(`/{key}.txt`)·`scripts/indexnow_ping.py`**, **호환 조합 체인 `/chain`·`/chain/{slug}` 40개**(번들 계산기·Negative Proof·Sticky Decision Bar·손실회피 카피), MCP 툴 **`list_chains`**(11번째), `/chain.md`·`/chain/{slug}.md` 미러.
> Day 2·3 전환 코드(2026-12-27, v0.4.0): **`/go/p/{url_id}`·`/go/c/{category}` 클릭 로거 & 302 리다이렉트**(개별 상품 링크가 등록되면 자동 직행, 없으면 카테고리 링크; `logs/requests.jsonl`·`/data/stats.json` `affiliate_clicks` 집계), **Sticky CTA + 공정위 대가성 고지 배지**(`/p/...`·`/compare`·`/vs/...`·`/for/...`·`/chain/...`), **MCP 응답에 `/go/...` 구매 확인 링크 + `evidence` 비교·근거 페이지 URL**, `.well-known/mcp.json` keywords·capabilities 보강, `registry_manifest/server.json`.
> Day 4 검색·유입 최적화(2026-12-27, v0.4.0): **`/llms.txt`·`/llms-full.txt`·`/index.md`에 등록 제휴 링크 현황(개별 상품 39개 + 카테고리 13개)과 v0.4.0 변경 내역 반영**, head 메타 태그 보강(`og:locale`·`twitter:title/description`·`theme-color`·`sitemap`·`llms.txt` alternate), **`/for`·`/vs`·`/chain` 상호 내부 링크**(`/for` → 부품 1:1 비교 `/vs`, `/vs` → 이 상품이 포함된 체인 `/chain`, `/chain` → 부품 1:1 비교 `/vs`, 3개 인덱스 상호 링크, HTML·`.md` 미러 모두), `registry_manifest/` 설치 스니펫(Claude Desktop · Cursor).
> Day 5 Top5 시나리오 롱테일(2026-12-27, v0.5.0): **시나리오 세팅 5종 `/chain/{slug}` 신설** — `macbook-air-m5-4k60-one-cable`(맥북 에어 4K 60Hz 원케이블)·`macbook-galaxy-s25-100w-travel`(맥북+갤럭시 S25 100W 출장·여행 1충전기)·`2-5g-internet-wifi7-cat6a-chain`(2.5G 인터넷+Wi-Fi 7 공유기+Cat6a 기준)·`flight-100wh-laptop-powerbank`(기내반입 100Wh 노트북 보조배터리)·`galaxy-tab-s11-dex-4k-hub`(갤럭시탭 S11 DeX 4K 허브·케이블). 각 페이지에 한 줄 결론·구성품 실총액·판정 근거·Negative Proof·손실회피·상황별 대안·카탈로그에 없는 품목 규격 기준·Sticky Decision Bar·`/go/p/{url_id}` 구매 링크·`.md` 미러. `sitemap.xml`·`llms.txt`·`index.md`·`/chain` 목록·MCP `list_chains`(`scenarios` 필드·시나리오 slug 상세)에 반영. **통계 리셋 완화**: `data/stats_seed.json`(누적 시드) + `/data/stats.json`·`/stats`의 '이번 배포 세션' vs '누적 기준' 구분, `scripts/metrics_snapshot.py`(일일 스냅샷·`--update-seed`), `scripts/freshness_check.py`(관측 시각 경과 14일 초과 상품 재검증 입력).

### `/go` 클릭 로거 & 리다이렉트
- `GET /go/p/{url_id}` — 상품의 실제 제휴 목적지(등록된 개별 `items` 링크 우선, 없으면 해당 카테고리 링크, 충전기 안 보조배터리는 `powerbank` 링크)로 **302**. 등록 링크가 없으면 임의 URL 없이 상품 페이지로 보낸다.
- `GET /go/c/{category}` — 등록된 13개 카테고리 링크(`charger`·`powerbank`·`cable`·`hub`·`laptop` 등)로 302. `GET /go/{category}` 짧은 형식도 허용.
- 클릭은 `logs/requests.jsonl`에 `type: affiliate_click` 이벤트로 적재되고 `/data/stats.json`·`/stats`의 `affiliate_clicks`(대상·범위·카테고리·유입원 `src`·에이전트 분류·날짜별)에 집계된다. IP·User-Agent 원문은 저장하지 않는다.

## Glama MCP server listing

[![kyh0947-cpu/ai-mall-mvp MCP server](https://glama.ai/mcp/servers/kyh0947-cpu/ai-mall-mvp/badges/score.svg)](https://glama.ai/mcp/servers/kyh0947-cpu/ai-mall-mvp)

This server is listed on Glama: [kyh0947-cpu/ai-mall-mvp on Glama](https://glama.ai/mcp/servers/kyh0947-cpu/ai-mall-mvp). From the listing you can:

- browse the server's tools and check its quality score
- test the server online using [MCP Inspector](https://glama.ai/mcp/inspector)

Hosted endpoint: `POST https://ai-mall-mvp.onrender.com/mcp` (no auth, read-only) — or run it yourself with the stdio entry point / Docker (see [빠른 시작](#빠른-시작)).

## 주요 기능

### 판단·검증 엔진 (MCP 툴 14개)
| 툴 | 하는 일 |
|---|---|
| `recommend_by_constraints` | 예산·용도·무게·RAM·OS 포함·단자 등 하드 제약 → 통과/탈락 사유, **옵션 충족 실총액 재계산**, 용도별 점수 breakdown |
| `verify_option_trap` | 프리도스(OS 옵션 가격)·베어본·SSD 추가/교체·기본가보다 싼 옵션·조건부 혜택가·배송비·숨김 가격까지 검증, 요건 충족 최저 옵션 총액 계산 |
| `check_compatibility` | 노트북×모니터(공통 단자·USB-C PD 출력·고주사율), 노트북×충전기(PD W), 헤드셋·키보드·마우스 연결, 공유기(회선·LAN 포트) |
| `compare_products` | 같은 카테고리 2~5개 정규 스펙·가격 비교표 + 더 나은 값 + 용도별 점수 |
| `search_products` | 키워드·카테고리·브랜드·가격·플래그 검색 (`/data/products.json` 전체 카탈로그 포함) |
| `solve_charging_compatibility` | 기기 프로파일 15종 × 충전기 실측 스펙: PD 출력·PPS·포트·100W+ 5A 케이블·보조배터리 Wh. **실측 USB-C 케이블·허브·보조배터리를 `related_products`·`related_links`로 연결**. 포트 분배표는 없으면 `unknown`(추정 금지) |
| `optimize_gear_bundle` | 기기·예산 → 충전 번들 3안(최저가 충족 / 추천 균형 / 최고 출력) + 탈락 사유 + **`cable_suggestions`(요구 출력 이상 실측 케이블)**
| `check_airline_powerbank` | Wh = mAh ÷ 1000 × V, 100/160Wh 기내 반입 기준 판정 |
| `get_purchase_links` | **등록된** 쿠팡파트너스 링크(`https://link.coupang.com/...`만)로 302하는 **`/go/p/{url_id}` 클릭 로거 링크** + 판매처 출처 URL + 공정위 고지 + `evidence`(상품·비교 페이지 URL). 미등록이면 임의 링크 생성 안 함 |
| `list_categories` | 카테고리·용도·제약조건 목록 |
| `list_chains` | 기기 프로파일별 **호환 조합 체인**(최소 필수·완전체·최고 사양): 구성품 실총액·실측 스펙·호환성 판정·Negative Proof 경고·**부품별 쿠팡 제휴 구매 링크**(공정위 고지 포함). `slug` 를 주면 상세(FAQ 포함) |
| `find_pin_compatible_alternatives` | SOIC-8 듀얼 연산증폭기 50 MPN 핀투핀 대체 후보 — 4등급 판정·위험코드·차이·데이터시트 근거. `advisory_only: true`, `price_stock: not_provided`, 90일 stale 경고 |
| `verify_replacement` | 방향성 판정(`mpn_a` → `mpn_b`): 등급·차이·근거(데이터시트 URL·리비전)·stale 블록 |
| `explain_replacement_differences` | 두 SOIC-8 연산증폭기 차이를 지표별 쉬운 문장으로 설명 + 근거 |

### 사람용 페이지
- `/` 홈, `/c/{category}` 카테고리(필터·정렬), `/p/{category}-{product_no}` 상품(가격·스펙·옵션·함정·호환성)
- `/recommend` 제약조건 추천 계산기, `/compare` 비교표, `/verify` 옵션 함정·총액 검사, `/compatibility` 조합 호환성
- **`/for`·`/for/{device_profile}`** 기기별 최적 충전기·케이블·허브·보조배터리 호환 조합 15종(예상 조합 총액·호환 판정), **`/vs`·`/vs/{id_a}-{id_b}`** 같은 카테고리 인기 상품 1:1 스펙·실총액·함정 비교 147쌍
- **`/chain`·`/chain/{slug}`** 호환 조합 체인 **40개**(essential 14 · complete 13 · premium 13) + **시나리오 세팅 5종**(`/chain/{scenario_slug}`: 4K60 원케이블 · 100W 여행 1충전기 · 2.5G Wi-Fi 7 · 기내반입 100Wh · DeX 4K 허브; `scenarios.py`·`templates/scenario.html`): 번들/조합 계산기(체크박스로 부품별 포함·제외 시 합계 재계산), Negative Proof(미지원·오작동·옵션 함정 경고), Sticky Decision Bar(하단 고정 합계·구매 CTA), 손실회피·실수방지 카피, 부품별 쿠팡 카테고리 제휴 링크(13개 카테고리 등록분), 노트북·태블릿 기기 후보
- `/tools/charging` 충전기 호환성·예산 번들 3안, `/tools/airline-battery-wh` 기내 보조배터리 Wh 계산기
- **English long-tail tools (v0.8.0)**: `/en/tools/airline-battery-wh`(멀티기기 Wh 합산·항공사 비교·2027 IATA DGR 68), `/en/tools/usbc-epr-cable-checker`(PD 3.1 EPR 240 W / 140 W·E-Marker 체커), `/en/tools/gan-power-sharing-calculator`(GaN 멀티포트 전력 분배), `/en/tools/macbook-dual-4k60-dock-checker`(듀얼 4K@60 Hz 독·MST/대역폭 체커) + 각 `.md` 미러
- **English long-tail tools Week 2 (v0.9.0)**: `/en/tools/macbook-hub-power-loss`(맥북 USB-C 허브 전력 손실·PD 패스스루), `/en/tools/usbc-no-display-troubleshooter`(USB-C 모니터 무출력 트러블슈터), `/en/tools/powerbank-ccc-china-flight-checker`(보조배터리 CCC 3C·중국/국제선 기내 반입), `/en/tools/samsung-45w-pps-checker`(삼성 45 W / 25 W 초고속 충전 PPS) + 각 `.md` 미러
- `/guides`·`/guides/{slug}` 가이드 **26편**(각 1,500자 이상 — USB-C 100W/240W 케이블, 허브·도킹, 기내 보조배터리 Wh, 노트북 PD 충전기, GaN 멀티 충전기, 배터리 Wh, 모니터 해상도·주사율, 미니PC 홈서버, 공유기 Wi-Fi 7, 프리도스 윈도우 비용, 썬더볼트·USB4, PPS 등), `/search`, `/about`, `/privacy`, `/stats`
- 광고·제휴: 사람용 HTML에만 AdSense(기본 `ca-pub-4753942266685279`) + 공정위 고지. 쿠팡 배너는 `COUPANG_BANNER_HTML` env가 있을 때만. **`.md`·`llms.txt`·MCP JSON·JSON-LD에는 광고 스크립트/배너 없음.**

### AI 에이전트용 표면
- `GET /llms.txt`, `/llms-full.txt`, `/index.md`, `/catalog.md` — `llms.txt` 에 **등록된 제휴 링크 현황(개별 상품 39개 `url_id` → `/go/p/{url_id}` + 카테고리 13개)** 및 v0.4.0·v0.5.0 업데이트 내역 수록
- `GET /c/{category}.md`, `/p/{category}-{product_no}.md`, `/guides/{slug}.md`, **`/for/{device_profile}.md`, `/vs/{id_a}-{id_b}.md`, `/chain.md`, `/chain/{slug}.md`** — `/for` ↔ `/vs` ↔ `/chain` 상호 링크 포함
- 내부 링크: `/for/{profile}` → 이 조합 부품의 1:1 비교(`/vs/...`)·조합 체인(`/chain/...`), `/vs/{slug}` → 이 상품이 포함된 호환 조합 체인(`/chain/...`), `/chain/{slug}` → 이 조합 부품의 1:1 비교(`/vs/...`), `/for`·`/vs`·`/chain` 인덱스 상호 링크
- head 메타: `description`·`canonical`·`og:type/title/description/url/site_name/locale`·`twitter:card/title/description`·`theme-color`·`sitemap` 링크·`llms.txt` alternate·Markdown 미러 alternate·웹마스터 소유확인 3종
- **`/en/semi`·`/en/semi/{mpn}`·`/en/semi/compare/{a}-vs-{b}` (v0.13.0)** — 반도체 핀투핀 대체 엔진(SOIC-8 듀얼 연산증폭기 50 MPN·100쌍·4등급·데이터시트 근거), 각 `.md` 미러, 빠른 비교기·MPN 필터, 하단 Bench-test AliExpress 박스
- **`GET /.well-known/mcp.json` (서버 카드·툴 14개 스키마)**
- `GET /{indexnow_key}.txt` — IndexNow 소유확인 키 파일(기본 `dc2a1df61f8d15b6aad21091c6f205f8.txt`, `INDEXNOW_KEY` 환경변수로 덮어쓰기 가능)
- **`POST /mcp`** JSON-RPC 2.0 (Streamable HTTP, 무인증·읽기 전용, CORS 허용)
- 행위: `initialize` → `tools/list` → `tools/call` (`content[text]` + `structuredContent` + `isError`), 알림 202, 배치 지원
- Schema.org: 상품 `Product`+`Offer`(+`additionalProperty`), 카테고리 `CollectionPage`+`ItemList`, 가이드 `Article`+`FAQPage`, `/for`·`/vs` `FAQPage`+`ItemList`+`BreadcrumbList`, 도구 `WebApplication`
- `GET /data/products.json`, `/data/products/{url_id}.json`, `/data/stats.json`, `/sitemap.xml`, `/robots.txt`(AI 크롤러 허용), `/ads.txt`, `/health`
- 라이브 배포(M-32): `https://ai-mall-mvp.onrender.com` (`SITE_BASE_URL` env로 canonical·sitemap 반영)

### MCP 연결 — Claude Desktop · Cursor (원격 URL, 설치 없음)

- 엔드포인트: `https://ai-mall-mvp.onrender.com/mcp` (Streamable HTTP · 무인증 · 읽기 전용)
- **Claude Desktop**: Customize > Connectors > + Add > Add custom connector → 이름 `AI Mall`, URL `https://ai-mall-mvp.onrender.com/mcp`. (설정 파일 방식은 `mcp-remote` 브리지 사용 — `registry_manifest/install_snippets.md` 참고)
- **Cursor**: `~/.cursor/mcp.json`(또는 프로젝트 `.cursor/mcp.json`)에 아래 JSON, 또는 1클릭 딥링크(`registry_manifest/cursor_deeplink.txt`):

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

- **Claude Code**: `claude mcp add --transport http ai-mall-mvp https://ai-mall-mvp.onrender.com/mcp`
- **VS Code**: `.vscode/mcp.json` 의 `"servers"` 에 `{"type":"http","url":"https://ai-mall-mvp.onrender.com/mcp"}`
- 자세한 스니펫·첫 데모 호출 3개: [`registry_manifest/install_snippets.md`](registry_manifest/install_snippets.md) · Official MCP Registry 제출용 [`registry_manifest/server.json`](registry_manifest/server.json) (`io.github.kyh0947-cpu/ai-mall-mvp`, v0.5.0)

## 빠른 시작

```bash
cd ai-mall-mvp
pip install -r requirements.txt
python3 -m uvicorn server:app --host 0.0.0.0 --port 8000
# 또는
docker build -t ai-mall-mvp . && docker run -p 8000:8000 ai-mall-mvp
# stdio MCP (Glama 샌드박스·로컬 MCP 클라이언트)
python3 stdio_server.py      # 또는 docker run -i -e MCP_TRANSPORT=stdio ai-mall-mvp
```

- 사람용: http://127.0.0.1:8000/ · 기기별 조합: `/for` · 조합 체인: `/chain` · 1:1 비교: `/vs`
- MCP: `POST http://127.0.0.1:8000/mcp`
- 매니페스트: http://127.0.0.1:8000/.well-known/mcp.json
- 상태: http://127.0.0.1:8000/health

### IndexNow 핑

```bash
python3 scripts/indexnow_ping.py                 # dry-run: 페이로드 생성·검증 (data/indexnow_payload_preview.json)
python3 scripts/indexnow_ping.py --self-test     # 검증기 자체 테스트 9건
python3 scripts/indexnow_ping.py --live --check-key   # 키 파일 서빙 확인 후 Bing·Naver·IndexNow 공용에 제출
python3 scripts/indexnow_ping.py --from-live-sitemap --live   # 배포된 https://ai-mall-mvp.onrender.com/sitemap.xml 의 <loc> 사용
```

- 제출 URL 은 서버 `/sitemap.xml` 과 같은 생성기(`server.sitemap_urls`)에서 만들어집니다(현재 **613개** — sitemap.xml 생성기 `server.sitemap_urls` 기준; `/health`의 `sitemap_urls`와 일치).
- `--include-md` 를 주면 `/p`·`/c`·`/guides`·`/for`·`/vs`·`/chain` 의 `.md` 미러 URL 도 추가됩니다.
- `INDEXNOW_KEY` 환경변수가 있으면 `indexnow.json` 의 key 를 덮어쓰며(서버 `/{key}.txt` 도 같은 값), keyLocation 도 `https://{host}/{key}.txt` 로 맞춥니다.

### MCP 호출 예 (curl)

```bash
curl -s -X POST http://127.0.0.1:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0","id":1,"method":"initialize",
  "params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}
}'

curl -s -X POST http://127.0.0.1:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0","id":2,"method":"tools/call",
  "params":{"name":"recommend_by_constraints","arguments":{
    "category":"laptop","use_case":"office_study","budget_krw":1200000,
    "constraints":{"max_weight_kg":1.5,"min_ram_gb":16,"min_storage_gb":512,"require_os":"windows"}
  }}
}'

curl -s -X POST http://127.0.0.1:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0","id":3,"method":"tools/call",
  "params":{"name":"verify_option_trap","arguments":{"product_id":"laptop-1327342","needs":{"min_ram_gb":32}}}
}'

curl -s -X POST http://127.0.0.1:8000/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc":"2.0","id":4,"method":"tools/call",
  "params":{"name":"solve_charging_compatibility","arguments":{"devices":["macbook-air","galaxy-s"],"charger_id":"charger-1215877"}}
}'
```

상품 식별자는 `aimall:laptop:1327342`(id), `laptop-1327342`(url_id), `1327342`(product_no) 모두 허용합니다.

## 테스트

```bash
python3 -m unittest discover -s tests -v
```

현재 **148개 통합 테스트**(v0.12.0 영문 가이드 3종·쿠팡 subId·AliExpress 매핑 검증 4건 포함): 카탈로그 불변식(실제 출처 URL·수수료 구조·null_reason 커버리지·가격 정합성·옵션 기본 SKU), 파싱 회귀(저장장치 오파싱·명암비 16:1 등), 엔진(추천·옵션 해석·검증·비교·호환성·충전 솔버·번들·Wh·제휴 링크), **케이블 30종·허브 31종(듀얼 4K@60Hz·PD 100W)·고출력 GaN 충전기 28종·보조배터리 16종 실측 확장·추천·관련 상품 연결**, **호환 조합 체인 40개(URL 예산 ≤50·합계 정합성·타입 규칙·HTML 변환 UI·.md 광고 미오염·제휴 링크 13종·MCP `list_chains`)**, **IndexNow 키 파일 서빙·`INDEXNOW_KEY` 덮어쓰기·핑 스크립트 페이로드=sitemap.xml 일치·self-test 9건**, **Day 2·3 전환(`/go` 클릭 로거·302·Sticky CTA·대가성 배지·MCP `/go` 링크·매니페스트)**, **Day 4(`llms.txt`·`llms-full.txt`·`index.md` 39개 개별 링크 수록, head 메타 태그, `/for`·`/vs`·`/chain` 상호 링크)**, 서버 라우트 전부(252 상품 페이지·`/for` 15종·`/vs` 147쌍·`/chain` 40개 포함), JSON-LD, `.md`/`llms.txt` 광고 미오염, MCP 프로토콜·오류·배치·통계.

## 환경변수

| 변수 | 기본값 | 설명 |
|---|---|---|
| `ADSENSE_ENABLED` | `1` | 사람용 HTML AdSense 스크립트 on/off |
| `ADSENSE_CLIENT_ID` | `ca-pub-4753942266685279` | AdSense 게시자 ID(`pub-...`도 자동 변환) |
| `ADSENSE_SLOT_ID` | (빈 값) | 광고 단위 슬롯. 없으면 플레이스홀더 |
| `COUPANG_PARTNERS_ID` | `AF2767320` | 쿠팡파트너스 파트너 ID(표시·메타용) |
| `COUPANG_SUBID` | `aimall` | `/go` 302 리다이렉트 시 등록된 쿠팡 URL 뒤에 붙는 `subId`(리포트에서 AI 몰 vs K-SpecHub 구분). 빈 문자열이면 끔 |
| `COUPANG_BANNER_HTML` | (빈 값) | 등록한 쿠팡 배너 HTML(예: 배너 1072409). 있을 때만 사람용 HTML에 출력 |
| `COUPANG_AFFILIATE_LINKS` | `data/affiliate_links.json` | `{"items":{"aimall:laptop:1327342":"https://link.coupang.com/..."},"categories":{"charger":"https://link.coupang.com/..."}}` |
| `SITE_BASE_URL` | 요청 호스트 | 커스텀 도메인(예: `https://aimall.example.com`) |
| `INDEXNOW_KEY` | `indexnow.json`의 key | IndexNow 키 덮어쓰기(8~128자 `[A-Za-z0-9-]`). 바꾸면 `indexnow.json`·재배포도 함께 |
| `CONTACT_EMAIL` | (빈 값) | About/Privacy 문의 이메일 |
| `PRICE_STALE_DAYS` | `14` | (예약) 가격 신선도 기준 |

`data/affiliate_links.json` 현재 등록(M-31 Muse 4종 + **M-33 Muse 9종**, 2026-12-26 00:32 KST): `charger`→`jLYyWfQqdg`, `powerbank`→`jLYzEEae4a`, `cable`→`jLYAoVvrc4`, `hub`→`jLYA0IKL3A`, `laptop`→`jL2WycoQ8G`, `monitor`→`jL2W74IOAe`, `mini-pc`→`jL2XDRNnOe`, `router`→`jL2Yc0GYlo`, `keyboard`→`jL2YOHV5mC`, `mouse`→`jL2ZkQizls`, `vacuum`→`jL2ZPFQwVg`, `headset`→`jL20nPXjwG`, `tablet`→`jL201Qgf6q`.
`https://link.coupang.com/…` 이외의 URL은 무시됩니다. 등록되지 않은 상품은 판매처 원문 링크만 표시합니다.

## 데이터 수집·갱신

```bash
python3 collector.py                      # 선택 252개 상세 재수집 (data/raw_records.json, data/products.json, data/collection_log.json)
python3 collector.py --only charger       # 카테고리 일부만 (나머지 카테고리 데이터는 유지)
python3 collector.py --only cable hub      # 케이블·허브는 컴퓨존 검색(search_list.php AJAX)으로 목록을 잡아 수집
python3 collector.py --from-cache         # 수집된 raw_records.json 으로 정규화만 다시 (네트워크 불필요)
```

- 선정 목록: `data/selection.json` (카테고리별 product_no)
- 원칙: 판매 페이지에 표기된 스펙만 사용, 미표기 필드는 `null` + `null_reasons`(사유), 원문 내 표기 충돌은 키워드 우선 + `spec_notes`에 기록, 가격은 `price_observed_at`·출처 URL과 함께 저장.
- 가격 계층: 정가 / 판매가(조건 없음) / 혜택가(조건부, 할인 내역·안내 별도) / 배송비 / 실총액 / 숨김 2차 가격(계산 제외·참고 표시).

## 배포 (Render 무료 플랜 · Docker)

저장소에 포함된 `render.yaml`(Blueprint)과 `Dockerfile`로 배포합니다.

1. (운영자 확인 후) GitHub 저장소 `https://github.com/kyh0947-cpu/ai-mall-mvp`에 이 폴더를 푸시:
   ```bash
   git remote add origin https://github.com/kyh0947-cpu/ai-mall-mvp.git
   git push -u origin main
   ```
2. Render → **New + → Blueprint** → 위 저장소 선택 → `render.yaml` 적용. (또는 Docker Web Service로 직접 생성: Build `docker`, Start는 Dockerfile CMD, Health check `/health`)
3. 대시보드에서 `ADSENSE_SLOT_ID`, `COUPANG_BANNER_HTML`, `COUPANG_AFFILIATE_LINKS`, `SITE_BASE_URL`, `CONTACT_EMAIL`을 필요 시 입력.
4. 커스텀 도메인 연결 후 Render **Custom Domain** + `SITE_BASE_URL=https://도메인` 설정(G-16: onrender 서브도메인은 AdSense 승인 불가).
5. AdSense에 새 사이트 추가·검토 요청(소유권 meta·ads.txt는 코드에 이미 포함).

## 폴더 구조

```
ai-mall-mvp/
├─ server.py          FastAPI 앱(라우트·미들웨어·정적 생성)
├─ engine.py          판단·검증·호환성·추천 엔진 (MCP 7툴 구현)
├─ charging.py        충전 호환성 솔버·번들 최적화·기내 Wh 계산기 (G-17 툴 3종)
├─ chains.py          호환 조합 체인 40개(구성품 선택·호환 판정·Negative Proof·손실회피·list_chains 툴)
├─ indexnow.json      IndexNow host·key·key_location·endpoints
├─ scripts/indexnow_ping.py  sitemap.xml 기준 IndexNow 제출 스크립트
├─ mcp_tools.py       MCP 툴 스키마·JSON-RPC 디스패치·llms.txt·매니페스트
├─ render.py          Jinja2 HTML 렌더링 + .md 미러 생성
├─ schema.py          Catalog 로더·가격/스펙 헬퍼·JSON-LD
├─ normalizer.py      컴퓨존 원문 → 정규 상품 레코드(카테고리별 파서 10종)
├─ collector.py       목록·상세 수집·정규화·data/products.json 생성
├─ taxonomy.py        카테고리 12종·스펙 스키마·용도 가중치·제약조건 정의
├─ comparisons.py     /vs 1:1 비교 대표 조합·슬러그 파싱
├─ guides.py          가이드 26편 콘텐츠
├─ stats.py           경로·에이전트·MCP 툴 통계(IP/UA 원문 미저장)
├─ config.py          환경변수·광고/제휴 설정
├─ templates/         base, home, category, product, compare, recommend, verify, compatibility, tool_*, guides, guide, for_index, for_profile, vs_index, vs, chain_index, chain, about, privacy, stats, search, 404
├─ data/              products.json(252), raw_records.json, selection.json, collection_log.json, affiliate_links.json
├─ registry_manifest/  server.json(Official MCP Registry) · install_snippets.md(Claude Desktop·Cursor) · mcp_config.json · cursor_deeplink.txt
├─ tests/test_mvp.py  통합 테스트 93개
├─ stdio_server.py    Glama 샌드박스·로컬용 stdio MCP 진입점(newline-delimited JSON-RPC, 14툴)
├─ glama.json         Glama 소유권(Claim) maintainers
├─ GLAMA.md           Glama admin 빌드 스펙(build steps·CMD)
├─ DESIGN.md · README.md · Dockerfile · .dockerignore · render.yaml · requirements.txt
```

## 알려진 한계

- 케이블·허브는 컴퓨존 검색 결과 상위에서 수동 큐레이션(케이블 16·허브 17)한 품목이며, 판매 페이지에 없는 스펙(전류·E-Marker·PD 패스스루 W·영상 주사율 등)은 `null`/확인 불가로 남깁니다. 일부 허브의 USB-A/USB-C 포트 개수는 총 포트 수 표기만 있어 구분 불가로 null 처리했습니다.
- 기기 충전 프로파일 15종은 제조사 공개 사양·일반 통용 기준의 **참고값**(응답에 `reference_only=true`·안내 문구 포함). 정확한 값은 기기 설명서 확인.
- 멀티 포트 동시 충전 시 포트별 출력 분배표(allocation matrix)는 판매 페이지에 없어 추정하지 않고 `unknown`으로 표시.
- 케이블 정격·E-Marker·허브 전원 방식 등은 판매 페이지 키워드 표기에 의존하므로 표기 누락 제품은 '미표기/확인 불가'로 구분됩니다.
- 가격은 수집 시점(2026-12-25~26) 기준이며 재고·쿠폰은 변동됩니다. 구매 전 판매처 원문 확인이 필요합니다.
- `/stats`는 Render 무료 플랜 재시작·재배포 시 초기화될 수 있습니다.
- 자동 수집 스케줄러(크론)는 아직 없습니다. `collector.py`를 수동·외부 크론으로 실행해야 합니다.
- `/chain` 조합은 **액세서리(충전기·케이블·허브·보조배터리)만의 합계**입니다. 노트북·태블릿·폰 본체 가격은 포함되지 않습니다.
- `/chain` 의 `premium`(최고 사양) 조합은 요구 전력의 2배(최소 100W) 이내 최고 출력 충전기·최고 규격 케이블을 고르는 규칙이라, 일부 기기에서는 과잉 사양일 수 있습니다(각 페이지의 Negative Proof 에 경고를 표시).
