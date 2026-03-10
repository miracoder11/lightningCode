"""
CLI 交互实现
"""

import os
import sys
from pathlib import Path

import click
from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax

from .agent import Agent, AgentConfig
from .provider import ClaudeProvider
from .tools import ToolRegistry
from .slash_commands import SlashCommandRegistry, CommandContext, execute_command, is_command

# 加载环境变量
load_dotenv()

# Rich console
console = Console()

# 斜杠命令注册表
slash_registry = SlashCommandRegistry()


def create_agent(project_root: str | None = None) -> Agent:
    """创建 Agent 实例"""
    # 获取 API Key
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        console.print("[red]Error: ANTHROPIC_API_KEY not found[/red]")
        console.print("Please set it in .env file or environment variable")
        sys.exit(1)

    # 获取模型
    model = os.environ.get("ANTHROPIC_MODEL", "qwen3.5-plus")
    base_url = os.environ.get("ANTHROPIC_BASE_URL")

    # 创建组件
    provider = ClaudeProvider(api_key=api_key, model=model, base_url=base_url)
    tools = ToolRegistry(project_root=project_root)
    config = AgentConfig(
        model=model,
        max_iterations=int(os.environ.get("MAX_ITERATIONS", "50"))
    )

    return Agent(provider=provider, tools=tools, config=config)


def print_response(response: str):
    """打印响应"""
    console.print()
    console.print(Panel(response, title="Lightning Code", border_style="blue"))


def print_tool_call(name: str, args: dict):
    """打印工具调用"""
    args_str = ", ".join(f"{k}={v!r}" for k, v in args.items())
    console.print(f"[yellow]⚡ Tool: {name}({args_str})[/yellow]")


@click.group()
def main():
    """Lightning Code - AI Coding Assistant"""
    pass


@main.command()
@click.option("--project", "-p", default=".", help="Project directory")
def chat(project: str):
    """Start interactive chat session"""
    project_root = str(Path(project).resolve())

    console.print(Panel.fit(
        "[bold blue]Lightning Code[/bold blue] - AI Coding Assistant\n"
        f"Project: {project_root}\n\n"
        "Type your message and press Enter.\n"
        "Type /help for available commands.\n"
        "Use Ctrl+C to exit.",
        border_style="blue"
    ))

    # 创建 Agent
    agent = create_agent(project_root)

    # 创建 Prompt Session
    history_file = Path.home() / ".lightning_code_history"
    session: PromptSession = PromptSession(
        history=FileHistory(str(history_file))
    )

    # 创建命令上下文
    cmd_ctx = CommandContext(
        agent=agent,
        console=console,
    )

    # 主循环
    while True:
        try:
            # 获取用户输入
            user_input = session.prompt("\n> ", multiline=False)

            if not user_input.strip():
                continue

            # 处理斜杠命令
            if is_command(user_input):
                should_continue, output = slash_registry.execute(user_input, cmd_ctx)
                if output:
                    console.print(output)
                if not should_continue:
                    break
                continue

            # 运行 Agent
            console.print("[dim]Thinking...[/dim]", end="\r")

            response = agent.run(user_input)

            # 打印响应
            print_response(response)

        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted. Press Ctrl+C again to exit.[/yellow]")
            continue
        except EOFError:
            break


@main.command()
@click.argument("prompt")
@click.option("--project", "-p", default=".", help="Project directory")
def run(prompt: str, project: str):
    """Run a single prompt and exit"""
    project_root = str(Path(project).resolve())

    # 创建 Agent
    agent = create_agent(project_root)

    # 运行
    response = agent.run(prompt)
    print_response(response)


@main.command()
def tools():
    """List available tools"""
    tools_registry = ToolRegistry()

    console.print("[bold]Available Tools:[/bold]\n")

    for name, tool in tools_registry.tools.items():
        console.print(f"  [yellow]{name}[/yellow]")
        console.print(f"    {tool.description}")
        console.print()


if __name__ == "__main__":
    main()