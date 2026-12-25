"""测试记忆系统"""
import pytest
from ai_assistant.memory import (
    MemoryManager,
    Summary,
    estimate_tokens,
    estimate_message_tokens,
    estimate_messages_tokens,
)
from ai_assistant.models import Message


# ============ Token 估算 ============

class TestTokenEstimation:
    """测试 token 估算"""

    def test_empty_string(self):
        assert estimate_tokens("") == 0

    def test_english(self):
        # "hello world" = 11 字符，约 2-3 tokens
        result = estimate_tokens("hello world")
        assert 2 <= result <= 5

    def test_chinese(self):
        # "你好世界" = 4 个汉字
        result = estimate_tokens("你好世界")
        assert result == 4

    def test_mixed(self):
        # "hello 你好" = 5 英文 + 1 空格 + 2 中文
        result = estimate_tokens("hello 你好")
        # 5+1=6 英文，约 1 token；中文 2 个 token
        assert 2 <= result <= 5

    def test_message_has_overhead(self):
        """消息比纯文本多几个 token（role 等格式开销）"""
        msg = Message(role="user", content="hi")
        text_tokens = estimate_tokens("hi")
        msg_tokens = estimate_message_tokens(msg)
        assert msg_tokens > text_tokens

    def test_messages_sum(self):
        msgs = [
            Message(role="user", content="你好"),
            Message(role="assistant", content="你好呀"),
        ]
        total = estimate_messages_tokens(msgs)
        assert total > 0


# ============ MemoryManager ============

class TestMemoryManagerInit:
    """测试初始化"""

    def test_default_budget(self):
        m = MemoryManager(
            max_context_tokens=8000,
            reserve_for_output=1000,
            reserve_for_system=500,
        )
        # 预算 = 8000 - 1000 - 500 = 6500
        assert m.budget == 6500

    def test_custom_values(self):
        m = MemoryManager(
            max_context_tokens=4000,
            reserve_for_output=500,
            reserve_for_system=100,
            recent_window=5,
            summary_threshold=10,
        )
        assert m.budget == 3400
        assert m.recent_window == 5
        assert m.summary_threshold == 10


class TestGetContext:
    """测试上下文组装"""

    def test_empty_messages(self):
        m = MemoryManager()
        result = m.get_context([])
        assert result == []

    def test_few_messages_all_returned(self):
        """消息少时，全部返回"""
        m = MemoryManager(recent_window=10)
        msgs = [Message(role="user", content=f"msg {i}") for i in range(5)]
        result = m.get_context(msgs)
        assert len(result) == 5

    def test_many_messages_windowed(self):
        """消息多时，只返回最近 N 条"""
        m = MemoryManager(recent_window=5)
        msgs = [Message(role="user", content=f"msg {i}") for i in range(20)]
        result = m.get_context(msgs)
        # 应该有 5 条（无摘要）
        assert len(result) == 5
        # 最后一条应该是 msg 19
        assert result[-1].content == "msg 19"
        # 第一条应该是 msg 15
        assert result[0].content == "msg 15"

    def test_with_summary(self):
        """有摘要时，摘要消息会加在前面"""
        m = MemoryManager(recent_window=3)

        # 手动加一段摘要
        m.summaries.append(Summary(
            content="早期聊了 Python 和 Agent",
            covers_from=0,
            covers_to=10,
        ))

        msgs = [Message(role="user", content=f"msg {i}") for i in range(15)]
        result = m.get_context(msgs)

        # 第一条应该是摘要消息（role="system"）
        assert result[0].role == "system"
        assert "Python" in result[0].content
        # 后面应该是最近的 3 条
        assert len(result) == 4

    def test_budget_respected(self):
        """组装出的上下文不应超过预算"""
        # 故意给很小的预算
        m = MemoryManager(
            max_context_tokens=500,
            reserve_for_output=100,
            reserve_for_system=50,
            recent_window=100,   # 很大，让所有消息都想进来
        )

        # 造一堆大消息
        msgs = [
            Message(role="user", content="这是一条很长的消息 " * 50)
            for _ in range(20)
        ]

        result = m.get_context(msgs)
        tokens = estimate_messages_tokens(result)
        assert tokens <= m.budget, f"超出预算: {tokens} > {m.budget}"


