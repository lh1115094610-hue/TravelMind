"""验证记忆工具：状态里没有 user_id 就不存；有就写进长期记忆，返回一句话给模型，下一次拼提示词时就带上了（需数据库）"""
import sys
import selectors
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
from types import SimpleNamespace
from uuid import uuid4

from app.core.store import get_user_memory_service, store_lifespan
from app.tools.memory_tools import update_dietary_restriction_tool, update_travel_style_tool
from app.utils.logger import app_logger


async def main() -> None:
    """同一句"我是吃货"，先在没有 user_id 的状态里调，再在有 user_id 的状态里调"""
    async with store_lifespan():
        nobody = SimpleNamespace(state={}, tool_call_id="call-demo")
        app_logger.info("没有 user_id → {}", await update_travel_style_tool.coroutine(styles=["美食之旅"], runtime=nobody))

        rt = SimpleNamespace(state={"user_id": f"demo-{uuid4().hex[:6]}"}, tool_call_id="call-demo")
        app_logger.info("回给模型 → {}", await update_travel_style_tool.coroutine(styles=["美食之旅"], runtime=rt))
        app_logger.info("回给模型 → {}", await update_dietary_restriction_tool.coroutine(restrictions=["海鲜过敏"], runtime=rt))
        service = await get_user_memory_service()
        app_logger.info("下一轮拼进提示词：\n{}", await service.format_memory_for_prompt(rt.state["user_id"]))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())
    )
