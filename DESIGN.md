# us-fire-tax-mcp 설계 및 수익화 문서

작성: 2026-12-24 (KST) · 브랜드: ClearLabel Labs · 연락처: medireply.team@gmail.com
상태: **로컬 패키지 프로토타입 완성 + 테스트 통과. GitHub/PyPI/Glama/Gumroad 게시 및 결제/호스팅 없음.**

---

## 1. 한눈에

- 오늘 완성한 미국 FIRE 계산 엔진 5종(`work/fire-01` ~ `work/fire-05`)을 **다시 쓰지 않고 그대로 감싸서** AI 에이전트가 호출할 수 있는 **MCP 서버 + JSON Schema 패키지**로 묶었다.
- 로컬 실행은 **`stdio` 전용, 의존성 0개, 서버 비용 $0/월**. 유료 티어(원격 API, x402, Apify)는 같은 `registry.call_tool`을 재사용하는 HTTP 게이트웨이 한 겹만 더하면 된다.
- 무료 티어는 계산을 일부러 막지 않는다. **수익은 (1) 사람이 직접 수정하는 Pro 워크북(Gumroad $19~$24, 번들 $49)과 (2) 나중에 수요가 확인될 때만 켜는 호스팅 API**에서 낸다.
- 모든 응답에는 `meta`(출처 `citations`, `tax_year`, `projected_fields`, `assumptions`, `disclaimer`, `pro_workbook`)가 자동으로 붙는다. 금액은 QA에 기록된 기본 페르소나 값과 **1센트 오차 없이** 일치한다(97 tests passed).

---

## 2. 왜 AI 에이전트가 "확률 추측" 대신 이 툴을 호출해야 하는가

LLM은 다음 토큰을 확률로 고르는 모델이다. 세금 계산에는 이 구조가 맞지 않는다.

| 문제 | LLM 단독 추측 | 이 MCP 툴 호출 |
|---|---|---|
| 연도별 한도/구간 | 2026·2027 표를 섞거나 오래된 값을 섞음 | IRS Rev. Proc. 2025-32 / 2026-35, Notice 2025-67 / 2026-66 표를 코드에 고정 |
| 경계값 | 400% FPL, IRMAA 2년 룩백, 415(c), 5년 룰을 대략 어림 | 엔진이 원 단위로 계산하고, 한 문장에 근거를 함께 반환 |
| 재현성 | 같은 질문에도 답이 조금씩 다름 | 같은 입력이면 항상 같은 출력(결정론적, 외부 호출 없음) |
| 책임 한계 | 어디까지가 공식 수치인지 불분명 | `meta.projected_fields`로 추정치와 공식치를 분리 표기 |
| 에이전트 통합 | 프롬프트에 표를 붙여 넣어야 함 | MCP `tools/list`가 입력/출력 JSON Schema를 기계 판독 가능한 형태로 제공 |

핵심은 **"정답을 말하는 모델"이 아니라 "정답을 계산하는 함수"를 제공**하는 것이다. 에이전트는 자연어를 이해하고 툴을 고르는 역할만 하고, 숫자는 `calc_*`가 만든다. 그래서:

- 결과가 틀리면 모델 탓이 아니라 엔진/스키마 버그로 좁힐 수 있다(회귀 테스트 97개).
- 에이전트는 `structuredContent`를 그대로 인용하고, `citations`로 출처를 밝힌다.
- 새 세법 수치가 나오면 엔진 한 곳만 고치면 5개 툴과 스키마·테스트가 같이 갱신된다.

---

## 3. 아키텍처

### 3.1 로컬 무료 경로 (MCP stdio)

```
AI agent (Claude Desktop, Cursor, Cline, custom client)
        |  JSON-RPC 2.0, newline-delimited JSON over stdin/stdout
        v
us_fire_tax_mcp.server  (initialize, ping, tools/list, tools/call)
        |
        v
us_fire_tax_mcp.registry  ->  validation.validate(input, INPUT_SCHEMA)
        |                      ->  tool.run(args)
        |                      ->  validation.validate(output, OUTPUT_SCHEMA)
        v
us_fire_tax_mcp.tools.<tool>  +  metadata.build_meta(...)
        |
        v
us_fire_tax_mcp.engines.eng01..eng05  (work/fire-01..05 원본을 해시 기록해 복사)
```

