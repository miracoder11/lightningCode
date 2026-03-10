"""
Agent Team Coordinator - 团队协调器

管理多个 Agent 协作完成复杂任务
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

from ..agent import Agent, AgentConfig
from ..provider import ClaudeProvider
from ..tools import ToolRegistry


class TeamRole(Enum):
    """团队角色"""
    LEADER = "leader"           # 领导者 - 协调和决策
    WORKER = "worker"           # 巧行者 - 执行具体任务
    REVIEWER = "reviewer"       # 审查者 - 审查和验证
    RESEARCHER = "researcher"   # 研究者 - 收集信息
    SPECIALIST = "specialist"   # 专家 - 特定领域


@dataclass
class TeamConfig:
    """团队配置"""
    # 团队名称
    name: str = "Agent Team"

    # 最大成员数
    max_members: int = 5

    # 通信配置
    enable_broadcast: bool = True  # 允许广播消息
    message_history_limit: int = 100  # 消息历史限制

    # 执行配置
    parallel_execution: bool = True  # 并行执行
    max_parallel_tasks: int = 3  # 最大并行任务数

    # 超时配置
    task_timeout: int = 300  # 任务超时（秒）
    team_timeout: int = 600  # 团队总超时（秒）


@dataclass
class TeamMessage:
    """团队消息"""
    id: str
    sender: str  # 发送者 ID
    receiver: str | None  # 接收者 ID（None 表示广播）
    content: str
    message_type: str = "message"  # message, task, result, broadcast
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class TeamMember:
    """团队成员"""
    id: str
    name: str
    role: TeamRole
    agent: Agent | None = None
    speciality: str = ""  # 专长领域
    is_active: bool = True

    def __hash__(self):
        return hash(self.id)


@dataclass
class TeamResult:
    """团队执行结果"""
    success: bool
    output: str
    member_results: dict[str, Any] = field(default_factory=dict)
    messages: list[TeamMessage] = field(default_factory=list)
    execution_time: float = 0.0
    error: str | None = None


class AgentTeam:
    """
    Agent 团队

    管理多个 Agent 协作完成复杂任务

    功能：
    1. 团队成员管理 - 添加、移除成员
    2. 角色分配 - 不同角色有不同职责
    3. 任务分发 - 根据角色分配任务
    4. 成员通信 - 支持点对点和广播通信
    5. 结果汇总 - 收集和整合成员结果

    使用示例：
        team = AgentTeam("开发团队", provider, tools)

        # 添加成员
        team.add_member("leader1", "组长", TeamRole.LEADER)
        team.add_member("worker1", "开发者", TeamRole.WORKER)

        # 执行任务
        result = await team.execute("开发一个登录功能")
    """

    def __init__(
        self,
        name: str,
        provider: ClaudeProvider,
        tools: ToolRegistry,
        config: TeamConfig | None = None,
    ):
        self.name = name
        self.provider = provider
        self.tools = tools
        self.config = config or TeamConfig()

        # 成员管理
        self._members: dict[str, TeamMember] = {}
        self._leader_id: str | None = None

        # 通信
        self._messages: list[TeamMessage] = []
        self._message_handlers: dict[str, list[Callable]] = {}

        # 任务队列
        self._task_queue: list[dict] = []
        self._results: dict[str, Any] = {}

    def add_member(
        self,
        member_id: str,
        name: str,
        role: TeamRole,
        speciality: str = "",
        config: AgentConfig | None = None,
    ) -> TeamMember:
        """
        添加团队成员

        Args:
            member_id: 成员 ID
            name: 成员名称
            role: 团队角色
            speciality: 专长领域
            config: Agent 配置

        Returns:
            创建的成员
        """
        if len(self._members) >= self.config.max_members:
            raise ValueError(f"Team is full (max {self.config.max_members} members)")

        if member_id in self._members:
            raise ValueError(f"Member {member_id} already exists")

        # 创建 Agent
        agent_config = config or AgentConfig()
        agent = Agent(
            provider=self.provider,
            tools=self.tools,
            config=agent_config,
        )

        # 创建成员
        member = TeamMember(
            id=member_id,
            name=name,
            role=role,
            agent=agent,
            speciality=speciality,
        )

        self._members[member_id] = member

        # 设置领导者
        if role == TeamRole.LEADER and self._leader_id is None:
            self._leader_id = member_id

        return member

    def remove_member(self, member_id: str) -> bool:
        """
        移除团队成员

        Args:
            member_id: 成员 ID

        Returns:
            是否成功移除
        """
        if member_id not in self._members:
            return False

        del self._members[member_id]

        if self._leader_id == member_id:
            # 重新选择领导者
            self._leader_id = None
            for mid, member in self._members.items():
                if member.role == TeamRole.LEADER:
                    self._leader_id = mid
                    break

        return True

    def get_member(self, member_id: str) -> TeamMember | None:
        """获取成员"""
        return self._members.get(member_id)

    def get_members_by_role(self, role: TeamRole) -> list[TeamMember]:
        """按角色获取成员"""
        return [m for m in self._members.values() if m.role == role]

    def get_leader(self) -> TeamMember | None:
        """获取领导者"""
        if self._leader_id:
            return self._members.get(self._leader_id)
        return None

    def send_message(
        self,
        sender_id: str,
        receiver_id: str | None,
        content: str,
        message_type: str = "message",
    ) -> TeamMessage:
        """
        发送消息

        Args:
            sender_id: 发送者 ID
            receiver_id: 接收者 ID（None 表示广播）
            content: 消息内容
            message_type: 消息类型

        Returns:
            创建的消息
        """
        if sender_id not in self._members:
            raise ValueError(f"Sender {sender_id} not in team")

        if receiver_id and receiver_id not in self._members:
            raise ValueError(f"Receiver {receiver_id} not in team")

        # 广播消息检查
        if receiver_id is None and not self.config.enable_broadcast:
            raise ValueError("Broadcast is disabled")

        message = TeamMessage(
            id=str(uuid4()),
            sender=sender_id,
            receiver=receiver_id,
            content=content,
            message_type=message_type,
        )

        self._messages.append(message)

        # 限制历史消息
        if len(self._messages) > self.config.message_history_limit:
            self._messages = self._messages[-self.config.message_history_limit:]

        # 触发消息处理器
        self._dispatch_message(message)

        return message

    def broadcast(self, sender_id: str, content: str) -> TeamMessage:
        """
        广播消息

        Args:
            sender_id: 发送者 ID
            content: 消息内容

        Returns:
            创建的消息
        """
        return self.send_message(sender_id, None, content, "broadcast")

    def get_messages(
        self,
        member_id: str | None = None,
        limit: int = 50,
    ) -> list[TeamMessage]:
        """
        获取消息

        Args:
            member_id: 成员 ID（None 表示所有消息）
            limit: 返回数量限制

        Returns:
            消息列表
        """
        if member_id:
            messages = [
                m for m in self._messages
                if m.sender == member_id or m.receiver == member_id or m.receiver is None
            ]
        else:
            messages = self._messages

        return messages[-limit:]

    def on_message(self, member_id: str, handler: Callable) -> None:
        """
        注册消息处理器

        Args:
            member_id: 成员 ID
            handler: 处理函数
        """
        if member_id not in self._message_handlers:
            self._message_handlers[member_id] = []
        self._message_handlers[member_id].append(handler)

    def _dispatch_message(self, message: TeamMessage) -> None:
        """分发消息到处理器"""
        if message.receiver:
            # 点对点消息
            handlers = self._message_handlers.get(message.receiver, [])
            for handler in handlers:
                try:
                    handler(message)
                except Exception:
                    pass
        else:
            # 广播消息
            for member_id, handlers in self._message_handlers.items():
                if member_id != message.sender:
                    for handler in handlers:
                        try:
                            handler(message)
                        except Exception:
                            pass

    async def execute(self, task: str) -> TeamResult:
        """
        执行团队任务

        Args:
            task: 任务描述

        Returns:
            执行结果
        """
        import time

        start_time = time.time()

        try:
            # 1. 领导者分解任务
            leader = self.get_leader()
            if not leader:
                return TeamResult(
                    success=False,
                    output="",
                    error="No leader in team",
                )

            # 让领导者分析任务
            leader_prompt = f"""作为团队领导者，请分析以下任务并分配给团队成员：

