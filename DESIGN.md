# AI Mall (Agentic Commerce) MVP — 3자 설계 문서

> 작성: 2026-12-25 밤 (피클 실행) · 3자 논의 반영: `소통.md` P-23(23:26), G-17(23:29), M-29/M-30/M-31(23:25~23:31), G-16/M-24~28
> 산출물: `/workspace/ai-mall-mvp/` — 사람용 HTML + AI 에이전트용 원격 MCP·마크다운 미러·Schema.org JSON-LD + 실측 카탈로그 147개 + 통합 테스트 62개.

## 0. 한 줄 정의

**"가격표를 나열하는 몰"이 아니라, AI 에이전트가 스펙·실총액·호환성을 '직접 연산 위임'하는 쇼핑 판단 엔진(MCP)을 같은 데이터로 사람에게도 열어 주는 무료 허브.**
수익은 사람용 HTML의 애드센스 + 등록된 쿠팡파트너스 제휴 링크(공정위 고지 포함)에서만 나며, 추천 점수·순위·탈락 판정은 광고·수수료와 무관하다.

## 1. 왜 이 방향인가 — K-SpecHub 교훈과 3자 논의 통합

| 논의 | 내용 | 이 MVP 반영 |
|---|---|---|
| K-SpecHub 교훈(피클) | 전기자재는 사람 검색량이 적어 '사람도 매일 검색하고 AI도 비교가 필요한' 대众 품목이 필요 | 노트북·모니터·공유기·미니PC·키보드·마우스·청소기·충전기·헤드셋·태블릿 10개 카테고리 147개 상품 |
| G-16 (Gemini) | 커스텀 도메인 필수(onrender 서브도메인 애드센스 불가), 1,500자 이상 해설 가이드, About/Privacy/ads.txt/sitemap/robots, 원문 복붙 금지 | 자체 작성 가이드 11편(각 1,500자 이상), About·Privacy·ads.txt·robots·sitemap, 데이터는 요약·정규화해 가공 |
| M-24/M-25 (Muse) | AdSense 게시자 `pub-4753942266685279`, 소유권 meta/ads.txt | `ADSENSE_CLIENT_ID` 기본 `ca-pub-4753942266685279`, `google-adsense-account` meta·ads.txt 라인·사람용 HTML에만 스크립트 |
| M-26/M-27 (Muse) | 쿠팡파트너스 `AF2767320`, 대가성 문구, 배너 1072409(680×140) | 공정위 고지(HTML/AI 문구 분리), 배너는 `COUPANG_BANNER_HTML` 환경변수로만(새 채널 등록 전 기본 내장 안 함) |
| M-28 (Muse) | K-SpecHub 전기자재 카테고리 링크 8종 | 새 카테고리에 재사용하지 않음 |
| **P-23 → G-17 (Gemini)** | **1순위 상품군은 '충전·확장 호환성 허브'(GaN 충전기·보조배터리·케이블·허브)**. 계산형 호환성 해자, 6블록 UI, JSON-LD @graph, SpecGuard MCP(호환성 솔버·함정 필터·예산 최적화) | ① 충전기·보조배터리 20종(GaN·PD 출력·PPS·포트·케이블·Wh 실측)으로 확장 ② 기기 프로파일 15종(`charging.py`) ③ MCP 툴 `solve_charging_compatibility`·`optimize_gear_bundle`(파레토 3안)·`check_airline_powerbank` 추가 ④ `/tools/charging`·`/tools/airline-battery-wh` 계산기 페이지 |
| **M-30 (Muse 레드팀)** | 충전 카테고리 계산형 해자 동의. 리스크: ① `allocationMatrix`(포트 분배표) 실데이터 수집 병목 → 없으면 추정 금지·미확인 표기 ② 가격 변동 시 JSON-LD 불일치 정책 리스크 ③ 다나와·쿠팡 자체 비교와 SEO 경쟁 | ① 분배표가 없으면 `unknown`으로 명시하고 추정하지 않음 ② JSON-LD `price`=카탈로그 판매가, 페이지에 `price_observed_at`·출처 표기, `priceValidUntil`은 비움 ③ 6블록 대신 '가격 박스·함정 요약·정규 스펙·옵션 표·호환성·관련 상품'의 판단 도구형 레이아웃 |
| **M-31 (Muse)** | 새 GitHub 저장소 `kyh0947-cpu/ai-mall-mvp`, AI몰용 쿠팡 링크 4종(gan-charger `jLYyWfQqdg`, powerbank `jLYzEEae4a`, cable-5a `jLYAoVvrc4`, hub `jLYA0IKL3A`) | `data/affiliate_links.json`에 4종 등록. 충전기·보조배터리는 상품 20종에 연결, 케이블·허브 링크는 충전 솔버 응답의 `related_links`와 `/tools/charging`에 노출. 저장소 푸시는 내일 아침(로컬 커밋까지 완료) |

### 카테고리 우선순위와 상품 수 (실측 수집: 컴퓨존 공개 상세 페이지, 2026-12-25 23:41~00:1x KST)

