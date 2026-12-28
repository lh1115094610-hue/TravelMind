"""搭建进度检查：只解析文件、不 import，依赖没写全也能跑（纯逻辑，无需密钥）"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger

ROOT = Path(__file__).resolve().parents[2]
CAP = "app/capabilities"

STEPS = {
    "环节 1 · 缓存与小工具": {f"{CAP}/base/payload_cache.py": ["PayloadCache", "SignatureCache"],
                       f"{CAP}/base/common.py": ["get_agent_and_state", "legs_with_dates", "leg_signature"]},
    "环节 2 · 候选怎么挑": {f"{CAP}/base/selection.py": ["shortlist", "pick", "seed_of"]},
    "环节 3 · 固定流程": {f"{CAP}/base/transport.py": ["cached_payload", "push_card", "chosen_entries", "commit_legs"]},
    "环节 4 · 高铁卡片数据": {f"{CAP}/train_multi_segment/train_skill_schema.py": ["TrainOption"],
                        f"{CAP}/train_multi_segment/train_agent_tool.py": ["validate_train_submission"]},
    "环节 5 · 高铁接上状态机（已换真身）": {f"{CAP}/train_multi_segment/train_flow.py": ["apply_train_selection"],
                                f"{CAP}/flight_multi_segment/flight_flow.py": ["flight_mode_requested"]},
    "环节 6 · 自驾卡片（已换真身）": {f"{CAP}/driving_multi_segment/driving_flow.py": ["apply_driving_selection"],
                              f"{CAP}/driving_multi_segment/driving_agent_tool.py": ["validate_driving_submission"]},
    "环节 7 · 卡片提交接口": {"app/api/v1/skills.py": ["submit_train_multi_segment", "submit_driving_multi_segment"],
                        "app/main.py": ["app:skills.router"]},
}

STUBS = [f"{CAP}/flight_multi_segment/flight_flow.py", f"{CAP}/hotel_multi_segment/hotel_flow.py",
         "app/services/transport_switch_service.py"]


def top_defs(path: Path) -> dict[str, list[str]]:
    """顶层名字 → 各次定义的源码（同名出现多次说明旧版还没删）"""
    src = path.read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    for node in ast.parse(src).body:
        names = [node.name] if hasattr(node, "name") else [
            t.id for t in getattr(node, "targets", [getattr(node, "target", None)]) if isinstance(t, ast.Name)]
        for n in names:
            out.setdefault(n, []).append(ast.get_source_segment(src, node) or "")
    return out


def has(path: Path, want: str) -> bool:
    """want 是 名字 或 名字:关键词；main.py 这种按整份文本找关键词"""
    name, _, mark = want.partition(":")
    if name == "app":
        return mark in path.read_text(encoding="utf-8")
    return any(mark in body for body in top_defs(path).get(name, []))


def check() -> None:
    """按环节挨个核对，再看还剩哪些桩"""
    done = 0
    for step, files in STEPS.items():
        missing = [f"{f}:{w}" if (ROOT / f).exists() else f for f, wants in files.items()
                   for w in (wants if (ROOT / f).exists() else [None]) if w is None or not has(ROOT / f, w)]
        done += not missing
        app_logger.info("{} {}{}", "✅" if not missing else "⏳", step, f"  还缺：{missing}" if missing else "")
    app_logger.info("进度：{}/{}", done, len(STEPS))
    for file in [f"{CAP}/train_multi_segment/train_flow.py", f"{CAP}/driving_multi_segment/driving_flow.py"] + STUBS:
        path = ROOT / file
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) if path.exists() else None
        app_logger.info("{} {}", "🔧 还是最小桩" if doc and "最小桩" in doc else "✅ 已是真身", file)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    check()