- 의존성: Python 3.10+ 표준 라이브러리만 사용. `mcp` SDK도 필요 없다(프로토콜 하위 집합을 직접 구현).
- 서버는 읽기 전용, 부작용 없음, 네트워크 호출 없음, 텔레메트리 없음. 사용자의 입력은 그 자리에서 계산되고 끝난다.
- stderr에만 로그를 쓰고 stdout에는 JSON-RPC 응답 한 줄씩만 쓴다.

### 3.2 원격 유료 경로 (프로토타입만 존재)

```
HTTP client / agent platform / Apify Actor
        |  POST /v1/tools/<tool_name>   body = arguments JSON
        v
us_fire_tax_mcp.http_gateway  (stdlib ThreadingHTTPServer, X-API-Key 또는 향후 x402)
        |
        +--> 같은 registry.call_tool()  (검증, 계산, 스키마 재검증, meta 부착)
```

- 엔드포인트: `GET /health`, `GET /v1/tools`, `GET /v1/tools/<name>/schema`, `POST /v1/tools/<name>`.
- `US_FIRE_TAX_MCP_API_KEY` 환경변수가 있으면 `/v1/*`에 `X-API-Key` 헤더를 요구한다. 없으면 localhost 테스트용 개방 모드.
- 요청 본문 1MB 제한, 422(입력 오류), 404(툴 없음), 401(키 오류)를 돌려준다.
- 과금, 쿼터, TLS 종료, 사용량 계량은 앞단 리버스 프록시/플랫폼에 맡기는 구조로 비워 두었다.

### 3.3 패키지 구조

```
work/us-fire-tax-mcp/
├── DESIGN.md / README.md / pyproject.toml
├── src/us_fire_tax_mcp/
│   ├── server.py        (stdio MCP + CLI: --list-tools, --schema, --call, --http)
│   ├── http_gateway.py  (원격 유료 티어 프로토타입)
│   ├── registry.py      (스키마 검증 + 툴 디스패치, stdio/HTTP 공용)
│   ├── schemas.py       (툴별 INPUT/OUTPUT JSON Schema, draft 2020-12)
│   ├── metadata.py      (citations, 함의, disclaimer, pro_workbook)
│   ├── validation.py    (의존성 없는 JSON Schema 검증기)
│   ├── engines/         (eng01..eng05 + PROVENANCE.json + qa/ref_tables.json)
│   └── tools/           (툴별 wrapper 5개 + _shared.py)
├── schemas/             (내보낸 *.input.schema.json / *.output.schema.json / manifest.json)
├── examples/            (mcp_client_config.json + calls/*.json 10개)
├── tools/               (vendor_engines.py, export_schemas.py)
└── tests/               (97 tests)
```

---

## 4. 단일 진실원: 엔진을 "복사만" 하고 다시 쓰지 않는다

- `tools/vendor_engines.py`가 `work/fire-0*/engine.py` 5개를 `src/us_fire_tax_mcp/engines/`로 복사한다.
- 바이트 수준 변경은 **주석·docstring 안의 em/en dash를 `-`로 바꾼 것뿐**이다(fire-01 3개, fire-02 9개, 나머지 0개). 실행되는 AST는 원본과 동일함을 테스트가 확인한다(`test_vendored_engines_ast_identical_ignoring_docstrings`).
- 원본/복사본 SHA-256과 경로를 `engines/PROVENANCE.json`에 남겼다. 원본 엔진이 바뀌면 테스트가 해시 불일치로 잡는다.
- fire-03의 사망률 표는 `engines/qa/ref_tables.json`으로 같은 상대 경로(`HERE/qa/ref_tables.json`)를 유지해 복사했다. wheel에도 포함된다.
- 공개 패키지가 `work/` 바깥 경로에 의존하지 않으므로 PyPI 설치만으로 동작한다.

---

## 5. 5개 툴과 JSON Schema 계약

### 5.1 툴 목록

