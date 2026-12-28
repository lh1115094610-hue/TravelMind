"""验证存清单之前的检查：空的、没条目的、天数不对的都不许存，免得把上一版好清单盖掉（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.itinerary_plan_service import _plan_defect, _plan_from_structure
from app.utils.logger import app_logger

GOOD = [{"day": 1, "city": "上海", "morning": ["09:00 「外滩」沿江步行"]},
        {"day": 2, "city": "上海", "morning": ["09:00 「豫园」门票 40 元"]}]


def main() -> None:
    """四种清单各查一次"""
    for label, days, expect in (("正常 2 天", GOOD, 2), ("空的", [], 0), ("2 天但一条都没有", [{"day": 1}, {"day": 2}], 2),
                                ("天数不对", GOOD[:1], 2)):
        app_logger.info("{}：{!r}", label, _plan_defect(_plan_from_structure(days), expect) or "可以存")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
