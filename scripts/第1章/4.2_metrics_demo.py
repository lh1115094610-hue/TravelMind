"""验证指标：import 就注册、带标签的计数器第一次 labels() 之后才有那一行数值（纯逻辑）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from prometheus_client import REGISTRY, generate_latest

from app.core.metrics import REPLY_CLEANED
from app.utils.logger import app_logger


def knowgo_names() -> list[str]:
    """注册表里 knowgo_ 开头的指标名"""
    return sorted(m.name for m in REGISTRY.collect() if m.name.startswith("knowgo_"))


def sample_lines() -> list[str]:
    """/metrics 文本里 knowgo_reply_cleaned_total 的数值行"""
    text = generate_latest().decode("utf-8")
    return [ln for ln in text.splitlines() if ln.startswith("knowgo_reply_cleaned_total{")]


def main() -> None:
    """先看注册了哪些，再计两次数，看那一行怎么冒出来"""
    app_logger.info("import 之后就注册好的指标：{}", knowgo_names())
    app_logger.info("还没计过数时的数值行：{}", sample_lines())
    REPLY_CLEANED.labels("protocol_leak").inc()
    REPLY_CLEANED.labels("protocol_leak").inc()
    app_logger.info("计了两次之后：{}", sample_lines())
    value = REGISTRY.get_sample_value("knowgo_reply_cleaned_total", {"rule": "protocol_leak"})
    app_logger.info("按名字和标签直接取值：{}", value)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
