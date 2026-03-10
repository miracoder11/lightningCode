"""
上下文管理器实现
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .compression import BaseCompressor, HybridCompressor
from .sliding_window import SlidingWindow
from .token_counter import TokenCounter


@dataclass
class ContextConfig:
    """上下文配置"""
    max_tokens: int = 180000
    compression_threshold: float = 0.9  # 90% 时开始压缩
    target_ratio: float = 0.6           # 压缩到 60%
    keep_recent: int = 4                # 保留最近 N 轮对话


class ContextManager:
    """
    上下文管理器

    负责管理对话上下文，包括：
    - 消息添加和检索
    - Token 计数和限制
    - 自动压缩
    - 项目记忆加载
    """

    def __init__(
        self,
        config: ContextConfig | None = None,
        compressor: BaseCompressor | None = None,
        summarize_func: Callable[[str], str] | None = None,
    ):
        self.config = config or ContextConfig()
        self.token_counter = TokenCounter()
        self.compressor = compressor or HybridCompressor(summarize_func)
        self.sliding_window = SlidingWindow(
            max_tokens=self.config.max_tokens,
            token_counter=self.token_counter,
            keep_recent=self.config.keep_recent,
        )

        # 消息存储
        self.messages: list[dict] = []
        self.system_prompt: str = ""
        self.project_memory: str = ""
        self.project_rules: str = ""

        # 压缩历史
        self._compression_count = 0
        self._last_summary: str | None = None

    def set_system_prompt(self, prompt: str):
        """设置系统提示"""
        self.system_prompt = prompt

    def load_project_memory(self, project_root: str | Path):
        """
        加载项目记忆文件

        查找 MEMORY.md 和 CLAUDE.md 文件
        """
        root = Path(project_root)

        memory_file = root / "MEMORY.md"
        rules_file = root / "CLAUDE.md"

        if memory_file.exists():
            self.project_memory = memory_file.read_text(encoding="utf-8")

        if rules_file.exists():
            self.project_rules = rules_file.read_text(encoding="utf-8")

    def add_message(self, message: dict):
        """
        添加消息到上下文

        Args:
            message: 消息字典，包含 role 和 content
        """
        self.messages.append(message)

        # 检查是否需要压缩
        if self._should_compress():
            self._compress()

    def add_user_message(self, content: str):
        """添加用户消息"""
        self.add_message({"role": "user", "content": content})

    def add_assistant_message(self, content: str, tool_calls: list[dict] | None = None):
        """添加助手消息"""
        msg = {"role": "assistant", "content": content}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self.add_message(msg)

    def add_tool_result(self, tool_call_id: str, content: str):
        """添加工具结果"""
        self.add_message({
            "role": "user",
            "content": [{
                "type": "tool_result",
                "tool_call_id": tool_call_id,
                "content": content
            }]
        })

    def get_context(self) -> list[dict]:
        """
        获取完整上下文

        Returns:
            包含系统提示和对话历史的消息列表
        """
        result = []

        # 系统提示
        system_content = self._build_system_content()
        if system_content:
            result.append({"role": "system", "content": system_content})

        # 压缩摘要
        if self._last_summary:
            result.append({
                "role": "system",
                "content": f"[Previous Context Summary]\n{self._last_summary}"
            })

        # 对话历史
        result.extend(self.messages)

        return result

    def get_token_count(self) -> int:
        """获取当前 token 数"""
        return self.token_counter.count_messages(self.get_context())

    def get_available_tokens(self) -> int:
        """获取可用 token 数"""
        current = self.get_token_count()
        return max(0, self.config.max_tokens - current)

    def clear(self):
        """清空上下文"""
        self.messages = []
        self._last_summary = None
        self._compression_count = 0

    def _should_compress(self) -> bool:
        """检查是否需要压缩"""
        current = self.token_counter.count_messages(self.messages)
        threshold = self.config.max_tokens * self.config.compression_threshold
        return current > threshold

    def _compress(self):
        """执行压缩"""
        target = int(self.config.max_tokens * self.config.target_ratio)
        result = self.compressor.compress(self.messages, target)

        self.messages = result.messages
        self._last_summary = result.summary
        self._compression_count += 1

    def _build_system_content(self) -> str:
        """构建系统内容"""
        parts = []

        if self.system_prompt:
            parts.append(self.system_prompt)

        if self.project_memory:
            parts.append(f"\n[Project Memory]\n{self.project_memory}")

        if self.project_rules:
            parts.append(f"\n[Project Rules]\n{self.project_rules}")

        return "\n".join(parts) if parts else ""

    def get_stats(self) -> dict:
        """获取上下文统计信息"""
        return {
            "message_count": len(self.messages),
            "total_tokens": self.get_token_count(),
            "available_tokens": self.get_available_tokens(),
            "compression_count": self._compression_count,
            "has_summary": self._last_summary is not None,
        }