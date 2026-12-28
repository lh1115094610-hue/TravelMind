"""验证住宿卡片的约定：四份结构各有哪些字段、两种模式各用哪个列表（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.hotel_multi_segment.hotel_skill_schema import (
    HotelBrand, HotelMultiSegmentItem, HotelOption, HotelSegmentInput, HotelSubmitSelection)
from app.utils.logger import app_logger


def main() -> None:
    """按声明顺序列出字段名：前端组件就是照着这些名字取值的"""
    for cls in (HotelSegmentInput, HotelMultiSegmentItem, HotelOption, HotelBrand, HotelSubmitSelection):
        app_logger.info("{:<22} {}", cls.__name__, list(cls.__annotations__))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
