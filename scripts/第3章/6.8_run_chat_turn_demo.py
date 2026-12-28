"""验证一轮对话的总调度：存用户消息 → 推帧 → 推 done → 存回复；执行器还是最小桩，回复是原样回显（需数据库 + .env 配 DASHSCOPE_API_KEY）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import os
from uuid import uuid4

os.environ["DEBUG"] = "false"

from sqlalchemy import select

from app.models.base import async_session_maker
from app.models.message import Message
from app.models.user import User
from app.services.chat_contract_service import run_chat_turn
from app.services.conversation_service import create_conversation
from app.utils.logger import app_logger


async def one_turn(db, user_id: str, conv_id: str, content: str) -> None:
    """跑一轮，把收到的每一帧打出来"""
    stream = await run_chat_turn(db, user_id, conv_id, content)
    async for event in stream:
        app_logger.info("  帧 role={} content={!r}", event["role"], event["content"])


async def main() -> None:
    """建一个用户和会话，发两句话，再看数据库里存了什么"""
    async with async_session_maker() as db:
        name = f"demo_{uuid4().hex[:6]}"
        user = User(username=name, email=f"{name}@example.com", password_hash="-", preferences={})
        db.add(user)
        await db.commit()
        conv = await create_conversation(db, user.id)

        app_logger.info("第一句，闲聊：")
        await one_turn(db, str(user.id), str(conv.id), "你好呀")
        app_logger.info("第二句，像是要做规划：")
        await one_turn(db, str(user.id), str(conv.id), "五一想从北京去杭州玩三天")

        rows = (await db.execute(
            select(Message.role).where(Message.conversation_id == conv.id).order_by(Message.created_at)
        )).all()
        await db.refresh(conv)
        app_logger.info("这个会话存了 {} 条消息：{}；标题取了第一句：{}", len(rows), [r.role for r in rows], conv.title)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
