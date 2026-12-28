"""API 请求/响应模型"""
from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]
T = TypeVar("T")


class PageResponse(BaseModel,Generic[T]):
    items: list[T]
    total: int
    skip: int
    limit: int



class MessageSchema(BaseModel):
    role: Role
    content: str = Field(min_length=1, max_length=10000)


class ChatRequest(BaseModel):
    """对话请求"""
    message: str = Field(min_length=1, max_length=10000, description="用户消息")
    session_id: str | None = Field(default=None, description="会话 ID，不传则创建新会话")


class ChatResponse(BaseModel):
    """对话响应"""
    session_id: str
    reply: str
    message_count: int


class SessionInfo(BaseModel):
    """会话信息"""
    id: str
    title: str
    updated_at: datetime
    message_count: int


class MessageInfo(BaseModel):
    """消息信息"""
    role: Role
    content: str
    timestamp: datetime


class SessionDetail(BaseModel):
    """会话详情"""
    id: str
    title: str
    messages: list[MessageInfo]
    created_at: datetime
    updated_at: datetime


class SessionListResponse(BaseModel):
    """会话列表响应"""
    sessions: list[SessionInfo]
    total: int
