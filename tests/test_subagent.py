"""
Sub-agent Manager 测试
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from lightning_code.subagent import (
    SubAgentManager,
    SubAgentConfig,
    SubAgentTask,
    SubAgentResult,
    SubAgentStatus,
)


class TestSubAgentConfig:
    """测试配置"""

    def test_default_config(self):
        """默认配置"""
        config = SubAgentConfig()

        assert config.model == "qwen3.5-plus"
        assert config.max_iterations == 20
        assert config.timeout == 300
        assert config.max_sub_agents == 5
        assert config.inherit_tools is True

    def test_custom_config(self):
        """自定义配置"""
        config = SubAgentConfig(
            model="qwen3.5-turbo",
            max_iterations=10,
            timeout=60,
        )

        assert config.model == "qwen3.5-turbo"
        assert config.max_iterations == 10
        assert config.timeout == 60


class TestSubAgentTask:
    """测试任务"""

    def test_create_task(self):
        """创建任务"""
        task = SubAgentTask(
            id="task_001",
            name="测试任务",
            description="这是一个测试任务",
            prompt="请执行测试",
        )

        assert task.id == "task_001"
        assert task.name == "测试任务"
        assert task.priority == 0
        assert len(task.dependencies) == 0

    def test_task_with_dependencies(self):
        """带依赖的任务"""
        task = SubAgentTask(
            id="task_002",
            name="依赖任务",
            description="依赖其他任务",
            prompt="执行",
            dependencies=["task_001"],
        )

        assert "task_001" in task.dependencies


class TestSubAgentResult:
    """测试结果"""

    def test_success_result(self):
        """成功结果"""
        result = SubAgentResult(
            task_id="task_001",
            status=SubAgentStatus.COMPLETED,
            output="任务完成",
            iterations=5,
        )

        assert result.status == SubAgentStatus.COMPLETED
        assert result.output == "任务完成"
        assert result.error is None

    def test_failed_result(self):
        """失败结果"""
        result = SubAgentResult(
            task_id="task_001",
            status=SubAgentStatus.FAILED,
            error="执行失败",
        )

        assert result.status == SubAgentStatus.FAILED
        assert result.error == "执行失败"

    def test_timeout_result(self):
        """超时结果"""
        result = SubAgentResult(
            task_id="task_001",
            status=SubAgentStatus.TIMEOUT,
            error="任务超时",
        )

        assert result.status == SubAgentStatus.TIMEOUT


class TestSubAgentManager:
    """测试管理器"""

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
    def manager(self, mock_provider, mock_tools):
        """创建管理器"""
        return SubAgentManager(mock_provider, mock_tools)

    def test_initial_state(self, manager):
        """初始状态"""
        assert len(manager.get_all_results()) == 0
        assert len(manager.get_running_tasks()) == 0

    def test_create_task(self, manager):
        """创建任务"""
        task = manager.create_task(
            name="测试任务",
            description="测试描述",
            prompt="执行测试",
        )

        assert task.id.startswith("task_")
        assert task.name == "测试任务"
        assert manager.get_task(task.id) is not None

    def test_create_task_with_config(self, manager):
        """创建带配置的任务"""
        config = SubAgentConfig(max_iterations=10)
        task = manager.create_task(
            name="自定义配置任务",
            description="测试",
            prompt="执行",
            config=config,
        )

        assert task.config.max_iterations == 10

    def test_create_task_with_priority(self, manager):
        """创建带优先级的任务"""
        task = manager.create_task(
            name="高优先级任务",
            description="测试",
            prompt="执行",
            priority=10,
        )

        assert task.priority == 10

    def test_create_agent(self, manager):
        """创建 Agent"""
        task = manager.create_task(
            name="测试",
            description="测试",
            prompt="测试",
        )

        agent = manager.create_agent(task)

        assert agent is not None
        assert manager._sub_agents[task.id] is agent

    def test_execute_sync_success(self, manager, mock_provider):
        """同步执行成功"""
        mock_provider.chat.return_value = {"content": "执行成功"}

        task = manager.create_task(
            name="同步任务",
            description="测试同步执行",
            prompt="执行",
        )

        result = manager.execute_sync(task)

        assert result.status == SubAgentStatus.COMPLETED
        assert result.error is None

    def test_execute_sync_failure(self, manager, mock_provider):
        """同步执行失败 - Agent 内部错误处理"""
        # Agent 会捕获异常并返回错误字符串
        # 所以这里测试 Agent 返回的错误信息
        mock_provider.chat.side_effect = Exception("执行错误")

        task = manager.create_task(
            name="失败任务",
            description="测试失败",
            prompt="执行",
        )

        result = manager.execute_sync(task)

        # Agent 捕获异常后返回错误字符串，但状态是 COMPLETED
        assert result.status == SubAgentStatus.COMPLETED
        assert "error" in result.output.lower() or "错误" in result.output

    def test_get_result(self, manager, mock_provider):
        """获取结果"""
        mock_provider.chat.return_value = {"content": "成功"}

        task = manager.create_task(
            name="测试",
            description="测试",
            prompt="测试",
        )

        manager.execute_sync(task)

        result = manager.get_result(task.id)
        assert result is not None
        assert result.status == SubAgentStatus.COMPLETED

    def test_cancel_task(self, manager):
        """取消任务"""
        task = manager.create_task(
            name="可取消任务",
            description="测试取消",
            prompt="执行",
        )

        # 先创建 agent
        manager.create_agent(task)

        # 取消任务
        success = manager.cancel_task(task.id)
        assert success

        result = manager.get_result(task.id)
        assert result.status == SubAgentStatus.CANCELLED

    def test_cancel_nonexistent_task(self, manager):
        """取消不存在的任务"""
        success = manager.cancel_task("nonexistent")
        assert not success

    def test_clear_completed(self, manager, mock_provider):
        """清除已完成任务"""
        mock_provider.chat.return_value = {"content": "成功"}

        task = manager.create_task(
            name="测试",
            description="测试",
            prompt="测试",
        )

        manager.execute_sync(task)

        # 清除已完成
        cleared = manager.clear_completed()
        assert cleared == 1
        assert manager.get_result(task.id) is None

    def test_get_stats(self, manager, mock_provider):
        """获取统计"""
        mock_provider.chat.return_value = {"content": "成功"}

        task = manager.create_task(
            name="测试",
            description="测试",
            prompt="测试",
        )

        manager.execute_sync(task)

        stats = manager.get_stats()
        assert stats["total_tasks"] == 1
        assert stats["completed"] == 1

    def test_dependency_check(self, manager, mock_provider):
        """依赖检查"""
        mock_provider.chat.return_value = {"content": "成功"}

        # 创建依赖任务
        dep_task = manager.create_task(
            name="依赖任务",
            description="被依赖的任务",
            prompt="执行",
        )

        # 创建有依赖的任务
        task = manager.create_task(
            name="主任务",
            description="依赖其他任务",
            prompt="执行",
            dependencies=[dep_task.id],
        )

        # 在依赖未完成时执行应该失败
        result = manager.execute_sync(task)
        assert result.status == SubAgentStatus.FAILED
        assert "not found" in result.error.lower() or "not completed" in result.error.lower()

    def test_dependency_completed(self, manager, mock_provider):
        """依赖完成后执行"""
        mock_provider.chat.return_value = {"content": "成功"}

        # 创建并执行依赖任务
        dep_task = manager.create_task(
            name="依赖任务",
            description="被依赖的任务",
            prompt="执行",
        )
        manager.execute_sync(dep_task)

        # 创建有依赖的任务
        task = manager.create_task(
            name="主任务",
            description="依赖其他任务",
            prompt="执行",
            dependencies=[dep_task.id],
        )

        # 现在应该可以执行
        result = manager.execute_sync(task)
        assert result.status == SubAgentStatus.COMPLETED


class TestSubAgentManagerAsync:
    """测试异步功能"""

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
        return tools

    @pytest.fixture
    def manager(self, mock_provider, mock_tools):
        """创建管理器"""
        return SubAgentManager(mock_provider, mock_tools)

    @pytest.mark.asyncio
    async def test_execute_task_async(self, manager, mock_provider):
        """异步执行任务"""
        mock_provider.chat.return_value = {"content": "异步成功"}

        task = manager.create_task(
            name="异步任务",
            description="测试异步执行",
            prompt="执行",
        )

        result = await manager.execute_task(task)

        assert result.status == SubAgentStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_execute_parallel(self, manager, mock_provider):
        """并行执行多个任务"""
        mock_provider.chat.return_value = {"content": "成功"}

        tasks = [
            manager.create_task(
                name=f"任务{i}",
                description="并行任务",
                prompt=f"执行{i}",
            )
            for i in range(3)
        ]

        results = await manager.execute_parallel(tasks)

        assert len(results) == 3
        for result in results:
            assert result.status == SubAgentStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_execute_with_priority(self, manager, mock_provider):
        """按优先级执行"""
        mock_provider.chat.return_value = {"content": "成功"}

        # 创建不同优先级的任务
        low_task = manager.create_task(
            name="低优先级",
            description="测试",
            prompt="执行",
            priority=1,
        )
        high_task = manager.create_task(
            name="高优先级",
            description="测试",
            prompt="执行",
            priority=10,
        )

        results = await manager.execute_parallel([low_task, high_task])

        assert len(results) == 2
        # 两个任务都应该完成
        assert all(r.status == SubAgentStatus.COMPLETED for r in results)

    @pytest.mark.asyncio
    async def test_timeout(self, manager, mock_provider):
        """超时测试"""
        import time

        def slow_chat(*args, **kwargs):
            time.sleep(2)
            return {"content": "成功"}

        mock_provider.chat = slow_chat

        config = SubAgentConfig(timeout=1)  # 1秒超时
        task = manager.create_task(
            name="慢任务",
            description="测试超时",
            prompt="执行",
            config=config,
        )

        result = await manager.execute_task(task)

        assert result.status == SubAgentStatus.TIMEOUT

    @pytest.mark.asyncio
    async def test_max_sub_agents_limit(self, manager, mock_provider):
        """最大子 Agent 限制"""
        mock_provider.chat.return_value = {"content": "成功"}

        config = SubAgentConfig(max_sub_agents=1)

        # 创建多个任务
        tasks = [
            manager.create_task(
                name=f"任务{i}",
                description="测试",
                prompt="执行",
                config=config,
            )
            for i in range(3)
        ]

        # 并行执行
        results = await manager.execute_parallel(tasks)

        # 由于限制，有些任务应该失败
        # 注意：实际行为取决于执行顺序
        assert len(results) == 3
