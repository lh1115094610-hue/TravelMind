"""验证航班怎么接上状态机：什么时候发航班卡片、哪些城市根本查不了航班、一班航班写成什么、卡片上面那句话（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace as NS

from app.capabilities.flight_multi_segment.flight_flow import (
    _any_has_options, _fmt_option, build_lead_text, flight_card_mode, flight_unreachable_cities)
from app.utils.logger import app_logger

REQ = {"departure_city": "北京", "travel_days": 4, "departure_date": "2026-05-01"}


def state(transport: list, dest: str) -> dict:
    """表单勾了哪些交通方式、去哪"""
    return {"user_requirement": {**REQ, "transport_types": transport}, "selected_destination": dest}


def main() -> None:
    """四种表单、两种目的地，再看文字和那句提示"""
    for label, s in (("只勾航班·上海", state(["flight"], "上海")), ("航班和高铁都勾·上海", state(["flight", "train"], "上海")),
                     ("只勾航班·苏州", state(["flight"], "苏州")), ("只勾航班·苏州、杭州", state(["flight"], "苏州、杭州"))):
        app_logger.info("{}：发航班卡片={} 查不了航班的城市={}", label, flight_card_mode(s), flight_unreachable_cities(s))
    priced = NS(flight_no="MU5101", dep_time="08:00", arr_time="10:15", dep_airport="北京首都", arr_airport="上海虹桥", price=1230.0)
    unknown = NS(**{**priced.__dict__, "price": 0})
    app_logger.info("有票价：{}；没票价：{}", _fmt_option(priced), _fmt_option(unknown))
    seg = lambda frm, to, fl: NS(from_=frm, to=to, flight_list=fl)
    app_logger.info("一段有航班、一段是苏州（本来查不了）→ 缓存吗：{}", _any_has_options(NS(segments=[seg("北京", "上海", [1]), seg("上海", "苏州", [])])))
    app_logger.info("一段有航班、一段临时失败 → 缓存吗：{}", _any_has_options(NS(segments=[seg("北京", "上海", [1]), seg("上海", "北京", [])])))
    payload = NS(segments=[NS(flight_list=[priced, unknown]), NS(flight_list=[unknown])])
    app_logger.info("卡片上面那句话：\n{}", build_lead_text(payload).strip())


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
