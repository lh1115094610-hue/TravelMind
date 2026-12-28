"""验证自建天气服务：四天预报、超范围的日期怎么处理、城市名解析不了怎么返回（需 AMAP_API_KEY）"""
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.mcp_core.servers.weather_server import get_weather_forecast
from app.utils.logger import app_logger

forecast = getattr(get_weather_forecast, "fn", get_weather_forecast)


async def main() -> None:
    """正常城市、超范围日期、认不出的城市各查一次"""
    data = json.loads(await forecast("上海"))
    app_logger.info("城市={} 省份={} 预报 {} 天", data["city"], data["province"], len(data["casts"]))
    app_logger.info("一天里有这些字段：{}", sorted(data["casts"][0]))
    far = json.loads(await forecast("上海", "2030-01-01"))
    app_logger.info("日期超出预报范围：筛不到就把全部 {} 天给回来", len(far["casts"]))
    app_logger.info("认不出的城市：{}", json.loads(await forecast("不存在市")))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
