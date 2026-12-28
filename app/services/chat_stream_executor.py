"""一轮对话怎么跑：规划类的消息交给 Agent，跑完再做后处理；闲聊直接问模型

同目录下几个文件是从这里拆出去的，各管一件事：
- direct_query.py     直查通道（单独问一趟车、一班飞机，不进状态机）
- weather_reply.py    查天气；目的地推荐那一步的天气
- destination_reply.py 目的地推荐那一步的回复怎么拼（天数提醒、天气放进各城介绍、结尾问句）
- reply_cleaning.py   清理模型回复里漏出来的协议标记和工具痕迹
- itinerary_render.py 用代码把行程和预算表拼成文字

规划类的消息都是"先写完再发"：Agent 跑完一整轮 → 只取模型最后一次说的话 → 做后处理（换成卡片说明、
补天气、换成代码拼的行程）→ 最后再分小段发给前端。发出去的就是最终的样子，不用边发边改
"""

from langchain_core.messages import HumanMessage

from app.core.events import make_event, ROLE_ASSISTANT
from app.core.intent import detect_intent
from app.core.event_stream import EventStream
from app.agents.handoffs.travel_agent import create_travel_agent, get_llm
from app.utils.logger import app_logger
from app.core.metrics import DESTINATION_INTRO, REPLY_CLEANED, WEATHER_BLOCK
from app.services.itinerary_render import _INVITE_TAIL, _push_rendered, _render_itinerary_body
from app.services.reply_cleaning import _scrub_leak_text, _strip_model_weather
from app.services.direct_query import _query_fallback_text, try_direct_ticket_query
from app.services.weather_reply import _weather_blocks, try_weather_query
from app.services.destination_reply import compose_destination_reply, missing_city_sections

async def _stream_plain(content: str, stream: EventStream) -> str:
    """闲聊：直接问模型，边生成边发，不走规划 Agent"""
    chunks: list[str] = []
    async for chunk in get_llm().astream([HumanMessage(content=content)]):
        if chunk.content:
            chunks.append(chunk.content)
            stream.push(make_event(ROLE_ASSISTANT, chunk.content))
    return "".join(chunks)


def _scrub(raw: str) -> str:
    """清理一次，顺便把删掉了多少字记进日志

    想知道这几条清理规则到底还有没有用，看指标 knowgo_reply_cleaned_total{rule="protocol_leak"}：
    一直是 0，说明模型已经不往正文里漏协议标记了，规则可以删
    """
    out = _scrub_leak_text(raw)
    if out != raw:
        app_logger.warning(f"🧽 清掉模型回复里的协议标记/工具痕迹 {len(raw) - len(out)} 字")
        REPLY_CLEANED.labels("protocol_leak").inc()
    return out


async def _collect_reply(agent, input_data: dict, config: dict) -> str:
    """跑完一整轮 Agent，返回要给用户看的那段话（先不发给前端，等后处理完再一起发）

    一轮里模型往往会被调用好几次：调工具 → 拿到结果 → 再调工具 → …… → 最后一次才是正式回答。
    中间那几次说的多是"我来查一下"，或者把上一次的话换个说法再说一遍，所以只取最后一次有文字的那段
    """
    replies: list[str] = []
    buf: list[str] = []
    async for event in agent.astream_events(input_data, config=config, version="v2"):
        if (event.get("metadata") or {}).get("langgraph_node") == "tools":
            continue
        etype = event.get("event")
        if etype == "on_chat_model_stream":
            content = getattr(event.get("data", {}).get("chunk"), "content", None)
            if content:
                buf.append(content)
        elif etype == "on_chat_model_end":
            replies.append("".join(buf))
            buf.clear()
    if buf:
        replies.append("".join(buf))
    app_logger.info(f"🧩 本轮模型调用 {len(replies)} 次，各次字数：{[len(r) for r in replies]}")
    for raw in reversed(replies):
        text = _scrub(raw).strip() if raw.strip() else ""
        if text:
            return text
    return ""


def _zero_leg_guard(vals: dict) -> tuple[bool, str]:
    """是不是本地游玩（出发城市就是目的地，一段城际交通都没有）

    返回 (是不是, 出发城市)。出发城市或目的地没填，或者有城际交通，返回 (False, 出发城市)
    """
    from app.core.trip_schedule import _split_cities, _expected_legs
    dep = str(((vals.get("user_requirement") or {}).get("departure_city")) or "").strip()
    if not dep or not _split_cities(vals.get("selected_destination") or ""):
        return False, dep
    return (not _expected_legs(vals)), dep


