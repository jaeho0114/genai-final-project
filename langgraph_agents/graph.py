"""🔀 LangGraph 멀티 에이전트 — 라우터가 질문을 보고 전문 에이전트에게 보낸다.

    START → router ─┬─ coach   (💼 머니 코치: 알바비 계산·예산·재무 관리)
                    ├─ matcher (🏦 상품 매칭: 조건에 맞는 적금 순위)
                    ├─ both    (머니 코치 → 상품 매칭 순서로 둘 다)
                    └─ report  (📊 월간 리포트 → report.py → 👥 CrewAI 팀)

    각 에이전트:  agent ──(도구 요청)──▶ tools ──▶ agent ── … ──(최종 답)──▶ 다음 에이전트 또는 END
                    └──(상품 비교 요청)──▶ confirm ⏸ 사람 확인(interrupt) ─▶ tools

모델 호출은 core/llm.py, 도구 실행은 tools/runner.py(→ MCP 서버), 가드는 core/guards.py 를 쓴다.
이 파일은 '흐름 제어'만 한다.
"""
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from core import config, guards, llm
from langgraph_agents.prompts import (AGENTS, COACH_WORDS, DOC_WORDS, HANDOFF_NOTE, MATCH_WORDS,
                                      NEED_CONFIRM, REPORT_WORDS, ROUTER_PROMPT)
from langgraph_agents.report import (after_report_confirm, after_report_plan, report_confirm,
                                     report_plan, report_run)
from tools.runner import execute_tool, tool_schemas


class State(TypedDict, total=False):
    question: str          # 이번 질문 (개인정보 가린 뒤)
    history: list          # 이전 대화 [{"role","content"}] — 최종 답만
    route: str             # coach | matcher | both | report
    queue: list            # 아직 차례가 안 온 에이전트들
    active: str            # 지금 일하는 에이전트
    messages: list         # 지금 에이전트의 작업 메시지 (system + 대화 + 도구 결과)
    calls: list            # 실행을 기다리는 도구 요청
    answers: list          # [[에이전트 이름, 답], ...]
    log: list              # 화면 오른쪽 실행 로그
    steps: int             # 지금 에이전트의 반복 횟수 (무한 루프 방지)
    nudged: bool           # "검색해 볼게요"만 하고 멈춘 경우 재촉했는지
    money_checked: bool    # 근거 없는 금액 가드를 이미 한 번 썼는지
    report_params: dict    # 📊 리포트 입력값 (시급·주 근무시간·고정비·나이 …)


RETRY = [{"name": "__retry__"}]     # agent_step 으로 다시 돌아가라는 표시


# ── ① 라우터 ───────────────────────────────────────────────────────
def router(state: State):
    """질문을 보고 담당 에이전트를 고른다. 모델 답이 이상하면 키워드로 보정.
    '월간 리포트' 요청은 키워드로 바로 report 로 보낸다 (CrewAI 팀은 이때만 일한다)."""
    q = state["question"]
    if REPORT_WORDS.search(q):
        return {"route": "report", "queue": [], "answers": [],
                "log": state.get("log", []) + ["[Router] report (키워드) → 📊 월간 리포트 (CrewAI 팀)"]}
    recent = state.get("history", [])[-4:]
    msg = llm.strip_think(llm.ollama_chat(
        [{"role": "system", "content": ROUTER_PROMPT}] + recent + [{"role": "user", "content": q}]))
    word = (msg.get("content") or "").strip().lower()
    route, how = next((r for r in ("both", "matcher", "coach") if r in word), None), "LLM"
    if route is None:                                            # 모델이 형식을 안 지키면 키워드로
        m, c = MATCH_WORDS.search(q), COACH_WORDS.search(q)
        route, how = ("both" if m and c else "matcher" if m else "coach"), "키워드"
    queue = ["coach", "matcher"] if route == "both" else [route]
    names = " → ".join(AGENTS[a]["name"] for a in queue)
    return {"route": route, "queue": queue, "answers": [],
            "log": state.get("log", []) + [f"[Router] {route} ({how}) → {names}"]}


# ── ② 에이전트 시작 ────────────────────────────────────────────────
def start_agent(state: State):
    """대기열에서 다음 에이전트를 꺼내 작업 메시지를 준비한다. 앞 에이전트의 답은 참고 자료로 넘긴다."""
    queue = list(state["queue"])
    active = queue.pop(0)
    spec = AGENTS[active]
    messages = [{"role": "system", "content": spec["prompt"]}] + state.get("history", [])[-6:]
    if state.get("answers"):
        prev = "\n\n".join(f"[{n}의 결과]\n{a}" for n, a in state["answers"])
        messages.append({"role": "system", "content": "앞 담당자가 이미 처리한 내용입니다. 이어서 당신 담당 부분만 답하세요.\n" + prev})
    if queue:                                                    # 뒤에 다른 담당자가 남아 있으면 그 일은 넘긴다
        messages.append({"role": "system", "content": HANDOFF_NOTE})
    messages.append({"role": "user", "content": state["question"]})
    return {"queue": queue, "active": active, "messages": messages, "steps": 0, "nudged": False, "money_checked": False,
            "log": state["log"] + [f"[Agent] {spec['name']} 시작"]}


