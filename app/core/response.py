"""统一的响应格式和全局异常处理

前端的 request.ts 靠这两点：
1. 返回内容统一是 {code, msg, data}
2. HTTP 状态码：200 成功 / 401 跳登录 / 422 参数不对 / 5xx 服务器出错
"""
from typing import Any
import json
from pydantic import BaseModel
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from app.utils.logger import app_logger


class ResponseModel(BaseModel):
    code: int = 200
    msg: Any = "SUCCESS"
    data: Any | None = None


def response(
    data: Any = None,
    code: int = 200,
    msg: Any = "SUCCESS",
) -> JSONResponse:
    """统一的返回格式 {code, msg, data}，HTTP 状态码和 code 保持一致"""
    if data is None:
        data = []
    payload = ResponseModel(code=code, msg=msg, data=data).model_dump()
    return JSONResponse(content=payload, status_code=code)

async def global_http_middleware(request: Request, call_next: Any):
    try:
        return await call_next(request)
    except Exception as err:
        app_logger.exception("全局异常")
        return response([], 500, str(err))


async def validation_exception_handler(request: Request, exc: Any):
    first_error = exc.errors()[0]
    msg = first_error["msg"]
    if msg in ["Field required"]:
        msg = "缺少必传参数"
    return response(code=422, msg=msg, data=[])


_SKIP_PATH_PREFIXES = ("/docs", "/redoc", "/openapi.json", "/image")


def _rebuild(resp: Any, raw: bytes) -> Response:
    """用已经读出来的原始字节重新建一个响应

    body_iterator 只能读一次，读完以后原来的 resp 就空了，不能再返回它；
    这里保留响应头重建一个，content-length 让框架按新内容重新算
    """
    headers = {k: v for k, v in resp.headers.items() if k.lower() != "content-length"}
    return Response(content=raw, status_code=resp.status_code, headers=headers)


def _wrapped(resp: Any, data: Any, code: int, msg: Any) -> JSONResponse:
    """包成 {code,msg,data} 返回，原来的响应头原样保留

    一定要保留响应头：CORSMiddleware 注册在最里面，Access-Control-Allow-Origin 这些跨域头是加在原响应上的。
    直接用 response() 新建一个的话这些头就丢了，浏览器马上报 "No 'Access-Control-Allow-Origin' header is present"
    """
    if data is None:
        data = []
    payload = ResponseModel(code=code, msg=msg, data=data).model_dump()
    headers = {k: v for k, v in resp.headers.items() if k.lower() != "content-length"}
    return JSONResponse(content=payload, status_code=code, headers=headers)


async def wrap_json_middleware(request: Request, call_next: Any):
    """把 JSON 响应包成 {code,msg,data}（前端 request() 只拆一层）

    下面三种情况直接放行，不包：
    1. 文档和静态资源路径（/docs、/redoc、/openapi.json、/image）
    2. content-type 不是 application/json（SSE 的 text/event-stream、文件下载）
    3. 已经是 {code,msg,data} 了（response() 返回的，免得包两层）
    出错的响应：HTTP 状态码不变（401 还是 401、422 还是 422），msg 用 FastAPI 给的 detail
    """
    if request.url.path.startswith(_SKIP_PATH_PREFIXES):
        return await call_next(request)

    resp = await call_next(request)
    if "application/json" not in resp.headers.get("content-type", ""):
        return resp

    raw = b"".join([chunk async for chunk in resp.body_iterator])
    try:
        payload = json.loads(raw)
    except Exception:
        return _rebuild(resp, raw)

    if isinstance(payload, dict) and "code" in payload and "data" in payload:
        return _rebuild(resp, raw)

    if resp.status_code < 400:
        return _wrapped(resp, payload, resp.status_code, "SUCCESS")

    msg = payload.get("detail") if isinstance(payload, dict) else None
    return _wrapped(resp, [], resp.status_code, msg or "请求失败")
