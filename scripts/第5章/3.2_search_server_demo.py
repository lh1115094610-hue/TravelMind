"""验证自建搜索服务：返回结构、每条正文的长度上限、max_results 的封顶（需 TAVILY_API_KEY）"""
import asyncio
import json
import selectors
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.mcp_core.servers.search_server import search_travel_info
from app.utils.logger import app_logger

search = getattr(search_travel_info, "fn", search_travel_info)


async def main() -> None:
    """查一次常规关键词，再传一个超了的 max_results"""
    data = json.loads(await search("杭州西湖 开放时间"))
    app_logger.info("返回的字段：{}", sorted(data))

    if "error" in data:
        app_logger.error("搜索服务报错：{}", data["error"])
        return

    results = data.get("results", [])
    app_logger.info("有没有摘要：{}；结果 {} 条", bool(data.get("answer")), len(results))
    app_logger.info("每条正文的字数：{}（上限 300）", [len(r["content"]) for r in results])
    app_logger.info("每条有哪些字段：{}", sorted(results[0]))

    capped = json.loads(await search("成都美食", max_results=50))
    if "error" in capped:
        app_logger.error("第二次搜索报错：{}", capped["error"])
        return
    capped_results = capped.get("results", [])
    app_logger.info("max_results 传 50，实际返回 {} 条", len(capped_results))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector())
    )
