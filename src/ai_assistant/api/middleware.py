"""中间件集合"""
import time
import uuid
from collections import defaultdict

from fastapi import Request
from fastapi.responses import JSONResponse

from ..logger import get_logger

logger = get_logger(__name__)

_stats = defaultdict(lambda: {"count": 0, "total": 0.0, "max": 0.0})


def register_middlewares(app):
    """注册所有中间件"""

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        """请求日志 + Request ID"""
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:8]
        # 挂到 request.state，后续接口能拿到
        request.state.request_id = request_id

        start = time.time()
        logger.info(f"[{request_id}] → {request.method} {request.url.path}")

        try:
            response = await call_next(request)
        except Exception:
            elapsed = time.time() - start
            logger.exception(f"[{request_id}] ✗ 未捕获异常 ({elapsed:.3f}s)")
            raise

        elapsed = time.time() - start
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{elapsed:.4f}"

        level = "warning" if response.status_code >= 400 else "info"
        getattr(logger, level)(
            f"[{request_id}] ← {response.status_code} ({elapsed:.3f}s)"
        )

        return response

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        """限制请求体大小"""
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 1_000_000:
            return JSONResponse(
                status_code=413,
                content={
                    "code": 413,
                    "message": "请求体过大（最大 1MB）",
                    "details": None,
                    "request_id": getattr(request.state, "request_id", None),
                },
            )
        return await call_next(request)

    @app.middleware("http")
    async def stats_middleware(request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed = time.time() - start

        key = f"{request.method} {request.url.path}"
        s = _stats[key]
        s["count"] += 1
        s["total"] += elapsed
        s["max"] = max(s["max"], elapsed)

        return response