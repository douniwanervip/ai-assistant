"""认证测试"""
import os
import pytest
from fastapi.testclient import TestClient

from ai_assistant.api.app import app
from ai_assistant.api.deps import get_database, get_db_session, get_llm, get_memory


@pytest.fixture
def auth_client(test_db, fake_llm, monkeypatch):
    """需要真实认证的客户端"""
    # 设置 API_KEY
    monkeypatch.setenv("API_KEY", "test-secret-key")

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

    app.dependency_overrides[get_database] = override_get_database
    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_llm] = override_get_llm

    # 注意：不覆盖 verify_api_key！

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


class TestApiKey:
    def test_missing_key_returns_401(self, auth_client):
        response = auth_client.get("/api/sessions")
        assert response.status_code == 401
        data = response.json()
        assert "API Key" in data["message"]

    def test_wrong_key_returns_401(self, auth_client):
        response = auth_client.get(
            "/api/sessions",
            headers={"X-API-Key": "wrong-key"},
        )
        assert response.status_code == 401

    def test_correct_key_passes(self, auth_client):
        response = auth_client.get(
            "/api/sessions",
            headers={"X-API-Key": "test-secret-key"},
        )
        assert response.status_code == 200

    def test_health_no_auth_required(self, auth_client):
        """健康检查不需要认证"""
        response = auth_client.get("/health")
        assert response.status_code == 200

    def test_no_env_key_skips_auth(self, test_db, fake_llm, monkeypatch):
        """未配置 API_KEY 时跳过认证"""
        monkeypatch.delenv("API_KEY", raising=False)

        def override_get_database():
            return test_db
        app.dependency_overrides[get_database] = override_get_database

        with TestClient(app) as c:
            response = c.get("/api/sessions")
            assert response.status_code == 200

        app.dependency_overrides.clear()
