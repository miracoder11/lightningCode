"""
Interactive Chat Mode 测试
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import tempfile

from lightning_code.interactive import (
    InteractiveChat,
    ChatConfig,
    ChatState,
)


class TestChatConfig:
    """测试配置"""

    def test_default_config(self):
        """默认配置"""
        config = ChatConfig()

        assert config.model == "qwen3.5-plus"
        assert config.max_iterations == 50
        assert config.max_tokens == 4096
        assert config.temperature == 0.0
        assert config.show_thinking is True
        assert config.show_timing is True
        assert config.use_color is True
        assert config.save_history is True

    def test_custom_config(self):
        """自定义配置"""
        config = ChatConfig(
            model="qwen3.5-turbo",
            max_iterations=10,
            show_timing=False,
            show_adversarial=False,
        )

        assert config.model == "qwen3.5-turbo"
        assert config.max_iterations == 10
        assert not config.show_timing
        assert not config.show_adversarial


class TestInteractiveChat:
    """测试 InteractiveChat"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {"content": "测试响应"}
        return provider

    @pytest.fixture
    def mock_tools(self):
        """模拟工具注册表"""
        tools = Mock()
        tools.get_tool_schemas.return_value = []
        tools.get_tool_descriptions.return_value = ""
        tools.execute.return_value = "工具执行结果"
        return tools

    @pytest.fixture
    def mock_session_manager(self):
        """模拟会话管理器"""
        manager = Mock(spec=["create_session", "save_session"])
        session = Mock(id="test-session")
        manager.create_session.return_value = session
        manager.save_session.return_value = None
        return manager

    @pytest.fixture
    def chat(self, mock_provider, mock_tools, mock_session_manager, tmp_path):
        """创建聊天实例"""
        config = ChatConfig(project_root=str(tmp_path))
        chat = InteractiveChat(
            provider=mock_provider,
            tools=mock_tools,
            session_manager=mock_session_manager,
            project_root=tmp_path,
            config=config,
        )
        yield chat

    def test_initial_state(self, chat, tmp_path):
        """测试初始状态"""
        assert chat.state == ChatState.IDLE
        assert chat.iteration == 0
        assert len(chat.get_history()) == 0
        assert chat.project_root == tmp_path

    def test_print_welcome(self, chat):
        """测试欢迎信息"""
        chat._print_welcome()
        # 方法调用不抛出异常即可通过
        assert True

    def test_print_help(self, chat, capsys):
        """测试帮助信息"""
        chat._print_help()

        captured = capsys.readouterr()
        help_text = captured.out.lower()

        assert "可用命令" in help_text or "help" in help_text

    def test_add_to_history(self, chat):
        """测试历史添加"""
        chat._add_to_history("user", "测试输入")
        chat._add_to_history("assistant", "测试响应")

        history = chat.get_history()
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_handle_slash_command_help(self, chat, tmp_path):
        """测试斜杠命令帮助处理"""
        result = chat._handle_slash_command("/help")
        assert result is not None
        assert "help" in result.lower() or "命令" in result

    def test_handle_slash_command_exit(self, chat):
        """测试斜杠命令退出处理"""
        result = chat._handle_slash_command("/exit")
        assert result is not None
        assert not chat._running  # 应该设置为停止

    def test_handle_slash_command_status(self, chat):
        """测试斜杠命令状态处理"""
        result = chat._handle_slash_command("/status")
        assert result is not None

    def test_process_message(self, chat, mock_provider):
        """测试普通消息处理"""
        mock_provider.chat.return_value = {"content": "普通响应"}
        result = chat._process_message("测试输入")
        assert mock_provider.chat.called
        assert "普通响应" in result

    def test_process_message_error(self, chat, mock_provider):
        """测试错误处理"""
        mock_provider.chat.side_effect = Exception("测试错误")
        result = chat._process_message("测试输入")
        assert "测试错误" in result or "错误" in result

    def test_run_once(self, chat, mock_provider):
        """测试单次运行"""
        mock_provider.chat.return_value = {"content": "响应内容"}
        result = chat.run_once("测试消息")

        assert "响应内容" in result
        history = chat.get_history()
        assert len(history) >= 2  # user + assistant

    def test_stop(self, chat):
        """测试停止"""
        chat._running = True
        chat.stop()
        assert not chat._running

    def test_clear_history(self, chat):
        """测试清除历史"""
        chat._add_to_history("user", "test")
        assert len(chat.get_history()) == 1

        chat._clear_history()
        assert len(chat.get_history()) == 0

    def test_colorize(self, chat):
        """测试颜色化"""
        chat._config.use_color = True
        result = chat._colorize("test", "green")
        assert "test" in result
        assert "\033" in result  # ANSI escape

        chat._config.use_color = False
        result = chat._colorize("test", "green")
        assert result == "test"

    def test_save_and_load_history(self, chat, tmp_path):
        """测试保存和加载历史"""
        # 添加历史
        chat._add_to_history("user", "测试输入")
        chat._add_to_history("assistant", "测试响应")

        # 保存
        chat._save_history()

        # 清空
        chat._history = []

        # 加载
        chat._load_history()

        # 验证
        history = chat.get_history()
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_compact_history(self, chat):
        """测试压缩历史"""
        chat._config.max_history_size = 5

        # 添加超过限制的历史
        for i in range(10):
            chat._add_to_history("user", f"消息 {i}")

        chat._compact_history()

        # 应该只保留最近的 5 条
        history = chat.get_history()
        assert len(history) == 5
        assert "消息 5" in history[0]["content"]

    def test_properties(self, chat, mock_tools, tmp_path):
        """测试属性"""
        assert chat.tools == mock_tools
        assert chat.project_root == tmp_path
        assert chat.state == ChatState.IDLE
        assert chat.agent is None  # 未设置
        assert chat.memory is None  # 未设置