class TestShouldSummarize:
    """测试摘要触发条件"""

    def test_below_threshold(self):
        m = MemoryManager(summary_threshold=20)
        msgs = [Message(role="user", content="x") for _ in range(10)]
        assert m.should_summarize(msgs) is False

    def test_above_threshold(self):
        m = MemoryManager(summary_threshold=20)
        msgs = [Message(role="user", content="x") for _ in range(25)]
        assert m.should_summarize(msgs) is True

    def test_exactly_threshold(self):
        m = MemoryManager(summary_threshold=20)
        msgs = [Message(role="user", content="x") for _ in range(20)]
        # 阈值是 20，等于 20 不触发
        assert m.should_summarize(msgs) is False


class TestSummarize:
    """测试摘要生成"""

    def test_summarize_returns_summary(self):
        m = MemoryManager()
        msgs = [
            Message(role="user", content="你好"),
            Message(role="assistant", content="你好呀"),
            Message(role="user", content="Python 是什么"),
        ]
        summary = m.summarize(msgs, 0, 3)

        assert summary is not None
        assert summary.covers_from == 0
        assert summary.covers_to == 3
        assert summary.token_count > 0
        assert len(m.summaries) == 1

    def test_summarize_empty_range(self):
        m = MemoryManager()
        msgs = [Message(role="user", content="hi")]
        summary = m.summarize(msgs, 0, 0)
        assert summary is None
        assert len(m.summaries) == 0

    def test_summarize_appends(self):
        """多次摘要会累积"""
        m = MemoryManager()
        msgs = [Message(role="user", content=f"msg {i}") for i in range(20)]

        m.summarize(msgs, 0, 5)
        m.summarize(msgs, 5, 10)

        assert len(m.summaries) == 2
        assert m.summaries[0].covers_from == 0
        assert m.summaries[1].covers_from == 5


# ============ 集成测试 ============

@pytest.mark.integration
class TestMemoryManagerIntegration:
    """集成测试：模拟真实使用场景"""

    def test_long_conversation_flow(self):
        """模拟一段长对话：消息不断累积，记忆逐步压缩"""
        m = MemoryManager(
            max_context_tokens=2000,
            reserve_for_output=200,
            reserve_for_system=100,
            recent_window=5,
            summary_threshold=15,
        )

        msgs = []
        for i in range(30):
            msgs.append(Message(role="user", content=f"用户消息 {i}"))
            msgs.append(Message(role="assistant", content=f"助手回复 {i}"))

            # 每 10 条消息检查一次
            if len(msgs) % 10 == 0 and m.should_summarize(msgs):
                last_summarized = (
                    m.summaries[-1].covers_to if m.summaries else 0
                )
                summarize_until = len(msgs) - m.recent_window
                if summarize_until > last_summarized:
                    m.summarize(msgs, last_summarized, summarize_until)

        # 最终应该有摘要
        assert len(m.summaries) > 0

        # 取上下文，应该在预算内
        context = m.get_context(msgs)
        tokens = estimate_messages_tokens(context)
        assert tokens <= m.budget

    def test_summary_reduces_tokens(self):
        """摘要能显著减少 token"""
        m = MemoryManager(recent_window=3)

        # 100 条消息
        msgs = [
            Message(role="user", content=f"这是一条消息内容 {i} " * 5)
            for i in range(100)
        ]

        tokens_without = estimate_messages_tokens(msgs)

        # 生成摘要
        m.summarize(msgs, 0, 97)   # 压缩前 97 条

        context = m.get_context(msgs)
        tokens_with = estimate_messages_tokens(context)

        # 应该显著减少
        assert tokens_with < tokens_without * 0.1, (
            f"摘要后 token 没减少多少：{tokens_with} vs {tokens_without}"
        )
