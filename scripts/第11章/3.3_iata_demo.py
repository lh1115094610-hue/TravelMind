"""验证城市名换机场三字码：去掉\"市\"\"地区\"这类后缀，表里没有的返回空串，不猜（纯函数，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.express_planning_service import _iata
from app.utils.logger import app_logger


def main() -> None:
    """六个写法各换一次"""
    for city in ("北京", "上海市", "喀什地区", "西双版纳", "苏州", ""):
        app_logger.info("{!r} → {!r}", city, _iata(city))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
