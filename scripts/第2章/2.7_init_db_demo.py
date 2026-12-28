"""验证建表：init_db() 按模型建出四张业务表，重复跑也不报错（需数据库）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import os

os.environ["DEBUG"] = "false"

from sqlalchemy import text

from app.models.base import engine, init_db
from app.utils.logger import app_logger

TABLES = ("users", "conversation", "message", "itinerary_plans")


async def main() -> None:
    """建两次表，再去 information_schema 里核对"""
    await init_db()
    await init_db()
    async with engine.connect() as conn:
        rows = await conn.execute(text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = ANY(:names) ORDER BY table_name"
        ), {"names": list(TABLES)})
        found = [r[0] for r in rows]
    app_logger.info("四张业务表已就位：{}", found)
    await engine.dispose()


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
