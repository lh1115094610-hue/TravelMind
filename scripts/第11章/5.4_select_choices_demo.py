"""验证规则挑选：拿录好的真实返回，按勾选顺序挑交通、挑酒店、取天气，拼出给用户看的摘要（纯逻辑，读录好的样本，无需密钥）"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from app.services.express_planning_service import _pick_flight, _pick_hotel, _pick_train, _pick_weather, _select_choices
from app.tools.mcp_parsers import mcp_text
from app.utils.logger import app_logger

S = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mcp_samples"


def raw(name: str) -> str:
    """读一个样本，返回 MCP 原文"""
    return mcp_text(json.loads((S / name).read_text(encoding="utf-8"))["content"])


CTX = {"train_0": raw("get-tickets/train_normal.json"), "train_1": raw("get-tickets/train_normal_2.json"),
       "flight_0": raw("searchFlightsByDepArr/flight_normal.json"), "flightprice_0": raw("getFlightPriceByCities/flight_normal_2.json"),
       "hotel_0": raw("searchHotels/hotel_economy.json"), "weather_0": raw("get_weather_forecast/weather_normal.json"),
       "_cities": ["上海"], "_legs": [("北京", "上海"), ("上海", "北京")]}


def req(transport: list) -> SimpleNamespace:
    """一份需求：只换交通方式的勾选顺序"""
    return SimpleNamespace(departure_city="北京", destination="上海", departure_date="2026-11-12", travel_days=3,
                           adult_count=2, children_count=0, budget_max=4000, transport_types=transport,
                           food_preferences=["specialty"], accommodation_types=["economy_hotel"], travel_styles=["culture"])


def main() -> None:
    """四个挑法各试一次，再按两种勾选顺序挑整份"""
    t = _pick_train(CTX["train_0"], "out", 1)
    f = _pick_flight(CTX["flight_0"], CTX["flightprice_0"], "out", 1)
    h = _pick_hotel(CTX["hotel_0"])
    app_logger.info("高铁：{} {}→{} {}元 {}", t["no"], t["dep"], t["arr"], t["price"], t["seat"])
    app_logger.info("航班：{} {}→{} {}元", f["flight_no"], f["dep"], f["arr"], f["price"])
    app_logger.info("酒店：{} {}元/晚 评分{}", h["name"], h["price"], h["score"])
    app_logger.info("天气（11-12 不在预报里就用第一条）：{}", _pick_weather(CTX["weather_0"], "2026-11-12"))
    for order in (["train", "flight"], ["flight", "train"]):
        sel = _select_choices(req(order), CTX)
        app_logger.info("勾选顺序 {} 的摘要：\n{}", order, sel["summary"])


if __name__ == "__main__":
    app_logger.remove()
    app_logger.add(sys.stdout, format="{level} | {name} | {message}")
    main()
