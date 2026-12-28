"""验证高德驾车路线怎么被解析成距离、耗时和前几条路段说明（纯函数，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.tools.mcp_parsers import _CITY_COORD, mcp_text, parse_driving_rows
from app.utils.logger import app_logger

SAMPLES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "maps_direction_driving"


def main() -> None:
    """正常一次路线解析出什么；再喂两段坏数据，看它返回空字典"""
    app_logger.info("北京、天津的中心坐标：{} / {}", _CITY_COORD["北京"], _CITY_COORD["天津"])
    raw = json.loads((SAMPLES / "driving_normal.json").read_text(encoding="utf-8"))["content"]
    data = json.loads(mcp_text(raw))
    app_logger.info("原文里 paths[0] 的字段：{}", sorted(data["paths"][0]))
    out = parse_driving_rows(raw)
    app_logger.info("距离 {} 公里，耗时 {}", out["distance_km"], out["duration_text"])
    app_logger.info("路段说明（最多 3 条、120 字）：{}", out["summary"])
    app_logger.info("结果里有没有过路费、红绿灯：{}", [k for k in out])
    app_logger.info("原文不是 JSON：{}；paths 为空：{}",
                    parse_driving_rows("高德挂了"), parse_driving_rows('{"paths": []}'))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