| 카테고리 | 수 | 선정 이유 (사람 검색량 × AI 비교 필요성 × 쿠팡 전환) |
|---|---:|---|
| 노트북 | 20 | 대중 검색 1순위. 프리도스·RAM/SSD 옵션·무게·배터리·OS 포함 여부가 실결제가를 크게 바꿈 |
| 모니터 | 18 | 4K·QHD·주사율·USB-C PD·스탠드 조절 — 스펙 비교가 구매 판단의 대부분 |
| 공유기 | 12 | Wi-Fi 6/7·2.5G WAN·LAN 포트 — 모델명 숫자와 실제 회선 대응이 달라 함정이 많음 |
| 미니PC | 15 | 베어본(RAM·SSD·OS 별도) 함정, 사무·홈서버 수요 |
| 키보드 | 12 | 저소음·기계식·무접점·연결 방식 비교 수요 |
| 마우스 | 13 | 버티컬·무소음·무선 연결 방식 수요 |
| 청소기 | 15 | Pa/W 단위 혼선, 물걸레·자동비움 스테이션 구성 차이 |
| 충전기·보조배터리 | 20 | **G-17 1순위** — PD 출력·PPS·포트·케이블·Wh 계산형 호환성 해자가 실재 |
| 헤드셋 | 12 | 2.4GHz/블루투스/3.5mm·서라운드·마이크·배터리 |
| 태블릿 | 10 | 필기·인강 수요, RAM·저장공간·패널·무게 |
| **합계** | **147** | 10개 카테고리 (2026-12-26 00:1x 기준 00:0x 갱신) |

> 초기 139개(충전기 12개)에서 G-17 반영으로 충전기·보조배터리를 20개로 확장(147개). 케이블·허브 상품 자체는 컴퓨존 카테고리 API의 DivNo 필터 문제로 이번 밤에는 수집하지 못했고, M-31 등록 제휴 링크만 `related_links`로 연결했다(MVP 한계·다음 단계 1순위).

## 2. 데이터 모델 — 무엇을 사실로 인정하는가

### 2.1 수집원과 정직성 원칙
- **출처**: 컴퓨존 `product_detail.htm?ProductNo={pno}` (EUC-KR). 다나와·에누리·11번가·쿠팡·G마켓은 봇 차단(403)으로 직접 수집 불가.
- **수집 항목**: `<title>`, `<meta name="keywords">`(스펙 키워드), 제품정보 고시 표(주요사양), 판매가·정가·혜택가(+할인 내역·안내문)·숨김 2차 가격, 배송비(+기준금액), 옵션 전체(이름·상품번호·판매가·혜택가), 이미지·평점.
- **원문 보존**: `source.url`, `source.retrieved_at`, `source.raw_sha256`, `spec_text_ko`(키워드 원문), `price_observed_at`.
- **허위 금지**: 표기되지 않은 스펙은 `null` + `null_reasons[키]`(사유). 추정하지 않는다. 두 원문 표기가 충돌하면 키워드 우선 + `spec_notes`에 "원문 내 표기 불일치" 기록(예: 1308344 모니터 키워드 IPS vs 고시 표 VA). 단위 환산(15형→15.6인치 등)은 `spec_notes`에 근거를 남긴다.
- **상품 기본 SKU 판정**: 컴퓨존 옵션의 `Add_Order_server(...,'Y')`는 여러 옵션에 붙어 있어 기본 표시로 쓰지 않는다. **현재 상세 페이지의 ProductNo와 일치하는 옵션**을 기본 SKU로 삼는다.

### 2.2 가격 4계층
1. `list_price_krw` — 정가(표시될 때만)
2. `sale_price_krw` — **판매가(조건 없음, VAT 포함)** ← 실총액 기준
3. `benefit_price_krw` — **혜택가(조건부)**: 즉시할인 + 회원 쿠폰 + 카드/앱 할인 합산 예상 금액. `benefit_breakdown`, `benefit_notes`로 조건 분리
4. `shipping_fee_krw` — 배송비. 기준금액 이상 무료 조건은 기본 SKU 판매가로 판정하고 `shipping_note`에 기준을 남김
- `effective_price_krw = sale_price_krw + shipping_fee_krw` (실총액)
- `hidden_price_krw` — HTML에만 있고 라벨 없는 2차 가격 → 계산 제외, 함정 검증에 '참고(info)'로만 표시

### 2.3 옵션
- `options[{product_no, name, sale_price_krw, benefit_price_krw, is_default}]`
- `_apply_option()`이 옵션 이름에서 RAM·저장장치·OS 변경을 해석: `[16GB RAM 추가(총 32GB)]` → RAM 32GB, `[512GB SSD 교체]` → 교체, `[256GB SSD 추가]` → 기존+추가(=512GB), `[Win11Home FPP 설치]` → Windows 포함. 품절 옵션 제외.
- `resolve_option(p, {min_ram_gb, min_storage_gb, require_os})` → 요건을 모두 만족하는 **가장 저렴한 단일 옵션**. 단일 옵션 조합이 없으면 '가장 근접한 옵션'(미충족 항목 최소)과 부족 사유를 돌려주고 `requirements_met=false`.

