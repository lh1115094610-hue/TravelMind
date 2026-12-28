"""验证并发查上下文：两城 4 天要发哪些查询、每段哪天、每座城住几晚，一项失败不拖累别的（顶替 MCP 工具，不联网）"""
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.core import trip_schedule
from app.services import express_planning_service
from app.services.express_planning_service import ExpressRequirement, _collect_context
from app.tools import mcp_tools
from app.utils.logger import app_logger

for _name in ("_build_legs", "_split_cities", "_stay_nights", "ordered_play_cities"):
    setattr(express_planning_service, _name, getattr(trip_schedule, _name))

CALLS: list = []


class FakeTool:
    """顶替一个 MCP 工具：记下调用参数；天津的酒店故意报错，其余返回一小段文字"""

    def __init__(self, name: str, schema: dict | None = None):
        """name 是工具名，schema 给票价工具用"""
        self.name, self.args_schema = name, schema or {}

    async def ainvoke(self, args: dict):
        """记下参数，按需报错"""
        CALLS.append((self.name, args))
        if self.name == "searchHotels" and args.get("place") == "天津":
            raise RuntimeError("酒店服务超时")
        return [{"type": "text", "text": f"{self.name} 的结果"}]


async def tools_of(*tools):
    """把几个假工具包成和 get_*_tools 一样的协程"""
    return list(tools)


class Stream:
    """顶替事件流：只打印推了什么"""

    def push(self, event) -> None:
        """打一行"""
        app_logger.info("推给前端：{}", event["content"].strip())


async def main() -> None:
    """北京出发，天津、上海两城 4 天，高铁和航班都勾"""
    price_schema = {"properties": {"dep_city": {}, "arr_city": {}, "dep_date": {}}}
    mcp_tools.get_train_tools = lambda: tools_of(FakeTool("get-tickets"))
    mcp_tools.get_flight_tools = lambda: tools_of(FakeTool("searchFlightsByDepArr"), FakeTool("getFlightPriceByCities", price_schema))
    mcp_tools.get_hotel_tools = lambda: tools_of(FakeTool("searchHotels"))
    mcp_tools.get_weather_tools = lambda: tools_of(FakeTool("get_weather_forecast"))
    req = SimpleNamespace(departure_city="北京", destination="天津、上海", departure_date="2026-05-01", travel_days=4,
                          adult_count=2, children_count=0, transport_types=["train", "flight"], accommodation_types=["economy_hotel"])
    ctx = await _collect_context(req, Stream())
    app_logger.info("城市={} 交通段={}", ctx["_cities"], ctx["_legs"])
    for name, args in CALLS:
        brief = {k: v for k, v in args.items() if k in ("date", "fromStation", "toStation", "dep", "arr", "dep_city", "arr_city", "dep_date", "place", "city", "checkInParam")}
        app_logger.info("  {:<24} {}", name, json.dumps(brief, ensure_ascii=False))
    app_logger.info("查回来的 key：{}", sorted(k for k in ctx if not k.startswith("_")))
    app_logger.info("天津酒店报错以后：{!r}；上海酒店照常：{!r}", ctx["hotel_0"], ctx["hotel_1"])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
