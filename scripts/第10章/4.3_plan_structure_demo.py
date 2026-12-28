"""验证清单怎么从逐日结构拼出来：每条行程变成一个景点、「」里的字当标题、标题用经过的城市（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.itinerary_plan_service import _plan_from_structure, _spot_from_text
from app.utils.logger import app_logger

DAYS = [
    {"day": 1, "city": "上海", "morning": ["09:00 「外滩」沿江步行到外白渡桥，免费，建议停留 2 小时"],
     "noon": ["12:00 「南翔馒头店」小笼包，人均约 60 元"], "afternoon": [],
     "evening": ["18:04 乘「G31 上海→天津」出发，22:58 到达天津，二等座626元"]},
    {"day": 2, "city": "天津", "morning": ["09:00 天津之眼摩天轮，门票 70 元"],
     "noon": ["自由安排：午餐在天津就近选一家本地口碑餐馆，避开景点门口的高价店"],
     "afternoon": ["13:40 南市食品街吃耳朵眼炸糕，人均 30 元"], "evening": []},
]


def main() -> None:
    """先看几条文字各被拆成什么，再拼一整份清单"""
    for text in ("09:00 「外滩」沿江步行到外白渡桥", "09:00 天安门广场观升旗（提前 1 小时到）",
                 "13:40 南市食品街吃耳朵眼炸糕，人均 30 元", "自由安排：午餐在天津就近选一家本地口碑餐馆"):
        app_logger.info("「{}」→ 标题 {!r}", text, _spot_from_text(text).toponym)
    plan = _plan_from_structure(DAYS)
    app_logger.info("清单标题：{}；{} 天", plan.title, len(plan.itinerary_list))
    for day in plan.itinerary_list:
        app_logger.info("  {}：{}", day.day, [(it.time, [s.toponym for s in it.scenic_spots_list]) for it in day.itinerary])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
