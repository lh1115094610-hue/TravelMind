"""看一眼 7 个 MCP 服务各自怎么连、key 有没有配上（不发起连接，不打印 key）"""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.mcp_core.client import MCPClientManager
from app.utils.logger import app_logger

KEY_OF = {
    "weather": "AMAP_API_KEY", "search": "TAVILY_API_KEY", "amap": "AMAP_API_KEY",
    "VariFlight-Aviation": "VARIFLIGHT_API_KEY", "aigohotel-mcp": "AIGOHOTEL_MCP_API",
    "bailian-websearch": "BAILIAN_API_KEY",
}


def main() -> None:
    """逐个服务打印连接方式；stdio 的打启动命令，http 的只打域名"""
    for name, cfg in MCPClientManager.SERVER_CONFIGS.items():
        how = (f"{cfg['command']} {' '.join(cfg['args'])}" if cfg["transport"] == "stdio"
               else cfg["url"].split("?")[0])
        key = KEY_OF.get(name)
        app_logger.info("{:<20} {:<16} {}  key已配={}", name, cfg["transport"], how,
                        bool(os.getenv(key)) if key else "不需要")
    app_logger.info("一共 {} 个服务；项目根（stdio 子进程的 PYTHONPATH）：{}",
                    len(MCPClientManager.SERVER_CONFIGS),
                    Path(MCPClientManager.PROJECT_ROOT).name)


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
