"""验证行程评测样本：每条是正是反、需求几天、正文几个 Day、带没带预算表（纯数据，不调模型）"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger
from evaluation.itinerary_cases import ITINERARY_CASES


def main() -> None:
    """一条样本打一行：结构上看得出来的问题，和只有裁判看得出来的问题"""
    for case in ITINERARY_CASES:
        want = int(re.search(r"共(\d+)天", case["input"]).group(1))
        text = case["actual_output"]
        app_logger.info("{} | {} | 需求 {} 天，正文 {} 个 Day，预算表：{}",
                        "正" if case["positive"] else "反", case["note"], want, text.count("#### Day "),
                        "有" if "### 预算明细" in text else "没有")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
