"""验证模型工厂：主对话和辅助模型各自的参数（纯逻辑，读 .env，只建对象、不发请求）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.utils.llm_factory import get_deepseek_llm, get_qwen_llm
from app.utils.logger import app_logger


def main() -> None:
    """建三个模型对象看参数，一个请求都不发"""
    qwen = get_qwen_llm()
    app_logger.info("主对话 model={} temperature={} max_tokens={} streaming={}",
                    qwen.model_name, qwen.temperature, qwen.max_tokens, qwen.streaming)
    app_logger.info("同一个千问关掉流式：streaming={}", get_qwen_llm(streaming=False).streaming)
    ds = get_deepseek_llm()
    app_logger.info("辅助模型 model={} temperature={} streaming={}", ds.model_name, ds.temperature, ds.streaming)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
