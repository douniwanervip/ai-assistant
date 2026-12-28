"""SQLAlchemy 版存储"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .logger import get_logger
from .models import Message
from .models import Session as SessionDTO
from .orm_models import MessageModel, SessionModel

logger = get_logger(__name__)


class SessionStorageORM:
    """会话存储 - 复用请求级 Session"""

    def __init__(self, session:Session):
        self.session = session

    def save(self, session_dto: SessionDTO) -> None:
        """保存会话（不 commit，由上层控制）"""
        orm_session = self.session.get(SessionModel, session_dto.session_id)

        if orm_session is None:
            orm_session = SessionModel(
                id=session_dto.session_id,
                title=session_dto.title,
                created_at=session_dto.created_at,
                updated_at=session_dto.updated_at,
            )
            orm_session.set_user_profile(session_dto.user_profile)
            self.session.add(orm_session)
        else:
            orm_session.title = session_dto.title
            orm_session.updated_at = session_dto.updated_at
            orm_session.set_user_profile(session_dto.user_profile)
            orm_session.messages.clear()
            self.session.flush()

        for seq, msg in enumerate(session_dto.messages):
            orm_session.messages.append(MessageModel(
                seq=seq,
                role=msg.role,
                content=msg.content,
                timestamp=msg.timestamp,
            ))

        # 注意：不 commit！由 get_db_session 统一提交
        self.session.flush()

    def load(self, session_id: str) -> SessionDTO | None:
        from sqlalchemy.orm import selectinload

        stmt = (
            select(SessionModel)
            .where(SessionModel.id == session_id)
            .options(selectinload(SessionModel.messages))
        )
        orm_session = self.session.scalars(stmt).first()
        if not orm_session:
            return None
        return self._to_dto(orm_session)


    def list_sessions(self) -> list[dict]:
        """列出所有会话"""
        stmt = (
            select(
                SessionModel.id,
                SessionModel.title,
                SessionModel.updated_at,
                func.count(MessageModel.id).label("message_count"),
            )
            .outerjoin(MessageModel, MessageModel.session_id == SessionModel.id)
            .group_by(SessionModel.id)
            .order_by(SessionModel.updated_at.desc())
        )
        rows = self.session.execute(stmt).all()
        return [
            {
                "id": r.id,
                "title": r.title,
                "updated_at": r.updated_at.isoformat(),
                "message_count": r.message_count,
            }
            for r in rows
        ]

    def delete(self, session_id: str) -> bool:
        orm_session = self.session.get(SessionModel, session_id)
        if not orm_session:
            return False
        self.session.delete(orm_session)
        self.session.flush()
        logger.info(f"会话已删除: {session_id}")
        return True

    def search(self, keyword: str, limit: int = 20) -> list[dict]:
        role = {
            "用户": "user",
            "助手": "assistant",
            "系统": "system",
        }.get(keyword, keyword if keyword in {"user", "assistant", "system"} else None)
        conditions = [MessageModel.content.like(f"%{keyword}%")]
        if role is not None:
            conditions.append(MessageModel.role == role)

        stmt = (
            select(SessionModel.id, SessionModel.title, SessionModel.updated_at)
            .join(MessageModel, MessageModel.session_id == SessionModel.id)
            .where(MessageModel.content.like(f"%{keyword}%"))
            .distinct()
            .order_by(SessionModel.updated_at.desc())
            .limit(limit)
        )
        rows = self.session.execute(stmt).all()
        return [
            {
                "id": r.id,
                "title": r.title,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]

    @staticmethod
    def _to_dto(orm_session: SessionModel) -> SessionDTO:
        """ORM 模型 → Pydantic DTO"""
        return SessionDTO(
            session_id=orm_session.id,
            title=orm_session.title,
            user_profile=orm_session.get_user_profile(),
            created_at=orm_session.created_at,
            updated_at=orm_session.updated_at,
            messages=[
                Message(
                    role=m.role,
                    content=m.content,
                    timestamp=m.timestamp,
                )
                for m in orm_session.messages
            ],
        )

    def list_sessions_paginated(self,skip: int=0, limit:int = 20) -> tuple[list[dict],int]:
        """分页查询（返回 数据 + 总数）"""
        # 总数
        total_stmt = select(func.count(SessionModel.id))
        total = self.session.scalar(total_stmt)

        #数据
        stmt = (
            select(
                SessionModel.id,
                SessionModel.title,
                SessionModel.updated_at,
                func.count(MessageModel.id).label("message_count"),
            )
            .outerjoin(MessageModel,MessageModel.session_id == SessionModel.id)
            .group_by(SessionModel.id)
            .order_by(SessionModel.updated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        rows = self.session.execute(stmt).all()

        return [
            {
                "id": r.id,
                "title": r.title,
                "updated_at":r.updated_at.isoformat(),
                "count": r.message_count,
            }
            for r in rows
        ], total
