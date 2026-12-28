"""多段高铁卡片：交通步选高铁时，由这里接上状态机

所有段由代码一次性同时查完，前端用一张卡片让用户把每段都选好，一次提交：

  1. emit_train_skill_ui    手动模式：同时查全部段，把卡片推给前端
  2. auto_select_train_legs 自动模式：不弹卡片，代码按"有票的里面，耗时 + 价格最好"代选，然后进入住宿步
  3. apply_train_selection  前端提交卡片：检查一下提交的内容，记下选了哪一班，进入住宿步

注意：全程不比较前一段的到站时间和后一段的发车时间，也不判断换乘时间够不够（用户明确这么要求的）
"""
from typing import Any, Optional

from app.capabilities.base import SignatureCache, duration_to_minutes, get_agent_and_state, leg_signature, legs_with_dates
from app.capabilities.base.transport import (
    cached_payload, chosen_entries, commit_legs, fill_ledger, mode_requested, push_card, step_guard,
)
from app.capabilities.train_multi_segment.train_agent_tool import (
    build_train_multi_segment_payload,
    _PAYLOAD_CACHE,
    ticket_available,
    get_cached_payload,
    train_score,
    validate_train_submission,
)
from app.capabilities.train_multi_segment.train_skill_schema import (
    TRAIN_MULTI_SEGMENT_SKILL,
    TrainLeg,
    TrainMultiSegmentPayload,
    TrainSubmitPayload,
    TrainSubmitResult,
)
from app.utils.logger import app_logger


_TRAIN_WORDS = {"train", "高铁", "火车", "动车", "高铁/火车"}


def train_mode_requested(state: dict) -> bool:
    """这次交通是不是走高铁卡片

    表单勾了高铁、或者已经选定了高铁，就走高铁。
    一种认得的方式都没有时（没勾，或者勾的是"大巴"这种认不出来的）也按高铁走：
    交通步只有卡片这一条路，总得有一种卡片接手，不然没人去查真实班次
    """
    if mode_requested(state, "train", _TRAIN_WORDS):
        return True
    from app.capabilities.flight_multi_segment.flight_flow import flight_mode_requested
    from app.capabilities.driving_multi_segment.driving_flow import driving_mode_requested
    return not (flight_mode_requested(state) or driving_mode_requested(state))


def multi_leg_train(state: dict) -> bool:
    """要不要发高铁卡片：走高铁，而且至少有一段交通（0 段是本地游玩，执行器会直接跳过交通步）"""
    return train_mode_requested(state) and len(_legs_with_dates(state)) >= 1


def _legs_with_dates(state: dict) -> list[TrainLeg]:
    """每一段和这一段哪天坐（日期怎么算见 base.legs_with_dates，这里只是包成 TrainLeg）"""
    return [TrainLeg(from_=frm, to=to, travel_date=day) for frm, to, day in legs_with_dates(state)]


def _fmt_option(opt: Any) -> str:
    """把一趟车写成一行文字，比如 "G1 09:00-13:28 二等座553元"，行程步直接拿来用"""
    price = f"{opt.price:g}"
    return f"{opt.trainNo} {opt.startTime}-{opt.endTime} {opt.seatType}{price}元"

async def emit_train_skill_ui(
    stream: Any, conversation_id: str, state: dict
) -> tuple[Optional[TrainMultiSegmentPayload], str]:
    """手动模式：同时查全部段，把卡片推给前端

    返回 (payload, status)，调用方按 status 决定回复写什么：
      pushed    已经推了卡片
      empty     每段都没查到车，没推卡片（要老实告诉用户）
      skipped   这次不走高铁卡片（没选高铁，或者 0 段）
    """
    if not train_mode_requested(state):
        return None, "skipped"
    legs = _legs_with_dates(state)
    if len(legs) < 1:
        return None, "skipped"
    payload = await _payload_for(conversation_id, legs)
    if not any(seg.train_list for seg in payload.segments):
        app_logger.warning("⚠️ 交通步多段班次全部为空，本次不下发选择卡片（避免空卡片）")
        return None, "empty"
    push_card(stream, TRAIN_MULTI_SEGMENT_SKILL, payload,
              f"🚄 已下发多段高铁选择卡片：{len(payload.segments)} 段"
              f"（各段候选 {[len(s.train_list) for s in payload.segments]}）")
    return payload, "pushed"


def build_lead_text(payload: Optional[TrainMultiSegmentPayload]) -> str:
    """卡片上面那句提示，固定的话，不让模型自己写"""
    n = len(payload.segments) if payload else 0
    return (f"已为您**并行查询**到全部 {n} 段高铁的真实班次（段与段同时查询，未做先后校验）。"
            f"请在下方卡片中依次选定每一段车次，确认无误后一次提交。\n")


_SIG_CACHE: SignatureCache[TrainMultiSegmentPayload] = SignatureCache("train")


