"""步骤中间件：每次调用模型之前，按当前步骤换上这一步的提示词和工具表

一个 Agent 跑完整个规划流程，靠的就是这个中间件：状态机现在在哪一步，
模型就只看到那一步的提示词、只拿到那一步的工具。除此之外它还管三件事：
1. 手动确认模式下，用户没说"确认"就不给推进工具（不让模型自己替用户做决定）；
2. 行程步一定先让模型交结构化行程；
3. 对话历史有问题（工具调用没有结果）或太长时，修一下、裁一下再发给模型
"""
from jinja2 import Template
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import HumanMessage, ToolMessage
from typing import Callable, Any
from app.core.intent import detect_intent
from app.core.state import TravelState
from app.core.store import get_user_memory_service
from app.utils.logger import app_logger


_LOCAL_STEP_TOOLS = {
    "record_requirement_tool",
    "select_destination_tool",
    "select_food_tool",
    "submit_itinerary_body_tool",
    "summarize_budget_tool",
}

_NO_ROUND_CAP_STEPS = {
    "requirement_collection",
    "itinerary_generation",
    "budget_summarization",
}

_MANUAL_MAX_QUERY_ROUNDS = 2


def _is_confirm_reply(text: str) -> bool:
    """用户这句是不是纯确认（"确认""好的""可以"）。带着修改要求的不算"""
    return detect_intent(text).is_confirm_reply


_MANUAL_STEP_SELECT = {
    "destination_recommendation": "select_destination_tool",
    "food_planning": "select_food_tool",
}

_MANUAL_STEP_MODE = (
    "## 确认模式：手动确认\n"
    "每一项都要用户亲自选定、确认后才推进：\n"
    "- 工具表里没有本步骤的 select_* 工具，说明用户还没确认。这一轮只展示和询问，不要说\"已选定\"\"已确认\"\"已记录\"。\n"
    "- 用户回复纯确认语（确认/好的/可以…）时，系统会放出 select_* 工具并要求你调用它，调用即推进到下一步。\n"
    "- 一轮只做本步骤的事，不要提前写后面步骤的内容；同一份候选清单一轮只写一次。"
)

_AUTO_CONFIRM_MODE = (
    "## 确认模式：自动确认\n"
    "用户已勾选\"全程交给 AI 自动确认\"：需要选择时按本步骤的规则直接选定并推进，不要提问，也不要等用户确认。"
)

_CARD_STEPS = ("transport_planning", "accommodation_planning")
_MANUAL_CARD_MODE = (
    "## 确认模式：手动确认\n"
    "这一步由用户在卡片上自己选、自己提交，提交后系统自动进入下一步。你不用请用户确认，也不要说\"已选定\"\"已确认\"。"
)

_PRODUCE_STEPS = ("itinerary_generation", "budget_summarization")

_MANUAL_PRODUCE_MODE = (
    "## 确认模式：手动确认（产出阶段）\n"
    "这一步没有\"候选 → 确认\"环节：不要问\"请确认是否满意\"\"是否需要调整\"，按本步骤的说明直接处理用户的消息。"
    "行程正文和预算表都由系统渲染，你不用自己写。"
)


def _itinerary_submitted(msgs: list, success_only: bool = False) -> bool:
    """这一轮（最近一条用户消息之后）有没有调用过 submit_itinerary_body_tool

    success_only=True 时只算提交成功的（工具返回"✅ 已接收 N 天行程结构"），没通过检查的那次不算
    """
    for m in reversed(msgs or []):
        if getattr(m, "type", None) == "human":
            return False
        if getattr(m, "type", None) == "tool" and getattr(m, "name", "") == "submit_itinerary_body_tool":
            if not success_only or "已接收" in str(getattr(m, "content", "")):
                return True
    return False

_TOOL_ABORTED_HINT = (
    "【系统提示】该工具调用未执行完成（回合内被中断），没有可用结果，请勿据此作答。"
)
_TOOL_INVALID_HINT = (
    "【系统提示】该工具调用的参数不是合法 JSON，系统没有执行，没有任何结果。需要的话请重新调用并传完整参数。"
)

