"""依赖注入"""
# 别忘导入 Depends
from fastapi import Depends
from functools import lru_cache
from typing import Generator

from sqlalchemy.orm import Session

from ..db_orm import get_db, DatabaseORM
from ..storage_orm import SessionStorageORM
from ..llm import MockLLMClient
from ..memory import MemoryManager
from ..config import config


@lru_cache
def get_database() -> DatabaseORM:
    """全局唯一的 DatabaseORM（连接池）"""
    return get_db()


def get_db_session() -> Generator[Session, None, None]:
    """
    请求级 Session

    - 每个请求一个独立 Session
    - 请求结束自动 commit
    - 出异常自动 rollback
    - 无论如何都 close
    """
    db = get_database()
    session = db.SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_storage(
    session: Session = Depends(get_db_session),
) -> SessionStorageORM:
    """存储对象（复用请求级 Session）"""
    return SessionStorageORM(session)


def get_llm() -> MockLLMClient:
    return MockLLMClient()


def get_memory() -> MemoryManager:
    return MemoryManager(
        max_context_tokens=8000,
        recent_window=10,
        summary_threshold=20,
    )
