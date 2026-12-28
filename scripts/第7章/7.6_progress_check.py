"""搭建进度检查：只解析文件、不 import，依赖没写全也能跑（纯逻辑，无需密钥）"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger

ROOT = Path(__file__).resolve().parents[2]

STEPS = {
    "环节 1 · 清理模型回复": {"app/services/reply_cleaning.py": ["_scrub_leak_text", "_strip_model_weather"]},
    "环节 2 · 代码拼行程": {"app/services/itinerary_render.py": ["_render_itinerary_body", "render_plan", "_push_rendered"]},
    "环节 3 · 直查通道（已换真身）": {"app/services/direct_query.py": ["try_direct_ticket_query:_PENDING_QUERY"]},
    "环节 4 · 天气由代码查": {"app/agents/routers/destination_router.py": ["WeatherForecast"],
                      "app/services/weather_reply.py": ["try_weather_query", "_weather_blocks"]},
    "环节 5 · 目的地回复拼装": {"app/services/destination_reply.py": ["compose_destination_reply"]},
    "环节 6 · Agent 跑之前改状态": {"app/services/state_writer.py": ["write_state"],
                              "app/services/destination_wish_service.py": ["apply_destination_wish", "plan_destination_change"],
                              "app/services/days_change_service.py": ["apply_days_change"],
                              "app/services/transport_switch_service.py": ["_SYNTH_PREFIXES"]},
    "环节 7 · 执行器（已换真身）": {"app/services/chat_stream_executor.py": ["execute_turn:apply_days_change"]},
}

STUBS = [
    "app/capabilities/train_multi_segment/train_flow.py",
    "app/capabilities/flight_multi_segment/flight_flow.py",
    "app/capabilities/driving_multi_segment/driving_flow.py",
    "app/capabilities/hotel_multi_segment/hotel_flow.py",
    "app/services/transport_switch_service.py",
]


def top_defs(path: Path) -> dict[str, list[str]]:
    """顶层名字 → 各次定义的源码（同名出现多次说明旧版还没删）"""
    if not path.exists():
        return {}
    src = path.read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    for node in ast.parse(src).body:
        names = [node.name] if hasattr(node, "name") else [
            t.id for t in getattr(node, "targets", [getattr(node, "target", None)]) if isinstance(t, ast.Name)]
        for n in names:
            out.setdefault(n, []).append(ast.get_source_segment(src, node) or "")
    return out


def check() -> None:
    """按环节挨个核对，再看五个桩还在不在"""
    done = 0
    for step, files in STEPS.items():
        missing = []
        for file, wants in files.items():
            path = ROOT / file
            if not path.exists():
                missing.append(file)
                continue
            defs = top_defs(path)
            for want in wants:
                name, _, mark = want.partition(":")
                if not any(mark in body for body in defs.get(name, [])):
                    missing.append(name)
            for name, bodies in defs.items():
                if len(bodies) > 1:
                    app_logger.warning("⚠️ {} 里 {} 定义了 {} 次：新版写完后记得删掉旧版", file, name, len(bodies))
        done += not missing
        app_logger.info("{} {}{}", "✅" if not missing else "⏳", step,
                        f"  还缺：{missing}" if missing else "")
    app_logger.info("进度：{}/{}", done, len(STEPS))
    for file in STUBS:
        path = ROOT / file
        is_stub = path.exists() and "最小桩" in (ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or "")
        app_logger.info("{} {}", "🔧 还是最小桩" if is_stub else "❓ 不是桩或文件不在", file)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    check()
