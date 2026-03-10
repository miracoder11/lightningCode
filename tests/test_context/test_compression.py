"""
Compression 测试
"""

import pytest

from lightning_code.context.compression import (
    CompressionStrategy,
    HybridCompressor,
    SummarizeCompressor,
    TruncateCompressor,
)


@pytest.fixture
def sample_messages():
    """创建示例消息"""
    return [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "Hello " * 100},  # 长消息
        {"role": "assistant", "content": "Hi there! " * 100},
        {"role": "user", "content": "How are you? " * 100},
        {"role": "assistant", "content": "I'm good " * 100},
    ]


def test_truncate_compressor_no_need(sample_messages):
    """测试不需要截断的情况"""
    compressor = TruncateCompressor()
    result = compressor.compress(sample_messages, target_tokens=10000)

    # 不需要压缩，返回原消息
    assert len(result.messages) == len(sample_messages)


def test_truncate_compressor_compress(sample_messages):
    """测试截断压缩"""
    compressor = TruncateCompressor(keep_first=1)

    # 设置很小的目标
    result = compressor.compress(sample_messages, target_tokens=100)

    # 应该压缩了消息
    assert len(result.messages) < len(sample_messages)
    # 应该保留第一条（系统消息）
    assert result.messages[0].get("role") == "system"


def test_truncate_compressor_tokens_saved(sample_messages):
    """测试截断节省的 token"""
    from lightning_code.context.token_counter import TokenCounter

    compressor = TruncateCompressor(keep_first=1)
    result = compressor.compress(sample_messages, target_tokens=100)

    assert result.tokens_saved > 0
    assert result.strategy_used == CompressionStrategy.TRUNCATE


def test_summarize_compressor(sample_messages):
    """测试摘要压缩"""
    # Mock 摘要函数
    def mock_summarize(text):
        return "This is a summary of the conversation."

    compressor = SummarizeCompressor(summarize_func=mock_summarize)
    result = compressor.compress(sample_messages, target_tokens=100)

    assert result.summary is not None
    assert "summary" in result.summary.lower()
    assert result.strategy_used == CompressionStrategy.SUMMARIZE


def test_summarize_compressor_no_need(sample_messages):
    """测试不需要摘要的情况"""
    def mock_summarize(text):
        return "Summary"

    compressor = SummarizeCompressor(summarize_func=mock_summarize)
    result = compressor.compress(sample_messages, target_tokens=10000)

    # 不需要压缩
    assert len(result.messages) == len(sample_messages)


def test_hybrid_compressor(sample_messages):
    """测试混合压缩"""
    compressor = HybridCompressor(tool_message_threshold=2)
    result = compressor.compress(sample_messages, target_tokens=100)

    assert len(result.messages) < len(sample_messages)
    assert result.strategy_used == CompressionStrategy.HYBRID


def test_hybrid_compressor_with_tool_messages():
    """测试混合压缩处理工具消息"""
    messages = [
        {"role": "user", "content": "Hello"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "t1", "name": "read_file", "args": {}}]
        },
        {
            "role": "user",
            "content": [{"type": "tool_result", "tool_call_id": "t1", "content": "result"}]
        },
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "t2", "name": "write_file", "args": {}}]
        },
        {
            "role": "user",
            "content": [{"type": "tool_result", "tool_call_id": "t2", "content": "done"}]
        },
        {"role": "user", "content": "Thanks"},
    ]

    def mock_summarize(text):
        return "Summary of tool operations"

    compressor = HybridCompressor(
        summarize_func=mock_summarize,
        tool_message_threshold=2
    )
    result = compressor.compress(messages, target_tokens=50)

    # 应该有摘要
    assert result.summary is not None or len(result.messages) < len(messages)


def test_is_tool_message():
    """测试工具消息检测"""
    compressor = HybridCompressor()

    # 普通消息
    assert not compressor._is_tool_message({"role": "user", "content": "Hello"})

    # 工具调用
    assert compressor._is_tool_message({
        "role": "assistant",
        "tool_calls": [{"id": "t1"}]
    })

    # 工具结果
    assert compressor._is_tool_message({
        "role": "user",
        "content": [{"type": "tool_result"}]
    })