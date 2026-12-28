"""验证三种交通共用的固定步骤：认交通方式、按 option_id 找到选的那一班、整理成账本、提交前看步骤（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace as NS

from app.capabilities.base.transport import chosen_entries, fill_ledger, mode_requested, step_guard
from app.utils.logger import app_logger

LEGS = [NS(from_="北京", to="石家庄"), NS(from_="石家庄", to="北京")]

CACHED = NS(segments=[
    NS(segment_id="s1", options=[
        NS(option_id="G1308-08:36-石家庄", text="G1308 08:36-10:05 二等座128元", price=128.0),
        NS(option_id="G1308-08:36-正定机场", text="G1308 08:36-10:21 二等座133元", price=133.0)]),
    NS(segment_id="s2", options=[]),
])


class Result:
    """顶替 TrainSubmitResult：step_guard 只用它按关键字建一个结果"""

    def __init__(self, **kw):
        """把传进来的字段原样挂上"""
        self.__dict__.update(kw)


def main() -> None:
    """四个函数各试一下"""
    form = {"user_requirement": {"transport_types": ["高铁"]}}
    app_logger.info("表单勾了「高铁」认得出 train 吗：{}；已经选定 driving 时认得出吗：{}",
                    mode_requested(form, "train", {"train", "高铁"}),
                    mode_requested({"selected_transport": "driving"}, "driving", {"driving"}))
    submitted = NS(segments=[NS(segment_id="s1", option_id="G1308-08:36-正定机场")])
    entries = chosen_entries(LEGS, CACHED, submitted, lambda seg: seg.options, lambda o: o.text,
                             "实时班次暂不可用（可现场购票/改期）")
    app_logger.info("按 option_id 找到的：{}", entries)
    ledger = fill_ledger(LEGS, entries)
    app_logger.info("账本：selections={} prices={}", ledger.selections, ledger.prices)
    app_logger.info("账本：texts={}", ledger.texts)
    for step in ("transport_planning", "accommodation_planning", "destination_recommendation"):
        r = step_guard({"current_step": step, "selected_transport_legs": ledger.texts}, Result, submitted, "车次")
        app_logger.info("在 {} 提交 → {}", step, "可以提交" if r is None else f"{r.code}：{r.msg}")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
