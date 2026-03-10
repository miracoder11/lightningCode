"""
Token Counter 测试
"""

import pytest

from lightning_code.context.token_counter import TokenCounter, get_token_counter


def test_count_simple_text():
    """测试简单文本计数"""
    counter = TokenCounter()

    # 简单文本
    count = counter.count("Hello, world!")
    assert count > 0
    assert count < 100  # 应该是小数目


def test_count_empty_text():
    """测试空文本"""
    counter = TokenCounter()
    assert counter.count("") == 0
    assert counter.count(None) == 0


def test_count_long_text():
    """测试长文本"""
    counter = TokenCounter()
    long_text = "a" * 1000
    count = counter.count(long_text)
    assert count > 0


def test_count_messages_simple():
    """测试消息计数"""
    counter = TokenCounter()
    messages = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
    ]

    count = counter.count_messages(messages)
    assert count > 0

    # 单条消息应该比两条少
    single_count = counter.count_messages([messages[0]])
    assert single_count < count


def test_count_messages_with_tool_calls():
    """测试带工具调用的消息计数"""
    counter = TokenCounter()
    messages = [
        {"role": "user", "content": "Read the file"},
        {
            "role": "assistant",
            "content": "Let me read that...",
            "tool_calls": [
                {"id": "t1", "name": "read_file", "args": {"path": "/tmp/test.py"}}
            ]
        },
    ]

    count = counter.count_messages(messages)
    assert count > 0


def test_count_messages_with_tool_results():
    """测试带工具结果的消息计数"""
    counter = TokenCounter()
    messages = [
        {"role": "user", "content": "Read the file"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "t1", "name": "read_file", "args": {}}]
        },
        {
            "role": "user",
            "content": [{"type": "tool_result", "tool_call_id": "t1", "content": "file content"}]
        },
    ]

    count = counter.count_messages(messages)
    assert count > 0


def test_estimate_max_tokens():
    """测试估算最大输出 token"""
    counter = TokenCounter()

    current = 1000
    limit = 2000
    max_output = counter.estimate_max_tokens(current, limit)

    # 应该留出缓冲
    assert max_output < limit - current
    assert max_output > 0


def test_get_token_counter_cached():
    """测试缓存的 token counter"""
    counter1 = get_token_counter("model-a")
    counter2 = get_token_counter("model-a")

    # 应该是同一个实例
    assert counter1 is counter2


def test_different_models_different_counters():
    """测试不同模型的不同计数器"""
    counter1 = get_token_counter("model-a")
    counter2 = get_token_counter("model-b")

    # 应该是不同实例
    assert counter1 is not counter2