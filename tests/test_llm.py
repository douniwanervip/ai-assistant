"""测试 LLM 客户端"""
import pytest
from unittest.mock import AsyncMock,patch
from ai_assistant.llm import MockLLMClient,LLMError


class TestMockLLMClient:
    """测试 Mock LLM 客户端"""

    async def test_chat_returns_string(self):
        client = MockLLMClient(delay=0, failure_rate=0)
        result = await client.chat([
            {"role":"user","content":"你好"},
        ])
        assert isinstance(result,str)
        assert len(result) > 0

    async def test_chat_with_empty_prompt(self):
        client = MockLLMClient(delay=0, failure_rate=0)
        result = await client.chat([
            {"role":"user","content":""},
        ])
        assert "没有输入" in result or len(result) > 0

    async def test_stream_chat_yields_chunks(self):
        client = MockLLMClient(delay=0, failure_rate=0)
        chunks = []
        async for chunk in client.stream_chat([
            {"role": "user", "content": "你好"},
        ]):
            chunks.append(chunk)

        # 应该有多块
        assert len(chunks) > 0
        # 拼起来应该是完整回复
        full = "".join(chunks)
        assert len(full) > 0


class TestRetryOnLLMError:
    """测试 LLM 失败重试"""

    @pytest.mark.asyncio
    async def test_retry_on_connection_error(self):
        """模拟前 2 次失败，第 3 次成功"""
        call_count = 0

        async def flaky_call(*args,**kwargs):
            nonlocal call_count
            call_count +=1
            if call_count < 3:
                raise LLMError("模拟失败")

            return "成功"

        fake_client = AsyncMock()
        fake_client.chat.side_effect = flaky_call

        # 加个简单的重试
        async def with_retry(client,messages,max_attempts=3):
            for i in range(max_attempts):
                try:
                    return await client.chat(messages)
                except LLMError:
                    if i == max_attempts -1:
                        raise

        result = await with_retry(fake_client,[])
        assert result == "成功"
        assert call_count == 3
