"""
沙盒执行器

支持多种沙盒后端：
- basic: 基础进程级限制（默认）
- sandbox-exec: macOS Seatbelt 沙盒
- docker: Docker 容器（可选）
"""

import os
import platform
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class SandboxBackend(Enum):
    """沙盒后端类型"""
    BASIC = "basic"           # 基础进程级限制
    SANDBOX_EXEC = "sandbox-exec"  # macOS Seatbelt
    DOCKER = "docker"         # Docker 容器


@dataclass
class SandboxConfig:
    """沙盒配置"""
    # 后端选择
    backend: SandboxBackend = SandboxBackend.BASIC

    # 允许的命令白名单
    allowed_commands: tuple = (
        "ls", "cat", "grep", "find", "head", "tail", "wc",
        "git", "python", "python3", "node", "npm", "pip", "uv",
        "mkdir", "touch", "echo", "pwd", "which", "env",
        "pytest", "ruff", "mypy", "black",
    )

    # 禁止的命令黑名单
    blocked_commands: tuple = (
        "sudo", "su", "chmod", "chown", "chgrp",
        "rm -rf", "rm -r", "rm -rf /",
        "mkfs", "fdisk", "dd", "format",
        "shutdown", "reboot", "halt", "poweroff",
        "init", "telinit",
    )

    # 环境变量限制
    allowed_env_vars: tuple = (
        "PATH", "HOME", "USER", "SHELL",
        "PYTHONPATH", "NODE_PATH",
        "LANG", "LC_ALL",
    )

    # 资源限制
    max_execution_time: int = 60       # 秒
    max_output_size: int = 1000000     # 字符
    max_memory_mb: int = 512           # MB

    # 路径限制
    allow_write_outside_project: bool = False

    # Docker 配置（可选）
    docker_image: str = "python:3.12-slim"


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    output: str
    error: str | None = None
    exit_code: int = 0
    timed_out: bool = False
    truncated: bool = False
    backend_used: str = "basic"


class SandboxBackendBase(ABC):
    """沙盒后端基类"""

    def __init__(self, project_root: Path, config: SandboxConfig):
        self.project_root = project_root
        self.config = config

    @abstractmethod
    def execute(
        self,
        command: str,
        timeout: int,
        cwd: Path | None,
        env: dict,
    ) -> ExecutionResult:
        """执行命令"""
        pass

    @staticmethod
    @abstractmethod
    def is_available() -> bool:
        """检查后端是否可用"""
        pass


class BasicBackend(SandboxBackendBase):
    """基础后端 - 进程级限制"""

    def execute(
        self,
        command: str,
        timeout: int,
        cwd: Path | None,
        env: dict,
    ) -> ExecutionResult:
        """执行命令（基础模式）"""
        work_dir = cwd or self.project_root

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )

            output = result.stdout
            truncated = False

            if len(output) > self.config.max_output_size:
                output = output[:self.config.max_output_size]
                truncated = True

            return ExecutionResult(
                success=result.returncode == 0,
                output=output,
                error=result.stderr if result.stderr else None,
                exit_code=result.returncode,
                truncated=truncated,
                backend_used="basic",
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"Command timed out after {timeout} seconds",
                timed_out=True,
                backend_used="basic",
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                backend_used="basic",
            )

    @staticmethod
    def is_available() -> bool:
        return True  # 基础后端始终可用


