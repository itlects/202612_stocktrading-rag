# 📉 stockrag: 뉴스·공시 RAG로 만드는 SK하이닉스 급등락 경고 도구

> 인공지능 세미나 특론 기말과제 · LLM 코딩 에이전트(Claude Code)로 구현한 **일상·업무 자동화 도구**
> 주제 분류: 예시 주제 중 **"웹 트렌드 및 뉴스 스크래핑 → 키워드별 동향 분석 → 알림"** 응용

- 발표자료: [`docs/presentation.pptx`](docs/presentation.pptx) (PDF: [`docs/presentation.pdf`](docs/presentation.pdf), 8장)
- 실행 결과 캡처: [`docs/screenshots/`](docs/screenshots)
- 샘플 데이터: [`sample_data/`](sample_data) (API 키·인터넷 없이 바로 실행 가능)

---

## 1. 프로젝트 개요
2026년 SK하이닉스는 248거래일 중 94일(38%)이 하루 ±5% 이상 움직일 만큼 변동이 컸습니다.
급락 직전에는 실적 공시, 증권사 리포트, "급락 원인" 기사 같은 신호가 먼저 나오는 경우가 많지만,
개인 투자자가 매일 장 마감 후 이 문서들을 찾아 읽기는 어렵습니다.

관심사항의 시작: 
2026년 5월까지 상승하던 주식시장이 하락을 반복하는 시기로 바뀌었습니다.
최근 6월부터 주식거래를 시작하면서 주식거래에서 손실을 많이 보고 있습니다.
소식에 둔감해서 거래정보를 놓치고 있는 것은 아닌지 사람이 여러 뉴스와 보고서를 찾아 탐지하는 것은 극소수의 전문가가 아니면 할 수 있는 일이 아닌 것 같습니다. 
그래서, ai를 사용해서 주식 거래에 대한 뉴스와 여러 연구보고서 리포트 등을 취합하고 정보를 반영해서 급등락에 대해 예측하거나 경고를 알려줄 수 있는 시스템을 만들어보려고 했습니다.

주식거래에 적용할 수 있는 문서기반 LLM으로는 agentic rag, crage등도 언급되고 있습니다. 
이러한 rag 모델들을 정리하면 다음과 같이 정리해볼 수 있습니다. 

### 확장 가능한 RAG 유형

| RAG 유형 | 작동 방식 | 주식 분석 적합 영역 | 이번 프로젝트와의 관계 |
|---|---|---|---|
| **Hybrid RAG** | BM25 키워드 검색과 벡터 의미 검색을 결합해 정확한 종목코드·지표명과 문맥을 동시에 찾음 | DART 공시, 증권사 리포트 검색 (수치·티커 누락 방지) | 현재 BM25만 사용. 파인튜닝 e5와 결합하면 "1분기 영업이익" 질문에서 2분기 기사가 1위로 나오는 문제를 줄일 수 있음 |
| **GraphRAG** | 기업·산업·공급망·인물 관계를 지식 그래프(Neo4j 등)로 엮어 연결 고리를 추적 | 밸류체인 분석, 테마주·수혜주 연쇄 영향 추적 | 미적용. 예: 엔비디아 HBM 수요 → SK하이닉스 실적 |
| **Agentic RAG** | 에이전트가 질문에 따라 검색 전략을 세우고 주가 API·계산 도구를 스스로 호출하며 재검색 | 실시간 주가·수급과 뉴스 복합 분석, 급등락 원인 추적 | `daily --fetch`가 시세·뉴스 수집 → 판단을 고정 순서로 수행. 투자자별 순매수 조회를 도구로 추가하면 확장 가능 |
| **CRAG (Corrective RAG)** | 검색 문서의 관련성·신뢰도를 스스로 평가하고, 부족하면 웹 검색 등으로 보완 | 최신 시황·속보 검증, 오래된 리포트·노이즈 뉴스 필터링 | 미적용. 급등락일 중 근거 문서가 없던 63%를 보완하는 데 활용 가능 |

여러 모델에 대해 분석해보고 실용적인 수준의 결과를 얻도록 연구해보겠습니다.


