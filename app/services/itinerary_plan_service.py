"""行程清单：把行程整理成前端"行程清单"页面要的结构，补上景点坐标、图片和路线，存进数据库"""
import asyncio
import re
import uuid
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from sqlalchemy.orm import Mapped

from app.config import settings
from app.data.cities import CITY_PROVINCE
from app.services import amap_client
from app.services.static_map import static_map_url
from app.models.itinerary_plan import ItineraryPlan
from app.models.conversation import Conversation
from app.utils.logger import app_logger
from app.services.quality_check_service import schedule_quality_check


async def get_plan(db: AsyncSession, plan_id: str, conversation_id: uuid.UUID) -> ItineraryPlan | None:
    """按清单 id 和会话 id 查一份行程清单"""
    result = await db.execute(
        select(ItineraryPlan).where(
            ItineraryPlan.plan_id == plan_id,
            ItineraryPlan.conversation_id == conversation_id,
        )
    )
    return result.scalar_one_or_none()


async def get_owned_plan(db: AsyncSession, plan_id: str, user_id: uuid.UUID) -> ItineraryPlan | None:
    """按清单 id 查行程清单，并核对是不是这个用户的

    接口路径 /api/v1/itinerary-plans/{plan_id} 里没有会话 id，所以连会话表核对用户，防止拿别人的清单 id 来看
    """
    result = await db.execute(
        select(ItineraryPlan)
        .join(Conversation, Conversation.id == ItineraryPlan.conversation_id)
        .where(ItineraryPlan.plan_id == plan_id, Conversation.user_id == user_id)
    )
    return result.scalar_one_or_none()


class ScenicSpot(BaseModel):
    """景点"""
    toponym: str = Field(description="景点名称")
    toponym_desc: str = Field(description="景点介绍，50-100字")
    toponym_image: str = Field(description="封面图 URL，无则空字符串")
    toponym_image_list: list[str] = Field(description="图片列表，无则空数组")
    longitude: float | None = Field(default=None, description="经度")
    latitude: float | None = Field(default=None, description="纬度")


class ItineraryItem(BaseModel):
    """时段安排"""
    time: str = Field(description="时段，如：上午/下午/晚上")
    scenic_spots_list: list[ScenicSpot]


class ItineraryDay(BaseModel):
    """一天"""
    id: str = Field(description="唯一标识，随机字符串")
    day: str = Field(description="第几天，如：第一天")
    itinerary: list[ItineraryItem]
    route_polylines: list[list[float]] = Field(default_factory=list)


class TravelItinerary(BaseModel):
    """行程清单（前端行程清单页面用的数据）"""
    title: str = Field(description="行程标题")
    itinerary_list: list[ItineraryDay]

_SLOT_TIME_LABELS = (
    ("morning", "上午"), ("noon", "中午"), ("afternoon", "下午"), ("evening", "晚上"),
)


_LEAD_TIME_RE = re.compile(r"^\s*\d{1,2}[:：]\d{2}(\s*[-~—]\s*\d{1,2}[:：]\d{2})?\s*(前后|左右)?\s*")

_PLACE_MARK_RE = re.compile(r"「([^「」]{1,24})」")


def _spot_from_text(text: str) -> ScenicSpot:
    """代码拼清单时，把一条行程文字变成一个景点：开头那一截当景点名，整条当介绍（图片、坐标后面再补）

    一定要先去掉开头的时间：按冒号切的话，"09:00 天安门广场观升旗"会被切成"09"，
    后面拿"09"去高德搜坐标和图片，整份清单就既没坐标也没图了
    """
    text = text.strip()
    m = _PLACE_MARK_RE.search(text)
    head = m.group(1).strip() if m else re.split(r"[，,。；;：:\s（(]", _LEAD_TIME_RE.sub("", text), maxsplit=1)[0][:24]
    return ScenicSpot(
        toponym=head or text[:24], toponym_desc=text,
        toponym_image="", toponym_image_list=[],
    )

