"""测试存储层"""
import pytest
from sqlalchemy import text

from ai_assistant.models import Message, Session


class TestSaveAndLoad:
    """测试保存和加载"""

    def test_save_new_session(self, storage, sample_session):
        """保存新会话"""
        storage.save(sample_session)

        loaded = storage.load(sample_session.session_id)
        assert loaded is not None
        assert loaded.session_id == sample_session.session_id
        assert loaded.title == sample_session.title
        assert len(loaded.messages) == 3

    # def test_save_creates_database_record(self, storage, sample_session):
    #     """保存后数据库里真的有记录"""
    #     storage.save(sample_session)
    #     rows = storage.db.session().__enter__().execute(
    #         "SELECT COUNT(*) FROM sessions"
    #     ).scalar()
    #     # 简化：直接再查一次
    #     loaded = storage.load(sample_session.session_id)
    #     assert loaded is not None
    def test_save_creates_database_record(self, storage, sample_session):
        storage.save(sample_session)
        count = storage.session.execute(text("SELECT COUNT(*) FROM sessions")).scalar()
        assert count == 1

    def test_load_nonexistent(self, storage):
        """加载不存在的会话"""
        result = storage.load("nonexistent-id")
        assert result is None

    def test_save_empty_session(self, storage, empty_session):
        """保存空会话"""
        storage.save(empty_session)

        loaded = storage.load(empty_session.session_id)
        assert loaded is not None
        assert len(loaded.messages) == 0

    def test_save_twice_overwrites(self, storage, sample_session):
        """重复保存会覆盖"""
        storage.save(sample_session)

        # 修改后保存
        sample_session.add_message("user", "新消息")
        storage.save(sample_session)

        loaded = storage.load(sample_session.session_id)
        assert len(loaded.messages) == 4


class TestListSessions:
    """测试会话列表"""

    def test_list_empty(self, storage):
        sessions = storage.list_sessions()
        assert sessions == []

    def test_list_multiple(self, storage, sample_session, empty_session):
        storage.save(sample_session)
        storage.save(empty_session)

        sessions = storage.list_sessions()
        assert len(sessions) == 2

    def test_list_order(self, storage):
        """按更新时间倒序"""
        import time

        s1 = Session(session_id="s1", title="早的")
        storage.save(s1)
        time.sleep(0.01)

        s2 = Session(session_id="s2", title="晚的")
        s2.add_message("user", "hi")
        storage.save(s2)

        sessions = storage.list_sessions()
        assert sessions[0]["id"] == "s2"   # 更新的在前


class TestDelete:
    """测试删除"""

    def test_delete_existing(self, storage, sample_session):
        storage.save(sample_session)
        result = storage.delete(sample_session.session_id)
        assert result is True

        loaded = storage.load(sample_session.session_id)
        assert loaded is None

    def test_delete_nonexistent(self, storage):
        result = storage.delete("nonexistent")
        assert result is False

    def test_delete_cascades_messages(self, storage, sample_session):
        """删除会话时，消息也应删除（级联）"""
        storage.save(sample_session)
        storage.delete(sample_session.session_id)

        # 直接查 messages 表确认
        from sqlalchemy import func, select

        from ai_assistant.orm_models import MessageModel
        count = storage.session.scalar(select(func.count(MessageModel.id)))
        assert count == 0


class TestSearch:
    """测试搜索"""

    def test_search_finds_keyword(self, storage, sample_session):
        storage.save(sample_session)
        results = storage.search("Python")
        assert len(results) == 1
        assert results[0]["id"] == sample_session.session_id

    def test_search_no_result(self, storage, sample_session):
        storage.save(sample_session)
        results = storage.search("不存在的关键词xyz")
        assert results == []

    @pytest.mark.parametrize("keyword,should_find", [
        ("Python", True),
        ("你好", True),
        ("助手", True),
        ("Java", False),
        ("无关内容", False),
    ])
    def test_search_multiple_keywords(self, storage, sample_session, keyword, should_find):
        storage.save(sample_session)
        results = storage.search(keyword)
        assert (len(results) > 0) == should_find


class TestMessageOrdering:
    """测试消息顺序"""

    def test_messages_kept_in_order(self, storage):
        s = Session(session_id="order-test")
        for i in range(5):
            s.add_message("user", f"消息 {i}")

        storage.save(s)
        loaded = storage.load("order-test")

        for i, msg in enumerate(loaded.messages):
            assert msg.content == f"消息 {i}"


class TestDataIntegrity:
    """测试数据完整性"""

    def test_empty_content_rejected(self, storage):
        """空内容应该被 Pydantic 拦住"""
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            Message(role="user", content="")

    def test_invalid_role_rejected(self, storage):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            Message(role="hacker", content="test")
