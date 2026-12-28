"""评测公共配置

作用：
1. 把项目根目录加入 sys.path，evaluation/ 下的测试能直接 `from app.xxx import ...`；
2. 关掉 DeepEval 的遥测上报。
评测要的 DASHSCOPE_API_KEY 等不在这里读：被测模块一 import 就会加载 app.config.settings，它自己读项目根的 .env。

评测目录独立于业务代码（app/），跑法：`uv run pytest evaluation/ -v`
或 deepeval 集成跑法：`deepeval test run evaluation/test_router.py`。
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
