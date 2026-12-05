# 💸 알바머니 도우미

> 아르바이트하는 대학생을 위한 AI 에이전트
> **"이번 달 알바비, 맞게 들어왔나?"** 와 **"남는 돈은 어디에 모을까?"** 를 혼자서 확인할 수 있게 돕습니다.

로컬 LLM(Ollama)이 질문을 읽고 **알맞은 도구를 골라 계산**하고, **안내 문서를 근거로** 답합니다.
인터넷 API 없이 내 PC나 학교 GPU 서버에서 돌아갑니다.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/LLM-Ollama%20(qwen3%3A14b)-black)
![RAG](https://img.shields.io/badge/📚_RAG-bge--m3-0EA5E9)
![MCP](https://img.shields.io/badge/🔌_MCP-자체%20서버-6E56CF)
![LangGraph](https://img.shields.io/badge/🔀_LangGraph-멀티%20에이전트-1C3C3C)
![CrewAI](https://img.shields.io/badge/👥_CrewAI-리포트-FF5A50)
![Gradio](https://img.shields.io/badge/UI-Gradio-F97316)

---

## 📸 화면

| 알바비 계산 — 답에 내역, 오른쪽에 도구 실행 기록 | 상품 비교 전 ⏸ 사람 확인 |
|---|---|
| ![알바비 계산 화면](docs/screenshots/01_알바비_계산.png) | ![사람 확인 화면](docs/screenshots/02_사람_확인.png) |

---

## 🧭 한눈에 보기

| | 기술 | 폴더 | 한 줄 설명 |
|:-:|---|---|---|
| 📚 | **RAG** | [`rag/`](rag/) | 노동·금융 안내 문서 6개를 검색해 **답의 근거**로 씀 |
| 🔧 | **도구 호출** | [`tools/`](tools/) | 알바비·예산·적금 계산, 상품 비교 — **숫자는 모델이 아니라 코드가** 계산 |
| 🔌 | **MCP** | [`mcp_server/`](mcp_server/) | 도구 5개를 **표준 MCP 서버**로 제공. 에이전트는 서버를 통해서만 도구 실행 |
| 🔀 | **LangGraph** | [`langgraph_agents/`](langgraph_agents/) | 라우터가 질문을 **💼 머니 코치 / 🏦 상품 매칭**으로 보내고, 중요한 실행 전엔 **⏸ 사람 확인** |
| 👥 | **CrewAI** | [`crewai_report/`](crewai_report/) | "월간 리포트" 요청 때만 **에이전트 3명**이 보고서 작성 |
| 🛡️ | **안전장치** | [`core/guards.py`](core/guards.py) | 개인정보 가림, 지어낸 금액 차단 — **프롬프트가 아니라 코드로** |

```mermaid
flowchart LR
    U([🙋 사용자]) --> APP[🖥️ app.py<br/>Gradio 화면]
    APP --> LG[🔀 LangGraph<br/>라우터 · 에이전트]
    LG -->|월간 리포트| CR[👥 CrewAI 팀]
    LG -->|도구 요청| MCP[🔌 MCP 서버]
    CR -->|도구 요청| MCP
    MCP --> T[🔧 계산 도구]
    MCP --> R[📚 RAG 문서 검색]
    LG <-->|질문·답| LLM[(🦙 Ollama<br/>로컬 LLM)]
```

---

## 💬 이런 걸 물어볼 수 있어요

| 질문 예시 | 담당 | 하는 일 |
|---|---|---|
| 시급 10320원에 하루 4시간, 주 5일 일해. 한 달에 얼마 받아? 3.3% 떼 | 💼 머니 코치 | 기본급 + 주휴수당 − 3.3% 계산 |
| 주휴수당은 어떤 조건이면 받을 수 있어? | 💼 머니 코치 | 📚 문서 검색 후 설명 |
| 매달 10만원씩 12개월 적금 넣으려면 어떤 상품이 있어? 나 22살이야 | 🏦 상품 매칭 | ⏸ 확인 후 조건에 맞는 적금 순위 |
| 월 100만원 버는데 월세가 50만원이야. 얼마 저축하고 어떤 적금이 맞을까? | 💼 → 🏦 | 예산 짜기 → 상품 추천 |
| 이번 달 재무 리포트 만들어줘. 시급 10320원, 주 20시간, 월세 40만원 | 👥 CrewAI 팀 | 분석가 → 리서처 → 검토자가 보고서 작성 |

---

## 🚀 빠르게 실행하기 (Windows)

**준비물:** [Ollama](https://ollama.com), Python 3.10 이상, GPU VRAM 16GB 권장

| 순서 | 파일 | 설명 |
|:-:|---|---|
| 1 | **`setup.bat`** | 처음 한 번만. 가상환경·패키지 설치, 모델 받기(약 10GB), 전용 모델 `alba-agent` 생성, 테스트까지 |
| 2 | **`run.bat`** | 실행. 브라우저에 `http://localhost:7860` 이 열립니다. 끄려면 검은 창을 닫으세요 |
| ➕ | **`share.bat`** | 인터넷으로 공유 (휴대폰·팀원·교수님). 아래 참고 |

> 💡 **VRAM 8GB GPU라면** `run.bat` 실행 전에 `set CHAT_MODEL=qwen2.5:7b`

<details>
<summary><b>🌐 인터넷으로 공유하기 (share.bat)</b></summary>

- `share.bat` 더블클릭 → 창에 `https://....trycloudflare.com` 주소가 나옵니다 (로그인 없이 바로 사용).
- 비밀번호를 걸려면 명령창에서 `share.bat lock` → 아이디 `alba` + 실행할 때마다 바뀌는 비밀번호.
- Cloudflare 임시 터널을 씁니다. 계정은 필요 없고, 처음 한 번 `winget install --id Cloudflare.cloudflared`.
- 실행할 때마다 주소가 바뀌고, 창을 닫으면 사라집니다. 주소는 믿을 수 있는 사람에게만 알려주세요.
- 접속한 사람마다 대화 기억이 따로 관리됩니다 (`gr.State`).

</details>

<details>
<summary><b>🖥️ GPU 서버(Linux)에서 실행하기</b></summary>

```bash
ollama pull qwen3:14b
ollama pull bge-m3
ollama create alba-agent -f ollama/Modelfile
pip install -r requirements.txt
python app.py              # 비밀번호 + Gradio 공개 주소가 필요하면 python app.py --share
```

브라우저에서 `http://<서버주소>:7860` 으로 접속합니다.

</details>

---

## 🔍 기술별로 자세히

### 📚 RAG — 문서를 근거로 답하기
> 📂 [`rag/retriever.py`](rag/retriever.py) · 문서 [`rag/docs/`](rag/docs/)

```
문서 6개 ─▶ '## 소제목' 단위로 자르기 ─▶ 임베딩(bge-m3) ─▶ 질문과 코사인 유사도 비교 ─▶ 상위 3개
```

- 문서: 최저임금·주휴수당 / 알바 세금·가산수당 / 예금·적금 기초 / 적금 상품 고르는 법 / 금융사기 주의 / 청년 재무관리
- 임베딩 모델이 없으면 **글자 2개 묶음(바이그램) 검색**으로 자동 전환 → 시연이 멈추지 않음
- 점수가 낮으면 버림 → 문서에 없는 질문엔 "자료에서 확인할 수 없어요" (추측 금지)

### 🔧 도구 호출 — 숫자는 코드가 계산
> 📂 [`tools/alba_tools.py`](tools/alba_tools.py)

| 도구 | 하는 일 |
|---|---|
| `search_guide` | 📚 RAG 문서 검색 |
| `calc_alba_pay` | 기본급 + 주휴수당 − 3.3% 공제, 최저임금 미달 경고 |
| `plan_budget` | 50/30/20 예산 나누기 (고정비 반영) |
| `calc_savings` | 적금 만기 금액 (단리, 이자소득세 15.4%) |
| `compare_savings_products` | 조건(월 납입액·기간·나이)에 맞는 **실제 은행 적금** 순위 (금융감독원 공시) |

수업 3장 실습과 같은 `@tool` + docstring 방식. 모델은 docstring을 읽고 도구와 인자를 고릅니다.

### 🔌 MCP — 표준 도구 서버
> 📂 [`mcp_server/server.py`](mcp_server/server.py) · [`mcp_server/client.py`](mcp_server/client.py)

```mermaid
flowchart LR
    A["🔀 에이전트<br/>판단 · 권한 · 검증"] -- "list_tools / call_tool" --> C[client.py]
    C -- "stdio (JSON-RPC)" --> S[server.py<br/>FastMCP]
    S --> T["🔧 tools/<br/>계산 · 검색만"]
```

- 에이전트는 도구 코드를 직접 부르지 않고, **서버에 도구 목록을 묻고 실행을 요청**합니다.
- 같은 서버를 **Claude 데스크톱 같은 다른 MCP 앱**에도 그대로 연결할 수 있습니다 → [`docs/MCP_다른앱에서_쓰기.md`](docs/MCP_다른앱에서_쓰기.md)
- `set TOOL_BACKEND=local` 이면 MCP 없이 함수를 바로 부릅니다 (비교용).

### 🔀 LangGraph — 멀티 에이전트 흐름
> 📂 [`langgraph_agents/`](langgraph_agents/)

| 파일 | 역할 |
|---|---|
| [`prompts.py`](langgraph_agents/prompts.py) | **누가** — 에이전트 이름·프롬프트·쓸 수 있는 도구 |
| [`graph.py`](langgraph_agents/graph.py) | **흐름** — 라우터 → 에이전트 ⇄ 도구, 사람 확인, 가드 |
| [`report.py`](langgraph_agents/report.py) | **📊 리포트 갈림길** — 값 모으기 → 확인 → CrewAI |
| [`conversation.py`](langgraph_agents/conversation.py) | **화면 연결** — 멈춘 곳(⏸)부터 이어서 실행 |

```mermaid
flowchart TD
    S([START]) --> R{라우터}
    R -->|알바비·예산| C[💼 머니 코치]
    R -->|적금 상품| M[🏦 상품 매칭]
    R -->|둘 다| C2[💼 머니 코치] --> M2[🏦 상품 매칭]
    R -->|월간 리포트| P[📊 값 모으기]
    M --> H[⏸ 사람 확인] --> T[🔧 도구 실행]
    P -->|값 부족| ASK[되묻기]
    P -->|값 충분| H2[⏸ 사람 확인] --> CREW[👥 CrewAI 팀]
```

각 에이전트는 `agent ⇄ tools` 를 반복하다가 최종 답을 씁니다. 상품 비교처럼 중요한 도구는 **실행 전에 `interrupt` 로 멈춰** 사용자에게 조건을 확인받습니다.

### 👥 CrewAI — 월간 재무 리포트
> 📂 [`crewai_report/crew.py`](crewai_report/crew.py)

```
0단계 🧮 코드(MCP)  : 알바비 → 예산 → 적금 비교 → 주의점 문서 검색을 미리 계산
1단계 💼 재무 분석가 : 수입 · 예산 · 저축 계획 작성      ┐ 동시에
2단계 🏦 상품 리서처 : 조건에 맞는 적금 순위 작성        ┘
3단계 🔍 검토자     : 숫자를 계산 결과와 대조 + 문서 근거로 '주의할 점' 작성
```

숫자는 코드가 정확히 계산하고, 에이전트는 **해석·작성·검토만** 합니다 (모델 호출 10번 이상 → 3번, 약 35~45초).

---

## 🛡️ 안전장치

LLM에게 부탁만 하지 않고, **코드로 직접 막습니다.** ([`core/guards.py`](core/guards.py), [`langgraph_agents/graph.py`](langgraph_agents/graph.py))

| 가드 | 막는 것 |
|---|---|
| 🔒 개인정보 가림 | 계좌·주민·카드·전화번호를 모델에 닿기 전에 가림 |
| 🙅 도구 권한 | 담당자별로 허락된 도구만 실행 |
| 🔢 값 검증 | 사용자가 말하지 않은 시급·금액·3.3% 공제로는 계산하지 않음 |
| 📄 근거 확인 | 문서를 찾아보지 않고 설명하면 다시 하게 함 |
| 💰 숫자 확인 | 근거 없는 금액이 답에 나오면 한 번 고치게 하고, 그래도 남으면 그 줄을 지움 |
| ⏸ 사람 확인 | 상품 비교·리포트 작성 전에 조건을 먼저 물어봄 |

---

## 📁 폴더 구조

```
alba-money-agent/
├── app.py                    🖥️ 실행 파일 (Gradio 화면)
│
├── 📚 rag/                   RAG
│   ├── retriever.py              문서 → 청크 → 임베딩 → 코사인 검색
│   └── docs/*.md                 안내 문서 6개
├── 🔧 tools/                 도구
│   ├── alba_tools.py             도구 5개 (@tool)
│   ├── runner.py                 도구 실행 창구 (MCP / 직접 실행 선택)
│   ├── fetch_products.py         🏦 금융감독원 오픈API → 실제 은행 적금 받기
│   └── products.json             받아 둔 은행 적금 표 (시연 날 인터넷 없어도 동작)
├── 🔌 mcp_server/            MCP
│   ├── server.py                 MCP 서버 (FastMCP, stdio)
│   └── client.py                 MCP 클라이언트 (연결 유지, list_tools / call_tool)
├── 🔀 langgraph_agents/      LangGraph
│   ├── prompts.py                에이전트 정의 (누가)
│   ├── graph.py                  그래프 (흐름)
│   ├── report.py                 📊 리포트 갈림길
│   └── conversation.py           화면 ↔ 그래프 연결
├── 👥 crewai_report/         CrewAI
│   └── crew.py                   에이전트 3명 리포트
├── ⚙️ core/                  공통 부품
│   ├── config.py                 설정값 (모델, 최저시급, 세율 …)
│   ├── llm.py                    Ollama 호출
│   └── guards.py                 🛡️ 안전장치
├── ui/theme.py               SF 네온 디자인
│
├── tests/                    테스트
├── docs/                     제안서 · 모델 비교 · AI 활용 기록 · 실험 결과
├── ollama/Modelfile          전용 모델 alba-agent 설정
└── setup.bat · run.bat · share.bat
```

> 수업 자료 PDF·노트북은 저작권 때문에 저장소에 넣지 않았습니다.

---

## 🧪 테스트

```bash
python tests/test_offline.py          # LLM 없이: 계산값 · 가드 · RAG 검색 · 개인정보
python tests/test_graph_offline.py    # LLM 없이: LangGraph 분기 · 사람 확인 · 가드 · 리포트
python tests/test_mcp_offline.py      # LLM 없이: MCP 서버 도구
python tests/run_graph_scenarios.py   # 실제 모델로 시연 시나리오 9개
```

모델별 비교는 [`docs/모델비교.md`](docs/모델비교.md), 원본 결과는 [`docs/실험결과/`](docs/실험결과/)에 있습니다.

---

## 📝 데이터 안내

- 🏦 적금 상품(`tools/products.json`)은 **금융감독원 '금융상품 한눈에' 오픈API** 로 받은 실제 은행 적금 공시 자료입니다. 받은 날 기준이라 지금 금리와 다를 수 있고, 가입 권유가 아닙니다.
  - 다시 받기: [오픈API](https://finlife.fss.or.kr) 인증키를 `.env` 에 `FINLIFE_API_KEY=인증키` 로 적고 **`상품갱신.bat`** 실행
  - 가입대상·월 한도는 공시에 문장으로만 있어 코드가 정규식으로 읽습니다. 못 읽은 상품은 빼지 않고 '은행 확인'으로 표시합니다.
- 📜 법·제도 문서는 고용노동부·국세청·금융감독원 공개 안내를 팀이 쉬운 말로 정리한 것입니다. **2026년 최저시급 10,320원** 기준.
- 🔒 사용자 개인정보는 수집·저장하지 않습니다. 대화는 메모리에만 있고 서버를 끄면 사라집니다.
