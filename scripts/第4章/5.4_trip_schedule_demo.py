"""验证行程时间表：几座城、至少几天、每城住几晚、每段交通哪天走、住宿费怎么按晚数加权（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.trip_schedule import (
    _expected_legs, _leg_query_date, _stay_nights, booked_nights, day_floor, day_frames, day_shortage_text,
    stay_cost_per_room,
)
from app.utils.logger import app_logger

CASES = [
    ("北京", "上海", 3),
    ("北京", "天津、上海", 4),
    ("北京", "天津、上海", 3),
    ("北京", "北京", 2),
    ("北京", "北京、天津", 4),
    ("北京", "天津、上海", 6),
]

PICKED = {"上海→天津": "G31 18:04-22:58 二等座626元", "天津→上海": "G30 09:57-14:40 二等座626元"}


def main() -> None:
    """每种情况算一遍，再看天数不够的提醒、住宿费，最后看交通日几点走几点到"""
    for dep, dest, days in CASES:
        cities, need = day_floor(dep, dest)
        state = {"user_requirement": {"departure_city": dep, "travel_days": days, "departure_date": "2026-05-01"},
                 "selected_destination": dest}
        legs = _expected_legs(state)
        dated = [f"{leg} {_leg_query_date(state, legs, i)}" for i, leg in enumerate(legs)]
        app_logger.info("{}→{} {} 天：游玩={} 下限={} 每城占几天={} 订几晚={} 交通={}", dep, dest, days, cities,
                        need, _stay_nights(days, len(cities)), booked_nights(days, len(cities)), dated)
    app_logger.info("{}", day_shortage_text(2, 4, 3))
    app_logger.info("石家庄 118、沧州 142，玩 4 天的住宿费：{}", stay_cost_per_room("北京", "石家庄、沧州", 4, {"石家庄": 118, "沧州": 142}))
    app_logger.info("沧州没报价，按有报价的城均价算：{}", stay_cost_per_room("北京", "石家庄、沧州", 4, {"石家庄": 118}))
    state = {"user_requirement": {"departure_city": "上海", "travel_days": 3, "departure_date": "2026-05-01"},
             "selected_destination": "天津", "leg_selections": PICKED}
    for day, legs in day_frames(state).items():
        for leg in legs:
            app_logger.info("第 {} 天 {} {}→{} {} 出发（时段 {}）{} 到达（时段 {}） {}", day, leg["code"], leg["from"],
                            leg["to"], leg["dep"], leg["dep_slot"], leg["arr"], leg["arr_slot"], leg["rest"])
    app_logger.info("自驾那段认不出时刻，不放进来：{}", day_frames({**state, "leg_selections": {"上海→天津": "自驾 1213km 12:00"}}))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