| 툴 이름 | 감싸는 엔진 | 기본값(=검증된 페르소나) | 입력 속성 수 | 필수 입력 |
|---|---|---|---|---|
| `calc_roth_conversion_ladder` | `eng01_roth_ladder.calc` | Persona A (50세, MFJ, ACA 절벽) | 19 | 없음(전부 기본값) |
| `calc_401k_paycheck_plan` | `eng02_401k_planner.plan` | 2027, 45세, $156k 격주, 100% up to 5% | 18 | 없음 |
| `calc_fire_bridge_sequence` | `eng03.run_sequence` / `run_scenario` / `rmd_projection` | Persona A (50세, 싱글, ACA) | 34 | 없음 |
| `calc_roth_5year_basis` | `eng04.analyze` / `simulate` | Persona B (51세, 컨버전 래더) | 5 (`persona`, `profile`, `ledger`, `withdrawal`, `include_rows`) | 없음 |
| `calc_dca_xirr_rebalance` | `eng05.analyze` | Persona A (3-Fund, $1,500/월, 36개월) | 13 | 없음 |

- 모든 입력은 선택이며 `default`가 스키마에 적혀 있다. 빈 객체 `{}`로 호출하면 각 제품의 검증된 기본 페르소나 결과가 나온다.
- `persona`는 A/B/C 프리셋을 채우고, 같은 요청에 적은 다른 필드가 프리셋을 덮어쓴다.
- 모든 객체는 `additionalProperties: false`다. 모르는 필드, 잘못된 enum, 범위 밖 숫자, 잘못된 날짜 패턴은 호출 전에 거부된다.
- 출력은 항상 `{ "meta": {...}, "result": {...} }` 봉투다. `result` 안의 모든 금액/비율 키를 스키마에 명시했다(엔진의 15년 행, 26개 급여 행, 7개 로트 같은 배열 포함).

### 5.2 `meta` 계약 (모든 툴 공통, 자동 동봉)

| 필드 | 타입 | 내용 |
|---|---|---|
| `brand` | string, const | `"ClearLabel Labs"` |
| `contact` | string, const | `"medireply.team@gmail.com"` |
| `engine` / `version` | string | `"us-fire-tax-mcp"`, `"0.1.0"` |
| `tool` | string | 툴 이름 |
| `tax_year` | integer | 적용 세금 연도(툴 5는 밸류에이션 연도) |
| `basis` | enum | `official` 또는 `official_plus_projected` |
| `citations` | array | `{id, authority, reference, url}`. 툴별 3~12개. QA에서 확인한 URL만 채우고 나머지는 `null` |
| `projected_fields` | array of string | 추정치 항목. 공식 수치만 쓰면 `[]` |
| `assumptions` | array of string | 모델 가정과 한계(예: 주세 미포함, ACA 400% FPL만 모델링) |
| `disclaimer` | string | "Educational planning tool only. Not tax, legal, investment, or financial advice..." |
| `pro_workbook` | object | `{title, price_usd, bundle_price_usd: 49, bundle_note, bundle_url, url}` (2026-12-25 기준 5종 Pro와 번들 모두 라이브) |

`projected_fields` 예시:

- 툴 1, Persona B: `irmaa.thresholds: premium year 2029 thresholds projected at idx from the 2027 CMS table; surcharge amounts held at 2027 levels`
- 툴 3: 항상 2줄(2~15년차 구간/공제/FPL/IRMAA 지수화, 2027년 이후 프리미엄 연도 IRMAA).
- 툴 2, 4, 5: `[]` (전부 공식 수치 또는 명시적 모델 가정).

### 5.3 툴별 핵심 입력/출력 요약

**1. `calc_roth_conversion_ladder`**
- 입력: `year(2026|2027)`, `filing(single|mfj)`, `age`, `pretax`, `ordinary`, `pref`, `target(10|12|22|24)`, `hh`, `medicare`, `aca_on`, `subsidy`, `tax_exempt`, `idx`, `region`, `custom`, `include_ladder`, `ladder_years`, `growth`, `persona`.
- 출력 핵심: `safe_conversion`, `conversion`, `binding_guardrail(bracket|aca_cliff|irmaa|pre_tax_balance|custom|none)`, `tax{on_conversion, effective_rate, marginal_rate, niit,...}`, `aca{cliff, room, cliff_crossed}`, `irmaa{premium_year, tier_after, room, projected}`, `bracket_fill_only`, `rmd_age`, `ladder`(옵션).
- 검증값: A $56,560 / 세금 $4,691.20, B $77,670 / $14,224.90, C $74,925 / $18,742.00 (NIIT $760 포함).

