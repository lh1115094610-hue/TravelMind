"""验证在线质检交给裁判的材料：清单转回的文字、三项打分的名字、在线时\"预算\"那条为什么不扣分（纯逻辑，不调模型）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.quality_check_service import build_itinerary_metrics, plan_to_text
from app.utils.logger import app_logger

PLAN = {"title": "上海 2 日行程", "itinerary_list": [
    {"day": "第1天", "itinerary": [
        {"time": "上午", "scenic_spots_list": [{"toponym": "外滩", "toponym_desc": "09:00 「外滩」沿江步行到外白渡桥，免费，建议停留 2 小时"}]},
        {"time": "晚上", "scenic_spots_list": [{"toponym": "南京东路", "toponym_desc": "19:00 「南京东路」步行街逛吃，人均约 80 元"}]}]},
    {"day": "第2天", "itinerary": [
        {"time": "上午", "scenic_spots_list": [{"toponym": "豫园", "toponym_desc": "09:00 「豫园」门票 40 元，建议停留 2 小时"}]}]},
]}


def main() -> None:
    """转一份清单给裁判看，再对比离线、在线两版\"完整性\"判据的结尾"""
    app_logger.info("交给裁判的材料：\n{}", plan_to_text(PLAN))
    offline = build_itinerary_metrics()
    online = build_itinerary_metrics(require_budget=False)
    app_logger.info("三项打分：{}", [m.name for m in offline])
    app_logger.info("离线评测·完整性判据结尾：…{}", offline[0].criteria[-30:])
    app_logger.info("在线质检·完整性判据结尾：…{}", online[0].criteria[-30:])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
