"""健康检查测试"""


class TestHealth:
    def test_health_returns_ok(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_health_has_request_id(self, client):
        response = client.get("/api/health")
        # 中间件加的
        assert "x-request-id" in response.headers

    def test_health_has_process_time(self, client):
        response = client.get("/api/health")
        assert "x-process-time" in response.headers
        assert float(response.headers["x-process-time"]) >= 0