**stockrag**는 이 과정을 자동화한 명령행(CLI) 도구입니다.

1. 매 거래일 장 마감 후, **최근 3일 안에 공개된 뉴스·공시만** 골라
2. **BM25 검색기**로 주가 판단에 필요한 근거 문서 3개를 찾고 (RAG의 Retrieval)
3. **LLM 또는 금융 감성 사전**이 "긍정 / 중립 / 부정"을 판단해 (Generation)
4. 부정이면 **"⚠ 급락 경고 → 5거래일 현금 전환"** 메시지를 콘솔·파일·Slack으로 보내고
5. 1년치 실제 주가로 **백테스트**해 경고가 실제로 손실을 줄였는지 확인합니다.

이 도구는 고급통계학습(딥러닝) 에서 연구했던 과제를 (Colab 노트북 3개, Drive·OpenDART API·GPU 필요) 인공지능특론세미나 과제로 연구를 진행하여 
**누구나 `pip install` 한 번으로 재현할 수 있는 독립 실행형 Python 패키지**로 다시 만든 것입니다.


RAG에 사용한 주요 문서 자료는 다음과 같습니다. 

### 수집 데이터

| 구분 | 건수 | 내용 | 수집 방법 | 저장소 포함 |
|---|---|---|---|---|
| 공시 (DART) | 10건 | 사업·반기·분기보고서 4, 잠정실적 4, 자기주식취득결정 2 | OpenDART API 원문 | ✗ (API 키 필요) |
| 증권사 리포트 | 6건 | 키움·SK·LS·하나·유진·메리츠 (2025.11~2026.10) | PDF 텍스트 추출 | ✗ (저작권) |
| 뉴스 | 20건 | 실적 발표·급락·급등 관련 기사 요약 | 직접 정리 (CSV) | ✓ `sample_data/news.csv` |
| 일별 시세 | 248일 | 2025-12-01~2026-12-05, 종가 53.0만~291.9만 원 | FinanceDataReader | ✓ `sample_data/prices.csv` |
| LLM 판단 | 43일 | Qwen2.5-1.5B-Instruct의 긍정·중립·부정 판단 | 딥러닝 과제 결과 | ✓ `sample_data/llm_signals_qwen.csv` |
| 최신 시세·뉴스 | 실행 시 | 네이버 금융 일봉, Google 뉴스 RSS | `daily --fetch` | 실행 시 `live_data/`에 생성 |

**뉴스 예시 (`sample_data/news.csv`)**

| ID | 날짜 | 언론사 | 제목 |
|---|---|---|---|
| N001 | 2026-01-28 | 헤럴드경제 | SK하이닉스, 작년 매출·이익·이익률 역대 최대…삼성전자 첫 추월 |
| N003 | 2026-02-02 | 헤럴드경제 | "140만원 간다했는데" SK하닉, '검은 월요일' 장중 8%대 급락 |
| N005 | 2026-04-23 | 뉴시스 | SK하이닉스, 올 1Q 매출·영업익 '사상최대'…영업이익률 72% |
| N013 | 2026-07-29 | 뉴스토마토 | SK하이닉스, 2분기 사상 최대 실적…시장 전망치는 하회 |
| N016 | 2026-10-28 | Motley Fool | Why SK Hynix Stock Popped Today |
| N020 | 2026-11-26 | TIKR 블로그 | SK하이닉스, 주간 9% 하락으로 52주 신저가 경신 |


## 2. 주요 기능

| 명령 | 기능 |
|---|---|
| `search` | 자연어 질문으로 근거 문서 검색 (BM25, 한국어 2-gram 토큰). `--until` 로 특정 날짜 이전 문서만 검색 |
| `signals` | 거래일마다 "최근 3일 문서 검색 → 라벨 판단"을 돌려 신호 CSV 생성 |
| `alert` | 특정 날짜 장 마감 후 경고 메시지 (근거 문서, 판단 이유, 실제 다음날 결과까지 표시) |
| `alerts` | 기간별 경고 이력 표 |
| `backtest` | 신호 전략 vs 매수 후 보유: 누적수익률, 최대낙폭(MDD), 폭락일 회피율, `--plot` 그래프 |
| `collect` | (선택) Google 뉴스 RSS로 최신 기사 수집 → 자동으로 검색 대상에 합쳐짐 |
| `daily` | 장 마감 후 이상 탐지(급등·급락·거래량 급증 + RAG 신호) 기록, `--fetch` 최신 시세, `--to-notion` 노션 날짜별 페이지 저장 |

