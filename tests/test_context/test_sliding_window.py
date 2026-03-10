"""
Sliding Window 测试
"""

import pytest

from lightning_code.context.sliding_window import MessagePriority, SlidingWindow


@pytest.fixture
def sliding_window():
    """创建滑动窗口实例"""
    return SlidingWindow(max_tokens=1000, keep_recent=2)


@pytest.fixture
def sample_messages():
    """创建示例消息"""
    return [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
        {"role": "user", "content": "How are you?"},
        {"role": "assistant", "content": "I'm doing well, thanks!"},
    ]


def test_should_compress_false(sliding_window, sample_messages):
    """测试不需要压缩的情况"""
    assert not sliding_window.should_compress(sample_messages)


def test_should_compress_true():
    """测试需要压缩的情况"""
    window = SlidingWindow(max_tokens=100)  # 很小的限制

    # 创建大量消息
    messages = []
    for i in range(20):
        messages.append({"role": "user", "content": "x" * 100})
        messages.append({"role": "assistant", "content": "y" * 100})

    assert window.should_compress(messages)


def test_get_current_tokens(sliding_window, sample_messages):
    """测试获取当前 token 数"""
    tokens = sliding_window.get_current_tokens(sample_messages)
    assert tokens > 0


def test_get_available_tokens(sliding_window, sample_messages):
    """测试获取可用 token 数"""
    available = sliding_window.get_available_tokens(sample_messages)
    assert available > 0
    assert available < sliding_window.max_tokens


def test_compress_keeps_system_messages(sliding_window):
    """测试压缩保留系统消息"""
    messages = [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "a" * 500},
        {"role": "assistant", "content": "b" * 500},
        {"role": "user", "content": "c" * 500},
    ]

    compressed, _ = sliding_window.compress(messages)

    # 系统消息应该保留
    assert any(m.get("role") == "system" for m in compressed)


def test_compress_returns_summary(sliding_window):
    """测试压缩返回摘要"""
    messages = [
        {"role": "user", "content": "a" * 500},
        {"role": "assistant", "content": "b" * 500},
    ]

    def mock_summary(msgs):
        return "Summary of removed messages"

    compressed, summary = sliding_window.compress(messages, summary_callback=mock_summary)

    # 如果有消息被移除，应该有摘要
    if len(compressed) < len(messages):
        assert summary is not None


def test_prioritize_messages_critical():
    """测试系统消息优先级为 CRITICAL"""
    window = SlidingWindow()
    messages = [{"role": "system", "content": "System"}]

    prioritized = window._prioritize_messages(messages)

    assert prioritized[0].priority == MessagePriority.CRITICAL


def test_prioritize_messages_recent_user():
    """测试最近用户消息优先级较高"""
    window = SlidingWindow(keep_recent=2)
    messages = [
        {"role": "user", "content": "Old message"},
        {"role": "user", "content": "Recent message"},
        {"role": "user", "content": "Most recent"},
    ]

    prioritized = window._prioritize_messages(messages)

    # 最后一条用户消息应该是 HIGH 优先级
    assert prioritized[-1].priority == MessagePriority.HIGH