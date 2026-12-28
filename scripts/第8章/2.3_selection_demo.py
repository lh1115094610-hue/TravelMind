"""验证候选怎么挑：卡片给哪 10 趟、自动代选去程/返程各挑哪一趟、同一会话每次挑的一样（纯函数，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.capabilities.base.selection import leg_role, pick, reasonable_time, seed_of, shortlist, window_penalty
from app.tools.mcp_parsers import parse_ticket_rows
from app.utils.logger import app_logger

SAMPLE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples" / "get-tickets" / "train_normal.json"


def minutes(dur: str) -> int:
    """历时 05:53 → 353 分钟"""
    h, m = dur.split(":")
    return int(h) * 60 + int(m)


def score(row: dict) -> float:
    """和项目里一样的综合分：历时（分钟）+ 二等座票价 / 10"""
    seat = row["seats"].get("二等座") or next(iter(row["seats"].values()))
    return minutes(row["dur"]) + seat[1] / 10


def main() -> None:
    """一天 52 趟车，看卡片挑哪 10 趟，再看三种位置各自代选哪一趟"""
    rows = parse_ticket_rows(json.loads(SAMPLE.read_text(encoding="utf-8"))["content"])
    late = [r["code"] + " " + r["dep"] for r in rows if not reasonable_time(r["dep"])]
    app_logger.info("一共 {} 趟；不合理时间出发的 {} 趟：{}", len(rows), len(late), late)
    card = shortlist(rows, lambda r: r["dep"], score, 10)
    app_logger.info("卡片上的 10 趟（按发车排好）：{}", [f"{r['code']} {r['dep']}" for r in card])
    app_logger.info("以前只取最早的 10 趟：{}", [f"{r['code']} {r['dep']}" for r in rows[:10]])
    for i, role in enumerate(("out", "mid", "back")):
        best = pick(rows, lambda r: r["dep"], score, role, seed_of("会话A", f"s{i + 1}"))
        app_logger.info("{} 段代选：{} {} 历时{} 时段扣分{}", role, best["code"], best["dep"], best["dur"],
                        window_penalty(best["dep"], role))
    again = pick(rows, lambda r: r["dep"], score, "back", seed_of("会话A", "s3"))
    other = pick(rows, lambda r: r["dep"], score, "back", seed_of("会话B", "s3"))
    app_logger.info("同一会话再挑一次返程：{}；换个会话：{}", again["code"], other["code"])
    app_logger.info("三段行程每段的位置：{}", [leg_role(i, 3) for i in range(3)])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
