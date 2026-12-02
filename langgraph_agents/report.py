"""📊 월간 리포트 갈림길 — 값 모으기 → (빠지면 되묻기) → ⏸ 사람 확인 → 👥 CrewAI 팀 실행.

graph.py 의 router 가 '리포트' 요청을 보면 이 세 노드로 보낸다.
"""
import re

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END
from langgraph.types import interrupt


def _last(pattern, text, cast=int):
    """text 에서 pattern 의 마지막 일치를 숫자로 ('만/천' 단위 처리). 없으면 None."""
    found = list(re.finditer(pattern, text))
    if not found:
        return None
    g = found[-1].groupdict()
    v = float(g["n"].replace(",", "")) * {"만": 10000, "천": 1000}.get(g.get("u") or "", 1)
    return cast(v)


def extract_report_params(text):
    """대화 글에서 리포트 입력값을 정규식으로 찾는다. 모델에게 맡기지 않는다 (값 지어내기 방지)."""
    p = {"hourly_wage": _last(r"시급\s*(?P<n>\d[\d,]*)\s*(?P<u>만|천)?\s*원", text),
         "hours_per_week": _last(r"주\s*(?P<n>\d+(?:\.\d+)?)\s*시간", text, float),
         "fixed_costs": _last(r"(?:고정비|월세)\s*(?:가|는|은)?\s*(?P<n>\d[\d,]*)\s*(?P<u>만|천)?\s*원", text),
         "age": _last(r"(?:만\s*)?(?P<n>\d{2})\s*(?:살|세)", text),
         "months": _last(r"(?P<n>6|12|24)\s*개월", text),
         "tax_33": bool(re.search(r"3\.3|떼고|떼|공제", text))}
    day, days = _last(r"하루\s*(?P<n>\d+(?:\.\d+)?)\s*시간", text, float), _last(r"주\s*(?P<n>\d)\s*일", text)
    if p["hours_per_week"] is None and day and days:             # "하루 4시간, 주 5일" → 20시간
        p["hours_per_week"] = day * days
    return p


# ── 노드 ───────────────────────────────────────────────────────────
def report_plan(state):
    """① 리포트에 필요한 값을 대화에서 모은다. 빠졌으면 되묻고 끝낸다."""
    text = " ".join([m["content"] for m in state.get("history", []) if m["role"] == "user"] + [state["question"]])
    p = extract_report_params(text)
    missing = [name for key, name in (("hourly_wage", "시급"), ("hours_per_week", "주 근무시간")) if not p[key]]
    log = state["log"] + [f"[Report] 찾은 값: { {k: v for k, v in p.items() if v} }"]
    if missing:
        ask = (f"📊 월간 재무 리포트를 만들려면 **{', '.join(missing)}**이 필요해요.\n"
               "예) 시급 10320원, 주 20시간, 월세 40만원, 23살 (고정비·나이는 선택)")
        return {"report_params": None, "answers": [["📊 월간 리포트", ask]], "log": log + ["[Report] 값 부족 → 되묻기"]}
    return {"report_params": p, "log": log}


def report_confirm(state):
    """② ⏸ 사람 확인 — 1분쯤 걸리는 작업이라 조건을 보여 주고 승인받는다."""
    decision = interrupt({"kind": "report", "args": state["report_params"]})
    if decision.get("ok"):
        return {"log": state["log"] + ["[확인] 리포트 조건 승인 → CrewAI 팀 실행"]}
    # 수정: 고친 내용을 질문 뒤에 붙여 다시 값을 찾는다
    return {"question": state["question"] + " " + decision.get("text", ""), "report_params": None,
            "log": state["log"] + [f"[수정] {decision.get('text', '')}"]}


PROGRESS = {}          # thread_id → 진행 문구 리스트. 화면(app.py)이 리포트를 기다리는 동안 읽어서 보여 준다


def report_run(state, config: RunnableConfig):
    """③ 👥 CrewAI 팀(분석가 → 리서처 → 검토자)이 리포트를 쓴다. 숫자는 MCP 서버가 미리 계산."""
    from crewai_report.crew import run_report               # 무거워서 처음 필요할 때 불러온다 (앱 시작 때 미리 불러 둠)
    steps = PROGRESS.setdefault(config["configurable"]["thread_id"], [])
    text, crew_log = run_report(state["report_params"], on_step=steps.append)
    return {"answers": [["📊 월간 리포트", text]], "log": state["log"] + crew_log + ["[Report] 완료"]}


# ── 갈림길 ─────────────────────────────────────────────────────────
def after_report_plan(state):
    return "report_confirm" if state.get("report_params") else END


def after_report_confirm(state):
    return "report_run" if state.get("report_params") else "report_plan"


def describe_report_args(a):
    """확인 질문에 보여 줄 조건 한 줄."""
    cond = [f"시급 {a['hourly_wage']:,}원", f"주 {a['hours_per_week']:g}시간",
            f"고정비 {a['fixed_costs']:,}원" if a.get("fixed_costs") else "고정비 없음",
            f"만 {a['age']}세" if a.get("age") else "나이 모름",
            "3.3% 공제" if a.get("tax_33") else "공제 없음", f"적금 {a.get('months') or 12}개월"]
    return " · ".join(cond)