**2. `calc_401k_paycheck_plan`**
- 입력: `year`, `age`, `salary`, `pay_freq(52|26|24|12)`, `periods_remaining`, YTD 4종, `match_rate`, `match_cap`, `true_up`, `bonus_count`, `bonus_amount`, `bonus_eligible`, `step`, `include_rows`, `persona`.
- 출력 핵심: `recommended_pct`, `exact_pct`, `total_lost`, `annual_match`, `mb_room`, `hit_period`, `zero_deferral_periods`, `limits{...}`, `rows[]`.
- 검증값: 기본 17% / $300 손실 / $42,000룸 / 25번째 체크, A 16% / $43,730.38, B 13% / $41,561.67, C 19% / $21,700.

**3. `calc_fire_bridge_sequence`**
- 입력: `scenario(main|sequence|naive|sepp|roth_first)`, `year`, `filing`, `age`, `spend0`, `infl`, `growth`, `idx`, `other_ord`, `tax_exempt`, 계좌 9종(`cash0`, `taxable0`, `basis0`, `roth_basis0`, `roth_seasoned0`, `roth_unseasoned0`, `roth_earnings0`, `pretax0`, `sepp_bal0`), `sepp_on`, `sepp_annual`, `sepp_end_year`, `ladder_conv`, `aca_on`, `hh`, `region`, `subsidy`, `guard`, `pretax_rate`, `capgain_rate`, `include_rows`, `include_scenarios`, `include_rmd`, `persona`.
- 출력 핵심: `summary`(45개 필드: `bridge_tax`, `total_tax`, `total_subsidy_lost`, `after_tax_wealth`, `end_*`, `score` 등), `rows[]`(15년 × 44필드), `scenarios[]`, `rmd{summary, rows}`.
- 정정본 반영: `42 U.S.C. §1395r(i)(4)(B)(i)` 2년 룩백, NIIT MFS `$125k` 문구, SEPP 소급 경고(assumptions).
- 검증값: A `after_tax_wealth` $2,516,474.63 / 세금 $0, B $1,482,323.64 / 세금 $41,504.56 / SEPP $43,348.99, C $1,659,903.66 / 세금 $98,368.86.

**4. `calc_roth_5year_basis`**
- 입력: `persona`, `profile{tax_year, birth_year, birth_month, roth_balance, marginal_rate}`, `ledger[{year, regular, conv_tax, conv_non, roll401k, withdrawal}]`, `withdrawal{amount, exception, fthb_used, birth_used, marginal}`, `include_rows`.
- 출력 핵심: `analysis{available_now, locked_conv, regular_rem, matured_conv, basis_rem, earnings_pool, clock_year, y595, lots[], upcoming[], next_unlock, ...}`, `verdict`, `simulation`, `rows[]`(40년).
- 검증값: A `available_now` $88,500, B $54,500 / 잠금 $165,000 / 다음 언락 2028-01-01 $40,000, C $34,700 / 잠금 $190,000.

**5. `calc_dca_xirr_rebalance`**
- 입력: `persona`, `valuation_date`, `monthly`, `start_month`, `n_months`, `ledger[{month, amount}]`, `assets[{ticker, value, target}]`(최대 4), `benchmark`, `benchmark_return`, `band_pp`, `next_contribution`, `include_rows`, `include_path`.
- 출력 핵심: `xirr`, `bench_xirr`, `bench_value`, `gap_pp`, `value_gap`, `assets[{weight, drift_pp, status}]`, `rebalance{assets[{deficit, buy, sell: 0, post_*}]}`, `months_to_band`, `verdict`, `rows[]`(120개월), `path[]`(24개월).
- 검증값: A XIRR 5.4908% vs 벤치마크 8.0021%, `gap_pp` -2.51, 매수 VXUS $508.18 / BND $991.82, 1개월 내 밴드 복귀.

