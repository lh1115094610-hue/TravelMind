"""验证长期记忆服务：偏好合并去重、住宿预算取平均、出行记录累加，最后拼成提示词（需数据库）"""
import sys
import selectors
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
from uuid import uuid4

from app.core.store import get_user_memory_service, store_lifespan
from app.utils.logger import app_logger


async def main() -> None:
    """一个随机的新用户：先空着，再存几样偏好"""
    async with store_lifespan():
        service = await get_user_memory_service()
        user_id = f"demo-{uuid4().hex[:6]}"
        app_logger.info("新用户拼出来的提示词是空的：{}", await service.format_memory_for_prompt(user_id) == "")

        await service.update_travel_styles(user_id, ["文化探索"])
        await service.update_travel_styles(user_id, ["文化探索", "美食之旅"])
        profile = await service.get_user_profile(user_id)
        app_logger.info("文化探索说了两次，存下来的风格：{}", sorted(profile.travel_styles))

        await service.update_accommodation_preference(user_id, avg_budget=300)
        await service.update_accommodation_preference(user_id, avg_budget=500)
        await service.add_completed_trip(user_id, "杭州", "2026-05-01", "2026-05-03", ["西湖"])
        history = await service.get_travel_history(user_id)
        app_logger.info("每晚预算先 300 再 500 → {}；出行记录 {} 条",
                        history.accommodation_preference.avg_budget_per_night, len(history.completed_trips))
        app_logger.info("拼进提示词的样子：\n{}", await service.format_memory_for_prompt(user_id))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())
    )
