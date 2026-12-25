"""对话接口测试"""
import pytest


class TestChat:
    def test_chat_creates_new_session(self, client):
        """不传 session_id，自动创建新会话"""
        response = client.post("/api/chat", json={"message": "你好"})

        assert response.status_code == 200
        data = response.json()

        assert "session_id" in data
        assert len(data["session_id"]) == 8
        assert data["message_count"] == 2   # 用户 + 助手
        assert len(data["reply"]) > 0

    def test_chat_continues_session(self, client):
        """传 session_id，继续会话"""
        # 第一次
        r1 = client.post("/api/chat", json={"message": "你好"})
        session_id = r1.json()["session_id"]

        # 第二次
        r2 = client.post(
            "/api/chat",
            json={"message": "继续", "session_id": session_id},
        )

        assert r2.status_code == 200
        data = r2.json()
        assert data["session_id"] == session_id
        assert data["message_count"] == 4   # 累积

    def test_chat_nonexistent_session(self, client):
        """session_id 不存在"""
        response = client.post(
            "/api/chat",
            json={"message": "你好", "session_id": "nonexistent"},
        )
        assert response.status_code == 404
        data = response.json()
        assert "不存在" in data["message"]

    @pytest.mark.parametrize("bad_payload", [
        {},                                    # 缺 message
        {"message": ""},                       # 空字符串
        {"message": "x" * 20000},              # 超长
        {"message": 123},                      # 类型错
        {"message": "hi", "session_id": 123},  # session_id 类型错
    ])
    def test_chat_validation_errors(self, client, bad_payload):
        """校验错误都返回 422"""
        response = client.post("/api/chat", json=bad_payload)
        assert response.status_code == 422
        data = response.json()
        assert data["code"] == 422
        assert data["message"] == "请求参数校验失败"
        assert isinstance(data["details"], list)
