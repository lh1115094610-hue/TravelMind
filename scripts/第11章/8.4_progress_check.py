"""搭建进度检查：快速通道九片齐了没有、整个 app/ 里还剩几个桩（只解析文件、不 import，纯逻辑，无需密钥）"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger

ROOT = Path(__file__).resolve().parents[2]
EXPRESS = ROOT / "app/services/express_planning_service.py"

STEPS = {
    "环节 1 · 模块全景": ["_to_float", "_hit_auto_confirm"],
    "环节 2 · 提炼需求": ["ExpressRequirement", "extract_requirement", "_normalize_choices", "try_express_planning"],
    "环节 3 · 挑目的地与城市": ["DestinationPick", "_pick_destination", "_iata", "_plan_cities"],
    "环节 4 · 并发查上下文": ["_collect_context"],
    "环节 5 · 按规则挑": ["_pick_train", "_pick_flight", "_pick_hotel", "_pick_weather", "_select_choices"],
    "环节 6 · 生成逐日行程": ["_day_cities", "_log_itinerary_call", "_generate_itinerary"],
    "环节 7 · 预算与主入口": ["_build_budget", "run_express_planning"],
    "环节 8 · 回写状态机": ["_confirmed_texts", "sync_express_state"],
}


def check() -> None:
    """按环节核对名字，再扫一遍 app/ 下还带\"最小桩\"的文件"""
    tree = ast.parse(EXPRESS.read_text(encoding="utf-8"))
    names = {n.name for n in tree.body if hasattr(n, "name")}
    done = 0
    for step, wants in STEPS.items():
        missing = [w for w in wants if w not in names]
        done += not missing
        app_logger.info("{} {}{}", "✅" if not missing else "⏳", step, f"  还缺：{missing}" if missing else "")
    app_logger.info("进度：{}/{}；模块一共 {} 行", done, len(STEPS), len(EXPRESS.read_text(encoding="utf-8").splitlines()))
    stubs = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "app").rglob("*.py"))
             if "最小桩" in (ast.get_docstring(ast.parse(p.read_text(encoding="utf-8"))) or "")]
    app_logger.info("app/ 里还带\"最小桩\"的文件：{}", stubs or "一个都没有了")


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    check()
