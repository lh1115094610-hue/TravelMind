import asyncio
from typing import Optional
from contextlib import asynccontextmanager
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from app.config import settings
from app.utils.logger import app_logger



class CheckpointerManager:
    """Checkpointer 管理器（单例模式）

    职责：
    - 管理 PostgreSQL 异步连接池
    - 管理 AsyncPostgresSaver 实例
    - 保证全局只有一份
    """

    _instance: Optional['CheckpointerManager'] = None
    _lock = asyncio.Lock()

    def __init__(self):
        """连接池和 checkpointer 都等 initialize() 再建"""
        self.pool: Optional[AsyncConnectionPool] = None
        self.checkpointer: Optional[AsyncPostgresSaver] = None

    @classmethod
    async def get_instance(cls) -> 'CheckpointerManager':
        """获取单例实例（线程/协程安全）

        使用"双重检查锁定"模式：
        - 快速路径：无锁读，绝大多数请求命中已初始化的实例，零开销
        - 慢速路径：只有第一次未初始化时才拿锁串行创建
        """
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    instance = cls()
                    await instance.initialize()
                    cls._instance = instance
        return cls._instance

    async def initialize(self):
        """初始化连接池和 Checkpointer"""

        if self.checkpointer is not None:
            app_logger.warning("⚠️ Checkpointer 已初始化，跳过")
            return

        try:
            app_logger.info("初始化 PostgreSQL Checkpointer...")

            self.pool = AsyncConnectionPool(
                conninfo=settings.database_url,
                min_size=2,
                max_size=20,
                timeout=30,
                kwargs={"autocommit": True},

            )

            await self.pool.open()

            self.checkpointer = AsyncPostgresSaver(self.pool)
            await self.checkpointer.setup()

            app_logger.info("✅ Checkpointer 初始化完成")

        except Exception as e:
            app_logger.error(f"❌ Checkpointer 初始化失败: {e}")
            raise

    async def close(self):
        """关闭连接池"""
        if self.pool:
            await self.pool.close()
            app_logger.info("Checkpointer 连接池已关闭")

    def get_checkpointer(self) -> AsyncPostgresSaver:
        """获取 Checkpointer 实例"""
        if self.checkpointer is None:
            raise RuntimeError("Checkpointer 未初始化，请先调用 initialize()")
        return self.checkpointer

async def get_checkpointer() -> AsyncPostgresSaver:
    """
    获取全局 Checkpointer 实例

    用法：
        checkpointer = await get_checkpointer()
        graph = builder.compile(checkpointer=checkpointer)
    """
    manager = await CheckpointerManager.get_instance()
    return manager.get_checkpointer()



@asynccontextmanager
async def checkpointer_lifespan():
    """
    Checkpointer 生命周期管理器（供 FastAPI lifespan 嵌套使用）

    用法（见 app/main.py）：
        async with checkpointer_lifespan():
            yield
    """
    manager = await CheckpointerManager.get_instance()
    try:
        yield manager.get_checkpointer()
    finally:
        await manager.close()
