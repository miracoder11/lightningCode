"""
Interactive Chat Mode - REPL 风格交互式聊天

提供类似 Claude Code 的交互式编程体验
"""

import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from ..agent import Agent, AgentConfig
from ..context import ContextManager
from ..memory import MemoryManager
from ..provider import ClaudeProvider
from ..security import SandboxExecutor
from ..session import SessionManager
from ..slash_commands import (
    CommandContext,
    SlashCommandRegistry,
)
from ..tools import ToolRegistry

try:
    from ..mcp import MCPClient
except ImportError:
    MCPClient = None


class ChatState(Enum):
    """聊天状态"""
    IDLE = "idle"
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING = "waiting"
    ERROR = "error"


@dataclass
class ChatConfig:
    """交互聊天配置"""
    # Agent 配置
    model: str = "qwen3.5-plus"
    max_iterations: int = 50
    max_tokens: int = 4096
    temperature: float = 0.0
    # 显示配置
    show_thinking: bool = True
    show_timing: bool = True
    show_memory: bool = False
    show_adversarial: bool = False
    # 颜色配置
    use_color: bool = True
    # 沙盒配置
    sandbox_enabled: bool = False
    # 项目路径
    project_root: str | None = None
    # 历史记录
    history_file: str = ".lightning_code_history"
    max_history_size: int = 100
    save_history: bool = True
    # 敏感信息
    api_keys_to_redact: bool = True
    # 日志
    log_file: str = ".lightning_code.log"
    log_level: str = "INFO"


