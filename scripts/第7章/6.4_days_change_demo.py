"""验证改天数：只认用户原话；没订过东西的只改天数；订过的回到交通步、旧车次酒店作废；排不下就不改（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.state import CLEAR
from app.services.days_change_service import plan_days_change
from app.utils.logger import app_logger

REQ = {"departure_city": "北京", "destination": "上海、天津", "travel_days": 4, "departure_date": "2026-05-01"}


def state(step: str) -> dict:
    """走到某一步的状态：上海、天津两城 4 天"""
    return {"current_step": step, "user_requirement": dict(REQ), "selected_destination": "上海、天津",
            "selected_transport": "train"}


def main() -> None:
    """同一句\"改成 6 天\"在不同步骤，再看几句不该改或改不了的"""
    for step, text in (("transport_planning", "改成6天"), ("budget_summarization", "改成6天"),
                       ("budget_summarization", "多玩一天"), ("budget_summarization", "只玩3天就行"),
                       ("budget_summarization", "3天的预算是多少"), ("requirement_collection", "改成6天"),
                       ("budget_summarization", "我已按卡片选好车次，改成6天")):
        update, note = plan_days_change(state(step), text)
        if update is None:
            app_logger.info("[{}]「{}」→ 不改；说明：{!r}", step, text, note)
            continue
        cleared = sorted(k for k, v in update.items() if v is None or v == CLEAR)
        app_logger.info("[{}]「{}」→ 天数 {}，回到 {}，作废 {} 个字段，交通方式保留={}", step, text,
                        update["user_requirement"]["travel_days"], update.get("current_step", "（原地）"),
                        len(cleared), "selected_transport" not in update)
        app_logger.info("  说明：{}", note)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
