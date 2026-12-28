"""验证预算怎么算：真实票价优先、没有就估、门票写真实票价时说明也跟着变（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.itinerary_tools import submit_itinerary_body_tool, summarize_budget_tool
from app.utils.logger import app_logger

REQ = {"departure_city": "北京", "destination": "杭州", "travel_days": 3,
       "adult_count": 2, "children_count": 0, "budget_max": 4000}

BOOKED = {"user_requirement": REQ, "selected_destination": "杭州",
          "leg_prices": {"北京→杭州": 538.5, "杭州→北京": 538.5},
          "stay_prices": {"杭州": 400.0}}
NOTHING = {"user_requirement": REQ, "selected_destination": "杭州"}


class FakeRuntime:
    """顶替 ToolRuntime：工具只用它拿 state 和 tool_call_id，不含业务判断"""

    def __init__(self, state: dict):
        """工具只读这两样，别的不用准备"""
        self.state = state
        self.tool_call_id = "call_demo"


def main() -> None:
    """选过交通住宿、什么都没选、带真实门票三种情况各算一次，再看多城天数不够时会不会被拦"""
    for label, state in (("选好了交通和住宿", BOOKED), ("什么都没选（全靠估）", NOTHING)):
        b = summarize_budget_tool.func(runtime=FakeRuntime(state)).update["budget"]
        app_logger.info("{}：交通{} 住宿{} 餐饮{} 门票{}（{}） 其他{} 合计{}", label,
                        b["transport"], b["accommodation"], b["food"], b["attractions"],
                        b["attractions_source"], b["misc"], b["total"])

    real = summarize_budget_tool.func(
        attraction_tickets=[{"name": "灵隐寺", "price": 75}, {"name": "雷峰塔", "price": 40}],
        runtime=FakeRuntime(BOOKED))
    app_logger.info("带真实门票：门票{}（{}） 合计{}", real.update["budget"]["attractions"],
                    real.update["budget"]["attractions_source"], real.update["budget"]["total"])
    app_logger.info("工具回给模型的话：\n{}", real.update["messages"][0].content)

    short = {"user_requirement": {**REQ, "travel_days": 3}, "selected_destination": "杭州、苏州"}
    blocked = submit_itinerary_body_tool.func(days=[{"day": 1}], runtime=FakeRuntime(short))
    app_logger.info("两城只给 3 天，提交行程时：{}", blocked.update["messages"][0].content)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
