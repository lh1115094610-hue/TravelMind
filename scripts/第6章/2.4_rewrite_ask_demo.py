"""验证"第一次提交写得不够就退回"：挑出太短的条目，看退回给模型的那段话（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.tools import itinerary_tools
from app.tools.itinerary_tools import _ask_rewrite, _short_items
from app.utils.logger import app_logger

itinerary_tools._FILL_MARK = "自由安排："

DAYS = [
    {"day": 1, "morning": ["09:00 「外滩」沿江步行到「外白渡桥」，看两岸建筑群，建议停留 2 小时，免费，早上人少适合拍照"],
     "noon": ["12:00 吃小笼"],
     "afternoon": ["自由安排：下午在上海街区闲逛或找家咖啡馆休整，留出体力给晚上"],
     "evening": ["18:04 乘「G31 上海→天津」出发，22:58 到达天津，二等座626元"]},
    {"day": 2, "morning": ["16:00 整理行李准备返程"], "noon": [], "afternoon": [], "evening": []},
]


def main() -> None:
    """先挑出太短的，再看退回给模型的完整文字"""
    short = _short_items(DAYS)
    app_logger.info("太短的条目 {} 条：{}", len(short), short)
    cmd = _ask_rewrite(SimpleNamespace(tool_call_id="call-demo"), 2, ["补第 2 天中午"], short)
    app_logger.info("改了状态吗：{}", sorted(k for k in cmd.update if k != "messages"))
    app_logger.info("退回给模型的话：\n{}", cmd.update["messages"][0].content)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
