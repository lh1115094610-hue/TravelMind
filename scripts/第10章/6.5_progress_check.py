"""搭建进度检查：只解析文件、不 import，依赖没写全也能跑（纯逻辑，无需密钥）"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger

ROOT = Path(__file__).resolve().parents[2]
PLAN = "app/services/itinerary_plan_service.py"

STEPS = {
    "环节 1 · 高德统一客户端": {"app/services/amap_client.py": ["RateGate", "get_json", "get_image"]},
    "环节 2 · 封面图代理": {"app/services/static_map.py": ["static_map_url", "verify_location"], "app/api/v1/maps.py": ["static_map"]},
    "环节 3 · 在线质检": {"app/services/quality_check_service.py": ["schedule_quality_check", "plan_to_text"]},
    "环节 4 · 清单生成": {PLAN: ["TravelItinerary", "_plan_from_structure", "get_owned_plan"]},
    "环节 5 · 补坐标和路线": {PLAN: ["_enrich_spots", "_enrich_routes"]},
    "环节 6 · 落库与查询接口": {PLAN: ["generate_plan", "latest_plan_id"], "app/api/v1/itinerary_plans.py": ["get_itinerary_plan"]},
}


def top_names(path: Path) -> set[str]:
    """文件里顶层定义的名字"""
    names: set[str] = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if hasattr(node, "name"):
            names.add(node.name)
        for t in getattr(node, "targets", [getattr(node, "target", None)]):
            if isinstance(t, ast.Name):
                names.add(t.id)
    return names


def check() -> None:
    """按环节核对，再看清单服务是不是真身、main.py 挂没挂两个新路由"""
    done = 0
    for step, files in STEPS.items():
        missing = [w for f, wants in files.items() for w in wants
                   if not (ROOT / f).exists() or w not in top_names(ROOT / f)]
        done += not missing
        app_logger.info("{} {}{}", "✅" if not missing else "⏳", step, f"  还缺：{missing}" if missing else "")
    app_logger.info("进度：{}/{}", done, len(STEPS))
    doc = ast.get_docstring(ast.parse((ROOT / PLAN).read_text(encoding="utf-8"))) or ""
    app_logger.info("清单服务：{}", "🔧 还是最小桩" if "最小桩" in doc else "✅ 已是真身")
    main_py = (ROOT / "app/main.py").read_text(encoding="utf-8")
    for router in ("itinerary_plans.router", "maps.router"):
        app_logger.info("main.py 挂了 {}：{}", router, router in main_py)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    check()
