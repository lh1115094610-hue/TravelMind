"""验证连库：引擎用的是 asyncpg 驱动，连得上 .env 里配的那个库（需数据库）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import os

os.environ["DEBUG"] = "false"

from sqlalchemy import text

from app.models.base import engine
from app.utils.logger import app_logger


async def main() -> None:
    """看驱动、连一次库，再问一句：我在哪个库、我是谁"""
    app_logger.info("驱动={}", engine.dialect.driver)
    async with engine.connect() as conn:
        row = (await conn.execute(text("SELECT current_database(), current_user"))).one()
    app_logger.info("连上了：数据库={} 用户={}", row[0], row[1])
    await engine.dispose()


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
