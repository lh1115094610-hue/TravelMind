"""验证鉴权依赖：不带令牌、令牌乱写、令牌里没有 sub，都在查库之前直接 401（读 .env；这三种都不会真去查库，数据库没起也能跑）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

import httpx
from fastapi import Depends, FastAPI

from app.api.dependencies import get_current_user
from app.models.user import User
from app.utils.logger import app_logger
from app.utils.security import create_access_token


def build_app() -> FastAPI:
    """最小 app：只挂一个要登录才能看的接口"""
    demo = FastAPI()

    @demo.get("/me")
    async def me(user: User = Depends(get_current_user)):
        """登录了就返回用户名"""
        return {"username": user.username}

    return demo


async def main() -> None:
    """三种不该放行的请求，各打一次"""
    cases = [
        ("不带 Authorization 头", {}),
        ("令牌是乱写的", {"Authorization": "Bearer not-a-token"}),
        ("令牌里没有 sub", {"Authorization": f"Bearer {create_access_token({'role': 'guest'})}"}),
    ]
    transport = httpx.ASGITransport(app=build_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://demo") as client:
        for name, headers in cases:
            resp = await client.get("/me", headers=headers)
            app_logger.info("{} → {} {}", name, resp.status_code, resp.json().get("detail"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
