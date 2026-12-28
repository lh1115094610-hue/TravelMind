"""验证注册登录：注册即登录、重名 400、邮箱格式不对 422、密码错 401、返回的用户里没有密码哈希（需数据库）"""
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

API = "/api/v1/users"
PASSWORD = "demo123456"


async def main() -> None:
    """一个新用户把注册、登录、我是谁走一遍，中间故意犯三种错"""
    name = f"demo_{uuid4().hex[:6]}"
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://demo") as client:
        resp = await client.post(f"{API}/register", json={"username": name, "email": f"{name}@example.com", "password": PASSWORD})
        data = resp.json()["data"]
        app_logger.info("注册 → {} 直接拿到令牌：{} token_type={}", resp.status_code, bool(data["access_token"]), data["token_type"])

        resp = await client.post(f"{API}/register", json={"username": name, "email": f"x_{name}@example.com", "password": PASSWORD})
        app_logger.info("同一个用户名再注册 → {} {}", resp.status_code, resp.json()["msg"])
        resp = await client.post(f"{API}/register", json={"username": f"{name}_2", "email": "not-an-email", "password": PASSWORD})
        app_logger.info("邮箱格式不对 → {}", resp.status_code)
        resp = await client.post(f"{API}/login", json={"username": name, "password": "wrong-pass"})
        app_logger.info("密码错 → {} {}", resp.status_code, resp.json()["msg"])

        resp = await client.post(f"{API}/login", json={"username": name, "password": PASSWORD})
        data = resp.json()["data"]
        user = data["user"]
        app_logger.info("登录 → {} 返回的用户字段={} 带密码哈希吗：{}", resp.status_code, sorted(user), "password_hash" in user)
        resp = await client.get(f"{API}/me", headers={"Authorization": f"Bearer {data['access_token']}"})
        app_logger.info("拿令牌问我是谁 → {} 用户名对得上：{}", resp.status_code, resp.json()["data"]["username"] == name)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
