"""验证回写状态机前拼的那三样：段 → 车次文字、给人看的交通、给人看的住宿，格式和卡片提交后一样（纯逻辑，读录好的样本，无需密钥）"""
import importlib.util
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.express_planning_service import _confirmed_texts, _select_choices
from app.utils.logger import app_logger

_spec = importlib.util.spec_from_file_location("demo54", Path(__file__).with_name("5.4_select_choices_demo.py"))
demo54 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(demo54)


def main() -> None:
    """挑好以后拼三样；再看只勾了自驾时交通那一行怎么写"""
    req = demo54.req(["train", "flight"])
    out = _confirmed_texts(req, _select_choices(req, demo54.CTX))
    for key, value in out.items():
        app_logger.info("{}：{}", key, value)
    drive = demo54.req(["driving"])
    app_logger.info("只勾了自驾：{}", _confirmed_texts(drive, _select_choices(drive, demo54.CTX))["selected_transport_legs"])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
