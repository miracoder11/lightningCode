"""
ProjectMemory 测试
"""

import tempfile
from pathlib import Path

import pytest

from lightning_code.memory.project import MemoryEntry, ProjectMemory


@pytest.fixture
def temp_project():
    """创建临时项目目录"""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def project_memory(temp_project):
    """创建项目记忆实例"""
    return ProjectMemory(temp_project)


def test_initial_state(project_memory):
    """测试初始状态"""
    assert len(project_memory.entries) == 0
    assert len(project_memory.rules) == 0
    assert not project_memory._loaded


def test_add_entry(project_memory):
    """测试添加条目"""
    entry = project_memory.add_entry(
        content="Always use type hints",
        category="preference",
        importance=3,
    )

    assert len(project_memory.entries) == 1
    assert entry.content == "Always use type hints"
    assert entry.category == "preference"
    assert entry.importance == 3


def test_get_entries(project_memory):
    """测试获取条目"""
    project_memory.add_entry("Entry 1", category="knowledge", importance=3)
    project_memory.add_entry("Entry 2", category="preference", importance=5)
    project_memory.add_entry("Entry 3", category="knowledge", importance=1)

    # 获取所有
    all_entries = project_memory.get_entries()
    assert len(all_entries) == 3

    # 按类别过滤
    knowledge = project_memory.get_entries(category="knowledge")
    assert len(knowledge) == 2

    # 按重要性过滤
    important = project_memory.get_entries(min_importance=3)
    assert len(important) == 2


def test_search(project_memory):
    """测试搜索"""
    project_memory.add_entry("Use Python 3.10 features")
    project_memory.add_entry("Follow PEP 8 style guide")
    project_memory.add_entry("Write tests first")

    results = project_memory.search("python")
    assert len(results) == 1
    assert "Python" in results[0].content


def test_get_context_string(project_memory):
    """测试获取上下文字符串"""
    project_memory.add_entry("Pattern 1", category="pattern", importance=3)
    project_memory.add_entry("Knowledge 1", category="knowledge", importance=2)
    project_memory.rules = ["Rule 1", "Rule 2"]

    context = project_memory.get_context_string()

    assert "Pattern" in context
    assert "Knowledge" in context
    assert "Rule 1" in context


def test_save_and_load(temp_project):
    """测试保存和加载"""
    # 创建并添加条目
    memory = ProjectMemory(temp_project)
    memory.add_entry("Test entry", category="knowledge")
    memory.rules = ["Rule 1"]

    # 创建 MEMORY.md 文件
    memory_file = temp_project / "MEMORY.md"
    memory_file.write_text("""# Project Memory

## Knowledge
- Existing entry from file
""")

    # 重新加载
    memory2 = ProjectMemory(temp_project)
    memory2.load()

    # 应该从文件加载
    assert len(memory2.entries) > 0


def test_parse_memory_file(project_memory):
    """测试解析 MEMORY.md 文件"""
    content = """# Project Memory

## Knowledge
- Entry 1
- Entry 2

## Pattern
- Pattern 1
"""
    entries = project_memory._parse_memory_file(content)

    assert len(entries) == 3
    assert entries[0].category == "knowledge"
    assert entries[2].category == "pattern"


def test_parse_rules_file(project_memory):
    """测试解析 CLAUDE.md 文件"""
    content = """# Project Rules

- Use type hints
- Write docstrings
- Follow PEP 8
"""
    rules = project_memory._parse_rules_file(content)

    assert len(rules) == 3
    assert "type hints" in rules[0]


def test_max_entries(project_memory):
    """测试最大条目限制"""
    project_memory.MAX_ENTRIES = 10

    # 添加超过限制的条目
    for i in range(15):
        project_memory.add_entry(f"Entry {i}", importance=i % 5 + 1)

    # 应该被限制
    assert len(project_memory.entries) <= project_memory.MAX_ENTRIES


def test_importance_range(project_memory):
    """测试重要性范围"""
    # 超出范围应该被限制
    entry = project_memory.add_entry("Test", importance=10)
    assert entry.importance == 5

    entry = project_memory.add_entry("Test", importance=0)
    assert entry.importance == 1