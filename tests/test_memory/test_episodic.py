"""
EpisodicMemory 测试
"""

import pytest

from lightning_code.memory.episodic import Episode, EpisodeType, EpisodicMemory


@pytest.fixture
def episodic_memory():
    """创建情景记忆实例"""
    return EpisodicMemory(session_id="test_session")


def test_initial_state(episodic_memory):
    """测试初始状态"""
    assert len(episodic_memory.episodes) == 0
    assert episodic_memory.session_id == "test_session"


def test_add_episode(episodic_memory):
    """测试添加情景"""
    episode = episodic_memory.add_episode(
        type=EpisodeType.TASK,
        title="Read config file",
        description="Read the project configuration file",
    )

    assert len(episodic_memory.episodes) == 1
    assert episode.type == EpisodeType.TASK
    assert episode.title == "Read config file"


def test_add_episode_with_tool_calls(episodic_memory):
    """测试添加带工具调用的情景"""
    tool_calls = [{"name": "read_file", "args": {"path": "/config.py"}}]

    episode = episodic_memory.add_episode(
        type=EpisodeType.TASK,
        title="Read file",
        description="Reading config",
        tool_calls=tool_calls,
        result="file content",
    )

    assert episode.tool_calls == tool_calls
    assert episode.result == "file content"


def test_get_episodes(episodic_memory):
    """测试获取情景"""
    episodic_memory.add_episode(EpisodeType.TASK, "Task 1", "Desc 1")
    episodic_memory.add_episode(EpisodeType.DECISION, "Decision 1", "Desc 2")
    episodic_memory.add_episode(EpisodeType.ERROR, "Error 1", "Desc 3")

    # 获取所有
    all_episodes = episodic_memory.get_episodes()
    assert len(all_episodes) == 3

    # 按类型过滤
    tasks = episodic_memory.get_episodes(type=EpisodeType.TASK)
    assert len(tasks) == 1

    # 限制数量
    recent = episodic_memory.get_episodes(limit=2)
    assert len(recent) == 2


def test_get_recent_decisions(episodic_memory):
    """测试获取最近决策"""
    episodic_memory.add_episode(EpisodeType.TASK, "Task", "Desc")
    episodic_memory.add_episode(EpisodeType.DECISION, "Decision 1", "Desc")
    episodic_memory.add_episode(EpisodeType.DECISION, "Decision 2", "Desc")
    episodic_memory.add_episode(EpisodeType.DECISION, "Decision 3", "Desc")

    decisions = episodic_memory.get_recent_decisions(limit=2)
    assert len(decisions) == 2


def test_get_errors(episodic_memory):
    """测试获取错误"""
    episodic_memory.add_episode(EpisodeType.TASK, "Task", "Desc")
    episodic_memory.add_episode(EpisodeType.ERROR, "Error 1", "Desc", error="File not found")
    episodic_memory.add_episode(EpisodeType.ERROR, "Error 2", "Desc", error="Permission denied")

    errors = episodic_memory.get_errors()
    assert len(errors) == 2


def test_get_summary(episodic_memory):
    """测试获取摘要"""
    episodic_memory.add_episode(EpisodeType.TASK, "Task 1", "Desc")
    episodic_memory.add_episode(EpisodeType.DECISION, "Decision 1", "Made a choice")
    episodic_memory.add_episode(EpisodeType.ERROR, "Error 1", "Something went wrong")

    summary = episodic_memory.get_summary()

    assert "test_session" in summary
    assert "task: 1" in summary.lower()
    assert "decision: 1" in summary.lower()
    assert "error: 1" in summary.lower()


def test_episode_to_dict(episodic_memory):
    """测试情景序列化"""
    episode = episodic_memory.add_episode(
        type=EpisodeType.TASK,
        title="Test",
        description="Description",
    )

    data = episode.to_dict()

    assert data["type"] == "task"
    assert data["title"] == "Test"
    assert "created_at" in data


def test_episode_from_dict():
    """测试情景反序列化"""
    data = {
        "id": "test_001",
        "type": "decision",
        "title": "Test Title",
        "description": "Test Description",
        "created_at": "2024-01-01T12:00:00",
        "tool_calls": [],
        "result": None,
        "error": None,
        "metadata": {},
    }

    episode = Episode.from_dict(data)

    assert episode.id == "test_001"
    assert episode.type == EpisodeType.DECISION


def test_episodic_memory_serialization(episodic_memory):
    """测试情景记忆序列化"""
    episodic_memory.add_episode(EpisodeType.TASK, "Task 1", "Desc")

    data = episodic_memory.to_dict()
    assert "session_id" in data
    assert "episodes" in data

    # 反序列化
    memory2 = EpisodicMemory.from_dict(data)
    assert len(memory2.episodes) == 1


def test_max_episodes():
    """测试最大情景数量"""
    memory = EpisodicMemory()
    memory.MAX_EPISODES = 10

    # 添加超过限制的情景
    for i in range(15):
        memory.add_episode(EpisodeType.TASK, f"Task {i}", "Desc")

    # 应该被限制
    assert len(memory.episodes) <= memory.MAX_EPISODES + 1  # +1 for summary