def _all_have_options(payload: TrainMultiSegmentPayload) -> bool:
    """高铁的结果每一段都查到车才缓存。某段偶尔没查到就不缓存，下一轮会重新查"""
    return all(seg.train_list for seg in payload.segments)


async def _payload_for(conversation_id: str, legs: list[TrainLeg]) -> TrainMultiSegmentPayload:
    """同一会话同一批段只查一次 12306：缓存里有就直接用，没有就同时查全部段"""
    return await cached_payload(
        _SIG_CACHE, _PAYLOAD_CACHE, conversation_id, leg_signature(legs),
        lambda: build_train_multi_segment_payload(legs, cache_key=conversation_id), _all_have_options,
    )


def _pick_best(options: list[Any], role: str = "out", seed: int = 0) -> Optional[Any]:
    """自动模式挑一趟：在买得到票的车里，按综合分（历时 + 票价/10）加出发时段挑（见 base/selection.py）

    role：这一段是去程、中间段还是返程；seed：随机种子（会话 id + 段号算的，同一段每次挑的一样）
    """
    from app.capabilities.base.selection import pick
    avail = [o for o in options if ticket_available(o.ticketStatus)]
    return pick(avail, lambda o: o.startTime,
                lambda o: train_score(duration_to_minutes(o.duration), float(o.price)), role, seed)


async def auto_select_train_legs(conversation_id: str, state: dict) -> list[str]:
    """自动模式：不弹卡片，代码把每段都选好，然后进入住宿步

    返回每段选中的文字；返回空列表表示没选全、没往下走
    """
    legs = _legs_with_dates(state)
    if not legs:
        return []
    payload = await _payload_for(conversation_id, legs)
    from app.capabilities.base.selection import leg_role, seed_of
    n = len(payload.segments)
    picks = [_pick_best(list(seg.train_list), leg_role(i, n), seed_of(conversation_id, seg.segment_id, seg.date))
             for i, seg in enumerate(payload.segments)]
    ledger = fill_ledger(legs, [(_fmt_option(b), b.price) if b else None for b in picks])
    if len(ledger.selections) != len(legs):
        app_logger.warning(f"⚠️ 自动模式代选不完整（{len(ledger.selections)}/{len(legs)} 段有候选），本轮不推进")
        return []
    await commit_legs(conversation_id, "train", ledger)
    app_logger.info(f"✅ 自动模式已代选 {len(legs)} 段高铁（耗时+价格+出发时段），推进到住宿步")
    return ledger.texts


async def advance_zero_leg(conversation_id: str) -> bool:
    """本地游玩（出发地就是目的地）没有城际交通：代码直接把步骤推到住宿步，不让模型在交通步空转、编车次"""
    agent, config, _ = await get_agent_and_state(conversation_id)
    try:
        await agent.aupdate_state(config, {
            "current_step": "accommodation_planning",
            "selected_transport": "local",
            "selected_transport_legs": [],
            "leg_prices": {},
        })
        app_logger.info("🚕 零段直通：无城际交通段（出发地=目的地），已由代码推进至住宿步")
        return True
    except Exception as exc:
        app_logger.warning(f"⚠️ 零段直通推进失败（不影响流程继续）：{exc}")
        return False


_LEG_UNAVAILABLE = "实时班次暂不可用（可现场购票/改期）"


async def apply_train_selection(
    conversation_id: str, payload: TrainSubmitPayload
) -> TrainSubmitResult:
    """前端提交卡片：检查提交的内容，记下每段选了哪一班，进入住宿步（不检查换乘时间）"""
    result = validate_train_submission(payload, cache_key=conversation_id)
    if not result.ok:
        return result
    agent, config, state = await get_agent_and_state(conversation_id)
    done = step_guard(state, TrainSubmitResult, payload, "车次")
    if done:
        return done
    legs = _legs_with_dates(state)
    entries = chosen_entries(legs, get_cached_payload(conversation_id), payload,
                             lambda seg: seg.train_list, _fmt_option, _LEG_UNAVAILABLE)
    ledger = fill_ledger(legs, entries)
    if not legs or len(ledger.selections) != len(legs):
        return TrainSubmitResult(
            ok=False, code="INCOMPLETE",
            msg=f"提交的车次未能覆盖全部行程段（应 {len(legs)} 段，匹配 {len(ledger.selections)} 段），"
                f"请在卡片里重新选择后提交",
        )
    await commit_legs(conversation_id, "train", ledger, (agent, config))
    app_logger.info(f"✅ 多段高铁已提交并落库：{len(legs)} 段，推进到住宿步")
    return TrainSubmitResult(
        ok=True, code="OK",
        msg=f"已确认 {len(legs)} 段高铁车次，继续为您规划住宿与行程",
        accepted=list(payload.segments),
        texts=ledger.texts,
    )

__all__ = [
    "train_mode_requested",
    "multi_leg_train",
    "emit_train_skill_ui",
    "auto_select_train_legs",
    "apply_train_selection",
    "build_lead_text",
]