def _repair_dangling_tool_calls(msgs: list) -> tuple[list, int, int]:
    """修一下对话历史里不成对的工具调用

    模型发起了工具调用、却没有对应的工具结果（比如上一轮中途被打断），接口会直接报 400，整个会话就卡死了。
    这里给缺结果的调用补一条"没执行完"的结果，再把找不到对应调用的孤零零的工具结果删掉。
    返回 (修好的消息列表, 补了几条, 删了几条)；不需要修的时候原样返回，不复制
    """
    out: list = []
    inserted = dropped = 0
    i, n = 0, len(msgs)
    while i < n:
        m = msgs[i]
        mtype = getattr(m, "type", None)
        if mtype == "ai" and (getattr(m, "tool_calls", None) or getattr(m, "invalid_tool_calls", None)):
            out.append(m)
            pending = {
                tc.get("id"): (tc.get("name"), _TOOL_ABORTED_HINT)
                for tc in m.tool_calls if tc.get("id")
            }
            pending.update({
                tc.get("id"): (tc.get("name"), _TOOL_INVALID_HINT)
                for tc in (getattr(m, "invalid_tool_calls", None) or []) if tc.get("id")
            })
            j = i + 1
            while j < n and getattr(msgs[j], "type", None) == "tool":
                pending.pop(getattr(msgs[j], "tool_call_id", None), None)
                out.append(msgs[j])
                j += 1
            for tid, (tname, hint) in pending.items():
                out.append(ToolMessage(
                    content=hint, tool_call_id=tid, name=tname or "tool"
                ))
                inserted += 1
            i = j
            continue
        if mtype == "tool":
            dropped += 1
            i += 1
            continue
        out.append(m)
        i += 1
    if inserted or dropped:
        return out, inserted, dropped
    return msgs, 0, 0


def _invalid_call_note(response) -> str:
    """模型这次的工具调用全是坏的（参数不是合法 JSON，一个都执行不了）时，返回一句说明；正常返回空字符串

    只要有一个能执行的调用就不算：Agent 会先执行它，再回到模型，那时上面的修历史会给坏的那个补上"没执行"
    """
    msgs = getattr(response, "result", None) or [response]
    ai = next((m for m in reversed(msgs) if getattr(m, "type", None) == "ai"), None)
    bad = getattr(ai, "invalid_tool_calls", None) or []
    if not bad or getattr(ai, "tool_calls", None):
        return ""
    args = str(bad[0].get("args") or "")
    return f"{bad[0].get('name')}，参数 {len(args)} 字，结尾「{args[-40:]}」，{bad[0].get('error') or ''}"[:300]


_WINDOW_TRIGGER = 40
_WINDOW_KEEP = 24

def _trim_window(msgs: list) -> list:
    """按用户轮把最早的历史裁掉；找不到能下刀的地方就原样返回"""
    if len(msgs) <= _WINDOW_TRIGGER:
        return msgs
    last_human = -1
    for i in range(len(msgs) - 1, -1, -1):
        if isinstance(msgs[i], HumanMessage):
            last_human = i
            break
    if last_human <= 0:
        return msgs
    cut = min(len(msgs) - _WINDOW_KEEP, last_human - 1)
    for i in range(cut, -1, -1):
        if isinstance(msgs[i], HumanMessage):
            kept_system = [m for m in msgs[:i] if getattr(m, "type", None) == "system"]
            return kept_system + msgs[i:]
    return msgs

