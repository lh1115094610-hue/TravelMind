"""验证推进工具：日期过了拒绝、需求以结构化表单为准、预算档位、多城天数不够不让确认目的地（纯逻辑，读 .env，不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from datetime import date, timedelta
from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.tools.state_transition import _budget_level, record_requirement_tool, select_destination_tool
from app.utils.logger import app_logger

ASK = HumanMessage(content="我想去杭州、苏州旅行，玩 5 天，从北京出发")


def runtime(state: dict) -> SimpleNamespace:
    """假的工具运行时：这几个工具只用到 state 和 tool_call_id"""
    return SimpleNamespace(state=state, tool_call_id="call-demo")


def show(name: str, cmd) -> None:
    """打出这个 Command 改了哪些字段、推进到哪一步、回给模型的第一句话"""
    update = cmd.update
    first = update["messages"][0].content.splitlines()[0].split("。")[0]
    app_logger.info("{} → 改了 {}；current_step={}；回给模型：{}",
                    name, sorted(k for k in update if k != "messages"), update.get("current_step"), first)


def main() -> None:
    """模型传 3 天、没传目的地，前端表单上是 5 天、杭州和苏州"""
    day = (date.today() + timedelta(days=10)).isoformat()
    form = {"departure_city": "北京", "departure_date": day, "travel_days": 5, "destination": "杭州、苏州",
            "budget_min": 2000, "budget_max": 4000, "travel_styles": ["culture"], "transport_types": []}
    base = dict(departure_city="北京", departure_date=day, travel_days=3,
                budget_min=2000, budget_max=4000, travel_styles=["culture"])
    show("日期已经过去了", record_requirement_tool.func(**{**base, "departure_date": "2020-01-01"},
                                                 runtime=runtime({"messages": [ASK]})))

    cmd = record_requirement_tool.func(**base, runtime=runtime({"messages": [ASK], "trip_form": form}))
    show("正常记录", cmd)
    req = cmd.update["user_requirement"]
    app_logger.info("存进状态的需求：天数={} 目的地={} 预算档位={} 成人={}",
                    req["travel_days"], req["destination"], req["budget_level"], req["adult_count"])

    for lo, hi in ((2000, 4000), (3000, 8000), (15000, 0)):
        app_logger.info("人均预算 {}-{} → 档位 {}", lo, hi or "不限", _budget_level(lo, hi))

    short = {"messages": [ASK], "user_requirement": {**req, "travel_days": 3}}
    show("3 天要去两座城", select_destination_tool.func(destination="杭州、苏州", runtime=runtime(short)))
    show("5 天再确认一次", select_destination_tool.func(destination="杭州、苏州", runtime=runtime({"messages": [ASK], "user_requirement": req})))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
