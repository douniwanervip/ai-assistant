"""统一异常处理器"""
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..logger import get_logger
from .exceptions import AppError

logger = get_logger(__name__)


def _get_request_id(request: Request) -> str | None:
    return request.headers.get("X-Request-ID")


def _error_response(code: int, message: str, details=None, request_id=None):
    return JSONResponse(
        status_code=code,
        content={
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        },
    )


def register_error_handlers(app):
    """注册所有异常处理器"""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        logger.warning(f"业务异常: {exc.code} - {exc.message}")
        return _error_response(
            exc.status_code, exc.message, exc.details,
            _get_request_id(request),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException):
        return _error_response(
            exc.status_code, str(exc.detail), None,
            _get_request_id(request),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = [
            {
                "field": ".".join(str(x) for x in err["loc"]),
                "message": err["msg"],
                "type": err["type"],
            }
            for err in exc.errors()
        ]
        return _error_response(
            422, "请求参数校验失败", details,
            _get_request_id(request),
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception):
        logger.exception(f"未处理异常: {exc}")
        return _error_response(
            500, "服务器内部错误", None,
            _get_request_id(request),
        )
