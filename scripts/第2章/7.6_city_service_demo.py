"""验证城市清单：Redis 连不上时回落内置清单、不回灌；Redis 好的时候灌进去再从 Redis 读（前半纯逻辑；后半需 Redis）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import redis

from app.services import city_service
from app.utils.logger import app_logger


def unreachable() -> None:
    """把客户端换成一个肯定连不上的端口，模拟 Redis 挂了"""
    city_service._CLIENT = redis.Redis(host="127.0.0.1", port=1, decode_responses=True,
                                       socket_connect_timeout=0.5, socket_timeout=0.5)
    app_logger.info("Redis 连不上：照样拿到 {} 个城市", len(city_service.list_cities("")))
    app_logger.info("搜「福」：{}", [c["name"] for c in city_service.list_cities("福")])


def reachable() -> None:
    """换回 .env 里配的 Redis：先灌、再读、看过期时间"""
    city_service._CLIENT = None
    ok = city_service.sync_cities_to_redis()
    total = len(city_service.list_cities(""))
    ttl = city_service._redis().ttl(city_service._CITY_KEY)
    app_logger.info("灌入 Redis：{}；从 Redis 读到 {} 个；过期时间在 7 天以内：{}", ok, total, 0 < ttl <= 7 * 24 * 3600)


def main() -> None:
    """先演示挂了的样子，再演示好的样子"""
    unreachable()
    reachable()


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
