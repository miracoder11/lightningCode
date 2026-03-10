"""
SandboxExecutor 测试
"""

import os
import tempfile
from pathlib import Path

import pytest

from lightning_code.security.sandbox import (
    ExecutionResult,
    SandboxConfig,
    SandboxExecutor,
    SandboxBackend,
    BasicBackend,
)


@pytest.fixture
def temp_project():
    """创建临时项目目录"""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def sandbox(temp_project):
    """创建沙盒执行器实例"""
    return SandboxExecutor(temp_project)


@pytest.fixture
def basic_sandbox(temp_project):
    """创建使用 BASIC 后端的沙盒执行器"""
    config = SandboxConfig(backend=SandboxBackend.BASIC)
    return SandboxExecutor(temp_project, config=config)


def test_execute_safe_command(sandbox):
    """测试执行安全命令"""
    result = sandbox.execute("echo 'Hello World'")

    assert result.success
    assert "Hello World" in result.output


def test_execute_blocked_command(sandbox):
    """测试执行被阻止的命令"""
    result = sandbox.execute("rm -rf /")

    assert not result.success
    assert "Blocked" in result.error


def test_execute_sudo_command(sandbox):
    """测试执行 sudo 命令"""
    result = sandbox.execute("sudo ls")

    assert not result.success
    assert "Blocked" in result.error


def test_execute_timeout_basic(basic_sandbox):
    """测试命令超时（使用 BASIC 后端）"""
    result = basic_sandbox.execute("sleep 10", timeout=1)

    assert not result.success
    assert result.timed_out


def test_output_truncation_basic(temp_project):
    """测试输出截断（使用 BASIC 后端）"""
    config = SandboxConfig(max_output_size=100, backend=SandboxBackend.BASIC)
    sandbox = SandboxExecutor(temp_project, config=config)

    # 生成大量输出
    result = sandbox.execute("echo '" + "x" * 1000 + "'")

    assert result.truncated
    assert len(result.output) <= config.max_output_size


def test_is_command_allowed(sandbox):
    """测试命令是否允许"""
    assert sandbox.is_command_allowed("ls")
    assert sandbox.is_command_allowed("echo test")
    assert not sandbox.is_command_allowed("rm -rf /")
    assert not sandbox.is_command_allowed("sudo ls")


def test_path_restrictions_basic(temp_project):
    """测试路径限制（使用 BASIC 后端）"""
    config = SandboxConfig(
        allow_write_outside_project=False,
        backend=SandboxBackend.BASIC,
    )
    sandbox = SandboxExecutor(temp_project, config=config)

    # 在项目内执行应该成功
    result = sandbox.execute("ls", cwd=temp_project)
    assert result.success


def test_environment_variables_basic(temp_project):
    """测试环境变量（使用 BASIC 后端）"""
    config = SandboxConfig(backend=SandboxBackend.BASIC)
    sandbox = SandboxExecutor(temp_project, config=config)
    result = sandbox.execute("env")

    # 应该只有允许的环境变量
    assert "PROJECT_ROOT" in result.output


def test_execution_result_dataclass():
    """测试 ExecutionResult 数据类"""
    result = ExecutionResult(
        success=True,
        output="test output",
        exit_code=0,
    )

    assert result.success
    assert result.output == "test output"
    assert not result.timed_out
    assert not result.truncated


def test_sandbox_config_defaults():
    """测试沙盒配置默认值"""
    config = SandboxConfig()

    assert "ls" in config.allowed_commands
    assert "sudo" in config.blocked_commands
    assert config.max_execution_time == 60
    assert config.max_output_size == 1000000


def test_get_allowed_commands(sandbox):
    """测试获取允许的命令列表"""
    allowed = sandbox.get_allowed_commands()

    assert "ls" in allowed
    assert "git" in allowed


def test_get_blocked_commands(sandbox):
    """测试获取禁止的命令列表"""
    blocked = sandbox.get_blocked_commands()

    assert "sudo" in blocked
    assert "rm -rf" in blocked


def test_dangerous_patterns(sandbox):
    """测试危险模式检测"""
    # 命令注入
    result = sandbox.execute("echo test; rm file")
    assert not result.success

    # 管道删除
    result = sandbox.execute("cat file | rm")
    assert not result.success


def test_backend_selection(temp_project):
    """测试后端选择"""
    sandbox = SandboxExecutor(temp_project)

    # 获取可用后端
    available = sandbox.get_available_backends()

    # BASIC 始终可用
    assert SandboxBackend.BASIC in available

    # macOS 上应该有 SANDBOX_EXEC
    import platform
    if platform.system() == "Darwin":
        assert SandboxBackend.SANDBOX_EXEC in available


def test_specific_backend_execution(temp_project):
    """测试指定后端执行"""
    sandbox = SandboxExecutor(temp_project)

    # 使用 BASIC 后端
    result = sandbox.execute("echo basic", backend=SandboxBackend.BASIC)
    assert result.success
    assert result.backend_used == "basic"
