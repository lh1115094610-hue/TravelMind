"""验证长期记忆的数据模型：新用户什么都不填也能建出来，列表都是空的；必填字段少了当场报错（纯逻辑）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pydantic import ValidationError

from app.core.memory_models import TravelRecord, UserMemory
from app.utils.logger import app_logger


def main() -> None:
    """建一个空记忆，再故意少填一个字段"""
    dumped = UserMemory(user_id="demo-user").model_dump()
    app_logger.info("新用户的画像字段={}", sorted(dumped["profile"]))
    app_logger.info("新用户的历史字段={}", sorted(dumped["history"]))
    app_logger.info("住宿偏好的默认值：{}", dumped["history"]["accommodation_preference"])
    try:
        TravelRecord(destination="杭州", start_date="2026-05-01")
    except ValidationError as e:
        app_logger.warning("少填了结束日期 → {}，缺的字段={}", type(e).__name__, [err["loc"][0] for err in e.errors()])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
