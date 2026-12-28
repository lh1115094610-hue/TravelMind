"""验证快速通道的第一道门：消息里有没有\"全程交给 AI 自动确认\"；数字转不了时给默认值（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.express_planning_service import _hit_auto_confirm, _to_float
from app.utils.logger import app_logger


def main() -> None:
    """四句话看命不命中，三个值看转出什么"""
    for text in ("我想去杭州玩 3 天\n全程交给 AI 自动确认", "全程交给AI自动确认", "自动确认是什么意思？", "帮我规划一下杭州"):
        app_logger.info("{!r} → 命中={}", text, _hit_auto_confirm(text))
    for v in ("3000", None, "不限"):
        app_logger.info("_to_float({!r}) → {}", v, _to_float(v))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
