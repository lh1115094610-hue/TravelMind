"""验证快速通道的预算：拿 5.4 挑出来的交通和酒店算一遍，口径和状态机的预算工具一样（纯逻辑，读录好的样本，无需密钥）"""
import importlib.util
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.express_planning_service import _build_budget, _select_choices
from app.utils.logger import app_logger

_spec = importlib.util.spec_from_file_location("demo54", Path(__file__).with_name("5.4_select_choices_demo.py"))
demo54 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(demo54)


def main() -> None:
    """挑好、算好，打印预算表和结构化明细"""
    req = demo54.req(["train", "flight"])
    text, breakdown = _build_budget(req, _select_choices(req, demo54.CTX))
    app_logger.info("预算表：\n{}", text)
    app_logger.info("写进状态机的明细：{}", breakdown)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
