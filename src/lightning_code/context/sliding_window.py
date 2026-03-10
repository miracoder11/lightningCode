"""
滑动窗口实现
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from .token_counter import TokenCounter


class MessagePriority(Enum):
    """消息优先级"""
    CRITICAL = 0    # 系统消息，永不丢弃
    HIGH = 1        # 用户最近的问题
    MEDIUM = 2      # 助手回复
    LOW = 3         # 工具调用结果
    DISPOSABLE = 4  # 可丢弃的消息


@dataclass
class PrioritizedMessage:
    """带优先级的消息"""
    message: dict
    priority: MessagePriority
    token_count: int
    index: int  # 原始索引，用于保持顺序


class SlidingWindow:
    """
    滑动窗口上下文管理

    当上下文超过限制时，按优先级淘汰旧消息

    特性：
    - 保持系统消息（CRITICAL）
    - 优先保留最近的用户消息
    - 可配置的淘汰策略
    """

    def __init__(
        self,
        max_tokens: int = 180000,  # Claude 的上下文限制约 200K
        token_counter: TokenCounter | None = None,
        keep_recent: int = 4,  # 保留最近 N 轮对话
    ):
        self.max_tokens = max_tokens
        self.token_counter = token_counter or TokenCounter()
        self.keep_recent = keep_recent

    def should_compress(self, messages: list[dict]) -> bool:
        """
        检查是否需要压缩

        Args:
            messages: 当前消息列表

        Returns:
            是否需要压缩
        """
        current_tokens = self.token_counter.count_messages(messages)
        threshold = self.max_tokens * 0.9  # 90% 时开始压缩
        return current_tokens > threshold

    def get_current_tokens(self, messages: list[dict]) -> int:
        """获取当前 token 数"""
        return self.token_counter.count_messages(messages)

    def get_available_tokens(self, messages: list[dict]) -> int:
        """获取可用 token 数"""
        current = self.token_counter.count_messages(messages)
        return max(0, self.max_tokens - current)

    def compress(
        self,
        messages: list[dict],
        summary_callback: Callable[[list[dict]], str] | None = None,
    ) -> tuple[list[dict], str | None]:
        """
        压缩消息列表

        Args:
            messages: 原始消息列表
            summary_callback: 用于生成摘要的回调函数

        Returns:
            (压缩后的消息列表, 摘要文本或 None)
        """
        if not self.should_compress(messages):
            return messages, None

        # 1. 计算每条消息的优先级
        prioritized = self._prioritize_messages(messages)

        # 2. 计算需要释放的 token 数
        current_tokens = self.token_counter.count_messages(messages)
        target_tokens = int(self.max_tokens * 0.6)  # 压缩到 60%
        tokens_to_free = current_tokens - target_tokens

        # 3. 按优先级淘汰消息
        compressed, removed, summary_text = self._evict_messages(
            prioritized, tokens_to_free, summary_callback
        )

        # 4. 恢复原始顺序
        compressed.sort(key=lambda m: m.get("_index", 0))

        # 5. 清理临时字段
        for msg in compressed:
            msg.pop("_index", None)
            msg.pop("_priority", None)

        return compressed, summary_text

    def _prioritize_messages(self, messages: list[dict]) -> list[PrioritizedMessage]:
        """计算消息优先级"""
        result = []
        n = len(messages)

        for i, msg in enumerate(messages):
            role = msg.get("role", "")

            # 计算优先级
            if role == "system":
                priority = MessagePriority.CRITICAL
            elif role == "user" and i >= n - self.keep_recent * 2:
                priority = MessagePriority.HIGH
            elif role == "assistant" and i >= n - self.keep_recent * 2:
                priority = MessagePriority.MEDIUM
            elif "tool_calls" in msg or "tool_call_id" in str(msg.get("content", "")):
                priority = MessagePriority.LOW
            else:
                priority = MessagePriority.DISPOSABLE

            token_count = self.token_counter.count_messages([msg])

            result.append(PrioritizedMessage(
                message=msg,
                priority=priority,
                token_count=token_count,
                index=i
            ))

        return result

    def _evict_messages(
        self,
        prioritized: list[PrioritizedMessage],
        tokens_to_free: int,
        summary_callback: Callable | None,
    ) -> tuple[list[dict], list[dict], str | None]:
        """
        淘汰消息

        Returns:
            (保留的消息, 被移除的消息, 摘要文本)
        """
        kept = []
        removed = []
        freed_tokens = 0
        summary_text = None

        # 按优先级排序（低优先级先淘汰）
        sorted_msgs = sorted(prioritized, key=lambda m: (m.priority, -m.index))

        for pm in sorted_msgs:
            # CRITICAL 消息不移除
            if pm.priority == MessagePriority.CRITICAL:
                kept.append(pm.message)
                continue

            # 如果已释放足够的 token，保留剩余消息
            if freed_tokens >= tokens_to_free:
                kept.append(pm.message)
                continue

            # 移除消息
            removed.append(pm.message)
            freed_tokens += pm.token_count

        # 生成摘要
        if removed and summary_callback:
            summary_text = summary_callback(removed)

        return kept, removed, summary_text