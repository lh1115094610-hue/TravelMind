"""验证封面图代理：地址里没有 key、签名改一位就验不过、旧的带 key 地址怎么换（纯逻辑，不联网；签名随 JWT_SECRET_KEY 变，这里只看对不对）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from urllib.parse import parse_qs, urlparse

from app.services.static_map import rewrite_old_image_url, rewrite_plan_images, static_map_url, verify_location
from app.utils.logger import app_logger

OLD = "https://restapi.amap.com/v3/staticmap?location=121.490317,31.241701&zoom=14&key=这里是一个真key"


def main() -> None:
    """生成一个地址、拆开看、篡改一位、再看旧地址怎么换"""
    url = static_map_url(121.4903172, 31.2417)
    q = parse_qs(urlparse(url).query)
    loc, sig = q["loc"][0], q["sig"][0]
    app_logger.info("路径：{}；loc={}；sig 长度 {}；地址里有 key 吗：{}", urlparse(url).path, loc, len(sig), "key" in url)
    app_logger.info("原样验证：{}", verify_location(loc, sig))
    app_logger.info("坐标改一位：{}", verify_location(loc.replace("121.490317", "121.490318"), sig))
    app_logger.info("签名改一位：{}", verify_location(loc, ("0" if sig[0] != "0" else "1") + sig[1:]))
    app_logger.info("坐标写法不对：{}", verify_location("121.49,31.24", sig))
    new = rewrite_old_image_url(OLD)
    app_logger.info("旧地址换成：{}…（还带 key 吗：{}）", new.split("&sig=")[0], "key" in new)
    app_logger.info("别的地址原样返回：{}", rewrite_old_image_url("https://img.example.com/a.jpg"))
    plan = {"itinerary_list": [{"itinerary": [{"scenic_spots_list": [{"toponym_image": OLD}, {"toponym_image": ""}]}]}]}
    app_logger.info("一份清单换了几处：{}", rewrite_plan_images(plan)[1])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
