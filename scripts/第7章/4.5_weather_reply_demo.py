"""验证天气两条路：用户直接问天气、目的地步按行程日期补天气（需 AMAP_API_KEY 和 MCP）"""
import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.weather_reply import _weather_blocks, try_weather_query
from app.utils.logger import app_logger


async def main() -> None:
    """问一座城、问一座不存在的城、再按行程日期取两座城的天气块"""
    app_logger.info("问「明天上海天气怎么样」：\n{}", await try_weather_query("明天上海天气怎么样"))
    app_logger.info("问「不存在市天气」：{}", await try_weather_query("不存在市天气怎么样"))
    app_logger.info("不是问天气的返回：{}", await try_weather_query("帮我规划一下行程"))
    start = (date.today() + timedelta(days=1)).isoformat()
    blocks = await _weather_blocks(["上海", "杭州"], start, 3)
    for city, text in blocks:
        app_logger.info("{} 的天气块：\n{}", city, text)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
