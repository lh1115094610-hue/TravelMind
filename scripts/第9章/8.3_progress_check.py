"""搭建进度检查：只解析文件、不 import，依赖没写全也能跑（纯逻辑，无需密钥）"""
import ast
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.logger import app_logger

ROOT = Path(__file__).resolve().parents[2]
F, H = "app/capabilities/flight_multi_segment", "app/capabilities/hotel_multi_segment"

STEPS = {
    "环节 1 · 航班卡片数据": {f"{F}/flight_skill_schema.py": ["FlightOption"], f"{F}/flight_agent_tool.py": ["validate_flight_submission"]},
    "环节 2 · 航班接上状态机": {f"{F}/flight_flow.py": ["apply_flight_selection", "flight_unreachable_cities"]},
    "环节 3 · 交通方式切换": {"app/services/transport_switch_service.py": ["detect_transport_switch", "_SYNTH_PREFIXES"]},
    "环节 4 · 住宿数据结构": {f"{H}/hotel_skill_schema.py": ["HotelMultiSegmentItem"]},
    "环节 5 · 酒店解析与兼容层": {f"{H}/hotel_parser.py": ["hotels_from_raw", "brand_fallback"]},
    "环节 6 · 住宿卡片数据": {f"{H}/hotel_agent_tool.py": ["validate_hotel_multi_submission"]},
    "环节 7 · 住宿接上状态机": {f"{H}/hotel_flow.py": ["apply_hotel_selection", "_stay_windows"]},
    "环节 8 · 提交接口终版": {"app/api/v1/skills.py": ["submit_flight_multi_segment", "submit_hotel_multi_segment"]},
}

FILES = [f"{F}/flight_flow.py", f"{H}/hotel_flow.py", "app/services/transport_switch_service.py",
         "app/services/itinerary_plan_service.py", "app/services/express_planning_service.py"]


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
    """按环节核对，再看哪些文件还是桩"""
    done = 0
    for step, files in STEPS.items():
        missing = [f if not (ROOT / f).exists() else w
                   for f, wants in files.items() for w in wants
                   if not (ROOT / f).exists() or w not in top_names(ROOT / f)]
        done += not missing
        app_logger.info("{} {}{}", "✅" if not missing else "⏳", step, f"  还缺：{sorted(set(missing))}" if missing else "")
    app_logger.info("进度：{}/{}", done, len(STEPS))
    for file in FILES:
        doc = ast.get_docstring(ast.parse((ROOT / file).read_text(encoding="utf-8"))) or ""
        app_logger.info("{} {}", "🔧 还是最小桩" if "最小桩" in doc else "✅ 已是真身", file)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    check()
