"""도구 실행 창구 — 에이전트(LangGraph·CrewAI)는 도구를 항상 여기서 부른다.

    config.TOOL_BACKEND == "mcp"   : 🔌 MCP 서버(mcp_server/)에 도구 목록을 묻고 실행을 요청한다 (기본)
                           "local" : tools/alba_tools.py 함수를 직접 실행한다 (MCP 없이 비교·디버그용)
"""
from langchain_core.utils.function_calling import convert_to_openai_tool

from core import config
from tools.alba_tools import ALL_TOOLS

LOCAL_TOOLS = {t.name: t for t in ALL_TOOLS}


def tool_schemas(names):
    """에이전트에게 줄 도구 설명서(JSON). MCP 면 서버가 알려 준 목록에서 이 담당자 몫만 고른다."""
    if config.TOOL_BACKEND == "mcp":
        from mcp_server.client import get_client
        catalog = get_client().list_tools()
        return [catalog[n] for n in names if n in catalog]
    return [convert_to_openai_tool(LOCAL_TOOLS[n]) for n in names]


def execute_tool(name, args):
    """도구 실행 → 결과 글."""
    if config.TOOL_BACKEND == "mcp":
        from mcp_server.client import get_client
        return get_client().call_tool(name, args)
    return str(LOCAL_TOOLS[name].invoke(args))
