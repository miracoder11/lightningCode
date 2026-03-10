"""
Claude Provider 实现 - MVP 版本
"""

import os
from typing import Any

from anthropic import Anthropic


class ClaudeProvider:
    """
    Anthropic Claude API 提供者

    MVP 版本：专注于核心功能
    - 同步 chat 调用
    - 工具调用支持
    - 基础错误处理
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY not found. "
                "Set it in environment or pass to constructor."
            )

        # Use model from parameter, environment, or default
        self.model = model or os.environ.get("ANTHROPIC_MODEL") or "qwen3.5-plus"
        self.base_url = base_url or os.environ.get("ANTHROPIC_BASE_URL")

        # Support custom base_url for DashScope and other providers
        if self.base_url:
            self.client = Anthropic(api_key=self.api_key, base_url=self.base_url)
        else:
            self.client = Anthropic(api_key=self.api_key)

    def chat(
        self,
        messages: list[dict],
        system_prompt: str,
        tools: list[dict] | None = None,
        max_tokens: int = 4096,
    ) -> dict:
        """
        发送聊天请求

        Args:
            messages: 消息列表
            system_prompt: 系统提示
            tools: 可用工具列表
            max_tokens: 最大输出 token

        Returns:
            包含 content, tool_calls 的字典
        """
        # 转换消息格式
        formatted_messages = self._format_messages(messages)

        # 构建请求参数
        params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": formatted_messages,
        }

        if tools:
            params["tools"] = tools

        # 调用 API
        response = self.client.messages.create(**params)

        # 解析响应
        return self._parse_response(response)

    def _format_messages(self, messages: list[dict]) -> list[dict]:
        """
        格式化消息为 Anthropic 格式

        主要处理：
        - user/assistant 角色转换
        - 工具调用格式
        - 工具结果格式
        """
        formatted = []

        for msg in messages:
            role = msg.get("role")
            content = msg.get("content")

            # 跳过 system 消息（在 Anthropic API 中单独处理）
            if role == "system":
                continue

            # 处理工具结果
            if role == "tool_result" or isinstance(content, list) and all(
                isinstance(c, dict) and "tool_call_id" in c for c in content
            ):
                # 工具结果
                tool_results = content if isinstance(content, list) else [content]
                formatted.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tr["tool_call_id"],
                            "content": tr["content"],
                        }
                        for tr in tool_results
                    ]
                })
                continue

            # 处理助手消息（可能包含工具调用）
            if role == "assistant":
                tool_calls = msg.get("tool_calls", [])
                if tool_calls:
                    # 构建内容块
                    content_blocks = []
                    if content:
                        content_blocks.append({
                            "type": "text",
                            "text": content
                        })
                    for tc in tool_calls:
                        content_blocks.append({
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["name"],
                            "input": tc["args"]
                        })
                    formatted.append({
                        "role": "assistant",
                        "content": content_blocks
                    })
                    continue

            # 普通消息
            formatted.append({
                "role": role,
                "content": content
            })

        return formatted

    def _parse_response(self, response: Any) -> dict:
        """
        解析 Anthropic 响应

        提取：
        - 文本内容
        - 工具调用
        """
        content = ""
        tool_calls = []

        for block in response.content:
            if block.type == "text":
                content += block.text
            elif block.type == "tool_use":
                tool_calls.append({
                    "id": block.id,
                    "name": block.name,
                    "args": block.input
                })

        result = {"content": content}

        if tool_calls:
            result["tool_calls"] = tool_calls

        return result

    def get_tool_schemas(self, tools: list[dict]) -> list[dict]:
        """
        获取工具的 Anthropic 格式 schema

        MVP: 简单转换，后续可以优化
        """
        return tools