"""로컬 LLM(Ollama) 호출 — 모든 에이전트가 같이 쓰는 부품.

    ollama_chat(messages, tools)  모델에게 대화 + 도구 설명서를 보내고 답(메시지)을 받는다
    get_tool_calls(msg)           모델 답에서 '도구 호출 요청'을 꺼낸다
    strip_think(msg)              답에 섞인 <think>…</think> 생각 과정을 지운다
"""
import json
import re

import requests

from core import config


def ollama_chat(messages, tools=None):
    """Ollama /api/chat 호출 → 모델의 메시지 dict ({role, content, tool_calls?})"""
    payload = {"model": config.CHAT_MODEL, "messages": messages, "stream": False,
               "options": {"temperature": 0,                  # 0 = 같은 질문엔 같은 답 (시연 안정성)
                           "num_ctx": config.NUM_CTX}}        # 문서·도구 설명이 잘리지 않게 문맥 길이 지정
    if config.THINK is not None:
        payload["think"] = config.THINK                       # qwen3 의 '생각 모드' 끄기 (느려지고 답이 길어짐)
    if tools:
        payload["tools"] = tools
    res = requests.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=180)
    res.raise_for_status()
    return res.json()["message"]


def strip_think(msg):
    """혹시 답에 <think>...</think> 생각 과정이 섞여 나오면 지운다 (사용자에게는 결론만)."""
    msg["content"] = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.DOTALL).strip()
    return msg


TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL)


def get_tool_calls(msg):
    """모델 메시지에서 도구 호출 요청을 꺼낸다 → [{"name", "arguments"}]
    정상: Ollama 가 tool_calls 필드로 준다. 예비: 일부 모델은 본문에 <tool_call>{...}</tool_call> 글자로 쓴다."""
    calls = [{"name": c["function"]["name"], "arguments": c["function"].get("arguments") or {}}
             for c in msg.get("tool_calls") or []]
    if not calls:
        for m in TOOL_CALL_RE.finditer(msg.get("content") or ""):
            try:
                calls.append(json.loads(m.group(1)))
            except json.JSONDecodeError:
                pass
    for c in calls:                                           # 인자가 문자열 JSON 으로 오는 모델 대비
        if isinstance(c.get("arguments"), str):
            try:
                c["arguments"] = json.loads(c["arguments"])
            except json.JSONDecodeError:
                c["arguments"] = {}
    return calls


# 실제 테스트에서 발견: 모델이 "검색해보겠습니다"라고 말만 하고 도구를 부르지 않고 끝내는 경우가 있었다.
# → 이런 답이 나오면 에이전트가 한 번 재촉한다 (langgraph_agents/graph.py 의 agent_step).
PROMISE_RE = re.compile(r"(검색|찾아|확인|계산)\s*(해\s*)?(보겠|볼게|하겠|할게)")
