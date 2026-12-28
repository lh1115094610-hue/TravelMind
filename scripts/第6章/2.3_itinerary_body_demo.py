"""验证 ItineraryBody 的四条硬约束，看校验不过时回给模型的是什么话（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pydantic import ValidationError
from app.tools.itinerary_tools import ItineraryBody
from app.utils.logger import app_logger

CTX = {"travel_days": 3, "home": "北京", "return_code": "G40", "local": False}

FULL_DAY = {
    "morning": ["09:00 西湖断桥到平湖秋月环湖步行，建议停留 3 小时，免费"],
    "noon": ["12:00 知味观小笼和猫耳朵，人均约 60 元，排队约 20 分钟"],
    "afternoon": ["14:00 中国丝绸博物馆免费参观，需提前一天预约，停留 2 小时"],
    "evening": ["18:30 湖滨银泰晚餐后看音乐喷泉，19:00 和 20:00 各一场"],
    "tips": ["西湖景区不收门票，雷峰塔等单点收费，建议提前在官方小程序购票"],
}
LAST_DAY = {**FULL_DAY, "afternoon": ["14:05 乘 G40 回北京，提前 1 小时到站取票安检"], "evening": []}


def _errors_text(e: ValidationError) -> str:
    """真身在环节 3 的片⑦才写到，这里先放一份一样的，好现在就看校验结果"""
    parts = []
    for it in e.errors()[:5]:
        msg = str(it["msg"]).removeprefix("Value error, ")
        loc = ".".join(str(x) for x in it["loc"])
        parts.append(f"{loc} → {msg}" if loc else msg)
    return "；".join(parts)


def day(n: int, **override) -> dict:
    """拼一天：默认四个时段都写满，override 用来制造各种缺口"""
    return {"day": n, "city": "杭州", **FULL_DAY, **override}


CASES = [
    ("完整的 3 天", [day(1), day(2), {"day": 3, "city": "杭州", **LAST_DAY}]),
    ("天序号重复", [day(1), day(1), {"day": 3, "city": "杭州", **LAST_DAY}]),
    ("少了第 2 天", [day(1), {"day": 3, "city": "杭州", **LAST_DAY}]),
    ("第 1 天中午空着", [day(1, noon=[]), day(2), {"day": 3, "city": "杭州", **LAST_DAY}]),
    ("有一条只写了 3 个字", [day(1, morning=["逛西湖"]), day(2), {"day": 3, "city": "杭州", **LAST_DAY}]),
    ("末日没写返程", [day(1), day(2), day(3)]),
]


def main() -> None:
    """六种交法各校验一次"""
    for label, days in CASES:
        try:
            body = ItineraryBody.model_validate({"days": days}, context=CTX)
        except ValidationError as e:
            app_logger.info("{}：❌ {}", label, _errors_text(e))
        else:
            app_logger.info("{}：✅ 通过，{} 天", label, len(body.days))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
