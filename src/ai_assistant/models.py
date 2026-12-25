"""数据模型"""
from pydantic import BaseModel, Field
from typing import Literal
from datetime import datetime


Role = Literal["system", "user", "assistant"]


class Message(BaseModel):
    """一条对话消息"""
    role: Role
    content: str = Field(min_length=1)
    timestamp: datetime = Field(default_factory=datetime.now)

    def to_llm_format(self) -> dict:
        """转成 LLM API 需要的格式（不含 timestamp）"""
        return {"role": self.role, "content": self.content}


class Session(BaseModel):
    """一次会话"""
    session_id: str
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    messages: list[Message] = Field(default_factory=list)
    title: str = "新对话"

    user_profile:dict[str,str] = Field(default_factory=dict)
    summary_count: int = 0

    def add_message(self, role: Role, content: str) -> Message:
        msg = Message(role=role, content=content)
        self.messages.append(msg)
        self.updated_at = datetime.now()

        # 自动生成标题（取第一条用户消息）
        if self.title == "新对话" and role == "user":
            self.title = content[:20] + ("..." if len(content) > 20 else "")

        return msg

    @property
    def message_count(self) -> int:
        return len(self.messages)

    def to_llm_messages(self) -> list[dict]:
        """转成 LLM API 的 messages 数组"""
        return [m.to_llm_format() for m in self.messages]