라벨러(`--labeler`)는 세 가지입니다.

- `rule` (기본): 금융 감성 사전 기반, 완전 오프라인
- `ollama`: 로컬 LLM(Ollama, 기본 `qwen2.5:1.5b`)에 프롬프트로 판단 요청. 서버가 없으면 자동으로 `rule` 로 대체
- `cached`: 딥러닝 과제에서 **Qwen2.5-1.5B-Instruct**로 실제 생성한 신호(`sample_data/llm_signals_qwen.csv`) 재사용

## 3. 시스템 구조

```
 sample_data/news.csv ─┐  (선택) collect: Google 뉴스 RSS ─┐
                       ▼                                   ▼
               data.py  문서 → 500자 청크 코퍼스 ◄──────────┘
                       │
                       ▼
  매 거래일 t ─► pipeline.py  날짜 필터 (t-3일 < 공개일 ≤ t, 미래 정보 차단)
                       │
                       ▼
               retriever.py  BM25 Top-3 근거 검색
                       │
                       ▼
               labeler.py  rule | ollama(LLM) | cached(Qwen)  →  긍정/중립/부정 + 이유
                       │
                       ▼
               pipeline.py  포지션 규칙: 부정 → 5거래일 현금, 긍정 → 즉시 보유
                 │                      │
                 ▼                      ▼
        notify.py 경고 전송        backtest: 수익률·MDD·폭락 회피율·그래프
   (콘솔 / Markdown / Slack)
```

```
202612_stocktrading-rag/
├── stockrag/            # 소스 코드 (cli, data, retriever, labeler, pipeline, notify, collect)
├── sample_data/         # 주가 248거래일, 뉴스 20건, Qwen 신호 44일 (샘플 입력)
├── tests/               # pytest 7개 + 더미 RSS 피드
├── tools/make_screenshots.py   # 실행 결과를 PNG로 캡처
├── docs/presentation.pptx/.pdf # 발표자료
├── docs/screenshots/           # 실행 결과 화면
├── .github/workflows/ci.yml    # GitHub Actions: 테스트 + 백테스트 자동 실행
└── requirements.txt
```

## 4. 실행 환경 설정 및 구동 명령어

Python 3.10 이상 (로컬 3.13에서 확인, GitHub Actions CI는 3.11). 인터넷·API 키·GPU 없이 동작합니다.

```bash
git clone https://github.com/itlects/202612_stocktrading-rag.git
cd 202612_stocktrading-rag
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1) 근거 문서 검색
python -m stockrag search "1분기 영업이익은 얼마였고 시장 예상보다 높았어?"
python -m stockrag search "급락 원인" --until 2026-07-20     # 그날까지 공개된 문서만

# 2) 특정 날짜 장 마감 후 경고 (cached = 과제에서 Qwen LLM이 만든 판단)
python -m stockrag alert 2026-07-15 2026-10-29 --labeler cached
python -m stockrag alert 2026-07-15 --to-file outputs/alerts.md   # 파일로도 저장

# 3) 기간별 경고 이력
python -m stockrag alerts 2026-07-01 2026-08-31

# 4) 백테스트 + 그래프(outputs/backtest.png)
python -m stockrag backtest --plot

# 5) 신호 CSV 생성
python -m stockrag signals --labeler rule

# 6) 테스트
pip install -r requirements-dev.txt && pytest -q
```




### 일일 이상 탐지 → 노션 날짜별 페이지 저장

