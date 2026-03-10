"""
Token 计数器实现
"""

import functools
from typing import Union


class TokenCounter:
    """
    Token 计数器

    使用 tiktoken 进行精确计数，支持多种模型
    """

    def __init__(self, model: str = "qwen3.5-plus"):
        self.model = model
        self._tokenizer = None
        self._try_load_tiktoken()

    def _try_load_tiktoken(self):
        """尝试加载 tiktoken"""
        try:
            import tiktoken
            # Claude 使用 cl100k_base 编码（与 GPT-4 相同）
            self._tokenizer = tiktoken.get_encoding("cl100k_base")
        except ImportError:
            self._tokenizer = None

    def count(self, text: str) -> int:
        """
        计算文本的 token 数量

        Args:
            text: 要计算的文本

        Returns:
            token 数量
        """
        if not text:
            return 0

        if self._tokenizer:
            return len(self._tokenizer.encode(text))

        # 回退：简单估算（约 4 字符 = 1 token）
        return len(text) // 4 + 1

    def count_messages(self, messages: list[dict]) -> int:
        """
        计算消息列表的 token 数量

        包括消息格式开销

        Args:
            messages: 消息列表

        Returns:
            总 token 数量
        """
        total = 0

        for msg in messages:
            # 每条消息的基础开销
            total += 4  # role + content 结构

            role = msg.get("role", "")
            content = msg.get("content")

            total += self.count(role)

            if isinstance(content, str):
                total += self.count(content)
            elif isinstance(content, list):
                # 处理多部分内容
                for part in content:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            total += self.count(part.get("text", ""))
                        elif part.get("type") == "tool_use":
                            total += self.count(part.get("name", ""))
                            total += self.count(str(part.get("input", {})))
                        elif part.get("type") == "tool_result":
                            total += self.count(part.get("content", ""))
                    elif isinstance(part, str):
                        total += self.count(part)

            # 工具调用
            tool_calls = msg.get("tool_calls", [])
            for tc in tool_calls:
                total += self.count(tc.get("name", ""))
                total += self.count(str(tc.get("args", {})))

        # 对话总开销
        total += 3

        return total

    def estimate_max_tokens(self, total_context: int, model_limit: int) -> int:
        """
        估算可用的最大输出 token

        Args:
            total_context: 当前上下文 token 数
            model_limit: 模型上下文限制

        Returns:
            可用的输出 token 数
        """
        # 留出一些缓冲
        buffer = 500
        return max(0, model_limit - total_context - buffer)


@functools.lru_cache(maxsize=128)
def get_token_counter(model: str = "qwen3.5-plus") -> TokenCounter:
    """获取缓存的 TokenCounter 实例"""
    return TokenCounter(model)