def _evidence(state):
    """금액의 근거로 인정하는 글: 사용자 질문·이전 대화의 사용자 말·도구 결과·앞 담당자의 답."""
    return " ".join([state["question"]]
                    + [m["content"] for m in state.get("history", []) if m["role"] == "user"]
                    + [m.get("content") or "" for m in state["messages"] if m["role"] == "tool"]
                    + [a for _, a in state.get("answers", [])])


# ── ③ 에이전트가 한 번 생각 ─────────────────────────────────────────
def agent_step(state: State):
    """도구 요청을 쓰거나 최종 답을 쓴다. 답이 수상하면 가드가 한 번 되돌린다."""
    spec = AGENTS[state["active"]]
    msg = llm.strip_think(llm.ollama_chat(state["messages"], tools=tool_schemas(spec["tools"])))
    calls = llm.get_tool_calls(msg)
    content = msg.get("content") or ""
    messages = state["messages"] + [{"role": "assistant", "content": content,
                                     **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})}]
    update = {"messages": messages, "calls": calls, "steps": state["steps"] + 1}
    if calls:
        return update

    used_tool = any(m["role"] == "tool" for m in state["messages"])
    skipped_docs = not used_tool and DOC_WORDS.search(state["question"])
    evidence = _evidence(state)

    # 가드 A: "검색해 볼게요"라고 말만 하고 멈춤 / 설명형 질문인데 문서를 안 찾고 답함 → 한 번 되돌린다
    if (llm.PROMISE_RE.search(content) or skipped_docs) and not state["nudged"]:
        hint = ("답하기 전에 search_guide 로 문서를 먼저 찾고, 문서 내용으로만 다시 답하세요." if skipped_docs
                else "말로만 하지 말고 지금 바로 알맞은 도구를 호출하세요.")
        return {**update, "messages": messages + [{"role": "user", "content": hint}], "nudged": True, "calls": RETRY,
                "log": state["log"] + ["[가드] 문서 근거 없이 답하려 해서 다시 시킴" if skipped_docs
                                       else "[가드] 도구를 말로만 부르려 해서 다시 시킴"]}

    # 가드 B: 답에 나온 금액이 사용자 말·도구 결과에 없으면 지어낸 숫자 → 한 번 고치게 한다
    bad = guards.unknown_money(content, evidence)
    if bad and not state.get("money_checked"):
        listed = ", ".join(f"{v:,}원" for v in bad[:5])
        fix = (f"답에 도구 결과에 없는 금액이 있습니다: {listed}. 사용자가 묻지 않은 내용이면 그 부분을 통째로 빼고, "
               f"필요한 금액이면 알맞은 도구(예: 예산은 plan_budget)를 호출해 계산하세요. "
               f"사과하거나 '수정하겠다'는 말 없이 고친 답만 쓰세요.")
        return {**update, "messages": messages + [{"role": "user", "content": fix}], "money_checked": True, "calls": RETRY,
                "log": state["log"] + [f"[가드] 근거 없는 금액 발견({listed}) → 다시 시킴"]}

    # 최종 답. 고치게 했는데도 근거 없는 금액이 남아 있으면 → 그 줄을 코드가 뺀다
    log = state["log"]
    if bad:
        kept = [ln for ln in content.splitlines() if not guards.unknown_money(ln, evidence)]
        removed = len(content.splitlines()) - len(kept)
        content = "\n".join(kept) + "\n\n(근거를 확인할 수 없는 금액이 든 문장은 뺐어요.)"
        log = log + [f"[가드] 검증 안 된 금액이 든 줄 {removed}개 삭제"]
    return {**update, "answers": state.get("answers", []) + [[spec["name"], content.strip()]],
            "log": log + [f"[{spec['name']} 답변] {content.strip()[:300]}"]}


