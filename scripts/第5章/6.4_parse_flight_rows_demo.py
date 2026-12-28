"""验证飞常准的两个接口：时刻表解析成航班、票价解析成"按航班号的经济舱价"（纯函数，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.mcp_parsers import mcp_text, parse_flight_prices, parse_flight_rows
from app.utils.logger import app_logger

SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples"


def load(folder: str, name: str):
    """读一个录好的样本，返回它的 content"""
    return json.loads((SAMPLES / folder / name).read_text(encoding="utf-8"))["content"]


def main() -> None:
    """时刻表、票价各解析一次，再看看时刻表里有没有价格字段"""
    raw = load("searchFlightsByDepArr", "flight_normal.json")
    app_logger.info("原文开头：{}", mcp_text(raw)[:38])
    rows = parse_flight_rows(raw)
    app_logger.info("时刻表解析出 {} 班，按起飞时间排好", len(rows))
    for r in rows[:3]:
        app_logger.info("{} {} {}→{} {} {}→{} 准点{} 航站楼{}", r["code"], r["airline"], r["from"],
                        r["to"], r["date"], r["dep"], r["arr"], r["ontime"], r["terminal"])
    app_logger.info("时刻表这条记录里带 price 字样的字段：{}",
                    [k for k in rows[0] if "price" in k.lower()])

    by_flight, lowest = parse_flight_prices(load("getFlightPriceByCities", "flight_normal.json"))
    app_logger.info("票价解析出 {} 个航班号，整条航线最低价 {}", len(by_flight), lowest)
    for no in list(by_flight)[:3]:
        app_logger.info("{} 经济舱最低 {} 元", no, by_flight[no])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
