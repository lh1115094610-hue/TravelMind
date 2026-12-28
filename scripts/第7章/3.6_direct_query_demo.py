"""验证直查通道里的几个纯函数：认城市对、认日期、缺信息时的追问、车次表怎么拼（纯函数，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.intent import detect_intent
from app.services.direct_query import (_missing_slot_text, _parse_city_pair, _parse_query_date,
                                       _query_fallback_text, _render_ticket_table, _rows_to_seg)
from app.tools.mcp_parsers import parse_ticket_rows
from app.utils.logger import app_logger

SAMPLE = (Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples"
          / "get-tickets" / "train_normal.json")


def main() -> None:
    """四组纯函数各试几句，最后拿真实样本拼一张车次表"""
    for text in ("查明天福州到深圳的高铁", "北京 上海 的车票"):
        app_logger.info("认城市对：{} → {}", text, _parse_city_pair(text))
    for text in ("明天福州到深圳", "11月20日的高铁", "2026-11-20 的票", "没写日期"):
        app_logger.info("认日期：{} → {}", text, _parse_query_date(text))
    app_logger.info("只知道出发地：{}", _missing_slot_text({"kind": "train", "frm": "福州"}))
    app_logger.info("只知道目的地：{}", _missing_slot_text({"kind": "flight", "to": "深圳"}))
    app_logger.info("什么都不知道：{}", _missing_slot_text({"kind": "train"}))
    _text = "北京到上海的高铁"
    app_logger.info("闲聊里看出想查票、但没给日期：{}", _query_fallback_text(_text, detect_intent(_text)))

    rows = parse_ticket_rows(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"])
    table = _render_ticket_table(
        {(rows[0]["from"], rows[0]["to"]): _rows_to_seg(rows)},
        header="**以下为 12306 实时班次（数据来源：12306，余票与票价随时变动）**\n",
        tail="\n以上为查询结果，如需预订请在 12306 官方渠道下单。\n")
    app_logger.info("样本里 {} 趟车拼成的表格：\n{}", len(rows), table.strip())


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
