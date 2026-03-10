"""
斜杠命令系统测试
"""

import pytest
from unittest.mock import MagicMock

from lightning_code.slash_commands import (
    SlashCommandRegistry,
    SlashCommand,
    CommandContext,
    CommandType,
    get_registry,
    is_command,
)


class TestSlashCommand:
    """测试 SlashCommand"""

    def test_get_full_names(self):
        """获取所有命令名"""
        cmd = SlashCommand(
            name="test",
            description="Test command",
            handler=lambda ctx: "test",
            aliases=["t", "tst"],
        )

        names = cmd.get_full_names()
        assert "/test" in names
        assert "/t" in names
        assert "/tst" in names


class TestSlashCommandRegistry:
    """测试 SlashCommandRegistry"""

    def test_builtin_commands_registered(self):
        """内置命令已注册"""
        registry = SlashCommandRegistry()

        # 检查关键命令
        assert registry.get("help") is not None
        assert registry.get("exit") is not None
        assert registry.get("clear") is not None
        assert registry.get("save") is not None
        assert registry.get("load") is not None

    def test_get_by_alias(self):
        """通过别名获取命令"""
        registry = SlashCommandRegistry()

        # exit 有 quit 和 q 别名
        cmd = registry.get("quit")
        assert cmd is not None
        assert cmd.name == "exit"

        cmd = registry.get("q")
        assert cmd is not None
        assert cmd.name == "exit"

    def test_get_unknown_command(self):
        """获取未知命令返回 None"""
        registry = SlashCommandRegistry()
        assert registry.get("nonexistent") is None

    def test_list_all(self):
        """列出所有命令"""
        registry = SlashCommandRegistry()
        commands = registry.list_all()

        assert len(commands) > 0
        names = [cmd.name for cmd in commands]
        assert "help" in names
        assert "exit" in names

    def test_list_by_type(self):
        """按类型列出命令"""
        registry = SlashCommandRegistry()

        session_cmds = registry.list_by_type(CommandType.SESSION)
        session_names = [cmd.name for cmd in session_cmds]

        assert "save" in session_names
        assert "load" in session_names

    def test_is_command(self):
        """检查是否是命令"""
        registry = SlashCommandRegistry()

        assert registry.is_command("/help")
        assert registry.is_command("/exit")
        assert not registry.is_command("hello")
        assert not registry.is_command("")

    def test_parse(self):
        """解析命令"""
        registry = SlashCommandRegistry()

        # 有参数
        cmd, args = registry.parse("/save my_session")
        assert cmd == "save"
        assert args == "my_session"

        # 无参数
        cmd, args = registry.parse("/help")
        assert cmd == "help"
        assert args == ""

        # 不是命令
        cmd, args = registry.parse("hello world")
        assert cmd is None
        assert args == "hello world"

    def test_execute_help(self):
        """执行 help 命令"""
        registry = SlashCommandRegistry()
        ctx = CommandContext()

        should_continue, output = registry.execute("/help", ctx)

        assert should_continue  # help 不会退出
        assert "Available Commands" in output

    def test_execute_exit(self):
        """执行 exit 命令"""
        registry = SlashCommandRegistry()
        ctx = CommandContext()

        should_continue, output = registry.execute("/exit", ctx)

        assert not should_continue  # exit 会退出
        assert "Goodbye" in output

    def test_execute_unknown(self):
        """执行未知命令"""
        registry = SlashCommandRegistry()
        ctx = CommandContext()

        should_continue, output = registry.execute("/nonexistent", ctx)

        assert should_continue
        assert "Unknown command" in output

    def test_register_custom_command(self):
        """注册自定义命令"""
        registry = SlashCommandRegistry()

        def my_handler(ctx: CommandContext) -> str:
            return f"Custom: {ctx.args}"

        cmd = SlashCommand(
            name="custom",
            description="Custom command",
            handler=my_handler,
            aliases=["c"],
        )
        registry.register(cmd)

        # 验证注册成功
        assert registry.get("custom") is not None
        assert registry.get("c") is not None

        # 验证执行
        ctx = CommandContext()
        should_continue, output = registry.execute("/custom test", ctx)

        assert should_continue
        assert "Custom: test" in output


class TestCommandContext:
    """测试 CommandContext"""

    def test_context_creation(self):
        """创建上下文"""
        ctx = CommandContext(
            session_id="test123",
            args="hello",
        )

        assert ctx.session_id == "test123"
        assert ctx.args == "hello"


class TestGlobalRegistry:
    """测试全局注册表"""

    def test_get_registry(self):
        """获取全局注册表"""
        registry = get_registry()
        assert registry is not None
        assert registry.get("help") is not None

    def test_is_command_global(self):
        """全局 is_command 函数"""
        assert is_command("/help")
        assert not is_command("hello")