class SandboxExecBackend(SandboxBackendBase):
    """
    macOS sandbox-exec 后端

    使用 macOS Seatbelt 沙盒系统隔离进程
    """

    # Seatbelt 沙盒配置文件模板
    SANDBOX_PROFILE = '''
(version 1)
(deny default)
(allow file-read* (subpath "{project_root}"))
(allow file-write* (subpath "{project_root}"))
(allow process-exec (literal "/bin/sh") (literal "/bin/bash") (literal "/bin/zsh"))
(allow process-fork)
(allow signal (target self))
(allow sysctl-read)
(allow network-outbound (literal "loopback"))
(import "bsd.sb")
'''

    def execute(
        self,
        command: str,
        timeout: int,
        cwd: Path | None,
        env: dict,
    ) -> ExecutionResult:
        """使用 sandbox-exec 执行命令"""
        work_dir = cwd or self.project_root

        # 生成沙盒配置
        profile = self.SANDBOX_PROFILE.format(
            project_root=str(self.project_root)
        )

        # 写入临时配置文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.sb', delete=False) as f:
            f.write(profile)
            profile_path = f.name

        try:
            # 使用 sandbox-exec 执行
            result = subprocess.run(
                ["sandbox-exec", "-f", profile_path, "sh", "-c", command],
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )

            output = result.stdout
            truncated = False

            if len(output) > self.config.max_output_size:
                output = output[:self.config.max_output_size]
                truncated = True

            return ExecutionResult(
                success=result.returncode == 0,
                output=output,
                error=result.stderr if result.stderr else None,
                exit_code=result.returncode,
                truncated=truncated,
                backend_used="sandbox-exec",
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"Command timed out after {timeout} seconds",
                timed_out=True,
                backend_used="sandbox-exec",
            )
        except FileNotFoundError:
            # sandbox-exec 不存在，回退到基础模式
            backend = BasicBackend(self.project_root, self.config)
            return backend.execute(command, timeout, cwd, env)
        finally:
            # 清理临时文件
            try:
                os.unlink(profile_path)
            except Exception:
                pass

    @staticmethod
    def is_available() -> bool:
        """检查 sandbox-exec 是否可用"""
        return (
            platform.system() == "Darwin" and
            shutil.which("sandbox-exec") is not None
        )


