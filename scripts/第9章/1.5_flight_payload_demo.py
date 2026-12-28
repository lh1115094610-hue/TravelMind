"""验证航班卡片的数据：时刻表和票价两份原文拼成卡片上的 10 班、历时怎么算、提交时怎么核对（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.flight_multi_segment.flight_agent_tool import (
    _PAYLOAD_CACHE, _duration, _rows_to_options, flight_score, validate_flight_submission)
from app.capabilities.flight_multi_segment.flight_skill_schema import (
    FlightMultiSegmentPayload, FlightSegment, FlightSubmitPayload, FlightSubmitSelection)
from app.tools.mcp_parsers import parse_flight_prices, parse_flight_rows
from app.utils.logger import app_logger

SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples"


def load(name: str) -> list:
    """读一个录好的样本（北京→上海、同一天的时刻表和票价）"""
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))["content"]


def main() -> None:
    """拼一段候选，看价格怎么对上、历时怎么算，再拿三种提交去核对"""
    rows = parse_flight_rows(load("searchFlightsByDepArr/flight_normal.json"))
    prices, lowest = parse_flight_prices(load("getFlightPriceByCities/flight_normal_2.json"))
    options = _rows_to_options(rows, 10, prices)
    app_logger.info("时刻表 {} 班、票价表 {} 个航班号 → 卡片 {} 班，其中 {} 班对上了价格；航线最低价 {}",
                    len(rows), len(prices), len(options), sum(1 for o in options if o.price > 0), lowest)
    for o in options[:3]:
        app_logger.info("  {} {}→{} {}→{} 历时{} {}元 option_id={}", o.flight_no, o.dep_time, o.arr_time,
                        o.dep_airport, o.arr_airport, o.duration, o.price, o.option_id)
    app_logger.info("历时：09:00→11:15 是 {!r}；23:30→01:10 跨天是 {!r}", _duration("09:00", "11:15"), _duration("23:30", "01:10"))
    app_logger.info("打分：135 分钟 900 元 → {}；135 分钟价格未知 → {}", flight_score(135, 900), flight_score(135, 0))
    seg = FlightSegment(segment_id="s1", from_="北京", to="上海", date="2026-11-12", flight_list=options, low_price=lowest)
    _PAYLOAD_CACHE.store(FlightMultiSegmentPayload(segments=[seg]), "会话A")
    for label, oid in (("选对了", options[0].option_id), ("没带 option_id", ""), ("不在候选里", "CA1501-08:00-上海虹桥")):
        r = validate_flight_submission(FlightSubmitPayload(segments=[FlightSubmitSelection(segment_id="s1", option_id=oid)]),
                                       cache_key="会话A")
        app_logger.info("{}：{}：{}", label, r.code, r.msg)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
