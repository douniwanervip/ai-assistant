"""SQLAlchemy 模型定义"""
import json
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column,
    relationship, selectinload,
)


class Base(DeclarativeBase):
    pass


class SessionModel(Base):
    """会话表"""
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="新对话")
    tags: Mapped[str] = mapped_column(Text,default="[]")
    user_profile: Mapped[str] = mapped_column(Text, default="{}")  # JSON 字符串
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )

    # 一对多
    messages: Mapped[list["MessageModel"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="MessageModel.seq",
    )

    __table_args__ = (
        Index("idx_sessions_updated", updated_at.desc()),
    )

    def get_user_profile(self) -> dict:
        return json.loads(self.user_profile or "{}")

    def set_user_profile(self, data: dict):
        self.user_profile = json.dumps(data, ensure_ascii=False)


class MessageModel(Base):
    """消息表"""
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    seq: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    session: Mapped["SessionModel"] = relationship(back_populates="messages")

    __table_args__ = (
        Index("idx_messages_session", "session_id", "seq", unique=True),
    )
