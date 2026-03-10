"""
斜杠命令系统

支持 /help, /clear, /exit, /compact, /save, /load 等命令
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Awaitable


class CommandType(Enum):
    """命令类型"""
    BUILTIN = "builtin"      # 内置命令
    SESSION = "session"      # 会话相关
    SYSTEM = "system"        # 系统命令


@dataclass
class SlashCommand:
    """斜杠命令定义"""
    name: str                           # 命令名称（不含 /）
    description: str                    # 描述
    handler: Callable[..., Awaitable[str] | str]  # 处理函数
    aliases: list[str] = field(default_factory=list)  # 别名
    command_type: CommandType = CommandType.BUILTIN
    usage: str = ""                     # 使用说明
    examples: list[str] = field(default_factory=list)  # 示例

    def get_full_names(self) -> list[str]:
        """获取所有命令名（包括别名）"""
        return [f"/{self.name}"] + [f"/{a}" for a in self.aliases]


@dataclass
class CommandContext:
    """命令执行上下文"""
    agent: Any = None                    # Agent 实例
    session_id: str | None = None        # 会话 ID
    console: Any = None                  # Rich console
    args: str = ""                       # 命令参数
    raw_input: str = ""                  # 原始输入


class SlashCommandRegistry:
    """
    斜杠命令注册表

    Usage:
        registry = SlashCommandRegistry()

        # 注册命令
        @registry.register("hello")
        def hello_cmd(ctx: CommandContext) -> str:
            return "Hello!"

        # 执行命令
        result = registry.execute("/hello", ctx)
    """

    def __init__(self):
        self._commands: dict[str, SlashCommand] = {}
        self._aliases: dict[str, str] = {}
        self._register_builtin_commands()

    def _register_builtin_commands(self):
        """注册内置命令"""

        # /help - 显示帮助
        self.register(SlashCommand(
            name="help",
            description="显示可用命令列表",
            handler=self._cmd_help,
            aliases=["?"],
            usage="/help [command]",
            examples=["/help", "/help clear"],
        ))

        # /exit - 退出程序
        self.register(SlashCommand(
            name="exit",
            description="退出 Lightning Code",
            handler=self._cmd_exit,
            aliases=["quit", "q"],
            command_type=CommandType.SYSTEM,
        ))

        # /clear - 清屏
        self.register(SlashCommand(
            name="clear",
            description="清空屏幕",
            handler=self._cmd_clear,
            aliases=["cls"],
        ))

        # /compact - 压缩上下文
        self.register(SlashCommand(
            name="compact",
            description="压缩对话上下文以释放 token",
            handler=self._cmd_compact,
            usage="/compact",
        ))

        # /save - 保存会话
        self.register(SlashCommand(
            name="save",
            description="保存当前会话",
            handler=self._cmd_save,
            usage="/save [name]",
            examples=["/save", "/save my_session"],
            command_type=CommandType.SESSION,
        ))

        # /load - 加载会话
        self.register(SlashCommand(
            name="load",
            description="加载保存的会话",
            handler=self._cmd_load,
            usage="/load [name]",
            examples=["/load", "/load my_session"],
            command_type=CommandType.SESSION,
        ))

        # /sessions - 列出会话
        self.register(SlashCommand(
            name="sessions",
            description="列出所有保存的会话",
            handler=self._cmd_sessions,
            command_type=CommandType.SESSION,
        ))

        # /model - 切换模型
        self.register(SlashCommand(
            name="model",
            description="显示或切换当前模型",
            handler=self._cmd_model,
            usage="/model [model_name]",
            examples=["/model", "/model qwen3-max"],
        ))

        # /tools - 列出工具
        self.register(SlashCommand(
            name="tools",
            description="列出可用的工具",
            handler=self._cmd_tools,
            aliases=["t"],
        ))

        # /mcp - MCP 服务器管理
        self.register(SlashCommand(
            name="mcp",
            description="管理 MCP 服务器连接",
            handler=self._cmd_mcp,
            usage="/mcp [connect|disconnect|list|tools] [args]",
            examples=["/mcp list", "/mcp connect filesystem"],
        ))

        # /status - 显示状态
        self.register(SlashCommand(
            name="status",
            description="显示当前状态",
            handler=self._cmd_status,
            aliases=["info"],
        ))

        # /reset - 重置对话
        self.register(SlashCommand(
            name="reset",
            description="重置对话（清空历史）",
            handler=self._cmd_reset,
            command_type=CommandType.SESSION,
        ))

    def register(self, command: SlashCommand) -> None:
        """注册命令"""
        self._commands[command.name] = command
        for alias in command.aliases:
            self._aliases[alias] = command.name

    def get(self, name: str) -> SlashCommand | None:
        """获取命令"""
        # 移除前导 /
        name = name.lstrip("/")

        # 先查主命令
        if name in self._commands:
            return self._commands[name]

        # 再查别名
        if name in self._aliases:
            return self._commands.get(self._aliases[name])

        return None

    def list_all(self) -> list[SlashCommand]:
        """列出所有命令"""
        return list(self._commands.values())

    def list_by_type(self, command_type: CommandType) -> list[SlashCommand]:
        """按类型列出命令"""
        return [
            cmd for cmd in self._commands.values()
            if cmd.command_type == command_type
        ]

    def is_command(self, input_str: str) -> bool:
        """检查输入是否是命令"""
        stripped = input_str.strip()
        return stripped.startswith("/")

    def parse(self, input_str: str) -> tuple[str | None, str]:
        """
        解析输入

        Returns:
            (command_name, args) 或 (None, input_str) 如果不是命令
        """
        stripped = input_str.strip()
        if not stripped.startswith("/"):
            return None, input_str

        parts = stripped.split(None, 1)
        cmd_name = parts[0][1:]  # 移除 /
        args = parts[1] if len(parts) > 1 else ""

        return cmd_name, args

    def execute(self, input_str: str, ctx: CommandContext) -> tuple[bool, str]:
        """
        执行命令

        Returns:
            (should_continue, output)
            should_continue: True 表示继续程序，False 表示退出
        """
        cmd_name, args = self.parse(input_str)

        if cmd_name is None:
            return True, ""

        command = self.get(cmd_name)
        if command is None:
            return True, f"Unknown command: /{cmd_name}. Type /help for available commands."

        # 设置参数
        ctx.args = args
        ctx.raw_input = input_str

        try:
            result = command.handler(ctx)

            # 处理异步函数
            import asyncio
            if asyncio.iscoroutine(result):
                result = asyncio.run(result)

            # 检查是否是退出命令
            should_continue = command.name not in ("exit", "quit")
            return should_continue, result

        except Exception as e:
            return True, f"Command error: {e}"

    # === 内置命令处理函数 ===

    def _cmd_help(self, ctx: CommandContext) -> str:
        """帮助命令"""
        lines = ["[bold]Available Commands:[/bold]\n"]

        # 按类型分组
        for cmd_type in CommandType:
            cmds = self.list_by_type(cmd_type)
            if not cmds:
                continue

            type_name = cmd_type.value.upper()
            lines.append(f"[bold cyan]{type_name}:[/bold cyan]")

            for cmd in cmds:
                aliases = f" ({', '.join('/' + a for a in cmd.aliases)})" if cmd.aliases else ""
                lines.append(f"  [yellow]/{cmd.name}[/yellow]{aliases}")
                lines.append(f"    {cmd.description}")
                if cmd.usage:
                    lines.append(f"    Usage: {cmd.usage}")

            lines.append("")

        return "\n".join(lines)

    def _cmd_exit(self, ctx: CommandContext) -> str:
        """退出命令"""
        return "[yellow]Goodbye![/yellow]"

    def _cmd_clear(self, ctx: CommandContext) -> str:
        """清屏命令"""
        if ctx.console:
            ctx.console.clear()
        return ""

    def _cmd_compact(self, ctx: CommandContext) -> str:
        """压缩上下文"""
        if ctx.agent and hasattr(ctx.agent, "compact"):
            result = ctx.agent.compact()
            return f"[green]Context compacted. Saved {result.get('tokens_saved', 0)} tokens.[/green]"
        return "[yellow]Compact not implemented yet.[/yellow]"

    def _cmd_save(self, ctx: CommandContext) -> str:
        """保存会话"""
        name = ctx.args.strip() or None
        if ctx.agent and hasattr(ctx.agent, "save_session"):
            ctx.agent.save_session(name)
            return f"[green]Session saved: {name or 'default'}[/green]"
        return "[yellow]Session save not implemented yet.[/yellow]"

    def _cmd_load(self, ctx: CommandContext) -> str:
        """加载会话"""
        name = ctx.args.strip() or None
        if ctx.agent and hasattr(ctx.agent, "load_session"):
            ctx.agent.load_session(name)
            return f"[green]Session loaded: {name or 'default'}[/green]"
        return "[yellow]Session load not implemented yet.[/yellow]"

    def _cmd_sessions(self, ctx: CommandContext) -> str:
        """列出会话"""
        if ctx.agent and hasattr(ctx.agent, "list_sessions"):
            sessions = ctx.agent.list_sessions()
            if not sessions:
                return "[yellow]No saved sessions.[/yellow]"
            lines = ["[bold]Saved Sessions:[/bold]"]
            for s in sessions:
                lines.append(f"  - {s}")
            return "\n".join(lines)
        return "[yellow]Session list not implemented yet.[/yellow]"

    def _cmd_model(self, ctx: CommandContext) -> str:
        """显示或切换模型"""
        new_model = ctx.args.strip()
        if ctx.agent and hasattr(ctx.agent, "provider"):
            current = getattr(ctx.agent.provider, "model", "unknown")
            if new_model:
                ctx.agent.provider.model = new_model
                return f"[green]Model switched to: {new_model}[/green]"
            return f"[cyan]Current model: {current}[/cyan]"
        return "[yellow]Model info not available.[/yellow]"

    def _cmd_tools(self, ctx: CommandContext) -> str:
        """列出工具"""
        if ctx.agent and hasattr(ctx.agent, "tools"):
            tools = ctx.agent.tools.tools if hasattr(ctx.agent.tools, "tools") else {}
            lines = ["[bold]Available Tools:[/bold]\n"]
            for name, tool in tools.items():
                desc = getattr(tool, "description", str(tool))[:50]
                lines.append(f"  [yellow]{name}[/yellow]: {desc}...")
            return "\n".join(lines)
        return "[yellow]Tools not available.[/yellow]"

    def _cmd_mcp(self, ctx: CommandContext) -> str:
        """MCP 管理"""
        args = ctx.args.split() if ctx.args else []
        subcmd = args[0] if args else "list"

        if subcmd == "list":
            return "[cyan]MCP servers: Not connected[/cyan]\nUse /mcp connect <server> to connect."
        elif subcmd == "connect":
            server = args[1] if len(args) > 1 else "filesystem"
            return f"[yellow]Connecting to MCP server: {server}...[/yellow]\n(Not implemented yet)"
        elif subcmd == "tools":
            return "[cyan]MCP tools: Run /mcp connect first[/cyan]"
        else:
            return f"[red]Unknown MCP subcommand: {subcmd}[/red]\nUsage: /mcp [list|connect|tools]"

    def _cmd_status(self, ctx: CommandContext) -> str:
        """显示状态"""
        lines = ["[bold]Lightning Code Status:[/bold]\n"]

        if ctx.agent:
            model = getattr(ctx.agent.provider, "model", "unknown") if hasattr(ctx.agent, "provider") else "unknown"
            lines.append(f"  Model: [cyan]{model}[/cyan]")

            if hasattr(ctx.agent, "message_count"):
                lines.append(f"  Messages: [cyan]{ctx.agent.message_count}[/cyan]")

            if hasattr(ctx.agent, "token_count"):
                lines.append(f"  Tokens: [cyan]{ctx.agent.token_count}[/cyan]")

        lines.append(f"  Session: [cyan]{ctx.session_id or 'default'}[/cyan]")

        return "\n".join(lines)

    def _cmd_reset(self, ctx: CommandContext) -> str:
        """重置对话"""
        if ctx.agent and hasattr(ctx.agent, "reset"):
            ctx.agent.reset()
            return "[green]Conversation reset.[/green]"
        return "[yellow]Reset not implemented yet.[/yellow]"


# 全局命令注册表实例
_registry = SlashCommandRegistry()


def get_registry() -> SlashCommandRegistry:
    """获取全局命令注册表"""
    return _registry


def is_command(input_str: str) -> bool:
    """检查是否是命令"""
    return _registry.is_command(input_str)


def execute_command(input_str: str, ctx: CommandContext) -> tuple[bool, str]:
    """执行命令"""
    return _registry.execute(input_str, ctx)