---

## 6. 수익화 티어 구조

### 6.1 티어 0: 무료 로컬 stdio MCP ($0/월)

- **가격**: 무료. **비용**: $0 (PyPI/GitHub 정적 배포, 사용자 CPU에서 계산).
- **주는 것**: 5개 툴 전체, 전체 출력, 출처 메타, 페르소나 A/B/C 프리셋. 호출 횟수 제한 없음, 계정 없음.
- **역할**: 유입 장치. Glama / Smithery / mcp.so / 공식 MCP 레지스트리 / PyPI / GitHub 검색에서 "roth conversion mcp", "401k limit 2027 mcp" 같은 질의로 발견되는 것이 목표.
- **왜 막지 않는가**: 로컬 코드는 어차피 복사될 수 있고, 계산을 막으면 설치 이유가 사라진다. 무료 툴은 신뢰(1센트 검증, 출처 메타)를 파는 것이고, 돈은 편의(워크북, 호스팅, 유지보수 계약)에서 받는다.
- **개인정보**: 로컬 실행이라 데이터가 나가지 않는다. 다운로드/설치 수 외에 사용 데이터를 수집하지 않는다.

### 6.2 티어 1: Pro 워크북 (Gumroad, 일회 결제)

| 제품 | 가격 | Gumroad 수수료 10% 가정 시 순수익 | MCP meta 연결 |
|---|---|---|---|
| #1 Roth Conversion Ladder Optimizer Pro (6탭) | $24 | $21.60 | `pro_workbook.title` / `price_usd: 24` |
| #2 401(k) & Mega Backdoor Planner Pro (6탭) | $19 | $17.10 | `price_usd: 19` |
| #3 FIRE Bridge Withdrawal Sequencer Pro (8탭) | $24 | $21.60 | `price_usd: 24` |
| #4 Roth Basis & 5-Year Clock Ledger Pro (8탭) | $19 | $17.10 | `price_usd: 19` |
| #5 DCA Benchmark & Rebalance Pro (8탭) | $19 | $17.10 | `price_usd: 19` |
| **5종 번들** | **$49** | **$44.10** | `bundle_price_usd: 49` |

- 단품 합계 $105, 번들 $49면 $56(53.3%) 절약. 번들 2건/년이면 호스팅 $84/년을 덮는다.
- 워크북은 MCP 결과를 사람이 직접 가정을 바꿔가며 만지고 싶을 때 필요하다(라이브 엑셀 수식, 시트별 시나리오, 인쇄용). MCP는 에이전트가 한 번에 계산할 때 필요하다. 서로 대체가 아니라 보완이다.

### 6.3 티어 2: 원격 API / 호스팅 (수요 확인 후에만 켬)

| 과금 방식 | 단가(가정) | $7/월 고정비 손익분기 | 비고 |
|---|---|---|---|
| x402 마이크로결제 | $0.005/호출 (USDC, HTTP 402) | **1,400 호출/월** ($5 호스팅이면 1,000) | 계정 없는 에이전트가 결제 가능. Base/USDC 수신 지갑은 사용자 결정 |
| 후불 크레딧 (PAYG) | $0.01/호출 | **700 호출/월** ($5면 500) | API 키 발급, 월말 정산 |
| 월 구독 | $3/월 (수수료 10% 가정 순 $2.70) | **3명** | 무제한 또는 월 1,000회 + 배치 엔드포인트 |
| Pro 워크북 번들 크로스셀 | $49 일회 (순 $44.10) | **번들 2건/년 = $88 > $84/년** | 호스팅 비용을 워크북 판매로도 덮을 수 있음 |

- 고정비 기준: Fly.io shared CPU 256MB 또는 Cloudflare Workers 유료 플랜 등 **$5~$7/월** (통합 플랜 수치, 세부 인스턴스 스펙은 호스팅 시 재확인). 계산 자체는 CPU를 거의 쓰지 않아 1 vCPU로 충분하다.
- 유료 원격에서만 여는 기능(무료 로컬과의 경계): 대량 배치(한 요청에 시나리오 여러 개), 5년/15년 전체 행 CSV 다운로드, 세법 개정 시 우선 업데이트 SLA, 팀 API 키, 알림 웹훅. **단일 계산은 로컬 무료와 동일한 정확도**로 유지한다(유료라고 더 정확한 값을 주지 않는다).

