"""验证合并规则：两个节点同一步写同一个字段，没挂规则直接报错；挂上 _keep_last_non_none 后 None 冲不掉结果、CLEAR 才清空（纯逻辑，不连数据库、不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from typing import Annotated

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from app.core.state import CLEAR, _keep_last_non_none, _last_write_wins
from app.utils.logger import app_logger


class PlainState(TypedDict):
    """没挂合并规则的字段"""
    budget: dict


class RuledState(TypedDict):
    """挂了 _keep_last_non_none，和 TravelState 里 budget 的写法一样"""
    budget: Annotated[dict, _keep_last_non_none]


def build(state_cls):
    """两个节点从 START 同时出发、同一步都写 budget：一个写结果，一个写 None"""
    graph = StateGraph(state_cls)
    graph.add_node("write_result", lambda s: {"budget": {"total": 3200}})
    graph.add_node("write_none", lambda s: {"budget": None})
    graph.add_edge(START, "write_result")
    graph.add_edge(START, "write_none")
    graph.add_edge("write_result", END)
    graph.add_edge("write_none", END)
    return graph.compile()


def main() -> None:
    """先看没规则会怎样，再看规则本身"""
    try:
        build(PlainState).invoke({"budget": {}})
    except Exception as e:
        app_logger.warning("没挂合并规则：两个节点同一步写 budget → {}", type(e).__name__)
    out = build(RuledState).invoke({"budget": {}})
    app_logger.info("挂了 _keep_last_non_none：最后 budget={}", out["budget"])
    app_logger.info("写 None 不算数：{}", _keep_last_non_none({"total": 3200}, None))
    app_logger.info("写 CLEAR 才清空：{}", _keep_last_non_none({"total": 3200}, CLEAR))
    app_logger.info("current_step 后写的算数，往前写也行：{}", _last_write_wins("transport_planning", "destination_recommendation"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
