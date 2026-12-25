"""结构化日志配置"""
import logging
import sys
import structlog
from pathlib import Path

from ..config import config


def setup_structlog(level: str="INFO",log_file: Path | None = None):
    """配置 structlog"""

    # 基础处理器
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    # 开发环境：彩色控制台
    # 生产环境：JSON
    import os
    is_prod = os.getenv("ENV", "dev") == "prod"

    if is_prod:
        processors = shared_processors + [
            structlog.processors.JSONRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]
        
    structlog.configure(
        processors = processors,
        wrapper_class = structlog.make_filtering_bound_logger(
            getattr(logging,level.upper())
        ),
        context_class = dict,
        logger_factory = structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # 同时写文件（用标准 logging 的 Handler）
    if log_file:
        log_file.parent.mkdir(exist_ok=True, parents=True)

        # 用 structlog 的 WriteLoggerFactory 写文件
        # 简化处理：不动，日志走 stdout，由容器收集
    

def  get_struct_logger(name: str | None = None):
    """获取 structlog logger"""
    return structlog.get_logger(name)