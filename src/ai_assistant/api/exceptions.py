"""业务异常体系"""


class AppError(Exception):
    """业务异常基类"""
    status_code: int = 400
    code: str = "APP_ERROR"

    def __init__(self, message: str, details=None):
        self.message = message
        self.details = details
        super().__init__(message)


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ValidationError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class AuthenticationError(AppError):
    status_code = 401
    code = "AUTHENTICATION_ERROR"


class RateLimitError(AppError):
    status_code = 429
    code = "RATE_LIMIT"


class LLMError(AppError):
    """LLM 相关错误"""
    status_code = 503
    code = "LLM_ERROR"
