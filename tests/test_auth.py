"""测试 API Key 认证"""
import pytest
from fastapi import HTTPException

from ai_assistant.api.auth import verify_api_key


@pytest.mark.asyncio
async def test_verify_api_key_fails_when_server_key_is_not_configured(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)

    with pytest.raises(HTTPException) as exc_info:
        await verify_api_key(None)

    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_verify_api_key_rejects_missing_or_invalid_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "expected-secret")

    for api_key in (None, "wrong-secret"):
        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(api_key)

        assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_verify_api_key_accepts_matching_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "expected-secret")

    assert await verify_api_key("expected-secret") == "expected-secret"