# ── ④ 사람 확인 (Human-in-the-loop) ─────────────────────────────────
def confirm(state: State):
    """상품 비교 조건을 보여 주고 사용자의 '확인/수정'을 기다린다."""
    call = next(c for c in state["calls"] if c.get("name") in NEED_CONFIRM)
    decision = interrupt({"tool": call["name"], "args": call.get("arguments") or {}})   # ⏸ 여기서 멈춤
    if decision.get("ok"):
        return {"log": state["log"] + ["[확인] 사용자가 조건을 승인했습니다"]}
    # 사용자가 조건을 고쳤다 → 실행하지 않고, 고친 내용을 모델에게 알려 다시 요청하게 한다
    msgs = state["messages"] + [{"role": "tool", "tool_name": c.get("name"),
                                 "content": "[실행 안 함] 사용자가 조건을 확인하지 않았습니다."} for c in state["calls"]]
    msgs.append({"role": "user", "content": f"조건을 이렇게 바꿀게요: {decision.get('text', '')}"})
    return {"messages": msgs, "calls": [], "log": state["log"] + [f"[수정] 사용자 수정: {decision.get('text', '')}"]}


# ── ⑤ 도구 실행 ────────────────────────────────────────────────────
def run_tools(state: State):
    """도구 실행은 우리 코드가. 지금 에이전트에게 허락된 도구만, 사용자가 말한 값으로만 실행한다."""
    allowed = set(AGENTS[state["active"]]["tools"])
    messages, log = list(state["messages"]), list(state["log"])
    user_text = " ".join([state["question"]] + [m["content"] for m in state.get("history", []) if m["role"] == "user"])
    tool_text = " ".join([m.get("content") or "" for m in messages if m["role"] == "tool"]
                         + [a for _, a in state.get("answers", [])])
    for c in state["calls"]:
        name, args = c.get("name"), c.get("arguments") or {}
        problem = guards.check_user_values(name, args, user_text, tool_text)
        if name not in allowed:                                  # 권한 가드
            result = f"[에러] {name} 은(는) 이 담당자가 쓸 수 없는 도구입니다. 사용 가능: {list(allowed)}"
        elif problem:                                            # 값 지어내기 가드
            result = problem
        else:
            try:
                result = execute_tool(name, args)
            except Exception as e:
                result = f"[도구 실행 오류] {e}. 인자 형식을 확인하세요."
        via = " (via MCP)" if config.TOOL_BACKEND == "mcp" else ""
        log += [f"[Function Call] {name}{via}", f"[Parameters] {args}", f"[Output] {result[:700]}"]
        messages.append({"role": "tool", "tool_name": name, "content": result})
    return {"messages": messages, "calls": [], "log": log}


def finish(state: State):
    """반복 한도를 넘었는데 답이 없으면 안내 문구를 남긴다."""
    if state.get("calls"):
        name = AGENTS[state["active"]]["name"]
        return {"calls": [], "answers": state.get("answers", []) + [[name, "도구 호출이 너무 많아 중단했어요. 질문을 조금 더 구체적으로 해 주세요."]]}
    return {}


# ── 갈림길 (조건부 엣지) ───────────────────────────────────────────
def after_router(state: State):
    return "report_plan" if state["route"] == "report" else "start_agent"


def after_agent(state: State):
    calls = state.get("calls") or []
    if calls == RETRY:
        return "agent"
    if not calls or state["steps"] >= config.MAX_ITERS:          # 최종 답 또는 반복 한도 초과
        return "next"
    allowed = set(AGENTS[state["active"]]["tools"])
    gated = any(c.get("name") in NEED_CONFIRM and c.get("name") in allowed for c in calls)
    return "confirm" if gated else "tools"                       # 권한 없는 도구는 확인 없이 tools 에서 거절된다


def after_confirm(state: State):
    return "tools" if state.get("calls") else "agent"


def next_or_end(state: State):
    return "start_agent" if state.get("queue") else END


# ── 그래프 조립 ────────────────────────────────────────────────────
def build_graph():
    g = StateGraph(State)
    g.add_node("router", router)
    g.add_node("start_agent", start_agent)
    g.add_node("agent", agent_step)
    g.add_node("confirm", confirm)
    g.add_node("tools", run_tools)
    g.add_node("next", finish)
    g.add_node("report_plan", report_plan)
    g.add_node("report_confirm", report_confirm)
    g.add_node("report_run", report_run)

    g.add_edge(START, "router")
    g.add_conditional_edges("router", after_router, ["start_agent", "report_plan"])
    # 채팅 에이전트 경로
    g.add_edge("start_agent", "agent")
    g.add_conditional_edges("agent", after_agent, ["agent", "confirm", "tools", "next"])
    g.add_conditional_edges("confirm", after_confirm, ["tools", "agent"])
    g.add_edge("tools", "agent")
    g.add_conditional_edges("next", next_or_end, ["start_agent", END])
    # 📊 리포트 경로
    g.add_conditional_edges("report_plan", after_report_plan, ["report_confirm", END])
    g.add_conditional_edges("report_confirm", after_report_confirm, ["report_run", "report_plan"])
    g.add_edge("report_run", END)
    return g.compile(checkpointer=InMemorySaver())             # 체크포인터: interrupt 후 이어서 실행하려면 필요


GRAPH = build_graph()
