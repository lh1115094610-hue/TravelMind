"""验证回退工具：用户没明说就拒绝；说了就回到目的地步，后面步骤的字段和需求里的旧目的地一起清掉；进度工具只读不改（纯逻辑，不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.core.state import CLEAR
from app.tools.rollback_tools import check_current_progress, go_back_to_destination
from app.utils.logger import app_logger


def runtime(text: str) -> SimpleNamespace:
    """假的工具运行时：已经走到住宿步，用户最近一句话是 text"""
    state = {
        "messages": [HumanMessage(content=text)],
        "current_step": "accommodation_planning",
        "user_requirement": {"departure_city": "北京", "destination": "上海、天津", "departure_date": "2026-05-01",
                             "travel_days": 4, "adult_count": 2, "children_count": 0},
        "selected_destination": "上海、天津",
        "selected_transport": "train",
    }
    return SimpleNamespace(state=state, tool_call_id="call-demo")


def main() -> None:
    """模型自作主张回退一次、用户真要换一次，最后问一下进度"""
    cmd = go_back_to_destination.func(reason="模型觉得杭州不合适", runtime=runtime("确认"))
    app_logger.info("用户只说了「确认」→ 改了 {}；回给模型：{}",
                    sorted(k for k in cmd.update if k != "messages"), cmd.update["messages"][0].content.split("。")[0])

    up = go_back_to_destination.func(reason="用户想换目的地", runtime=runtime("换个目的地吧")).update
    app_logger.info("用户说「换个目的地吧」→ current_step={}", up["current_step"])
    app_logger.info("写成 None 的字段：{}", sorted(k for k, v in up.items() if v is None))
    app_logger.info("写成 CLEAR 的字段：{}", sorted(k for k, v in up.items() if v == CLEAR))
    app_logger.info("需求里的目的地：{!r}（没点名新城市，旧的清空）", up["user_requirement"]["destination"])
    up = go_back_to_destination.func(reason="用户想换目的地", runtime=runtime("换个目的地吧，想去福州和厦门")).update
    app_logger.info("点了名再回退 → 需求里的目的地：{!r}", up["user_requirement"]["destination"])
    app_logger.info("问一下进度：\n{}", check_current_progress.func(runtime=runtime("现在到哪一步了")))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
