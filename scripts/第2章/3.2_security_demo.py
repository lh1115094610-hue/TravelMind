"""验证密码和令牌：同一个密码两次哈希不同但都验得过；改过的、过期的、乱写的令牌一律解不出来（纯逻辑，读 .env，不连数据库）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import base64
import json
import time
from datetime import timedelta

from app.utils.logger import app_logger
from app.utils.security import create_access_token, decode_access_token, hash_password, verify_password


def forge(token: str, sub: str) -> str:
    """把令牌中间那段换成别人的 sub、签名原样留着：想冒充别人最直接的写法"""
    header, _, signature = token.split(".")
    body = json.dumps({"sub": sub, "exp": int(time.time()) + 3600}).encode()
    fake = base64.urlsafe_b64encode(body).rstrip(b"=").decode()
    return f"{header}.{fake}.{signature}"


def main() -> None:
    """先看密码，再看令牌"""
    h1, h2 = hash_password("demo123456"), hash_password("demo123456")
    app_logger.info("同一个密码哈希两次，结果一样吗：{}；前缀={}", h1 == h2, h1[:7])
    app_logger.info("对的密码验得过：{}；错的密码：{}", verify_password("demo123456", h1), verify_password("demo12345", h1))

    token = create_access_token({"sub": "demo-user"})
    payload = decode_access_token(token)
    days = round((payload["exp"] - time.time()) / 86400)
    app_logger.info("令牌分 {} 段；解出 sub={}；大约 {} 天后过期", len(token.split(".")), payload["sub"], days)
    app_logger.info("改了 sub 的令牌解出来：{}", decode_access_token(forge(token, "someone-else")))
    expired = create_access_token({"sub": "demo-user"}, expires_delta=timedelta(seconds=-1))
    app_logger.info("已经过期的令牌解出来：{}", decode_access_token(expired))
    app_logger.info("随便一串乱码解出来：{}", decode_access_token("not-a-token"))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
