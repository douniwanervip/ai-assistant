"""FastAPI 应用"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from ..observability.logging import get_struct_logger, setup_structlog
from ..observability.middleware import register_observability_middlewares
from .deps import get_db
from .error_handlers import register_error_handlers
from .middleware import register_middlewares
from .routes import health_router, router

logger = get_struct_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("API 启动")
    db = get_db()
    yield
    logger.info("API 关闭")
    db.close()


def create_app() -> FastAPI:
    # 初始化 structlog
    setup_structlog(level="INFO")

    app = FastAPI(
        title="AI 助手 API",
        description="前端转 AI 学习项目的后端服务",
        version="0.2.0",
        lifespan=lifespan,
    )

    # 1. CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Trace-ID", "X-Process-Time","X-Request-ID"],
    )

    # 可观测性中间件（放最前面，包裹整个请求）
    register_observability_middlewares(app)

    # 2. 业务中间件
    register_middlewares(app)

    # 3. 异常处理器
    register_error_handlers(app)

    # 4. 路由
    app.include_router(health_router)
    app.include_router(router)
    
    #============ 可观测性接口 =================
    @app.get("/metrics", tags=["observability"])
    def metrics():
        """Prometheus 指标接口"""
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

    @app.get("/health/live", tags=["observability"])
    def liveness():
        """Liveness 探针"""
        return {"status": "alive"}

    @app.get("/health/ready", tags=["observability"])
    def readiness():
        """Readiness 探针"""
        try:
            db = get_db()
            with db.session() as s:
                from sqlalchemy import text
                s.execute(text("SELECT 1"))
            return {"status": "ready", "checks": {"database": "ok"}}
        except Exception as e:
            logger.exception("Readiness 检查失败")
            return Response(
                content=f'{{"status": "not_ready", "error": "{e}"}}',
                status_code=503,
                media_type="application/json",
            )
        
    return app


app = create_app()