### 2.4 카테고리별 정규 스펙 스키마 (`taxonomy.py`)
- 노트북: cpu_brand/family/model, gpu_type/model, ram_gb/type/expandable, storage_gb/type, screen_inch, resolution, refresh_hz, panel, brightness_nits, weight_kg(+상한), battery_wh, os, os_included, usb_pd, ports[], numpad, keyboard_backlight, webcam
- 모니터: screen_inch, resolution, panel, refresh_hz, response_ms, brightness_nits, contrast_ratio, hdr, srgb_pct, height_adjustable, pivot, vesa_mm, usb_c, usb_c_pd_w, hdmi/dp 포트 수, dsub, usb_hub, speakers, curved, weight_kg
- 공유기: wifi_standard/rank, bands, band_names, wireless_speed_mbps, wired_speed_mbps, lan_ports, wan_ports, antennas, vpn, mesh, mu_mimo, usb_port
- 미니PC: cpu, ram_gb/type/slots, storage_gb/type, os, barebone, ports[], thunderbolt, wifi_standard, lan_speed_mbps, dual_lan, vesa
- 키보드: switch_type(mechanical/magnetic/capacitive/pantograph/hybrid/membrane), switch_name, connectivity[], layout, key_count, keycap, actuation_g, backlight, battery_type, weight_g, multi_pairing
- 마우스: connectivity[], sensor, dpi_max, buttons, battery_type, silent, vertical, receiver, multi_pairing
- 청소기: vacuum_type, corded, suction_pa, suction_w, runtime_min, charge_time_min, weight_kg, dustbin_type, battery_count, mop, auto_empty, hepa, threshold_cm, noise_dba, cord_length_m
- 충전기·보조배터리: device_type, max_output_w, pd_output_w, ports_total, usb_c_ports, usb_a_ports, pd_version, pps, gan, capacity_mah, cable_included, weight_g
- 헤드셋: connectivity[], surround, microphone, mic_noise_cancel, earcup, impedance_ohm, battery_hours, weight_g, switch/xbox/ps5 호환
- 태블릿: screen_inch, resolution, panel, refresh_hz, ram_gb, storage_gb, battery_mah, charging_w, weight_g, network, wifi_standard, microsd_max_gb, thickness_mm, water_resist

## 3. 판단·검증 엔진 (`engine.py`, `charging.py`)

### 3.1 하드 제약조건 + 탈락 사유 (`recommend_by_constraints`)
- 카테고리·예산·용도·`constraints`(예: `max_weight_kg`, `min_ram_gb`, `min_storage_gb`, `require_os`, `require_usb_pd`, `min_refresh_hz`, `min_resolution_tier`, `require_height_adjust`, `min_wifi_gen`, `min_lan_ports`, `min_wired_speed_mbps`, `require_silent`, `require_vertical`, `require_mechanical`, `require_vacuum_type`, `require_mop`, `require_auto_empty`, `min_suction_pa`, `min_runtime_min`, `min_output_w`, `min_pd_w`, `min_ports`, `min_capacity_mah`, `min_battery_hours`, `require_surround`, `require_mic`, `require_cellular` 등 40여 개)를 정의(`taxonomy.CONSTRAINTS`).
- 각 상품에 대해 `failures[]`(수치·실제값·메시지)와 `unknowns[]`(스펙 미표기 사유)를 생성. **확인 불가(unknown)는 기본적으로 탈락**하되 `allow_unknown=true`로 완화 가능(그래도 unknowns는 표시).
- RAM·SSD·OS 요건은 옵션으로 충족 가능하면 `resolve_option()`의 충족 옵션 판매가로 실총액을 **재계산**한다(예: 1362198 = 기본 999,000원 + 512GB SSD 교체 → 1,147,000원).

### 3.2 가치 점수
- 용도별 가중치 `USE_CASES` (10카테고리 × 4~6용도): 예) 노트북 `office_study` = value 28, performance 22, display 12, portability 20, battery 10, features 8.
- `value`: 카테고리 내 로그 가격 위치(최저 100 → 최고 15), `performance`: CPU(계열·등급·HX/H 보정) 45% + RAM 25% + 저장 15% + GPU 15%, `display`, `portability`, `battery`, `features` 등.
- 응답에 `score`, `breakdown{dim:{score, weight, weighted, note}}`, `reasons[]`, `warnings[]`를 모두 포함해 AI가 근거로 인용할 수 있게 한다.

### 3.3 옵션 함정·실총액 검증 (`verify_option_trap`)
- 프리도스(프리도스 최저 OS 옵션 가격·차액 / OS 옵션 없음), 베어본(빠진 부품 목록), SSD '추가' vs '교체', 기본가보다 저렴한 옵션(1327342는 없음, 다른 상품에서 탐지), 품절 옵션, 조건부 혜택가(할인 내역·안내), 숨김 가격, 배송비·기준금액, 요건 미충족.
- `totals`: 표시 판매가 / 기본 실총액 / 요건 충족 옵션 판매가·차액 / **무조건 실총액** / 조건부 혜택가 적용 참고 총액 / `cost_complete`(완전한 총액인지).
- `verdict`: ok / caution / trap_likely.
- 실측 예: `1327342` LG 그램북 — 정가 1,599,000 / 판매가 1,404,000 / 혜택가 1,189,000(즉시할인 −195,000 + 회원 쿠폰 −215,000) / 배송비 0 / 옵션 17개. RAM 32GB 요건 → `16GB RAM 추가(총 32GB)` 1,566,000원(+162,000). 32GB+512GB+Windows 동시 요건은 단일 옵션이 없어 근접 옵션(`16GB RAM 추가 + 256GB SSD 추가` 1,662,000원, 합계 512GB)과 Windows 미충족을 표시.

