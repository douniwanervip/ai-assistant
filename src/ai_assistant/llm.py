"""LLM 客户端 - Mock 版本"""
import asyncio
import time
import random
from typing import AsyncIterator

from .observability.metrics import LLM_CALLS, LLM_TOKENS, LLM_LATENCY
from .observability.logging import get_struct_logger


logger = get_struct_logger(__name__)


class LLMError(Exception):
    """LLM 调用失败"""
    pass


class MockLLMClient:
    """
    模拟的 LLM 客户端

    真实实现（Day 46 会替换）应该长得像：
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=...)
        response = await client.chat.completions.create(...)
    """

    def __init__(
        self,
        model: str = "mock-gpt",
        delay: float = 0.5,
        failure_rate: float = 0.05,
    ):
        self.model = model
        self.delay = delay
        self.failure_rate = failure_rate

    async def chat(self, messages: list[dict]) -> str:
        """
        调用模型，返回完整回复

        Args:
            messages: [{"role": "user", "content": "..."}, ...]

        Returns:
            模型回复的文本
        """
        start = time.time()
        logger.info(
            "调用 LLM",
            model=self.model,
            message_count = len(messages),
        )

        try:

            # 模拟网络延迟
            await asyncio.sleep(self.delay)

            # 模拟随机失败（测试错误处理）
            if random.random() < self.failure_rate:
                raise LLMError("模拟网络错误")
            
            reply = self._generate_reply(
                next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
            )

            elapsed = time.time() - start

            # 记录指标
            LLM_CALLS.labels(model=self.model, status="success").inc()
            LLM_LATENCY.labels(model=self.model).observe(elapsed)

            # 模拟 token 消耗
            prompt_tokens = sum(len(m["content"]) for m in messages) // 4
            completion_tokens = len(reply) // 4
            LLM_TOKENS.labels(model=self.model, type="prompt").inc(prompt_tokens)
            LLM_TOKENS.labels(model=self.model, type="completion").inc(completion_tokens)

            logger.info(
                "LLM 返回",
                model=self.model,
                latency_ms=round(elapsed * 1000, 2),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )

            return reply
        
        except Exception as e:
            LLM_CALLS.labels(model=self.model, status="error").inc()
            logger.exception("LLM 调用失败", model=self.model, error=str(e))
            raise

    async def stream_chat(self, messages: list[dict]) -> AsyncIterator[str]:
        """流式返回（一个字一个字地吐）"""
        full_reply = await self.chat(messages)

        for char in full_reply:
            yield char
            await asyncio.sleep(0.02)   # 模拟打字机效果

    def _generate_reply(self, prompt: str) -> str:
        """根据 prompt 生成回复（假的，但看起来像真的）"""
        prompt = prompt.strip()

        if not prompt:
            return "你好像没有输入内容，请再试一次。"

        # 简单规则，模拟不同风格的回复
        if "你好" in prompt or "hi" in prompt.lower() or "hello" in prompt.lower():
            return "你好！我是一个模拟的 AI 助手。虽然我暂时不会真正思考，但你可以拿我测试整个对话流程。"

        if prompt.endswith("?") or prompt.endswith("？"):
            return (
                f"这是个好问题！你问的是「{prompt}」。"
                f"等 Day 46 我接入真正的大模型后，就能给你像样的答案了。"
            )

        if "python" in prompt.lower():
            return (
                "Python 是一门非常适合 AI 开发的语言。"
                "它的语法简洁、生态丰富，特别是类型注解和 Pydantic 这些特性，"
                "让数据处理和 API 开发都特别舒服。"
            )

        return (
            f"我收到了你的消息：\n「{prompt}」\n\n"
            f"（当前是 Mock 模式，回复是预设的。接入真模型后就不一样了。）"
        )
