"""验证换目的地：目的地步直接改；过了目的地步说清加还是换就回到目的地步，没说清先问一句，上一轮问过就按回答处理（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.destination_wish_service import plan_destination_change, plan_destination_wish
from app.utils.logger import app_logger

REQ = {"departure_city": "北京", "destination": "上海、天津", "travel_days": 4}


def at(step: str, **extra) -> dict:
    """某一步的状态；过了目的地步的已经确认了上海、天津"""
    s = {"current_step": step, "user_requirement": dict(REQ)}
    if step != "destination_recommendation":
        s["selected_destination"] = "上海、天津"
    return {**s, **extra}


def main() -> None:
    """目的地步三句、过了目的地步五句"""
    for text in ("我想换地方了，想去石家庄", "也想去苏州", "上海和苏州哪个好"):
        update = plan_destination_wish(at("destination_recommendation"), text)
        app_logger.info("[目的地步]「{}」→ {}", text,
                        update["user_requirement"]["destination"] if update else "不改")
    asked = at("itinerary_generation", pending_destination={"cities": ["石家庄"]})
    for state, text in ((at("itinerary_generation"), "我想去河北石家庄玩了"),
                        (at("itinerary_generation"), "把石家庄也加上"),
                        (at("itinerary_generation"), "把第5天改成去石家庄"),
                        (asked, "加吧"), (asked, "多玩2天吧"), (asked, "算了不去了")):
        update, note, ask = plan_destination_change(state, text)
        dest = ((update or {}).get("user_requirement") or {}).get("destination")
        app_logger.info("[行程步{}]「{}」→ 先问={} 新目的地={!r} 回到={}", "·问过" if state is asked else "", text, ask,
                        dest, (update or {}).get("current_step"))
        if note:
            app_logger.info("  说：{}", note)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
