"""验证酒店结果的解析，顺便看一眼"从 message 里抠价格"会错在哪（纯函数，读录好的样本，无需密钥）"""
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.mcp_parsers import mcp_text, parse_hotel_rows
from app.utils.logger import app_logger

SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "searchHotels"


def load(name: str):
    """读一个录好的样本，返回它的 content"""
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))["content"]


def main() -> None:
    """两个样本各解析一次；再拿星级那个样本里过千的那家，对比两种取价方式"""
    for name in ("hotel_economy.json", "hotel_star.json"):
        rows = parse_hotel_rows(load(name))
        app_logger.info("{}：解析出 {} 家", name, len(rows))
        for h in rows[:2]:
            app_logger.info("  {} | {}星 | {}元/晚 | {}", h["name"], h["star_rating"],
                            h["price_per_night"], h["address"])

    data = json.loads(mcp_text(load("hotel_star.json")))
    pricey = max(data["hotelInformationList"], key=lambda h: h["price"]["lowestPrice"])
    app_logger.info("最贵的一家：{}", pricey["name"])
    app_logger.info("  price.lowestPrice（现在用的）：{}", pricey["price"]["lowestPrice"])
    app_logger.info("  price.message 原文：{}", pricey["price"]["message"])
    app_logger.info("  从 message 里按数字抠（以前的写法）：{}",
                    re.search(r"([\d.]+)CNY/晚", pricey["price"]["message"]).group(1))

    app_logger.info("success 不是 true：{}；根本不是 JSON：{}",
                    parse_hotel_rows('{"success": false}'), parse_hotel_rows("酒店服务挂了"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
