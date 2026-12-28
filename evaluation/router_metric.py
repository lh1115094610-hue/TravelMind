"""
意图路由正确性指标，基于DeepEval自定义Metric
路由输出是强类型RouterResult，包含planning布尔值和skills列表，属于分类任务
直接用断言打分：对得1分，错得0分，不需要调用LLM做裁判
- planning是核心开关，必须和预期完全一致
- skills分3种校验逻辑：
  expect_empty_skills=True → skills必须是空
  expected_skills_any不为空 → 实际skills只要包含里面任意一个就算通过
  两个参数都不传 → 不校验skills
"""
import json
from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase


class RouterCorrectnessMetric(BaseMetric):
    """意图路由正确性校验：planning精确匹配 + skills多模式校验"""
    def __init__(
        self,
        expected_planning: bool,
        expected_skills_any: list[str] | None = None,
        expect_empty_skills: bool = False,
    ):
        if expect_empty_skills and expected_skills_any:
            raise ValueError("expect_empty_skills=True 和 expected_skills_any 非空不能同时设置，二选一")

        self.expected_planning = expected_planning
        self.expected_skills_any = expected_skills_any or []
        self.expect_empty_skills = expect_empty_skills

        self.threshold = 1.0
        self.score = 0.0
        self.reason = ""

    def measure(self, test_case: LLMTestCase) -> float:
        try:
            actual = json.loads(test_case.actual_output)
        except (json.JSONDecodeError, TypeError):
            self.score, self.reason = 0.0, "路由返回不是合法JSON，结构化输出失败"
            return self.score

        actual_planning = bool(actual.get("is_itinerary_planning"))
        actual_skills = [s.get("skill_name") for s in (actual.get("skills") or [])]

        if actual_planning != self.expected_planning:
            self.score = 0.0
            self.reason = f"planning期望 {self.expected_planning}，实际 {actual_planning}"
            return self.score

        if self.expect_empty_skills:
            if actual_skills:
                self.score = 0.0
                self.reason = f"期望技能为空，实际拿到 {actual_skills}"
                return self.score
            self.score, self.reason = 1.0, "planning正确，技能列表为空"
            return self.score

        if self.expected_skills_any:
            hit = [s for s in actual_skills if s in self.expected_skills_any]
            if not hit:
                self.score = 0.0
                self.reason = (
                    f"skills需要命中 {self.expected_skills_any} 其中一个，实际 {actual_skills}"
                )
                return self.score
            self.score, self.reason = 1.0, f"planning正确，命中技能 {hit}"
            return self.score

        self.score, self.reason = 1.0, f"planning正确（skills={actual_skills}）"
        return self.score

    async def a_measure(self, test_case: LLMTestCase) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.score >= self.threshold
