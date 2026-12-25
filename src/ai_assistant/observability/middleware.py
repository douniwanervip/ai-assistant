"""可观测性中间件"""
import time
import uuid
import structlog
from fastapi import Request
from fastapi.responses import Response

from .metrics import HTTP_REQUESTS, HTTP_LATENCY, HTTP_ACTIVE, HTTP_EXCEPTIONS


def register_observability_middlewares(app):
    """注册可观测性中间件"""

    @app.middleware("http")
    async def observability(request: Request, call_next):
        # 1. 生成 trace_id
        trace_id = (
            request.headers.get("X-Trace-ID")
            or request.headers.get("X-Request-ID")
            or uuid.uuid4().hex
        )
        request.state.trace_id = trace_id

        # 2. 绑定到日志上下文
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            trace_id=trace_id,
            method=request.method,
            path=request.url.path,
        )

        # 3. 指标：活跃数 +1
        HTTP_ACTIVE.inc()

        #4. 计时
        start = time.time()
        logger = structlog.get_logger("http")

        logger.info("请求开始")

        try:
            response = await call_next(request)
        except Exception as e:
            #记录异常
            elapsed = time.time() - start
            HTTP_EXCEPTIONS.labels(
                method = request.method,
                endpoint=request.url.path,
                exc_type=type(e).__name__,
            ).inc()
            HTTP_REQUESTS.labels(
                method=request.method,
                endpoint=request.url.path,
                status="500",
            ).inc()
            logger.exception("请求异常", latency_ms=round(elapsed * 1000, 2))
            raise
        finally:
            HTTP_ACTIVE.dec()

        elapsed = time.time() - start

        #5. 记录指标
        endpoint = _get_endpoint(request)
        HTTP_REQUESTS.labels(
            method=request.method,
            endpoint=endpoint,
            status=str(response.status_code),
        ).inc()
        HTTP_LATENCY.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(elapsed)

        # 6. 记录日志
        log_func = logger.warning if response.status_code >= 400 else logger.info
        log_func(
            "请求结束",
            status=response.status_code,
            latency_ms=round(elapsed * 1000, 2),
        )

        # 7. 响应头带 trace_id
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Process-Time"] = f"{elapsed:.4f}"

        # 8. 清理日志上下文
        structlog.contextvars.clear_contextvars()

        return response


def _get_endpoint(request: Request) -> str:
    """从请求里拿路由模板（而不是实际路径）"""
    route = request.scope.get("route")
    if route:
        return route.path
    return request.url.path