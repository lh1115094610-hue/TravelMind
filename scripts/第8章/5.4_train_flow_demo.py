"""验证高铁怎么接上状态机：哪种表单走高铁卡片、自动代选挑哪一趟、选中的车写成什么文字（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.base.selection import seed_of
from app.capabilities.train_multi_segment.train_agent_tool import _rows_to_options
from app.capabilities.train_multi_segment.train_flow import (
    _fmt_option, _pick_best, build_lead_text, multi_leg_train, train_mode_requested)
from app.tools.mcp_parsers import parse_ticket_rows
from app.utils.logger import app_logger

SAMPLE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "get-tickets" / "train_normal.json"
REQ = {"departure_city": "北京", "travel_days": 3, "departure_date": "2026-05-01"}


def state(transport: list, dest: str = "上海") -> dict:
    """表单勾了哪些交通方式、去哪"""
    return {"user_requirement": {**REQ, "transport_types": transport}, "selected_destination": dest}


def main() -> None:
    """先看五种表单走不走高铁卡片，再拿真实候选看三种位置各代选哪一趟"""
    for label, s in (("勾了高铁", state(["train"])), ("什么都没勾", state([])), ("勾了大巴", state(["大巴"])),
                     ("只勾了自驾", state(["driving"])), ("本地游玩", state(["train"], "北京"))):
        app_logger.info("{}：走高铁={} 发卡片={}", label, train_mode_requested(s), multi_leg_train(s))
    rows = parse_ticket_rows(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"])
    options = _rows_to_options(rows, "二等座", 10)
    for i, role in enumerate(("out", "back")):
        best = _pick_best(options, role, seed_of("会话A", f"s{i + 1}", "2026-11-12"))
        app_logger.info("{} 段代选：{}", role, _fmt_option(best))
    for o in options:
        o.ticketStatus = "无票"
    app_logger.info("全部无票时代选：{}", _pick_best(options, "out", 1))
    app_logger.info("卡片上面那句话：{}", build_lead_text(None).strip())


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
