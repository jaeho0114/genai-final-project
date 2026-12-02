# 💸 알바머니 도우미

> 아르바이트하는 대학생을 위한 AI 에이전트
> **"이번 달 알바비, 맞게 들어왔나?"** 와 **"남는 돈은 어디에 모을까?"** 를 혼자서 확인할 수 있게 돕습니다.

로컬 LLM(Ollama)이 질문을 읽고 **알맞은 도구를 골라 계산**하고, **안내 문서를 근거로** 답합니다.
인터넷 API 없이 내 PC나 학교 GPU 서버에서 돌아갑니다.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/LLM-Ollama%20(qwen3%3A14b)-black)
![LangGraph](https://img.shields.io/badge/LangGraph-멀티%20에이전트-1C3C3C)
![MCP](https://img.shields.io/badge/MCP-자체%20서버-6E56CF)
![CrewAI](https://img.shields.io/badge/CrewAI-리포트-FF5A50)
![Gradio](https://img.shields.io/badge/UI-Gradio-F97316)

---

## 📌 목차
1. [이런 걸 물어볼 수 있어요](#-이런-걸-물어볼-수-있어요)
2. [빠르게 실행하기](#-빠르게-실행하기-windows)
3. [사용한 기술](#-사용한-기술)
4. [동작 구조](#-동작-구조)
5. [안전장치](#-안전장치)
6. [폴더 구조](#-폴더-구조)
7. [테스트](#-테스트)
8. [데이터 안내](#-데이터-안내)

---

## 💬 이런 걸 물어볼 수 있어요

| 질문 예시 | 담당 | 하는 일 |
|---|---|---|
| 시급 10320원에 하루 4시간, 주 5일 일해. 한 달에 얼마 받아? 3.3% 떼 | 💼 머니 코치 | 기본급 + 주휴수당 − 3.3% 계산 |
| 주휴수당은 어떤 조건이면 받을 수 있어? | 💼 머니 코치 | 안내 문서 검색(RAG) 후 설명 |
| 매달 10만원씩 12개월 적금 넣으려면 어떤 상품이 있어? 나 22살이야 | 🏦 상품 매칭 | 조건에 맞는 적금 순위 비교 (실행 전 사용자 확인) |
| 월 100만원 버는데 월세가 50만원이야. 얼마 저축하고 어떤 적금이 맞을까? | 💼 → 🏦 | 예산 짜기 → 상품 추천 |
| 월간 재무 리포트 만들어줘 | 📊 CrewAI 팀 | 분석가 → 리서처 → 검토자가 보고서 작성 |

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
- Gradio 기본 공유(`--share`)는 Windows 스마트 앱 컨트롤이 켜진 PC에서 막혀서 이 방식을 씁니다.

</details>

<details>
<summary><b>🖥️ GPU 서버(Linux)에서 실행하기</b></summary>

```bash
ollama pull qwen3:14b
ollama pull bge-m3
ollama create alba-agent -f ollama/Modelfile
pip install -r requirements.txt
python app.py
```

브라우저에서 `http://<서버주소>:7860` 으로 접속합니다.
모델을 바꾸려면 `CHAT_MODEL=exaone3.5:7.8b python app.py` (PowerShell은 `$env:CHAT_MODEL="exaone3.5:7.8b"`).

</details>

---

## 🧩 사용한 기술

| 기술 | 프로젝트에서 하는 일 | 코드 |
|---|---|---|
| 📚 **RAG** | 주휴수당·최저임금·3.3% 세금·적금 기초·재무 관리·가상 상품 설명서·금융사기 문서를 검색해 답의 근거로 사용 | `rag.py` |
| 🔧 **도구 호출** | 알바비, 예산(50/30/20), 적금 만기 계산, 조건에 맞는 적금 상품 비교 | `tools.py` |
| 🔀 **LangGraph** | 질문을 💼 머니 코치 / 🏦 상품 매칭으로 나눠 보내고, 상품 비교 전 **사람 확인(interrupt)** | `graph.py` |
| 🔌 **MCP (자체 서버)** | 도구 5개를 표준 MCP 서버로 제공. Claude 데스크톱 같은 다른 앱에도 연결 가능 | `mcp_server.py`, `mcp_client.py` |
| 👥 **CrewAI** | "월간 재무 리포트" 요청 때만 에이전트 3명이 순서대로 보고서 작성 | `crew_report.py` |

**모델:** Ollama 전용 모델 `alba-agent` = qwen3:14b + temperature 0 + 문맥 8192 (`ollama/Modelfile`)
**화면:** Gradio (왼쪽 상담 · 오른쪽 실행 로그 · 확인 버튼)

---

## 🗺️ 동작 구조

### 1) 질문이 어디로 가나요? (LangGraph)

```mermaid
flowchart LR
    Q([사용자 질문]) --> R{라우터}
    R -->|알바비·예산·재무 관리| C[💼 머니 코치]
    R -->|적금 상품 추천| M[🏦 상품 매칭]
    R -->|둘 다| C2[💼 머니 코치] --> M2[🏦 상품 매칭]
    R -->|월간 리포트| P[📊 값 모으기] --> A{빠진 값?}
    A -->|있음| ASK[되묻기]
    A -->|없음| OK[⏸ 사용자 확인] --> CREW[👥 CrewAI 팀<br/>분석가 → 리서처 → 검토자]
    M -.상품 비교 전.-> H[⏸ 사용자 확인]
```

| 담당 | 쓸 수 있는 도구 |
|---|---|
| 💼 머니 코치 | `calc_alba_pay`, `plan_budget`, `calc_savings`, `search_guide` |
| 🏦 상품 매칭 | `compare_savings_products`, `calc_savings`, `search_guide` |

### 2) 도구는 어떻게 실행되나요? (MCP)

```mermaid
flowchart LR
    G["에이전트 (graph.py)<br/>판단 · 권한 · 검증 · 사람 확인"] -- list_tools / call_tool --> CL[mcp_client.py]
    CL -- stdio --> S[mcp_server.py]
    S --> T["tools.py<br/>계산 · 검색만"]
```

> `set TOOL_BACKEND=local` 이면 MCP 없이 `tools.py` 를 바로 부릅니다 (비교용).
> 다른 앱에서 연결하는 방법은 [`docs/MCP_다른앱에서_쓰기.md`](docs/MCP_다른앱에서_쓰기.md)에 있습니다.
> `python app.py --single` 로 예전 단일 에이전트(`agent.py`)도 실행할 수 있습니다.

---

## 🛡️ 안전장치

LLM에게 부탁만 하지 않고, **코드로 직접 막습니다.**

- ✅ **도구 권한:** 담당자별로 쓸 수 있는 도구만 허용
- ✅ **금액 검증:** 사용자가 말하지 않은 금액으로는 계산하지 않음
- ✅ **근거 확인:** 문서를 찾아보지 않고 설명하면 다시 하게 함
- ✅ **숫자 확인:** 근거 없는 금액이 답에 나오면 한 번 고치게 하고, 그래도 남으면 그 줄을 지움
- ✅ **개인정보 가림:** 계좌번호·주민번호 등은 가린 뒤 처리
- ✅ **사람 확인:** 상품 비교·리포트 작성 전에 사용자에게 먼저 물어봄

---

## 📁 폴더 구조

```
alba-money-agent/
├── app.py              Gradio 화면
├── ui_theme.py         SF 네온 디자인 (CSS·헤더)
├── config.py           모델 이름, 최저시급, 세율 등 설정값 (바꿀 값은 전부 여기)
│
├── graph.py            LangGraph 멀티 에이전트 (라우터 · 머니 코치 · 상품 매칭 · 사람 확인)
├── agent.py            단일 에이전트 루프, Ollama 호출, 개인정보 가림 (graph.py 가 부품으로 사용)
├── crew_report.py      CrewAI 월간 재무 리포트 (에이전트 3명)
│
├── tools.py            도구 5개 + 금액 검증 가드
├── rag.py              문서 → 청크 → 임베딩(bge-m3) → 코사인 검색 (임베딩 없으면 키워드 검색)
├── mcp_server.py       MCP 서버 — tools.py 를 표준 도구로 내보내는 '도구 창고'
├── mcp_client.py       MCP 클라이언트 — 서버를 켜고 연결을 유지
│
├── data/
│   ├── docs/*.md       RAG 문서 6개 (공공 안내 자료 정리 + 가상 상품 설명서)
│   └── products.json   가상 은행 적금·예금 상품 표
├── ollama/Modelfile    전용 모델 alba-agent 설정
├── tests/              테스트와 시나리오 실행 결과
├── docs/               제안서, 모델 비교, MCP 연결법, AI 활용 기록
│
├── setup.bat           처음 설치
├── run.bat             실행
└── share.bat           인터넷 공유
```

> 수업 자료 PDF·노트북은 저작권 때문에 저장소에 넣지 않았습니다. 각자 LMS에서 받아 주세요.

---

## 🧪 테스트

```bash
python tests/test_offline.py          # LLM 없이: 계산값·검색·개인정보·루프
python tests/test_graph_offline.py    # LLM 없이: LangGraph 분기·가드
python tests/test_mcp_offline.py      # LLM 없이: MCP 서버 도구
python tests/run_graph_scenarios.py   # 실제 모델로 시연 시나리오 9개
```

최근 결과: 실제 모델 + MCP 시나리오 **9 / 9 통과** ([`tests/scenario_result_graph_mcp.txt`](tests/scenario_result_graph_mcp.txt))
모델별 비교는 [`docs/모델비교.md`](docs/모델비교.md)에 있습니다.

---

## 📝 데이터 안내

- 🏦 은행 상품(`products.json`, `04_가상은행_상품설명서.md`)은 **시연용 가상 데이터**입니다. 실제 은행·상품이 아닙니다.
- 📜 법·제도 문서는 고용노동부·국세청·금융감독원 공개 안내를 팀이 쉬운 말로 정리한 것입니다. **2026년 최저시급 10,320원** 기준.
- 🔒 사용자 개인정보는 수집·저장하지 않습니다. 대화는 메모리에만 있고 서버를 끄면 사라집니다.
