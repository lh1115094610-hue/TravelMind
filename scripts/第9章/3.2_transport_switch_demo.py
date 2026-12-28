"""验证交通方式切换：从一句话里认出要换成哪种、否定的不算、卡片拼的那句话不算（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.transport_switch_service import MODE_LABELS, current_transport_mode, detect_transport_switch
from app.utils.logger import app_logger

TEXTS = ["改坐飞机吧", "不坐飞机了，还是高铁", "飞机太贵了", "开车去", "还是坐高铁",
         "高铁和飞机哪个快", "我已按卡片选定全部车次：北京→上海 G5，改坐飞机"]


def main() -> None:
    """现在是高铁，每句话看要不要改"""
    state = {"user_requirement": {"transport_types": ["train"]}}
    current = current_transport_mode(state)
    app_logger.info("现在的交通方式：{}（{}）", current, MODE_LABELS[current])
    for text in TEXTS:
        target = detect_transport_switch(text, current)
        app_logger.info("「{}」→ {}", text, f"改成 {MODE_LABELS[target]}" if target else "不改")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