_BODY_READY_MARK = "天行程结构"


_ACCOMMODATION_STEP = "accommodation_planning"

_TRANSPORT_STEP = "transport_planning"

_CARD_TEXTS = {
    "train": ("已按「耗时 + 价格 + 出发时段」为您选定各段高铁",
              "有行程段暂时没有可自动选定的高铁班次（12306 未返回结果或已无余票）",
              "实时高铁班次暂时查询不到（12306 数据源本次未返回余票）", "「改航班」/「改自驾」"),
    "flight": ("已按「票价 + 飞行时间 + 出发时段」为您选定各段航班",
               "有航段暂时没有查到可自动选定的航班（航班数据源未返回结果）",
               "实时航班暂时查询不到（航班数据源本次未返回结果）", "「改高铁」/「改自驾」"),
    "driving": ("已按高德默认策略为您确认各段自驾路线",
                "有自驾路段暂时没有查到路线（高德数据源未返回结果）",
                "实时自驾路线暂时查询不到（高德数据源本次未返回结果）", "「改高铁」/「改航班」"),
}


async def _finish_destination_reply(text: str, vals: dict, turn_step: str | None, content: str) -> str:
    """目的地步的后处理：查天气、算天数，交给 destination_reply 拼成最终回复"""
    from app.core.trip_schedule import _split_cities, day_floor, day_shortage_text
    req = vals.get("user_requirement") or {}
    cities = _split_cities(str(vals.get("selected_destination") or req.get("destination") or ""))
    followup = turn_step == "destination_recommendation"

    stripped = _strip_model_weather(text)
    if stripped != text:
        app_logger.warning("⚠️ 已剔除模型自写的天气句子/占位语（改由代码渲染）")
        REPLY_CLEANED.labels("model_weather").inc()

    note = ""
    days = int(req.get("travel_days") or 0)
    play, need = day_floor(str(req.get("departure_city") or ""), "、".join(cities))
    if need and days < need and not followup:
        note = day_shortage_text(len(play), need, days)
        app_logger.info(f"📏 多城天数不够：{play} 至少 {need} 天，当前 {days} 天，已在回复开头提醒")

    if len(cities) > 1 and not followup and not vals.get("auto_confirm"):
        missing = missing_city_sections(stripped, cities)
        DESTINATION_INTRO.labels("missing" if missing else "complete").inc()
        if missing:
            app_logger.warning(f"⚠️ 目的地步回复缺少城市介绍：{missing}（模型这一轮没写，代码不补写）")

    asks_weather = bool(detect_intent(content).weather_object)
    blocks: list[tuple[str, str]] = []
    if followup and not asks_weather and stripped.strip():
        app_logger.info(f"⏭️ 目的地步追问轮、没问天气：不追加天气块（{cities} 已在进入轮渲染过）")
    else:
        blocks = await _weather_blocks(cities, str(req.get("departure_date") or ""), days)
        WEATHER_BLOCK.labels("followup" if followup else "entry", "rendered" if blocks else "empty").inc()
        if blocks:
            app_logger.info(f"✅ 天气已由代码渲染（{[c for c, _ in blocks]} / 行程 {days} 天，放进各城介绍）")
        else:
            app_logger.warning(f"⚠️ 代码渲染天气为空（城市={cities}，不追加、不编造）")

    out = compose_destination_reply(stripped, blocks, note)
    if not out.strip():
        out = "实时天气暂时没有查到，为避免给您不准确的信息，这里先不写具体气温，建议出发前再看一下当地天气预报。"
        app_logger.warning("⚠️ 目的地步回复为空（模型只写了天气、天气又没查到），改用固定说明")
    return out


