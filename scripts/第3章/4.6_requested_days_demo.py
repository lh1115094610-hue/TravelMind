"""验证从用户原话里取新天数、取点名要去的城市（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.intent import mentions_day, named_cities, pending_answer, requested_days, wants_new_destination
from app.utils.logger import app_logger

DAY_TEXTS = ["改成5天", "天数改为 6", "多玩一天", "缩短两天", "只玩3天就行",
             "3天的预算是多少", "第二天想去西湖", "十二天太长了"]

CITY_TEXTS = ["我想换地方了，想去石家庄", "想去北京和天津", "从北京出发，想去马鞍山",
              "上海就不去了，改去苏州", "也想去苏州", "上海和苏州哪个好",
              "晚上去南京东路逛逛", "沿着苏州河散步"]

ANSWERS = ["加吧", "那就换", "后者", "不加了", "第5天改成去石家庄"]


def main() -> None:
    """天数八句、城市八句、回答五句，各扫一遍"""
    for text in DAY_TEXTS:
        app_logger.info("现在 4 天，「{}」→ {}", text, requested_days(text, 4))
    for text in CITY_TEXTS:
        app_logger.info("「{}」→ 点名的城市 {}，在说要去哪={}", text,
                        named_cities(text, "北京"), wants_new_destination(text))
    for text in ANSWERS:
        app_logger.info("问过加还是换，「{}」→ {!r}，在说某一天={}", text, pending_answer(text), mentions_day(text))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
