"""API 测试专用 fixture"""
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from ai_assistant.api.app import app
from ai_assistant.api.deps import (
    get_database, get_db_session, get_llm, get_memory,
)
from ai_assistant.api.auth import optional_auth
from ai_assistant.db_orm import DatabaseORM
from ai_assistant.orm_models import Base
from ai_assistant.llm import MockLLMClient
from ai_assistant.memory import MemoryManager


@pytest.fixture
def test_db(tmp_path):
    """测试用的数据库（独立文件）"""
    db_path = tmp_path / "test.db"
    db = DatabaseORM.__new__(DatabaseORM)   # 不走 __init__ 的默认路径
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    db.engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db.SessionLocal = sessionmaker(bind=db.engine, expire_on_commit=False)
    Base.metadata.create_all(db.engine)

    yield db
    db.close()


@pytest.fixture
def test_session(test_db):
    """请求级 Session（模拟 get_db_session）"""
    session = test_db.SessionLocal()
    try:
        yield session
    finally:
        session.close()

@pytest.fixture
def fake_llm():
    """假的 LLM 客户端"""
    llm = MockLLMClient(delay=0, failure_rate=0)
    return llm

@pytest.fixture
def client(test_db,fake_llm):
    """测试客户端（覆盖所有依赖）"""
    from sqlalchemy.orm import sessionmaker

    #1. 覆盖数据库
    def override_get_database():
        return test_db

    def override_get_db_session():
        session = test_db.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def override_get_llm():
        return fake_llm
    
    def override_get_memory():
        return MemoryManager(
            max_context_tokens=8000,
            recent_window=10,
            summary_threshold=20,
        )

    def override_optional_auth():
        """跳过认证"""
        return "test-key"

    app.dependency_overrides[get_database] = override_get_database
    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_llm] = override_get_llm
    app.dependency_overrides[get_memory] = override_get_memory
    app.dependency_overrides[optional_auth] = override_optional_auth


    with TestClient(app) as c:
        yield c

    # 清理
    app.dependency_overrides.clear()