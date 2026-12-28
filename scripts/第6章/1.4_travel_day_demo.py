"""验证交通日：按已确认班次的时刻定每个时段写不写、在哪座城写，模型写错的班次条目换成代码写的（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.trip_schedule import day_frames
from app.tools.itinerary_tools import _apply_frames, _slot_plan, frame_prompt_lines
from app.utils.logger import app_logger

STATE = {"user_requirement": {"departure_city": "上海", "travel_days": 3, "departure_date": "2026-05-01"},
         "selected_destination": "天津",
         "leg_selections": {"上海→天津": "G31 18:04-22:58 二等座626元", "天津→上海": "G30 09:57-14:40 二等座626元"}}

DAY1 = {"day": 1, "city": "天津",
        "morning": ["09:00 乘 G31 前往天津，车上休息"],
        "noon": ["12:00 在上海「南翔馒头店」吃小笼，人均约 50 元，饭后回家拿行李"],
        "afternoon": ["15:00 在上海「武康路」散步拍照，17:00 出发去虹桥站"],
        "evening": ["20:00 天津「海河」夜景游船，票价约 100 元"]}


def main() -> None:
    """先看两天的时段安排，再看提示词里那几行，最后看第 1 天被代码整理成什么样"""
    frames = day_frames(STATE)
    for day in sorted(frames):
        plan = _slot_plan(frames[day], "上海")
        app_logger.info("第 {} 天：need={} city={} 班次放在时段 {}", day, plan["need"], plan["city"],
                        [i for i, legs in plan["fixed"].items() if legs])
    for line in frame_prompt_lines(frames, "上海"):
        app_logger.info("提示词：{}", line)
    days, fixes = _apply_frames([DAY1], frames, "上海")
    for key in ("morning", "noon", "afternoon", "evening"):
        app_logger.info("整理后 {}：{}", key, days[0][key])
    app_logger.info("记下的改动：{}", fixes)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
