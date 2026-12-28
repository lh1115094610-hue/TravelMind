"""把七步配置列成一张表：提示词多长、给几个工具、进这一步前状态里必须有什么（需 .env；MCP 不在线也能跑）"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.agents.handoffs.step_config import get_step_config
from app.utils.logger import app_logger


async def main() -> None:
    """逐步打印，再单独看一眼哪几步手里有 select_* 工具"""
    config = await get_step_config()
    for step, cfg in config.items():
        names = [t.name for t in cfg["tools"]]
        app_logger.info("{:<28} 提示词 {:>4} 字  工具 {:>2} 个  requires={}",
                        step, len(cfg["prompt"]), len(names), cfg["requires"])
    for step, cfg in config.items():
        selects = [t.name for t in cfg["tools"] if t.name.startswith("select_")]
        if selects:
            app_logger.info("{} 有推进工具：{}", step, selects)
    cards = [s for s, c in config.items() if not any(t.name.startswith("select_") for t in c["tools"])]
    app_logger.info("工具表里没有 select_* 的步骤：{}", cards)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
