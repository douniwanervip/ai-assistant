"""记忆系统"""
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime
from .orm_models import MessageModel
from .logger import get_logger

logger = get_logger(__name__)

SUMMARY_MAX_LINES       = 5    # 最多保留几条消息的摘要
SUMMARY_MAX_LINE_CHARS  = 30   # 每条截断长度
SUMMARY_MAX_TOTAL_CHARS = 220  # 摘要正文硬上限

# ============ Token 估算 ============

def estimate_tokens(text: str) -> int:
    """
    粗略估算 token 数

    规则：
        - 中文字符：1 字 ≈ 1 token
        - 英文字符：4 字符 ≈ 1 token
        - 标点符号：算 1 个字符

    不精确，但够用。精确计算需要 tiktoken。
    """
    if not text:
        return 0

    chinese = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    others = len(text) - chinese
    return chinese + ((others + 3) // 4 if others else 0)  #chinese + max(1, others // 4)


def estimate_message_tokens(msg: MessageModel) -> int:
    """估算单条消息的 token（含 role 的开销）"""
    # 每条消息有 ~4 个 token 的格式开销（role + 分隔符）
    return estimate_tokens(msg.content) + 4


def estimate_messages_tokens(messages: list[MessageModel]) -> int:
    """估算一组消息的总 token"""
    return sum(estimate_message_tokens(m) for m in messages)


# ============ 摘要 ============

@dataclass
class Summary:
    """一段摘要"""
    content: str
    covers_from: int      # 从第几条消息开始
    covers_to: int        # 到第几条消息
    created_at: datetime = field(default_factory=datetime.now)
    token_count: int = 0

    def __post_init__(self):
        self.token_count = estimate_tokens(self.content)


# ============ 记忆管理器 ============

class MemoryManager:
    """
    记忆管理器

    策略：
        1. 保留最近 N 条消息（短期记忆）
        2. 更早的消息压缩成摘要（长期记忆）
        3. 总 token 控制在预算内
    """

    def __init__(
        self,
        max_context_tokens: int = 8000,
        reserve_for_output: int = 1000,
        reserve_for_system: int = 500,
        recent_window: int = 10,           # 最近保留几条完整消息
        summary_threshold: int = 20,       # 消息数超过多少就开始压缩
    ):
        self.max_context_tokens = max_context_tokens
        self.budget = max_context_tokens - reserve_for_output - reserve_for_system
        self.recent_window = recent_window
        self.summary_threshold = summary_threshold

        self.summaries: list[Summary] = []     # 历史摘要

    @property
    def total_summary_tokens(self) -> int:
        return sum(s.token_count for s in self.summaries)

    def get_context(
    self,
    all_messages: list[MessageModel],
    system_prompt: str = "",
) -> list[MessageModel]:
        """
        根据预算，返回合适的上下文消息列表

        返回顺序：[摘要消息, ...最近N条消息]
        """
        if not all_messages:
            return []

        remaining = self.budget - estimate_tokens(system_prompt)
        if remaining <= 0:
            return []

        # 1. 取最近 N 条，同时受 budget 约束（从新到旧挑）
        candidates = (
            all_messages[-self.recent_window:] if self.recent_window > 0 else []
        )
        recent: list[MessageModel] = []
        for msg in reversed(candidates):
            tok = estimate_message_tokens(msg)
            if tok > remaining:
                break
            recent.insert(0, msg)   # 维持原有时间顺序
            remaining -= tok

        # 2. 剩余预算给摘要（从新到旧挑，保持最新摘要优先）
        selected: list[Summary] = []
        for s in reversed(self.summaries):
            if s.token_count > remaining:
                break
            selected.insert(0, s)
            remaining -= s.token_count

        # 3. 拼装
        context: list[MessageModel] = []
        if selected:
            summary_text = "\n\n".join(
                f"[早期对话摘要 {i+1}]\n{s.content}"
                for i, s in enumerate(selected)
            )
            context.append(MessageModel(
                role="system",
                content=f"以下是之前的对话摘要，供参考：\n\n{summary_text}",
            ))
        context.extend(recent)
        return context

    def should_summarize(self, all_messages: list[MessageModel]) -> bool:
        """是否需要生成新摘要"""
        # 消息数超过阈值，且未压缩的消息超过窗口大小
        return len(all_messages) > self.summary_threshold
    # 模块级常量（也可提升为 MemoryManager 的类属性/构造函数参数）

    def summarize(
        self,
        messages: list[MessageModel],
        start_idx: int,
        end_idx: int,
    ) -> Summary | None:
        chunk = messages[start_idx:end_idx]
        if not chunk:
            return None

        # 1. 消息太多时采样：保留首尾若干条，中间省略
        if len(chunk) > SUMMARY_MAX_LINES:
            head_n = SUMMARY_MAX_LINES // 2
            tail_n = SUMMARY_MAX_LINES - head_n
            sampled = list(chunk[:head_n]) + list(chunk[-tail_n:])
            omitted = len(chunk) - len(sampled)
        else:
            sampled = list(chunk)
            omitted = 0

        # 2. 逐条截断 + 总字符硬上限
        lines: list[str] = []
        total_chars = 0
        for m in sampled:
            role_zh = {"user": "用户", "assistant": "助手", "system": "系统"}.get(m.role, m.role)
            content = m.content.replace("\n", " ")
            if len(content) > SUMMARY_MAX_LINE_CHARS:
                content = content[:SUMMARY_MAX_LINE_CHARS] + "…"
            line = f"- {role_zh}: {content}"
            if total_chars + len(line) > SUMMARY_MAX_TOTAL_CHARS:
                break
            lines.append(line)
            total_chars += len(line) + 1  # +1 是换行

        if omitted:
            lines.append(f"- …（中间省略 {omitted} 条）")

        summary_text = (
            f"【对话片段 {start_idx}-{end_idx}，共 {len(chunk)} 条】\n"
            + "\n".join(lines)
        )

        summary = Summary(
            content=summary_text,
            covers_from=start_idx,
            covers_to=end_idx,
        )
        self.summaries.append(summary)
        logger.info(
            f"生成摘要，覆盖消息 {start_idx}-{end_idx}，"
            f"{len(chunk)} 条 → {summary.token_count} tokens"
        )
        return summary

    def get_summary_info(self) -> str:
        """返回摘要统计信息"""
        if not self.summaries:
            return "无摘要"
        return (
            f"{len(self.summaries)} 段摘要，"
            f"共 {self.total_summary_tokens} tokens"
        )


# ============ 用户画像 ============

class UserProfile:
    """
    用户画像（简单的 KV 存储）

    用于记录用户的长期偏好，比如：
        - name: "张三"
        - preferred_language: "中文"
        - detail_level: "简洁"
    """

    def __init__(self):
        self.data: dict[str, str] = {}

    def set(self, key: str, value: str):
        self.data[key] = value
        logger.info(f"用户画像更新: {key} = {value}")

    def get(self, key: str, default: str = None) -> Optional[str]:
        return self.data.get(key, default)

    def remove(self, key: str):
        self.data.pop(key, None)

    def to_prompt(self) -> str:
        """转成 system prompt 的一部分"""
        if not self.data:
            return ""

        lines = ["你了解用户的以下信息："]
        for k, v in self.data.items():
            lines.append(f"- {k}: {v}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return dict(self.data)

    @classmethod
    def from_dict(cls, data: dict) -> "UserProfile":
        p = cls()
        p.data = dict(data)
        return p

    def __len__(self) -> int:
        return len(self.data)

    def __contains__(self, key: str) -> bool:
        return key in self.data
