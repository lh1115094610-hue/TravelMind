"""验证代码拼出来的行程正文和预算表，以及推送节奏怎么算（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.itinerary_render import _render_itinerary_body, render_plan
from app.utils.logger import app_logger

DAYS = [
    {"day": 1, "city": "杭州",
     "morning": ["09:30 乘 G39 抵达杭州东站后寄存行李，步行至武林广场一带逛逛，适应节奏"],
     "noon": ["12:00 知味观（延安路店）小笼和猫耳朵，人均约 60 元，排队约 20 分钟"],
     "afternoon": ["14:00 西湖断桥到平湖秋月一段环湖步行，建议停留 3 小时，免费"],
     "evening": ["18:30 湖滨银泰晚餐后看音乐喷泉，19:00 和 20:00 各一场"],
     "tips": ["西湖景区不收门票，雷峰塔等单点收费，建议提前在官方小程序购票"]},
    {"day": 2, "city": "杭州",
     "morning": ["09:00 灵隐寺飞来峰造像，门票 45 元 + 香火券 30 元，建议停留 3 小时"],
     "noon": ["12:30 灵隐素面馆一碗素面，人均约 35 元，饭后在景区内休息"],
     "afternoon": ["15:00 龙井村茶园步道慢走，可在茶农家喝一杯明前龙井，人均 50 元"],
     "evening": ["18:00 河坊街夜市小吃，葱包桧、定胜糕都值得试，人均约 50 元"],
     "tips": ["灵隐寺需先买飞来峰门票再买寺院门票，两张票分开卖，别只买一张"]},
    {"day": 3, "city": "杭州",
     "morning": ["09:00 中国丝绸博物馆免费参观，需提前一天预约，建议停留 2 小时"],
     "noon": ["11:30 玉鸟集一带简餐，人均约 70 元，饭后前往车站"],
     "afternoon": ["14:05 乘 G40 回北京，提前 1 小时到站取票安检，按已确认班次乘车返程"],
     "evening": [],
     "tips": ["杭州东站进站口较多，G40 在西广场进站，预留 20 分钟找站台"]},
]
BUDGET = {"transport": 2400.0, "accommodation": 1200.0, "food": 900.0, "attractions": 1200.0,
          "attractions_source": "estimated", "misc": 600.0, "total": 6300.0}
REQ = {"adult_count": 2, "children_count": 0, "travel_days": 3, "budget_max": 4000}
LEGS = ["北京→杭州 G39 08:05-13:35 二等座538.5元", "杭州→北京 G40 14:05-19:38 二等座538.5元"]
HOTELS = ["杭州 全季酒店(西湖店) 约400元/晚"]


def main() -> None:
    """先看推送节奏，再拼一份完整正文，最后看只有一段有票价时交通费那行怎么写"""
    for length in (12, 200, 2000, 5000):
        app_logger.info("正文 {:>4} 字 → 每次发 {} 个字，间隔 {} 秒", length, *render_plan(length))
    app_logger.info("不控速（cps=0）：{}", render_plan(2000, cps=0))

    full = _render_itinerary_body(DAYS, BUDGET, REQ, LEGS, HOTELS,
                                  leg_prices={"北京→杭州": 538.5, "杭州→北京": 538.5})
    app_logger.info("拼出来 {} 字，正文如下：\n{}", len(full), full)

    partial = _render_itinerary_body(DAYS, BUDGET, REQ, LEGS, HOTELS,
                                     leg_prices={"北京→杭州": 538.5})
    app_logger.info("只有一段有票价时：{}",
                    [ln for ln in partial.splitlines() if ln.startswith("- **交通费用**")][0])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
