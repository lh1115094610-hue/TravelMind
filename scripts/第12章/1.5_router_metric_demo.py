"""验证路由评测的打分规则：planning 必须对、技能三种查法、返回的不是 JSON 直接 0 分（纯逻辑，不调模型；需要 deepeval 装好）"""
import json
import os
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.test_case import LLMTestCase

from app.utils.logger import app_logger
from evaluation.router_cases import CASES
from evaluation.router_metric import RouterCorrectnessMetric


def _out(planning: bool, *skills: str) -> str:
    """拼一份路由结果：和 test_router.py 序列化出来的是同一个形状"""
    return json.dumps({"is_itinerary_planning": planning, "skills": [{"skill_name": s} for s in skills]}, ensure_ascii=False)


TRIALS = [
    ("闲聊判对了", {"expected_planning": False, "expect_empty_skills": True}, _out(False)),
    ("闲聊却带了技能", {"expected_planning": False, "expect_empty_skills": True}, _out(False, "weather_query")),
    ("短回答被当成闲聊", {"expected_planning": True}, _out(False)),
    ("单项查询命中一个就算", {"expected_planning": False, "expected_skills_any": ["train_query"]}, _out(False, "train_query", "map_navigation")),
    ("单项查询一个没命中", {"expected_planning": False, "expected_skills_any": ["train_query"]}, _out(False, "flight_query")),
    ("路由返回的不是 JSON", {"expected_planning": True}, "抱歉，我没理解"),
]


def main() -> None:
    """先看用例集怎么分组，再拿几份假结果过一遍打分"""
    groups = Counter("闲聊" if c.expect_empty_skills else ("规划" if c.planning else "单项查询") for c in CASES)
    app_logger.info("用例 {} 条：{}；带历史的 {} 条", len(CASES), dict(groups), sum(bool(c.history) for c in CASES))
    for label, expect, actual in TRIALS:
        metric = RouterCorrectnessMetric(**expect)
        metric.measure(LLMTestCase(input="（演示）", actual_output=actual))
        app_logger.info("{}：score={} 通过={} 理由：{}", label, metric.score, metric.is_successful(), metric.reason)
    try:
        RouterCorrectnessMetric(expected_planning=False, expected_skills_any=["x"], expect_empty_skills=True)
    except ValueError as e:
        app_logger.info("两种技能要求同时给：{}", type(e).__name__)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
