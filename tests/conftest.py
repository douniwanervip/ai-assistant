"""pytest 全局配置和 fixture"""
import sys
from pathlib import Path

import pytest

# 把 src 加到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ai_assistant.db_orm import DatabaseORM
from ai_assistant.models import Message, Session
from ai_assistant.storage_orm import SessionStorageORM


@pytest.fixture
def db(tmp_path, monkeypatch):
    """测试用的内存数据库"""
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    database = DatabaseORM()
    yield database
    database.close()


@pytest.fixture
def storage(db):
    """存储对象"""
    session = db.SessionLocal()
    try:
        yield SessionStorageORM(session)
    finally:
        session.close()


@pytest.fixture
def sample_session():
    """一个标准的测试会话"""
    s = Session(session_id="test-001", title="测试会话")
    s.messages = [
        Message(role="user", content="你好"),
        Message(role="assistant", content="你好呀，我是 AI 助手"),
        Message(role="user", content="Python 是什么"),
    ]
    return s


@pytest.fixture
def empty_session():
    """空会话"""
    return Session(session_id="test-empty", title="空会话")
