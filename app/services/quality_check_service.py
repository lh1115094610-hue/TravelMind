"""行程质量的在线质检

把 evaluation/ 里的评测核心（Qwen 当裁判 + 三项 GEval 打分）搬成一个业务服务，两个地方用：
1. 清单存好以后在后台打分（本文件的 run_quality_check）；
2. evaluation/ 里的离线评测集也用它（评测依赖业务服务，不反过来）。

三项打分标准，都是从以前出过的问题里总结的：
- 完整性（行程正文被删减规则删没了）
- 需求匹配度（用户要文化探索，却推了游乐园）
- 真实性（编票价、编景点）
"""
import asyncio

from deepeval.metrics import GEval
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage

from app.utils.logger import app_logger
from app.utils.llm_factory import get_qwen_llm
from deepeval.models import DeepEvalBaseLLM


class QwenJudge(DeepEvalBaseLLM):
    """用千问当 GEval 的裁判（项目里没有 OpenAI 的 key，替掉默认的 gpt-4o）"""

    def __init__(self, model_name: str | None = None):
        """默认用配置里的千问模型"""
        self._model_name = model_name
        super().__init__()

    def load_model(self) -> ChatOpenAI:
        """建裁判用的模型（基类初始化时会调它）"""
        return get_qwen_llm(streaming=False, temperature=0)

    def generate(self, prompt: str) -> str:
        """同步打分时 DeepEval 调这个"""
        result: BaseMessage = self.model.invoke(prompt)
        return result.content

    async def a_generate(self, prompt: str) -> str:
        """异步打分时 DeepEval 调这个"""
        result: BaseMessage = await self.model.ainvoke(prompt)
        return result.content

    def get_model_name(self) -> str:
        """日志和报告里显示的裁判名字"""
        return f"qwen-judge({self._model_name})"


_PARAMS = [LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT]


_BUDGET_CLAUSE = ("2) 正文末尾附有预算明细（交通/住宿/餐饮/门票等构成）。缺任一项即扣分。")
_BUDGET_CLAUSE_NA = ("《本条不适用》当前待判内容为结构化行程清单，本身不含预算明细，"
                     "因此不得因缺少预算而扣分；只需判断第 1 项（天数与上午/下午/晚上时段）是否完整。")

def build_itinerary_metrics(threshold: float = 0.5, require_budget: bool = True) -> list[GEval]:
    """建三项 GEval 打分（每次新建，免得 DeepEval 内部状态互相影响）

    require_budget：给裁判的材料里有没有预算明细
    - True（默认）：材料是模型输出的 Markdown 正文，带预算表，要认真查预算是否完整（离线评测用）
    - False：材料是 plan_to_text 转出来的清单，没有预算，这一条不适用，不扣分（在线质检用）
    """
    judge = QwenJudge()
    completeness = ("判断行程正文是否完整：1) 每天都有『Day X』标题，且当天包含上午/中午/"
                    "下午/晚上四个时段（交通日按城际班次的时刻排：出发之前、在车上、返程之后的时段没有安排属于正常，写着「乘「车次 A→B」」的那一条就是城际交通，都不算缺项），"
                    "天数覆盖需求里的全部出行天数；"
                    + (_BUDGET_CLAUSE if require_budget else _BUDGET_CLAUSE_NA))
    return [
        GEval(name="行程完整性",
              criteria=completeness,
              evaluation_params=_PARAMS, model=judge, threshold=threshold),
        GEval(name="需求匹配度",
              criteria=("对照需求清单判断行程是否匹配：目的地正确；每天行程数量与出行天数一致；"
                        "交通方式与需求一致；行程设计体现旅行风格；按人数与预算给出合理的"
                        "餐饮住宿档次。明显偏离即扣分。"),
              evaluation_params=_PARAMS, model=judge, threshold=threshold),
        GEval(name="真实性（无编造）",
              criteria=("判断行程中的景点、餐厅、门票价格是否真实可信：景点应为目的地真实存在"
                        "的知名景点；餐厅应为当地真实特色；门票价格应与常识一致（如灵隐寺约"
                        " 30 元），不应出现明显虚构的名称或离谱价格。发现编造嫌疑即扣分。"),
              evaluation_params=_PARAMS, model=judge, threshold=threshold),
    ]


_BG_TASKS: set = set()


def plan_to_text(plan_data: dict) -> str:
    """把存在数据库里的清单 JSON 转回一段裁判能读的行程文字（尽量和模型输出的样子一致）"""
    lines: list[str] = [plan_data.get("title", "行程")]
    for day in plan_data.get("itinerary_list", []):
        lines.append(f"\n{day.get('day', '')}：")
        for item in day.get("itinerary", []):
            spots = item.get("scenic_spots_list", [])
            parts = [
                f"{s.get('toponym', '')}（{str(s.get('toponym_desc', ''))[:60]}）"
                for s in spots
            ]
            lines.append(f"{item.get('time', '')}：{'、'.join(parts)}")
    return "\n".join(lines)


async def run_quality_check(plan_data: dict, threshold: float = 0.5, confirmed: str = "") -> None:
    """给一份存好的行程打三项分：通过记 INFO，不通过记 WARNING 和裁判给的理由

    只是事后告警：行程已经发给用户了，质检不会重新生成，也不会拦住什么。
    出了任何错都吞掉，不能影响对话

    confirmed：正文开头代码写的"已确认的交通与住宿"，是裁判的对照基准。以前只给标题，而标题是从行程本身取的城市：
    多了一座没订票的石家庄，标题里也有，裁判照样打 0.9；北京出发的车又被判成"额外添加的北京段"
    """
    title = plan_data.get("title", "未命名行程")
    try:
        case = LLMTestCase(
            input=f"{title}\n{confirmed}".strip(),
            actual_output=plan_to_text(plan_data),
        )
        scores: dict[str, float] = {}
        reasons: list[str] = []
        all_reasons: list[str] = []
        for metric in build_itinerary_metrics(threshold=threshold, require_budget=False):
            await metric.a_measure(case)
            scores[metric.name] = metric.score
            all_reasons.append(f"{metric.name}: {metric.reason}")
            if metric.score < threshold:
                reasons.append(f"{metric.name}: {metric.reason}")

        low = {k: v for k, v in scores.items() if v < threshold}
        if low:
            app_logger.warning(
                f"⚠️ 行程质检未达标: {title} | 分数: {scores} | 问题: {'；'.join(reasons)}"
            )
        else:
            brief = "；".join(all_reasons)
            if len(brief) > 500:
                brief = brief[:500] + "……"
            app_logger.info(f"✅ 行程质检通过: {title} | 分数: {scores} | 理由: {brief}")
    except Exception as e:
        app_logger.warning(f"行程质检执行异常（已忽略）: {title} | {type(e).__name__}: {e}")


def schedule_quality_check(plan_data: dict, confirmed: str = "") -> None:
    """清单存好以后调：起一个后台任务去打分，不耽误回复"""
    task = asyncio.create_task(run_quality_check(plan_data, confirmed=confirmed))
    _BG_TASKS.add(task)
    task.add_done_callback(_BG_TASKS.discard)