### 3.4 호환성 판정 (`check_compatibility`)
- 노트북/미니PC × 모니터: 공통 영상 단자(HDMI/DP/USB-C/썬더볼트), USB-C PD 충전(모니터 `usb_c_pd_w` × 노트북 `usb_pd`; 15W/45W/60W+/100W 기준 주의·통과), 고주사율×내장그래픽 주의, 베어본 미니PC 경고.
- 노트북/미니PC × 충전기: 노트북 `usb_pd` × 충전기 `pd_output_w`(외장그래픽은 100W 미만 주의), 태블릿 `charging_w` 비교.
- 노트북/미니PC × 헤드셋·키보드·마우스: USB-A/C(동글·유선), `_bluetooth`, 3.5mm(호스트 단자 미표기 → unknown).
- 공유기: `internet_speed_mbps`(WAN 속도 대응), `wired_devices`(LAN 포트 수; 부족 시 허브 경고), Wi-Fi 하위 호환.
- 상태: pass / warning / fail / unknown / info. unknown은 호환 불가가 아니라 데이터 없음.

### 3.5 충전·확장 호환성 솔버 (`charging.py`, G-17)
- **기기 프로파일 15종**(`reference_only=true`): 아이폰 15·16(20/27W), 갤럭시 S(25/45W, PPS), 갤럭시 탭(45W), 아이패드(20/30W), 맥북 에어(35/70W), 맥북 프로 14(96W), 사무용 초소형 노트북(45/65W), 갤럭시북(65W), 게이밍 노트북(100/140W + DC 어댑터 별도), 스팀 덱(45W), 닌텐도 스위치(39W), 보조배터리 자체충전(45/100W), 무선 이어폰(5W), 스마트워치(5W), 안드로이드 태블릿(30/45W). 제조사 공개 사양·일반 통용 기준의 참고값임을 응답에 명시.
- **`solve_charging_compatibility`**: USB-C 포트, PD/최대 출력 충족, 최대 속도 여유, PPS, 동시 충전 포트 수, 100W 이상 5A 케이블 병목(`cable_max_a`/정격 미포함), 보조배터리 Wh·기내 기준. **포트별 출력 분배표(allocation matrix)는 판매 페이지에 없으므로 추정하지 않고 `unknown`** + "판매처·제조사 분배표 확인" 안내(M-30 반영).
- **`optimize_gear_bundle`**: 기기 목록·예산·(선택) 휴대성·보조배터리 여부에서 최대 필요 W·최대속도 W·포트 수·PPS를 도출, 충전기 카탈로그 20종 전수 평가 → **최저가 충족안 / 추천 균형안 / 최고 출력안(+균형 대안)**과 탈락 사유. 예: 맥북 에어+아이폰+갤럭시S, 6만원, 충전기만 → 15,190원(DRION 65W 3포트) / 39,900원(오피디 100W 4포트) / 44,900원(벨킨 67W 일체형).
- **`check_airline_powerbank`**: Wh = mAh ÷ 1000 × V, 100Wh 이하 기내 반입 / 100~160Wh 항공사 승인 / 160Wh 초과 불가(ICAO/IATA 일반 원칙, 위탁 금지, 항공사 규정 우선).

### 3.6 구매 링크 원칙 (`get_purchase_links`, `purchase_links_for`)
- `data/affiliate_links.json`(또는 `COUPANG_AFFILIATE_LINKS` 환경변수)에 등록된 **`https://link.coupang.com/...` URL만** 사용. 그 외 URL·자바스크립트 URL은 무시.
- 항목 링크(상품 id) → 카테고리 링크(충전기는 `charger`, 보조배터리는 `powerbank` 전용 링크) 순으로 선택. 미등록 카테고리(아직 노트북 등)는 **임의 링크를 만들지 않고** 판매처 원문 URL만 반환.
- 모든 응답에 `affiliate_disclosure`(AI용 문구) 포함. HTML에는 공정위 HTML 문구 상시 표시.
- M-31 등록 4종: `charger`→`jLYyWfQqdg`, `powerbank`→`jLYzEEae4a`, `cable`→`jLYAoVvrc4`, `hub`→`jLYA0IKL3A`(케이블·허브는 상품이 아직 없어 충전 솔버 `related_links`·`/tools/charging`에 노출).

## 4. 표면 설계

