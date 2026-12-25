"""指标定义"""
from prometheus_client import Counter, Histogram, Gauge


# HTTP 指标
HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP 请求总数",
    ["method", "endpoint", "status"],
)

HTTP_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP 请求耗时",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

HTTP_ACTIVE = Gauge(
    "http_active_requests",
    "当前活跃请求数",
)

HTTP_EXCEPTIONS = Counter(
    "http_exceptions_total",
    "未处理异常数",
    ["method", "endpoint", "exc_type"],
)

# 业务指标
LLM_CALLS = Counter(
    "llm_calls_total",
    "LLM 调用总数",
    ["model", "status"],
)

LLM_TOKENS = Counter(
    "llm_tokens_total",
    "LLM token 消耗",
    ["model", "type"],
)

LLM_LATENCY = Histogram(
    "llm_call_duration_seconds",
    "LLM 调用耗时",
    ["model"],
    buckets=(0.5, 1, 2, 5, 10, 30, 60),
)

TOOL_CALLS = Counter(
    "tool_calls_total",
    "工具调用总数",
    ["tool_name", "status"],
)

SESSION_OPERATIONS = Counter(
    "session_operations_total",
    "会话操作次数",
    ["operation"],   # create / load / delete
)
