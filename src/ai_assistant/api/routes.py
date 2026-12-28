"""API 路由"""
from cachetools import TTLCache
from fastapi import APIRouter, Depends, Query

from ..llm import LLMError as LLMException
from ..models import Session as SessionModel
from ..observability.logging import get_struct_logger
from ..observability.metrics import SESSION_OPERATIONS
from ..storage_orm import SessionStorageORM
from .auth import optional_auth
from .deps import get_llm, get_memory, get_storage
from .exceptions import LLMError, NotFoundError
from .middleware import _stats
from .schemas import (
    ChatRequest,
    ChatResponse,
    MessageInfo,
    PageResponse,
    SessionDetail,
    SessionInfo,
)

logger = get_struct_logger(__name__)
router = APIRouter(prefix="/api", tags=["assistant"], dependencies=[Depends(optional_auth)])



# 模块级缓存
_sessions_cache = TTLCache(maxsize=10, ttl=30) # 30 秒过期



@router.get("/health")
def health():
    """健康检查（不需要认证） """
    return {"status": "ok"}


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    storage: SessionStorageORM = Depends(get_storage),
    llm = Depends(get_llm),
    memory = Depends(get_memory),
):
    
    logger.info("收到聊天请求", message_length=len(req.message))
    
    """发送一条消息"""
    # 加载或创建会话
    if req.session_id:
        session = storage.load(req.session_id)
        if not session:
            raise NotFoundError(f"会话不存在: {req.session_id}")
        SESSION_OPERATIONS.labels(operation="load").inc()
    else:
        import uuid
        session = SessionModel(session_id=uuid.uuid4().hex[:8])
        SESSION_OPERATIONS.labels(operation="create").inc()

    session.add_message("user", req.message)

    context = memory.get_context(session.messages)
    logger.debug(
        "Memory 裁剪",
        total_messages=len(session.messages),
        context_messages=len(context),
    )
    messages = [{"role": "system", "content": "你是一个友好的 AI 助手"}]
    messages.extend(m.to_llm_format() for m in context)

    try:
        reply = await llm.chat(messages)
    except LLMException as e:
        raise LLMError(f"模型调用失败: {e}")

    session.add_message("assistant", reply)
    storage.save(session)

    logger.info(
        "聊天完成",
        session_id=session.session_id,
        message_count=session.message_count,
    )

    # 写操作后失效缓存
    _sessions_cache.pop("all",None)

    return ChatResponse(
        session_id=session.session_id,
        reply=reply,
        message_count=session.message_count,
    )


@router.get("/sessions", response_model=PageResponse[SessionInfo])
def list_sessions(
    skip: int = Query(0,ge=0),
    limit: int = Query(20,ge=1,le=100),
    storage = Depends(get_storage)
):
    #1.查缓存
    cached = _sessions_cache.get("all")
    if cached is not None:
        return cached

    #2. 查询数据库
    # sessions = storage.list_sessions()
    # result = SessionListResponse(
    #     sessions=[SessionInfo(**s) for s in sessions],
    #     total=len(sessions),
    # )
    #内存分页(数据量小)
    items,total = storage.list_sessions_paginated(skip,limit)
    # paginated = sessions[skip:skip + limit]
    # #3.写缓存
    # _sessions_cache["all"] = result
    return PageResponse(
        items = [
            SessionInfo(
                id=item["id"],
                title=item.get("title"),
                message_count=item.get("message_count", item.get("count", 0)),
                created_at=item.get("created_at"),
                updated_at=item.get("updated_at"),
                    )
                    for item in items
        ],
        total = total,
        skip = skip,
        limit = limit,
    )


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str, storage: SessionStorageORM = Depends(get_storage)):
    session = storage.load(session_id)
    if not session:
        raise NotFoundError(f"会话不存在: {session_id}")

    return SessionDetail(
        id=session.session_id,
        title=session.title,
        messages=[
            MessageInfo(role=m.role, content=m.content, timestamp=m.timestamp)
            for m in session.messages
        ],
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, storage: SessionStorageORM = Depends(get_storage)):
    if not storage.delete(session_id):
        raise NotFoundError(f"会话不存在: {session_id}")


@router.get("/search")
def search_sessions(
    q: str,
    limit: int = 20,
    storage: SessionStorageORM = Depends(get_storage),
):
    results = storage.search(q, limit=limit)
    return {"keyword": q, "results": results, "count": len(results)}


# ============ 健康检查（单独 router，不需认证）============

health_router = APIRouter(tags=["health"])


@health_router.get("/health")
def health_root():
    """健康检查（无认证）"""
    return {"status": "ok"}


@router.get("/_stats")
def get_stats():
    """性能统计（仅开发用）"""
    return {
        path: {
            "count": s["count"],
            "avg_ms": round(s["total"] / s["count"] * 1000, 2) if s["count"] else 0,
            "max_ms": round(s["max"] * 1000, 2),
        }
        for path, s in _stats.items()
    }


