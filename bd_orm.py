"""SQLAlchemy 数据库封装（生产级）"""
import os
from pathlib import Path
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .orm_models import Base
from .config import config
from .logger import get_logger

logger = get_logger(__name__)


def build_database_url() -> str:
    """根据环境选择数据库"""
    # 优先环境变量
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    
    # 默认 SQLite
    db_path = config.DATA_DIR / "assistant.db"
    db_path.parent.mkdir(exist_ok=True, parents=True)
    return f"sqlite:///{db_path}"


def create_db_engine() -> Engine:
    """创建引擎（带连接池）"""
    url = build_database_url()

    #SQLite 特殊配置
    if url.startswith("sqlite"):
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False,
        )

        # SQLite 优化：开启 WAL 模式（提升并发读能力）
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    else:
        # PostgreSQL / MySQL
        engine = create_engine(
            url,
            pool_size=10,
            max_overflow=20,
            pool_timeout=30,
            pool_recycle=3600,
            pool_pre_ping=True,
            echo=False,
        )

    logger.info(f"数据库引擎已创建: {url.split('://')[0]}")
    return engine

class DatabaseORM:
    """数据库封装（单例引擎 + Session 工厂）"""

    def __init__(self):
        self.engine = create_db_engine()
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            autoflush=False,
        )

        # 建表（开发用，生产用 Alembic）
        if os.getenv("AUTO_CREATE_TABLES", "true").lower() == "true":
            Base.metadata.create_all(self.engine)
        
    @contextmanager
    def session(self) -> Generator[Session,None,None]:
        """上下文管理（自动 commit / rollback / close）"""
        s = self.SessionLocal()
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            logger.exception("数据库事务回滚")
            raise
        finally:
            s.close()

    def close(self):
        self.engine.dispose()


# 全局单例（引擎和连接池）
_db:DatabaseORM | None = None


def get_db() -> DatabaseORM:
    global _db
    if _db is None:
        _db = DatabaseORM()
    return _db