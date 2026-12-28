"""前后端共用的事件格式

Agent 这边只管产出事件（一个 dict），不关心是用 SSE 还是别的方式发出去；
发给前端时再由接口层把事件写成 SSE 的一帧：data: {"role", "content", "code"?}

role 的取值是和前端约定好的，两边都不能自己改名。
"""
from typing import Any, TypedDict


class AgentEvent(TypedDict):
    """一条事件"""
    role: str
    content: Any
    code: int | None


ROLE_ASSISTANT = "assistant"
ROLE_SKILLS = "skills"
ROLE_SKILL_UI = "skill_ui"
ROLE_ITINERARY = "itinerary_plans"
ROLE_DONE = "done"
ROLE_ERROR = "error"
ROLE_END = "end"


def make_event(role: str, content: Any = None, code: int | None = None) -> AgentEvent:
    """拼一条事件"""
    return {"role": role, "content": content, "code": code}
