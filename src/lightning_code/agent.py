"""
核心 Agent 实现
"""

import json
import signal
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from .provider import ClaudeProvider
from .tools import ToolRegistry


class AgentState(Enum):
    """Agent 状态"""
    IDLE = "idle"
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING_PERMISSION = "waiting_permission"
    COMPLETED = "completed"
    ERROR = "error"
    STOPPED = "stopped"  # 新增：被外部停止


class LoopMode(Enum):
    """循环模式"""
    FINITE = "finite"       # 有限循环（默认）
    INFINITE = "infinite"   # 无限循环


@dataclass
class StopCondition:
    """停止条件"""
    task_complete: bool = True        # 任务完成时停止
    error_threshold: int = 5          # 连续错误次数阈值
    time_limit: int | None = None     # 时间限制（秒）
    token_limit: int | None = None    # Token 限制


@dataclass
class AgentConfig:
    """Agent 配置"""
    model: str = "qwen3.5-plus"
    max_iterations: int = 50
    max_tokens: int = 4096
    temperature: float = 1.0
    auto_approve_safe: bool = True  # 自动批准安全操作
    loop_mode: LoopMode = LoopMode.FINITE  # 循环模式
    stop_condition: StopCondition = field(default_factory=StopCondition)


@dataclass
class StepResult:
    """单步执行结果"""
    state: AgentState
    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    needs_permission: bool = False
    error: str | None = None