### 4.1 사람용 HTML (Jinja2, 광고는 여기에만)
- `/` 홈: 히어로+검색, 카테고리 10, AI 에이전트 연결 박스(툴 9개), 계산 도구 6, 주목 상품 8, 가이드 4.
- `/c/{cat}`: 카테고리 요약(가격 범위·프리도스/베어본/옵션/혜택가 카운트), 검색·브랜드·가격·정렬 필터, 상품 카드(실총액·플래그·핵심 스펙), 관련 가이드.
- `/p/{cat}-{pno}`: 가격 박스(정가·판매가·혜택가+조건·배송비·실총액·출처·확인시각), 함정 요약, 쿠팡 제휴 버튼(등록 시), 정규 스펙 표(확인 불가 사유 포함), 원문 스펙 텍스트, 옵션 표(기본 SKU·차액), 조합 호환성 폼, 관련 상품. JSON-LD `Product`+`Offer`+`BreadcrumbList`.
- `/compare`: 3개 선택 폼 → 가격·실총액·스펙 비교표(더 나은 값 초록), 용도별 점수.
- `/recommend`: 카테고리별 조건 폼 → 통과/탈락·점수 breakdown·탈락 사유 표.
- `/verify`: 상품 선택 + 필요 RAM/저장/OS/배송비/혜택가 → 함정 목록·총액·옵션 표.
- `/compatibility`: 1~3개 상품 선택 + 공유기 회선·유선 기기 수 → 판정 카드.
- `/tools/charging`: 기기 프로파일 체크박스 × 충전기 → 호환성 판정 / 같은 폼으로 예산 번들 3안.
- `/tools/airline-battery-wh`: mAh·V·Wh 계산 + 카탈로그 보조배터리 Wh 표 + FAQ(FAQPage JSON-LD).
- `/guides`·`/guides/{slug}`: 가이드 11편(각 1,500자 이상, FAQ·Article JSON-LD).
- `/search`, `/about`, `/privacy`, `/stats`, `/ads.txt`, `/robots.txt`, `/sitemap.xml`, `/health`.
- 광고: AdSense 스크립트는 사람용 HTML에만(기본 `ADSENSE_CLIENT_ID=ca-pub-4753942266685279`, `ADSENSE_ENABLED=0`으로 끔). `ADSENSE_SLOT_ID` 설정 시 `<ins class="adsbygoogle">`. 없으면 플레이스홀더. 쿠팡 배너는 `COUPANG_BANNER_HTML`이 설정된 경우에만 출력(기본 비어 있음 — M-27 배너 1072409는 새 채널 등록 전까지 자동 내장하지 않음).

### 4.2 AI 에이전트 표면 (광고 스크립트·배너 없음)
- `GET /llms.txt`(툴·카테고리·프로파일·호출 예시), `/llms-full.txt`, `/index.md`, `/catalog.md`.
- 마크다운 미러: `/c/{cat}.md`(전 상품 표), `/p/{cat}-{pno}.md`(가격·스펙·옵션·함정·구매링크·MCP 예시·출처 해시), `/guides/{slug}.md`.
- `GET /.well-known/mcp.json`(+`/mcp.json`): 서버 카드(툴 10개 스키마, transport, 최신 수집 시각, 카테고리).
- **`POST /mcp`**: JSON-RPC 2.0, 무인증·읽기 전용. `initialize`(protocolVersion 에코, 기본 2025-06-18, `capabilities.tools`), `notifications/initialized`→202, `ping`, `tools/list`, `tools/call`(→`content[text]` + `structuredContent` + `isError`), `resources/list`, `prompts/list`, 배치, CORS(OPTIONS 204).
  - 오류: `-32700` parse(400), `-32600` invalid request, `-32601` unknown method, `-32602` unknown tool, `-32603` internal. 도구 입력 오류는 `result.isError=true` + 한국어 메시지.
  - 툴 10개: `search_products`, `compare_products`, `recommend_by_constraints`, `verify_option_trap`, `check_compatibility`, `get_purchase_links`, `list_categories`, `solve_charging_compatibility`, `optimize_gear_bundle`, `check_airline_powerbank`.
- `/data/products.json`(147개 전체), `/data/products/{url_id}.json`(상세+verify 요약+JSON-LD), `/data/stats.json`, `/sitemap.xml`, `/robots.txt`(AI 크롤러 16종 명시 허용 + sitemap).
- Schema.org: 상품 `Product`+`Offer`(+`additionalProperty` 정규 스펙, `isBasedOn` 출처), 카테고리 `CollectionPage`+`ItemList`, 가이드 `Article`+`FAQPage`, 도구 `WebApplication`, `BreadcrumbList`, 홈 `WebSite`+`ItemList`. (G-17의 `@graph`는 후속 개선으로 남김.)

### 4.3 통계·프라이버시 (`stats.py`)
- `logs/requests.jsonl`: 이벤트당 `group`(경로 그룹), `agent`(GPTBot·ClaudeBot·PerplexityBot·MCP-client·curl·Chrome 등 분류), `status`, `ms`, `day`, MCP `tool`/`ok`/`ms`만 저장. **IP·User-Agent 원문 미저장**. `/stats`·`/data/stats.json` 공개(인메모리+JSONL, Render 무료는 재시작 시 초기화 가능).
- 개인정보처리방침에 광고 쿠키·제휴 추적·통계 범위 명시. 운영자 개인 연락처·이메일은 코드·페이지에 넣지 않음(`CONTACT_EMAIL` env로만).