### 6.4 티어 3: Apify Actor (선택지)

- `http_gateway.py`를 그대로 Actor 웹서버로 감싼다. Apify가 검색 노출·결제·호스팅·사용량 계량을 맡는다.
- 적합한 시점: "API 키 발급 없이 다른 에이전트 플랫폼/마켓에서 호출되게 하고 싶다"는 수요가 있을 때. 플랫폼 수수료율과 실행 단가는 게시 전에 최신 문서로 확인한다(여기서는 가정하지 않음).

### 6.5 호스팅 전환 트리거 (명확한 손익분기 규칙)

**지금(Phase 0)**: 로컬 무료만 있다. 비용 $0. 추가 투자 없음.

**Gate A (다음 결정: 사용자 승인 필요)**: GitHub 공개 저장소 생성 + `v0.1.0` 태그, PyPI 게시(`us-fire-tax-mcp`), Glama / MCP 레지스트리 등록. 모두 무료.

**Phase 1 관찰(게시 후 60일)**: 아래 신호를 4주 이동평균으로 기록한다.

- PyPI 다운로드 수, GitHub star/clone/issue 수, Glama 조회·설치 수
- `medireply.team@gmail.com`으로 오는 문의 수
- 워크북 판매 건수(Gumroad 대시보드)

**Phase 2 호스팅 ON 조건: 아래 중 2개 이상**

1. PyPI 다운로드 ≥ 1,000/월
2. Glama/레지스트리 설치 ≥ 200 또는 GitHub star ≥ 100
3. 원격 API/호스팅 문의 ≥ 3건
4. x402 결제 의사 또는 사전 신청 ≥ 10건(또는 결제 1건)
5. Pro 워크북 누적 판매 ≥ 5건

-> 이때 $5~$7/월 호스팅을 켜고 x402 또는 구독을 붙인다. 손익분기: 구독 3명 또는 호출 700~1,400회/월.

**중단 규칙(Sunset)**: 게시 후 60일 동안 다운로드 < 50, 판매 0, 문의 0이면 무료 유지 + 추가 개발 중단(호스팅 안 켬). 60일 뒤 다시 볼 때만 재개.

### 6.6 x402 흐름 (구현 전 설계)

1. 클라이언트가 `POST /v1/tools/<name>` 요청(X-PAYMENT 없음).
2. 게이트웨이가 `402 Payment Required`와 `accepts[]` 반환: `scheme: "exact"`, `network: "base"`, `asset: USDC`, `maxAmountRequired: "5000"`($0.005), `payTo: <수신 지갑>`, `resource`, `description`.
3. 클라이언트가 결제 서명을 만들고 `X-PAYMENT` 헤더로 재요청.
4. 게이트웨이가 facilitator로 검증 후 `call_tool` 실행, `200`과 `X-PAYMENT-RESPONSE` 영수증 반환.
5. 같은 결제 재사용을 막기 위해 nonce/영수증 해시를 짧게 보관한다.

수신 지갑 주소와 facilitator 계약은 **사용자 결정 사항**이라 만들지 않았다. 현재 게이트웨이는 `X-API-Key`로만 보호된다.

---

## 7. 무료에서 Pro로 이어지는 업셀 설계 (에러 없이, 간결하게)

1. **계산 결과에는 광고 문장을 넣지 않는다.** `result`는 숫자와 판단 필드만 담는다.
2. **연결 고리는 `meta.pro_workbook` 6개 필드뿐이다.**
   ```json
   "pro_workbook": {
     "title": "Roth Conversion Ladder Optimizer Pro (Excel workbook, 6 tabs)",
     "price_usd": 24,
     "bundle_price_usd": 49,
     "bundle_note": "All five ClearLabel Labs US FIRE Pro workbooks are bundled at $49.",
     "bundle_url": "https://yooniverse418.gumroad.com/l/us-fire-tax-wealth-suite-bundle?utm_source=github&utm_medium=mcp&utm_campaign=fire_launch",
     "url": "https://yooniverse418.gumroad.com/l/roth-conversion-ladder-optimizer-pro?utm_source=github&utm_medium=mcp&utm_campaign=fire_launch"
   }
   ```