class Agent:
    """
    核心 Agent 类

    这个实现专注于核心循环：
    1. 接收用户请求
    2. 调用 LLM 思考
    3. 执行工具
    4. 返回结果

    支持两种循环模式：
    - FINITE: 有限迭代次数
    - INFINITE: 无限循环直到外部停止或满足停止条件
    """

    def __init__(
        self,
        provider: ClaudeProvider,
        tools: ToolRegistry,
        config: AgentConfig | None = None,
    ):
        self.provider = provider
        self.tools = tools
        self.config = config or AgentConfig()

        # 状态
        self.state = AgentState.IDLE
        self.iteration = 0
        self.messages: list[dict] = []

        # 统计
        self._error_count = 0
        self._total_tokens = 0
        self._start_time: float | None = None

        # 停止标志
        self._should_stop = False

        # 外部中断处理
        self._setup_signal_handlers()

        # 系统提示
        self.system_prompt = self._build_system_prompt()

    def _setup_signal_handlers(self):
        """设置信号处理器"""
        def handle_interrupt(signum, frame):
            """处理中断信号"""
            if self._should_stop:
                # 第二次中断，强制退出
                sys.exit(1)
            self._should_stop = True
            self.state = AgentState.STOPPED

        # 注册 SIGINT 处理器
        signal.signal(signal.SIGINT, handle_interrupt)

    def _build_system_prompt(self) -> str:
        """构建系统提示"""
        tool_descriptions = self.tools.get_tool_descriptions()

        return f"""You are Lightning Code, an AI coding assistant.

You help users with software engineering tasks by using the available tools.

## Available Tools

{tool_descriptions}

## Instructions

1. Use tools to accomplish tasks - don't just talk about what you would do
2. Always use absolute paths when reading or writing files
3. Before writing files, read them first to understand existing code
4. Be concise in your responses
5. When done, provide a clear summary of what was done

## Important Rules

- Only use tools that are necessary for the task
- Don't make up information - if you don't know something, say so
- If a tool fails, try to understand why and suggest alternatives
"""

    def run(self, user_request: str) -> str:
        """
        运行 Agent 处理用户请求

        这是主入口点，会持续运行直到完成任务或出错

        支持两种模式：
        - FINITE: 运行直到 max_iterations 或完成
        - INFINITE: 无限运行直到外部停止或停止条件满足
        """
        import time

        # 重置状态
        self.messages = []
        self.iteration = 0
        self._error_count = 0
        self._total_tokens = 0
        self._start_time = time.time()
        self._should_stop = False
        self.state = AgentState.THINKING

        # 添加用户消息
        self.messages.append({
            "role": "user",
            "content": user_request
        })

        # 主循环
        while self._should_continue():
            result = self.step()

            if result.state == AgentState.COMPLETED:
                if self.config.stop_condition.task_complete:
                    self.state = AgentState.COMPLETED
                    return result.content
                # 无限模式下，继续等待新输入
                continue

            if result.state == AgentState.ERROR:
                self._error_count += 1
                if self._error_count >= self.config.stop_condition.error_threshold:
                    self.state = AgentState.ERROR
                    return f"Too many errors ({self._error_count}). Last error: {result.error}"
                # 继续尝试
                continue

            if result.state == AgentState.STOPPED:
                self.state = AgentState.STOPPED
                return "Agent stopped by external signal"

            self.iteration += 1

        # 检查停止原因
        if self._should_stop:
            self.state = AgentState.STOPPED
            return "Agent stopped by external signal"

        # 超过最大迭代次数（仅 FINITE 模式）
        self.state = AgentState.ERROR
        return f"Exceeded maximum iterations ({self.config.max_iterations})"

    def _should_continue(self) -> bool:
        """检查是否应该继续运行"""
        import time

        # 外部停止信号
        if self._should_stop:
            return False

        # 无限模式
        if self.config.loop_mode == LoopMode.INFINITE:
            return True

        # 有限模式：检查迭代次数
        if self.iteration >= self.config.max_iterations:
            return False

        # 检查时间限制
        if self.config.stop_condition.time_limit:
            elapsed = time.time() - (self._start_time or 0)
            if elapsed >= self.config.stop_condition.time_limit:
                return False

        # 检查 token 限制
        if self.config.stop_condition.token_limit:
            if self._total_tokens >= self.config.stop_condition.token_limit:
                return False

        return True

    def stop(self):
        """外部停止 Agent"""
        self._should_stop = True

    def step(self) -> StepResult:
        """
        执行一步 Agent 循环

        返回当前状态和结果
        """
        self.state = AgentState.THINKING

        try:
            # 调用 LLM
            response = self.provider.chat(
                messages=self.messages,
                system_prompt=self.system_prompt,
                tools=self.tools.get_tool_schemas(),
                max_tokens=self.config.max_tokens,
            )

            # 检查是否有工具调用
            if response.get("tool_calls"):
                return self._handle_tool_calls(response)

            # 没有工具调用，检查是否结束
            content = response.get("content", "")

            # 添加助手消息
            self.messages.append({
                "role": "assistant",
                "content": content
            })

            return StepResult(
                state=AgentState.COMPLETED,
                content=content
            )

        except Exception as e:
            return StepResult(
                state=AgentState.ERROR,
                error=str(e)
            )

    def _handle_tool_calls(self, response: dict) -> StepResult:
        """处理工具调用"""
        tool_calls = response.get("tool_calls", [])
        content = response.get("content", "")

        # 添加助手消息（包含工具调用）
        self.messages.append({
            "role": "assistant",
            "content": content,
            "tool_calls": tool_calls
        })

        # 执行每个工具调用
        tool_results = []
        for tool_call in tool_calls:
            tool_name = tool_call.get("name")
            tool_args = tool_call.get("args", {})
            tool_id = tool_call.get("id")

            # 检查权限
            if not self.config.auto_approve_safe:
                # MVP: 简单地询问用户
                approved = self._ask_permission(tool_name, tool_args)
                if not approved:
                    tool_results.append({
                        "tool_call_id": tool_id,
                        "content": f"Permission denied for tool: {tool_name}"
                    })
                    continue

            # 执行工具
            try:
                result = self.tools.execute(tool_name, **tool_args)
                tool_results.append({
                    "tool_call_id": tool_id,
                    "content": result
                })
            except Exception as e:
                tool_results.append({
                    "tool_call_id": tool_id,
                    "content": f"Error executing {tool_name}: {str(e)}"
                })

        # 添加工具结果到消息
        self.messages.append({
            "role": "user",
            "content": tool_results
        })

        return StepResult(
            state=AgentState.EXECUTING,
            content=content,
            tool_calls=tool_calls
        )

    def _ask_permission(self, tool_name: str, args: dict) -> bool:
        """询问用户权限"""
        print(f"\n⚡ Tool: {tool_name}")
        print(f"   Args: {json.dumps(args, indent=2)}")
        response = input("   Proceed? [y/N]: ")
        return response.lower() == "y"

    def add_message(self, role: str, content: str | list):
        """添加消息到上下文"""
        self.messages.append({
            "role": role,
            "content": content
        })

    def get_conversation(self) -> list[dict]:
        """获取完整对话历史"""
        return self.messages.copy()

    def get_stats(self) -> dict:
        """获取运行统计"""
        import time
        return {
            "iterations": self.iteration,
            "total_tokens": self._total_tokens,
            "error_count": self._error_count,
            "state": self.state.value,
            "elapsed_time": time.time() - (self._start_time or time.time()),
            "loop_mode": self.config.loop_mode.value,
        }