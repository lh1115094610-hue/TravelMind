"""验证高德统一客户端：同一个接口两次发起至少隔 1/QPS 秒；被限流就等一会儿重发；被拒的照样返回（纯逻辑，不联网）"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services import amap_client
from app.utils.logger import app_logger


class FakeResponse:
    """顶替 httpx.Response：只有 headers 和 json()"""

    def __init__(self, data: dict):
        """data 是高德会返回的那段 JSON"""
        self.headers = {"content-type": "application/json"}
        self._data = data

    def json(self) -> dict:
        """原样交回"""
        return self._data


class FakeClient:
    """顶替 httpx.AsyncClient：按剧本依次返回几段 JSON，记下每次请求的发起时间"""

    def __init__(self, script: list[dict]):
        """script 是依次要返回的 JSON"""
        self.script, self.times = list(script), []

    async def get(self, url: str, params: dict) -> FakeResponse:
        """记时间，吐下一段"""
        self.times.append(asyncio.get_running_loop().time())
        return FakeResponse(self.script.pop(0))


async def main() -> None:
    """连发 4 次看间隔；再演一次被限流两次后成功；最后看被拒的返回什么"""
    ok = {"status": "1", "infocode": "10000", "pois": [{"name": "外滩"}]}
    client = FakeClient([ok] * 4)
    for _ in range(4):
        await amap_client.get_json(client, "place_text_demo", "https://example/place", {"keywords": "外滩"})
    gaps = [round(b - a, 1) for a, b in zip(client.times, client.times[1:])]
    app_logger.info("QPS=3 连发 4 次，相邻两次发起间隔（秒）：{}", gaps)

    throttled = {"status": "0", "infocode": "10021", "info": "CUQPS_HAS_EXCEEDED_THE_LIMIT"}
    client = FakeClient([throttled, throttled, ok])
    data = await amap_client.get_json(client, "driving_demo", "https://example/driving", {})
    app_logger.info("被限流两次后：一共发了 {} 次，拿到 {}", len(client.times), data["pois"][0]["name"])

    client = FakeClient([throttled] * 3)
    app_logger.info("一直被限流：{}", await amap_client.get_json(client, "staticmap_demo", "https://example/static", {}))
    rejected = {"status": "0", "infocode": "10001", "info": "INVALID_USER_KEY"}
    got = await amap_client.get_json(FakeClient([rejected]), "geo_demo", "https://example/geo", {})
    app_logger.info("key 不对被拒：照样返回，status={}", got["status"])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    asyncio.run(main())