任务：{task}

团队成员：
{self._format_team_members()}

请输出：
1. 任务分析
2. 分配给每个成员的具体任务（JSON 格式）
"""
            leader_result = await asyncio.wait_for(
                asyncio.to_thread(leader.agent.run, leader_prompt),
                timeout=self.config.task_timeout,
            )

            # 2. 并行执行成员任务
            member_results = {}

            if self.config.parallel_execution:
                # 并行执行
                tasks = []
                for member_id, member in self._members.items():
                    if member.role != TeamRole.LEADER:
                        member_task = self._create_member_task(member, task, leader_result)
                        tasks.append((member_id, member, member_task))

                # 限制并行数
                for i in range(0, len(tasks), self.config.max_parallel_tasks):
                    batch = tasks[i:i + self.config.max_parallel_tasks]
                    coros = [
                        self._execute_member_task(mid, m, t)
                        for mid, m, t in batch
                    ]
                    results = await asyncio.gather(*coros, return_exceptions=True)
                    for (mid, _, _), result in zip(batch, results):
                        if isinstance(result, Exception):
                            member_results[mid] = f"Error: {result}"
                        else:
                            member_results[mid] = result
            else:
                # 串行执行
                for member_id, member in self._members.items():
                    if member.role != TeamRole.LEADER:
                        member_task = self._create_member_task(member, task, leader_result)
                        result = await self._execute_member_task(member_id, member, member_task)
                        member_results[member_id] = result

            # 3. 汇总结果
            summary_prompt = f"""请汇总以下团队成员的工作结果：

