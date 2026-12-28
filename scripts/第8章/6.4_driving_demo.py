"""验证自驾卡片：什么时候轮到自驾、一段路线写成什么文字、提交时只核对段在不在（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.driving_multi_segment.driving_agent_tool import _PAYLOAD_CACHE, validate_driving_submission
from app.capabilities.driving_multi_segment.driving_flow import _fmt_route, driving_card_mode
from app.capabilities.driving_multi_segment.driving_skill_schema import (
    DrivingMultiSegmentPayload, DrivingSegment, DrivingSubmitPayload, DrivingSubmitSelection)
from app.utils.logger import app_logger

REQ = {"departure_city": "北京", "travel_days": 4, "departure_date": "2026-05-01"}


def state(transport: list) -> dict:
    """北京出发去天津，表单勾了哪些交通方式"""
    return {"user_requirement": {**REQ, "transport_types": transport}, "selected_destination": "天津"}


def submit(*sids: str) -> str:
    """按段号拼一次提交，返回核对结果"""
    r = validate_driving_submission(
        DrivingSubmitPayload(segments=[DrivingSubmitSelection(segment_id=s) for s in sids]), cache_key="会话A")
    return f"{r.code}：{r.msg}"


def main() -> None:
    """三种表单看轮不轮到自驾，再看文字和提交核对"""
    for label, t in (("只勾自驾", ["driving"]), ("自驾和高铁都勾", ["driving", "train"]), ("什么都没勾", [])):
        app_logger.info("{}：发自驾卡片={}", label, driving_card_mode(state(t)))
    ok = DrivingSegment(segment_id="s1", from_="北京", to="天津", date="2026-05-01", ok=True,
                        distance_km=126.0, duration_text="01:51", summary="沿正义路向北行驶427米右转")
    bad = DrivingSegment(segment_id="s2", from_="天津", to="北京", date="2026-05-04", ok=False,
                         distance_km=0, duration_text="", summary="")
    app_logger.info("查到的段：{}；没查到的段：{}", _fmt_route(ok), _fmt_route(bad))
    _PAYLOAD_CACHE.store(DrivingMultiSegmentPayload(segments=[ok, bad]), "会话A")
    app_logger.info("只确认了查到的那段：{}", submit("s1"))
    app_logger.info("一段都没确认：{}", submit())


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
