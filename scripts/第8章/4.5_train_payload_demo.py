"""验证高铁卡片的数据：12306 原文变成卡片上的 10 趟、余票状态怎么统一、提交时怎么核对（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.train_multi_segment.train_agent_tool import (
    _PAYLOAD_CACHE, _rows_to_options, _ticket_status, ticket_available, validate_train_submission)
from app.capabilities.train_multi_segment.train_skill_schema import (
    TrainMultiSegmentPayload, TrainSegment, TrainSubmitPayload, TrainSubmitSelection)
from app.tools.mcp_parsers import parse_ticket_rows
from app.utils.logger import app_logger

SAMPLE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "get-tickets" / "train_normal.json"


def submit(*picks: tuple[str, str]) -> str:
    """按 (segment_id, option_id) 拼一次提交，返回核对结果"""
    payload = TrainSubmitPayload(segments=[TrainSubmitSelection(segment_id=s, option_id=o) for s, o in picks])
    r = validate_train_submission(payload, cache_key="会话A")
    return f"{r.code}：{r.msg}"


def main() -> None:
    """拼一段候选、存进提交缓存，再拿四种提交去核对"""
    rows = parse_ticket_rows(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"])
    options = _rows_to_options(rows, "二等座", 10)
    app_logger.info("52 趟里挑出 {} 趟，第一趟：{} {}→{} {} {}元 {} option_id={}", len(options), options[0].trainNo,
                    options[0].startTime, options[0].endTime, options[0].seatType, options[0].price,
                    options[0].ticketStatus, options[0].option_id)
    for raw in ("有", "无", "--", "候补", "12", ""):
        app_logger.info("余票原文 {!r} → {!r}，能买={}", raw, _ticket_status(raw), ticket_available(raw))
    seg = TrainSegment(segment_id="s1", from_="北京", to="上海", date="2026-11-12", train_list=options)
    _PAYLOAD_CACHE.store(TrainMultiSegmentPayload(segments=[seg]), "会话A")
    app_logger.info("选对了：{}", submit(("s1", options[0].option_id)))
    app_logger.info("没带 option_id：{}", submit(("s1", "")))
    app_logger.info("段不存在：{}", submit(("s9", options[0].option_id)))
    app_logger.info("车次不在候选里：{}", submit(("s1", "G1-06:30-上海虹桥")))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
