"""验证酒店解析的两层：按样本取、取不到走兼容层；都取不到就给品牌；查询参数怎么拼（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.capabilities.hotel_multi_segment.hotel_parser import brand_fallback, build_args, hotels_from_raw, stay_nights
from app.utils.logger import app_logger

SAMPLE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "searchHotels" / "hotel_star.json"

OTHER_FORMAT = json.dumps({"data": {"page": 1, "items": [
    {"hotel_name": "测试酒店（西湖店）", "price_per_night": "¥388", "score": "4.6分", "addr": "西湖区北山街 1 号"},
    {"hotel_name": "测试酒店（滨江店）", "total_price": 600, "score": 4.2, "addr": "滨江区江南大道 2 号"},
]}}, ensure_ascii=False)


def main() -> None:
    """真实样本、换了格式的返回、什么都没有的返回各解析一次，再看品牌和参数"""
    nights = stay_nights("2026-11-12", "2026-11-14")
    app_logger.info("11-12 入住、11-14 离店：{} 晚；日期倒过来：{} 晚", nights, stay_nights("2026-11-14", "2026-11-12"))
    real = hotels_from_raw(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"], nights, 3)
    for h in real:
        app_logger.info("  样本：{} {}元/晚 总价{} {}星", h.hotelName, h.pricePerNight, h.totalPrice, h.starRating)
    other = hotels_from_raw(OTHER_FORMAT, nights, 3)
    for h in other:
        app_logger.info("  兼容层：{} {}元/晚 总价{} {}分 {}", h.hotelName, h.pricePerNight, h.totalPrice, h.starRating, h.address)
    app_logger.info("什么都解析不出来：{}", hotels_from_raw("酒店服务挂了", nights, 3))
    for level in ("经济型", "星级酒店", "民宿", "青年旅社", "随便"):
        app_logger.info("品牌兜底·{}：{}", level, [b.brandName for b in brand_fallback(level)])
    app_logger.info("查询参数：{}", build_args(SimpleNamespace(), "杭州", "2026-11-12", nights, 2, "星级酒店", 10))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