3. **깨진 링크를 만들지 않는다.** Gumroad 게시 전에는 `url: null`이다. 게시 후 각 툴의 `pro_workbook.url`과 `pro_workbook.bundle_url`만 채우면 링크가 살아난다. 404/placeholder URL이 응답에 실릴 일이 없다. 2026-12-25 기준 5종 Pro와 $49 번들이 모두 게시되어 두 필드 모두 실제 라이브 URL이다.
4. **에이전트 행동 지침은 `initialize.instructions`에 한 줄로 넣었다.** "meta.pro_workbook은 사용자가 스프레드시트나 직접 수정을 요청할 때만 언급한다." 매 응답마다 영업 멘트가 붙어 사용자 경험을 망치지 않게 한다.
5. **업셀 시점**: (a) 사용자가 "엑셀로 받고 싶다 / 가정을 직접 바꾸고 싶다"고 할 때, (b) 연도별 15행 전체를 파일로 원할 때, (c) 여러 시나리오를 비교하고 싶을 때. 이때 단품 1개를 먼저 제안하고, 2개 이상 필요하면 번들 $49가 자연스럽다.
6. **무료와 Pro의 차이를 정직하게**: 무료 MCP도 같은 엔진으로 같은 금액을 계산한다. Pro는 "내 가정을 직접 만지는 라이브 워크북"이지 "더 정확한 숫자"가 아니다.

---

## 8. 개인정보·보안·컴플라이언스 경계

- **개인정보 0건**: 사용자 이름·핸들·전화·주소·거주지·직장·병원명·가족 정보가 코드/스키마/문서/테스트에 없다. `test_zero_personal_information`이 패턴 검사로 막는다.
- **연락처는 브랜드 메일 하나**: `medireply.team@gmail.com`. 그 외 이메일 주소는 없다(`test_contact_email_only_brand_address`).
- **em/en dash 0개**: 문서, 스키마, 코드 주석, vendored 엔진 docstring까지 전부 `-`로 통일 (`test_zero_em_and_en_dashes`).
- **외부 효과 0건**: 네트워크 호출, 푸시, 업로드, 결제, 호스팅, 텔레메트리 없음. 테스트도 localhost HTTP만 띄운다.
- **입력 검증**: 타입, enum, 범위, 문자열 패턴, 배열 최대 개수(자산 4개), 연도 범위(1998~2037, 2017-01~2026-12). `eval`/동적 코드 실행 없음.
- **출력 검증**: 응답을 만들 때마다 `OUTPUT_SCHEMA`로 다시 검증한다. 스키마를 어기는 내부 버그는 클라이언트에 잘못된 데이터를 보내지 않고 `isError: true`로 차단한다.
- **프라이버시 by design**: stdio 서버는 아무것도 기록하지 않는다. HTTP 게이트웨이는 요청 라인과 상태코드만 stderr에 남기고 요청 본문(사용자의 소득·잔고)은 로그에 남기지 않는다. 호스팅 시에도 본문 로그 금지, 보존 0일을 원칙으로 문서화한다.
- **면책**: 모든 응답의 `meta.disclaimer`에 "Educational planning tool only. Not tax, legal, investment, or financial advice. Federal rules only..."를 고정으로 붙인다. 도구의 성격은 개인화된 조언이 아니라 계산기다.

---

## 9. 품질 검증 (로컬, 2026-12-24)

