"""多段自驾卡片的数据：同时查每一段的驾车路线，拼成卡片要的数据；用户提交后核对一下

和多段航班一个思路：
  1. 数据是真的：用项目里已有的高德驾车工具（maps_direction_driving），不写假数据；
  2. 几段同时查（asyncio.gather），总共只等最慢的那一段；
  3. 这里只负责拼数据：拿原文 → parse_driving_rows 解析 → 拼成 DrivingMultiSegmentPayload；
  4. 用户只需确认：每段只取高德默认的那条路线，不能挑策略，也不检查时间和路线；
  5. 提交时只核对 segment_id 在不在、段全不全（没有班次号、路线策略可核对）
"""
import asyncio
from typing import Any, Optional

from langchain_core.tools import BaseTool

from app.capabilities.base import PayloadCache
from app.capabilities.driving_multi_segment.driving_skill_schema import (
    DrivingLeg,
    DrivingMultiSegmentPayload,
    DrivingSegment,
    DrivingSubmitPayload,
    DrivingSubmitResult,
)
from app.tools.mcp_parsers import _CITY_COORD, parse_driving_rows
from app.tools.mcp_tools import get_driving_tools
from app.utils.logger import app_logger

_QUERY_TOOL: Optional[BaseTool] = None

_PAYLOAD_CACHE: PayloadCache[DrivingMultiSegmentPayload] = PayloadCache("driving")

_DRIVING_QUERY_TOOL_NAME = "maps_direction_driving"


def get_cached_payload(cache_key: Optional[str] = None) -> Optional[DrivingMultiSegmentPayload]:
    """取这个会话最近一次发给前端的候选（提交时核对用），没有就返回 None"""
    return _PAYLOAD_CACHE.get(cache_key)


async def _resolve_query_tool() -> Optional[BaseTool]:
    """找到驾车路线工具 maps_direction_driving，找不到返回 None（调用方把这段当空的）"""
    global _QUERY_TOOL
    if _QUERY_TOOL is not None:
        return _QUERY_TOOL
    for item in await get_driving_tools():
        if _DRIVING_QUERY_TOOL_NAME in item.name.lower():
            _QUERY_TOOL = item
            app_logger.info(f"🚗 driving_multi_segment 复用驾车工具：{item.name}")
            return _QUERY_TOOL
    app_logger.warning("⚠️ driving_multi_segment 未找到驾车路线工具（maps_direction_driving）")
    return None


def _empty_segment(segment_id: str, leg: DrivingLeg) -> DrivingSegment:
    """查不到、或者城市解析不出来时用的空段（ok=False，前端显示成灰色；不编数字）"""
    return DrivingSegment(
        segment_id=segment_id, from_=leg.from_, to=leg.to,
        date=(leg.travel_date or "").strip(), ok=False,
    )

async def _query_one_leg(
    query_tool: BaseTool, segment_id: str, leg: DrivingLeg
) -> DrivingSegment:
    """查一段的驾车路线（由 asyncio.gather 几段一起调）；出任何错都返回空段，不抛"""
    travel_date = (leg.travel_date or "").strip()
    frm, to = (leg.from_ or "").strip(), (leg.to or "").strip()
    if not frm or not to:
        app_logger.warning(f"⚠️ driving_multi_segment {segment_id} 城市名缺失，跳过查询")
        return _empty_segment(segment_id, leg)
    origin, dest = _CITY_COORD.get(frm, frm), _CITY_COORD.get(to, to)
    try:
        raw = await query_tool.ainvoke({"origin": origin, "destination": dest})
    except Exception as exc:
        app_logger.warning(
            f"⚠️ driving_multi_segment {segment_id}（{frm}→{to}）查询异常：{exc}"
        )
        return _empty_segment(segment_id, leg)
    row = parse_driving_rows(raw)
    if not row:
        app_logger.warning(
            f"⚠️ driving_multi_segment {segment_id}（{frm}→{to}）返回无法解析，降级为空段"
        )
        return _empty_segment(segment_id, leg)
    segment = DrivingSegment(
        segment_id=segment_id, from_=frm, to=to, date=travel_date, ok=True,
        distance_km=float(row.get("distance_km") or 0),
        duration_text=str(row.get("duration_text") or ""),
        summary=str(row.get("summary") or ""),
    )
    app_logger.info(
        f"🚗 driving_multi_segment {segment_id} {frm}→{to} "
        f"解析：{segment.distance_km}km / {segment.duration_text or '—'}"
    )
    return segment


