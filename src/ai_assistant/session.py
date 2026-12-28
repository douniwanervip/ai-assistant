"""应用主逻辑（v2：带记忆）"""
import asyncio
import uuid

from .commands import CommandHandler
from .config import config

# from .db import Database
# from .storage_db import SessionStorageDB
from .db_orm import DatabaseORM
from .llm import LLMError, MockLLMClient
from .logger import get_logger
from .memory import MemoryManager, UserProfile, estimate_messages_tokens
from .models import Session
from .storage_orm import SessionStorageORM
from .ui import (
    print_assistant,
    print_banner,
    print_error,
    print_info,
    print_streaming_chunk,
    print_streaming_end,
    print_streaming_start,
    print_user,
    read_input,
)

logger = get_logger(__name__)


SYSTEM_PROMPT = """你是一个友好的 AI 助手，回答简洁清晰。
如果知道用户的偏好，请按照偏好回答。"""


class AIAssistant:
    """AI 助手应用（带记忆）"""

    def __init__(self, use_stream: bool = True):
        # self.storage = SessionStorage()
        self.db = DatabaseORM(config.DATA_DIR / "assistant.db")
        # self.db.init_schema()
        self.storage = SessionStorageORM(self.db)

        self.llm = MockLLMClient()
        self.commands = CommandHandler(self)
        self.use_stream = use_stream
        self.memory = MemoryManager(
            max_context_tokens=8000,
            recent_window=10,
            summary_threshold=20,
        )
        self.profile = UserProfile()

        self.session: Session = None
        self.create_new_session()

    def close(self):
        """清理资源"""
        self.save_session()
        self.db.close()
        
    def create_new_session(self):
        session_id = uuid.uuid4().hex[:8]
        self.session = Session(session_id=session_id)
        self.memory = MemoryManager()
        self.profile = UserProfile()
        logger.info(f"创建新会话: {session_id}")

    def save_session(self):
        if self.session.message_count > 0:
            # 把用户画像和摘要数量写进 session
            self.session.user_profile = self.profile.to_dict()
            self.session.summary_count = len(self.memory.summaries)
            self.storage.save(self.session)

    # ========== 记忆维护 ==========

    def _maintain_memory(self):
        """
        维护记忆：消息过多时，把最旧的一批压缩成摘要

        规则：
            保留最近 N 条完整消息，更早的压缩成摘要
        """
        messages = self.session.messages
        if len(messages) <= self.memory.summary_threshold:
            return

        # 要压缩的范围：从"还没被摘要过的开头"到"保留窗口之外"
        already_summarized_until = (
            self.memory.summaries[-1].covers_to
            if self.memory.summaries
            else 0
        )
        # 保留最近 recent_window 条，其余都压缩
        summarize_until = len(messages) - self.memory.recent_window

        if summarize_until <= already_summarized_until:
            return

        self.memory.summarize(
            messages,
            start_idx=already_summarized_until,
            end_idx=summarize_until,
        )
        logger.info(
            f"记忆维护完成: {already_summarized_until} -> {summarize_until}"
        )

    # ========== 主循环 ==========

    async def run(self):
        """异步主循环（优化：整个程序一个事件循环）"""
        print_banner("AI 助手 v2（带记忆）")
        print_info(f"会话 ID: {self.session.session_id}")

        while True:
            try:
                line = await asyncio.to_thread(read_input)
            except KeyboardInterrupt:
                print_info("\n收到中断信号，退出...")
                break

            if not line.strip():
                continue

            result = self.commands.handle(line)
            if result.handled:
                if result.should_exit:
                    break
                continue

            await self.process_message(line)

        self.save_session()
        logger.info("程序退出")

    # ========== 消息处理 ==========

    async def process_message(self, user_input: str):
        """处理一条用户消息"""
        print_user(user_input)
        self.session.add_message("user", user_input)

        try:
            await self._call_llm()
        except LLMError as e:
            logger.error(f"LLM 调用失败: {e}")
            print_error(f"模型调用失败: {e}")
            return
        except Exception as e:
            logger.exception("未预期的错误")
            print_error(f"未知错误: {e}")
            return

        # 记忆维护 + 保存
        self._maintain_memory()
        self.save_session()

    async def _call_llm(self):
        """调用 LLM"""
        # 1. 组装 system prompt（含用户画像）
        full_system = SYSTEM_PROMPT
        profile_prompt = self.profile.to_prompt()
        if profile_prompt:
            full_system += f"\n\n{profile_prompt}"

        # 2. 用记忆管理器取上下文
        context_messages = self.memory.get_context(
            self.session.messages,
            system_prompt=full_system,
        )

        # 3. 转成 LLM 格式
        messages = [{"role": "system", "content": full_system}]
        messages.extend(m.to_llm_format() for m in context_messages)

        # 4. 打日志方便调试
        tokens = estimate_messages_tokens(context_messages)
        logger.info(
            f"上下文: {len(context_messages)} 条消息, "
            f"~{tokens} tokens, "
            f"摘要 {len(self.memory.summaries)} 段"
        )

        # 5. 流式或阻塞
        if self.use_stream:
            await self._stream_impl(messages)
        else:
            reply = await self.llm.chat(messages)
            self.session.add_message("assistant", reply)
            print_assistant(reply)

    async def _stream_impl(self, messages):
        """流式处理"""
        print_streaming_start()
        chunks = []
        async for chunk in self.llm.stream_chat(messages):
            print_streaming_chunk(chunk)
            chunks.append(chunk)
        print_streaming_end()

        full_reply = "".join(chunks)
        self.session.add_message("assistant", full_reply)
