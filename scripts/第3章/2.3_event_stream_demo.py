"""验证事件管道：顺序不乱、content 是 None 的帧不会被当成结束、close 之后 async for 自己停（纯逻辑）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from app.core.event_stream import EventStream
from app.core.events import ROLE_ASSISTANT, ROLE_DONE, ROLE_SKILLS, make_event
from app.utils.logger import app_logger


async def produce(stream: EventStream) -> None:
    """假装是一轮对话：推几帧，中途让出一次事件循环，最后 close"""
    stream.push(make_event(ROLE_SKILLS, {"skill_name": "itinerary_planning", "title": "行程规划", "desc": "正在为您制定行程"}))
    await asyncio.sleep(0.01)
    stream.push(make_event(ROLE_ASSISTANT, "你好，"))
    stream.push(make_event(ROLE_ASSISTANT, None))
    stream.push(make_event(ROLE_ASSISTANT, "我来帮你规划。"))
    stream.push(make_event(ROLE_DONE, "finish", code=200))
    stream.close()


async def main() -> None:
    """一边生产一边消费，消费的一方只管 async for"""
    stream = EventStream()
    task = asyncio.create_task(produce(stream))
    got = []
    async for event in stream:
        got.append(event)
        app_logger.info("收到 role={} content={!r} code={}", event["role"], event["content"], event["code"])
    await task
    app_logger.info("一共 {} 帧，async for 读到结束标记自己停了", len(got))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