def _fallback_title(markdown: str, days: int) -> str:
    """清单标题：用正文的第一行，没有就叫"N 天行程规划"
    """
    for line in (markdown or "").splitlines():
        head = line.strip().lstrip("#＊* ").strip()
        if head:
            return head[:30]
    return f"{days} 天行程规划"


def _plan_from_structure(days: list[dict], markdown: str = "") -> TravelItinerary:
    """直接用状态里检查过的 itinerary_body 拼一份清单，不经过任何模型"""
    out: list[ItineraryDay] = []
    for d in days or []:
        if not isinstance(d, dict):
            continue
        items = [
            ItineraryItem(
                time=label,
                scenic_spots_list=[_spot_from_text(str(t)) for t in (d.get(key) or []) if str(t).strip()],
            )
            for key, label in _SLOT_TIME_LABELS if d.get(key)
        ]
        out.append(ItineraryDay(
            id=uuid.uuid4().hex[:12],
            day=f"第{d.get('day')}天",
            itinerary=items,
        ))
    cities = [c for c in dict.fromkeys(str(d.get("city") or "").strip() for d in days or [] if isinstance(d, dict)) if c]
    title = f"{'·'.join(cities)} {len(out)} 日行程" if cities else _fallback_title(markdown, len(out))
    return TravelItinerary(title=title, itinerary_list=out)

def _clean_keyword(name: str) -> str:
    """整理一下景点名再拿去高德搜：去掉"1.""2、"这种序号和括号里的备注

    比如"1.杭州东站（返程）"原样搜是搜不到的
    """
    name = re.sub(r"^\s*\d+\s*[.、．:：]\s*", "", name)
    name = re.sub(r"[（(][^（）()]*[)）]", "", name)
    return name.strip()


_NOT_A_PLACE_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:[GDCZTKSYL]\d{1,5}|(?:[A-Z][A-Z0-9]|\d[A-Z])\d{3,4})(?![0-9])|返程|回程|抵达|航班|自由安排"
)
_PAREN_RE = re.compile(r"[（(]([^（）()]+)[)）]")

_POI_CACHE: dict[tuple[str, str], dict | None] = {}
_POI_CACHE_MAX = 2000


def _not_a_place(name: str) -> bool:
    """车次、航班、返程、光一个城市名，这些都不拿去搜"""
    cleaned = _clean_keyword(name).removesuffix("市")
    return bool(_NOT_A_PLACE_RE.search(name)) or cleaned in CITY_PROVINCE


def _search_city(name: str, day_city: str) -> str:
    """在哪个城市里搜：名字括号里写了城市（"汉庭酒店（上海）"）就用它，否则用当天所在城市"""
    m = _PAREN_RE.search(name)
    inner = (m.group(1).strip().removesuffix("市") if m else "")
    return inner if inner in CITY_PROVINCE else day_city


async def _search_poi(client: httpx.AsyncClient, city: str, keywords: list[str]) -> dict | None:
    """按顺序换着关键词搜，返回第一个搜到的地点；city 不为空时只在这个城市里搜"""
    for kw in keywords:
        key = (city, kw)
        if key in _POI_CACHE:
            if _POI_CACHE[key] is not None:
                return _POI_CACHE[key]
            continue
        params = {"keywords": kw, "offset": 1}
        if city:
            params.update(city=city, citylimit="true")
        data = await amap_client.get_json(client, "place_text", "https://restapi.amap.com/v3/place/text", params)
        if data is None or data.get("status") != "1":
            continue
        poi = (data.get("pois") or [None])[0]
        if len(_POI_CACHE) >= _POI_CACHE_MAX:
            _POI_CACHE.pop(next(iter(_POI_CACHE)))
        _POI_CACHE[key] = poi
        if poi:
            return poi
    return None