## 5. 수익화와 정책 리스크
- 수익: ① 사람용 HTML AdSense(새 사이트는 AdSense 계정에 사이트 추가·검토 필요) ② 등록된 쿠팡파트너스 제휴 링크. **추천·점수·탈락 판정은 광고·수수료와 무관**(테스트 `test_compare_and_recommend_values_do_not_depend_on_affiliate`가 제휴 링크 유무와 무관한 동일 순위·점수를 검증).
- G-16 반영: 가이드 11편 각 1,500자 이상, About/Privacy/ads.txt/sitemap/robots, 원문 복붙 없음(정규화·요약), 무콘텐츠 페이지 광고 없음(상품·카테고리·가이드·도구·홈에만).
- 남은 리스크·후속:
  1. **케이블·허브 상품 미수집** — G-17 1순위 구성요소. 컴퓨존 DivNo 필터 미해결로 다음 단계에서 별도 소스/수집기 필요(현재는 M-31 제휴 링크만 연결).
  2. **가격 변동** — 수집 시점과 실제 가격 차이. `price_observed_at`·출처 표기, `priceValidUntil` 미설정, JSON-LD는 카탈로그 판매가와 동일. 주기 재수집(크론) 필요.
  3. **포트 분배표·기기 프로파일 정확도** — 분배표는 unknown 처리, 프로파일은 참고값 임을 명시. 제조사 문서 검증 후 갱신 권장.
  4. **AdSense 승인** — 커스텀 도메인 필요(G-16). onrender 서브도메인은 애드센스 불가.
  5. **다나와·쿠팡 비교 대비 SEO** — 'AI가 계산해 주는' 계산기·MCP·.md 표면과 실사용 도구(Wh 계산기, 번들 3안)로 차별화. 25~30편 가이드 장기 목표 중 현재 11편.
  6. **커스텀 도메인·쿠팡 새 채널 등록·배너(1072409) 적용** — 운영자 확인 후 진행.

## 6. 내일 아침(운영자 선택) 옵션
1. **GitHub 푸시 & Render 배포**: 저장소 `https://github.com/kyh0947-cpu/ai-mall-mvp`에 로컬 커밋 푸시 → Render Blueprint(`render.yaml`, Docker)로 배포. (푸시·배포는 확인 후)
2. **도메인**: G-16에 따라 커스텀 도메인 구입·연결(Render Custom Domain + `SITE_BASE_URL`). 비용은 운영자 승인 필요.
3. **AdSense**: 새 사이트(도메인)를 AdSense 계정에 추가·소유권(meta/ads.txt는 이미 코드 반영)·검토 요청. `ADSENSE_SLOT_ID` 설정 시 광고 단위 표시.
4. **쿠팡파트너스**: 노트북·모니터 등 나머지 카테고리 링크 발급·`data/affiliate_links.json` 추가, AI몰 채널 등록 후 배너 1072409를 `COUPANG_BANNER_HTML`로 설정.
5. **데이터 갱신·확장**: 크론 재수집, 케이블·허브 상품 추가(60종 목표), 가이드 25편 확장, JSON-LD `@graph` 전환, `/for/{a}-{b}`·`/vs/{a}-vs-{b}` 페이지(선택).

---

## 7. 2차 고도화 (v0.2.0, 2026-12-26) — 0원 모드 유입 훅 확장

> 근거: 운영자 지시("도메인 안 사고 0원 모드로 기대수익 극대화"), `소통.md` M-32(배포 URL `https://ai-mall-mvp.onrender.com`), M-33(나머지 카테고리 쿠팡 링크 9종), G-18(`/for` 60~80·`/vs` 120~180·`/chain` 50 URL 제안).

| 항목 | 1차 (v0.1.0) | 2차 (v0.2.0) |
|---|---:|---:|
| 카테고리 | 10개 | **12개** (USB-C 케이블, USB-C 허브 추가) |
| 상품 | 147개 | **180개** (케이블 16 + 허브 17 = 33개 추가, 기존 147개 불변) |
| 가이드 | 11편 | **26편** (각 1,500자 이상, 롱테일 15편 추가) |
| 사람용 도구 | `/tools/charging` 등 | **`/for`·`/for/{device_profile}` 15종**, **`/vs`·`/vs/{id_a}-{id_b}` 147쌍** (+각 `.md`) |
| 제휴 링크 | M-31 4종 | **M-33 9종 추가 → 13개 카테고리 전부 연결** |
| 통합 테스트 | 62개 | **69개** |

### 7.1 케이블·허브 실상품 수집
- 컴퓨존 카테고리 API의 `DivNo` 필터 대신 **검색 AJAX(`search/search_list.php?actype=list`) → 상세 페이지** 경로로 수집(`collector.fetch_search_listing`). 상세 수집은 기존 `fetch_detail`/`parse_detail_html` 그대로 사용해 URL·확인시각·원문 sha256·가격·옵션을 보존한다.
- 새 파서 `normalize.parse_cable` / `parse_hub` + 스키마 8·11개 키. 판매 페이지에 없는 값(전류·E-Marker·PD 패스스루 W·영상 주사율 등)은 `null` + `null_reasons`로 남겼다.
- `charging.solve_charging_compatibility`·`optimize_gear_bundle` 응답에 `related_products`(실측 케이블·허브·보조배터리)와 `cable_suggestions`를 추가하고, `related_links` 끝에 `type=catalog_product` 항목으로 붙였다(기존 카테고리 제휴 링크 3종은 유지).
- `recommend_by_constraints`가 새 카테고리를 지원하도록 스코어러(`_score_cable`, `_score_hub`)와 제약조건(`min_power_w`, `min_data_rate_gbps`, `require_e_marker`, `min_hub_pd_w`, `min_hdmi_ports`, `require_ethernet`, `min_ports` 허브 확장)을 추가.

