"""运行指标（Prometheus）：清理规则、行程补位、高德调用、天气块各发生了多少次

以前想知道一条清理规则还有没有用，要线上跑两周再 grep 日志；现在每命中一次记一个数，
Prometheus 定时拉 /metrics，Grafana 上直接看曲线。日志照样打，查单次细节还是看日志。

指标名统一以 knowgo_ 开头，标签取值都是下面注释里列出的固定几个，不放用户输入（防止标签爆炸）。
/metrics 不带登录校验（Prometheus 拉取不带 token），上线时在 Nginx 只放内网访问
"""
from prometheus_client import Counter, Histogram

REPLY_CLEANED = Counter(
    "knowgo_reply_cleaned_total", "模型回复被清理规则改动的次数", ["rule"])

ITINERARY_FIXES = Counter(
    "knowgo_itinerary_fixes_total", "模型交的行程结构被代码补位的处数", ["kind"])

AMAP_REQUESTS = Counter(
    "knowgo_amap_requests_total", "后端直接调高德 Web 服务的次数", ["api", "result"])

WEATHER_BLOCK = Counter(
    "knowgo_weather_block_total", "目的地步由代码补天气块的次数", ["round", "result"])

MCP_PARSE_FALLBACK = Counter(
    "knowgo_mcp_parse_fallback_total", "MCP 返回和样本格式不同、走了兼容解析的次数", ["tool"])

DESTINATION_INTRO = Counter(
    "knowgo_destination_intro_total", "目的地步多城推荐的回复里城市介绍写全了没有", ["result"])

TRAVEL_DAYS_CHANGES = Counter(
    "knowgo_travel_days_changes_total", "用户改行程天数的次数（days_change_service）", ["result"])

ITINERARY_ITEM_CHARS = Histogram(
    "knowgo_itinerary_item_chars", "模型交的行程条目字数", buckets=(15, 30, 50, 80, 100, 150))

ITINERARY_REWRITE_ASKS = Counter(
    "knowgo_itinerary_rewrite_asks_total", "行程第一次提交被退回重写的次数", ["reason"])
