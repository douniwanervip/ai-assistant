"""日志工具"""
import logging
import logging.handlers
from pathlib import Path
from .config import config

_INITIALIZED = False

FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
DATEFMT = "%H:%M:%S"


def setup_logging(level: str = "INFO"):
    """初始化日志（只在入口调用一次）"""
    global _INITIALIZED
    if _INITIALIZED:
        return

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper()))
    root.handlers.clear()

    # 控制台
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)   # 控制台只显示 WARNING 以上，避免干扰 UI
    console.setFormatter(logging.Formatter(FORMAT, datefmt=DATEFMT))
    root.addHandler(console)

    # 文件
    config.LOG_DIR.mkdir(exist_ok=True, parents=True)
    file_handler = logging.handlers.RotatingFileHandler(
        config.LOG_DIR / "assistant.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FORMAT, datefmt=DATEFMT))
    root.addHandler(file_handler)

    _INITIALIZED = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