def _apply_poi(spot: ScenicSpot, poi: dict) -> None:
    """把搜到的坐标和照片填进景点（已经有的不覆盖）"""
    if spot.longitude is None and poi.get("location"):
        try:
            lng, lat = poi["location"].split(",")[:2]
            spot.longitude, spot.latitude = float(lng), float(lat)
        except (ValueError, IndexError):
            pass
    photos = [
        p["url"].replace("http://", "https://")
        for p in (poi.get("photos") or []) if p.get("url")
    ]
    if not spot.toponym_image and photos:
        spot.toponym_image = photos[0]
    if not spot.toponym_image_list and photos:
        spot.toponym_image_list = photos
    if not spot.toponym_image and spot.longitude is not None:
        spot.toponym_image = static_map_url(spot.longitude, spot.latitude)


async def _enrich_spots(plan: TravelItinerary, day_cities: list[str] | None = None) -> None:
    """用高德地点搜索给景点补坐标和图片

    清单是按行程文字拼的，本身没有图片和经纬度。先用整理过的景点名搜，搜不到再用原名搜。
    day_cities[i] 是第 i 天在哪座城，有就只在那座城里搜。
    同名的景点只搜一次；车次、航班、返程这类不是地点的不搜。
    高德的坐标和前端用的腾讯地图是同一个坐标系，不用转换
    """
    if not settings.amap_api_key:
        return
    groups: dict[tuple[str, str], list[ScenicSpot]] = {}
    total = skipped = 0
    for i, day in enumerate(plan.itinerary_list):
        day_city = (day_cities[i] if day_cities and i < len(day_cities) else "") or ""
        for item in day.itinerary:
            for spot in item.scenic_spots_list:
                total += 1
                if spot.longitude is not None and spot.toponym_image:
                    continue
                if _not_a_place(spot.toponym):
                    skipped += 1
                    continue
                city = _search_city(spot.toponym, day_city)
                groups.setdefault((city, _clean_keyword(spot.toponym) or spot.toponym), []).append(spot)

    async with httpx.AsyncClient(timeout=8) as client:
        found = await asyncio.gather(*(
            _search_poi(client, city, list(dict.fromkeys([kw] + [s.toponym for s in spots])))
            for (city, kw), spots in groups.items()
        ))
    filled = 0
    for spots, poi in zip(groups.values(), found):
        if poi:
            for spot in spots:
                _apply_poi(spot, poi)
            filled += len(spots)
    app_logger.info(f"🗺️ 清单补坐标：{total} 个条目，跳过非地点 {skipped} 个，"
                    f"去重后查 {len(groups)} 个名字，补上 {filled} 个")

async def _enrich_routes(plan: TravelItinerary) -> None:
    """用高德驾车路线给每天补路线

    每天按景点顺序，相邻两个景点之间查一条驾车路线，把坐标排成 [纬度,经度,...] 存进 route_polylines。
    某一段查失败就存空列表，前端会画直线。
    （以前用腾讯的路线接口，它每天的调用次数很容易用完，就换成了高德，坐标系是一样的）
    """
    if not settings.amap_api_key:
        return
    url = "https://restapi.amap.com/v3/direction/driving"

    async def _route(client: httpx.AsyncClient, a, b) -> list[float]:
        """查 a 到 b 的一段驾车路线，坐标排成 [纬度,经度,...]；查失败返回空列表"""
        data = await amap_client.get_json(client, "driving", url, {
            "origin": f"{a.longitude},{a.latitude}",
            "destination": f"{b.longitude},{b.latitude}",
        })
        try:
            steps = data["route"]["paths"][0]["steps"]
            flat: list[float] = []
            for step in steps:
                for pair in step["polyline"].split(";"):
                    lng, lat = pair.split(",")[:2]
                    flat.extend([float(lat), float(lng)])
            return flat
        except Exception:
            return []

    async with httpx.AsyncClient(timeout=8) as client:
        per_day = []
        for day in plan.itinerary_list:
            spots = [
                s for item in day.itinerary for s in item.scenic_spots_list
                if s.latitude is not None and s.longitude is not None
            ]
            per_day.append((day, [_route(client, a, b) for a, b in zip(spots, spots[1:])]))
        results = await asyncio.gather(*(asyncio.gather(*coros) for _, coros in per_day))
        for (day, _), routes in zip(per_day, results):
            if routes:
                day.route_polylines = list(routes)


