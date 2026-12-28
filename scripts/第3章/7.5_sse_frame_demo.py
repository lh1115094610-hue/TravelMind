"""验证 SSE 帧的格式：data: 开头、两个换行结尾、值是 None 的字段不发（纯函数，读 .env）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.api.v1.messages import _sse
from app.core.events import ROLE_ASSISTANT, ROLE_DONE, ROLE_SKILLS, make_event
from app.utils.logger import app_logger

EVENTS = [
    make_event(ROLE_ASSISTANT, "你好"),
    make_event(ROLE_SKILLS, {"skill_name": "itinerary_planning", "title": "行程规划", "desc": "正在为您制定行程"}),
    make_event(ROLE_DONE, "finish", code=200),
]


def main() -> None:
    """三种事件各拼一帧，原样打出来（repr 能看见换行）"""
    frames = [_sse(e) for e in EVENTS]
    for frame in frames:
        app_logger.info("{!r}", frame)
    app_logger.info("每帧都以两个换行结尾：{}", all(f.endswith("\n\n") for f in frames))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
