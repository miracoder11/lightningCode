"""
上下文压缩策略
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Callable


class CompressionStrategy(Enum):
    """压缩策略类型"""
    TRUNCATE = "truncate"       # 截断
    SUMMARIZE = "summarize"     # 摘要
    HYBRID = "hybrid"           # 混合


@dataclass
class CompressionResult:
    """压缩结果"""
    messages: list[dict]
    summary: str | None = None
    tokens_saved: int = 0
    strategy_used: CompressionStrategy = CompressionStrategy.TRUNCATE


class BaseCompressor(ABC):
    """压缩器基类"""

    @abstractmethod
    def compress(
        self,
        messages: list[dict],
        target_tokens: int,
    ) -> CompressionResult:
        """
        压缩消息列表

        Args:
            messages: 原始消息列表
            target_tokens: 目标 token 数

        Returns:
            压缩结果
        """
        pass


class TruncateCompressor(BaseCompressor):
    """
    截断压缩器

    简单地移除最早的消息
    """

    def __init__(self, keep_first: int = 1):
        """
        Args:
            keep_first: 保留前 N 条消息（通常是系统消息）
        """
        self.keep_first = keep_first

    def compress(
        self,
        messages: list[dict],
        target_tokens: int,
    ) -> CompressionResult:
        """截断压缩"""
        from .token_counter import TokenCounter

        counter = TokenCounter()
        current_tokens = counter.count_messages(messages)

        if current_tokens <= target_tokens:
            return CompressionResult(messages=messages)

        # 从前往后移除消息（跳过 keep_first 条）
        result = messages[:self.keep_first]
        remaining = messages[self.keep_first:]

        # 从后往前保留消息
        kept_tokens = counter.count_messages(result)

        for msg in reversed(remaining):
            msg_tokens = counter.count_messages([msg])
            if kept_tokens + msg_tokens <= target_tokens:
                result.append(msg)
                kept_tokens += msg_tokens
            else:
                break

        # 恢复顺序
        result = result[:self.keep_first] + result[self.keep_first:][::-1]

        return CompressionResult(
            messages=result,
            tokens_saved=current_tokens - counter.count_messages(result),
            strategy_used=CompressionStrategy.TRUNCATE
        )


class SummarizeCompressor(BaseCompressor):
    """
    摘要压缩器

    使用 LLM 生成历史消息的摘要
    """

    def __init__(
        self,
        summarize_func: Callable[[str], str],
        max_summary_tokens: int = 2000,
    ):
        """
        Args:
            summarize_func: 用于生成摘要的函数
            max_summary_tokens: 摘要最大 token 数
        """
        self.summarize_func = summarize_func
        self.max_summary_tokens = max_summary_tokens

    def compress(
        self,
        messages: list[dict],
        target_tokens: int,
    ) -> CompressionResult:
        """摘要压缩"""
        from .token_counter import TokenCounter

        counter = TokenCounter()
        current_tokens = counter.count_messages(messages)

        if current_tokens <= target_tokens:
            return CompressionResult(messages=messages)

        # 将消息转换为文本
        text = self._messages_to_text(messages)

        # 生成摘要
        summary = self.summarize_func(text)

        # 创建摘要消息
        summary_msg = {
            "role": "system",
            "content": f"[Previous Context Summary]\n{summary}"
        }

        return CompressionResult(
            messages=[summary_msg],
            summary=summary,
            tokens_saved=current_tokens - counter.count_messages([summary_msg]),
            strategy_used=CompressionStrategy.SUMMARIZE
        )

    def _messages_to_text(self, messages: list[dict]) -> str:
        """将消息列表转换为文本"""
        lines = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if isinstance(content, list):
                content = " ".join(
                    str(p) if isinstance(p, str) else str(p.get("text", p.get("content", "")))
                    for p in content
                )
            lines.append(f"[{role.upper()}]: {content[:500]}")
        return "\n".join(lines)


class HybridCompressor(BaseCompressor):
    """
    混合压缩器

    结合截断和摘要策略：
    1. 对工具调用密集的消息进行摘要
    2. 对其他消息进行选择性保留
    """

    def __init__(
        self,
        summarize_func: Callable[[str], str] | None = None,
        tool_message_threshold: int = 5,
    ):
        """
        Args:
            summarize_func: 摘要函数（可选）
            tool_message_threshold: 工具消息数量阈值
        """
        self.summarize_func = summarize_func
        self.tool_message_threshold = tool_message_threshold

    def compress(
        self,
        messages: list[dict],
        target_tokens: int,
    ) -> CompressionResult:
        """混合压缩"""
        from .token_counter import TokenCounter

        counter = TokenCounter()
        current_tokens = counter.count_messages(messages)

        if current_tokens <= target_tokens:
            return CompressionResult(messages=messages)

        # 分类消息
        tool_messages = []
        other_messages = []

        for msg in messages:
            if self._is_tool_message(msg):
                tool_messages.append(msg)
            else:
                other_messages.append(msg)

        # 如果工具消息过多，进行摘要
        summary = None
        if len(tool_messages) > self.tool_message_threshold and self.summarize_func:
            tool_text = self._messages_to_text(tool_messages)
            summary = self.summarize_func(tool_text)
            tool_messages = [{
                "role": "system",
                "content": f"[Tool Operations Summary]\n{summary}"
            }]

        # 合并消息
        result = other_messages + tool_messages

        # 如果仍然超过目标，使用截断
        if counter.count_messages(result) > target_tokens:
            truncator = TruncateCompressor()
            trunc_result = truncator.compress(result, target_tokens)
            result = trunc_result.messages

        return CompressionResult(
            messages=result,
            summary=summary,
            tokens_saved=current_tokens - counter.count_messages(result),
            strategy_used=CompressionStrategy.HYBRID
        )

    def _is_tool_message(self, msg: dict) -> bool:
        """判断是否是工具相关消息"""
        if "tool_calls" in msg:
            return True
        content = msg.get("content", "")
        if isinstance(content, list):
            return any(
                isinstance(p, dict) and p.get("type") in ("tool_use", "tool_result")
                for p in content
            )
        return False

    def _messages_to_text(self, messages: list[dict]) -> str:
        """将消息列表转换为文本"""
        lines = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if isinstance(content, list):
                for p in content:
                    if isinstance(p, dict):
                        if p.get("type") == "tool_use":
                            lines.append(f"Tool: {p.get('name')}({p.get('input', {})})")
                        elif p.get("type") == "tool_result":
                            lines.append(f"Result: {str(p.get('content', ''))[:200]}")
            elif isinstance(content, str):
                lines.append(f"[{role}]: {content[:200]}")
        return "\n".join(lines)