def _plan_defect(plan: TravelItinerary, expected_days: int = 0) -> str:
    """存之前检查一下清单能不能用：返回问题说明，空字符串表示没问题

    同一个会话的清单每次都是覆盖更新的。要是传进来的逐日结构是空的或天数不对，
    不检查就会把一份好好的清单盖成空壳。所以不能用的清单不许存
    """
    days = plan.itinerary_list
    if not days:
        return "清单为空（0 天）"
    spots = sum(len(item.scenic_spots_list) for day in days for item in day.itinerary)
    if spots == 0:
        return f"清单 {len(days)} 天但无任何景点条目"
    if expected_days and len(days) != expected_days:
        return f"天数不符（清单 {len(days)} 天，应为 {expected_days} 天）"
    return ""


async def _latest_plan(db: AsyncSession, conversation_id) -> ItineraryPlan | None:
    """这个会话最新的那份清单（一个会话只保留一份，每次重新生成都是覆盖它）"""
    return (await db.execute(
        select(ItineraryPlan)
        .where(ItineraryPlan.conversation_id == conversation_id)
        .order_by(ItineraryPlan.created_at.desc())
        .limit(1)
    )).scalar_one_or_none()


async def latest_plan_id(db: AsyncSession, conversation_id) -> str | None:
    """这个会话已有清单的 id，还没有就返回 None。行程没变的那几轮用它把清单按钮再挂一次"""
    row = await _latest_plan(db, conversation_id)
    return row.plan_id if row is not None else None


async def generate_plan(
        db: AsyncSession, conversation_id: uuid.UUID, markdown: str,
        structure: list[dict] | None = None,
) -> Mapped[str]:
    """把行程整理成清单存进数据库，返回清单 id（失败就抛异常，调用方推一条"生成失败"）

    清单直接用 structure（状态里检查过的 itinerary_body）逐条拼，不经过任何模型：和聊天里的行程正文逐条一致，
    哪天、哪个时段、写了什么都一样。以前先让 DeepSeek 从正文里重新提炼一遍，它按"景点"挑，午餐、退房这类会被丢掉，
    还会按常识自己补介绍，每次多等 30 秒左右，后来去掉了。markdown 在没有城市时拿来当标题，开头的已确认段给质检对照
    """
    expected_days = len(structure) if structure else 0
    if not structure:
        raise ValueError("没有结构化行程（itinerary_body），无法生成清单")
    plan = _plan_from_structure(structure, markdown)
    defect = _plan_defect(plan, expected_days)
    if defect:
        raise ValueError(f"行程清单不可用（{defect}），已放弃落库以保护上一版清单")

    try:
        day_cities = [str(d.get("city") or "") for d in (structure or []) if isinstance(d, dict)]
        await _enrich_spots(plan, day_cities)
        await _enrich_routes(plan)
    except Exception:
        app_logger.warning("行程POI/路线增强失败（不带坐标和图片照样落库）", exc_info=True)

    row = await _latest_plan(db, conversation_id)

    if row is not None:
        row.plan_data = plan.model_dump()
        row.status = 1
        app_logger.info(f"行程清单已覆盖更新: {row.plan_id} ({plan.title})")
    else:
        row = ItineraryPlan(
            plan_id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            plan_data=plan.model_dump(),
            status=1,
        )
        db.add(row)
        app_logger.info(f"行程清单已生成: {row.plan_id} ({plan.title})")
    await db.commit()

    head, sep, _ = (markdown or "").partition("### 详细行程")
    schedule_quality_check(plan.model_dump(), head.strip() if sep else "")
    return row.plan_id
