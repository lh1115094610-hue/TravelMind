"""验证住宿怎么接上状态机：每座城哪天入住哪天退房、查询参数、有没有候选、卡片上面那段话、选完去哪一步（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace as NS

from app.capabilities.hotel_multi_segment.hotel_flow import (
    _any_has_candidates, _next_step, _segments, _stay_windows, build_lead_text, hotel_card_mode)
from app.utils.logger import app_logger


def state(dest: str, days: int, **req) -> dict:
    """北京出发、5 月 1 日走，去哪、玩几天"""
    r = {"departure_city": "北京", "departure_date": "2026-05-01", "travel_days": days, **req}
    return {"user_requirement": r, "selected_destination": dest}


def main() -> None:
    """四种行程算住宿窗口，再看参数、候选判断、提示语和下一步"""
    for dest, days in (("上海", 3), ("天津、上海", 4), ("天津、上海", 6), ("北京", 2)):
        app_logger.info("{} {} 天：{}", dest, days, _stay_windows(state(dest, days)))
    s = state("天津、上海", 4, adult_count=2, children_count=1, accommodation_types=["star_hotel"])
    app_logger.info("查询参数：{}", [(x.city, x.guestCount, x.priceLevel) for x in _segments(s)])
    app_logger.info("日期不对能发卡片吗：{}", hotel_card_mode(state("上海", 3, departure_date="五一")))
    one_brand = NS(segments=[NS(hotel_list=[1], brand_list=[]), NS(hotel_list=[], brand_list=[1])])
    app_logger.info("一城门店、一城品牌，算有候选吗：{}", _any_has_candidates(one_brand))
    payload = NS(segments=[NS(city="天津", checkInDate="2026-05-01", checkOutDate="2026-05-03", mode="hotel"),
                           NS(city="上海", checkInDate="2026-05-03", checkOutDate="2026-05-04", mode="brand")])
    app_logger.info("卡片上面那段话：\n{}", build_lead_text(payload).strip())
    app_logger.info("选完去哪：{}；表单没填餐饮：{}", _next_step({"user_requirement": {"food_preferences": ["local"]}}),
                    _next_step({}))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
