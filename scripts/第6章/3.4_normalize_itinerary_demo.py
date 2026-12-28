"""验证"只补缺的、只删不合法的"：喂一份残缺的行程，看代码补了哪些地方（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.itinerary_tools import _day_city_map, _fix_kind, _normalize_itinerary_days
from app.utils.logger import app_logger

RAW = [
    {"day": 1, "morning": ["09:00 到杭州东站，先去酒店放行李"], "tips": []},
    {"day": 1, "morning": ["重复的第 1 天"]},
    {"day": 5, "morning": ["全程只有 3 天，这天越界了"]},
]

STATE = {"user_requirement": {"departure_city": "北京", "travel_days": 3},
         "selected_destination": "杭州"}


def main() -> None:
    """先算出每天在哪座城，再规范化，最后看补了哪些、各属于哪一类"""
    cities = _day_city_map(STATE)
    app_logger.info("每天在哪座城：{}", cities)
    fixed, fixes = _normalize_itinerary_days(
        RAW, 3, back_text="按已确认班次返程（G40 14:05-19:38 二等座538.5元）", cities=cities,
        home="北京", return_code="G40", back_slot=2, local=False)
    app_logger.info("整理完 {} 天，补了 {} 处", len(fixed), len(fixes))
    for d in fixed:
        app_logger.info("Day {} {}：上午{} 中午{} 下午{} 晚上{} 贴士{}", d["day"], d["city"],
                        len(d["morning"]), len(d["noon"]), len(d["afternoon"]),
                        len(d["evening"]), len(d["tips"]))
    app_logger.info("模型写的那句原样保留：{}", fixed[0]["morning"][0])
    app_logger.info("第 3 天下午（代码补的返程）：{}", fixed[2]["afternoon"][0])
    app_logger.info("第 3 天晚上（返程之后不补）：{}", fixed[2]["evening"])
    app_logger.info("补的地方分类计数：{}", {k: [_fix_kind(f) for f in fixes].count(k)
                                   for k in sorted(set(_fix_kind(f) for f in fixes))})
    for f in fixes[:6]:
        app_logger.info("  {} → {}", f, _fix_kind(f))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
