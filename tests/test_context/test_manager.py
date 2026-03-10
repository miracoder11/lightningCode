"""
Context Manager 测试
"""

import os
import tempfile
from pathlib import Path

import pytest

from lightning_code.context.manager import ContextConfig, ContextManager


@pytest.fixture
def context_manager():
    """创建上下文管理器"""
    config = ContextConfig(max_tokens=10000)
    return ContextManager(config=config)


@pytest.fixture
def temp_project():
    """创建临时项目目录"""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


def test_context_manager_initial_state(context_manager):
    """测试初始状态"""
    assert len(context_manager.messages) == 0
    assert context_manager.get_token_count() >= 0


def test_add_user_message(context_manager):
    """测试添加用户消息"""
    context_manager.add_user_message("Hello")

    assert len(context_manager.messages) == 1
    assert context_manager.messages[0]["role"] == "user"


def test_add_assistant_message(context_manager):
    """测试添加助手消息"""
    context_manager.add_assistant_message("Hi there!")

    assert len(context_manager.messages) == 1
    assert context_manager.messages[0]["role"] == "assistant"


def test_add_assistant_message_with_tool_calls(context_manager):
    """测试添加带工具调用的助手消息"""
    tool_calls = [{"id": "t1", "name": "read_file", "args": {"path": "/tmp/test.py"}}]
    context_manager.add_assistant_message("Let me read that...", tool_calls)

    assert context_manager.messages[0]["tool_calls"] == tool_calls


def test_add_tool_result(context_manager):
    """测试添加工具结果"""
    context_manager.add_tool_result("t1", "file content here")

    assert len(context_manager.messages) == 1
    content = context_manager.messages[0]["content"]
    assert content[0]["type"] == "tool_result"
    assert content[0]["tool_call_id"] == "t1"


def test_get_context(context_manager):
    """测试获取上下文"""
    context_manager.set_system_prompt("You are helpful.")
    context_manager.add_user_message("Hello")

    ctx = context_manager.get_context()

    # 应该包含系统消息和用户消息
    assert len(ctx) == 2
    assert ctx[0]["role"] == "system"
    assert ctx[1]["role"] == "user"


def test_load_project_memory(temp_project, context_manager):
    """测试加载项目记忆"""
    # 创建 MEMORY.md
    memory_file = temp_project / "MEMORY.md"
    memory_file.write_text("This is project memory.")

    context_manager.load_project_memory(temp_project)

    assert "project memory" in context_manager.project_memory.lower()


def test_load_project_rules(temp_project, context_manager):
    """测试加载项目规则"""
    # 创建 CLAUDE.md
    rules_file = temp_project / "CLAUDE.md"
    rules_file.write_text("Always use type hints.")

    context_manager.load_project_memory(temp_project)

    assert "type hints" in context_manager.project_rules


def test_get_token_count(context_manager):
    """测试获取 token 数"""
    context_manager.set_system_prompt("System")
    context_manager.add_user_message("Hello")

    count = context_manager.get_token_count()
    assert count > 0


def test_get_available_tokens(context_manager):
    """测试获取可用 token 数"""
    context_manager.add_user_message("Hello")

    available = context_manager.get_available_tokens()
    assert available > 0
    assert available < context_manager.config.max_tokens


def test_clear(context_manager):
    """测试清空上下文"""
    context_manager.add_user_message("Hello")
    context_manager.add_assistant_message("Hi!")

    context_manager.clear()

    assert len(context_manager.messages) == 0


def test_get_stats(context_manager):
    """测试获取统计信息"""
    context_manager.add_user_message("Hello")

    stats = context_manager.get_stats()

    assert stats["message_count"] == 1
    assert stats["total_tokens"] > 0
    assert stats["available_tokens"] > 0
    assert stats["compression_count"] == 0


def test_auto_compression():
    """测试自动压缩"""
    # 创建一个小限制的管理器
    config = ContextConfig(max_tokens=500, compression_threshold=0.8)
    manager = ContextManager(config=config)

    # 添加大量消息
    for i in range(20):
        manager.add_user_message(f"Message {i}: " + "x" * 100)

    # 应该触发了压缩
    stats = manager.get_stats()
    assert stats["compression_count"] > 0 or stats["message_count"] < 20


def test_context_config_defaults():
    """测试配置默认值"""
    config = ContextConfig()

    assert config.max_tokens == 180000
    assert config.compression_threshold == 0.9
    assert config.target_ratio == 0.6
    assert config.keep_recent == 4