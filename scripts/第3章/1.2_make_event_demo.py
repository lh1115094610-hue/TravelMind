"""验证事件格式：每种事件都是同样三个键，只有 done / end 带 code（纯逻辑）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.events import ROLE_ASSISTANT, ROLE_DONE, ROLE_END, ROLE_SKILLS, make_event
from app.utils.logger import app_logger


def main() -> None:
    """拼四种最常见的事件，原样打出来"""
    for event in (
        make_event(ROLE_ASSISTANT, "好的，"),
        make_event(ROLE_SKILLS, {"skill_name": "train_query", "title": "高铁查询", "desc": "正在查余票"}),
        make_event(ROLE_DONE, "finish", code=200),
        make_event(ROLE_END, "登录已过期", code=401),
    ):
        app_logger.info("{}", event)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
