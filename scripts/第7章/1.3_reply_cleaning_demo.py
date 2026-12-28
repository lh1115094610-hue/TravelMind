"""验证两类清理：协议标记和工具痕迹整段删、模型自己写的天气只删那一句（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.reply_cleaning import _scrub_leak_text, _strip_model_weather
from app.utils.logger import app_logger

CASES = [
    ("千问把自带的工具模板漏进了正文",
     "✿FUNCTION✿: search_travel_info\n✿ARGS✿: {\"query\": \"杭州 西湖\"}\n好的，杭州的西湖值得一去。"),
    ("模型复述了工具名和参数行",
     "我将使用以下参数调用 record_requirement_tool：\n- departure_city: 北京\n- travel_days: 3\n已为您记录需求。"),
    ("一整段介绍里夹了一句气温",
     "上海是中国的经济中心。11 月气温 12~19℃，早晚偏凉，建议带外套。推荐外滩、豫园、武康路。"),
    ("整行都是天气",
     "**杭州**：西湖、灵隐寺值得一看。\n实时天气：今天小雨。\n请问您是否确认选择 杭州 作为旅行目的地？"),
]


def main() -> None:
    """四段模型回复各清一遍，先清协议标记，再删天气句"""
    for label, raw in CASES:
        scrubbed = _scrub_leak_text(raw)
        app_logger.info("{}", label)
        app_logger.info("  原文 {} 字 → 清掉标记后 {} 字：{}", len(raw), len(scrubbed),
                        scrubbed.replace("\n", " ⏎ "))
        app_logger.info("  再删掉天气句：{}", _strip_model_weather(scrubbed).replace("\n", " ⏎ "))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