async def execute_turn(
        user_id: str, conversation_id: str, content: str, planning: bool, stream: EventStream,
        form: dict | None = None,
) -> tuple[str, str | None, bool, list | None]:
    """跑一轮：规划类的消息交给 Agent，闲聊直接问模型

    返回 (回复全文, 状态机现在在哪一步, 这一轮有没有交新行程, 逐日行程)：
    - 第三项为 True 时，上一层会重新生成"行程清单"
    - 逐日行程是状态里的 itinerary_body，生成清单时用
    - 闲聊不进状态机，后三项是 None / False / None
    """
    if planning:
        agent = await create_travel_agent()
        input_data = {"messages": [HumanMessage(content=content)], "user_id": user_id, "trip_form": form}
        config = {"configurable": {"thread_id": conversation_id}, "recursion_limit": 60}
        try:
            pre_snap = await agent.aget_state(config)
            turn_step = (pre_snap.values or {}).get("current_step") or "requirement_collection"
        except Exception:
            turn_step = None

        from app.services.destination_wish_service import DestinationResult, apply_destination_wish
        _dest = await apply_destination_wish(agent, config, pre_snap.values or {}, content) \
            if turn_step else DestinationResult()
        if _dest.wrote:
            pre_snap = await agent.aget_state(config)
        if _dest.ask:
            await _push_rendered(stream, _dest.ask)
            return _dest.ask, turn_step, False, None

        from app.services.days_change_service import apply_days_change
        _days_note, _days_changed = await apply_days_change(agent, config, pre_snap.values or {}, content) \
            if turn_step else ("", False)
        if _days_changed:
            pre_snap = await agent.aget_state(config)

        _switch_note = ""
        if turn_step == _TRANSPORT_STEP:
            from app.services.transport_switch_service import apply_transport_switch
            _switched = await apply_transport_switch(agent, config, pre_snap.values or {}, content)
            if _switched:
                _switch_note = f"好的，已按您的要求把交通方式改为「{_switched}」。"

        text = await _collect_reply(agent, input_data, config)

        try:
            snap = await agent.aget_state(config)
            state_step = (snap.values or {}).get("current_step")
        except Exception:
            app_logger.warning("读取状态机 current_step 失败，本轮禁止生成行程清单")
            state_step = None
            from types import SimpleNamespace
            snap = SimpleNamespace(values={})

        tail: list = []
        for m in reversed((snap.values or {}).get("messages") or []):
            if getattr(m, "type", None) == "human":
                break
            tail.append(m)
        itinerary_ready = any(
            getattr(m, "type", None) == "tool" and _BODY_READY_MARK in str(getattr(m, "content", ""))
            for m in tail
        )
        body = (snap.values or {}).get("itinerary_body") or None

        _zero_leg, _dep0 = _zero_leg_guard(snap.values or {})
        _zero_note = ""
        if state_step == _TRANSPORT_STEP and _zero_leg:
            from app.capabilities.train_multi_segment.train_flow import advance_zero_leg
            if await advance_zero_leg(conversation_id):
                _zero_note = (f"出发地与目的地同为{_dep0}，本次为本地游玩，无需城际交通段，"
                              "直接为您安排住宿。")
                text = _zero_note
                state_step = _ACCOMMODATION_STEP

        if state_step == _ACCOMMODATION_STEP:
            from app.capabilities.hotel_multi_segment.hotel_flow import (
                auto_select_hotels,
                build_lead_text,
                emit_hotel_skill_ui,
                hotel_card_mode,
            )
            _hv = snap.values or {}
            if hotel_card_mode(_hv):
                if _hv.get("auto_confirm"):
                    _hp = await auto_select_hotels(conversation_id, _hv)
                    if _hp:
                        text = ("已按您表单中的住宿档位为您选定各站住宿：\n"
                                + "\n".join(f"- {t}" for t in _hp))
                else:
                    _hold, _hst = await emit_hotel_skill_ui(stream, conversation_id, _hv)
                    if _hst == "pushed":
                        text = build_lead_text(_hold)
                    elif _hst == "empty":
                        text = ("⚠️ 各站住宿实时候选暂时查询不到（酒店数据源未返回结果），"
                                "请稍后在对话中重新查询。")
            if _zero_note and _zero_note not in text:
                text = f"{_zero_note}\n\n{text}"

        if state_step == "destination_recommendation":
            text = await _finish_destination_reply(text, snap.values or {}, None if _dest.entry else turn_step, content)

        if state_step == _TRANSPORT_STEP:
            _vals = snap.values or {}
            from app.capabilities.train_multi_segment import train_flow as _tf
            from app.capabilities.flight_multi_segment import flight_flow as _ff
            from app.capabilities.driving_multi_segment import driving_flow as _df

            _fallback_note = ""
            _no_air = _ff.flight_unreachable_cities(_vals) if _ff.flight_card_mode(_vals) else []
            if _no_air:
                from app.services.transport_switch_service import switch_transport_mode
                try:
                    _vals = await switch_transport_mode(agent, config, _vals, "train")
                    _fallback_note = (
                        f"「{'、'.join(_no_air)}」暂无可直达的航班数据（该城市无民用机场或机场码暂未收录），"
                        f"已自动为您改查高铁；如仍希望乘机，可回复「换个目的地」重新挑选。"
                    )
                    app_logger.warning(
                        f"✈️→🚄 航班结构性不可查（无机场码城市：{_no_air}），已降级为高铁并交由高铁分支接管"
                    )
                except Exception as exc:
                    app_logger.warning(f"⚠️ 航班降级高铁落库失败（本轮按航班分支继续）：{exc}")

            for _mode, _is_card, _auto, _emit, _lead in (
                    ("train", _tf.multi_leg_train, _tf.auto_select_train_legs, _tf.emit_train_skill_ui, _tf.build_lead_text),
                    ("flight", _ff.flight_card_mode, _ff.auto_select_flights, _ff.emit_flight_skill_ui, _ff.build_lead_text),
                    ("driving", _df.driving_card_mode, _df.auto_select_driving, _df.emit_driving_skill_ui,
                     _df.build_lead_text)):
                if not _is_card(_vals):
                    continue
                _done_head, _gap_note, _empty_note, _switch_to = _CARD_TEXTS[_mode]
                if _vals.get("auto_confirm"):
                    _picked = await _auto(conversation_id, _vals)
                    if _picked:
                        text = f"{_done_head}：\n" + "\n".join(f"- {t}" for t in _picked)
                        state_step = _ACCOMMODATION_STEP
                    else:
                        text = (f"⚠️ {_gap_note}，本轮先不确认交通。您可以稍后发送「重新查询」，"
                                f"或直接回复{_switch_to}，我会按新的交通方式重新查询。")
                else:
                    _payload, _st = await _emit(stream, conversation_id, _vals)
                    if _st == "pushed":
                        text = _lead(_payload)
                    elif _st == "empty":
                        text = (f"⚠️ {_empty_note}。您可以稍后发送「重新查询」，"
                                f"或直接回复{_switch_to}，我会立即按新的交通方式为您查询。")
                break
            for _note in (_fallback_note, _switch_note):
                if _note and _note not in text:
                    text = f"{_note}\n\n{text}" if text.strip() else _note

        if itinerary_ready:
            try:
                vals = snap.values or {}
            except Exception:
                vals = {}
            rendered = _render_itinerary_body(
                vals.get("itinerary_body") or [],
                vals.get("budget") or {},
                vals.get("user_requirement") or {},
                vals.get("selected_transport_legs") or [],
                vals.get("selected_hotels") or [],
                leg_prices=vals.get("leg_prices") or {},
            )
            if rendered:
                rendered_text = rendered + _INVITE_TAIL
                prefix = text.strip()
                _req = vals.get("user_requirement") or {}
                _lead = (f"已按 {int(_req.get('travel_days') or 0)} 天行程生成如下安排："
                         if _req.get("travel_days") else "")
                text = f"{_lead}\n\n{rendered_text}" if _lead else rendered_text
                if prefix:
                    app_logger.warning(f"⚠️ 行程正文分支丢弃模型旁白 {len(prefix)} 字（正文仅由代码渲染）")
                state_step = "budget_summarization"
                app_logger.info(
                    f"✅ 行程正文已由代码渲染（{len(rendered_text)} 字），引导语由代码生成"
                    f"（共 {len(text)} 字）"
                )

        if not text.strip() and not itinerary_ready and state_step == "itinerary_generation":
            text = "⚠️ 这次行程没有生成成功（模型交上来的行程数据格式有误）。请回复「重新生成行程」，我再生成一次。"
            app_logger.warning("⚠️ 行程步本轮没交上行程、也没有回复文字，已提示用户重新生成")

        from app.tools.itinerary_tools import off_route_note
        _route_note = off_route_note((snap.values or {}).get("messages")) if itinerary_ready else ""
        for _note in (_route_note, _days_note, _dest.note):
            if _note and _note not in text:
                text = f"{_note}\n\n{text}" if text.strip() else _note

        if text.strip():
            await _push_rendered(stream, text)
        return text, state_step, itinerary_ready, body

    _intent = detect_intent(content)
    if _intent.weather_object:
        _wx = await try_weather_query(content, stream, intent=_intent)
        app_logger.info(f"[weather] 闲聊通道改推代码直查天气：{content[:30]}")
        return _wx, None, False, None
    if _intent.transport_object:
        _wx = await try_direct_ticket_query(content, stream)
        if _wx:
            app_logger.info(f"[fallback] 闲聊通道改推确定性直查结果：{content[:30]}")
            return _wx, None, False, None
        _reply = _query_fallback_text(content, _intent)
        stream.push(make_event(ROLE_ASSISTANT, _reply))
        return _reply, None, False, None
    return await _stream_plain(content, stream), None, False, None
