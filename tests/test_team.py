"""
Agent Team 测试
"""

import pytest
from unittest.mock import Mock, patch

from lightning_code.team import (
    AgentTeam,
    TeamMember,
    TeamRole,
    TeamConfig,
    TeamMessage,
    TeamResult,
)


class TestTeamConfig:
    """测试配置"""

    def test_default_config(self):
        """默认配置"""
        config = TeamConfig()

        assert config.name == "Agent Team"
        assert config.max_members == 5
        assert config.enable_broadcast is True
        assert config.parallel_execution is True

    def test_custom_config(self):
        """自定义配置"""
        config = TeamConfig(
            name="Custom Team",
            max_members=10,
            parallel_execution=False,
        )

        assert config.name == "Custom Team"
        assert config.max_members == 10
        assert config.parallel_execution is False


class TestTeamMessage:
    """测试消息"""

    def test_create_message(self):
        """创建消息"""
        msg = TeamMessage(
            id="msg_001",
            sender="member_1",
            receiver="member_2",
            content="Hello",
        )

        assert msg.id == "msg_001"
        assert msg.sender == "member_1"
        assert msg.receiver == "member_2"
        assert msg.content == "Hello"
        assert msg.message_type == "message"

    def test_broadcast_message(self):
        """广播消息"""
        msg = TeamMessage(
            id="msg_002",
            sender="leader",
            receiver=None,
            content="Broadcast message",
            message_type="broadcast",
        )

        assert msg.receiver is None
        assert msg.message_type == "broadcast"


class TestTeamMember:
    """测试成员"""

    def test_create_member(self):
        """创建成员"""
        member = TeamMember(
            id="member_001",
            name="Test Member",
            role=TeamRole.WORKER,
        )

        assert member.id == "member_001"
        assert member.name == "Test Member"
        assert member.role == TeamRole.WORKER
        assert member.is_active is True

    def test_member_hash(self):
        """成员哈希"""
        member1 = TeamMember(id="m1", name="M1", role=TeamRole.WORKER)
        member2 = TeamMember(id="m1", name="M2", role=TeamRole.LEADER)
        member3 = TeamMember(id="m2", name="M1", role=TeamRole.WORKER)

        # 相同 ID 应该有相同哈希
        assert hash(member1) == hash(member2)
        assert hash(member1) != hash(member3)


class TestAgentTeam:
    """测试团队"""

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
    def team(self, mock_provider, mock_tools):
        """创建团队"""
        return AgentTeam("测试团队", mock_provider, mock_tools)

    def test_initial_state(self, team):
        """初始状态"""
        stats = team.get_stats()
        assert stats["members"] == 0
        assert stats["has_leader"] is False

    def test_add_member(self, team):
        """添加成员"""
        member = team.add_member(
            member_id="worker1",
            name="工作者1",
            role=TeamRole.WORKER,
        )

        assert member.id == "worker1"
        assert team.get_member("worker1") is not None
        assert team.get_stats()["members"] == 1

    def test_add_leader(self, team):
        """添加领导者"""
        team.add_member("leader1", "组长", TeamRole.LEADER)

        leader = team.get_leader()
        assert leader is not None
        assert leader.role == TeamRole.LEADER
        assert team.get_stats()["has_leader"] is True

    def test_add_member_full(self, mock_provider, mock_tools):
        """团队已满"""
        config = TeamConfig(max_members=2)
        team = AgentTeam("小团队", mock_provider, mock_tools, config)

        team.add_member("m1", "M1", TeamRole.LEADER)
        team.add_member("m2", "M2", TeamRole.WORKER)

        with pytest.raises(ValueError, match="Team is full"):
            team.add_member("m3", "M3", TeamRole.WORKER)

    def test_add_duplicate_member(self, team):
        """添加重复成员"""
        team.add_member("m1", "M1", TeamRole.WORKER)

        with pytest.raises(ValueError, match="already exists"):
            team.add_member("m1", "M1", TeamRole.WORKER)

    def test_remove_member(self, team):
        """移除成员"""
        team.add_member("m1", "M1", TeamRole.WORKER)

        success = team.remove_member("m1")
        assert success
        assert team.get_member("m1") is None

    def test_remove_nonexistent_member(self, team):
        """移除不存在的成员"""
        success = team.remove_member("nonexistent")
        assert not success

    def test_remove_leader(self, team):
        """移除领导者后重新选择"""
        team.add_member("leader1", "Leader1", TeamRole.LEADER)
        team.add_member("leader2", "Leader2", TeamRole.LEADER)

        # 移除第一个领导者
        team.remove_member("leader1")

        # 应该有新的领导者
        leader = team.get_leader()
        assert leader is not None
        assert leader.id == "leader2"

    def test_get_members_by_role(self, team):
        """按角色获取成员"""
        team.add_member("w1", "Worker1", TeamRole.WORKER)
        team.add_member("w2", "Worker2", TeamRole.WORKER)
        team.add_member("r1", "Reviewer", TeamRole.REVIEWER)

        workers = team.get_members_by_role(TeamRole.WORKER)
        assert len(workers) == 2

        reviewers = team.get_members_by_role(TeamRole.REVIEWER)
        assert len(reviewers) == 1

    def test_send_message(self, team):
        """发送消息"""
        team.add_member("m1", "M1", TeamRole.WORKER)
        team.add_member("m2", "M2", TeamRole.WORKER)

        msg = team.send_message("m1", "m2", "Hello")

        assert msg.sender == "m1"
        assert msg.receiver == "m2"
        assert msg.content == "Hello"

        messages = team.get_messages()
        assert len(messages) == 1

    def test_broadcast_message(self, team):
        """广播消息"""
        team.add_member("leader", "Leader", TeamRole.LEADER)
        team.add_member("w1", "Worker1", TeamRole.WORKER)

        msg = team.broadcast("leader", "Team announcement")

        assert msg.receiver is None
        assert msg.message_type == "broadcast"

    def test_broadcast_disabled(self, mock_provider, mock_tools):
        """禁用广播"""
        config = TeamConfig(enable_broadcast=False)
        team = AgentTeam("Team", mock_provider, mock_tools, config)

        team.add_member("m1", "M1", TeamRole.LEADER)
        team.add_member("m2", "M2", TeamRole.WORKER)

        with pytest.raises(ValueError, match="Broadcast is disabled"):
            team.broadcast("m1", "Message")

    def test_send_message_invalid_sender(self, team):
        """无效发送者"""
        team.add_member("m1", "M1", TeamRole.WORKER)

        with pytest.raises(ValueError, match="Sender"):
            team.send_message("invalid", "m1", "Hello")

    def test_send_message_invalid_receiver(self, team):
        """无效接收者"""
        team.add_member("m1", "M1", TeamRole.WORKER)

        with pytest.raises(ValueError, match="Receiver"):
            team.send_message("m1", "invalid", "Hello")

    def test_on_message(self, team):
        """消息处理器"""
        team.add_member("m1", "M1", TeamRole.WORKER)
        team.add_member("m2", "M2", TeamRole.WORKER)

        received = []

        def handler(msg):
            received.append(msg)

        team.on_message("m2", handler)

        team.send_message("m1", "m2", "Hello")

        assert len(received) == 1
        assert received[0].content == "Hello"

    def test_get_messages_for_member(self, team):
        """获取成员相关消息"""
        team.add_member("m1", "M1", TeamRole.LEADER)
        team.add_member("m2", "M2", TeamRole.WORKER)
        team.add_member("m3", "M3", TeamRole.WORKER)

        team.send_message("m1", "m2", "To M2")
        team.send_message("m1", "m3", "To M3")
        team.broadcast("m1", "To All")

        m2_messages = team.get_messages("m2")
        assert len(m2_messages) == 2  # 点对点 + 广播

    def test_message_history_limit(self, mock_provider, mock_tools):
        """消息历史限制"""
        config = TeamConfig(message_history_limit=5)
        team = AgentTeam("Team", mock_provider, mock_tools, config)

        team.add_member("m1", "M1", TeamRole.LEADER)
        team.add_member("m2", "M2", TeamRole.WORKER)

        # 发送多条消息
        for i in range(10):
            team.send_message("m1", "m2", f"Message {i}")

        # 应该只保留最后 5 条
        messages = team.get_messages()
        assert len(messages) <= 5


