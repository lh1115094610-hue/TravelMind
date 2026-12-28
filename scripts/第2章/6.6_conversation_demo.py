"""验证会话归属：A 建、改、删自己的会话；B 拿 A 的会话 id 来查、来改一律 404；删除是软删（需数据库）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
import os
from uuid import uuid4

os.environ["DEBUG"] = "false"

import httpx

from app.main import app
from app.utils.logger import app_logger

API = "/api/v1"


async def new_user(client: httpx.AsyncClient) -> dict:
    """注册一个随机用户，返回带令牌的请求头"""
    name = f"demo_{uuid4().hex[:6]}"
    resp = await client.post(f"{API}/users/register",
                             json={"username": name, "email": f"{name}@example.com", "password": "demo123456"})
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


async def main() -> None:
    """A 是会话的主人，B 来偷看"""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://demo") as client:
        a, b = await new_user(client), await new_user(client)
        resp = await client.post(f"{API}/conversations", json={}, headers=a)
        conv = resp.json()["data"]
        app_logger.info("A 新建会话 → {} 标题={} 状态={}", resp.status_code, conv["title"], conv["status"])
        url = f"{API}/conversations/{conv['id']}"
        resp = await client.patch(url, json={"title": "五一杭州"}, headers=a)
        app_logger.info("A 改标题 → {} 标题={}", resp.status_code, resp.json()["data"]["title"])

        resp = await client.get(url, headers=b)
        app_logger.info("B 拿 A 的会话 id 来查 → {} {}", resp.status_code, resp.json()["msg"])
        resp = await client.patch(url, json={"title": "被改了"}, headers=b)
        app_logger.info("B 想改 A 的会话 → {} {}", resp.status_code, resp.json()["msg"])

        resp = await client.delete(url, headers=a)
        app_logger.info("A 删除会话 → {} {}", resp.status_code, resp.json()["data"]["message"])
        resp = await client.get(f"{API}/conversations", headers=a)
        app_logger.info("A 删完再列一次 → {} 还剩 {} 个", resp.status_code, len(resp.json()["data"]))
        resp = await client.get(url, headers=a)
        app_logger.info("A 按 id 再查一次 → {} 状态={}", resp.status_code, resp.json()["data"]["status"])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
