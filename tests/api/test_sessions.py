"""会话管理测试"""
import pytest


@pytest.fixture
def sample_session_data(client):
    """造一个带内容的会话，返回 session_id"""
    r = client.post("/api/chat", json={"message": "测试会话"})
    return r.json()["session_id"]


class TestListSessions:
    def test_empty_list(self, client):
        response = client.get("/api/sessions")
        assert response.status_code == 200
        data = response.json()
        assert data["sessions"] == []
        assert data["total"] == 0

    def test_list_with_sessions(self, client, sample_session_data):
        response = client.get("/api/sessions")
        data = response.json()
        assert data["total"] == 1
        assert data["sessions"][0]["id"] == sample_session_data


class TestGetSession:
    def test_get_existing(self, client, sample_session_data):
        response = client.get(f"/api/sessions/{sample_session_data}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sample_session_data
        assert len(data["messages"]) == 2
        assert data["messages"][0]["role"] == "user"
        assert data["messages"][1]["role"] == "assistant"

    def test_get_nonexistent(self, client):
        response = client.get("/api/sessions/nonexistent")
        assert response.status_code == 404


class TestDeleteSession:
    def test_delete_existing(self, client, sample_session_data):
        response = client.delete(f"/api/sessions/{sample_session_data}")
        assert response.status_code == 204
        # 再查，应该 404
        response = client.get(f"/api/sessions/{sample_session_data}")
        assert response.status_code == 404

    def test_delete_nonexistent(self, client):
        response = client.delete("/api/sessions/nonexistent")
        assert response.status_code == 404


class TestSearch:
    def test_search_finds(self, client, sample_session_data):
        response = client.get("/api/search", params={"q": "测试"})
        assert response.status_code == 200
        data = response.json()
        assert data["count"] >= 1
        assert any(r["id"] == sample_session_data for r in data["results"])

    def test_search_no_result(self, client):
        response = client.get("/api/search", params={"q": "不存在的词汇xyz"})
        assert response.status_code == 200
        assert response.json()["count"] == 0

    def test_search_missing_query(self, client):
        """缺 q 参数"""
        response = client.get("/api/search")
        assert response.status_code == 422
