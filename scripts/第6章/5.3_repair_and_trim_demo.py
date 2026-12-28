"""验证中间件按状态收放工具：确认轮放行并强推、没确认就收走、查满两轮清空、行程步强制提交（需 .env，不连 MCP）"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from app.core.middleware import StepConfigMiddleware
from app.utils.logger import app_logger


def _tools(*names: str) -> list:
    """假工具：中间件只看 .name，不会真的调用"""
    return [SimpleNamespace(name=name) for name in names]


STEP_CONFIG = {
    "destination_recommendation": {
        "prompt": "目的地步（演示用提示词）",
        "tools": _tools("select_destination_tool", "go_back_to_requirement", "update_travel_style_tool",
                        "add_travel_record_tool", "check_current_progress"),
        "requires": ["user_requirement"],
    },
    "itinerary_generation": {
        "prompt": "行程步（演示用提示词）",
        "tools": _tools("submit_itinerary_body_tool", "summarize_budget_tool", "go_back_to_destination",
                        "go_back_to_requirement", "check_current_progress"),
        "requires": ["user_requirement", "selected_destination"],
    },
}

REQ = {"departure_city": "北京", "destination": "杭州", "departure_date": "2026-05-01",
       "travel_days": 3, "adult_count": 2, "children_count": 0, "budget_min": 3000,
       "budget_max": 4000, "budget_level": "comfort", "travel_styles": ["culture"],
       "transport_types": ["train"], "food_preferences": [], "accommodation_types": ["economy_hotel"]}

DEST = {"current_step": "destination_recommendation", "user_requirement": REQ,
        "selected_destination": "杭州"}

ITIN = {"current_step": "itinerary_generation", "user_requirement": REQ,
        "selected_destination": "杭州", "selected_transport": "train",
        "selected_accommodation_types": ["economy_hotel"], "selected_food_types": ["specialty"]}

TWO_ROUNDS = [
    AIMessage("查一下", tool_calls=[{"id": "1", "name": "search_travel_info", "args": {}}]),
    ToolMessage("结果", tool_call_id="1", name="search_travel_info"),
    AIMessage("再查", tool_calls=[{"id": "2", "name": "search_travel_info", "args": {}}]),
    ToolMessage("结果", tool_call_id="2", name="search_travel_info"),
]


class FakeRequest:
    """顶替 ModelRequest：只记下中间件最后换上了什么，不含业务判断"""

    def __init__(self, state: dict):
        """中间件会读 state 和 messages，改完的东西记进 final"""
        self.state = state
        self.messages = list(state["messages"])
        self.final: dict = {}

    def override(self, **kw):
        """中间件调它换提示词、工具表和 tool_choice"""
        self.final.update(kw)
        return self


async def handler(request):
    """顶替真正去调模型的那一步，原样返回请求"""
    return request


async def main() -> None:
    """四种状态各走一遍中间件，看最后给模型的工具表和 tool_choice"""
    middleware = StepConfigMiddleware(STEP_CONFIG)
    cases = [
        ("手动·目的地步·用户说「确认」", {**DEST, "messages": [HumanMessage("确认")]}),
        ("手动·目的地步·用户说「选第二个吧」", {**DEST, "messages": [HumanMessage("选第二个吧")]}),
        ("自动确认·目的地步", {**DEST, "auto_confirm": True, "messages": [HumanMessage("随便你")]}),
        ("手动·目的地步·已连查 2 轮", {**DEST, "messages": [HumanMessage("杭州怎么样"), *TWO_ROUNDS]}),
        ("手动·行程步·还没交行程", {**ITIN, "messages": [HumanMessage("出行程吧")]}),
    ]
    for name, state in cases:
        request = FakeRequest(state)
        await middleware.awrap_model_call(request, handler)
        names = [t.name for t in request.final.get("tools", [])]
        app_logger.info(">>> {}：{} 个工具 {} tool_choice={}",
                        name, len(names), names, request.final.get("tool_choice"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