async def build_driving_multi_segment_payload(
    legs: list[Any],
    cache_key: Optional[str] = None,
) -> DrivingMultiSegmentPayload:
    """同时查全部段，拼成卡片要的数据，并存一份给提交时核对（不是工具，代码直接调）

    legs 有几段就查几段；每段只取高德默认的那一条路线（用户只需确认，不能挑）。
    数据源用不了、解析出来是空的，就返回空的段，不抛异常打断对话。
    cache_key 一般传会话 id，保证提交时核对的是这个会话自己的候选
    """
    try:
        parsed = [leg if isinstance(leg, DrivingLeg) else DrivingLeg.model_validate(leg) for leg in legs]
    except Exception as exc:
        app_logger.warning(f"⚠️ driving_multi_segment 入参不合法，已降级为空 payload：{exc}")
        return DrivingMultiSegmentPayload(segments=[])
    if not parsed:
        return DrivingMultiSegmentPayload(segments=[])
    query_tool = await _resolve_query_tool()
    if query_tool is None:
        empty = DrivingMultiSegmentPayload(segments=[
            _empty_segment(f"s{i}", leg) for i, leg in enumerate(parsed, 1)
        ])
        _PAYLOAD_CACHE.store(empty, cache_key)
        return empty
    segments = await asyncio.gather(*[
        _query_one_leg(query_tool, f"s{index}", leg)
        for index, leg in enumerate(parsed, 1)
    ])
    payload = DrivingMultiSegmentPayload(segments=list(segments))
    _PAYLOAD_CACHE.store(payload, cache_key)
    return payload



def validate_driving_submission(
    payload: DrivingSubmitPayload, cache_key: Optional[str] = None
) -> DrivingSubmitResult:
    """只是确认：核对 segment_id 在不在、每段都确认了没有；不检查时间和路线"""
    cached = get_cached_payload(cache_key)
    if cached is None:
        return DrivingSubmitResult(
            ok=False, code="NO_PAYLOAD",
            msg="后端尚无自驾候选路线记录，请先在交通步重新查询路线后再提交",
        )
    items = payload.segments
    if not items:
        return DrivingSubmitResult(
            ok=False, code="EMPTY_SELECTION", msg="提交内容为空，至少要确认一段自驾路线",
        )
    by_id = {seg.segment_id: seg for seg in cached.segments}
    unknown = [item.segment_id for item in items if item.segment_id not in by_id]
    if unknown:
        return DrivingSubmitResult(
            ok=False, code="SEGMENT_NOT_FOUND",
            msg=f"不存在的行程段：{'、'.join(unknown)}；合法段为 {'、'.join(by_id)}",
        )
    chosen = {item.segment_id for item in items}
    missing = [seg.segment_id for seg in cached.segments
               if seg.segment_id not in chosen and seg.ok]
    if missing:
        return DrivingSubmitResult(
            ok=False, code="INCOMPLETE",
            msg=f"以下行程段尚未确认路线：{'、'.join(missing)}",
        )
    return DrivingSubmitResult(
        ok=True, code="OK",
        msg=f"已收到 {len(items)} 段自驾路线确认，基础合法性校验通过（未做任何时间/路线校验）",
        accepted=items,
    )


__all__ = [
    "build_driving_multi_segment_payload",
    "get_cached_payload",
    "validate_driving_submission",
]