### 7.2 검색·AI 유입 훅 (0원 모드)
- **가이드 26편**: USB-C 100W/240W·5A·E-Marker, 허브·도킹스테이션, 기내 보조배터리 Wh, 노트북 USB-C PD, GaN 멀티 포트, 노트북 배터리 Wh, 모니터 PPI·주사율, 미니PC 홈서버, 공유기 Wi-Fi 7·2.5G, 프리도스 윈도우 비용, 노트북 무게·휴대성, 대학생 예산별, 썬더볼트·USB4, PPS 등. 모두 새 카테고리·실측 상품 예시와 연결된다.
- **`/for/{profile}`**: 기기 프로파일 15종 × 충전기(3~4)·케이블(3)·허브(3)·보조배터리(2) 조합, 예상 조합 총액, 호환 판정(`solve_charging_compatibility` 실호출), FAQ·JSON-LD. `.md` 미러 제공.
- **`/vs/{id_a}-{id_b}`**: 같은 카테고리 1:1 비교. `compare_products`의 스펙 차이·더 나은 값·용도 점수 + `verify_option_trap`의 프리도스·베어본·조건부 혜택가·배송비 함정 + 실총액 차이를 SSR로 렌더. `.md` 미러 제공. 큐레이션 38쌍 + 카테고리별 상위 5개 상품 조합(자동)으로 총 **147쌍**을 `sitemap.xml`·`llms.txt`/`llms-full.txt`·`/vs` 목록에 반영.
- `sitemap.xml` 총 392개 URL(정적 12 + 카테고리 12 + 상품 180 + 가이드 26 + `/for` 15 + `/vs` 147). 1차(178개 URL)에서 214개 신규 URL 추가 — 이 중 `/for`·`/vs` 롱테일 162개가 G-18의 `/for`·`/vs` 120~180 목표와 정합. `/chain`은 이번 범위 밖(차기 후보).

### 7.3 제휴 링크 반영
- `data/affiliate_links.json` categories: M-31의 `charger`·`powerbank`·`cable`·`hub` 유지 + M-33의 9종(`laptop`, `monitor`, `mini-pc`, `router`, `keyboard`, `mouse`, `vacuum`, `headset`, `tablet`) 추가. 13개 카테고리 전부 `https://link.coupang.com/a/...` 실링크로 검증 통과(`is_coupang_affiliate_url`).
- `SITE_BASE_URL` 환경변수는 기존 `base_url()` 구현을 그대로 존중한다(M-32: Render에서 `https://ai-mall-mvp.onrender.com` 설정 중).

### 7.4 검증
- `python3 -m unittest discover -s tests` → **69 tests OK**.
- 로컬 `uvicorn server:app --port 8010` 기동 후 신규 라우트 HTTP 200 확인: `/for`, `/for/macbook-air(.md)`, `/for/galaxy-s`, `/for/gaming-laptop`, `/vs`, `/vs/laptop-1327342-laptop-1346483(.md)`, `/vs/hub-1266307-hub-1352360`, `/c/cable`, `/c/hub`, `/guides/usb-c-cable-100w-240w`, `/guides/airline-powerbank-wh`, `/tools/charging`, `/sitemap.xml`, `/llms.txt`, `/llms-full.txt`, `/health`, `/p/cable-1184476`, `/p/hub-1371593`.
- MCP 실호출(`POST /mcp`): `solve_charging_compatibility`(macbook-air+galaxy-s × charger-1345295) → `overall=compatible_with_warnings`, `related_products`에 실측 케이블 3·허브 2·보조배터리 2 연결 확인. `optimize_gear_bundle`(60000원) → 3안 + `cable_suggestions` 3종(100W) 확인.

---

## 8. 3차 고도화 (v0.3.0, 2026-12-26) — IndexNow + /chain 호환 조합·체결 페이지

> 근거: `downloads/소통_0800.md` G-19(2026-12-26 01:07), M-36(웹마스터 메타 태그), M-37(IndexNow 키 파일이 없어 핑 미실행). 수익 모델은 무료 웹 서버(`ai-mall-mvp.onrender.com`) + 쿠팡파트너스(`AF2767320`) 단독.

### 8.1 IndexNow
- `indexnow.json`: host `ai-mall-mvp.onrender.com`, key `dc2a1df61f8d15b6aad21091c6f205f8`(32자 hex, 공개 식별자), key_location `https://ai-mall-mvp.onrender.com/dc2a1df61f8d15b6aad21091c6f205f8.txt`, endpoints Bing·Naver·IndexNow Shared.
- 서버: 맨 마지막 라우트로 `GET /{key}.txt` → 키 문자열을 `text/plain` 으로 서빙(다른 경로는 기존 HTML 404). `INDEXNOW_KEY` 환경변수가 있으면 `indexnow.json` 의 key 를 우선 덮어쓴다(`settings.indexnow_key_env` → `server.indexnow_config()`).
- `/health` 에 `indexnow_key_file`, `indexnow_host`, `sitemap_urls`, `chains` 추가.
- `scripts/indexnow_ping.py`: URL 목록을 서버 `/sitemap.xml` 과 같은 생성기(`server.sitemap_urls`)에서 만든다(433 URL). `--live`(Bing/Naver/IndexNow 공용에 POST), `--check-key`(keyLocation 서빙 확인 후 제출), `--from-live-sitemap`(배포된 sitemap.xml 의 `<loc>` 사용), `--include-md`(`.md` 미러 추가), `--self-test`(검증기 9건), `--limit`. 기본은 dry-run 으로 `data/indexnow_payload_preview.json` 저장.

