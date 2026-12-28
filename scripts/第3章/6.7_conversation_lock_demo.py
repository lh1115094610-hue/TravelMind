"""验证会话锁：同一个会话的两轮排队跑、不同会话的同时跑（纯逻辑，不连数据库、不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import time

from app.services.chat_contract_service import _run_in_order
from app.utils.logger import app_logger


async def fake_turn(name: str, seconds: float) -> None:
    """假的一轮对话：开始、等一会儿、结束"""
    app_logger.info("{} 开始", name)
    await asyncio.sleep(seconds)
    app_logger.info("{} 结束", name)


async def main() -> None:
    """会话 A 连发两轮、会话 B 发一轮，三个同时提交"""
    began = time.perf_counter()
    await asyncio.gather(
        _run_in_order("conv-A", lambda: fake_turn("会话A 第1轮", 0.2)),
        _run_in_order("conv-A", lambda: fake_turn("会话A 第2轮", 0.2)),
        _run_in_order("conv-B", lambda: fake_turn("会话B 第1轮", 0.1)),
    )
    cost = time.perf_counter() - began
    app_logger.info("总耗时在 0.4 秒左右（A 两轮排队，B 和它们同时跑）：{}", 0.35 < cost < 0.6)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