class TestAgentTeamExecution:
    """测试团队执行"""

    @pytest.fixture
    def mock_provider(self):
        """模拟 Provider"""
        provider = Mock(spec=["chat"])
        provider.chat.return_value = {"content": "执行成功"}
        return provider

    @pytest.fixture
    def mock_tools(self):
        """模拟工具注册表"""
        tools = Mock()
        tools.get_tool_schemas.return_value = []
        tools.get_tool_descriptions.return_value = ""
        return tools

    @pytest.fixture
    def team(self, mock_provider, mock_tools):
        """创建完整团队"""
        team = AgentTeam("执行团队", mock_provider, mock_tools)
        team.add_member("leader", "组长", TeamRole.LEADER)
        team.add_member("worker", "开发者", TeamRole.WORKER)
        return team

    @pytest.mark.asyncio
    async def test_execute_without_leader(self, mock_provider, mock_tools):
        """没有领导者时执行"""
        team = AgentTeam("Team", mock_provider, mock_tools)
        team.add_member("worker", "Worker", TeamRole.WORKER)

        result = await team.execute("Test task")

        assert not result.success
        assert "No leader" in result.error

    @pytest.mark.asyncio
    async def test_execute_success(self, team, mock_provider):
        """执行成功"""
        mock_provider.chat.return_value = {"content": "任务完成"}

        result = await team.execute("测试任务")

        assert result.success
        assert result.output != ""

    @pytest.mark.asyncio
    async def test_execute_with_timeout(self, mock_provider, mock_tools):
        """执行超时"""
        import time

        def slow_chat(*args, **kwargs):
            time.sleep(5)
            return {"content": "完成"}

        mock_provider.chat = slow_chat

        config = TeamConfig(task_timeout=1)
        team = AgentTeam("Team", mock_provider, mock_tools, config)
        team.add_member("leader", "Leader", TeamRole.LEADER)

        result = await team.execute("Test")

        assert not result.success
        assert "timed out" in result.error.lower()

    def test_execute_sync(self, team, mock_provider):
        """同步执行"""
        mock_provider.chat.return_value = {"content": "同步成功"}

        result = team.execute_sync("测试任务")

        assert result.success

    def test_get_stats(self, team):
        """获取统计"""
        stats = team.get_stats()

        assert stats["name"] == "执行团队"
        assert stats["members"] == 2
        assert stats["has_leader"] is True
        assert stats["roles"]["leader"] == 1
        assert stats["roles"]["worker"] == 1