class InteractiveChat:
    """
    交互式聊天界面

    提供 REPL 风格的交互式编程体验，特点：
    - 自然对话流程
    - 上下文持久化
    - 会话管理
    - 斜杠命令集成
    - 工具执行
    - 错误处理和优雅退出
    """

    # 颜色常量
    COLORS = {
        "reset": "\033[0m",
        "green": "\033[32m",
        "blue": "\033[34m",
        "yellow": "\033[33m",
        "cyan": "\033[36m",
        "red": "\033[31m",
        "bold": "\033[1m",
    }

    def __init__(
        self,
        provider: ClaudeProvider | None = None,
        tools: ToolRegistry | None = None,
        session_manager: SessionManager | None = None,
        project_root: Path | None = None,
        config: ChatConfig | None = None,
    ):
        """初始化交互式聊天"""
        self._config = config or ChatConfig()
        self._provider = provider
        self._tools = tools or ToolRegistry()
        self._session_manager = session_manager
        self._project_root = Path(project_root) if project_root else Path.cwd()
        self._session = None

        # 状态
        self._state = ChatState.IDLE
        self._running = False
        self._iteration = 0
        self._start_time: datetime | None = None
        self._last_response_time: datetime | None = None

        # 历史
        self._history: list[dict[str, Any]] = []

        # Agent
        self._agent: Agent | None = None

        # 斜杠命令
        self._slash_registry = SlashCommandRegistry()
        self._setup_slash_commands()

        # 日志
        self._logger = logging.getLogger("lightning_code.interactive")
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(
                logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
            )
            self._logger.addHandler(handler)
            self._logger.setLevel(getattr(logging, self._config.log_level))

        # MCP 客户端
        self._mcp_client = None

        # 加载历史
        if self._config.save_history:
            self._load_history()

        # 设置 readline
        self._setup_readline()

    def _setup_readline(self):
        """设置 readline 功能"""
        try:
            import readline
            # 设置历史文件
            history_file = self._get_history_file()
            if history_file.exists():
                readline.read_history_file(str(history_file))
        except ImportError:
            pass  # Windows 或没有 readline

    def _setup_slash_commands(self):
        """设置斜杠命令 - 使用内置注册表"""
        # SlashCommandRegistry 已自动注册内置命令
        pass

    def _get_history_file(self) -> Path:
        """获取历史文件路径"""
        if self._config.project_root:
            return Path(self._config.project_root) / self._config.history_file
        return self._project_root / self._config.history_file

    @property
    def state(self) -> ChatState:
        """获取当前状态"""
        return self._state

    @property
    def iteration(self) -> int:
        """获取当前迭代次数"""
        return self._iteration

    @property
    def project_root(self) -> Path:
        """获取项目根目录"""
        return self._project_root

    @property
    def tools(self) -> ToolRegistry:
        """获取工具注册表"""
        return self._tools

    @property
    def memory(self) -> MemoryManager | None:
        """获取记忆管理器"""
        if self._agent:
            return self._agent.memory
        return None

    @property
    def agent(self) -> Agent | None:
        """获取 Agent"""
        return self._agent

    @property
    def mcp_client(self):
        """获取 MCP 客户端"""
        return self._mcp_client

    def get_history(self) -> list[dict[str, Any]]:
        """获取历史记录"""
        return self._history.copy()

    def _colorize(self, text: str, color: str) -> str:
        """添加颜色"""
        if not self._config.use_color:
            return text
        return f"{self.COLORS.get(color, '')}{text}{self.COLORS['reset']}"

    def _print(self, message: str = "", end: str = "\n"):
        """打印消息"""
        print(message, end=end)

    def _print_error(self, message: str):
        """打印错误消息"""
        self._print(self._colorize(f"❌ {message}", "red"))

    def _print_success(self, message: str):
        """打印成功消息"""
        self._print(self._colorize(f"✓ {message}", "green"))

    def _print_info(self, message: str):
        """打印信息消息"""
        self._print(self._colorize(f"ℹ {message}", "cyan"))

    def _print_warning(self, message: str):
        """打印警告消息"""
        self._print(self._colorize(f"⚠ {message}", "yellow"))

    def _print_welcome(self):
        """打印欢迎信息"""
        welcome = r"""
    ╭────────────────────────────────────────╮
    │                                        │
    │   ⚡ Lightning Code                    │
    │   Interactive Programming Assistant    │
    │                                        │
    ╰────────────────────────────────────────╯
        """
        self._print(self._colorize(welcome, "cyan"))
        self._print()

    def _print_help(self):
        """打印帮助信息"""
        self._print()
        self._print(self._colorize("可用命令:", "bold"))
        self._print("  /help          显示帮助信息")
        self._print("  /exit          退出交互式聊天")
        self._print("  /clear         清除当前会话")
        self._print("  /status        显示状态")
        self._print("  /session       会话管理")
        self._print("  /tools         列出可用工具")
        self._print("  /config        显示当前配置")
        self._print("  /stats         显示运行统计")
        self._print("  /memory        记忆管理")
        self._print("  /save          保存会话")
        self._print("  /load          加载会话")
        self._print("  /compact       压缩上下文")
        self._print()

    def _print_timing(self):
        """打印时间信息"""
        if self._config.show_timing and self._last_response_time and self._start_time:
            elapsed = (self._last_response_time - self._start_time).total_seconds()
            self._print(self._colorize(f"⏱ 耗时: {elapsed:.2f}s", "yellow"))

    def _add_to_history(self, role: str, content: str | None) -> None:
        """添加消息到历史"""
        self._history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _save_history(self):
        """保存会话历史"""
        history_file = self._get_history_file()
        try:
            with open(history_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "history": self._history[-self._config.max_history_size:],
                        "start_time": self._start_time.isoformat() if self._start_time else None,
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        except Exception as e:
            self._logger.error(f"保存历史失败: {e}")

    def _load_history(self):
        """加载会话历史"""
        history_file = self._get_history_file()
        if not history_file.exists():
            return
        try:
            with open(history_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._history = data.get("history", [])
                if data.get("start_time"):
                    self._start_time = datetime.fromisoformat(
                        data["start_time"].replace("Z", "+00:00")
                    )
        except Exception as e:
            self._logger.error(f"加载历史失败: {e}")

    def _clear_history(self):
        """清除历史"""
        self._history = []
        if self._config.save_history:
            self._save_history()

    def _compact_history(self) -> None:
        """压缩历史以节省空间"""
        if len(self._history) <= self._config.max_history_size:
            return
        self._history = self._history[-self._config.max_history_size:]
        self._save_history()

    def _handle_slash_command(self, command: str) -> str | None:
        """处理斜杠命令"""
        if not self._slash_registry:
            return None

        # 解析命令
        parsed = self._slash_registry.parse(command)
        if parsed[0] is None:
            return None

        cmd_name = parsed[0]

        # 创建上下文
        ctx = CommandContext(
            agent=self._agent,
            session_id=self._session.id if self._session else None,
        )

        # 执行命令
        try:
            should_continue, result = self._slash_registry.execute(command, ctx)
            self._add_to_history("system", f"执行命令: /{cmd_name}")

            # 如果是退出命令
            if not should_continue:
                self._running = False

            return result
        except Exception as e:
            self._print_error(f"命令执行失败: {e}")
            return f"错误: {e}"

    def _process_message(self, message: str) -> str:
        """处理普通消息"""
        if not self._provider:
            return "错误: 未配置 Provider"

        try:
            self._state = ChatState.THINKING
            self._start_time = datetime.now(timezone.utc)

            # 调用 Agent 或直接调用 Provider
            if self._agent:
                response = self._agent.run(message)
            else:
                result = self._provider.chat([{"role": "user", "content": message}])
                response = result.get("content", "")

            self._last_response_time = datetime.now(timezone.utc)
            self._state = ChatState.IDLE

            return response

        except Exception as e:
            self._state = ChatState.ERROR
            self._logger.error(f"处理消息失败: {e}")
            return f"错误: {e}"

    def _print_response(self, response: str):
        """打印响应"""
        if self._config.show_thinking:
            self._print(self._colorize("\n🤔 思考完成", "green"))

        self._print()
        self._print(response)
        self._print()

        self._print_timing()

        if self._config.show_memory and self.memory:
            self._print(self._colorize(f"\n📊 记忆使用: {self.memory.get_stats()}", "cyan"))

    def start(self):
        """启动交互式聊天"""
        self._running = True
        self._state = ChatState.IDLE
        self._start_time = datetime.now(timezone.utc)

        # 打印欢迎信息
        self._print_welcome()
        self._print(f"Lightning Code v0.1.0")
        self._print(f"项目目录: {self._project_root}")
        self._print()
        self._print_help()

        # 主循环
        while self._running:
            try:
                # 读取输入
                self._print(self._colorize("Lightning Code > ", "green"), end="")
                user_input = input().strip()

                if not user_input:
                    continue

                # 处理斜杠命令
                if user_input.startswith("/"):
                    result = self._handle_slash_command(user_input)
                    if result:
                        self._print(result)
                    continue

                # 处理退出命令
                if user_input.lower() in ("exit", "quit", "q"):
                    self._running = False
                    break

                # 处理普通消息
                self._add_to_history("user", user_input)
                response = self._process_message(user_input)
                self._add_to_history("assistant", response)
                self._print_response(response)

                # 保存历史
                if self._config.save_history:
                    self._save_history()

                # 保存会话
                if self._session and self._session_manager:
                    self._session_manager.save_session(self._session)

            except KeyboardInterrupt:
                self._print()
                self._print_warning("按 Ctrl+C 再次退出，或输入 /exit")
                try:
                    input()
                except KeyboardInterrupt:
                    self._running = False
                    break
            except EOFError:
                self._print()
                self._running = False
                break
            except Exception as e:
                self._print_error(f"发生错误: {e}")
                self._logger.exception("交互循环错误")

        # 清理
        self._cleanup()

    def _cleanup(self):
        """清理资源"""
        self._print()
        self._print_info("正在保存会话...")

        if self._config.save_history:
            self._save_history()

        self._print_success("会话已保存")
        self._print(self._colorize("再见! 👋", "cyan"))

    def stop(self):
        """停止交互式聊天"""
        self._running = False

    def run_once(self, message: str) -> str:
        """单次运行（非交互模式）"""
        self._add_to_history("user", message)
        response = self._process_message(message)
        self._add_to_history("assistant", response)

        if self._config.save_history:
            self._save_history()

        return response


# 导出
__all__ = ["InteractiveChat", "ChatConfig", "ChatState"]
