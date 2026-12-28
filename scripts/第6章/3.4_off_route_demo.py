"""验证路线检查：行程里写到路线外城市的，第一次退回、第二次删掉；用户提过的城市被拦下时要说一声（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from langchain_core.messages import HumanMessage, ToolMessage

from app.tools.itinerary_tools import _drop_off_route, _off_route, off_route_note
from app.utils.logger import app_logger

CITIES = ["上海", "上海", "天津", "天津"]

DAYS = [
    {"day": 2, "city": "上海", "afternoon": ["15:00 「南京东路」步行街逛逛，人均约 80 元",
                                            "17:00 前往苏州，看「平江路」夜景"]},
    {"day": 3, "city": "石家庄", "morning": ["09:00 「正定古城」看隆兴寺"]},
    {"day": 4, "city": "天津", "noon": ["12:00 「狗不理」包子，人均约 60 元"]},
]


def main() -> None:
    """先查路线外的天，再按第二次提交的做法删掉，最后看用户提过石家庄时的说明"""
    off = _off_route(DAYS, CITIES, {}, "北京", 4)
    for x in off:
        app_logger.info("第 {} 天：整天写错的城市={!r} 个别条目={} 涉及={}", x["day"], x["city"], x["items"], x["names"])
    days, fixes = _drop_off_route(DAYS, off, CITIES)
    app_logger.info("删完：{}", fixes)
    app_logger.info("第 3 天改成：city={} morning={}", days[1]["city"], days[1]["morning"])
    msgs = [HumanMessage(content="第 3 天想去石家庄看看"),
            ToolMessage(content="✅ 已接收 4 天行程结构。路线外城市：苏州、石家庄。", tool_call_id="a",
                        name="submit_itinerary_body_tool")]
    app_logger.info("给用户的说明：{}", off_route_note(msgs))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
