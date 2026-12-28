"""验证入口装配：lifespan 进出一次，中间打 /、/metrics 和一个不存在的路径（纯逻辑，进程内发请求，不起服务）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

import httpx

from app.main import app
from app.utils.logger import app_logger


async def main() -> None:
    """手动进出一次 lifespan，中间发三个请求"""
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://demo") as client:
            resp = await client.get("/")
            app_logger.info("GET / → {} {}", resp.status_code, resp.text)
            resp = await client.get("/metrics")
            names = {ln.split()[2] for ln in resp.text.splitlines() if ln.startswith("# HELP knowgo_")}
            ctype = resp.headers["content-type"].split(";")[0]
            app_logger.info("GET /metrics → {} {}，knowgo_ 指标 {} 个", resp.status_code, ctype, len(names))
            resp = await client.get("/not-exist")
            app_logger.info("GET /not-exist → {} {}", resp.status_code, resp.text)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
