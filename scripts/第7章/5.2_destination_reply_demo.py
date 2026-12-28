"""验证目的地步的回复怎么拼：天数提醒在最前、天气放进各城介绍、结尾问句在最后（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.destination_reply import (compose_destination_reply, missing_city_sections,
                                            split_tail_question)
from app.utils.logger import app_logger

BODY = """### 杭州
杭州是江南水乡的代表，西湖十景四季各有看头。
- 西湖：一步一景，环湖骑行最舒服
- 灵隐寺：古刹清幽，适合安静待一上午

### 苏州
苏州以园林和评弹闻名，节奏慢，适合慢逛。
- 拙政园：中国四大名园之一
- 平江路：沿河老街，夜里更好看

请问是否按『北京 → 杭州 → 苏州 → 北京』的顺序游玩？"""

BLOCKS = [
    ("杭州", "出发日期前后（2026-05-01至2026-05-03）的天气概况如下：\n"
             "- 2026-05-01：白天晴，气温14~24°C\n- 2026-05-02：白天多云，气温15~25°C"),
    ("苏州", "出发日期前后（2026-05-01至2026-05-03）的天气概况如下：\n"
             "- 2026-05-01：白天晴，气温13~23°C"),
]
NOTE = "⚠️ 您选了 2 个目的地，按每座城至少 2 天算，至少需要 4 天，目前是 3 天。"


def main() -> None:
    """先拆问句、再查哪座城没写介绍，最后拼两种情况"""
    app_logger.info("拆出来的结尾问句：{}", split_tail_question(BODY)[1])
    app_logger.info("两座城都写了介绍：缺={}", missing_city_sections(BODY, ["杭州", "苏州"]))
    app_logger.info("换成杭州、南京：缺={}", missing_city_sections(BODY, ["杭州", "南京"]))
    app_logger.info("天气放进各城介绍里：\n{}", compose_destination_reply(BODY, BLOCKS, NOTE))
    lonely = "上海一句话介绍。\n请问您是否确认选择 上海 作为旅行目的地？"
    app_logger.info("回复里没有这座城的介绍时，接在最后：\n{}", compose_destination_reply(
        lonely, [("南京", "未来 2 天天气概况如下：\n- 2026-05-01：白天晴，气温13~23°C")], ""))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
