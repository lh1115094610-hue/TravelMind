"""验证"哪一条算返程""返程该放哪个时段"这两件事（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.itinerary_tools import _is_return_item, _return_slot, _slot_of_leg
from app.utils.logger import app_logger

LAST_DAY = {
    "morning": ["09:00 在杭州东站附近的城站商圈吃早饭，顺手买点特产"],
    "noon": ["11:30 玉鸟集一带简餐，人均约 70 元，饭后前往车站"],
    "afternoon": ["14:05 乘 G40 回北京，提前 1 小时到站取票安检"],
    "evening": ["晚上返回酒店休息"],
}


def main() -> None:
    """先看每句话算不算返程，再看整天的返程落在第几个时段，最后看班次时刻怎么映射"""
    for text in ("晚上返回酒店休息", "乘 C2602 回北京", "18:00 返程回北京",
                 "傍晚回到市区吃饭", "20:30 抵达北京南站"):
        app_logger.info("{:<20} 算返程={}", text, _is_return_item(text, "北京", "C2602"))
    app_logger.info("末日的返程写在第 {} 个时段（0 上午 1 中午 2 下午 3 晚上）",
                    _return_slot(LAST_DAY, "北京", "G40"))
    for leg in ("C2602 10:05-10:40 二等座54.5元", "CA1501 15:00-17:10",
                "G40 19:30-23:00", "自驾 1213km 12:00", ""):
        app_logger.info("班次「{}」→ 第 {} 个时段", leg, _slot_of_leg(leg))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