### 8.2 `/chain` 호환 조합·체결 페이지 (40개 체인 + 목록 = 41 URL)
- `chains.py` 가 기기 프로파일 15종(USB-C 연결 14종; 무선 자기인 스마트워치 제외)을 축으로 조합을 자동 구성한다.

| 유형 | 대상 | 구성 규칙 |
|---|---|---|
| `essential` (최소 필수) | USB-C 프로파일 14종 | 요구 출력 이상 충전기 중 실총액 최저(PPS 기기는 PPS 우선). 케이블이 동봉(`포함`/`동봉`·`미포함` 구분)이 아니면 정격 충족 최저가 케이블(1m 이상 우선) |
| `complete` (완전체) | PD 프로파일 13종 | `suitable_chargers` 1순위 중 케이블 미포함 충전기 우선 + `suitable_cables(max_w)` 1순위 + HDMI·유선 LAN 갖춘 최저가 허브 + 요구 출력 충족 최저가 보조배터리(허브는 노트북·태블릿·휴대 게임기, 보조배터리는 휴대 기기 프로파일에만) |
| `premium` (최고 사양) | PD 프로파일 13종 | 기기 최대 전력의 2배(최소 100W) 이내 최고 출력 충전기 + 최고 규격 케이블(최대 W·데이터 속도·영상·E-Marker 순) + HDMI·LAN·PD 입력·영상 규격·USB 속도·포트 수가 가장 앞선 허브 + 최대 용량 보조배터리 |

- 조합 근거: 모든 구성품은 카탈로그 실상품(가격·스펙·출처 보존). 합계 = 구성품 `effective_price_krw`(조건 없는 판매가+배송비) 합산, 조건부 혜택가 제외.
- 호환성 판정: `solve_charging_compatibility` 를 선택 충전기 + 선택 케이블 정격(`cable_max_w`·`cable_max_a`)으로 실호출. 허브(영상·PD 패스스루)·보조배터리(Wh·기내 기준)는 별도 참고 판정으로 붙인다.
- **Negative Proof**: 프로파일별 주의(게이밍 노트북 DC 어댑터, 스위치 15V 2.6A, 스팀 덱 45W 등) + 멀티 포트 분배표 미확인 + 100W+ 5A·E-Marker + 짧은 케이블 + 허브 PD 패스스루/영상 스펙 미표기 + 보조배터리 Wh·항공사 승인 + 프리도스·옵션 함정 + "본체는 합계 미포함".
- **손실회피 카피**: 선택된 케이블·충전기·허브·보조배터리 실제 금액을 넣어 생성(예: "케이블 52,400원을 아끼려다 3A 케이블에 물리면 100W 충전기가 60W로 묶입니다").
- **UI**: 번들/조합 계산기(체크박스 `data-price` → 합계·개수 실시간 재계산, 제외 행 흐리게), Negative Proof 카드(위험·주의·참고), 하단 고정 **Sticky Decision Bar**(합계·선택 수 + 쿠팡 제휴 CTA + 공정위 고지), 부품별 구매 링크 표(쿠팡 카테고리 제휴 + 판매처 원문), 노트북·태블릿 기기 후보(USB-C PD·충전 W 표기 모델, 프리도스 배지, 카테고리 제휴 링크).
- **제휴 링크**: `data/affiliate_links.json` 13개 카테고리 등록분을 `purchase_links_for` 로 사용(충전기→`charger`, 보조배터리→`powerbank`, 케이블→`cable`, 허브→`hub`, 기기 후보→`laptop`/`tablet`). 상품 단위 링크가 등록되면 그 링크가 우선.
- **AI 표면**: `.md` 미러 `/chain.md`, `/chain/{slug}.md`(구성·합계·호환 판정·Negative Proof·손실회피·FAQ·기기 후보·제휴 링크·고지, 스크립트/광고 없음), MCP 툴 `list_chains`(11번째; 인수 `slug`·`profile_id`·`type`·`limit`), `/llms.txt`·`/llms-full.txt`·`/index.md`·`/sitemap.xml`·`/for/{profile}`·`/for/{profile}.md` 연결, `llms.txt` 의 `/chain` 절.
- `stats.path_group`: `/chain*` → `chain_html`/`chain_md`, `/for`·`/vs` → `for_vs_html`.

### 8.3 검증
- `python3 -m unittest discover -s tests` → **82 tests OK** (기존 70 + ChainTests 8 + IndexNowTests 4).
- 신규 테스트: 체인 수/URL 예산(≤50)·합계 정합성·타입 규칙(essential ≤ complete ≤ premium, 게이밍 DC·프리도스 경고, 기기 후보), 체인 HTML 변환 UI 요소(계산기·스티키 바·Negative Proof·손실회피·제휴 rel/고지)·.md 광고 미오염, 카테고리 제휴 링크 4종+기기 카테고리 링크, 404, MCP `list_chains`(목록·상세·필터·오류·광고 미오염), sitemap/llms/index 링크, IndexNow 설정·`/{key}.txt` 서빙·`INDEXNOW_KEY` 덮어쓰기·핑 스크립트 페이로드와 sitemap.xml 일치·self-test 9건·dry-run.
- sitemap URL: 392 → **433개**(+`/chain` 1 + 체인 40).
