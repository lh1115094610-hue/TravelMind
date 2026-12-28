"""验证 12306 原文怎么被解析成一行行车次（纯函数，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.mcp_parsers import mcp_text, parse_ticket_rows
from app.utils.logger import app_logger

SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "get-tickets"


def load(name: str):
    """读一个录好的样本，返回它的 content（和解析函数实际收到的东西一模一样）"""
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))["content"]


def main() -> None:
    """正常的一次查询解析出多少趟车，超出预售期的那次解析出多少趟"""
    raw = load("train_normal.json")
    app_logger.info("原文前 60 字：{}", mcp_text(raw)[:60].replace("\n", " ⏎ "))
    rows = parse_ticket_rows(raw)
    app_logger.info("解析出 {} 趟车", len(rows))
    for r in rows[:3]:
        app_logger.info("{} {}→{} {}→{} 历时{} 二等座{}", r["code"], r["from"], r["to"],
                        r["dep"], r["arr"], r["dur"], r["seats"].get("二等座"))
    app_logger.info("G547 的全部席别：{}", rows[0]["seats"])
    beyond = parse_ticket_rows(load("train_beyond_presale.json"))
    app_logger.info("超出预售期那次（返回的是一句降级说明）：解析出 {} 趟车", len(beyond))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
