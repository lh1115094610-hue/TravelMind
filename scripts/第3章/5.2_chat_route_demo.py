"""验证模型路由：闲聊不走规划、提需求走规划、需求收集中途只回一句"确认"也接得上（需 .env 配 DASHSCOPE_API_KEY；技能列表每次略有不同）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from app.agents.routers.chat_router import chat_route
from app.utils.logger import app_logger

COLLECTING = [
    "user: 五一想从北京去杭州玩三天",
    "assistant: 好的，5 月 1 日出发、玩 3 天、2 位成人，信息确认无误吗？",
]
CASES = [
    ("你好呀", None),
    ("五一想从北京去杭州玩三天，两个大人", None),
    ("确认", COLLECTING),
]


async def main() -> None:
    """三句话各问一次路由"""
    for content, history in CASES:
        result = await chat_route(content, history=history)
        app_logger.info("「{}」 带历史={} → 走规划={} 技能={}", content, bool(history),
                        result.is_itinerary_planning, [s.skill_name for s in result.skills])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