- `python3 -m pytest` -> **97 passed in 3.70s**
- 센트 일치: 5개 툴 × 기본값/페르소나 A·B·C의 QA 보고서 기록값과 대조. `test_personas.py`가 툴 출력과 vendored 엔진을 직접 양쪽 비교한다.
- 스키마: 10개 스키마 모두 `jsonschema` Draft202012Validator로 유효성 확인. 모든 객체 `additionalProperties: false`. 모든 입력 필드 기본값 존재. 기본 호출 출력이 `jsonschema`로 통과. 내보낸 `schemas/*.json`이 코드와 동기화됐는지 테스트.
- stdio 통합: 실제 서브프로세스를 띄워 `initialize` -> `notifications/initialized` -> `tools/list` -> 5개 툴 `tools/call` -> `ping`, 잘못된 JSON(-32700), 알 수 없는 툴(-32602), 잘못된 인자(isError), 미지원 메서드(-32601), 알림 무응답, 프로토콜 버전 협상(2025-06-18 / 2025-03-26 / 2024-11-05) 확인. stderr에 아무것도 쓰지 않음.
- HTTP 게이트웨이: health, tools, schema, POST 실행, 401/404/422/400, 1MB 제한.
- 패키징: `pyproject.toml`로 wheel 빌드 후 격리 venv에 설치해 콘솔 스크립트 `us-fire-tax-mcp`와 stdio 한 왕복이 동작함을 확인. wheel에 `engines/qa/ref_tables.json`, `PROVENANCE.json` 포함.
- 위생 검사: 개인정보 패턴 0, 이메일 1개, em/en dash 0, TODO/FIXME 0, vendored 엔진 AST 동일.

---

## 10. 게시 전 남은 사용자 결정 (전부 보류 중)

1. **GitHub 공개**: 저장소 이름/조직, 라이선스(MIT vs 소스 공개+상업 제한 vs 비공개). 현재 `pyproject.toml` 라이선스 필드는 임시로 `Proprietary`.
2. **PyPI 게시**: 패키지 이름 `us-fire-tax-mcp` 선점 확인 후 업로드.
3. **MCP 레지스트리**: Glama, Smithery, mcp.so, 공식 MCP Registry 등록 문구와 스크린샷.
4. **Gumroad**: 5개 상품($0+ Lite 동봉 여부, Pro $19/$24)과 번들 $49 생성, `meta.pro_workbook.url` 채우기.
5. **호스팅/x402**: 호스팅 사업자, 수신 USDC 지갑, 가격 확정($0.005 vs $0.01), API 키 발급 방식.
6. **Apify Actor**: 게시 여부와 수수료 확인.

이 문서 시점에는 위 1~6 중 어떤 외부 상태 변경도 하지 않았다.

---

## 11. 파일 트리

```
work/us-fire-tax-mcp/
├── DESIGN.md
├── README.md
├── pyproject.toml
├── schemas/
│   ├── manifest.json
│   ├── calc_roth_conversion_ladder.input.schema.json
│   ├── calc_roth_conversion_ladder.output.schema.json
│   ├── calc_401k_paycheck_plan.input.schema.json
│   ├── calc_401k_paycheck_plan.output.schema.json
│   ├── calc_fire_bridge_sequence.input.schema.json
│   ├── calc_fire_bridge_sequence.output.schema.json
│   ├── calc_roth_5year_basis.input.schema.json
│   ├── calc_roth_5year_basis.output.schema.json
│   ├── calc_dca_xirr_rebalance.input.schema.json
│   └── calc_dca_xirr_rebalance.output.schema.json
├── examples/
│   ├── mcp_client_config.json
│   └── calls/01..10_*.json
├── src/us_fire_tax_mcp/
│   ├── __init__.py, __main__.py, server.py, http_gateway.py
│   ├── registry.py, schemas.py, metadata.py, validation.py
│   ├── engines/
│   │   ├── __init__.py, PROVENANCE.json
│   │   ├── eng01_roth_ladder.py
│   │   ├── eng02_401k_planner.py
│   │   ├── eng03_bridge_sequencer.py
│   │   ├── eng04_roth_5year.py
│   │   ├── eng05_dca_rebalance.py
│   │   └── qa/ref_tables.json
│   └── tools/
│       ├── __init__.py, _shared.py
│       ├── roth_ladder.py
│       ├── k401_planner.py
│       ├── bridge_sequencer.py
│       ├── roth_5year.py
│       └── dca_rebalance.py
├── tools/
│   ├── vendor_engines.py
│   └── export_schemas.py
└── tests/
    ├── conftest.py
    ├── test_personas.py
    ├── test_schemas.py
    ├── test_server_stdio.py
    ├── test_http_gateway.py
    └── test_examples_and_hygiene.py
```
