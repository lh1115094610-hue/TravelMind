"""端到端：像前端一样注册、建会话、发一句话、边收边读 SSE 帧，最后拉历史消息（需服务已启动 + 数据库 + .env 配 DASHSCOPE_API_KEY）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import json
from uuid import uuid4

import httpx

from app.utils.logger import app_logger

BASE = "http://127.0.0.1:8000/api/v1"


async def main() -> None:
    """一个新用户，一个新会话，一句话"""
    name = f"demo_{uuid4().hex[:6]}"
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        resp = await client.post("/users/register",
                                 json={"username": name, "email": f"{name}@example.com", "password": "demo123456"})
        headers = {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}
        conv = (await client.post("/conversations", json={}, headers=headers)).json()["data"]

        body = {"conversation_id": conv["id"], "content": "你好呀"}
        async with client.stream("POST", "/messages", json=body, headers=headers) as resp:
            app_logger.info("响应类型：{}", resp.headers["content-type"].split(";")[0])
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    app_logger.info("  帧 {}", json.loads(line[len("data: "):]))

        resp = await client.get("/messages", params={"conversation_id": conv["id"]}, headers=headers)
        history = resp.json()["data"]["messages"]
        app_logger.info("历史消息：{}", [(m["role"], m["content"]) for m in history])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
