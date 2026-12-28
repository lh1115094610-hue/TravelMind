"""HTTP 冒烟：真实的 app、中间件、消息接口和总调度，假的数据库会话和假 Agent；走一遍发消息的主路径和四条异常路径（进程内，不连库、不调模型）"""
import asyncio
import json
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import httpx

import app.services.chat_contract_service as contract
from app.api.dependencies import get_current_user
from app.core.events import ROLE_ASSISTANT, make_event
from app.main import app
from app.models.base import get_db
from app.utils.logger import app_logger

USER = SimpleNamespace(id=uuid.uuid4())
FORM = {"departure_city": "北京", "departure_date": (date.today() + timedelta(days=10)).isoformat(),
        "travel_days": 3, "destination": "上海", "adult_count": 2, "transport_types": ["train"]}
CURRENT: dict = {}


class FakeDB:
    """假数据库会话：查会话按剧本给，写进去的只记下来"""

    def __init__(self, conv) -> None:
        """conv 是这次查会话要返回的东西，None 就是\"不是你的会话\""""
        self.conv, self.added, self.commits = conv, [], 0

    async def execute(self, stmt):
        """查会话回剧本里那一个；查最近几条历史回空列表"""
        return SimpleNamespace(scalar_one_or_none=lambda: self.conv, all=lambda: [])

    def add(self, row) -> None:
        """记下写了哪一行"""
        self.added.append(row)

    async def commit(self) -> None:
        """只数提交了几次"""
        self.commits += 1


async def fake_get_db():
    """顶替 get_db：交出当前场景的假会话"""
    yield CURRENT["db"]


async def fake_user():
    """顶替 get_current_user：令牌验过了，就是这个人"""
    return USER


async def fake_execute_turn(user_id, conversation_id, content, planning, stream, form=None):
    """假 Agent：推一段回复，返回值和真身同一个形状"""
    stream.push(make_event(ROLE_ASSISTANT, "为您推荐上海：外滩、豫园。"))
    return "为您推荐上海：外滩、豫园。", "destination_recommendation", False, None


async def broken_execute_turn(*args, **kwargs):
    """假 Agent：一进来就抛错"""
    raise RuntimeError("模拟 Agent 出错")


async def post(client: httpx.AsyncClient, body: dict, headers: dict | None = None):
    """发一条消息：SSE 就拆成帧，普通响应就读 JSON"""
    resp = await client.post("/api/v1/messages", json=body, headers=headers or {})
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        frames = [json.loads(part[len("data: "):]) for part in resp.text.split("\n\n") if part.startswith("data: ")]
        return resp, frames
    return resp, resp.json()


def check(name: str, ok: bool, detail: str) -> bool:
    """一个场景打一行：过了 info，没过 error"""
    (app_logger.info if ok else app_logger.error)("{} {}：{}", "✅" if ok else "❌", name, detail)
    return ok


async def main() -> None:
    """五个场景按顺序跑，最后打总结"""
    results = []
    conv_id = str(uuid.uuid4())
    body = {"conversation_id": conv_id, "content": "北京出发去上海，3天2人", "form": FORM}
    app.dependency_overrides[get_db] = fake_get_db
    original = contract.execute_turn
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke") as client:
            CURRENT["db"] = FakeDB(SimpleNamespace(title="新对话"))
            resp, data = await post(client, body)
            results.append(check("没带令牌", resp.status_code == 401 and data["code"] == 401, f"{resp.status_code} msg={data['msg']}"))

            app.dependency_overrides[get_current_user] = fake_user
            resp, data = await post(client, {"conversation_id": conv_id}, {"Authorization": "Bearer x"})
            results.append(check("少了 content", resp.status_code == 422, f"{resp.status_code} msg={data['msg']}"))

            CURRENT["db"] = FakeDB(None)
            resp, data = await post(client, body, {"Authorization": "Bearer x"})
            results.append(check("别人的会话", resp.status_code == 404, f"{resp.status_code} msg={data['msg']}"))

            db = CURRENT["db"] = FakeDB(SimpleNamespace(title="新对话"))
            contract.execute_turn = fake_execute_turn
            resp, frames = await post(client, body, {"Authorization": "Bearer x"})
            roles = [f["role"] for f in frames]
            ok = (resp.status_code == 200 and resp.headers["x-accel-buffering"] == "no"
                  and roles == ["assistant", "skills", "skills", "skills", "assistant", "done"] and frames[-1]["code"] == 200
                  and [m.role for m in db.added] == ["user", "assistant"] and db.conv.title == body["content"])
            results.append(check("主路径", ok, f"帧序={roles} 落库={[m.role for m in db.added]} 提交 {db.commits} 次"))

            db = CURRENT["db"] = FakeDB(SimpleNamespace(title="新对话"))
            contract.execute_turn = broken_execute_turn
            resp, frames = await post(client, body, {"Authorization": "Bearer x"})
            tail = [(f["role"], f.get("code")) for f in frames[-2:]]
            ok = resp.status_code == 200 and tail == [("error", None), ("done", 500)] and frames[-2]["content"] == "模拟 Agent 出错"
            results.append(check("Agent 抛错", ok, f"{resp.status_code} 最后两帧={tail}"))
    finally:
        contract.execute_turn = original
        app.dependency_overrides.clear()
    if all(results):
        app_logger.info("全部 {} 个场景通过", len(results))
    else:
        app_logger.error("{} 个场景没过", results.count(False))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format=lambda record: "{level} | {name} | {message}\n")
    asyncio.run(main())
