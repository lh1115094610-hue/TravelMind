"""验证住宿卡片的数据：怎么挑一家、候选怎么重新编号、提交时按模式核对（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.hotel_multi_segment.hotel_agent_tool import (
    _PAYLOAD_CACHE, _reid, hotel_rank, pick_best_hotel, validate_hotel_multi_submission)
from app.capabilities.hotel_multi_segment.hotel_parser import brand_fallback, hotels_from_raw
from app.capabilities.hotel_multi_segment.hotel_skill_schema import (
    HotelMultiSegmentItem, HotelMultiSegmentPayload, HotelMultiSegmentSubmitPayload, HotelSubmitSelection)
from app.utils.logger import app_logger

SAMPLE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "searchHotels" / "hotel_economy.json"


def submit(*picks: tuple) -> str:
    """按 (segment_id, mode, hotel_id, brand_id) 拼一次提交，返回核对结果"""
    segs = [HotelSubmitSelection(segment_id=s, mode=m, hotel_id=h, brand_id=b) for s, m, h, b in picks]
    r = validate_hotel_multi_submission(HotelMultiSegmentSubmitPayload(segments=segs), cache_key="会话A")
    tail = f" texts={r.texts} prices={r.prices}" if r.ok else ""
    return f"{r.code}：{r.msg}{tail}"


def main() -> None:
    """上海查到门店、苏州降级成品牌，拼一张两站的卡片，再拿五种提交去核对"""
    hotels = hotels_from_raw(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"], 2, 10)
    best = pick_best_hotel(hotels)
    app_logger.info("8 家里挑：{} {}元/晚 {}星（排序分 {}）", best.hotelName, best.pricePerNight, best.starRating,
                    hotel_rank(best.pricePerNight, best.starRating))
    app_logger.info("14 元/晚的排序分：{}；全是这种价时挑：{}", hotel_rank(14, 5.0),
                    pick_best_hotel([h.model_copy(update={"pricePerNight": 14.0}) for h in hotels[:2]]))
    common = {"checkInDate": "2026-11-12", "checkOutDate": "2026-11-14", "guestCount": 2, "priceLevel": "经济型"}
    h1 = HotelMultiSegmentItem(segment_id="h1", city="上海", mode="hotel", **common,
                               hotel_list=_reid("h1", hotels[:3], "hotel_id"), brand_list=[])
    h2 = HotelMultiSegmentItem(segment_id="h2", city="苏州", mode="brand", **common,
                               hotel_list=[], brand_list=_reid("h2", brand_fallback("经济型")[:3], "brand_id"))
    app_logger.info("重新编号：h1={} h2={}", [x.hotel_id for x in h1.hotel_list], [x.brand_id for x in h2.brand_list])
    _PAYLOAD_CACHE.store(HotelMultiSegmentPayload(segments=[h1, h2]), "会话A")
    app_logger.info("都选对了：{}", submit(("h1", "hotel", "h1-2", ""), ("h2", "brand", "", "h2-1")))
    app_logger.info("模式对不上：{}", submit(("h1", "brand", "", "h2-1"), ("h2", "brand", "", "h2-1")))
    app_logger.info("编号是别的段的：{}", submit(("h1", "hotel", "h2-1", ""), ("h2", "brand", "", "h2-1")))
    app_logger.info("漏了一站：{}", submit(("h1", "hotel", "h1-1", "")))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