任务：{task}

成员结果：
{self._format_member_results(member_results)}

请输出最终总结。
"""
            final_result = await asyncio.wait_for(
                asyncio.to_thread(leader.agent.run, summary_prompt),
                timeout=self.config.task_timeout,
            )

            return TeamResult(
                success=True,
                output=final_result,
                member_results=member_results,
                messages=self._messages.copy(),
                execution_time=time.time() - start_time,
            )

        except asyncio.TimeoutError:
            return TeamResult(
                success=False,
                output="",
                error="Team execution timed out",
                execution_time=time.time() - start_time,
            )
        except Exception as e:
            return TeamResult(
                success=False,
                output="",
                error=str(e),
                execution_time=time.time() - start_time,
            )

    def execute_sync(self, task: str) -> TeamResult:
        """
        同步执行团队任务

        Args:
            task: 任务描述

        Returns:
            执行结果
        """
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # 如果在异步上下文中，创建新事件循环
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, self.execute(task))
                return future.result()
        else:
            return asyncio.run(self.execute(task))

    async def _execute_member_task(
        self,
        member_id: str,
        member: TeamMember,
        task: str,
    ) -> str:
        """执行成员任务"""
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(member.agent.run, task),
                timeout=self.config.task_timeout,
            )
            return result
        except asyncio.TimeoutError:
            return f"Task timed out after {self.config.task_timeout}s"
        except Exception as e:
            return f"Error: {str(e)}"

    def _create_member_task(
        self,
        member: TeamMember,
        main_task: str,
        leader_analysis: str,
    ) -> str:
        """为成员创建任务"""
        role_instruction = {
            TeamRole.WORKER: "作为执行者，请完成分配给你的具体任务。",
            TeamRole.REVIEWER: "作为审查者，请审查其他成员的工作并提供反馈。",
            TeamRole.RESEARCHER: "作为研究者，请收集和分析相关信息。",
            TeamRole.SPECIALIST: f"作为{member.speciality}领域的专家，请提供专业意见。",
        }

        instruction = role_instruction.get(member.role, "请完成你的任务。")

        return f"""{instruction}

主任务：{main_task}

领导者的任务分配：
{leader_analysis}

请开始工作并输出结果。
"""

    def _format_team_members(self) -> str:
        """格式化团队成员信息"""
        lines = []
        for member in self._members.values():
            lines.append(f"- {member.name} ({member.role.value}): {member.speciality or '通用'}")
        return "\n".join(lines)

    def _format_member_results(self, results: dict[str, str]) -> str:
        """格式化成员结果"""
        lines = []
        for member_id, result in results.items():
            member = self._members.get(member_id)
            if member:
                lines.append(f"【{member.name}】\n{result}\n")
        return "\n".join(lines)

    def get_stats(self) -> dict[str, Any]:
        """获取团队统计"""
        return {
            "name": self.name,
            "members": len(self._members),
            "max_members": self.config.max_members,
            "messages": len(self._messages),
            "has_leader": self._leader_id is not None,
            "roles": {
                role.value: len(self.get_members_by_role(role))
                for role in TeamRole
            },
        }
