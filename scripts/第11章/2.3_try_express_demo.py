"""验证走不走快速通道：带了结构化表单时不调模型，没勾自动确认、日期过了、天数不对都交回状态机；交通餐饮的中文写法统一成英文（纯逻辑，无需密钥）"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.express_planning_service import try_express_planning
from app.utils.logger import app_logger

FORM = {"departure_city": "北京", "destination": "上海", "departure_date": "2030-05-01", "travel_days": 3,
        "adult_count": 2, "children_count": 0, "budget_min": 2000, "budget_max": 4000, "auto_confirm": True,
        "transport_types": ["高铁", "飞机"], "food_preferences": ["特色美食", "火锅"], "accommodation_types": [],
        "travel_styles": ["culture"]}


class Stream:
    """顶替事件流：这一步不推任何东西"""

    def push(self, event) -> None:
        """不会被调到"""


async def main() -> None:
    """五张表单各问一次"""
    for label, form in (("勾了自动确认", FORM), ("没勾自动确认", {**FORM, "auto_confirm": False}),
                        ("日期已经过了", {**FORM, "departure_date": "2020-05-01"}), ("天数是 0", {**FORM, "travel_days": 0}),
                        ("交通一个都没勾", {**FORM, "transport_types": []})):
        req = await try_express_planning("u1", "（表单文字）", Stream(), form=form)
        app_logger.info("{}：{}", label, "交回状态机" if req is None else
                        f"走快速通道 transport={req.transport_types} food={req.food_preferences}")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
