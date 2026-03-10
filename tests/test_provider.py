"""
Provider 测试
"""

import pytest

from lightning_code.provider import ClaudeProvider


class MockAnthropicClient:
    """Mock Anthropic client for testing"""

    def __init__(self, *args, **kwargs):
        # 不实际创建连接
        pass

    @property
    def messages(self):
        return self

    def create(self, **kwargs):
        # 返回模拟响应
        class MockContent:
            def __init__(self, text):
                self.type = "text"
                self.text = text

        class MockResponse:
            def __init__(self):
                self.content = [MockContent("Mock response")]

        return MockResponse()


def test_provider_requires_api_key(monkeypatch):
    """测试 Provider 需要 API Key"""
    # 清除环境变量
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ValueError) as exc:
        ClaudeProvider(api_key=None)

    assert "ANTHROPIC_API_KEY" in str(exc.value)


def test_provider_initialization():
    """测试 Provider 初始化"""
    # 使用 mock 避免实际 API 调用
    provider = ClaudeProvider.__new__(ClaudeProvider)
    provider.api_key = "test-key"
    provider.model = "qwen3.5-plus"
    provider.base_url = None
    provider.client = MockAnthropicClient()

    assert provider.api_key == "test-key"
    assert provider.model == "qwen3.5-plus"


def test_format_messages():
    """测试消息格式化"""
    provider = ClaudeProvider.__new__(ClaudeProvider)
    provider.client = MockAnthropicClient()

    messages = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
    ]

    formatted = provider._format_messages(messages)

    assert len(formatted) == 2
    assert formatted[0]["role"] == "user"
    assert formatted[0]["content"] == "Hello"


def test_format_messages_with_tool_calls():
    """测试带工具调用的消息格式化"""
    provider = ClaudeProvider.__new__(ClaudeProvider)
    provider.client = MockAnthropicClient()

    messages = [
        {"role": "user", "content": "Read the file"},
        {
            "role": "assistant",
            "content": "Let me read that...",
            "tool_calls": [
                {"id": "t1", "name": "read_file", "args": {"file_path": "/tmp/test.py"}}
            ]
        },
        {
            "role": "user",
            "content": [{"tool_call_id": "t1", "content": "file content here"}]
        }
    ]

    formatted = provider._format_messages(messages)

    assert len(formatted) == 3
    # 第二条消息应该包含 tool_use
    assert any(
        block.get("type") == "tool_use"
        for block in formatted[1]["content"]
    )
    # 第三条消息应该包含 tool_result
    assert any(
        block.get("type") == "tool_result"
        for block in formatted[2]["content"]
    )


def test_parse_response():
    """测试响应解析"""
    provider = ClaudeProvider.__new__(ClaudeProvider)
    provider.client = MockAnthropicClient()

    # 创建模拟响应
    class MockTextBlock:
        type = "text"
        text = "Hello, I can help you!"

    class MockToolBlock:
        type = "tool_use"
        id = "tool_123"
        name = "read_file"
        input = {"file_path": "/tmp/test.py"}

    class MockResponse:
        content = [MockTextBlock(), MockToolBlock()]

    result = provider._parse_response(MockResponse())

    assert "Hello" in result["content"]
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["name"] == "read_file"