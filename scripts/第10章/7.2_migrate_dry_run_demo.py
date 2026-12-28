"""验证迁移脚本用的那个函数：同一份清单换两次，第二次一处都不换（重复执行是安全的）（纯函数，不连数据库）"""
import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.static_map import rewrite_plan_images
from app.utils.logger import app_logger

OLD = "https://restapi.amap.com/v3/staticmap?location={}&zoom=14&key=这里是一个真key"
PLAN = {"title": "上海 2 日行程", "itinerary_list": [
    {"itinerary": [{"scenic_spots_list": [{"toponym_image": OLD.format("121.490317,31.241701")},
                                          {"toponym_image": "https://img.example.com/yuyuan.jpg"}]}]},
    {"itinerary": [{"scenic_spots_list": [{"toponym_image": OLD.format("121.492000,31.227000")}]}]},
]}


def main() -> None:
    """换一次、再换一次，看原来那份动没动"""
    first, n1 = rewrite_plan_images(copy.deepcopy(PLAN))
    second, n2 = rewrite_plan_images(copy.deepcopy(first))
    app_logger.info("第一次换了 {} 处，第二次换了 {} 处", n1, n2)
    app_logger.info("换完还有带 key 的地址吗：{}", any("key=" in s["toponym_image"] for d in first["itinerary_list"]
                                               for it in d["itinerary"] for s in it["scenic_spots_list"]))
    app_logger.info("传进去的是副本，原来那份还是旧地址：{}", PLAN["itinerary_list"][0]["itinerary"][0]["scenic_spots_list"][0]["toponym_image"].startswith("https://restapi"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
