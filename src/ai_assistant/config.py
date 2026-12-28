"""配置管理"""
import os
from pathlib import Path

from dotenv import load_dotenv

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent.parent

# 加载 .env
load_dotenv(ROOT_DIR / ".env")


class Config:
    """应用配置"""

    APP_NAME: str = os.getenv("ASSISTANT_NAME", "AI 助手")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # 目录
    ROOT_DIR: Path = ROOT_DIR
    DATA_DIR: Path = ROOT_DIR / os.getenv("DATA_DIR", "data")
    LOG_DIR: Path = ROOT_DIR / os.getenv("LOG_DIR", "logs")

    @classmethod
    def ensure_dirs(cls):
        """确保所有必要目录存在"""
        cls.DATA_DIR.mkdir(exist_ok=True, parents=True)
        cls.LOG_DIR.mkdir(exist_ok=True, parents=True)


config = Config()
