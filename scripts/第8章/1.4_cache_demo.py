"""验证两种缓存和几个小工具：按会话分开存、超容量踢最旧的、不完整的结果不缓存（纯逻辑，无需密钥）"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.capabilities.base import PayloadCache, SignatureCache, duration_to_minutes, leg_signature, legs_with_dates
from app.utils.logger import app_logger

STATE = {"user_requirement": {"departure_city": "北京", "travel_days": 4, "departure_date": "2026-05-01"},
         "selected_destination": "天津、上海"}


def main() -> None:
    """先看每段哪天走、段签名长什么样，再分别折腾两种缓存"""
    legs = [SimpleNamespace(from_=f, to=t, travel_date=d) for f, t, d in legs_with_dates(STATE)]
    app_logger.info("每段哪天走：{}", [(x.from_, x.to, x.travel_date) for x in legs])
    sig = leg_signature(legs)
    app_logger.info("段签名：{}", sig)
    app_logger.info("历时换分钟：04:54 → {}，看不懂 → {}", duration_to_minutes("04:54"), duration_to_minutes("约5小时"))

    cards = PayloadCache("demo", capacity=2)
    cards.store("A 的候选", "会话A")
    cards.store("B 的候选", "会话B")
    cards.store("A 的新候选", "会话A")
    cards.store("C 的候选", "会话C")
    app_logger.info("提交缓存：A={!r} B={!r} C={!r}", cards.get("会话A"), cards.get("会话B"), cards.get("会话C"))

    full = SimpleNamespace(segments=[SimpleNamespace(train_list=[1]), SimpleNamespace(train_list=[1])])
    half = SimpleNamespace(segments=[SimpleNamespace(train_list=[1]), SimpleNamespace(train_list=[])])
    every_leg = lambda p: all(seg.train_list for seg in p.segments)
    queries = SignatureCache("demo")
    queries.store("会话A", sig, half, is_complete=every_leg)
    app_logger.info("有一段没车：存进去了吗 → {}", queries.get("会话A", sig) is not None)
    queries.store("会话A", sig, full, is_complete=every_leg)
    app_logger.info("每段都有车：取得到吗 → {}；换个会话取 → {}",
                    queries.get("会话A", sig, is_complete=every_leg) is full, queries.get("会话B", sig))


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