```bash
# 샘플 데이터의 마지막 거래일 분석 (오프라인)
python -m stockrag daily
# 최신 시세(네이버 금융)·뉴스(Google 뉴스 RSS)를 받아 최근 2거래일 분석 후 노션에 저장
export NOTION_TOKEN="..."          # 노션 내부 통합 시크릿 (커밋 금지)
export NOTION_DATABASE_ID="..."    # '일일 주가 이상 탐지' 데이터베이스 ID
python -m stockrag --data-dir live_data daily --fetch --days 2 --to-notion
```

거래일마다 노션 데이터베이스에 페이지 1개(종가, 등락률, 거래량 배수, 이상 여부, RAG 신호, 권고, 근거 문서)를 만들고,
같은 날짜가 이미 있으면 갱신합니다(다음날 결과 채우기). `.github/workflows/daily.yml` 이 평일 16:30(KST)에 자동 실행하며,
저장소 Secrets에 `NOTION_TOKEN`, `NOTION_DATABASE_ID` 를 넣으면 노션 저장까지 합니다.
공개 기록: [노션 stocktrading-rag](https://app.notion.com/p/stocktrading-rag-435b2e6bf807804f979af2b56916cdf6)

선택 기능 (환경변수로만 설정, 코드에 키를 넣지 않음)

```bash
# 로컬 LLM 라벨러: https://ollama.com 설치 후
ollama pull qwen2.5:1.5b
python -m stockrag alert 2026-07-15 --labeler ollama        # OLLAMA_URL, OLLAMA_MODEL로 변경 가능

# Slack 알림
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
python -m stockrag alert 2026-07-15

# 최신 뉴스 수집 후 검색 대상에 추가
python -m stockrag collect --query "SK하이닉스 주가" --limit 30
```

### 예시 질의

샘플 데이터 기간(2025-12-01 ~ 2026-12-04, 뉴스 20건) 안에서 근거 문서가 1순위로 검색되는 질문입니다.

| 질문 (`python -m stockrag search "..."`) | 1순위 근거 문서 | 답 |
|---|---|---|
| 2025년 4분기 SK하이닉스 영업이익은 얼마였어? | N002 (01-28, CEO스코어데일리) | 19조 1,696억원 |
| 2025년 한 해 매출과 영업이익은 각각 얼마야? | N002 (01-28) | 매출 97조 1,467억원, 영업이익 47조 2,063억원 |
| 2분기 실적은 증권가 컨센서스와 비교해 어땠어? | N013 (07-29, 뉴스토마토) | 매출 5.5%, 영업이익 6.4% 하회 |
| 3분기 매출이 처음 100조를 넘었다는데 정확히 얼마야? | N015 (10-28, 비즈워치) | 104조 6,155억원 |
| 3분기 실적과 함께 발표한 주주환원 규모는? | N015 (10-28) | 약 100조원 (배당 30조+, 자사주 60조+) |
| 2월 2일 주가가 급락한 이유는? | N003 (02-02, 헤럴드경제) | 원화 약세, 코스피 급락, 외국인 매도 |
| 10월 한 달 동안 주가가 크게 떨어진 원인은? | N017 (11-01, TIKR) | 중국 CXMT D램 기술 진전, AI 투자 지속성 의문 |

```bash
python -m stockrag search "급락 원인" --until 2026-07-20   # 그날까지 공개된 문서만 검색
python -m stockrag alert 2026-07-15 --labeler cached        # 경고 → 다음 날 -11.53% 회피
python -m stockrag alerts 2026-07-01 2026-08-31             # 기간별 경고 이력
python -m stockrag backtest --plot                           # 백테스트 + 그래프
python -m stockrag daily                                     # 데이터 마지막 거래일(12-04) 이상 탐지
python -m stockrag --data-dir live_data daily --fetch        # 기간 밖 최신 날짜: 인터넷으로 시세·뉴스 받기
```

공시 원문·증권사 리포트(예: 1분기 영업이익 전분기 대비 증가율, HBM4 사양)는 샘플에 포함되지 않아 이런 질문은 관련 기사만 검색됩니다.

## 5. 실행 결과

**경고 메시지** (`alert --labeler cached`): 7월 15일 부정 경고 후 다음 날 −11.53% 폭락을 피함

![alert](docs/screenshots/02_alert.png)

**백테스트** (`backtest --plot`)

![backtest](docs/screenshots/04_backtest.png)
![backtest chart](docs/screenshots/backtest.png)

| 전략 (2025-12-01 ~ 2026-12-04, 248거래일) | 누적수익률 | 최대낙폭 | −5% 이하 폭락일 회피 |
|---|---|---|---|
| 매수 후 보유 | +135.7% | −65.3% | 0 / 41 |
| RAG + Qwen2.5-1.5B (`cached`) | **+192.3%** | **−53.0%** | 14 / 41 |
| RAG + 감성 사전 (`rule`) | +260.0% | −55.8% | 8 / 41 |

`cached` 결과는 딥러닝 기말보고서 수치(+192.3%, −53.0%)를 그대로 재현하며, 이는 `tests/test_stockrag.py` 에서 자동 검증합니다.
단, 1종목·1년·거래비용 미반영이고 LLM 방향 정확도가 40% 안팎이라 **"경향" 수준의 결과이며 투자 권유가 아닙니다.**

그 밖의 캡처: [검색](docs/screenshots/01_search.png) · [경고 이력](docs/screenshots/03_alerts.png) · [테스트](docs/screenshots/05_tests.png)

## 6. 개발 과정: Claude Code 활용과 핵심 프롬프트

개발은 Claude Code(클라우드 세션, Claude Opus 5.5)에게 자연어로 지시하고, 생성된 코드를 실행·검증하며 고치는 방식으로 진행했습니다.

### 6-1. 핵심 프롬프트

| 단계 | 프롬프트 (요약) |
|---|---|
| 과제 분석 | "다음 지시문을 인공지능 세미나 특론 과목에서 제시된 과제 지시문이야. 검토해봐: (과제 지시문 전문)" |
| 주제 선정 | "딥러닝 기말과제(뉴스·공시 수집, BM25/e5 검색 RAG, LLM 신호, 급등락 경고 alert)를 재활용해서, Colab·Drive·API 키 없이 샘플 CSV로 바로 돌아가는 Python CLI로 만들어 줘" |
| 저장소 지정 | "https://github.com/itlects/202612_stocktrading-rag 을 사용할게" |
| 데이터 | "Drive에 있는 prices.csv, news.csv, rag_signals.csv를 sample_data로 옮기고, API 키나 개인 Drive 경로는 절대 커밋하지 마" |
| 검증 | "cached 신호로 백테스트했을 때 보고서 수치(+192.3%, MDD −53.0%)가 그대로 나오는지 테스트로 확인해" |
| 산출물 | "README(개요, 기능, 실행 명령, 프롬프트, 문제 해결)와 5~10장 발표자료를 만들고 실행 화면은 실제 CLI 출력으로 캡처해" |

LLM 라벨러 프롬프트 (`stockrag/labeler.py`):

```
당신은 주식 애널리스트입니다. 아래는 SK하이닉스 관련 최근 3일 문서입니다.
문서만 근거로, 다음 거래일 주가 방향을 '긍정', '중립', '부정' 중 하나로 판단하고
한 문장 이유를 붙이세요. 형식: <라벨> 근거: <이유>
```

### 6-2. 문제 해결 과정 (디버깅 기록)

| # | 문제 | 원인 | 해결 |
|---|---|---|---|
| 1 | 원래 노트북은 Colab에서만 실행됨 | `google.colab.drive.mount`, Drive 경로, OpenDART 키 파일 의존 | 경로를 `STOCKRAG_DATA_DIR` 환경변수 + `sample_data/` 기본값으로 바꾸고, 수집 결과를 CSV로 고정 |
| 2 | 백테스트가 비현실적으로 좋게 나올 위험 | 검색 시 그날 이후에 나온 기사까지 쓰면 **미래 정보 누수** | `search(until=t, days=3)` 날짜 필터 추가, `test_no_lookahead_in_search` 로 검증 |
| 3 | `rank_bm25` 설치 실패 가능성 | 오프라인 환경·의존성 최소화 필요 | BM25를 numpy로 직접 구현 (약 40줄), 단위 테스트로 순위 확인 |
| 4 | 한국어 질문 검색이 잘 안 됨 | "영업이익은"처럼 조사가 붙으면 단어가 일치하지 않음 | 단어 + **음절 2-gram** 토큰을 함께 사용 |
| 5 | 소형 LLM 출력 파싱 오류 | Qwen 1.5B가 라벨을 문장 중간에 쓰거나 "긍정…부정"을 섞어 씀 | 정규식으로 **첫 번째로 나온 라벨**만 사용, 없으면 "중립" |
| 6 | LLM 판단 품질 문제 | 10-28 "영업이익 컨센서스 경신" 리포트를 부정으로, 02-02 "8% 급락" 기사를 긍정으로 판단 (방향 정확도 약 40%) | 오프라인 `rule` 감성 사전 라벨러를 추가해 비교 가능하게 함. 더 큰 모델·컨센서스 수치 제공은 향후 과제 |
| 7 | 샘플에 없는 근거 청크 ID | `cached` 신호는 원본 공시·리포트 청크(R06_006 등)를 참조 | 경고 메시지에 "원본 공시·리포트 청크, 샘플 데이터에는 미포함"으로 표시해 오류 없이 출력 |
| 8 | 실행 화면 캡처의 한글·기호 깨짐 | 기본 폰트에 한글이 없고, 나눔고딕코딩에 `→`, `⚠` 글리프가 이상하게 그려짐 | 나눔고딕코딩 + 문자별 DejaVu 폰트 대체(fallback) 렌더러 작성 (`tools/make_screenshots.py`) |
| 9 | 개발 환경에서 `collect` 실패 | 샌드박스 네트워크가 news.google.com을 차단 (HTTP 403) | 예외를 잡아 안내 메시지 출력 후 샘플 데이터로 계속 동작. RSS 파서는 더미 피드(`tests/fixtures/sample_rss.xml`)로 테스트 |
| 10 | 키 유출 위험 | 원래 노트북은 Drive의 `dart-openapi-key.txt` 를 읽음 | 키가 필요한 코드는 제외, Slack·Ollama 설정은 환경변수로만 받고 `.gitignore` 에 `*-key.txt`, `.env` 추가 |
| 11 | GitHub Actions CI 첫 실행 실패 | runner에서 `pytest` 실행 시 `ModuleNotFoundError: stockrag` (프로젝트 루트가 import 경로에 없음) | `pytest.ini` 에 `pythonpath = .` 추가 후 CI 통과 확인 |

## 7. 한계와 다음 단계

- 큰 변동일의 63%는 직전 3일에 근거 문서가 없었음 → `collect` 를 매일 스케줄(cron, GitHub Actions)로 돌려 문서량 확대
- 1.5B LLM은 "기대치 대비 결과"를 읽지 못함 → 더 큰 모델, 컨센서스 수치를 주는 프롬프트, 다수결
- 거래비용 미반영, 1종목·1년 표본
- 거래량 급증만으로는 매수세인지 매도세인지 알 수 없음 (거래마다 매수자와 매도자가 함께 있음) → 주가 방향과 함께 보고, 투자자별(외국인·기관·개인) 순매수 데이터를 추가
- `rule` 감성 사전은 "털렸다" 같은 구어·은어를 놓침 (12/11 실데이터 실행에서 확인) → 사전 확장 또는 LLM 라벨러 사용

그 외 발전시켜야 할 부분 
- 데이터베이스 구축에 의한 시스템화가 필요
- 웹서비스 형태의 시스템 구축
- RAG 모델 과 MCP에 의한 외부 도구 실행의 자동화 등에 대한 연구 수행

## 8. 데이터 출처

- 주가: FinanceDataReader로 받은 KRX 일별 시세 (000660, 2025-12-01 ~ 2026-12-04)
- 뉴스: 빅카인즈·포털 기사 20건을 요약한 본문 (원문 아님)
- LLM 신호: 딥러닝 기말과제에서 Qwen2.5-1.5B-Instruct로 생성한 결과
