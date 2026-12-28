"""验证统一响应的几条规则：JSON 包一层、包过的放行、SSE 和纯文本不碰、缺参数 422、没接住的异常 500（纯逻辑，进程内发请求，不起服务）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.core.response import global_http_middleware, response, validation_exception_handler, wrap_json_middleware
from app.utils.logger import app_logger

PATHS = ("/plain-json", "/already-wrapped", "/need-int", "/boom", "/sse", "/text", "/not-exist")


def build_app() -> FastAPI:
    """最小 app：中间件的注册顺序照抄 main.py，只挂几个吐不同响应的假接口"""
    demo = FastAPI()
    demo.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                        allow_methods=["*"], allow_headers=["*"])
    demo.middleware("http")(global_http_middleware)
    demo.middleware("http")(wrap_json_middleware)
    demo.add_exception_handler(RequestValidationError, validation_exception_handler)

    @demo.get("/plain-json")
    async def plain_json():
        """普通 JSON：应该被包一层"""
        return {"hello": "world"}

    @demo.get("/already-wrapped")
    async def already_wrapped():
        """自己用 response() 包过的：应该原样放行"""
        return response(data={"x": 1})

    @demo.get("/need-int")
    async def need_int(n: int):
        """必传参数：不传就 422"""
        return {"n": n}

    @demo.get("/boom")
    async def boom():
        """没接住的异常：应该变成 500"""
        raise RuntimeError("故意抛错")

    @demo.get("/sse")
    async def sse():
        """SSE：一个字节都不该被读走"""
        async def gen():
            """吐一帧就结束"""
            yield 'data: {"role": "assistant", "content": "你好"}\n\n'
        return StreamingResponse(gen(), media_type="text/event-stream")

    @demo.get("/text")
    async def text():
        """纯文本：不是 JSON，不包"""
        return PlainTextResponse("ok")

    return demo


async def main() -> None:
    """挨个请求，打出状态码、类型、跨域头和响应体"""
    transport = httpx.ASGITransport(app=build_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://demo") as client:
        for path in PATHS:
            resp = await client.get(path, headers={"Origin": "http://127.0.0.1:5500"})
            ctype = resp.headers.get("content-type", "").split(";")[0]
            cors = resp.headers.get("access-control-allow-origin", "无")
            app_logger.info("GET {} → {} {} 跨域头={}", path, resp.status_code, ctype, cors)
            app_logger.info("    {}", resp.text.strip())


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
