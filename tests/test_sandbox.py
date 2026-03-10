"""
沙盒执行器测试
"""

import pytest
import tempfile
from pathlib import Path

from lightning_code.security.sandbox import (
    SandboxExecutor,
    SandboxConfig,
    SandboxBackend,
    ExecutionResult,
    BasicBackend,
    SandboxExecBackend,
    DockerBackend,
    create_sandbox_executor,
)


class TestSandboxConfig:
    """测试 SandboxConfig"""

    def test_default_config(self):
        """默认配置"""
        config = SandboxConfig()

        assert config.backend == SandboxBackend.BASIC
        assert "ls" in config.allowed_commands
        assert "sudo" in config.blocked_commands
        assert config.max_execution_time == 60

    def test_custom_backend(self):
        """自定义后端"""
        config = SandboxConfig(backend=SandboxBackend.SANDBOX_EXEC)
        assert config.backend == SandboxBackend.SANDBOX_EXEC


class TestBasicBackend:
    """测试 BasicBackend"""

    def test_is_available(self):
        """基础后端始终可用"""
        assert BasicBackend.is_available()

    def test_execute_simple_command(self):
        """执行简单命令"""
        with tempfile.TemporaryDirectory() as tmpdir:
            backend = BasicBackend(
                Path(tmpdir),
                SandboxConfig()
            )

            result = backend.execute(
                "echo hello",
                timeout=10,
                cwd=None,
                env={"PATH": "/usr/bin"},
            )

            assert result.success
            assert "hello" in result.output
            assert result.backend_used == "basic"

    def test_execute_blocked_command(self):
        """执行被阻止的命令"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = SandboxConfig()
            backend = BasicBackend(Path(tmpdir), config)

            # 注意：BasicBackend 不做安全检查，由 SandboxExecutor 负责
            result = backend.execute(
                "echo test",
                timeout=10,
                cwd=None,
                env={},
            )

            # 这个测试验证 BasicBackend 能执行命令
            assert result.success


class TestSandboxExecBackend:
    """测试 SandboxExecBackend"""

    def test_is_available(self):
        """检查 sandbox-exec 是否可用"""
        # macOS 上应该可用
        import platform
        import shutil

        expected = (
            platform.system() == "Darwin" and
            shutil.which("sandbox-exec") is not None
        )
        assert SandboxExecBackend.is_available() == expected

    @pytest.mark.skipif(
        not SandboxExecBackend.is_available(),
        reason="sandbox-exec not available"
    )
    def test_execute_in_sandbox(self):
        """在沙盒中执行命令"""
        with tempfile.TemporaryDirectory() as tmpdir:
            backend = SandboxExecBackend(
                Path(tmpdir),
                SandboxConfig()
            )

            result = backend.execute(
                "echo sandbox_test",
                timeout=10,
                cwd=None,
                env={},
            )

            assert result.success
            assert "sandbox_test" in result.output
            assert result.backend_used == "sandbox-exec"


class TestDockerBackend:
    """测试 DockerBackend"""

    def test_is_available(self):
        """检查 Docker 是否可用"""
        import shutil
        expected = shutil.which("docker") is not None
        assert DockerBackend.is_available() == expected


class TestSandboxExecutor:
    """测试 SandboxExecutor"""

    @pytest.fixture
    def executor(self):
        """创建执行器"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield SandboxExecutor(tmpdir)

    def test_create_executor(self, executor):
        """创建执行器"""
        assert executor.project_root.exists()

    def test_execute_allowed_command(self, executor):
        """执行允许的命令"""
        result = executor.execute("echo hello")

        assert result.success
        assert "hello" in result.output

    def test_execute_blocked_command(self, executor):
        """执行被阻止的命令"""
        result = executor.execute("sudo ls")

        assert not result.success
        assert "Blocked command" in result.error

    def test_execute_dangerous_pattern(self, executor):
        """执行危险模式"""
        result = executor.execute("cat /etc/passwd > /tmp/x")

        assert not result.success
        assert "dangerous pattern" in result.error.lower()

    def test_is_command_allowed(self, executor):
        """检查命令是否允许"""
        assert executor.is_command_allowed("ls -la")
        assert not executor.is_command_allowed("sudo rm -rf /")

    def test_get_available_backends(self, executor):
        """获取可用后端"""
        backends = executor.get_available_backends()

        # 至少有 basic
        assert SandboxBackend.BASIC in backends

    def test_timeout(self, executor):
        """超时测试"""
        # 使用 basic 后端测试超时，因为 sandbox-exec 可能限制某些命令
        result = executor.execute("sleep 100", timeout=1, backend=SandboxBackend.BASIC)

        assert not result.success
        assert result.timed_out

    def test_path_restriction(self, executor):
        """路径限制"""
        # 不允许执行项目外的路径
        result = executor.execute("ls /etc/passwd", cwd="/etc")

        assert not result.success
        assert "Path not allowed" in result.error

    def test_get_allowed_commands(self, executor):
        """获取允许的命令"""
        commands = executor.get_allowed_commands()
        assert "ls" in commands
        assert "git" in commands

    def test_get_blocked_commands(self, executor):
        """获取禁止的命令"""
        blocked = executor.get_blocked_commands()
        assert "sudo" in blocked
        assert "rm -rf" in blocked


class TestCreateSandboxExecutor:
    """测试便捷函数"""

    def test_create_with_default_backend(self):
        """使用默认后端创建"""
        with tempfile.TemporaryDirectory() as tmpdir:
            executor = create_sandbox_executor(tmpdir)
            assert executor.config.backend == SandboxBackend.BASIC

    def test_create_with_specific_backend(self):
        """使用指定后端创建"""
        with tempfile.TemporaryDirectory() as tmpdir:
            executor = create_sandbox_executor(
                tmpdir,
                backend=SandboxBackend.SANDBOX_EXEC,
            )
            assert executor.config.backend == SandboxBackend.SANDBOX_EXEC


class TestExecutionResult:
    """测试 ExecutionResult"""

    def test_success_result(self):
        """成功结果"""
        result = ExecutionResult(
            success=True,
            output="test output",
            exit_code=0,
        )

        assert result.success
        assert result.output == "test output"
        assert not result.timed_out

    def test_error_result(self):
        """错误结果"""
        result = ExecutionResult(
            success=False,
            output="",
            error="Command failed",
            exit_code=1,
        )

        assert not result.success
        assert result.error == "Command failed"

    def test_timeout_result(self):
        """超时结果"""
        result = ExecutionResult(
            success=False,
            output="",
            error="Timeout",
            timed_out=True,
        )

        assert result.timed_out
        assert not result.success
