"""测试 API 路由"""
from ai_assistant.api.routes import list_sessions


def test_list_sessions_maps_message_count(storage, sample_session):
    storage.save(sample_session)

    response = list_sessions(skip=0, limit=20, storage=storage)

    assert response.total == 1
    assert response.items[0].id == sample_session.session_id
    assert response.items[0].message_count == len(sample_session.messages)
