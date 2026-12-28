"""验证补坐标和路线：哪些条目不拿去搜、同名的只搜一次、没照片的用代理地图当封面、相邻两点查一条路线（顶替高德接口，不联网）"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services import amap_client
from app.services.itinerary_plan_service import (
    _clean_keyword, _enrich_routes, _enrich_spots, _not_a_place, _plan_from_structure, _search_city)
from app.utils.logger import app_logger

DAYS = [{"day": 1, "city": "上海", "morning": ["09:00 「外滩」沿江步行", "10:30 「外滩」拍照（同名，只搜一次）"],
         "noon": ["12:00 「城隍庙」小吃，人均 50 元"],
         "afternoon": ["14:00 乘「G31 上海→天津」出发", "自由安排：下午在上海街区闲逛"],
         "evening": ["19:00 「汉庭酒店（天津）」办理入住"]}]
SEARCHED: list[tuple] = []


async def fake_get_json(client, api, url, params, retries=2):
    """顶替高德：记下搜了什么；外滩有照片，城隍庙只有坐标，驾车返回一小段路线"""
    if api == "driving":
        return {"route": {"paths": [{"steps": [{"polyline": "121.49,31.24;121.49,31.23"}]}]}}
    SEARCHED.append((params.get("city"), params["keywords"]))
    pois = {"外滩": {"location": "121.490317,31.241701", "photos": [{"url": "http://img.example.com/bund.jpg"}]},
            "城隍庙": {"location": "121.492000,31.227000", "photos": []}}
    return {"status": "1", "pois": [pois[params["keywords"]]] if params["keywords"] in pois else []}


async def main() -> None:
    """先看几个判断函数，再给一天的清单补坐标、补路线"""
    for name in ("G31 上海→天津", "自由安排：下午闲逛", "上海市", "1.杭州东站（返程）", "汉庭酒店（天津）"):
        app_logger.info("{!r}：不搜={} 关键词={!r} 在哪搜={!r}", name, _not_a_place(name), _clean_keyword(name),
                        _search_city(name, "上海"))
    plan = _plan_from_structure(DAYS)
    await _enrich_spots(plan, ["上海"])
    app_logger.info("实际发出的搜索：{}", SEARCHED)
    for it in plan.itinerary_list[0].itinerary:
        for s in it.scenic_spots_list:
            cover = s.toponym_image.split("&sig=")[0] + "&sig=…" if "&sig=" in s.toponym_image else s.toponym_image
            app_logger.info("  {} → 坐标={} 封面={}", s.toponym, (s.longitude, s.latitude), cover or "（无）")
    await _enrich_routes(plan)
    app_logger.info("路线：{} 段，第一段 {}", len(plan.itinerary_list[0].route_polylines), plan.itinerary_list[0].route_polylines[0])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    amap_client.get_json = fake_get_json
    asyncio.run(main())