class StepConfigMiddleware(AgentMiddleware):
    """按 current_step 给模型换提示词和工具表"""

    def __init__(self, step_config: dict):
        """step_config：get_step_config() 返回的各步骤配置"""
        self._step_config = step_config

    async def awrap_model_call(
            self,
            request: ModelRequest,
            handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        """每次调用模型前都会走到这里"""
        state: TravelState = request.state
        state_dict = dict(state) if hasattr(state, "items") else {}
        current_step = state.get("current_step", "requirement_collection")
        user_id = state.get("user_id")

        _req = state_dict.get("user_requirement")
        if isinstance(_req, dict):
            _req = dict(_req)
            for _k in ("transport_types", "food_preferences", "accommodation_types"):
                _req.setdefault(_k, [])
            state_dict["user_requirement"] = _req

        app_logger.info(f"📋 用户ID: {user_id}")
        app_logger.info(f"📍 当前步骤: {current_step}")

        if current_step not in self._step_config:
            app_logger.error(f"❌ 未知步骤: {current_step}")
            raise ValueError(f"未知步骤: {current_step}")

        step_config = self._step_config[current_step]
        for required_field in step_config["requires"]:
            if required_field not in state or state[required_field] is None:
                error_msg = f"步骤 {current_step} 需要完整状态: {required_field} 未设置"
                app_logger.error(f"❌ {error_msg}")
                raise ValueError(error_msg)

        memory_prompt = ""
        if user_id:
            try:
                service = await get_user_memory_service()
                memory_prompt = await service.format_memory_for_prompt(user_id)
                if memory_prompt:
                    app_logger.info(f"💾 已加载用户长期记忆: {user_id}")
                else:
                    app_logger.info(f"📝 用户首次使用，暂无历史记忆: {user_id}")
            except Exception as e:
                app_logger.warning(f"⚠️ 加载长期记忆失败: {e}")

        try:
            state_dict["user_memory"] = memory_prompt
            if state.get("auto_confirm"):
                state_dict["auto_confirm_mode"] = _AUTO_CONFIRM_MODE
            elif current_step in _PRODUCE_STEPS:
                state_dict["auto_confirm_mode"] = _MANUAL_PRODUCE_MODE
            elif current_step in _CARD_STEPS:
                state_dict["auto_confirm_mode"] = _MANUAL_CARD_MODE
            else:
                state_dict["auto_confirm_mode"] = _MANUAL_STEP_MODE
            day_cities: list = []
            if current_step in _PRODUCE_STEPS:
                from app.tools.itinerary_tools import _day_city_map
                day_cities = _day_city_map(state)
            state_dict["day_cities"] = day_cities
            frame_lines: list = []
            if current_step in _PRODUCE_STEPS:
                from app.core.trip_schedule import day_frames
                from app.tools.itinerary_tools import frame_prompt_lines
                frame_lines = frame_prompt_lines(day_frames(state), str(
                    (state_dict.get("user_requirement") or {}).get("departure_city") or ""))
            state_dict["frame_lines"] = frame_lines
            from app.core.trip_schedule import day_floor
            _r = state_dict.get("user_requirement") or {}
            _cities, _need = day_floor(str(_r.get("departure_city") or ""),
                                       str(state.get("selected_destination") or _r.get("destination") or ""))
            state_dict["dest_cities"] = _cities
            state_dict["day_floor"] = _need
            state_dict["days_short"] = bool(_need) and int(_r.get("travel_days") or 0) < _need
            state_dict["submitted_this_turn"] = _itinerary_submitted(state.get("messages"), success_only=True)
            system_prompt = Template(step_config["prompt"]).render(**state_dict)

            if memory_prompt:
                system_prompt = f"{system_prompt}\n\n{memory_prompt}"

        except KeyError as e:
            app_logger.warning(f"⚠️ 提示词变量缺失: {e}, 使用原始模板")
            system_prompt = step_config["prompt"]

        tools = step_config["tools"]
        forced_tool_choice: Any | None = None

        _tries = 0
        for _m in reversed(state.get("messages") or []):
            if getattr(_m, "type", None) == "human":
                break
            if getattr(_m, "type", None) == "tool" and getattr(_m, "name", "") == "submit_itinerary_body_tool":
                _tries += 1
        if (current_step == "itinerary_generation" and not state.get("itinerary_body")) or _tries == 1:
            if (not _itinerary_submitted(state.get("messages"), success_only=True) and _tries < 2
                    and any(getattr(t, "name", "") == "submit_itinerary_body_tool"
                            for t in tools)):
                forced_tool_choice = "submit_itinerary_body_tool"
                app_logger.info("🔒 行程步：强制调用 submit_itinerary_body_tool 落库正文")

        if not state.get("auto_confirm"):
            msgs = state.get("messages") or []
            last_is_human = bool(msgs) and getattr(msgs[-1], "type", None) == "human"
            last_text = str(getattr(msgs[-1], "content", "") or "") if last_is_human else ""
            user_confirmed = _is_confirm_reply(last_text)
            allowed_select = set()
            if last_is_human and user_confirmed:
                allowed_select |= {"select_destination_tool", "select_food_tool"}
            if (state_dict.get("user_requirement") or {}).get("food_preferences"):
                allowed_select.add("select_food_tool")
            kept = [
                t for t in tools
                if not getattr(t, "name", "").startswith("select_")
                or getattr(t, "name", "") in allowed_select
            ]
            if not last_is_human and current_step not in _NO_ROUND_CAP_STEPS:
                rounds = 0
                for m in reversed(msgs):
                    if getattr(m, "type", None) == "human":
                        break
                    if getattr(m, "type", None) == "ai" and getattr(m, "tool_calls", None):
                        names = {tc.get("name") for tc in m.tool_calls}
                        if names & _LOCAL_STEP_TOOLS:
                            break
                        rounds += 1
                if rounds >= _MANUAL_MAX_QUERY_ROUNDS:
                    app_logger.info(
                        f"🔒 手动模式闸门：{current_step} 已调用 {rounds} 轮查询工具，"
                        f"清空工具表强制输出清单收尾"
                    )
                    kept = []
            if len(kept) != len(tools):
                app_logger.info(
                    f"🔒 手动模式闸门：用户尚未确认，最终可用 {len(kept)}/{len(tools)} 个工具，等待选择"
                )
            tools = kept

            forced_name = _MANUAL_STEP_SELECT.get(current_step)
            if (last_is_human and user_confirmed and forced_name
                    and any(getattr(t, "name", "") == forced_name for t in tools)):
                forced_tool_choice = forced_name
                app_logger.info(f"🔒 手动模式确认轮：强制调用 {forced_name} 推进到下一步")

        req_messages = list(getattr(request, "messages", None) or [])
        rebuilt = False
        if req_messages:
            req_messages, patched_in, patched_out = _repair_dangling_tool_calls(req_messages)
            if patched_in or patched_out:
                app_logger.warning(
                    f"🩹 检测到残缺工具调用历史：补入 {patched_in} 条 ToolMessage、"
                    f"丢弃 {patched_out} 条孤立 ToolMessage（仅修本次请求，不改 checkpoint）"
                )
                rebuilt = True
            windowed = _trim_window(req_messages)
            if len(windowed) != len(req_messages):
                app_logger.info(
                    f"🪟 上下文窗口裁剪：丢弃最旧 {len(req_messages) - len(windowed)} 条消息"
                    f"（按用户轮边界对齐，保留 {len(windowed)} 条；仅改本次请求，checkpoint 不动）"
                )
                req_messages = windowed
                rebuilt = True
            if rebuilt:
                request = request.override(messages=req_messages)

        modified_request = request.override(
            system_prompt=system_prompt,
            tools=tools,
            **({"tool_choice": forced_tool_choice} if forced_tool_choice else {})
        )

        app_logger.info(f"✅ 已注入步骤配置: {len(tools)} 个工具")

        response = await handler(modified_request)
        note = _invalid_call_note(response)
        if note:
            app_logger.warning(f"⚠️ 模型的工具调用参数不是合法 JSON，没有执行（{note}），重新调用一次模型")
            response = await handler(modified_request)
            note = _invalid_call_note(response)
            if note:
                app_logger.warning(f"❌ 重新调用后工具调用参数仍不合法（{note}），本轮不执行")
        return response
