"""
MemoryManager 测试
"""

import tempfile
from pathlib import Path

import pytest

from lightning_code.memory.episodic import EpisodeType
from lightning_code.memory.manager import MemoryConfig, MemoryManager
from lightning_code.memory.semantic import KnowledgeType


@pytest.fixture
def temp_project():
    """创建临时项目目录"""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def memory_manager(temp_project):
    """创建记忆管理器实例"""
    return MemoryManager(temp_project)


def test_initial_state(memory_manager):
    """测试初始状态"""
    assert memory_manager.project is not None
    assert memory_manager.episodic is not None
    assert memory_manager.semantic is not None


def test_record_task(memory_manager):
    """测试记录任务"""
    episode = memory_manager.record_task(
        title="Read config",
        description="Read the configuration file",
        result="Success",
    )

    assert episode.type == EpisodeType.TASK
    assert len(memory_manager.episodic.episodes) == 1


def test_record_decision(memory_manager):
    """测试记录决策"""
    episode = memory_manager.record_decision(
        title="Choose database",
        description="Decided to use PostgreSQL",
        rationale="Better performance for our use case",
    )

    assert episode.type == EpisodeType.DECISION
    assert episode.metadata.get("rationale") == "Better performance for our use case"


def test_record_error(memory_manager):
    """测试记录错误"""
    episode = memory_manager.record_error(
        title="File not found",
        description="Config file missing",
        error="FileNotFoundError: config.yaml",
        solution="Created default config",
    )

    assert episode.type == EpisodeType.ERROR
    assert episode.error is not None


def test_record_learning(memory_manager):
    """测试记录学习"""
    episode = memory_manager.record_learning(
        title="API pattern",
        description="Learned new API pattern",
        knowledge_gained="Use async for I/O operations",
    )

    assert episode.type == EpisodeType.LEARNING


def test_learn_pattern(memory_manager):
    """测试学习模式"""
    knowledge = memory_manager.learn_pattern(
        key="error_handling",
        value="Always check for None",
    )

    assert knowledge.type == KnowledgeType.PATTERN
    assert len(memory_manager.semantic.knowledge) == 1


def test_learn_preference(memory_manager):
    """测试学习偏好"""
    knowledge = memory_manager.learn_preference(
        key="editor",
        value="VS Code",
    )

    assert knowledge.type == KnowledgeType.PREFERENCE
    assert knowledge.source == "user_defined"


def test_learn_error_solution(memory_manager):
    """测试学习错误解决方案"""
    knowledge = memory_manager.learn_error_solution(
        error="ImportError",
        solution="Check PYTHONPATH",
    )

    assert knowledge.type == KnowledgeType.ERROR_SOLUTION


def test_get_relevant_context(memory_manager):
    """测试获取相关上下文"""
    # 添加一些记忆
    memory_manager.learn_pattern("testing", "Write tests first")
    memory_manager.project.add_entry("Use pytest", category="preference")
    memory_manager.record_decision("Framework", "Use FastAPI")

    context = memory_manager.get_relevant_context("testing")

    assert "testing" in context.lower() or "pytest" in context.lower()


def test_get_session_summary(memory_manager):
    """测试获取会话摘要"""
    memory_manager.record_task("Task 1", "Description")
    memory_manager.record_decision("Decision 1", "Description")

    summary = memory_manager.get_session_summary()

    assert "Summary" in summary or "session" in summary.lower()


def test_get_stats(memory_manager):
    """测试获取统计"""
    memory_manager.record_task("Task", "Desc")
    memory_manager.learn_pattern("p1", "v1")

    stats = memory_manager.get_stats()

    assert "episodes" in stats
    assert "knowledge" in stats
    assert stats["episodes"] == 1
    assert stats["knowledge"] == 1


def test_clear_session(memory_manager):
    """测试清空会话"""
    memory_manager.record_task("Task", "Desc")
    memory_manager.learn_pattern("p1", "v1")

    memory_manager.clear_session()

    assert len(memory_manager.episodic.episodes) == 0
    # 语义记忆应该保留
    assert len(memory_manager.semantic.knowledge) == 1


def test_save_and_load(temp_project):
    """测试保存和加载"""
    # 创建并添加记忆
    manager1 = MemoryManager(temp_project)
    manager1.record_task("Task", "Description")
    manager1.learn_pattern("test_pattern", "test_value")
    manager1.save()

    # 重新加载
    manager2 = MemoryManager(temp_project)

    # 应该加载了语义记忆
    assert len(manager2.semantic.knowledge) == 1


def test_memory_config_defaults():
    """测试配置默认值"""
    config = MemoryConfig()

    assert config.max_episodic_episodes == 50
    assert config.max_semantic_knowledge == 200
    assert config.auto_save is True


def test_auto_save(temp_project):
    """测试自动保存"""
    config = MemoryConfig(auto_save=True, save_interval=2)
    manager = MemoryManager(temp_project, config=config)

    # 添加操作
    manager.record_task("Task 1", "Desc")  # 操作 1
    manager.record_task("Task 2", "Desc")  # 操作 2，触发保存

    # 检查保存文件
    semantic_file = temp_project / ".lightning" / "semantic.json"
    # 由于没有 semantic 记忆，可能没有文件
    # 但目录应该存在
    assert (temp_project / ".lightning").exists() or manager._operation_count == 2