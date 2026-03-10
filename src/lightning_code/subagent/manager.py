"""
Sub-agent Manager - 子 Agent 管理器

支持主 Agent 创建和管理子 Agent，实现任务委托和并行处理
"""

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

from ..agent import Agent, AgentConfig, AgentState
from ..provider import ClaudeProvider
from ..tools import ToolRegistry


class SubAgentStatus(Enum):
    """子 Agent 状态"""
    PENDING = "pending"       # 等待启动
    RUNNING = "running"       # 运行中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"         # 失败
    TIMEOUT = "timeout"       # 超时
    CANCELLED = "cancelled"   # 已取消


@dataclass
class SubAgentConfig:
    """子 Agent 配置"""
    # Agent 配置
    model: str = "qwen3.5-plus"
    max_iterations: int = 20
    max_tokens: int = 2048
    temperature: float = 0.7

    # 超时设置
    timeout: int = 300  # 秒

    # 资源限制
    max_sub_agents: int = 5  # 最大子 Agent 数量

    # 工具继承
    inherit_tools: bool = True  # 是否继承父 Agent 的工具
    allowed_tools: list[str] | None = None  # 允许的工具列表（None 表示全部）


@dataclass
class SubAgentTask:
    """子 Agent 任务"""
    id: str
    name: str
    description: str
    prompt: str
    config: SubAgentConfig = field(default_factory=SubAgentConfig)
    priority: int = 0  # 优先级（数字越大优先级越高）
    dependencies: list[str] = field(default_factory=list)  # 依赖的任务 ID
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class SubAgentResult:
    """子 Agent 执行结果"""
    task_id: str
    status: SubAgentStatus
    output: str = ""
    error: str | None = None
    execution_time: float = 0.0
    iterations: int = 0
    tokens_used: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class SubAgentManager:
    """
    子 Agent 管理器

    功能：
    1. 创建和管理子 Agent 生命周期
    2. 任务委托和结果收集
    3. 并行执行多个子任务
    4. 任务依赖管理
    5. 资源限制和超时控制

    使用示例：
        manager = SubAgentManager(provider, tools)

        # 创建任务
        task = SubAgentTask(
            id="task_1",
            name="代码审查",
            description="审查 src/main.py",
            prompt="请审查 src/main.py 文件的代码质量",
        )

        # 执行任务
        result = await manager.execute_task(task)

        # 并行执行多个任务
        results = await manager.execute_parallel([task1, task2, task3])
    """

    def __init__(
        self,
        provider: ClaudeProvider,
        tools: ToolRegistry,
        parent_config: AgentConfig | None = None,
    ):
        self.provider = provider
        self.tools = tools
        self.parent_config = parent_config or AgentConfig()

        # 子 Agent 存储
        self._sub_agents: dict[str, Agent] = {}
        self._tasks: dict[str, SubAgentTask] = {}
        self._results: dict[str, SubAgentResult] = {}

        # 运行时状态
        self._running_tasks: set[str] = set()

    def create_task(
        self,
        name: str,
        description: str,
        prompt: str,
        config: SubAgentConfig | None = None,
        priority: int = 0,
        dependencies: list[str] | None = None,
    ) -> SubAgentTask:
        """
        创建子任务

        Args:
            name: 任务名称
            description: 任务描述
            prompt: 发送给子 Agent 的提示
            config: 子 Agent 配置
            priority: 优先级
            dependencies: 依赖的任务 ID

        Returns:
            创建的任务
        """
        task_id = f"task_{uuid.uuid4().hex[:8]}"
        task = SubAgentTask(
            id=task_id,
            name=name,
            description=description,
            prompt=prompt,
            config=config or SubAgentConfig(),
            priority=priority,
            dependencies=dependencies or [],
        )
        self._tasks[task_id] = task
        return task

    def create_agent(self, task: SubAgentTask) -> Agent:
        """
        为任务创建 Agent 实例

        Args:
            task: 子任务

        Returns:
            Agent 实例
        """
        config = task.config

        # 创建 Agent 配置
        agent_config = AgentConfig(
            model=config.model,
            max_iterations=config.max_iterations,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
        )

        # 创建工具注册表
        if config.inherit_tools:
            # 继承父 Agent 的工具
            tool_registry = self.tools
        else:
            # 创建空工具注册表
            tool_registry = ToolRegistry()

        # 如果指定了允许的工具，过滤工具
        if config.allowed_tools:
            # TODO: 实现工具过滤
            pass

        # 创建 Agent
        agent = Agent(
            provider=self.provider,
            tools=tool_registry,
            config=agent_config,
        )

        self._sub_agents[task.id] = agent
        return agent

    async def execute_task(
        self,
        task: SubAgentTask,
    ) -> SubAgentResult:
        """
        执行单个任务

        Args:
            task: 要执行的任务

        Returns:
            执行结果
        """
        import time

        start_time = time.time()

        # 检查是否超过最大子 Agent 数量
        if len(self._running_tasks) >= task.config.max_sub_agents:
            return SubAgentResult(
                task_id=task.id,
                status=SubAgentStatus.FAILED,
                error="Maximum number of sub-agents reached",
            )

        # 检查依赖
        for dep_id in task.dependencies:
            if dep_id not in self._results:
                return SubAgentResult(
                    task_id=task.id,
                    status=SubAgentStatus.FAILED,
                    error=f"Dependency {dep_id} not found",
                )
            dep_result = self._results[dep_id]
            if dep_result.status != SubAgentStatus.COMPLETED:
                return SubAgentResult(
                    task_id=task.id,
                    status=SubAgentStatus.FAILED,
                    error=f"Dependency {dep_id} not completed",
                )

        # 标记为运行中
        self._running_tasks.add(task.id)

        try:
            # 创建 Agent
            agent = self.create_agent(task)

            # 使用超时执行
            try:
                output = await asyncio.wait_for(
                    asyncio.to_thread(agent.run, task.prompt),
                    timeout=task.config.timeout,
                )

                # 收集统计
                stats = agent.get_stats()

                result = SubAgentResult(
                    task_id=task.id,
                    status=SubAgentStatus.COMPLETED,
                    output=output,
                    execution_time=time.time() - start_time,
                    iterations=stats["iterations"],
                    metadata={"agent_state": stats["state"]},
                )

            except asyncio.TimeoutError:
                result = SubAgentResult(
                    task_id=task.id,
                    status=SubAgentStatus.TIMEOUT,
                    error=f"Task timed out after {task.config.timeout} seconds",
                    execution_time=time.time() - start_time,
                )

        except Exception as e:
            result = SubAgentResult(
                task_id=task.id,
                status=SubAgentStatus.FAILED,
                error=str(e),
                execution_time=time.time() - start_time,
            )

        finally:
            self._running_tasks.discard(task.id)

        # 存储结果
        self._results[task.id] = result
        return result

    async def execute_parallel(
        self,
        tasks: list[SubAgentTask],
    ) -> list[SubAgentResult]:
        """
        并行执行多个任务

        Args:
            tasks: 任务列表

        Returns:
            结果列表（与输入顺序一致）
        """
        # 按优先级排序
        sorted_tasks = sorted(tasks, key=lambda t: -t.priority)

        # 分组：有依赖的任务和无依赖的任务
        no_deps = [t for t in sorted_tasks if not t.dependencies]
        with_deps = [t for t in sorted_tasks if t.dependencies]

        results = {}

        # 先执行无依赖的任务
        if no_deps:
            coros = [self.execute_task(t) for t in no_deps]
            no_dep_results = await asyncio.gather(*coros, return_exceptions=True)

            for task, result in zip(no_deps, no_dep_results):
                if isinstance(result, Exception):
                    results[task.id] = SubAgentResult(
                        task_id=task.id,
                        status=SubAgentStatus.FAILED,
                        error=str(result),
                    )
                else:
                    results[task.id] = result

        # 执行有依赖的任务
        for task in with_deps:
            result = await self.execute_task(task)
            results[task.id] = result

        # 按原始顺序返回结果
        return [results.get(t.id) for t in tasks]

    def execute_sync(
        self,
        task: SubAgentTask,
    ) -> SubAgentResult:
        """
        同步执行任务

        Args:
            task: 要执行的任务

        Returns:
            执行结果
        """
        import time

        start_time = time.time()

        # 检查依赖
        for dep_id in task.dependencies:
            if dep_id not in self._results:
                return SubAgentResult(
                    task_id=task.id,
                    status=SubAgentStatus.FAILED,
                    error=f"Dependency {dep_id} not found",
                )

        # 创建 Agent
        agent = self.create_agent(task)

        try:
            output = agent.run(task.prompt)
            stats = agent.get_stats()

            result = SubAgentResult(
                task_id=task.id,
                status=SubAgentStatus.COMPLETED,
                output=output,
                execution_time=time.time() - start_time,
                iterations=stats["iterations"],
            )

        except Exception as e:
            result = SubAgentResult(
                task_id=task.id,
                status=SubAgentStatus.FAILED,
                error=str(e),
                execution_time=time.time() - start_time,
            )

        self._results[task.id] = result
        return result

    def cancel_task(self, task_id: str) -> bool:
        """
        取消任务

        Args:
            task_id: 任务 ID

        Returns:
            是否成功取消
        """
        if task_id in self._sub_agents:
            agent = self._sub_agents[task_id]
            agent.stop()

            self._results[task_id] = SubAgentResult(
                task_id=task_id,
                status=SubAgentStatus.CANCELLED,
            )
            return True

        return False

    def get_result(self, task_id: str) -> SubAgentResult | None:
        """获取任务结果"""
        return self._results.get(task_id)

    def get_task(self, task_id: str) -> SubAgentTask | None:
        """获取任务"""
        return self._tasks.get(task_id)

    def get_all_results(self) -> dict[str, SubAgentResult]:
        """获取所有结果"""
        return self._results.copy()

    def get_running_tasks(self) -> list[str]:
        """获取正在运行的任务 ID"""
        return list(self._running_tasks)

    def clear_completed(self) -> int:
        """
        清除已完成的任务和结果

        Returns:
            清除的数量
        """
        completed_ids = [
            task_id for task_id, result in self._results.items()
            if result.status in (
                SubAgentStatus.COMPLETED,
                SubAgentStatus.FAILED,
                SubAgentStatus.TIMEOUT,
                SubAgentStatus.CANCELLED,
            )
        ]

        for task_id in completed_ids:
            self._tasks.pop(task_id, None)
            self._sub_agents.pop(task_id, None)
            self._results.pop(task_id, None)

        return len(completed_ids)

    def get_stats(self) -> dict[str, Any]:
        """获取管理器统计"""
        total = len(self._tasks)
        completed = sum(
            1 for r in self._results.values()
            if r.status == SubAgentStatus.COMPLETED
        )
        failed = sum(
            1 for r in self._results.values()
            if r.status == SubAgentStatus.FAILED
        )
        running = len(self._running_tasks)

        return {
            "total_tasks": total,
            "completed": completed,
            "failed": failed,
            "running": running,
            "pending": total - completed - failed - running,
        }
