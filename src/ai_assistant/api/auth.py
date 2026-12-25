"""认证"""
import os
import secrets
from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    """校验 API Key"""
    # 从环境变量读（开发环境可以没有，跳过校验）
    expected = os.getenv("API_KEY")

    if not expected:
        raise HTTPException(503, "服务器未配置 API Key")

    if not api_key:
        raise HTTPException(401, "缺少 API Key")

    if not secrets.compare_digest(api_key, expected):
        raise HTTPException(401, "API Key 无效")

    return api_key


# 可选认证：配置了才校验
def optional_auth(api_key: str = Security(api_key_header)) -> str | None:
    expected = os.getenv("API_KEY")
    if not expected:
        return None
    if not api_key or not secrets.compare_digest(api_key, expected):
        raise HTTPException(401, "API Key 无效")
    return api_key
