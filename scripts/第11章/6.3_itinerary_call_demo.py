"""验证生成逐日行程前后的两件小事：每天在哪座城、模型调用那一行耗时日志怎么读（纯逻辑，不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.services.express_planning_service import _day_cities, _log_itinerary_call
from app.utils.logger import app_logger


def main() -> None:
    """三种行程看每天在哪座城；再造三种模型返回，看耗时日志和 finish_reason"""
    for dest, days in (("上海", 3), ("天津、上海", 4), ("北京、天津", 5)):
        req = SimpleNamespace(departure_city="北京", destination=dest, travel_days=days)
        app_logger.info("{} {} 天：{}", dest, days, _day_cities(req))
    normal = SimpleNamespace(tool_calls=[{"args": {"days": [{"day": 1, "morning": ["09:00 「外滩」" * 20]}]}}],
                             usage_metadata={"output_tokens": 1800}, response_metadata={"finish_reason": "tool_calls"})
    cut = SimpleNamespace(tool_calls=[], invalid_tool_calls=[{"args": '{"days": [{"day": 1, "morning": ["09:00 外'}],
                          usage_metadata={"output_tokens": 8192}, response_metadata={"finish_reason": "length"})
    bare = SimpleNamespace()
    for label, res, sec in (("正常", normal, 42.0), ("写到上限被截断", cut, 186.0), ("什么都拿不到", bare, 3.0)):
        app_logger.info("{} → finish_reason={}", label, _log_itinerary_call(res, sec))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
