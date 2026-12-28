"""验证词表意图：确认语要整句命中、查票要交通词加动词或日期、做行程的字眼会把查票挡回去（纯函数）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.intent import detect_intent
from app.utils.logger import app_logger

SAMPLES = [
    "确认",
    "好的！",
    "好的，换成G2吧",
    "明天福州到深圳的高铁",
    "我想坐高铁去杭州玩，明天的",
    "那边冷不冷",
    "冷门景点有哪些",
    "换个目的地吧",
    "我想去杭州旅行\n全程交给 AI 自动确认，无需逐步询问",
]


def main() -> None:
    """每句话扫一遍，打几个后面章节真会用到的字段"""
    for text in SAMPLES:
        it = detect_intent(text)
        app_logger.info("「{}」 确认语={} 像查票={} 问天气={} 要换目的地={} 自动确认={}",
                        text.replace("\n", "⏎"), it.is_confirm_reply, it.looks_like_query,
                        it.weather_object, it.wants_back("destination"), it.auto_confirm)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
