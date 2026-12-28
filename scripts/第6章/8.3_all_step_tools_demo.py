"""验证工具总表是从各步骤合出来的：按名字去重，查车票的工具不在表里（需 .env；MCP 不在线也能跑）"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.agents.handoffs.step_config import get_step_config
from app.agents.handoffs.travel_agent import _all_step_tools
from app.utils.logger import app_logger


async def main() -> None:
    """合之前有多少、合之后有多少，再确认几个敏感的工具名在不在表里"""
    config = await get_step_config()
    before = sum(len(cfg["tools"]) for cfg in config.values())
    tools = _all_step_tools(config)
    names = [t.name for t in tools]
    app_logger.info("各步骤加起来 {} 个，按名字去重后 {} 个", before, len(names))
    app_logger.info("总表：{}", names)
    for name in ("get-tickets", "searchHotels", "searchFlightsByDepArr", "maps_direction_driving"):
        app_logger.info("模型能调到 {} 吗：{}", name, name in names)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