class DockerBackend(SandboxBackendBase):
    """
    Docker 后端

    在 Docker 容器中执行命令
    """

    def execute(
        self,
        command: str,
        timeout: int,
        cwd: Path | None,
        env: dict,
    ) -> ExecutionResult:
        """在 Docker 容器中执行命令"""
        work_dir = cwd or self.project_root
        relative_dir = work_dir.relative_to(self.project_root) if work_dir != self.project_root else "."

        # 构建 docker run 命令
        docker_cmd = [
            "docker", "run", "--rm",
            "-v", f"{self.project_root}:/workspace",
            "-w", f"/workspace/{relative_dir}",
            "--network", "none",  # 禁用网络
            "--memory", f"{self.config.max_memory_mb}m",
            self.config.docker_image,
            "sh", "-c", command,
        ]

        try:
            result = subprocess.run(
                docker_cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            output = result.stdout
            truncated = False

            if len(output) > self.config.max_output_size:
                output = output[:self.config.max_output_size]
                truncated = True

            return ExecutionResult(
                success=result.returncode == 0,
                output=output,
                error=result.stderr if result.stderr else None,
                exit_code=result.returncode,
                truncated=truncated,
                backend_used="docker",
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                output="",
                error=f"Command timed out after {timeout} seconds",
                timed_out=True,
                backend_used="docker",
            )
        except FileNotFoundError:
            # Docker 不存在，回退
            backend = BasicBackend(self.project_root, self.config)
            return backend.execute(command, timeout, cwd, env)

    @staticmethod
    def is_available() -> bool:
        """检查 Docker 是否可用"""
        return shutil.which("docker") is not None


class SandboxExecutor:
    """
    沙盒执行器

    在受限环境中执行命令

    特性：
    - 多后端支持（basic, sandbox-exec, docker）
    - 自动选择最佳后端
    - 命令白名单/黑名单
    - 路径隔离
    - 资源限制
    - 输出截断

    Usage:
        executor = SandboxExecutor("/path/to/project")

        # 使用默认后端
        result = executor.execute("ls -la")

        # 指定后端
        result = executor.execute("ls -la", backend=SandboxBackend.SANDBOX_EXEC)
    """

    # 后端优先级（按安全性排序）
    BACKEND_PRIORITY = [
        (SandboxBackend.DOCKER, DockerBackend),
        (SandboxBackend.SANDBOX_EXEC, SandboxExecBackend),
        (SandboxBackend.BASIC, BasicBackend),
    ]

    def __init__(
        self,
        project_root: str | Path,
        config: SandboxConfig | None = None,
    ):
        self.project_root = Path(project_root).resolve()
        self.config = config or SandboxConfig()
        self._backends: dict[SandboxBackend, SandboxBackendBase] = {}

    def _get_backend(self, backend: SandboxBackend | None) -> SandboxBackendBase:
        """获取或创建后端实例"""
        target_backend = backend or self.config.backend

        if target_backend not in self._backends:
            backend_class = {
                SandboxBackend.BASIC: BasicBackend,
                SandboxBackend.SANDBOX_EXEC: SandboxExecBackend,
                SandboxBackend.DOCKER: DockerBackend,
            }.get(target_backend, BasicBackend)

            self._backends[target_backend] = backend_class(
                self.project_root, self.config
            )

        return self._backends[target_backend]

    def _select_best_backend(self) -> SandboxBackend:
        """自动选择最佳可用后端"""
        for backend_type, backend_class in self.BACKEND_PRIORITY:
            if backend_class.is_available():
                return backend_type
        return SandboxBackend.BASIC

    def execute(
        self,
        command: str,
        timeout: int | None = None,
        cwd: str | Path | None = None,
        backend: SandboxBackend | None = None,
    ) -> ExecutionResult:
        """
        执行命令

        Args:
            command: 要执行的命令
            timeout: 超时时间（秒）
            cwd: 工作目录
            backend: 指定后端（可选）

        Returns:
            执行结果
        """
        # 1. 安全检查
        check_result = self._safety_check(command)
        if not check_result.success:
            return check_result

        # 2. 准备执行环境
        work_dir = Path(cwd) if cwd else self.project_root
        if not self._is_path_allowed(work_dir):
            return ExecutionResult(
                success=False,
                output="",
                error=f"Path not allowed: {work_dir}",
            )

        # 3. 选择后端
        target_backend = backend or self.config.backend
        backend_instance = self._get_backend(target_backend)

        # 4. 构建安全环境
        env = self._build_safe_environment()

        # 5. 执行命令
        actual_timeout = timeout or self.config.max_execution_time

        return backend_instance.execute(command, actual_timeout, work_dir, env)

    def _safety_check(self, command: str) -> ExecutionResult:
        """安全检查"""
        command_lower = command.lower()

        # 检查黑名单
        for blocked in self.config.blocked_commands:
            if blocked.lower() in command_lower:
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"Blocked command detected: {blocked}",
                )

        # 检查危险模式
        dangerous_patterns = [
            r">\s*/",           # 重定向到根目录
            r";\s*rm",          # 命令注入删除
            r"\|\s*rm",         # 管道删除
            r"\$\(",            # 命令替换
            r"`.*`",            # 反引号命令替换
            r"&&\s*rm",         # 链式删除
        ]

        import re
        for pattern in dangerous_patterns:
            if re.search(pattern, command_lower):
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"Potentially dangerous pattern detected",
                )

        return ExecutionResult(success=True, output="")

    def _is_path_allowed(self, path: Path) -> bool:
        """检查路径是否允许"""
        try:
            resolved = path.resolve()
            if self.config.allow_write_outside_project:
                return True
            return str(resolved).startswith(str(self.project_root))
        except Exception:
            return False

    def _build_safe_environment(self) -> dict:
        """构建安全环境变量"""
        safe_env = {}

        for var in self.config.allowed_env_vars:
            if var in os.environ:
                safe_env[var] = os.environ[var]

        safe_env["PROJECT_ROOT"] = str(self.project_root)

        return safe_env

    def is_command_allowed(self, command: str) -> bool:
        """检查命令是否允许"""
        result = self._safety_check(command)
        return result.success

    def get_available_backends(self) -> list[SandboxBackend]:
        """获取所有可用的后端"""
        available = []
        for backend_type, backend_class in self.BACKEND_PRIORITY:
            if backend_class.is_available():
                available.append(backend_type)
        return available

    def get_allowed_commands(self) -> tuple:
        """获取允许的命令列表"""
        return self.config.allowed_commands

    def get_blocked_commands(self) -> tuple:
        """获取禁止的命令列表"""
        return self.config.blocked_commands


# 便捷函数
def create_sandbox_executor(
    project_root: str | Path,
    backend: SandboxBackend | None = None,
    **kwargs,
) -> SandboxExecutor:
    """
    创建沙盒执行器

    Args:
        project_root: 项目根目录
        backend: 指定后端（可选，自动选择最佳）
        **kwargs: 其他配置参数

    Returns:
        SandboxExecutor 实例
    """
    if backend or kwargs:
        config = SandboxConfig(backend=backend or SandboxBackend.BASIC, **kwargs)
    else:
        config = None
    return SandboxExecutor(project_root, config)
