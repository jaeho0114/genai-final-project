"""대화 한 명분 — 화면(app.py)과 LangGraph 그래프를 이어 준다.

    process(메시지) → (답, 실행 로그, 확인 대기 여부)
    ⏸ 그래프가 사람 확인에서 멈추면 다음 메시지('응' 또는 수정 내용)로 멈춘 곳부터 이어서 실행한다.
"""
import re
import uuid

from langgraph.types import Command

from core.guards import mask_pii
from langgraph_agents.graph import GRAPH
from langgraph_agents.report import PROGRESS, describe_report_args

YES_RE = re.compile(r"^\s*(응|네|예|넵|ㅇㅇ|ok|오케이|좋아|그래|맞아|확인|진행|yes)", re.IGNORECASE)
PII_WARNING = "⚠ 계좌번호·주민번호 같은 개인정보는 입력하지 마세요. 가린 뒤 처리했어요.\n\n"


def describe_args(args):
    """상품 비교 확인 질문에 보여 줄 조건 한 줄."""
    a = args or {}
    parts = []
    if a.get("monthly_amount"):
        parts.append(f"월 {int(a['monthly_amount']):,}원")
    if a.get("months"):
        parts.append(f"{a['months']}개월")
    if a.get("age"):
        parts.append(f"만 {a['age']}세")
    return " · ".join(parts) or str(a)


def confirm_question(info):
    """⏸ 확인 대기 중일 때 사용자에게 보여 줄 질문."""
    if info.get("kind") == "report":
        return (f"📊 이 조건으로 **월간 재무 리포트**를 만들까요? (CrewAI 팀 3명이 작업 · 1~2분)\n\n"
                f"**{describe_report_args(info['args'])}**\n\n"
                f"맞으면 **확인** 버튼이나 '응', 다르면 바꿀 내용을 적어 주세요. (예: 월세 50만원)")
    return (f"🏦 상품 매칭: 이 조건으로 실제 은행 적금 상품(금융감독원 공시)을 비교할까요?\n\n"
            f"**{describe_args(info.get('args'))}**\n\n"
            f"맞으면 **확인** 버튼이나 '응', 다르면 바꿀 조건을 적어 주세요. (예: 월 5만원으로)")


class GraphConversation:
    """Gradio 한 명(세션)당 하나. thread_id 로 LangGraph 체크포인트를 구분하고, 확인 대기 상태를 기억한다."""

    def __init__(self, keep=8):
        self.thread_id = None        # 첫 질문 때 만든다 (gr.State 가 세션마다 복사해도 서로 다른 id 가 되게)
        self.history = []
        self.keep = keep
        self.pending = False
        self.question = ""

    @property
    def cfg(self):
        if self.thread_id is None:
            self.thread_id = str(uuid.uuid4())
        return {"configurable": {"thread_id": self.thread_id}}

    def progress(self):
        """리포트 작성 중 진행 문구 (화면이 기다리는 동안 0.5초마다 읽는다)."""
        return list(PROGRESS.get(self.cfg["configurable"]["thread_id"], []))

    def process(self, message):
        PROGRESS.pop(self.cfg["configurable"]["thread_id"], None)   # 새 요청마다 진행 문구 초기화
        safe, n_masked = mask_pii(message)                           # 🛡 개인정보는 그래프에 들어가기 전에 가린다
        warn = PII_WARNING if n_masked else ""
        if self.pending:                                           # 확인 질문에 대한 대답이면 → 멈춘 곳부터 이어서
            decision = {"ok": True} if YES_RE.match(safe) else {"ok": False, "text": safe}
            result = GRAPH.invoke(Command(resume=decision), self.cfg)
        else:
            self.question = safe
            result = GRAPH.invoke({"question": safe, "history": self.history, "log": [f"[User Input] {safe}"]}, self.cfg)

        log = result.get("log", [])
        if n_masked:
            log = log + [f"[보안] 개인정보 {n_masked}건을 가린 뒤 처리했습니다."]

        if result.get("__interrupt__"):                            # ⏸ 사람 확인 대기
            self.pending = True
            answer = confirm_question(result["__interrupt__"][0].value)
            return warn + answer, "\n".join(log + ["[⏸ 대기] 사용자 확인을 기다리는 중"]), True

        self.pending = False
        answers = result.get("answers", [])
        answer = answers[0][1] if len(answers) == 1 else "\n\n".join(f"**{n}**\n{a}" for n, a in answers)
        self.history = (self.history + [{"role": "user", "content": self.question},
                                        {"role": "assistant", "content": answer}])[-self.keep:]
        return warn + answer, "\n".join(log), False

    def clear(self):
        self.__init__(self.keep)
